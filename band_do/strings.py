"""Local monophonic bass and accompaniment-based guitar practice charts."""

import mido
import numpy as np
from scipy import fft, ndimage, signal

from .audio import RATE

SAMPLE = RATE // 4
PITCHES = "C C# D Eb E F F# G Ab A Bb B".split()
# EADGBE, low to high. These are playable suggestions, not inferred fingering.
SHAPES = (
    "x32010 x46664 xx0232 x65343 022100 133211 244322 320003 466544 x02220 x13331 x24442 "
    "x35543 x46654 xx0231 x68876 022000 133111 244222 355333 466444 x02210 x13321 x24432"
).split()
TUNING = (40, 45, 50, 55, 59, 64)
BASS = (43, 38, 33, 28)


def chord_name(code):
    return PITCHES[code % 12] + ("m" if code >= 12 else "")


def position(pitch):
    # Low notes below E1 require a five-string instrument.
    for i, base in enumerate(BASS):
        if pitch >= base:
            return i, pitch - base
    return 4, pitch - 23


def _spectra(track, size, step, nfft, progress, stage):
    mono = signal.resample_poly(track.mean(axis=1, dtype=np.float32), 1, 4)
    padded = np.pad(mono, size // 2)
    frames = np.lib.stride_tricks.sliding_window_view(padded, size)[::step]
    win = np.hanning(size).astype("float32")
    for i in range(0, len(frames), 128):
        progress(stage, i / len(frames))
        yield abs(fft.rfft(frames[i : i + 128] * win, n=nfft))


def bass_notes(track, progress):
    step = 220
    dt = step / SAMPLE
    pitches = np.arange(23, 68)
    freq = 440 * 2 ** ((pitches - 69) / 12)
    # Resolve adjacent low notes and keep the fundamental when the second
    # partial is louder. Interpolate the bins of all four harmonics.
    bins = freq[:, None] * np.arange(1, 5) * 8192 / SAMPLE
    idx = bins.astype(int)
    frac = bins - idx
    parts = []
    for spec in _spectra(track, 1792, step, 8192, progress, "베이스 음정 분석"):
        peaks = spec[:, idx] * (1 - frac) + spec[:, idx + 1] * frac
        strength = peaks @ [1, 0.76, 0.43, 0.22]
        strength *= np.where(peaks[:, :, 0] < 0.10 * peaks.max(axis=2), 0.62, 1)
        parts.append(strength)
    power = np.vstack(parts)
    level = power.max(axis=1)
    ref = max(float(np.percentile(level, 95)), 0.005)
    # A bass pluck may alternate between its fundamental and louder octave.
    # Decode a continuous pitch path with a larger penalty for octave jumps.
    likelihood = power / np.maximum(level[:, None], 1e-7)
    likelihood[level < max(0.01, ref * 0.055)] = 0
    jump = abs(pitches[:, None] - pitches[None, :])
    penalty = np.where(
        jump == 0, 0, 0.45 + 0.032 * np.minimum(jump, 15) + 0.6 * (jump == 12)
    )
    best = likelihood[0]
    parents = np.empty(likelihood.shape, dtype=np.int8)
    for i, row in enumerate(likelihood[1:], 1):
        cost = best[:, None] - penalty
        parents[i] = cost.argmax(axis=0)
        best = row + cost.max(axis=0)
    path = np.empty(len(level), dtype=int)
    path[-1] = best.argmax()
    for i in range(len(level) - 1, 0, -1):
        path[i - 1] = parents[i, path[i]]
    pitch = pitches[path]
    pitch[level < max(0.01, ref * 0.055)] = 0
    pitch = ndimage.median_filter(pitch, size=5, mode="nearest")
    # Repeated plucks may have the same pitch. Split on a fresh amplitude rise.
    attacks = signal.find_peaks(level, prominence=ref * 0.15, distance=6)[0]
    starts = set(np.flatnonzero(np.diff(pitch, prepend=-1)).tolist())
    for i in attacks:
        lo = max(0, i - 5)
        j = lo + int(level[lo : i + 1].argmin())
        if (
            level[j] < level[i] * 0.60
            and pitch[j]
            and pitch[j] == pitch[i]
            and not any(k in starts for k in range(j - 3, j + 4))
        ):
            starts.add(j)
    cuts = sorted(starts) + [len(pitch)]
    notes = []
    duration = len(track) / RATE
    for a, b in zip(cuts[:-1], cuts[1:], strict=True):
        if not pitch[a] or b - a < 4:
            continue
        end = min(duration, b * dt)
        if end <= a * dt:
            continue
        vel = round(38 + 70 * min(1, float(level[a:b].max() / ref)) ** 0.5)
        notes.append([a * dt, end, int(pitch[a]), vel])
    return notes


def guitar_chords(track, notes, progress):
    # Peaks only, so a broad noise floor cannot dominate chroma.
    step = 661
    freq = fft.rfftfreq(4096, 1 / SAMPLE)
    valid = np.flatnonzero((freq > 76) & (freq < 1350))
    basis = np.eye(12)[np.rint(69 + 12 * np.log2(freq[valid] / 440)).astype(int) % 12]
    frames = []
    for spec in _spectra(track, 3072, step, 4096, progress, "코드 추정"):
        v = spec[:, valid]
        local = (
            (v > spec[:, valid - 1])
            & (v >= spec[:, valid + 1])
            & (v > 0.08 * v.max(axis=1, keepdims=True))
        )
        frames.append((np.sqrt(v) * local) @ basis)
    chroma = np.vstack(frames)
    # Average roughly a quarter second before decoding the chord sequence.
    chroma = np.add.reduceat(chroma, np.arange(0, len(chroma), 4), axis=0)
    dt = 4 * step / SAMPLE
    norm = np.linalg.norm(chroma, axis=1)
    chroma /= np.maximum(norm[:, None], 1e-8)
    roots = np.zeros_like(chroma)
    for start, end, midi, _ in notes:
        lo, hi = int(start / dt), int(np.ceil(end / dt))
        idx = np.arange(lo, min(hi, len(roots)))
        roots[idx, midi % 12] += (
            np.minimum(end, (idx + 1) * dt) - np.maximum(start, idx * dt)
        ) / dt
    templates = np.zeros((24, 12))
    for i in range(24):
        templates[i, (i + np.array([0, 3 if i >= 12 else 4, 7])) % 12] = [1, 0.92, 0.8]
    scores = chroma @ templates.T / np.linalg.norm(templates[0]) + 0.21 * np.tile(
        roots, 2
    )
    quiet = norm < max(0.05, float(np.percentile(norm, 90)) * 0.065)
    scores = np.column_stack([scores, np.full(len(scores), 0.48)])
    scores[quiet, :24] = 0
    best = scores[0]
    prev = []
    for row in scores[1:]:
        parent = int(best.argmax())
        change = best[parent] - 0.44
        prev.append(np.where(best >= change, np.arange(25), parent))
        best = row + np.maximum(best, change)
    seq = [int(best.argmax())]
    for back in reversed(prev):
        seq.append(int(back[seq[-1]]))
    seq.reverse()
    cuts = [i for i, c in enumerate(seq) if i == 0 or c != seq[i - 1]] + [len(seq)]
    return [
        [a * dt, min(len(track) / RATE, b * dt), seq[a]]
        for a, b in zip(cuts[:-1], cuts[1:], strict=True)
        if seq[a] != 24 and a * dt < len(track) / RATE
    ]


def analyze(tracks, progress):
    notes = bass_notes(tracks["bass"], progress)
    chart = {
        "bass": notes,
        "chords": guitar_chords(tracks.get("guitar", tracks["other"]), notes, progress),
    }
    if "guitar" in tracks:
        from .guitar import transcribe

        chart["guitar"] = transcribe(tracks["guitar"], progress, tracks["other"])
    return chart


def string_midi(score, path, guitar=False, *, tab=False):
    # Preserve source time including pre-roll and bar tempo changes.
    chart = score.d["strings"]
    f = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    f.tracks.append(track)
    origin = score.starts[0] * score.bpms[0] * 8
    events = [
        (0, mido.Message("program_change", program=25 if guitar or tab else 33)),
        (
            0,
            mido.MetaMessage(
                "time_signature", numerator=score.num, denominator=score.den
            ),
        ),
    ]
    for b, bpm in enumerate(score.bpms):
        if not b or bpm != score.bpms[b - 1]:
            events.append(
                (
                    round(origin + b * score.length) if b else 0,
                    mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)),
                )
            )
    for start, end, code, *rest in chart[
        "guitar" if tab else "chords" if guitar else "bass"
    ]:
        pitches = (
            [
                base + int(fret)
                for base, fret in zip(TUNING, SHAPES[code], strict=True)
                if fret != "x"
            ]
            if guitar
            else [code]
        )
        a = max(0, round(origin + score.tick(start)))
        b = max(a + 1, round(origin + score.tick(end)))
        for pitch in pitches:
            events.extend(
                [
                    (
                        a,
                        mido.Message(
                            "note_on", note=pitch, velocity=72 if guitar else rest[0]
                        ),
                    ),
                    (b, mido.Message("note_off", note=pitch, velocity=0)),
                ]
            )
    last = 0
    for t, msg in sorted(events, key=lambda e: e[0]):
        msg.time = t - last
        last = t
        track.append(msg)
    f.save(str(path))
