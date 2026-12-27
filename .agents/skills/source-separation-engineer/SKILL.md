---
name: source-separation-engineer
description: band_do에서 분리 어댑터와 다운로드 변경 시 사용한다.
---

# 분리 어댑터와 다운로드 변경

모델 목록과 혼합 음원을 입력으로 검토한다. SHA-256 검증 후 CPU로 실행하고 가속 결과, 취소 정리, 캐시 손상과 재합성 오차를 비교한다.
결과물은 변경 파일과 docs/MODEL_BENCHMARK.md의 재현 가능한 검증 기록이다.
미검증 가중치 역직렬화 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
