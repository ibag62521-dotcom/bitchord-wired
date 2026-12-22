# Link changes

## 2026-12-23 · 개인 맞춤 추천과 단일 연결

Windows 11 x64 · 1.11.0.6

- 곡마다 서버를 자동 교체하는 기능을 제거하고 원본 재생 엔진을 사용합니다.
- 설정 → 네트워크에서 현재 연결을 확인하고 WireGuard .conf 파일 하나를 선택해 적용할 수 있습니다. DNS와 MTU는 고급 설정에서 변경합니다.
- 계정 기반 추천, Connect 및 선택적 WebDAV 취향 동기화를 유지합니다.
- Windows 설치 전 앱을 완전히 종료하세요. 설치 파일은 코드 서명이 없습니다. SHA256SUMS.txt와 비교해 주세요. Windows 실기기 실행 및 외부 터널 연결은 확인하지 못했습니다.
- Android는 재생·버퍼링·캐시·재시도 변경을 되돌렸습니다. 이번 릴리스는 Android 소스만 포함합니다.

## 2026-12-22 · MultiServer

Android 1.11.1.19 ARM64 · Windows 1.11.0.5 x64

- 설정 → 네트워크 → WireGuard에서 여러 국가의 .conf 파일을 최대 32개까지 등록할 수 있습니다. 파일 이름으로 서버를 구분하며 같은 이름의 설정은 교체됩니다.
- 새 곡을 요청할 때 이전 재생 성공 기록과 시작 시간, 실패율을 비교합니다. 앱 실행 중 곡별 성공 기록을 30분간 유지합니다. 실패 시 한 요청에서 최대 3개 서버를 시도합니다.
- 기존 프로필과 직접 연결, 수동 프록시 및 다음 곡 미리 불러오기를 유지합니다. 개인 서버 설정은 제공하지 않습니다. 터널 전환 중 다른 요청이 끊길 수 있습니다.
- Android 15와 17 에뮬레이터에서 실행과 재실행을 확인했습니다. Android 17에서 기존 Link 업데이트 설치도 확인했습니다. Windows는 설치파일 내용과 모의 서버 전환을 검사했습니다. 실제 Windows 실행과 실서버 재생 속도는 확인하지 못했습니다.
- Windows 설치 전 앱을 종료하세요. 설치파일은 Authenticode 미서명입니다. 다운로드 후 SHA256SUMS.txt와 비교하세요.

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
