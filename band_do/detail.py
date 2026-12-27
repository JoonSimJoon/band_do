"""Refine drum events in place using a second gain and local cymbal decay."""

from bisect import bisect_left, bisect_right

import numpy as np
from scipy import fft, ndimage, signal

from .audio import RATE
from .drums import event


def _snare_evidence(x):
    """Check the drum resonance separately from stick and cymbal noise."""
    size = 2048
    w = np.hanning(size).astype(np.float32)
    bins = fft.rfftfreq(size, 1 / RATE)
    mono = np.pad(x.mean(axis=1, dtype=np.float32), size)

    def supported(t, neighbors, *, primary=False):
        start = round((t + 0.017) * RATE) + size // 2
        power = abs(fft.rfft(mono[start : start + size] * w)) ** 2

        def db(lo, hi):
            return 10 * np.log10(power[(bins > lo) & (bins < hi)].mean() + 1e-12)

        body = db(140, 345) - db(360, 1100)
        wires = db(1200, 4800) - db(5200, 15500)
        if primary:
            return not (body < 2 and wires < -5)
        minimum = 5 if "cymbal" in neighbors else 1 if "hat" in neighbors else 0
        return power.max() > 1e-8 and body + 0.45 * np.clip(wires, -7, 6) >= minimum

    return supported


def recover_snares(hits, curve, duration, correction, *, audio=None):
    """Reject cymbal leakage and require stronger evidence near other attacks."""
    floor = ndimage.uniform_filter1d(curve, size=12, origin=4, mode="constant")
    indices = signal.find_peaks(np.r_[0, curve, 0], distance=4)[0] - 1
    times = [e["onsetSeconds"] for e in hits]
    supported = _snare_evidence(audio) if audio is not None else None
    additions = []
    for i in indices:
        prominence = float(curve[i] - floor[i])
        if prominence < 0.075:
            continue
        t = min(float(i) / 100 + correction, max(0.0, duration - 1 / RATE))
        lo, hi = bisect_left(times, t - 0.03999), bisect_right(times, t + 0.03999)
        nearby = [e["instrument"] for e in hits[lo:hi]]
        if "snare" in nearby or sum(k != "kick" for k in nearby) >= 2:
            continue
        if nearby and prominence < (0.22 if "tom" in nearby else 0.15):
            continue
        if additions and t - additions[-1]["onsetSeconds"] < 0.03999:
            continue
        if supported is not None and not supported(t, nearby):
            continue
        strength = float(curve[i])
        hit = event(
            "snare", t, strength, min(66, round(22 + 100 * prominence)), "adtof"
        )
        hit.update(durationTicks=240, recovered=True)
        additions.append(hit)
    if supported is not None:
        # A weak primary prediction coincident with a bright hat can be bleed.
        def keep(e):
            if (
                e["instrument"] != "snare"
                or e["confidence"] >= 0.6
                or e["manuallyEdited"]
            ):
                return True
            t = e["onsetSeconds"]
            neighbors = hits[
                bisect_left(times, t - 0.04) : bisect_right(times, t + 0.04)
            ]
            if not any(h["instrument"] in ("hat", "cymbal") for h in neighbors):
                return True
            return supported(t, (), primary=True)

        hits[:] = list(filter(keep, hits))
    hits.extend(additions)
    hits.sort(key=lambda e: e["onsetSeconds"])


