# band_do 0.1.5 변경 결과

열린 곡에서 드럼 편집을 유지하며 믹서 트랙을 확장할 수 있다. 설치 대화상자에서 로컬 폴더를 선택하고 실제 5트랙 전환, 저장과 재개를 검증했다. [사용법](../README.md), [회귀 검사](TEST_PLAN.md), [분리 평가](MODEL_BENCHMARK.md), [한계](KNOWN_ISSUES.md)를 참조한다.

# band_do 0.1.4 변경 결과

곡 안의 스네어 공명을 대조해 약음을 복구하고 5트랙 기타 분리와 개별 음 TAB, PDF, MIDI, 기타 단독 및 제외 WAV를 추가했다. 새 GMD 24개는 50 ms 약음 197 → 211 / 431, 오검출 14 → 14다. 기존 곡은 41개 후보가 추가됐고 기타 722음을 출력했다. 실제 기타·스네어 정답이 없어 실곡 정확도는 알 수 없다. [분리 및 채보 평가](MODEL_BENCHMARK.md), [제약](KNOWN_ISSUES.md), [실행](../README.md)을 참조한다.

# band_do 0.1.3 변경 결과

스네어와 심벌의 주파수·잔향 비교, 베이스 TAB와 기타 반주 코드, 선택형 제거 강화를 추가했다. [사용법](../README.md), [측정 범위와 결과](MODEL_BENCHMARK.md), [음원 처리](AUDIO_ENGINE.md), [빌드](BUILD_RELEASE.md)를 참조한다.

# band_do 0.1.2 변경 결과

약한 스네어 후보 판별과 괄호 표기, 라이드와 크래시 구분을 추가했다. [실곡 검사](TRANSCRIPTION.md), [공개 연주 평가](MODEL_BENCHMARK.md), [Mac 설치 이미지](BUILD_RELEASE.md)에서 결과를 확인할 수 있다.

# band_do 0.1.1 변경 결과

비상업용 ADTOF 5종 채보와 자동 격자 선택을 추가했다. [비교 결과](MODEL_BENCHMARK.md)와 [실곡 재검사](TRANSCRIPTION.md), [새 설치 이미지 확인](BUILD_RELEASE.md)을 참조한다. 이전 버전 검증 기록은 아래에 보존한다.

# band_do 0.1.0 개발 결과

2026-12-21 · macOS 26.7.3 arm64 · 개인 연습용 미리 보기

