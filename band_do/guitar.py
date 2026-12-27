"""Local guitar separation and polyphonic note estimation from the accompaniment."""

import hashlib
import io
import json
from pathlib import Path

import numpy as np
from scipy import ndimage, signal

import models

from .audio import RATE

# The same 128 ms frequency grid at 16 kHz (training) and 44.1 kHz (playback).
BINS = np.r_[np.arange(160), np.geomspace(160, 1024, 225).round().astype(int)]
WIDTH = len(BINS) - 1
SIZE = 5640
HOP = SIZE // 8
LOW = 40
HIGH = 86
MODEL = Path(models.__file__).with_name("guitar.npz")


def network():
    from torch import nn

    return nn.Sequential(
        nn.Linear(WIDTH * 5, 512),
        nn.BatchNorm1d(512),
        nn.SiLU(),
        nn.Dropout(0.15),
        nn.Linear(512, 512),
        nn.BatchNorm1d(512),
        nn.SiLU(),
        nn.Dropout(0.1),
        nn.Linear(512, 384),
        nn.BatchNorm1d(384),
        nn.SiLU(),
        nn.Linear(384, WIDTH + HIGH - LOW + 1),
    )


def features(magnitude):
    return np.sqrt(np.add.reduceat(magnitude[..., :1024] ** 2, BINS[:-1], axis=-1))


def normalized(patches):
    import torch

    ref = patches.amax(dim=(1, 2), keepdim=True).clamp_min(1e-8)
    return torch.log1p(80 * patches / ref).flatten(1)


def load_model(path=MODEL):
    import torch

    meta = json.loads(MODEL.with_suffix(".json").read_text(encoding="utf-8"))
    if not path.is_file():
        raise FileNotFoundError(
            "기타 모델이 없습니다. 모델이 포함된 band_do를 설치하세요."
        )
    with path.open("rb") as f:
        data = f.read(meta["size"] + 1)
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("기타 모델 검증 실패 · 다시 설치하세요.")
    with np.load(io.BytesIO(data), allow_pickle=False) as state:
        net = network()
        net.load_state_dict({key: torch.from_numpy(state[key]) for key in state.files})
    return net.eval()


def _predict(net, mag):
    import torch

    x = features(mag)
    z = np.pad(x, ((12, 12), (0, 0)), mode="edge")
    with torch.inference_mode():
        patches = np.stack([z[:-24], z[8:-16], x, z[16:-8], z[24:]], axis=1)
        return net(normalized(torch.from_numpy(patches))).sigmoid().numpy()


def _blocks(x, progress, title, residual=None):
    block = 256 * HOP
    pad = 3 * SIZE
    for start in range(0, len(x), block):
        progress(title, start / len(x))
        stop = min(start + block, len(x))
        left = max(0, start - pad)
        buf = x[left : stop + pad].T
        if residual is not None:
            buf = np.vstack((buf, buf + residual[left : stop + pad].T))
        if buf.shape[1] < SIZE:
            buf = np.pad(buf, ((0, 0), (0, SIZE - buf.shape[1])))
        z = signal.stft(buf, nperseg=SIZE, noverlap=SIZE - HOP)[2].transpose(0, 2, 1)
        yield start, stop, start - left, z


def _spatial_mask(z, masks):
    # Partial tones with similar stereo placement tend to move together.
    # Preserve frequency selectivity for centered, mono and dense material.
    power = abs(z) ** 2
    weight = np.sqrt(power.sum(0))
    pan = np.rint(32 * power[1] / (weight**2 + 1e-12)).astype(int).clip(0, 32)
    frames = np.arange(len(weight))[:, None]
    indices = (pan + frames * 33).ravel()

    def smooth(x):
        hist = np.bincount(indices, weights=x.ravel(), minlength=len(weight) * 33)
        return ndimage.gaussian_filter(hist.reshape(-1, 33), (4, 1.1))[frames, pan]

    grouped = smooth(weight * masks.mean(0)) / np.maximum(smooth(weight), 1e-9)
    return 0.55 * masks + 0.45 * grouped


def _harmonics():
    # The pitch head can identify a note even when the timbre mask leaks.
    # Give each partial a slightly wider tolerance at higher frequencies.
    freq = 440 * 2 ** ((np.arange(LOW, HIGH + 1) - 69) / 12)
    bins = np.arange(1024)
    templates = np.zeros((len(freq), 1024))
    for harmonic in range(1, 20):
        center = freq[:, None] * harmonic * SIZE / RATE
        distance = (bins - center) / (1.45 + center * 0.019)
        templates = np.maximum(templates, np.exp(-0.5 * distance**2) * harmonic**-0.29)
    return templates.astype(np.float32)


def separate(x, progress):
    """Split UMX-L Other. Retain original phase and a complementary residual."""
    net = load_model()
    guitar = np.empty_like(x)
    templates = _harmonics()
    bins = np.repeat(np.arange(WIDTH), np.diff(BINS))
    for start, stop, offset, z in _blocks(x, progress, "기타 분리 · 음색 분석"):
        prediction = np.stack([_predict(net, abs(channel)) for channel in z])
        masks = prediction[:, :, :WIDTH]
        pitch = ndimage.gaussian_filter1d(prediction[:, :, WIDTH:], 2, axis=1)
        partials = np.minimum((pitch**2) @ templates * 1.8, 1)
        masks = ndimage.gaussian_filter(masks, (0, 1.25, 0.65))
        masks = 0.8 * masks + 0.2 * masks.mean(axis=0)
        combined = 0.65 * masks[:, :, bins] + 0.35 * partials
        z[:, :, :1024] *= _spatial_mask(z[:, :, :1024], combined)
        # Above the training bandwidth follow the upper partials, with a
        # soft rolloff so cymbal and sibilance bleed do not dominate.
        z[:, :, 1024:] *= masks[:, :, -32:].mean(-1, keepdims=True) * np.linspace(
            1, 0.12, z.shape[2] - 1024, dtype=np.float32
        )
        y = signal.istft(z.transpose(0, 2, 1), nperseg=SIZE, noverlap=SIZE - HOP)[1]
        guitar[start:stop] = y[:, offset : offset + stop - start].T
    return guitar


