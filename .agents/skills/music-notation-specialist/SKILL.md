---
name: music-notation-specialist
description: band_do에서 기보, 스티킹 및 악보 출력 변경 시 사용한다.
---

# 기보, 스티킹 및 악보 출력 변경

원시 타격과 tempo map을 입력으로 검토한다. 각 성부의 쉼표 포함 길이, 빔, 동시 타격, X 머리와 XML 및 MIDI 재입력을 확인한다.
결과물은 변경 파일과 docs/NOTATION_SPEC.md의 재현 가능한 검증 기록이다.
양자화로 원시 시간 덮어쓰기 금지. `python -m pytest`와 관련 항목의 실측 결과를 대조하고
실패와 미확인 환경을 docs/PROGRESS.md에 구분해 남기면 검수를 마친다.
