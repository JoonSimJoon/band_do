# 0.1.5 검증 상태

2026-12-27 macOS arm64

- VERIFIED · 드럼과 반주만 나뉜 프로젝트에서 바로 4·5트랙으로 확장할 수 있다. 같은 곡의 실제 2 → 5트랙 전환은 로컬 모델 설치를 포함해 20.52초, 저장 후 캐시 재개는 0.98초였다. 기존 드럼 1,449타, 수동 편집, 53초 마커와 위치, 믹스 및 편집 기록이 유지됐다. 원본 해시는 변하지 않았다.
- VERIFIED · 모델 설치 취소와 재시도, 캐시 취소, 원본 불일치 및 저장 복원 회귀를 추가했다. 모델 포함 65개 통과, 가중치 없는 Git 소스에서 62개 통과 및 3개 생략. Ruff와 Mac DMG 복사 실행 및 5트랙 진단 통과.
- TODO · 다른 OS에서 설치와 재생 확인, Apple 공증, 실제 연주 정답과 기타 분리음 대조. 기존 악보를 유지하는 트랙 확장과 새 드럼 채보를 구분해야 한다.

# 0.1.4 검증 상태

2026-12-21 macOS arm64

- VERIFIED · 0.1.3과 같은 18개 GMD에서 50 ms 약한 스네어 684 → 695 / 1,077, 오검출 11개 유지. 추가 24개에서 197 → 211 / 431, 오검출 14개 유지, 전체 스네어 F1 .901 → .907.
- VERIFIED · NSynth 기반 자체 모델과 5트랙 CPU 분리, 6줄 TAB, PDF·MIDI·단독 및 제외 WAV와 저장 복원. 합성 test 96개에서 분리 후 280 ms 음높이 F1 .708, 50 ms 시작음 F1 .527, SI-SDR 개선 약 0.67 dB. 평가 범위는 MODEL_BENCHMARK.md 참조.
- VERIFIED · 기존 곡 전곡 26.131초, 캐시 복원 1.071초, 강화 4.89초. 기존 1,332타 모두 유지하고 스네어 후보 41타 추가. 기타 722음과 코드 118구간, 베이스 571음. 5트랙 합과 입력의 최대 절대 오차 3.58e-7, 원본 해시 보존. 드럼 PDF 8쪽, 기타 9쪽, 베이스 8쪽, MIDI, MusicXML, WAV와 ZIP을 확인했다.
- VERIFIED · 61개 테스트와 Ruff 통과. Mac DMG 마운트 후 복사 실행, 5트랙 진단과 서명·체크섬 통과.
- TODO · 실제 곡의 기타·드럼 정답 대조와 청취, 기타 누출 및 연타 오차, Windows 실행과 Apple 공증.

# 0.1.3 검증 상태

2026-12-21 macOS arm64

- VERIFIED · 스네어와 크래시 반복 개선. 최종 별도 18개 50 ms 스네어 오검출 15 → 11, 약음 검출 696 → 684, 전체 스네어 F1 .902 → .900, 크래시 F1 .836 → .887. 개발 자료를 포함한 72개 비교는 MODEL_BENCHMARK.md 참조.
- VERIFIED · 같은 MP3의 새 CPU 분석 18.43초, 캐시 재개 0.886초, 강화 3.93초. 1332타 중 심벌 6타 재분류, 571개 베이스 음과 119개 코드 구간을 추정했다. 드럼·TAB PDF, MIDI, MusicXML, 믹서·WAV 및 프로젝트 재개를 확인했다. 이 곡의 정답 악보와 개별 스템이 없어 실곡 정확도와 누출 감쇠량은 미확인이다.
- VERIFIED · 모델 포함 55개 회귀 통과, 기본 54개 통과 및 선택 모델 1개 생략. Ruff와 Mac DMG 복사 실행 통과.
- TODO · 약한 스네어 누락, 실제 연주 베이스·코드 대조, 독립 기타 스템과 다성 기타 채보, Windows 설치 및 Apple 공증.

# 0.1.2 검증 상태

2026-12-21 macOS arm64

- VERIFIED · 18개 새 GMD 연주에서 50 ms 약한 스네어 재현율 29.9% → 43.3%, 전체 스네어 F1 .785 → .827, 라이드 .841, 크래시 .708. 오검출은 스네어 9 → 50타로 증가했다. [평가](MODEL_BENCHMARK.md) 참조.
- VERIFIED · 같은 MP3 전곡을 CPU로 17.964초에 처리했다. 약한 스네어 후보 46타 추가, 라이드 313타와 크래시 43타로 분류했다. 이전 타격 시각 보존, 저장과 0.854초 캐시 재개, 출력 검사, 검토용 마커 8개와 이전 프로젝트 로드 통과.
- VERIFIED · UMX-L 포함 회귀 48개 통과, 기본 환경 47개 통과 및 UMX-L 1개 생략. Ruff 통과. Mac DMG 체크섬과 마운트 후 복사 실행 확인.
- TODO · 잔향이 섞이는 크래시 오검출, 약한 스네어 누락, 동시 3타 스티킹이 남았다. 실곡 정답 악보, 청감 및 Windows 설치는 미검증이다.

