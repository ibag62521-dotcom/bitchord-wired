# BitChord Link

**Independent, unofficial modification of BitChord · 비공식 커뮤니티 개조판**

BitChord Link는 앱 내부 네트워크 설정과 연결 안정성을 개선하는 독립 프로젝트입니다. 원작자 Kushagra Singh, TeamBitChord 및 원본 기여자에게 모든 원작의 공로를 돌립니다. 공식 릴리스나 원작자의 보증을 의미하지 않습니다.

## 다운로드 · Downloads

| 플랫폼 | 최신 테스트 빌드 | 설치 |
| --- | --- | --- |
| Android (ARM64) | 1.11.1.19 · 기반 BitChord 1.11.1 | [APK 다운로드](https://github.com/ibag62521-dotcom/bitchord-wired/releases/latest/download/BitChord-Link-Android-arm64-v8a.apk) |
| Windows 11 (x64) | 1.11.0.5 MultiServer · 기반 BitChord PC 1.11 | [EXE 다운로드](https://github.com/ibag62521-dotcom/bitchord-wired/releases/latest/download/BitChord-Link-Windows-x64.exe) |

[전체 릴리스 / 이전 버전](https://github.com/ibag62521-dotcom/bitchord-wired/releases) · [다운로드 안내](https://ibag62521-dotcom.github.io/bitchord-wired/) · [변경 기록](CHANGELOG-LINK.md) · [소스와 라이선스](SOURCE-LINK.md)

Android는 ARM64 기기용 APK입니다. 이전 Link 설치와 서명이 같을 때 업데이트할 수 있습니다. Windows는 앱을 종료한 뒤 EXE를 실행하세요. Windows 설치 프로그램은 Authenticode 서명이 없습니다. 보안 경고를 무시하거나 보호 기능을 해제하지 마세요. 해시가 일치하는지 확인하고 평가 후 사용하세요. 실기기 및 실제 계정 로그인·VPN 서버 연결은 모든 경우에 테스트되지 않았습니다.

## MultiServer 업데이트

네트워크 설정에서 WireGuard 파일을 최대 32개까지 등록할 수 있습니다. 곡별 재생 이력과 응답 속도를 바탕으로 서버를 고릅니다. 실제 재생 속도는 연결 상태에 따라 달라집니다.

## Account Radio 업데이트

같은 YouTube Music 계정의 최근 재생과 보관함을 라디오와 자동재생에 반영합니다. 더 자세한 청취 요약은 Connect 또는 개인 WebDAV로 공유할 수 있습니다. [최신 업데이트 내역과 해시](https://github.com/ibag62521-dotcom/bitchord-wired/releases/latest)

## Link 변경 사항

- Android: WireGuard 설정 파일 가져오기 및 앱 내부 프록시, 연결 설정.
- Windows: 설정 내 네트워크 페이지, 시스템/수동 프록시/WireGuard 선택, DNS·MTU, 시작 오류 복구.
- 기존 BitChord 기능을 바탕으로 한 변경이며 서비스 접근이나 재생 품질을 보장하지 않습니다.

## 출처 · Credits

- Android 원본: [kushagrasinghx/BitChord](https://github.com/kushagrasinghx/BitChord) — [원본 릴리스](https://github.com/kushagrasinghx/BitChord/releases)
- PC 원본: [TeamBitChord/BitChord-PC](https://github.com/TeamBitChord/BitChord-PC) — [원본 릴리스](https://github.com/TeamBitChord/BitChord-PC/releases)
- WireGuard 관련 기여: [seo-rii/morphe-patches](https://github.com/seo-rii/morphe-patches), [04pril/BitChord-Android](https://github.com/04pril/BitChord-Android), WireGuard 및 각 의존성 기여자.
- 개조판 관리: [ibag62521-dotcom](https://github.com/ibag62521-dotcom)
- [원본 Android 기여자](https://github.com/kushagrasinghx/BitChord/graphs/contributors) · [원본 PC 기여자](https://github.com/TeamBitChord/BitChord-PC/graphs/contributors)

개조판 문제는 [이 저장소의 이슈](https://github.com/ibag62521-dotcom/bitchord-wired/issues)에 알려 주세요. 원작 지원은 원본 프로젝트에서 확인하세요. 개인 키, 계정 토큰, 프록시 비밀번호를 첨부하지 마세요.

## 라이선스 및 권리

[GNU GPLv3](LICENSE). 원본 저작권 및 제3자 라이선스 고지는 유지합니다. 자세한 버전별 소스와 빌드 방법은 [SOURCE-LINK.md](SOURCE-LINK.md)를 참조하세요. 소스의 라이선스가 상표 사용 허가를 의미하지는 않습니다. BitChord 명칭은 원본 출처를 식별하기 위해 사용합니다. Link는 BitChord 개발팀, Google, YouTube, Spotify, Apple 및 기타 관련 서비스와 제휴하지 않았습니다. 이 프로젝트는 음악 파일, 로그인 계정, VPN 설정 또는 VPN 서버를 제공하지 않습니다. 관련 서비스 약관 및 법률을 준수하여 사용하세요. 권리 관련 문의는 이 저장소에 남겨 주세요. 보증은 제공하지 않습니다.
