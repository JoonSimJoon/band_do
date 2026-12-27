# 검사
REQUEST.md 19절이 전체 매트릭스다. 매번 빈 임시 폴더에서 합성 킥, 스네어, 고역 노이즈, 동시 타격을 생성한다. 25/50 ms 이내 일대일 대응으로 정밀도와 재현율을 검사한다. 디코딩은 손상·다국어·세 포맷, 분리는 프레임 일치·유한값·캐시 손상·취소, 악보는 양 성부 길이와 재입력, 출력은 실제 렌더와 파형을 검사한다. 설치 환경별로 최초 실행, 오프라인 재실행, 재생 장치, 복구와 제거를 별도로 기록한다.

실행은 BUILD_RELEASE.md 참조. 공개 GMD 샘플을 이용한 평가는 MODEL_BENCHMARK.md에 재현 절차가 있다. tests/test_audio.py에서 직접 만든 fixture는 프로젝트 MIT 조건이다. 외부 음원은 테스트 저장소에 두지 않는다. XML 보조 검사는 [W3C musicxml v4.0](https://github.com/w3c/musicxml/tree/v4.0/schema)의 musicxml.xsd, xml.xsd, xlink.xsd를 같은 폴더에 두고 두 import URL을 상대 경로로 바꿔 lxml.etree.XMLSchema.assertValid로 실행했다.

## 로컬 실곡 검사
2026-12-21, macOS arm64. 사용자가 지정한 288.29초 MP3 한 곡을 별도 Qt 작업 폴더에서 CPU UMX-L로 열었다. 실행 기록은 로컬 전용 artifacts/song-test/run.py, run.log와 result.json에 있다. 원본 SHA-256을 전후 대조하고 네 트랙의 프레임 수, 유한값, 재합성 오차, 출력 WAV와 음소거 믹스 일치, 마디 반복, 프로젝트 재개, MIDI 이벤트, MusicXML 4.0 스키마와 PDF 전체 페이지를 검사했다. 일반 회귀 32건도 통과했다. 원본과 생성 파일은 저장소에 포함하지 않는다.

## 0.1.1 재검사

tests/test_adtof.py에서 주파수 필터, 동시 타격, 연타, 양 끝의 시각, 손상된 모델, TensorFlow 기준 출력, 80·95·135 BPM, 격자, DSP 대체 경로를 검사한다. 가중치가 없으면 기준 출력 검사는 건너뛴다. 같은 입력 143×84에 대한 TensorFlow와 PyTorch 전체 출력의 최대 절대차는 2.91e-7이었다.

같은 Mac에서 `QT_QPA_PLATFORM=offscreen PYTHONPATH=. .env/bin/python artifacts/song-retest/run.py`로 빈 캐시에서 원곡을 다시 열었다. 로컬 전용 실행 파일은 이전 검사와 같은 곡의 해시를 확인하고, WAV 생성 시각 등 헤더 메타데이터를 제외한 드럼 PCM 전 샘플을 대조한다. 최대 절대차는 0이었다. 이전 검사 항목 및 8쪽 PDF 렌더, 두 MIDI와 MusicXML의 전체 타격 수, 마디 수, 원본 보존을 확인했다. `PYTHONPATH=. .env/bin/python artifacts/song-retest/mark.py`로 3종 이상의 상성부 타격이 한 칸에 있는 위치에 마커를 추가한 별도 프로젝트를 저장하고 재검사했다. 입력과 결과는 로컬에만 보관한다.

Qt에서 이전 버전 프로젝트 2,030타와 검토용 사본 1,286타를 연이어 열었다. 저장된 이벤트를 그대로 유지했고 세 마커의 더블클릭 신호가 각각 5.489, 174.989, 221.489초로 이동했다. 위치 오차는 0.1 ms 미만이었다.

## 0.1.2 재검사

tests/test_detail.py에서 인접 타격과 중복 방지, 두 음량의 합성 어택과 잔향, 짧은 끝 구간 및 무음, 128타 처리 경계, 두 번째 추론 취소, MusicXML·MIDI 재입력과 약한 정답 중복 매칭 방지를 검사한다. [GMD 비교](MODEL_BENCHMARK.md)는 이전 및 새 채보기를 각각 실행해 측정했다.

`QT_QPA_PLATFORM=offscreen PYTHONPATH=. .env/bin/python artifacts/song-detail/run.py`에서 같은 로컬 MP3를 빈 캐시와 UMX-L CPU로 다시 분석했다. 이전 원본 해시와 드럼 PCM, 타격 1,286개의 시각, MIDI 2종 각 1,332타, MusicXML 4.0 XSD와 악기별 이벤트, 괄호 46개, PDF 8쪽 렌더, 마디 반복 및 WAV 출력을 확인했다. `artifacts/song-detail/review.py`는 이전 버전과 검토용 사본을 순서대로 열고 8개 마커 이동을 검사한다. 사용자 음원, 검사 스크립트 및 출력은 로컬에만 보관한다.

## 0.1.3 재검사

tests/test_band.py에서 합성 베이스 24음과 배음 비율 3종, 24가지 장·단3화음과 기타 운지, 무음, 누출음과 재합성, 강화 취소, 독주·음소거의 우선순위, 심벌과 스네어 동시 타격, 프로젝트 저장과 유효성 검사, MIDI와 연습 믹스 WAV를 검사한다. 음정 경로를 연결하기 전에는 2배음이 강한 합성 신호에서 24타가 31타로 나뉘었다. 경로 보정 후 세 조건 모두 24음의 개수와 음높이가 일치했다. 합성 신호는 개발에도 썼으므로 실곡 정확도를 나타내지 않는다.

`QT_QPA_PLATFORM=offscreen PYTHONPATH=. .env/bin/python artifacts/song-v3/run.py`와 같은 환경의 `artifacts/song-v3/extra.py`로 원본 보존, Qt 작업자, 이전 드럼 PCM, PDF 두 종류 각 8쪽 렌더, MusicXML 4.0 XSD, 베이스·기타·드럼 MIDI, 기본 믹스, 강화 전환, 믹서 프리셋과 WAV 일치, 저장 후 강화 상태 복원을 검사했다. 실제 청감 판정은 하지 않았다. 로컬 산출물과 음원은 Git에 포함하지 않는다.

## 0.1.4 재검사

tests/test_guitar.py에서 저음량 스네어·고주파 누출·활성 부족, 동시음, 현 충돌과 무음, 손상 모델 차단, 프로젝트 값 검증, MIDI 재입력과 WAV, 기타 분리 도중 취소와 캐시 손상 복구를 검사했다. models/guitar.npz와 UMX-L 4개를 준비하고 BAND_MODELS=artifacts BAND_DEVICES=cpu,mps QT_QPA_PLATFORM=offscreen python -m pytest -q로 61개 통과했다. MPS는 기존 4트랙에서만 검사했다.

같은 MP3로 로컬 artifacts/song-v4의 run.py, extra.py, verify.py를 QT_QPA_PLATFORM=offscreen PYTHONPATH=. 환경에서 실행했다. 새 캐시와 복구, 저장 후 재개, Qt에서 42개 마커 탐색, 0.1.3 읽기, 5트랙 ZIP의 WAV 재입력과 PCM 일치, 6초 구간 80% 속도 길이, 괄호 87개, 드럼 보이스 마디 길이, MusicXML 4.0 XSD, 3종 PDF 렌더와 MIDI, 믹서 설정 및 단독·제외·강화 WAV를 확인했다. 원본 SHA-256은 유지됐다. 청취와 외부 기보 앱 가져오기는 미확인이다.
