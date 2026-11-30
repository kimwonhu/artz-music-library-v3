import os, sqlite3, secrets, hmac, uuid, zipfile, tempfile
from pathlib import Path
from flask import Flask, request, render_template_string, redirect, url_for, session, send_from_directory, abort, send_file, jsonify
from werkzeug.utils import secure_filename
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(MAX_CONTENT_LENGTH=100*1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
root=Path(os.environ.get('DATA_DIR','data')); root.mkdir(parents=True,exist_ok=True)
(root/'audio').mkdir(exist_ok=True)
def db():
 c=sqlite3.connect(root/'music.db'); c.row_factory=sqlite3.Row; return c
with db() as c: c.execute('CREATE TABLE IF NOT EXISTS tracks(id TEXT PRIMARY KEY,title TEXT,member TEXT,category TEXT,filename TEXT,stored TEXT)')
def admin(): return session.get('admin') is True
@app.before_request
def csrf():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and not hmac.compare_digest(request.form.get('csrf',''),session['csrf']): abort(403)
@app.get('/')
def home():
 with db() as c: tracks=c.execute('SELECT * FROM tracks ORDER BY rowid DESC').fetchall()
 return render_template_string(PAGE,tracks=tracks,admin=admin(),csrf=session['csrf'])
@app.post('/login')
def login():
 password=os.environ.get('ADMIN_PASSWORD','')
 if not password or not hmac.compare_digest(request.form.get('password','').encode(),password.encode()): return '관리자 비밀번호가 틀렸거나 설정되지 않았습니다.',403
 session['admin']=True; return redirect('/')
@app.post('/logout')
def logout(): session.pop('admin',None); return redirect('/')
@app.post('/upload')
def upload():
 if not admin(): abort(403)
 f=request.files['audio']; ext=Path(f.filename).suffix.lower()
 if ext not in {'.mp3','.wav','.m4a','.ogg','.flac','.aac'}: abort(400,'지원하지 않는 형식')
 id=uuid.uuid4().hex; stored=id+ext; f.save(root/'audio'/stored)
 with db() as c: c.execute('INSERT INTO tracks VALUES(?,?,?,?,?,?)',(id,request.form.get('title','').strip() or Path(f.filename).stem,request.form['member'].strip(),request.form['category'],Path(f.filename).name,stored))
 return jsonify(ok=True) if request.headers.get('X-Batch') else redirect('/')
@app.post('/edit/<id>')
def edit(id):
 if not admin(): abort(403)
 with db() as c: c.execute('UPDATE tracks SET title=?,member=?,category=? WHERE id=?',(request.form['title'],request.form['member'],request.form['category'],id))
 return redirect('/')
@app.post('/delete/<id>')
def delete(id):
 if not admin(): abort(403)
 with db() as c:
  t=c.execute('SELECT * FROM tracks WHERE id=?',(id,)).fetchone(); c.execute('DELETE FROM tracks WHERE id=?',(id,))
 if t: (root/'audio'/t['stored']).unlink(missing_ok=True)
 return redirect('/')
@app.post('/bulk-download')
def bulk_download():
 ids=set(request.form.getlist('ids')); all_tracks=request.form.get('all')=='1'
 with db() as c: tracks=c.execute('SELECT * FROM tracks').fetchall()
 out=tempfile.TemporaryFile(); used=set()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as z:
  for t in tracks:
   if not all_tracks and t['id'] not in ids: continue
   path=root/'audio'/t['stored']
   if not path.is_file(): continue
   name=Path(t['filename'].replace(chr(92),'/')).name; base=Path(name).stem; ext=Path(name).suffix; n=2
   while name.casefold() in used: name=f'{base} ({n}){ext}'; n+=1
   used.add(name.casefold()); z.write(path,name)
 out.seek(0); return send_file(out,mimetype='application/zip',as_attachment=True,download_name='ARTZ_MUSIC.zip')
@app.post('/bulk-delete')
def bulk_delete():
 if not admin(): abort(403)
 ids=set(request.form.getlist('ids'))
 with db() as c:
  for id in ids:
   t=c.execute('SELECT * FROM tracks WHERE id=?',(id,)).fetchone()
   if t: c.execute('DELETE FROM tracks WHERE id=?',(id,)); (root/'audio'/t['stored']).unlink(missing_ok=True)
 return redirect('/')
@app.get('/audio/<id>')
@app.get('/download/<id>')
def audio(id):
 with db() as c: t=c.execute('SELECT * FROM tracks WHERE id=?',(id,)).fetchone()
 if not t: abort(404)
 return send_from_directory(root.resolve()/'audio',t['stored'],as_attachment=request.path.startswith('/download'),download_name=t['filename'])
PAGE='''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ART’Z MUSIC LIBRARY</title><style>
*{box-sizing:border-box}body{margin:0;background:#101116;color:#eee;font:15px system-ui,sans-serif}main{max-width:1050px;margin:auto;padding:32px 20px}header{display:flex;justify-content:space-between;align-items:center;gap:12px}h1{font-size:clamp(28px,5vw,48px);letter-spacing:-2px;margin:12px 0}small{color:#a7a9b6}.accent{color:#b9a1ff}section,details.track{background:#1b1d27;border:1px solid #303342;border-radius:16px;padding:20px;margin:14px 0}input,select,button,a.btn{background:#272a38;color:#fff;border:1px solid #404456;border-radius:9px;padding:11px;font:inherit}button,a.btn{cursor:pointer;background:#a78bfa;color:#14101f;font-weight:700;text-decoration:none;display:inline-block}form,.filters,.line{display:flex;gap:10px;flex-wrap:wrap;align-items:center}input[type=search]{flex:1;min-width:160px}.track summary{cursor:pointer}.line{justify-content:space-between}audio{width:100%;margin-top:15px}h3{margin:0 0 6px}.tag{font-size:12px;color:#c9baff}details.admin{margin:20px 0}footer{color:#777;text-align:center;padding:30px}input{max-width:100%}.danger{background:#59313b;color:white}</style><main><header><strong class="accent">ART’Z / SOUND ARCHIVE</strong>{% if admin %}<form method="post" action="/logout"><input type="hidden" name="csrf" value="{{csrf}}"><button>로그아웃</button></form>{% else %}<details><summary>관리자</summary><form method="post" action="/login"><input type="hidden" name="csrf" value="{{csrf}}"><input type="password" name="password" placeholder="관리자 비밀번호" required><button>로그인</button></form></details>{% endif %}</header><h1>MUSIC <span class="accent">LIBRARY</span></h1><small>VERSION 3.0 · MULTI UPLOAD</small><p>ART’Z 공식 음원 자료실 · 미리 듣고 다운로드하세요.</p>
{% if admin %}<section><h2>음원 등록</h2><form id="uploadForm" method="post" action="/upload" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{csrf}}"><input name="member" placeholder="멤버 이름 / 공용" value="공용" required><select name="category"><option>시그니처</option><option>개인 음원</option><option>공용 음원</option><option>효과음</option><option>기타</option></select><input id="files" multiple type="file" name="audio" accept=".mp3,.wav,.m4a,.ogg,.flac,.aac" required><button>일괄 업로드</button></form><div id="drop" style="border:2px dashed #625583;padding:24px;margin-top:12px;border-radius:12px">여기에 여러 음원 파일을 끌어다 놓으세요.</div><p id="uploadStatus"></p><progress id="progress" value="0" max="1" style="width:100%"></progress></section>{% endif %}
<section><div class="filters"><input id="search" type="search" placeholder="음원 제목, 멤버 검색"><select id="category"><option value="">전체 카테고리</option><option>시그니처</option><option>개인 음원</option><option>공용 음원</option><option>효과음</option><option>기타</option></select></div><div class="filters"><button type="button" id="selectAll">보이는 음원 전체 선택</button><button type="button" id="clear">선택 해제</button><button type="button" onclick="bulk(false,false)">선택 다운로드</button><button type="button" onclick="bulk(true,false)">전체 다운로드</button>{% if admin %}<button type="button" class="danger" onclick="bulk(false,true)">선택 삭제</button>{% endif %}<span id="selected">0개 선택</span></div><p><small id="count">{{tracks|length}}개 음원</small></p></section>
{% for t in tracks %}<section class="track" data-category="{{t.category}}" data-search="{{t.title}} {{t.member}} {{t.filename}}"><div class="line"><div><label><input type="checkbox" class="pick" value="{{t.id}}"> 선택</label><h3>{{t.title}}</h3><span class="tag">{{t.member}} · {{t.category}}</span></div><a class="btn" href="/download/{{t.id}}">↓ 다운로드</a></div><audio controls preload="none" src="/audio/{{t.id}}"></audio>{% if admin %}<details class="admin"><summary>수정 / 삭제</summary><form method="post" action="/edit/{{t.id}}"><input type="hidden" name="csrf" value="{{csrf}}"><input name="title" value="{{t.title}}" required><input name="member" value="{{t.member}}" required><select name="category">{% for cat in ['시그니처','개인 음원','공용 음원','효과음','기타'] %}<option {% if cat==t.category %}selected{% endif %}>{{cat}}</option>{% endfor %}</select><button>저장</button></form><form method="post" action="/delete/{{t.id}}" onsubmit="return confirm('삭제하시겠습니까?')"><input type="hidden" name="csrf" value="{{csrf}}"><button class="danger">삭제</button></form></details>{% endif %}</section>{% endfor %}<p id="empty" hidden>표시할 음원이 없습니다.</p><footer>ART’Z MUSIC LIBRARY</footer></main><script>const s=document.querySelector('#search'),c=document.querySelector('#category');function filter(){let n=0;document.querySelectorAll('.track').forEach(t=>{let ok=t.dataset.search.toLowerCase().includes(s.value.toLowerCase())&&(!c.value||t.dataset.category===c.value);t.hidden=!ok;n+=ok});document.querySelector('#count').textContent=n+'개 음원';document.querySelector('#empty').hidden=!!n} s.oninput=c.onchange=filter;filter();document.addEventListener('play',e=>{document.querySelectorAll('audio').forEach(a=>{if(a!==e.target)a.pause()})},true)
const picks=()=>Array.from(document.querySelectorAll('.pick'));function update(){document.querySelector('#selected').textContent=picks().filter(x=>x.checked).length+'개 선택'}
picks().forEach(x=>x.onchange=update);document.querySelector('#selectAll').onclick=()=>{picks().forEach(x=>{if(!x.closest('.track').hidden)x.checked=true});update()};document.querySelector('#clear').onclick=()=>{picks().forEach(x=>x.checked=false);update()};
function bulk(all,del){let ids=picks().filter(x=>x.checked).map(x=>x.value);if(!all&&!ids.length){alert('음원을 선택하세요.');return}if(del&&!confirm(ids.length+'개 음원을 삭제할까요?'))return;let f=document.createElement('form');f.method='POST';f.action=del?'/bulk-delete':'/bulk-download';for(let [k,v] of [['csrf',{{csrf|tojson}}],['all',all?'1':'0'],...ids.map(x=>['ids',x])]){let i=document.createElement('input');i.type='hidden';i.name=k;i.value=v;f.append(i)}document.body.append(f);f.submit();f.remove()}
const uf=document.querySelector('#uploadForm');if(uf){let input=document.querySelector('#files'),drop=document.querySelector('#drop'),status=document.querySelector('#uploadStatus'),progress=document.querySelector('#progress');let queue=[];input.onchange=()=>{queue=Array.from(input.files);status.textContent=queue.length+'개 파일 선택'};drop.ondragover=e=>e.preventDefault();drop.ondrop=e=>{e.preventDefault();queue=Array.from(e.dataTransfer.files);status.textContent=queue.length+'개 파일 선택';input.required=false};uf.onsubmit=async e=>{e.preventDefault();if(!queue.length)return;let button=uf.querySelector('button');button.disabled=true;let files=queue.slice(),failed=[],done=0;let member=uf.elements.member.value,category=uf.elements.category.value;progress.max=files.length;progress.value=0;for(let file of files){let data=new FormData(uf);data.delete('audio');data.set('member',member);data.set('category',category);data.append('audio',file);try{let r=await fetch('/upload',{method:'POST',body:data,headers:{'X-Batch':'1'}});if(!r.ok)throw Error();let j=await r.json();if(!j.ok)throw Error()}catch(e){failed.push(file)}done++;progress.value=done;status.textContent=done+'/'+files.length+'개 처리 · 실패 '+failed.length+'개'}if(!failed.length){location.reload()}else{queue=failed;input.value='';input.required=false;status.textContent+=' · 실패 파일: '+failed.map(f=>f.name).join(', ')+' (재시도 가능)';button.disabled=false}}}
</script></html>'''
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)))
