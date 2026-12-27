---
name: project-orchestrator
description: band_do에서 단계 전환과 중단된 개발 재개 시 사용한다.
---

# 단계 전환과 중단된 개발 재개

ROADMAP의 의존 작업과 git diff을 입력으로 검토한다. 독립 검수와 선행 검증을 구분하고 실패 명령과 다음 작업을 HANDOFF에 남긴다.
결과물은 변경 파일과 docs/PROGRESS.md의 재현 가능한 검증 기록이다.
미실행 항목의 VERIFIED 승격 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
