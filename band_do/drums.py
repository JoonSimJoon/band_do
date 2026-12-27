"""Multilabel onset detection. Scores measure relative strength, not probability."""

import uuid

import numpy as np
from scipy import ndimage, signal

from .audio import RATE

# General MIDI note, MusicXML placement, downward stem
KIT = {
    "kick": (36, "F", 4, True),
    "snare": (38, "C", 5, False),
    "hat": (42, "G", 5, False),
    # Keep generic sounds for older projects and unresolved cymbals.
    "tom": (48, "D", 5, False),
    "cymbal": (57, "A", 5, False),
    "open": (46, "G", 5, False),
    "pedal": (44, "D", 4, True),
    "tom H": (50, "E", 5, False),
    "tom M": (47, "D", 5, False),
    "tom L": (45, "A", 4, False),
    "floor": (41, "G", 4, False),
    "crash": (49, "A", 5, False),
    "ride": (51, "F", 5, False),
}
CYMBALS = {"cymbal", "hat", "open", "pedal", "ride", "crash"}


def soft_snare(hit):
    return (
        hit["instrument"] == "snare"
        and hit.get("recovered") is True
        and not hit["manuallyEdited"]
    )


def event(name, t, score=1.0, velocity=96, source="manual"):
    return {
        "id": uuid.uuid4().hex,
        "instrument": name,
        "onsetSeconds": t,
        "originalOnsetSeconds": t,
        "confidence": score,
        "velocity": velocity,
        "source": source,
        "manuallyEdited": source == "manual",
        "sticking": "",
        "durationTicks": 120,
        "articulation": "",
    }


def detect(x):
    mono = x.mean(axis=1)
    hop = 220
    n = len(mono) // hop
    if n < 4:
        return []
    values = []
    for lo, hi in [(35, 115), (150, 295), (400, 3000), (6500, 15000)]:
        y = signal.sosfilt(
            signal.butter(4, (lo, hi), fs=RATE, output="sos", btype="bandpass"), mono
        )
        e = np.sqrt(np.mean(y[: n * hop].reshape(n, hop) ** 2, axis=1))
        values.append(e)
    a = np.array(values)

    out = []
    for name, j in [("kick", 0), ("snare", 1), ("hat", 3)]:
        e = a[j]
        flux = np.maximum(e - np.pad(e, (3, 0))[:n], 0)
        peak = np.max(flux)
        if peak < max(0.0004, np.max(np.abs(mono)) * 0.009):
            continue
        floor = ndimage.median_filter(flux, size=31)
        idx = (
            signal.find_peaks(
                np.r_[0, flux, 0],
                height=np.r_[0, floor * 2.5 + (0.21 if j == 0 else 0.075) * peak, 0],
                distance=11,
                prominence=peak * 0.07,
            )[0]
            - 1
        )
        for i in idx:
            low, body, mid, high = a[:, max(0, i - 2) : i + 7].max(axis=1)
            if name == "kick" and low < 0.4 * body:
                continue
            if name == "snare" and (body < 0.28 * low or body < 0.24 * mid):
                continue
            if name == "hat" and high < 0.20 * mid:
                continue
            t = max(
                0.0,
                float(i * hop / RATE) - {"kick": 0.019, "snare": 0.006, "hat": 0}[name],
            )
            strength = float(flux[i] / peak)
            hit = event(name, t, strength, round(25 + 99 * strength**0.5), "dsp")
            hit["durationTicks"] = 240
            out.append(hit)
    return sorted(out, key=lambda e: e["onsetSeconds"])


def estimate(events):
    if not events:
        return 120, 0.0, 0.0
    if events[0].get("source") == "adtof":
        from .rhythm import pulse

        result = pulse(events)
        if result is not None:
            return result
    times = np.array([e["onsetSeconds"] for e in events])
    hist = np.zeros(round(times[-1] * 100) + 2)
    for hit in events:
        hist[round(hit["onsetSeconds"] * 100)] += hit["confidence"] * (
            0.4 if hit["instrument"] == "hat" else 1
        )
    hist = ndimage.gaussian_filter1d(hist, 1.6)
    corr = signal.correlate(hist, hist, method="fft")[len(hist) - 1 :]
    if len(corr) < 90:
        return 120, float(times[0]), 0.0
    lags = np.arange(30, 89)
    scores = corr[lags] * np.exp(-0.5 * ((lags - 50) / 25) ** 2)
    best = lags[scores.argmax()]
    # Refine the lag over several beat periods to reduce accumulated grid error.
    periods = [float(best)]
    for multiple in range(2, 9):
        center = multiple * best
        radius = multiple + 1
        if center + radius >= len(corr):
            break
        k = center - radius + int(corr[center - radius : center + radius + 1].argmax())
        if corr[k] > 0.3 * corr[best]:
            periods.append(k / multiple)
    period = float(np.median(periods[-3:]))
    anchors = [e["onsetSeconds"] for e in events if e["instrument"] == "kick"]
    return (
        round(6000 / period, 2),
        float(anchors[0] if anchors and anchors[0] < 2 else times[0]),
        float(corr[best] / max(corr[0], 1e-8)),
    )


def suggest(events):
    last = None
    for e in sorted(events, key=lambda e: e["onsetSeconds"]):
        name = e["instrument"]
        if KIT[name][3]:
            continue
        hand = "L" if name in ("snare", "tom H") else "R"
        if last and e["onsetSeconds"] - last[0] < 0.18 and last[1] == hand:
            hand = "L" if hand == "R" else "R"
        if not e["manuallyEdited"]:
            e["sticking"] = hand
        last = (e["onsetSeconds"], e["sticking"] or hand)
