# 조사
GitHub 메타데이터는 CANDIDATES.md, 선택 버전은 requirements.lock과 THIRD_PARTY_NOTICES.md 참조. 미선정 저장소의 설치와 플랫폼 지원은 보증하지 않는다.
[Open-Unmix](https://github.com/sigsep/open-unmix-pytorch) MIT와 [UMX-L](https://zenodo.org/records/5069601) CC BY-NC-SA 4.0을 분리한다. [Demucs](https://github.com/adefossez/demucs#license) 가중치는 원 저자의 불확실성 고지에 따라 제외한다. [Spleeter](https://github.com/deezer/spleeter/issues/957) 역시 가중치 조건을 확인하지 못했다.
드럼 전용 ADTOF의 공식 체크포인트를 사용한다. 별도 포팅 저장소의 코드와 변환 가중치는 사용하지 않는다. Basic Pitch는 음높이 기반이므로 드럼 분류 후보에서 제외한다. SciPy와 NumPy로 FFT·필터링을 구현해 librosa/JIT 의존을 피하고 Qt로 화면과 출력을 공유해 VexFlow용 웹 런타임을 줄인다.

## ADTOF

[원본 저장소의 전체 콘텐츠 라이선스 고지](https://github.com/MZehren/ADTOF/tree/b3968fb332f69b65ee07c089fc62f436503755db)와 해당 커밋에 포함된 Frame_RNN_adtofAll_0 데이터 파일을 확인했다. 저자는 M. Zehren, M. Alunno, P. Bientinesi다. 변경하지 않은 5,419,973바이트 가중치의 비상업용 재배포에 저작자와 출처, CC BY-NC-SA 4.0 고지와 라이선스 전문을 동봉한다. 개작 시 동일조건변경허락 의무가 있다. 별도 가중치 이용 조건이 생기면 업데이트 전 재검토한다.

`python scripts/fetch_adtof.py`로 models/adtof.json의 고정 URL과 SHA-256을 대조한다. 로드 직전과 번들 생성 시 재검사한다. 고정된 텐서 순서에 의존하므로 다른 버전을 적용할 때 TensorFlow와 출력 일치를 다시 확인한다. TensorFlow는 임시 검증용으로만 사용했다. PyTorch 2.8.0 CPU 및 macOS arm64는 로컬에서 실행했다. Windows는 미검증이다.

## 기타 모델 v1

추가 런타임 패키지는 없다. [NSynth 공식 자료](https://magenta.tensorflow.org/datasets/nsynth)의 CC BY 4.0과 저자 Engel 외 6인, 전처리 및 합성 변경을 THIRD_PARTY_NOTICES.md에 표시했다. 데이터 자체는 배포하지 않는다. scripts/train_guitar.py로 자체 학습한 모델의 배포 조건은 CC BY 4.0이다. UMX-L과 ADTOF는 계속 별도 비상업 조건이 있다. models/guitar.json의 SHA-256을 빌드와 추론에서 확인하며, 고정된 구조에 NumPy 배열만 읽고 pickle을 허용하지 않는다. Mac CPU에서만 확인했다.

개발용으로 다음과 같이 NSynth train의 앞부분에서 완전한 WAV 21,256개를 읽는다. 17,412개를 음역과 레벨 기준으로 골랐다. 그중 기타는 1,465개다. 모델이나 음원은 Git에 추가하지 않는다.

```sh
curl -fL --range 0-1750300000 https://storage.googleapis.com/download.magenta.tensorflow.org/datasets/nsynth/nsynth-train.jsonwav.tar.gz -o artifacts/prefix.gz
python -m scripts.prepare_nsynth artifacts/prefix.gz artifacts/train-notes
python -m scripts.train_guitar artifacts/train-notes artifacts/guitar-candidate.npz
```

준비 스크립트는 기록한 범위의 해시와 파일 길이를 검사하고 새 폴더에만 쓴다. 훈련은 seed 801, CPU 4스레드, 9,500회다. 수치 환경에 따라 재훈련 바이트가 달라질 수 있으므로 빌드에 사용하려면 독립 검증을 마친 가중치와 해당 해시·크기를 함께 관리한다. Mac 설치본의 models/guitar.npz가 기준 파일이다.
