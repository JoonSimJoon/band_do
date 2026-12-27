# 작업 재개

현재 버전은 0.1.5다. 공개 저장소는 [JoonSimJoon/band_do](https://github.com/JoonSimJoon/band_do)이며 기본 브랜치는 main이다. 재개 시 git status를 확인한다.

- 작업 중 곡에 트랙을 추가하려면 왼쪽 현재 곡 분리 버튼을 누른다. 기존 드럼 편집을 유지한다. 5트랙의 새 드럼 검출 결과가 필요하면 원본 파일을 5트랙 모드로 새로 연다. 회귀 검사는 tests/test_expand.py와 TEST_PLAN.md를 참고한다.
- 공개 저장소에는 모델, 원본 음원, 프로젝트, 설치 파일과 로컬 작업 자료를 넣지 않는다. 소스만으로 1·2트랙을 사용할 수 있다. 4트랙은 UMX-L 설치 후, 5트랙은 기타 가중치도 준비한 뒤 사용할 수 있다.

- 0.1.4에서 5트랙 기타 분리와 TAB은 models/guitar.npz와 UMX-L 4개가 필요하다. Mac 빌드에 기타 모델을 포함했고 소스용 재현은 DEPENDENCIES.md에 있다. tests/test_guitar.py, scripts.evaluate --engine resonance, scripts.evaluate_guitar를 실행한다. 사용한 곡의 결과는 artifacts/song-v4, 비교 로그는 artifacts/v4에 있다. 사용자 파일과 모델을 커밋하지 않는다.
- 다음은 독립 기타 녹음과 정답 TAB 대조, 혼합음 누출과 음 시작 시각 오차, 41개 스네어 후보 청감 검토다. 기타 모델 사용 범위, 제약과 측정 방법은 MODEL_BENCHMARK.md에서 확인한다.
- 이 Mac에서는 `.env/bin/python -m band_do` 또는 `open artifacts/band_do.app`을 사용한다. 프로젝트 이름은 band_do이고 작업 폴더 경로는 band-do다.
- `QT_QPA_PLATFORM=offscreen BAND_MODELS=artifacts BAND_DEVICES=cpu,mps .env/bin/python -m pytest -q`와 `.env/bin/ruff check .`로 회귀를 확인한다. 새 환경은 BUILD_RELEASE.md를 따른다.
- 모델은 artifacts 아래 검증한 4개 .pth와 models/manifest.json을 사용한다. 이 폴더와 외부 평가 음원을 커밋하지 않는다. UMX-L은 별도 설치하며 첫 실행 시 설치 창에서 이 폴더를 선택할 수 있다. 6종 채보용 ADTOF는 models/adtof.json과 scripts/fetch_adtof.py로 관리한다. 이번 Mac 빌드에 포함했다. 변경 후 tests/test_adtof.py, tests/test_detail.py, tests/test_band.py와 scripts.evaluate --engine refine를 실행한다.
- Qt 작업자 대기 테스트에서 QTest.qWait 사용 시 시간 초과가 있어 이벤트 처리와 짧은 sleep을 분리했다. Torch legacy 읽기 오류는 2.8.0 고정으로 해결했다. DECISIONS.md에 근거가 있다.
- 남은 검증은 Windows 설치·제거, 실제 믹스 분리 품질, 실곡 베이스와 반주 코드의 정답 검증, 크래시 오검출, 약한 스네어 누락과 6/8 반속 보정, 실제 장치 동기화 및 MuseScore 가져오기다. KNOWN_ISSUES.md, MODEL_BENCHMARK.md와 FINAL_REPORT.md를 읽는다.
