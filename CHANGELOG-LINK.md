# Link changes

## 2026-12-22 · Account Radio

Android 1.11.1.12 ARM64 · Windows 1.11.0 기반 x64

- 라디오와 자동재생에서 곡을 얼마나 들었는지, 건너뛰기와 반복 재생, 시간대와 최근 취향을 반영합니다. 직접 넣은 곡과 이미 정해진 대기열은 그대로 둡니다.
- 새로운 아티스트를 발견할 기회를 늘리고 같은 가수가 연이어 나오는 빈도를 낮췄습니다. 분석할 수 있는 음원에서는 템포와 음색도 참고합니다.
- 같은 YouTube Music 계정과 채널의 최근 재생 및 보관함을 추천에 반영합니다. 계정에 기록이 올라와야 다른 기기에서도 반영됩니다.
- 상세 청취 요약은 최근 90일 이내 최대 512건을 사용합니다. 같은 네트워크에서는 BitChord Connect, 서로 다른 네트워크에서는 개인 HTTPS WebDAV를 선택할 수 있습니다. 두 기능은 기본적으로 꺼져 있습니다. WebDAV 파일은 별도로 암호화되지 않으므로 비공개 폴더만 사용하세요.
- Android 15·17 에뮬레이터에서 설치와 재실행을 확인했습니다. Windows에서 설치, 시작, 네트워크 설정과 프록시 경로를 확인했습니다. 실제 계정과 기기 간 동기화는 모의 데이터로만 시험했습니다.
- Android는 기존 Link와 같은 서명으로 업데이트할 수 있습니다. Windows 설치 프로그램에는 Authenticode 서명이 없습니다.

## 2026-12-20

- Android 1.11.1.8: app-local WireGuard profile import, proxy routing and startup improvements. Signed build and emulator checks in run 50503622121.
- Windows 1.11.0 Link: integrated network settings, settings search and Ctrl+Shift+P navigation, WireGuard import, manual/system proxy and startup error handling. Windows CI installation and UI checks in run 50589326984.
- Known limitations: actual Samsung hardware, real Google login and real VPN server connectivity have not been fully validated for these builds.
