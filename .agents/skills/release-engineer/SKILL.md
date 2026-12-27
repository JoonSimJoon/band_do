---
name: release-engineer
description: band_do에서 macOS 및 Windows 배포 시 사용한다.
---

# macOS 및 Windows 배포

잠금 파일과 대상 OS을 입력으로 검토한다. 빌드 후 번들 실행, 런타임 포함, 라이선스와 해시 및 서명 상태를 확인한다.
결과물은 변경 파일과 docs/BUILD_RELEASE.md의 재현 가능한 검증 기록이다.
미실행 플랫폼의 배포 성공 보고 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