def activations(x, progress, residual=None):
    net = load_model()
    frames = []
    levels = []
    for start, stop, offset, z in _blocks(
        x, progress, "기타 TAB · 다성 음정 분석", residual
    ):
        mag = np.sqrt((abs(z[:2]) ** 2).mean(axis=0))
        scores = _predict(net, mag)[:, WIDTH:]
        if residual is not None:
            # Cross-check pitches before masking. Removing a fundamental can
            # otherwise turn an overtone into a spurious extra note.
            original = np.sqrt((abs(z[2:]) ** 2).mean(axis=0))
            scores = 0.9 * (0.25 * scores + 0.75 * _predict(net, original)[:, WIDTH:])
        a = offset // HOP
        selection = slice(a, a + (stop - start + HOP - 1) // HOP)
        frames.append(scores[selection])
        levels.append(mag[selection, :1024].max(axis=1))
    return np.vstack(frames), np.concatenate(levels)


# Standard tuning, strings numbered from the high E.
OPEN = (64, 59, 55, 50, 45, 40)


def fingering(notes):
    """Choose a playable string for each attack, preserving chords and sustain."""
    assigned = []
    hand = 3
    active = {}
    i = 0
    notes = sorted(notes)
    while i < len(notes):
        time = notes[i][0]
        j = i + 1
        while j < len(notes) and notes[j][0] - time < 0.052:
            j += 1
        active = {k: v for k, v in active.items() if v[1] > time}
        # Beam search over one strum. Prefer keeping louder notes, open
        # strings, compact spans and strings not already ringing.
        beam = [(0, {}, [])]
        for note in sorted(notes[i:j], key=lambda n: -n[3])[:6]:
            start, end, pitch, velocity = note
            options = []
            for cost, used, frets in beam:
                options.append((cost + 30 + velocity, used, frets))
                for string, base in enumerate(OPEN, 1):
                    fret = pitch - base
                    if not 0 <= fret <= 22 or string in used:
                        continue
                    if any((pitch - r[2]) * (string - k) >= 0 for k, r in used.items()):
                        continue
                    held = frets + ([fret] if fret else [])
                    span = max(held) - min(held) if held else 0
                    if span > 5:
                        continue
                    extra = 0.5 * fret + 0.85 * abs(hand - fret) if fret else 0.5
                    if string in active:
                        extra += 4
                    if fret > 12:
                        extra += (fret - 12) * 2
                    row = [start, end, pitch, velocity, string, fret]
                    options.append(
                        (cost + extra + span * 1.2, used | {string: row}, held)
                    )
            beam = sorted(options, key=lambda a: a[0])[:32]
        _, chosen, frets = beam[0]
        if frets:
            hand = sum(frets) / len(frets)
            for old in active.values():
                if old[5] and max(frets + [old[5]]) - min(frets + [old[5]]) > 5:
                    old[1] = time
        for string, row in chosen.items():
            if string in active:
                active[string][1] = min(active[string][1], row[0])
            active[string] = row
            assigned.append(row)
        i = j
    return sorted(assigned)


def decode_notes(scores, levels, duration):
    dt = HOP / RATE
    ref = max(float(np.percentile(levels, 95)), 1e-5)
    smooth = ndimage.gaussian_filter1d(scores, 1.2, axis=0)
    smooth[levels < max(1e-6, 0.045 * ref)] = 0
    notes = []
    for pitch, curve in enumerate(smooth.T, LOW):
        # Hysteresis keeps a short dip in one partial from splitting the note.
        valid = ndimage.maximum_filter1d(curve, 3) > 0.46
        edges = np.flatnonzero(np.diff(valid.astype(int), prepend=0, append=0))
        for a, b in edges.reshape(-1, 2):
            if b - a < 6 or curve[a:b].max() < 0.70:
                continue
            high = np.flatnonzero(curve[a:b] > 0.55)
            a, b = a + high[0], a + high[-1] + 1
            if b - a < 4:
                continue
            peaks = (
                signal.find_peaks(levels[a:b], distance=7, prominence=0.14 * ref)[0] + a
            )
            cuts = [a]
            for peak in peaks:
                left = max(cuts[-1], peak - 6)
                valley = left + levels[left:peak].argmin()
                if (
                    valley - cuts[-1] >= 6
                    and b - valley >= 6
                    and levels[valley] < 0.35 * levels[peak]
                ):
                    cuts.append(valley)
            cuts.append(b)
            for u, v in zip(cuts[:-1], cuts[1:], strict=True):
                vel = round(34 + 76 * min(1, float(levels[u:v].max() / ref)) ** 0.5)
                notes.append([float(u * dt), min(duration, float(v * dt)), pitch, vel])
    return fingering(notes)


def transcribe(track, progress, residual=None):
    scores, levels = activations(track, progress, residual)
    progress("기타 TAB · 줄과 프렛 배정", 0.98)
    return decode_notes(scores, levels, len(track) / RATE)