# 0.1.1 검증 상태

2026-12-21 macOS arm64. 아래 결과는 실행한 환경에 한정한다.

- VERIFIED · ADTOF 5종과 DSP 대체 경로, 4/4 템포 및 격자 선택. 추가 GMD 12개 기준 공통 3종 50 ms F1 0.697 → 0.893. 록 6개는 개발에 사용했다. [실측표](MODEL_BENCHMARK.md) 참조.
- VERIFIED · 동일 곡 및 드럼 PCM 대조, CPU 새 분석 15.39초, 캐시 재개 0.839초, PDF 8쪽, MIDI 2종 및 MusicXML 1,286타, WAV 2종, 마디 반복, 저장과 다시 열기. WAV 헤더의 생성 시각 차이로 최초 파일 해시 비교가 실패해 디코딩한 전체 PCM을 비교했다. 최대 절대차 0을 확인했다. 정답 악보가 없어 이 곡의 F1은 미측정이다.
- VERIFIED · 모델 포함 회귀 41개 통과, 기본 환경 40개 통과 및 UMX-L 검사 1개 생략. Ruff 검사와 포맷 통과. macOS 앱과 DMG에서 복사한 앱의 동작 및 체크섬 확인.
- TODO · 약한 스네어 누락, 6/8 배속 오류, 힙합 100 BPM 한 사례의 137.61 BPM 오인식, 동시 3타 스티킹, 실제 장치 청감, Windows 설치 검증.

# 0.1.0 검증 상태

상태 값은 TODO, IN_PROGRESS, IMPLEMENTED, VERIFIED, BLOCKED, DEFERRED다. 아래 VERIFIED는 해당 환경과 검사 범위에 한정한다.

|ID|상태|파일·명령과 결과|
|---|---|---|
|1A|VERIFIED|audio.py, tests/test_audio.py. MP3, WAV, FLAC, 긴 다국어 경로, 손상·확장자 검사 통과|
|1B|VERIFIED|umxl.py, models/manifest.json. BAND_MODELS=artifacts BAND_DEVICES=cpu,mps python -m pytest tests/test_audio.py로 실제 가중치 실행. 캐시, 무결성, 취소, 디스크 오류 검사 통과|
|2A|VERIFIED|drums.py, tests/test_drums.py, scripts/evaluate.py. 합성 47타와 GMD 6개 측정. 하이햇 개선 TODO|
|3A|VERIFIED|score.py, engrave.py, tests/test_score.py, tests/test_print.py. 박자·격자 18조합, MIDI 재입력, XML 파싱과 별도 XSD 2건, 다중 페이지 PDF 렌더 통과|
|4A|VERIFIED|player.py, views.py, app.py, tests/test_player.py, tests/test_app.py. 콜백과 Qt 화면 검사 통과. 실제 청감 미확인|
|5A|VERIFIED|project.py, export.py, tests/test_app.py. 그리드 추가/삭제, undo/redo, 자동 저장, 재개, 믹서·루프 유지 및 9개 출력 검사 통과|
|6A|VERIFIED|scripts/build.py, scripts/package_mac.sh. .app, DMG, SHA256SUMS 생성, 별도 폴더로 복사한 앱 진단 통과|
|6B|IMPLEMENTED|scripts/windows.iss, .github/workflows/release.yml. Windows x64 의존성 해결만 확인. 빌드 및 설치 BLOCKED|
|6C|IN_PROGRESS|MODEL_BENCHMARK.md. 드럼 단독 자료 별도 검증 완료. 밴드 음원 품질 및 외부 기보 앱 연동 TODO|

전체 자동 회귀 32 passed. CUDA, 6트랙 및 MP3 인코딩은 DEFERRED. 세부 예외는 KNOWN_ISSUES.md 참조.

- 2026-12-21 6C 부분 VERIFIED. 실곡 1건의 4트랙 분리·채보·재개·출력 검사 통과. 첫 분석 14.49초, 캐시 재개 0.81초. 구체적인 절차는 TEST_PLAN.md와 TRANSCRIPTION.md에 기록했다. 원본 트랙별 정답과 기준 악보가 없어 분리 품질 및 채보 정확도는 미확인이다.
