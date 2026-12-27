# 0.1.5 앱에서 현재 곡 확장

2026-12-27 Mac CPU. 동일한 288초 MP3로 빈 캐시에서 DSP 2트랙 분석 16.06초, 로컬 UMX-L 설치와 5트랙 전환 20.52초, 저장 후 캐시 재개 0.98초를 각각 한 번 측정했다. 5트랙을 더한 신호와 입력의 최대 절대 오차는 3.58e-7이다. 기타 722음이 생성됐다. 기존 2트랙에서 얻은 드럼 1,449타를 그대로 유지했다. 드럼을 새로 검출한 이전 5트랙 실험과 비교해 정확도를 판단할 수 없다.

# 0.1.4 약한 스네어와 기타 검증

2026-12-21, Apple Silicon CPU, 44.1 kHz 스테레오. 원본은 로컬에서만 처리했다.

## 스네어

[Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove)의 드럼 오디오와 MIDI를 1회씩만 대응시켰다. MIDI 강도 50 이하를 약한 스네어로 센다. 기존 결과를 복원하는 v013과 현재 adtof를 같은 순서로 비교했다. 이전 평가의 18개와 이번에 새로 고른 24개가 서로 겹치지 않고 개발에 사용한 오디오와도 MIDI 해시가 다르다. 새 묶음은 GMD train 중 기존 대상과 같은 파일 이름을 제외하고 8~65초 구간에서 선택했다. 약음·라이드·크래시가 많은 곡을 각 8개씩 골랐으므로 일반적인 음악의 무작위 표본으로 볼 수 없다. 과거 ADTOF 학습 자료와의 독립성은 확인하지 못했다.

|자료|허용 오차|약음 일치|전체 스네어 TP|오검출|스네어 F1|크래시 F1|
|---|---|---|---|---|---|---|
|이전 18개|25 ms|675 → 686 / 1,077|2,060 → 2,072|17 → 17|.897 → .900|.878 유지|
|이전 18개|50 ms|684 → 695 / 1,077|2,066 → 2,078|11 → 11|.900 → .902|.887 유지|
|새 24개|25 ms|181 → 195 / 431|1,418 → 1,435|21 → 21|.896 → .902|.860 유지|
|새 24개|50 ms|197 → 211 / 431|1,425 → 1,442|14 → 14|.901 → .907|.879 유지|

```sh
python -m scripts.evaluate --engine resonance $(find artifacts/refine/check -name '*.wav' | sort)
python -m scripts.evaluate --engine resonance $(find artifacts/v4/holdout -name '*.wav' | sort)
```

## 기타 분리와 TAB