## 제품과 구성
원본을 보존하며 로컬에서 곡을 분리하고 드럼 악보를 고친 뒤 반주와 연습한다. 서버와 계정이 없고 사용자가 요청한 가중치 다운로드 외에 런타임 네트워크가 필요 없다. Python 3.12, PySide6/Qt, NumPy·SciPy, libsndfile, PortAudio, PyTorch 2.8, Mido, PyInstaller를 사용했다. 앱 코드는 MIT다. 네 트랙 모델 [UMX-L](https://zenodo.org/records/5069601)은 CC BY-NC-SA 4.0이며 설치 이미지에서 제외했다. 세부 목록은 [외부 구성 요소 고지](../THIRD_PARTY_NOTICES.md), [선정 기록](DEPENDENCIES.md) 참조.

## 구현과 검증
1. MP3/WAV/FLAC 읽기, UMX-L CPU 및 MPS 분리, 캐시 복구, 취소, 로컬 모델 검사와 DSP 대체 경로를 확인했다. 다운로드 파일은 Zenodo 원본 체크섬 및 SHA-256과 대조했다. 설치 창의 네트워크 다운로드 전체를 직접 클릭해 검증하지는 않았다.
2. 킥·스네어·하이햇을 DSP로 검출한다. 합성 47타는 모두 검출했다. 별도 Groove MIDI Dataset 세 연주의 50 ms F1은 각각 0.809, 0.794, 0.471이었다. 특히 심벌 혼동에 수동 교정이 필요하다. [평가 자료와 방법](MODEL_BENCHMARK.md)에 조정용과 평가용을 구분했다.
3. 자동 BPM, 강박 후보, 수동 마디별 템포, 4/4·3/4·6/8, 6개 격자, 두 성부 오선보와 스티킹 초안을 구현했다. MIDI 재입력과 MusicXML 4.0 XSD 검사를 통과했다. 외부 악보 편집기 가져오기는 미확인이다.
4. 한 재생 시계에서 파형, 오선보, 음량·독주·음소거, A–B 반복, 메트로놈과 예비박을 처리한다. 0.6·0.85·1.25배의 440 Hz 주파수 검사와 180초 반복 샘플 비교가 통과했다. CoreAudio는 음소거 출력으로 열어 진행을 확인했다. 사용자 장치의 청감과 화면 지연은 미확인이다.
5. 그리드 편집, 실행 취소·다시 실행, 마커, 프리셋, 원자적 프로젝트 저장과 복구 파일, 9개 내보내기 경로를 구현했다. 프로젝트에는 최근 편집 최대 5단계를 함께 저장한다. 손상 방지와 원본 덮어쓰기 차단을 검사했다. 실제 강제 종료 복구는 추가 확인이 필요하다.
6. A4 벡터 PDF를 여러 페이지로 출력해 렌더링했다. macOS 앱을 빌드하고 DMG를 마운트한 후 임시 폴더로 복사한 앱에서 합성 MP3, UMX-L CPU, Qt 화면, PDF·MIDI·XML·WAV 경로를 재검사했다. Windows x64는 의존성 dry run과 설치 스크립트, 수동 실행 CI까지 준비했다. Windows 설치 파일은 생성하지 않았다.

## 실측 및 검수
3분 합성 MP3를 CPU에서 분리·캐시하는 데 8.72초, 검출에 0.24초가 걸렸다. 최대 RSS는 1351 MiB였다. 단일 장비 1회 측정이다.

- 기능 검수에서 Qt 통합 테스트로 MP3 열기부터 믹서, 수정, 다시 열기, 내보내기를 실행했다. 자동화 대기 중 작업자 지연을 수정했다.
- 엔지니어링 검수에서 모델 역직렬화 전 해시 검사, 상대 경로와 저장 필드 검증, 손상 캐시 재생성, 안전한 파일 교체와 오류 표시를 확인했다.
- 화면 검수에서 1280×800, 1440×900, 1920×1080 화면과 PDF 렌더를 로컬에 생성했다. 2배 화면 배율에서도 Qt 통합 검사가 통과했다. 합성 테스트 음원을 실제 처리한 결과다.

`QT_QPA_PLATFORM=offscreen BAND_MODELS=artifacts BAND_DEVICES=cpu,mps .env/bin/python -m pytest -q` 결과 32 passed. Ruff 검사와 포맷 확인, compileall도 통과했다. [진행표](PROGRESS.md)와 [검사 계획](TEST_PLAN.md)을 참조한다.

## 설치와 개발
- `artifacts/band_do-0.1.0-macOS-arm64.dmg`를 열어 Applications에 복사한다. 로컬 빌드는 `open artifacts/band_do.app`으로 실행한다. 개발 환경은 `.env/bin/python -m band_do`를 쓴다.
- `artifacts/SHA256SUMS`와 hdiutil 검증이 통과했다. SHA-256은 `2c7dde3428eb716e102e18d05617c46cfa7239b7aec83d6fea732c5522fbee37`이다. ad hoc 서명이다. Apple 개발자 ID 서명과 공증이 없어 Gatekeeper 경고가 나올 수 있다.
- [사용 안내](../README.md)와 [빌드 방법](BUILD_RELEASE.md)을 참조한다. 공개 배포와 원격 CI는 실행하지 않았다.

## 남은 작업
[알려진 문제](KNOWN_ISSUES.md) 중 하이햇 정확도, 첫 마디와 6/8 보정, 밴드 곡 분리 품질, 실제 장치 동기화와 Windows 검증이 우선이다. 향후 드럼 전용 모델과 스티킹 개선을 먼저 검토하고 기타·베이스·피아노 채보, 온라인 협업과 P2P는 별도 범위로 둔다.
