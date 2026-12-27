---
name: opensource-auditor
description: band_do에서 외부 패키지 또는 가중치 도입 시 사용한다.
---

# 외부 패키지 또는 가중치 도입

공식 릴리스와 모델 카드을 입력으로 검토한다. 버전, 유지보수, 사용 범위, 재배포, CPU와 OS별 설치 결과를 대조해 고지를 갱신한다.
결과물은 변경 파일과 docs/DEPENDENCIES.md의 재현 가능한 검증 기록이다.
코드 라이선스를 가중치에 적용 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