[NSynth](https://magenta.tensorflow.org/datasets/nsynth)의 train 일부로 자체 학습했다. 3프레임 모델과 5프레임 모델, 좌우 배치와 배음 가중치를 바꾸어 비교했다. 5프레임은 원래 반주와 분리음을 함께 대조한다. 조정 중 valid와 test에서 seed 1007로 만든 합성을 사용했고, 아래는 같은 두 분할에서 새로운 seed 7921로 섞은 결과다. 가중치 학습과는 분리되지만, 독립적인 실연 검증은 아니다.

각 분할에서 0.8초 구간 96개에 기타 1~3음과 건반·오르간·현악·타악·리드 중 한 악기를 같은 에너지로 합성하고 좌우 위치를 달리했다. 반주를 기타와 잔여음으로 나누는 단계만 측정했다. 이 자료의 개별 음높이는 192개다. 고정 시점은 각 구간 시작 280 ms 뒤의 음 집합이며, 시작음은 같은 MIDI 음높이에 시작 시각까지 일대일로 대조했다. 모델 출력 점수와 실제 연주자의 운지 정확도는 이 표의 지표가 아니다.

|자료|SI-SDR 입력 → 분리|고정 시점 F1 독립 → 분리|50 ms 시작음 F1 독립 → 분리|100 ms 시작음 F1 독립 → 분리|
|---|---|---|---|---|
|valid|0.041 → 0.589 dB|.779 → .649|.655 → .480|.709 → .537|
|test|0.0005 → 0.675 dB|.831 → .708|.622 → .527|.694 → .564|

test 분리 후 50 ms 기준 TP 116, FP 132, FN 76이다. SI-SDR은 스테레오 전 구간을 한 벡터로 투영해 구했다. 분리 이득은 작으며 악기 소리가 남는다. test 고정 시점은 TP 131, FP 47, FN 61이다. 원래 연주의 코드와 줄·프렛은 평가 자료에 없다.

```sh
python -m scripts.evaluate_guitar artifacts/v4/data/nsynth-valid/audio --seed 7921
python -m scripts.evaluate_guitar artifacts/v4/data/nsynth-test/audio --seed 7921
```

## 같은 MP3 전곡

4분 48.287초, 80 BPM, 4/4, 96마디. 새 분석 26.131초와 저장 후 캐시 재개 1.071초, 추가 강화 4.89초를 각각 한 번 측정했다. 드럼 PCM은 이전 버전과 동일했다. 기존 1,332타에 약한 스네어 후보 41개가 추가됐다. 기타 722음, 베이스 571음, 기타 코드 추정 118구간이다. 기타와 잔여 반주의 합은 종전 Other와 최대 절대 오차 2.98e-8, 전체 재합성 오차 3.58e-7이다. 이는 트랙 합산을 검증한 결과다. 실제 곡의 정답 스템이나 악보와 대조하지 못했으며, 청감 평가는 하지 않았다.

<details><summary>추가 GMD 24개 경로</summary>

```
drummer10/session1/6_jazz-swing_215_beat_4-4.wav
drummer10/session1/8_jazz-swing_215_beat_4-4.wav
drummer3/session1/35_rock_120_beat_4-4.wav
drummer3/session1/4_rock_105_beat_4-4.wav
drummer3/session1/6_rock_105_beat_4-4.wav
drummer3/session2/13_rock_100_beat_4-4.wav
drummer3/session2/15_rock_100_beat_4-4.wav
drummer3/session2/22_rock_92_beat_4-4.wav
drummer3/session2/37_rock_92_beat_4-4.wav
drummer3/session2/43_rock_110_beat_4-4.wav
drummer4/session1/1_rock_87_beat_4-4.wav
drummer5/session2/13_rock_140_beat_4-4.wav
drummer7/session1/11_rock_93_beat_4-4.wav
drummer7/session2/103_pop_132_beat_4-4.wav
drummer7/session2/104_pop_132_beat_4-4.wav
drummer7/session2/1_rock_120_beat_4-4.wav
drummer7/session2/63_soul-motown_148_beat_4-4.wav
drummer7/session2/6_rock_120_beat_4-4.wav
drummer7/session2/97_pop_142_beat_4-4.wav
drummer7/session3/159_soul_98_beat_4-4.wav
drummer7/session3/49_funk_112_beat_4-4.wav
drummer9/session1/1_rock_100_beat_4-4.wav
drummer9/session1/22_rock_120_beat_4-4.wav
drummer9/session1/2_rock_100_beat_4-4.wav
```
</details>

# 측정 범위
Apple Silicon, macOS 26.7.3, Python 3.12, torch 2.8.0. tests/test_audio.py의 직접 만든 4초 드럼 MP3를 UMX-L로 분리했다. CPU와 MPS 모두 네 stem의 합이 입력에 절대 허용오차 2e-5인 allclose를 통과했다. 드럼 peak 0.73764, bass 0.00336, other 0.01641, vocals 0.03283. 재합성 일치는 개별 분리 품질을 보장하지 않는다. 실곡 SI-SDR 미측정.

tests/test_drums.py에서 직접 합성한 8초 스테레오 PCM을 DSP로 검출했다. 악기별 가장 가까운 미사용 이벤트를 대응시켰다. 25 및 50 ms 결과가 같았다.

|악기|TP|FP|FN|정밀도/재현율/F1|평균 절대 오차|
|---|---|---|---|---|---|
|킥|8|0|0|1/1/1|2.45 ms|
|스네어|8|0|0|1/1/1|5.05 ms|
|하이햇|31|0|0|1/1/1|1.32 ms|

두 악기 동시 타격 16/16. 이 신호는 알고리즘 조정에도 사용했다. 실제 녹음이나 독립 데이터에 대한 성적은 아니다.

## 사람의 드럼 연주

Google LLC의 [Groove MIDI Dataset v1.0.0](https://magenta.tensorflow.org/datasets/groove), CC BY 4.0. Gillick 등, Learning to Groove with Inverse Sequence Transformations (2019). 원격 ZIP에서 아래 WAV와 해당 MIDI만 읽었다. 데이터는 Git과 설치 파일에 포함하지 않는다. 드럼 단독 입력으로 평가했다. 실제 밴드 믹스에서 분리한 뒤의 품질은 별도 평가가 필요하다.

조정용 파일은 1_rock_90_beat_4-4, 3_rock_80_beat_6-8, 8_rock_135_beat_4-4다. 대역 간 에너지 비교와 악기별 임곗값을 추가했다. 50 ms F1은 킥 0.911 유지, 스네어 0.570 → 0.720, 하이햇 0.618 → 0.751이다. BPM은 90.23, 160.92, 134.83으로 두 번째 곡에서 두 배 오차가 났다.

아래는 조정 후 따로 받은 117_rock_95_beat_4-4, 119_rock_95_beat_4-4, 53_rock_135_beat_4-4 세 파일의 합산 결과다. 추정 BPM은 95.24, 95.05, 134.83이다. 스네어는 림 타격을, 하이햇은 개폐·페달 변형을 포함한다. 정답을 시간순으로 순회해 가장 가까운 동일 악기 예측 하나를 소모한다.

|악기|허용 ms|TP|FP|FN|정밀도|재현율|F1|대응 MAE ms|
|---|---|---|---|---|---|---|---|---|
|킥|25, 50|104|11|38|.904|.732|.809|6.290|
|스네어|25|126|43|30|.746|.808|.775|2.995|
|스네어|50|129|40|27|.763|.827|.794|3.715|
|하이햇|25|107|166|91|.392|.540|.454|5.521|
|하이햇|50|111|162|87|.407|.561|.471|6.561|

재현은 같은 폴더에 같은 이름의 MIDI와 WAV를 두고 `python -m scripts.evaluate artifacts/{117,119,53}_*.wav`를 실행한다. [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd)는 오디오 포함 90 GB여서 내려받지 않았다. ENST와 MDB는 이번 검증에 쓰지 않았다.

## 성능

`python -m scripts.benchmark --models artifacts`로 180초 합성 MP3, CPU, 캐시 없이 1회 측정했다. 분리와 디코딩·캐시 기록 8.721초, 드럼 검출 0.242초, 프로세스 최대 RSS 1350.625 MiB다. 기본 CoreAudio 출력 장치를 음소거한 믹스로 열어 play() 반환까지 99.92 ms를 측정했다. 실제 소리 도달 시간은 별개다. 180초 길이의 콜백 반복 테스트에서 0.1초 구간을 1800회 이어 붙인 참조와 샘플이 일치했다. 앱 시작, CPU 점유율, VRAM, 실제 스피커와 악보 커서 간 오차, 탐색 지연은 미측정이다.

## 0.1.1 자동 채보 비교

위의 록 6개는 모두 이번 개발에 사용했다. 이 6개에서 킥·스네어·하이햇 합산 F1은 허용 오차 25 ms에서 0.715 → 0.883, 50 ms에서 0.727 → 0.886이다. 아래 표는 추가로 선정한 Groove MIDI Dataset v1.0.0 연주 12개 결과다. 연주별로 정답과 예측을 일대일 대응시키고 TP·FP·FN을 합쳐 micro F1을 계산했다. 공개 모델의 사전 학습 자료와 중복 여부는 확인하지 않았다. 모두 드럼 단독 녹음이다.

|악기|DSP F1 25 / 50 ms|ADTOF F1 25 / 50 ms|ADTOF 정밀도 / 재현율 50 ms|ADTOF TP / FP / FN 50 ms|
|---|---|---|---|---|
|킥|.926 / .926|.925 / .936|.988 / .889|330 / 4 / 41|
|스네어|.540 / .540|.796 / .796|.997 / .662|386 / 1 / 197|
|하이햇|.702 / .706|.923 / .930|.983 / .882|808 / 14 / 108|
|공통 3종 합산|.695 / .697|.887 / .893|.988 / .815|1524 / 19 / 346|
|탐|미지원|.977 / .977|.987 / .967|148 / 2 / 5|
|심벌|미지원|.924 / .935|.943 / .927|166 / 10 / 13|

공통 3종의 50 ms DSP 결과는 TP 1361, FP 675, FN 509다. 대응한 타격의 시각 평균 절대 오차는 DSP 5.710 ms, ADTOF 보정 전 8.850 ms, 보정 후 5.799 ms다. 대응 집합은 서로 다르다. 스네어 누락, 25 ms 킥 F1 및 50 ms 킥 재현율은 추가 개선 대상이다. 추가 12개 중 11개가 표기 템포와 1 BPM 이내였다. 38_hiphop_100은 137.61 BPM이었고 개발용 6/8 80 BPM은 159.83 BPM이었다.

### 재현

`python scripts/fetch_adtof.py` 실행 후 다음 12개 WAV와 같은 경로의 MID를 준비한다. 두 팝 연주의 원래 파일명이 같으므로 각 하위 폴더를 유지한다. 아래는 GMD의 groove 폴더 기준이며 확장자를 생략했다.

```text
drummer9/session1/7_rock_100_beat_4-4
drummer9/session1/26_rock_90_beat_4-4
drummer7/session3/48_funk_112_beat_4-4
drummer7/session2/77_funk_100_beat_4-4
drummer8/eval_session/7_pop-groove7_138_beat_4-4
drummer1/eval_session/7_pop-groove7_138_beat_4-4
drummer3/session1/16_jazz_120_beat_4-4
drummer3/session1/22_jazz_120_beat_4-4
drummer7/session1/18_hiphop_100_beat_4-4
drummer7/session1/38_hiphop_100_beat_4-4
drummer7/session3/130_soul_105_beat_4-4
drummer7/session3/131_soul_105_beat_4-4
```

선택한 12쌍만 있는 폴더에서 `python -m scripts.evaluate --engine both artifacts/groove/*/*/*.wav`로 비교한다. 이번 로컬 기록은 artifacts/adt-eval/generalization.log에 있다. 같은 이름의 팝 두 쌍은 1-pop, 8-pop으로 구분했다.

## 0.1.2 약한 스네어와 라이드·크래시 평가

[Google Groove MIDI Dataset 1.0.0](https://magenta.tensorflow.org/datasets/groove)의 전자 드럼 오디오와 정답 MIDI를 사용했다. 기존 록 6개와 이전 비교용 12개는 이번 조정에 사용했다. 새 평가용 18개는 공식 validation/test 중 5–70초 길이이며 기존 파일명과 겹치지 않는 연주다. 정답 크래시, 라이드, 약한 스네어가 많은 순으로 중복 없이 6개씩 선정했다. 특정 타격이 많은 연주에 치우친 표본이다. 사전 학습 자료와 중복 여부는 미확인이다.

스네어 37·38·40을 강도에 관계없이 먼저 일대일 매칭하고, 정답 MIDI 강도 50 이하의 재현율을 별도로 계산했다. 라이드 51·53·59 및 크래시 49·52·55·57은 각각 독립적으로 매칭했다. 공식 TD-11 분류에 맞게 58번은 탐 림으로 수정했다. 0.1.1은 일반 심벌만 검출하므로 세부 분류 F1은 미지원이다. 아래 정밀도, 재현율 및 타격 수는 50 ms 기준이다.

|항목|F1 25 ms|F1 50 ms|정밀도|재현율|TP / FP / FN|
|---|---:|---:|---:|---:|---|
|기존 스네어|.783|.785|.993|.649|1276 / 9 / 690|
|새 스네어|.821|.827|.966|.723|1422 / 50 / 544|
|라이드|.820|.841|.897|.792|1014 / 117 / 266|
|크래시|.699|.708|.649|.779|74 / 40 / 21|
|기존 킥·스네어·하이햇 합산|.809|.821|.984|.704|3600 / 58 / 1515|
|새 킥·스네어·하이햇 합산|.823|.836|.974|.732|3746 / 99 / 1369|

약한 스네어 906타 중 25 ms 기준 266 → 380타, 50 ms 기준 271 → 392타가 일치했다. 후자의 재현율은 29.9%에서 43.3%로 증가했다. 전체 스네어 오검출도 41타 늘었다. 크래시의 오검출과 여전히 누락되는 작은 스네어가 주요 한계다. 이전 비교용 12개에서 스네어 F1은 .796 → .884, 약한 스네어 검출은 83/271 → 160/271, 공통 3종 F1은 .893 → .917이었다.

### 재현 절차

모델을 준비한 뒤 아래 경로의 WAV와 같은 이름의 MID를 artifacts/detail/holdout 아래에 둔다. 저장소 루트에서 `python -m scripts.evaluate --engine compare artifacts/detail/holdout/*/*/*.wav`를 실행한다. previous는 0.1.1의 단일 추론과 기존 임곗값, adtof는 새 방식이다. 두 방식에 같은 정답과 매칭 규칙을 적용했다.

```text
drummer1/eval_session/1_funk-groove1_138_beat_4-4.wav
drummer1/eval_session/2_funk-groove2_105_beat_4-4.wav
drummer1/eval_session/3_soul-groove3_86_beat_4-4.wav
drummer1/session1/38_latin-samba_116_beat_4-4.wav
drummer4/session1/2_jazz_158_beat_4-4.wav
drummer5/eval_session/10_soul-groove10_102_beat_4-4.wav
drummer5/eval_session/1_funk-groove1_138_beat_4-4.wav
drummer5/eval_session/2_funk-groove2_105_beat_4-4.wav
drummer6/session1/4_rock_80_beat_6-8.wav
drummer7/eval_session/1_funk-groove1_138_beat_4-4.wav
drummer7/session1/14_jazz_100_beat_4-4.wav
drummer7/session2/100_pop_142_beat_4-4.wav
drummer7/session2/113_jazz-fusion_96_beat_4-4.wav
drummer7/session2/14_rock_95_beat_4-4.wav
drummer7/session2/46_rock_135_beat_4-4.wav
drummer7/session3/133_soul_105_beat_4-4.wav
drummer7/session3/22_pop-soft_83_beat_4-4.wav
drummer9/session1/24_rock_90_beat_4-4.wav
```

## 0.1.3 반복 평가

[Groove MIDI Dataset v1.0.0](https://magenta.tensorflow.org/datasets/groove) 전자 드럼 음원과 정답 MIDI 72쌍을 사용했다. 0.1.2에서 사용한 18개와 추가 세 묶음이 각각 18개다. 72개 MIDI의 SHA-256은 모두 다르다. 오디오나 모델은 저장소에 추가하지 않았다. 아래의 54개는 분석과 조정에 사용했으며 최종 18개는 설정 확정 때까지 사용하지 않았다. 추가 표본은 라이드·크래시·약한 스네어가 많은 파일을 우선 선정했다. 최종 18개는 GMD 공식 train 분할에 속한다. band_do에서의 설정 조정과 별도로 사전학습 모델의 훈련 데이터와 겹치는지는 미확인이다.

1. 이전 18개에서 잘못 추가된 약한 스네어 41타 중 27타가 심벌 근처에 있었다. 140–345 Hz의 몸통 성분과 중고역 대비를 비교했다. 모든 임곗값을 낮추는 방식은 추가 오검출이 늘어 제외했다.
2. 크래시의 56 ms 부근과 긴 잔향을 함께 비교하고 킥 동시 타격을 보조 근거로 사용했다. 이전 18개에서 크래시 F1은 .708 → .827이었다. 추가 묶음 중 연속 크래시가 많은 18개에서 .644 → .624로 떨어졌다.
3. 킥이 없어도 강한 심벌 타격 후 56 ms까지 3 dB 이내로 유지되면 긴 잔향도 반영했다. 위 두 묶음의 최종 크래시 F1은 .811과 .677이다. 기존 심벌 검출 임계치를 0.30에서 0.22 및 0.16으로 낮추는 실험에서는 추가 오분류가 발생해 검출 임계치는 유지했다. 최종 비교는 0.1.2와 동일한 모델, 일대일 대응 및 강도 50 이하의 약한 스네어 기준을 사용했다.

|대상|지표|0.1.2|0.1.3|
|---|---|---:|---:|
|이전 18개|스네어 오검출 / F1|50 / .827|9 / .834|
|이전 18개|크래시 오검출 / F1|40 / .708|15 / .811|
|전체 72개, 조정 자료 포함|스네어 TP / FP / FN|5410 / 137 / 1629|5378 / 77 / 1661|
|전체 72개, 조정 자료 포함|스네어 F1|.860|.861|
|전체 72개, 조정 자료 포함|크래시 TP / FP / FN|324 / 100 / 168|327 / 43 / 165|
|전체 72개, 조정 자료 포함|크래시 F1|.707|.759|
|전체 72개, 조정 자료 포함|라이드 F1|.866|.874|

위 표의 허용 오차는 50 ms다. 109_rock_95에서 MIDI 끝과 오디오 길이에 1초 이상 차이가 나고 타격열의 시간 차이도 관찰했다. 파일을 임의로 제외하거나 정답을 이동하지 않았다. 아래는 최종 검증용 18개 결과다.

|악기|25 ms F1 전 → 후|50 ms F1 전 → 후|50 ms 정밀도 전 → 후|50 ms 재현율 전 → 후|50 ms 오검출 전 → 후|
|---|---|---|---|---|---|
|스네어|.899 → .897|.902 → .900|.993 → .995|.826 → .821|15 → 11|
|라이드|.868 → .871|.873 → .876|.917 → .916|.833 → .840|106 → 108|
|크래시|.828 → .878|.836 → .887|.836 → .933|.836 → .845|19 → 7|

최종 약한 스네어는 1077타 중 25 ms에서 687 → 675타, 50 ms에서 696 → 684타를 찾았다. 스네어 오검출을 줄이면서 일부 실제 약음도 잃었다.

### 실행

아래 파일과 동일한 이름의 MIDI를 각 폴더에 둔다. 이전 18개는 0.1.2 목록을 사용한다. 같은 Python 3.12 환경에서 다음을 실행한다.

```sh
for folder in detail/holdout refine/eval refine/blind refine/check
do
  python -m scripts.evaluate --engine refine artifacts/"$folder"/*/*/*.wav
done
```

`v012`와 `adtof`가 각각 변경 전후다. 마지막 refine/check만 최종 검증용이다.

```text
refine/eval/drummer1/eval_session/5_funk-groove5_84_beat_4-4.wav
refine/eval/drummer1/eval_session/6_hiphop-groove6_87_beat_4-4.wav
refine/eval/drummer1/session1/145_latin-brazilian-baiao_95_beat_4-4.wav
refine/eval/drummer3/session1/11_rock_120_beat_4-4.wav
refine/eval/drummer3/session1/15_jazz_120_beat_4-4.wav
refine/eval/drummer3/session2/11_rock_100_beat_4-4.wav
refine/eval/drummer3/session2/25_hiphop_92_beat_4-4.wav
refine/eval/drummer3/session2/35_rock_92_beat_4-4.wav
refine/eval/drummer5/eval_session/4_soul-groove4_80_beat_4-4.wav
refine/eval/drummer5/eval_session/5_funk-groove5_84_beat_4-4.wav
refine/eval/drummer5/eval_session/9_soul-groove9_105_beat_4-4.wav
refine/eval/drummer7/eval_session/5_funk-groove5_84_beat_4-4.wav
refine/eval/drummer7/session1/16_hiphop_100_beat_4-4.wav
refine/eval/drummer7/session2/112_jazz-fusion_96_beat_4-4.wav
refine/eval/drummer7/session2/114_jazz-fusion_96_beat_4-4.wav
refine/eval/drummer7/session3/109_rock_95_beat_4-4.wav
refine/eval/drummer9/session1/12_rock_100_beat_4-4.wav
refine/eval/drummer9/session1/3_rock_100_beat_4-4.wav
refine/blind/drummer10/session1/4_jazz-swing_215_beat_4-4.wav
refine/blind/drummer3/session1/12_rock_120_beat_4-4.wav
refine/blind/drummer3/session1/20_rock_120_beat_4-4.wav
refine/blind/drummer3/session1/5_rock_105_beat_4-4.wav
refine/blind/drummer3/session2/24_rock_92_beat_4-4.wav
refine/blind/drummer3/session2/29_rock_92_beat_4-4.wav
refine/blind/drummer4/session1/3_jazz-klezmer_152_beat_4-4.wav
refine/blind/drummer5/session2/20_latin-brazilian-ijexa_108_beat_4-4.wav
refine/blind/drummer7/session1/39_hiphop_100_beat_4-4.wav
refine/blind/drummer7/session2/101_pop_142_beat_4-4.wav
refine/blind/drummer7/session2/108_soul-motown_104_beat_4-4.wav
refine/blind/drummer7/session2/24_rock_118_beat_4-4.wav
refine/blind/drummer7/session2/26_rock_118_beat_4-4.wav
refine/blind/drummer7/session2/79_funk_100_beat_4-4.wav
refine/blind/drummer7/session3/64_funk_112_beat_4-4.wav
refine/blind/drummer7/session3/91_neworleans-funk_93_beat_4-4.wav
refine/blind/drummer9/session1/13_rock_120_beat_4-4.wav
refine/blind/drummer9/session1/28_rock_90_beat_4-4.wav
refine/check/drummer1/session1/75_jazz_125_beat_4-4.wav
refine/check/drummer1/session1/81_dance-breakbeat_170_beat_4-4.wav
refine/check/drummer10/session1/3_jazz-swing_215_beat_4-4.wav
refine/check/drummer10/session1/5_jazz-swing_215_beat_4-4.wav
refine/check/drummer3/session2/16_rock_100_beat_4-4.wav
refine/check/drummer3/session2/26_hiphop_92_beat_4-4.wav
refine/check/drummer5/session1/10_latin-brazilian-sambareggae_96_beat_4-4.wav
refine/check/drummer5/session2/18_latin-brazilian-samba_93_beat_4-4.wav
refine/check/drummer5/session2/2_latin-brazilian_101_beat_4-4.wav
refine/check/drummer7/session1/12_funk_102_beat_4-4.wav
refine/check/drummer7/session2/115_jazz-fusion_96_beat_4-4.wav
refine/check/drummer7/session3/106_hiphop_70_beat_4-4.wav
refine/check/drummer7/session3/129_rock_93_beat_4-4.wav
refine/check/drummer7/session3/150_soul_105_beat_4-4.wav
refine/check/drummer7/session3/38_hiphop_67_beat_4-4.wav
refine/check/drummer7/session3/46_rock-indie_63_beat_4-4.wav
refine/check/drummer9/session1/23_rock_120_beat_4-4.wav
refine/check/drummer9/session1/30_rock_90_beat_4-4.wav
```
