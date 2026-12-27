# band_do

새 세션은 이 파일과 docs/PROGRESS.md, docs/HANDOFF.md를 먼저 읽고 git status를 확인한다.
드러머가 로컬 곡을 분리하고 드럼을 채보·수정한 뒤 반주에 맞춰 연습하고 출력하는 앱이다.
macOS arm64와 Windows x64, CPU 기준으로 개발한다. 검증된 가속만 제공한다.
서버, 외부 분석 API, 회원 계정, 추적을 사용하지 않는다. 명시적으로 설치하는 모델의 출처·가중치 허가·해시를 확인한다.
원본을 변경하거나 업로드하지 않는다. 로그에 사용자 경로를 남기지 않는다.

band_do/의 오디오 처리와 악보 모델은 Qt 상태에 의존하지 않는다. 긴 분석은 작업 스레드에서
수행하고 결과와 상태 신호만 UI로 전달한다. 시간은 초, 저장 시 JSON 기본형, 음량은 선형이다.
Python 3.12, snake_case 함수, PascalCase 클래스, ruff 형식을 따른다.
tests/는 재생성 가능한 합성 입력, scripts/는 검증과 패키징, models/는 목록만, docs/는 설계와 증거를 관리한다.
python -m pytest, ruff check ., python scripts/build.py로 검사하고 빌드한다.
사용자 변경을 보존하고 원격 push, 강제 reset, 음원·모델·산출물 커밋을 피한다.

더미 분석 결과와 작동하지 않는 버튼을 완료로 보고하지 않는다. 오류를 삼키거나 테스트 의미를 약화하지 않는다.
주요 기능마다 재현 가능한 테스트를 둔다. 구현, 실측, 결과 확인과 문서화가 끝난 범위만 VERIFIED로 기록한다.
주요 결정은 docs/DECISIONS.md, 각 단계 결과와 다음 작업은 docs/PROGRESS.md 및 docs/HANDOFF.md에 남긴다.