def classify_cymbals(hits, x, *, refine=True):
    """A crash blooms after impact. Ride taps usually decay between repetitions."""
    cymbals = [e for e in hits if e["instrument"] == "cymbal"]
    if not cymbals:
        return
    times = np.array([e["onsetSeconds"] for e in cymbals])
    gaps = np.diff(np.r_[-1.0, times, times[-1] + 1.0])
    kicks = np.array([e["onsetSeconds"] for e in hits if e["instrument"] == "kick"])
    size = 2048
    freq = fft.rfftfreq(size, 1 / RATE)
    pad = RATE // 4
    samples = np.pad(x.mean(axis=1, dtype=np.float32), pad)
    win = np.hanning(size).astype(np.float32)
    offsets = np.arange(-size // 2, size // 2)

    def db(power):
        return 10 * np.log10(power + 1e-12)

    def band(spec, low=5000, high=16000):
        return db(np.mean(spec[:, (freq > low) & (freq < high)] ** 2, axis=1))

    # Bound memory even for long, cymbal-heavy performances.
    for start in range(0, len(times), 128):
        t = times[start : start + 128]
        prev = gaps[start : start + len(t)]
        following = gaps[start + 1 : start + len(t) + 1]
        # End the tail windows before the next cymbal attack.
        available = np.minimum(following, len(x) / RATE - t)
        end = np.clip(available - 0.028, 0.045, 0.165)

        def spectrum(delay, t=t):
            center = np.rint((t + delay) * RATE).astype(int) + pad
            return np.abs(fft.rfft(samples[center[:, None] + offsets] * win))

        attack = spectrum(0.022)
        middle = spectrum(end * (0.115 / 0.165))
        tail = np.median(
            [band(spectrum(end * (0.065 / 0.165))), band(middle), band(spectrum(end))],
            axis=0,
        )
        band_energy = band(attack)
        growth = tail - band_energy
        contrast = tail - band(spectrum(-0.05))
        brightness = band(attack, 7000, 15000) - band(attack, 2800, 6500)
        high = middle[:, (freq > 3000) & (freq < 14000)]
        spread = db(high.mean(axis=1) ** 2) - db((high**2).mean(axis=1))
        neighbors = (prev < 0.65).astype(int) + (following < 0.65)
        # Use bounded corrections in dB so relative decay remains the main cue.
        margin = (
            growth
            + 3
            + 2 * (1 - neighbors)
            + 0.2 * np.clip(contrast - 5, -8, 8)
            - 0.35 * np.clip(brightness + 5, -6, 6)
            + 0.8 * np.clip(spread + 3.5, -4, 2)
        )
        if refine:
            # A later attack can inflate the 165 ms tail. Check for a bloom
            # already at 56 ms and bound the influence of the longer window.
            early = band(spectrum(np.minimum(end, 0.056))) - band_energy
            with_kick = np.searchsorted(kicks, t + 0.05) > np.searchsorted(
                kicks, t - 0.05
            )
            sustained = margin
            margin = (
                0.55 * np.clip(margin, -12, 6)
                + 0.45 * np.clip(early, -10, 8)
                + np.where(with_kick, 0.65, -1.95)
            )
            # Repeated crashes can lack a kick. Keep sustained, strong
            # predictions when the first 56 ms have lost at most 3 dB.
            strong = np.array(
                [h["confidence"] > 0.74 for h in cymbals[start : start + len(t)]]
            )
            margin = np.where(
                strong & (early >= -3), np.maximum(sustained, margin), margin
            )
        for k, value in enumerate(margin):
            if available[k] < 0.075 or band_energy[k] < -85:
                continue
            hit = cymbals[start + k]
            hit["instrument"] = "crash" if value >= 0 else "ride"
            hit["cymbalMarginDb"] = round(float(value), 3)


def resonant_snares(hits, curve, audio, progress):
    """Find fresh attacks matching the recording's own snare resonance."""
    existing = np.array([e["onsetSeconds"] for e in hits if e["instrument"] == "snare"])
    strong = [
        e["onsetSeconds"]
        for e in hits
        if e["instrument"] == "snare"
        and e["confidence"] > 0.65
        and not e.get("recovered")
    ]
    if len(strong) < 3 or len(curve) < 8:
        return
    mono = np.pad(audio.mean(axis=1, dtype=np.float32), 4096)
    window = np.hanning(2048).astype(np.float32)
    offsets = np.arange(-1024, 1024)
    freq = fft.rfftfreq(2048, 1 / RATE)

    def spectrum(times):
        center = 4096 + np.rint(times * RATE).astype(int)
        return abs(fft.rfft(mono[center[:, None] + offsets] * window))

    def shape(s):
        body = s[:, 6:17]
        return body / np.maximum(np.linalg.norm(body, axis=1, keepdims=True), 1e-8)

    def band(s, lo, hi):
        return 10 * np.log10(
            np.mean(s[:, (freq > lo) & (freq < hi)] ** 2, axis=1) + 1e-12
        )

    sample = np.linspace(0, len(strong) - 1, min(128, len(strong)), dtype=int)
    template = shape(spectrum(np.array(strong)[sample] + 0.017)).mean(0)
    template /= max(np.linalg.norm(template), 1e-8)
    level = ndimage.maximum_filter1d(curve, 5)
    # Compare against the preceding 40 ms, including when the model has no
    # local maximum. A nearby weak activation is still required.
    energy = np.empty(len(curve), np.float32)
    for start in range(0, len(curve), 512):
        progress("스네어 공명 대조", start / len(curve))
        frames = np.arange(start, min(start + 512, len(curve)))
        energy[frames] = spectrum(frames / 100)[:, 6:17] @ template
    db = 20 * np.log10(energy + 1e-7)
    rise = np.zeros_like(db)
    rise[4:] = db[4:] - db[:-4]
    peaks = signal.find_peaks(rise, height=6, distance=7)[0]
    pos = peaks / 100 - 0.015
    idx = np.searchsorted(existing, pos)
    gap = np.minimum(
        abs(pos - existing[np.maximum(idx - 1, 0)]),
        abs(pos - existing[np.minimum(idx, len(existing) - 1)]),
    )
    peaks = peaks[(gap > 0.075) & (level[peaks - 2] > 0.006)]
    for first in range(0, len(peaks), 256):
        frame = peaks[first : first + 256]
        times = frame / 100 - 0.015
        attack = spectrum(times + 0.015)
        body = band(attack, 140, 345)
        wire = band(attack, 1200, 4800)
        # Reject kick fundamentals, bright cymbals, ringing tails and
        # sustained pitched bleed without a corresponding snare-wire attack.
        ok = (
            (shape(attack) @ template > 0.78)
            & (body - band(attack, 30, 125) > -4)
            & (body - band(attack, 360, 1100) > 1)
            & (wire > band(attack, 5200, 15500))
            & (body - wire < 31)
            & (body - band(spectrum(times + 0.055), 140, 345) > -2)
            & (body > -65)
        )
        for j, t in zip(frame[ok], times[ok], strict=True):
            strength = float(level[j - 2])
            hit = event(
                "snare", float(t), strength, min(50, round(22 + 95 * strength)), "adtof"
            )
            hit.update(durationTicks=240, recovered=True, resonanceMatch=True)
            hits.append(hit)
    hits.sort(key=lambda e: e["onsetSeconds"])
