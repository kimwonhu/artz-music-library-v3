ART’Z MUSIC LIBRARY V3

1. ZIP 압축 해제 후 app.py, requirements.txt, render.yaml, .gitignore를 GitHub 저장소 최상단에 업로드하고 Commit changes.
2. 기존 Render 서비스의 Settings에서 Build Command: pip install -r requirements.txt
   Start Command: gunicorn --workers 1 --threads 4 --timeout 180 --bind 0.0.0.0:$PORT app:app
3. Environment에서 ADMIN_PASSWORD를 원하는 비밀번호로 설정하고 SECRET_KEY를 충분히 긴 임의 문자열로 설정.
4. Manual Deploy > Deploy latest commit. 사이트 새로고침 후 VERSION 3.0 표시 확인.
5. 관리자 로그인 후 여러 음원 선택 또는 드래그 앤 드롭, 일괄 업로드. 실패 파일 재시도 가능.
6. 멤버는 링크로 접속해 미리 듣기, 개별/선택/전체 다운로드 가능. 링크 접근은 공개입니다.

중요: Render 무료 서비스의 로컬 data 폴더는 재배포/재시작 시 유실될 수 있습니다. 기존 음원을 먼저 백업하세요. 영구 저장을 위해 유료 persistent disk를 연결하고 DATA_DIR을 디스크 경로로 설정하거나 별도 외부 저장소 연동이 필요합니다. 이 버전에는 외부 저장소 연동이 없습니다. 파일당 요청 제한 100MB(멀티파트 포함). 대량 ZIP은 서버 디스크 용량 및 요청 시간에 제한될 수 있습니다.
