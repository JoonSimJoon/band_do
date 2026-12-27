"""Local frame-based ADTOF inference. See THIRD_PARTY_NOTICES.md for attribution."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy import fft, ndimage, signal

import models

from .audio import RATE
from .detail import classify_cymbals, recover_snares, resonant_snares
from .drums import event

MANIFEST = json.loads(Path(models.__file__).with_name("adtof.json").read_text())
FILENAME = MANIFEST["downloadURL"].split("/")[-1]
BUNDLED = Path(models.__file__).with_name(FILENAME)
HOP = RATE // 100
WINDOW = 2048


def verified(path):
    with Path(path).open("rb") as f:
        data = f.read(MANIFEST["estimatedSize"] + 1)
    if hashlib.sha256(data).hexdigest() != MANIFEST["sha256"]:
        raise ValueError(
            "ADTOF 가중치 검증 실패 · 모델을 다시 설치하거나 DSP를 선택하세요."
        )
    return data


def network(path):
    """The pinned TF checkpoint stores consecutive little-endian float32 tensors.
    Only the 44 inference tensors are read. No executable deserialization.
    """
    import torch
    from torch import nn

    data = verified(path)
    offset = 0

    def read(*shape):
        nonlocal offset
        size = math.prod(shape)
        a = np.frombuffer(data, dtype="<f4", count=size, offset=offset).copy()
        offset += size * 4
        return torch.from_numpy(a.reshape(shape))

    classifier = nn.Linear(120, 5)
    classifier.weight.data.copy_(read(120, 5).T)
    classifier.bias.data.copy_(read(5))
    offset = 2444
    layers = []
    for i, (cin, cout) in enumerate([(1, 32), (32, 32), (32, 64), (64, 64)]):
        conv = nn.Conv2d(cin, cout, 3, padding=1)
        conv.weight.data.copy_(read(3, 3, cin, cout).permute(3, 2, 0, 1))
        conv.bias.data.copy_(read(cout))
        norm = nn.BatchNorm2d(cout, eps=0.001)
        for t in (norm.weight, norm.bias, norm.running_mean, norm.running_var):
            t.data.copy_(read(cout))
        layers.extend([conv, nn.ReLU(), norm])
        if i in (1, 3):
            layers.append(nn.MaxPool2d((1, 3), padding=(0, int(i == 3))))
    gru = nn.GRU(640, 60, num_layers=3, batch_first=True, bidirectional=True)

    def gates(t):
        # Keras gate order z,r,h → PyTorch r,z,h.
        z, r, h = t.chunk(3, dim=-1)
        return torch.cat((r, z, h), dim=-1)

    params = {}
    for layer, width in enumerate([640, 120, 120]):
        for suffix in ("", "_reverse"):
            tag = f"_l{layer}{suffix}"
            params["weight_ih" + tag] = gates(read(width, 180)).T
            params["weight_hh" + tag] = gates(read(60, 180)).T
            params["bias_ih" + tag], params["bias_hh" + tag] = gates(read(2, 180))
    if offset != 1800524:
        raise ValueError("ADTOF tensor layout")
    gru.load_state_dict(params)
    cnn = nn.Sequential(*layers).eval()
    gru.eval()

    @torch.inference_mode()
    def infer(spec):
        x = cnn(torch.from_numpy(spec)[None, None])
        hidden, _ = gru(x.permute(0, 2, 3, 1).flatten(2))
        return classifier(hidden[0]).sigmoid().numpy()

    return infer


def filters():
    # Nearest distinct FFT bins at one semitone intervals, unit-area triangles.
    freq = 440 * 2 ** (np.arange(-60, 70) / 12)
    edges = np.unique(
        np.rint(freq[(freq >= 20) & (freq <= 20000)] * WINDOW / RATE).astype(int)
    )
    bank = np.zeros((WINDOW // 2 + 1, len(edges) - 2), np.float32)
    for i, (a, b, c) in enumerate(zip(edges[:-2], edges[1:-1], edges[2:], strict=True)):
        bank[a:c, i] = np.interp(np.arange(a, c), [a, b, c], [0.0, 1.0, 0.0])
    return bank / bank.sum(axis=0)


def activations(x, path, progress, *, detail=False):
    import torch

    torch.set_num_threads(min(4, torch.get_num_threads()))
    infer = network(path)
    samples = np.pad(x.mean(axis=1, dtype=np.float32), WINDOW // 2)
    frames = np.lib.stride_tricks.sliding_window_view(samples, WINDOW)[::HOP][
        : math.ceil(len(x) / HOP)
    ]
    window = np.hanning(WINDOW).astype(np.float32)
    bank = filters()
    output = np.empty((len(frames), 5), np.float32)
    if detail:
        snare = np.empty(len(frames), np.float32)
        snare_index = MANIFEST["classes"].index("snare")
    for start in range(0, len(frames), 2000):
        progress("ADTOF · 드럼 채보", start / len(frames))
        lo = max(0, start - 300)
        end = min(start + 2000, len(frames))
        magnitude = np.abs(fft.rfft(frames[lo : end + 300] * window))
        energy = magnitude @ bank
        core = slice(start - lo, end - lo)
        output[start:end] = infer(np.log10(1 + energy))[core]
        if detail:
            progress("약한 스네어 확인", (start + end) / (2 * len(frames)))
            boosted = infer(np.log10(1 + 4 * energy))[core, snare_index]
            snare[start:end] = (output[start:end, snare_index] + boosted) / 2
    if not np.isfinite(output).all():
        raise ValueError("ADTOF 출력 오류")
    if detail:
        if not np.isfinite(snare).all():
            raise ValueError("스네어 출력 오류")
        return output, snare
    return output


# Median early onset bias in seconds, measured on the six rock development clips.
ONSET_CORRECTION = {
    "kick": 0.006,
    "snare": 0.008,
    "tom": 0.008,
    "hat": 0.005,
    "cymbal": 0.010,
}


def pick(scores, duration):
    hits = []
    for name, curve, threshold in zip(
        MANIFEST["classes"], scores.T, MANIFEST["thresholds"], strict=True
    ):
        background = ndimage.uniform_filter1d(curve, size=12, origin=4, mode="constant")
        peaks = signal.find_peaks(np.r_[0, curve, 0], distance=4)[0] - 1
        for i in peaks:
            if curve[i] < background[i] + threshold:
                continue
            strength = float(curve[i])
            hit = event(
                name,
                min(
                    float(i) / 100 + ONSET_CORRECTION[name],
                    max(0.0, duration - 1 / RATE),
                ),
                strength,
                round(25 + 99 * strength**0.5),
                "adtof",
            )
            hit["durationTicks"] = 240
            hits.append(hit)
    return sorted(hits, key=lambda e: e["onsetSeconds"])


def detect(
    x,
    path=BUNDLED,
    progress=lambda *_: None,
    *,
    detail=True,
    refine=True,
    resonance=True,
):
    if len(x) == 0:
        return []
    duration = len(x) / RATE
    if not detail:
        return pick(activations(x, path, progress), duration)
    scores, snare = activations(x, path, progress, detail=True)
    hits = pick(scores, duration)
    recover_snares(
        hits, snare, duration, ONSET_CORRECTION["snare"], audio=x if refine else None
    )
    if refine and resonance:
        resonant_snares(hits, snare, x, progress)
    progress("라이드·크래시 구분", 0.99)
    classify_cymbals(hits, x, refine=refine)
    return hits
