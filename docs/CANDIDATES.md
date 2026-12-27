# 후보 조사

2026-12-21 최초 GitHub REST 저장소 및 releases/latest 응답. 두 번째 요청 중 속도 제한이 걸려 첫 응답을 기준으로 정리했다. push 날짜는 보안 보증이 아니며 SPDX가 불명확한 후보는 채택하지 않았다. 원 저장소 목록은 REQUEST.md 6절에 있다.

|저장소|최근 push|release|코드 SPDX|
|---|---|---|---|
|adefossez/demucs|2026-10-26|미확인|MIT|
|nomadkaraoke/python-audio-separator|2026-12-14|v0.49.1|MIT|
|stemrollerapp/stemroller|2026-06-30|3.1.1|NOASSERTION|
|Anjok07/ultimatevocalremovergui|2026-12-18|v6.0.3|NOASSERTION|
|Music-and-Culture-Technology-Lab/omnizart|2026-05-31|v0.6.3|MIT|
|spotify/basic-pitch|2025-11-13|v0.4.0|Apache-2.0|
|magenta/magenta (보관됨)|2026-01-06|v2.1.4|Apache-2.0|
|librosa/librosa|2026-12-18|1.1.0|ISC|
|aubio/aubio|2026-04-10|0.4.9|GPL-3.0|
|MTG/essentia|2026-12-18|v2.0.1|AGPL-3.0|
|cutterbl/SoundTouchJS|2026-08-03|v2.1.1|NOASSERTION|
|cuthbertLab/music21|2026-12-20|v10.5.2|BSD-3-Clause|
|0xfe/vexflow|2025-03-05|4.2.6|NOASSERTION|
|opensheetmusicdisplay/opensheetmusicdisplay|2026-12-02|3.0.0|BSD-3-Clause|
|rism-digital/verovio|2026-12-20|version-6.4.1|LGPL-3.0|
|musescore/MuseScore|2026-12-20|v4.7.8|NOASSERTION|
|tauri-apps/tauri|2026-12-20|tauri-driver-v3.0.0-alpha.2|Apache-2.0|
|naomiaro/waveform-playlist|2026-12-19|v18.0.0|MIT|
|katspaugh/wavesurfer.js|2026-12-19|8.1.2|BSD-3-Clause|
|pkalogiros/AudioMass|2026-08-20|미확인|NOASSERTION|
|Gerschwin/steminize|2026-10-28|미확인|MIT|
|njoneja/shredlab|2026-11-19|v0.8.0|GPL-3.0|
|sigsep/open-unmix-pytorch|2024-06-17|v1.3.0|MIT|
|CPJKU/madmom|2026-03-20|v0.16.1|NOASSERTION|
|deezer/spleeter|2026-10-28|v2.3.0|MIT|

설치 실험은 채택 경로와 ONNX Runtime에 한정했다. ONNX Runtime에서 CPU와 CoreML 공급자를 확인했으나 Demucs 원본 가중치 조건 때문에 앱에 넣지 않았다. 드럼 전용 ADTOF와 ADTLib는 각각 포팅 가중치 사용 허가와 TensorFlow·madmom 의존 때문에 보류했다.
