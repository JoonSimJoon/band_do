# 빌드와 설치
사용자 설치는 README.md 참조. 루트에서 Python 3.12 환경을 활성화하고 requirements.lock을 설치한다. 실행은 python -m band_do다. UMX-L은 별도 설치하며 모델의 크기와 SHA-256은 models/manifest.json에 있다. 개인 연습용 6종 채보 빌드는 먼저 `python scripts/fetch_adtof.py`로 비상업용 ADTOF 체크포인트를 설치한다. scripts/build.py는 models/adtof.json의 SHA-256을 대조한 뒤 해당 파일을 포함한다. 가중치가 없는 소스 트리에서는 3종 DSP로 실행한다.

```sh
python -m ruff check .
python -m ruff format --check .
QT_QPA_PLATFORM=offscreen python -m pytest -q
BAND_MODELS=artifacts BAND_DEVICES=cpu,mps QT_QPA_PLATFORM=offscreen python -m pytest -q
python scripts/build.py
bash scripts/package_mac.sh
(cd artifacts && shasum -a 256 -c SHA256SUMS)
```

두 번째 검사는 네 개의 검증된 pth가 있는 Mac에서 실행한다. CPU 전용은 BAND_DEVICES=cpu로 둔다. 패키징은 기존 생성 디렉터리 artifacts/band_do와 앱을 재생성한다. Mac은 arm64 호스트에서 실행한다. PyInstaller가 Python과 Qt, libsndfile, PortAudio, PyTorch를 담는다. DMG는 app, Applications 링크, README와 고지를 포함한다. 서명 확인은 codesign --verify --deep --strict artifacts/band_do.app이다. Apple 개발자 ID와 공증은 별도다.

Windows는 x64 Python에서 python scripts/build.py 이후 Inno Setup 6의 ISCC.exe scripts/windows.iss를 실행한다. 사용자 프로그램 폴더 설치 방식이다. .github/workflows/release.yml은 workflow_dispatch로만 실행한다. Windows에서는 빌드와 설치 후 각각 --smoke-test를 실행하고 제거한다. 이번 작업에서 원격 실행이나 업로드는 하지 않았다.

## 0.1.1 macOS arm64 결과

`artifacts/band_do-0.1.1-macOS-arm64.dmg` SHA-256 `86b958cb64c5b77e7743af9f72b8d693d0f16a854ce92acce80a2f0bc4bfb23a`. 로컬 ad hoc 서명이다. hdiutil verify, SHA256SUMS, codesign 검증을 통과했다. 패키징 단계의 빠른 분리와 ADTOF 조합, 읽기 전용 마운트 후 임시 디렉터리로 복사한 앱의 `--smoke-test "$PWD/artifacts"`에서 UMX-L CPU와 ADTOF 조합을 확인했다. 생성한 MP3를 읽고 Qt 창 및 PDF, MIDI, MusicXML, WAV 출력을 검사했다.

## 0.1.2 macOS arm64 결과

`artifacts/band_do-0.1.2-macOS-arm64.dmg` SHA-256 `dc7ef1b85f9d0a97f6dba0558aea90bb64a472a5651cf109d116ea1ef518fd48`. 0.1.1과 동일한 빌드·마운트·임시 복사 절차에서 codesign, hdiutil, SHA-256, 빠른 분리와 UMX-L CPU 각각의 ADTOF 앱 진단을 통과했다. 서명은 ad hoc이며 Apple 공증과 Windows 검증은 진행하지 않았다.

## 0.1.3 macOS arm64

`artifacts/band_do-0.1.3-macOS-arm64.dmg` SHA-256 `8f07a3e00bd4931b5f1595a3b81e460fb40b764ffa5c181f0e8276a14890add2`. scripts/build.py와 scripts/package_mac.sh를 실행하고 체크섬, hdiutil verify 및 codesign 검사를 통과했다. DMG를 읽기 전용으로 마운트하고 임시 폴더에 복사한 앱에서 `--smoke-test "$PWD/artifacts"`로 UMX-L CPU, ADTOF, TAB 보기, 두 PDF, 베이스 WAV 등을 확인했다. 로컬 ad hoc 서명이며 Apple 공증과 Windows 실행은 미확인이다.

## 0.1.4 macOS arm64 결과

models/guitar.json의 크기와 SHA-256을 확인한 models/guitar.npz가 있어야 5트랙 모드가 표시된다. 소스에서 직접 준비할 경우 DEPENDENCIES.md의 훈련 절차를 참고한다. 검증한 설치본은 기타 모델과 ADTOF를 포함하고 UMX-L은 별도 설치한다. 모델은 Git에 포함하지 않으므로 별도 준비하지 않은 CI에는 기타 모델이 없다.

artifacts/band_do-0.1.4-macOS-arm64.dmg SHA-256 `a35c30c821b7120c750a5ddf8df9a7f32037d67c0c886cfa93e093097554e1e1`. scripts/build.py, scripts/package_mac.sh, hdiutil verify, 체크섬과 codesign 검사를 통과했다. 읽기 전용 마운트에서 복사한 앱으로 --smoke-test와 로컬 UMX-L 폴더를 지정해 CPU 5트랙, ADTOF, 두 TAB 보기, PDF, MIDI, WAV 내보내기를 확인했다. ad hoc 서명이며 Apple 공증 및 Windows 실행은 미확인이다.

## 0.1.5 macOS arm64 결과

2026-12-27에 모델 포함 회귀 검사 후 scripts/build.py와 scripts/package_mac.sh를 실행했다. 로컬 DMG의 SHA-256은 `d4091ad3610fc31f435cb0cc27781ac6511a8f1e21d5e382e807fcd898e202b2`다. hdiutil verify와 체크섬, codesign 검사를 통과했다. 읽기 전용 마운트에서 복사한 앱에 UMX-L 폴더를 지정해 5트랙, ADTOF, TAB, MIDI, WAV 출력을 확인했다. ad hoc 서명이고 Apple 공증과 Windows 설치는 미확인이다. Git에는 소스만 게시하며 설치본과 가중치는 포함하지 않는다.
