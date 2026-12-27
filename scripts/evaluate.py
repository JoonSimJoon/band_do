"""Compare aligned GMD audio and MIDI locally. A note may match at most once."""

import argparse
from pathlib import Path

import mido
import numpy as np

from band_do import adtof
from band_do.audio import decode
from band_do.drums import detect, estimate

# Roland TD-11 assignments from https://magenta.tensorflow.org/datasets/groove
CLASSES = {
    "kick": {35, 36},
    "snare": {37, 38, 40},
    "hat": {22, 26, 42, 44, 46},
    "tom": {41, 43, 45, 47, 48, 50, 58},
    "ride": {51, 53, 59},
    "crash": {49, 52, 55, 57},
}
CLASSES["cymbal"] = CLASSES["ride"] | CLASSES["crash"]
CORE = ("kick", "snare", "hat")
TOLERANCES = (0.025, 0.05)
WEAK = 50


def reference(path):
    t = 0.0
    notes = []
    for e in mido.MidiFile(path):
        t += e.time
        if e.type == "note_on" and e.velocity:
            notes.append((e.note, t, e.velocity))
    return notes


def match(estimates, ref, tol):
    # Assign all snares before splitting by velocity. Otherwise a loud snare
    # could be incorrectly counted as a nearby weak one as well.
    remaining = list(estimates)
    errors = []
    weak_hits = 0
    for t, velocity in sorted(ref):
        if not remaining:
            break
        nearest = min(remaining, key=lambda u: abs(u - t))
        if abs(nearest - t) <= tol:
            remaining.remove(nearest)
            errors.append(abs(nearest - t))
            weak_hits += int(velocity <= WEAK)
    tp = len(errors)
    return np.array([tp, len(remaining), len(ref) - tp, sum(errors)]), weak_hits


def metrics(count):
    tp, fp, fn, err = count
    return [
        tp,
        fp,
        fn,
        tp / max(1, tp + fp),
        tp / max(1, tp + fn),
        2 * tp / max(1, 2 * tp + fp + fn),
        1000 * err / max(1, tp),
    ]


def accumulate(counts, hits, truth):
    for name, notes in CLASSES.items():
        labels = {"ride", "crash", "cymbal"} if name == "cymbal" else {name}
        estimates = [e["onsetSeconds"] for e in hits if e["instrument"] in labels]
        ref = [(t, v) for k, t, v in truth if k in notes]
        for tol in TOLERANCES:
            result, weak = match(estimates, ref, tol)
            key = name, tol
            counts[key] = counts.get(key, np.zeros(4)) + result
            if name == "snare":
                key = "weak_snare", tol
                counts[key] = counts.get(key, np.zeros(2, int)) + [
                    weak,
                    sum(v <= WEAK for _, v in ref),
                ]


def report(counts):
    for tol in TOLERANCES:
        counts["core_micro", tol] = sum(counts[name, tol] for name in CORE)
    for key, count in counts.items():
        if key[0] == "weak_snare":
            tp, n = count
            print(key, "matched total recall", tp, n, round(tp / max(1, n), 3))
        else:
            print(
                key,
                "tp fp fn p r f1 mae_ms",
                *[round(float(v), 3) for v in metrics(count)],
            )


def evaluate(paths, detector=detect):
    counts = {}
    for p in paths:
        hits = detector(decode(p))
        truth = reference(p.with_suffix(".mid"))
        print(p.name, "bpm, offset, score", estimate(hits))
        accumulate(counts, hits, truth)
    report(counts)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument(
        "--engine",
        choices=(
            "dsp",
            "previous",
            "adtof",
            "both",
            "compare",
            "v012",
            "refine",
            "v013",
            "resonance",
        ),
        default="dsp",
    )
    args = parser.parse_args()
    for name, detector in [
        ("dsp", detect),
        ("previous", lambda x: adtof.detect(x, detail=False)),
        ("v012", lambda x: adtof.detect(x, refine=False)),
        ("v013", lambda x: adtof.detect(x, resonance=False)),
        ("adtof", adtof.detect),
    ]:
        if (
            args.engine == name
            or (args.engine == "both" and name in ("dsp", "adtof"))
            or (args.engine == "compare" and name in ("previous", "adtof"))
            or (args.engine == "refine" and name in ("v012", "v013"))
            or (args.engine == "resonance" and name in ("v013", "adtof"))
        ):
            print(name, flush=True)
            evaluate(args.paths, detector)
