# 구성
```mermaid
flowchart LR
 File --> Decode --> Separator --> Cache
 Cache --> Transcriber --> Events --> Rhythm --> Staff
 Staff --> PDF
 Rhythm --> MIDI
 Rhythm --> XML
 Cache --> Transport --> PortAudio
 Transport --> WAV
 Editor <--> Events
 Editor <--> JSON
```
단일 Python 프로세스에서 Qt 작업자가 파일 읽기·모델·분석을 담당한다. IPC나 HTTP 리스너는 없다. 진행 신호는 문자열과 처리 비율, 성공은 PCM과 분석 정보, 실패는 안내 문자열이다. UI 스레드만 위젯을 조작한다. 단일 오디오 콜백은 이미 준비한 배열을 읽는다. 취소 시 임시 파일을 정리하고 기존 프로젝트를 유지한다.
사용자가 고른 원본은 읽기 전용이며 JSON과 파생 캐시를 구분한다. 외부 프로젝트는 버전과 값 범위를 검사하고 모델 경로와 실행 코드를 받지 않는다. macOS는 CoreAudio, Windows는 PortAudio의 기본 장치를 쓴다.

0.1.3에서 UMX-L 분리 후 작업 스레드가 strings.py를 실행한다. 프로젝트의 선택 필드 strings.bass는 시작·끝(초), MIDI 음높이와 강도를, strings.chords는 시작·끝과 장·단화음 색인을 저장한다. 기존 4트랙 프로젝트를 열 때 이 필드만 없으면 자동 생성하고 드럼 편집은 유지한다. 별도 enhanced 설정에 따라 기본 트랙을 재가공하고 오디오, 파형, 커서 위치를 작업 완료 후 함께 전환한다. 취소 시 재생 트랙을 교체하지 않는다.

## 0.1.4 5트랙 프로젝트

mode 값 guitar는 CPU 전용이다. audio.separate가 UMX-L 처리 후 band_do.guitar를 호출한다. 기타를 Other에서 차감하고 모델 버전이 반영된 캐시에 다섯 PCM과 각각의 해시를 저장한다. 분석 작업자가 원래 반주와 분리음을 사용해 TAB을 생성한다. 기존 4트랙을 열어도 자동 변환하지 않는다. strings.guitar의 각 행은 시작 초, 끝 초, MIDI 음높이, 강도, 1부터 센 줄, 프렛이다. 프로젝트를 읽을 때 음높이 일치, 시간, 같은 줄 및 같은 음의 중첩을 검사한다. 동일 곡에서 0.1.3과 0.1.4의 저장본을 연속으로 다시 열어 드럼 편집 보존, 기타 음소거와 TAB, 42개 마커를 확인했다.

## 0.1.5 현재 곡 분리

project.expand_tracks는 기존 트랙을 모두 포함하는 4·5트랙으로만 변경한다. 기존 믹스와 프리셋을 확장하고 새 트랙은 음량 1, 음소거와 독주 해제로 시작한다. 이전 TAB과 코드는 분리 결과에서 다시 만든다. Qt는 성공 후에만 플레이어를 교체하며 편집 이력과 커서 위치를 유지한다. 캐시를 쓸 수 없고 UMX-L이 없거나 손상된 경우 ModelRequired를 받아 설치 선택지를 표시한다. 설치나 재시도 실패는 기존 문서를 바꾸지 않는다.
