"""Estimate a steady quarter-note pulse from a polyphonic drum performance."""

import numpy as np
from scipy import ndimage, signal


def pulse(events):
    if len(events) < 8 or events[-1]["onsetSeconds"] - events[0]["onsetSeconds"] < 4:
        return None
    times = np.asarray([e["onsetSeconds"] for e in events])
    confidence = np.asarray([e["confidence"] for e in events])
    role = np.array([{"kick": 1, "snare": -1}.get(e["instrument"], 0) for e in events])
    weights = confidence * np.where(role == 0, 0.55, 1.0)
    bins = np.rint(times * 100).astype(int)
    env = ndimage.gaussian_filter1d(np.bincount(bins, weights), 1.75)
    corr = signal.correlate(env, env, method="fft")[len(env) - 1 :]
    if corr[0] <= 0:
        return None
    corr /= corr[0]
    # Reward subdivisions that also repeat at two- and four-beat distances.
    lags = signal.find_peaks(corr[:100], distance=4)[0]
    lags = lags[(lags >= 30) & (lags <= 90)]
    if not len(lags):
        return None

    def pattern(lag):
        def harmonic(n):
            return np.max(corr[n * lag - n : n * lag + n + 1])

        prior = np.exp(-0.5 * (np.log2(lag / 54) / 0.78) ** 2)
        return (corr[lag] + 0.45 * harmonic(2) + 0.4 * harmonic(4)) * prior

    # A kick/snare backbeat can disambiguate a fast cymbal pulse. Bound
    # memory on long songs by using at most 2000 uniformly sampled events.
    step = max(1, (len(times) + 1999) // 2000)
    t = times[::step]
    backbeat = (role * confidence)[::step]
    best = -1
    for lag in sorted(lags, key=pattern, reverse=True)[:4]:
        candidates = np.arange(lag - 1.4, lag + 1.405, 0.01) / 100
        angles = np.pi * t[:, None] / candidates
        phase = np.exp(1j * angles)
        alternating = np.abs(backbeat @ phase) / max(1.0, np.abs(backbeat).sum())
        subdivision = np.abs(weights[::step] @ (phase**4)) / weights[::step].sum()
        i = np.argmax(alternating + 0.45 * subdivision)
        value = pattern(lag) + 0.8 * alternating[i] + 0.25 * subdivision[i]
        if value > best:
            best = value
            period = float(candidates[i])
            strength = float(corr[lag])
    bpm = round(60 / period, 2)
    period = 60 / bpm
    # Fit an eighth-note phase to the whole performance, then pick the
    # kick-heavy downbeat phase. Keep earlier pickup notes on the grid.
    eighth = period / 2
    phase = np.sum(weights * np.exp(2j * np.pi * times / eighth))
    if abs(phase) < 0.22 * weights.sum():
        return bpm, float(times[0]), strength
    origin = np.angle(phase) * eighth / (2 * np.pi)
    indices = np.rint((times - origin) / eighth).astype(int)
    accents = confidence * np.where(role == 1, 1.0, np.where(role == -1, -0.7, 0.05))
    votes = np.bincount(indices % 8, accents, minlength=8)
    slot = int(np.argmax(votes + 0.55 * np.roll(votes, 4)))
    origin += slot * eighth
    length = period * 4
    origin += np.floor((times[0] + 0.035 - origin) / length) * length
    if origin < 0:
        origin = max(0.0, float(times[0]) if origin < -0.035 else 0.0)
    return bpm, float(origin), strength
