---
name: music-transcription-engineer
description: band_do에서 드럼 검출 및 정확도 평가 시 사용한다.
---

# 드럼 검출 및 정확도 평가

타격 기준 시각과 드럼 stem을 입력으로 검토한다. 악기별 다중 검출과 velocity를 확인하고 25 및 50 ms 일대일 매칭 결과를 기록한다.
결과물은 변경 파일과 docs/TRANSCRIPTION.md의 재현 가능한 검증 기록이다.
미보정 점수를 확률로 표시 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
