"""Evaluate guitar and TAB against mixtures of held-out NSynth instruments."""

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from band_do import guitar


def examples(folder, seed=1007):
    rng = np.random.default_rng(seed)
    library = {}
    for p in sorted(folder.glob("*.wav")):
        name, pitch, _ = p.stem.split("-")
        family = name.split("_")[0]
        if family not in ("guitar", "keyboard", "organ", "string", "mallet", "reed"):
            continue
        library.setdefault((family, int(pitch)), []).append(p)

    def play(family, pitch):
        x, sr = sf.read(rng.choice(library[family, pitch]), dtype="float32")
        assert sr == 16000
        y = resample_poly(x[:12800], 441, 160)
        y *= np.minimum(1, np.arange(len(y))[::-1] / 1000)
        return y / (np.linalg.norm(y) + 1e-8)

    def choice(family, lo, hi):
        return int(rng.choice([n for f, n in library if f == family and lo <= n <= hi]))

    targets = []
    others = []
    truth = []
    for i in range(96):
        family = rng.choice(
            ["keyboard", "keyboard", "organ", "string", "mallet", "reed"]
        )
        other = play(family, choice(family, 38, 84))
        notes = []
        for a, b in [(40, 58), (59, 69), (70, 81)][: 1 + i % 3]:
            notes.append(choice("guitar", a, b))
        target = sum(play("guitar", n) for n in notes)

        def pan(y):
            angle = rng.uniform(0.2, 1.37)
            return (
                (y[:, None] * np.array([np.sin(angle), np.cos(angle)], np.float32))
                * 6
                / (np.linalg.norm(y) + 1e-8)
            )

        targets.append(pan(target))
        others.append(pan(other))
        truth.append(notes)
    return np.vstack(targets), np.vstack(others), truth


def evaluate(folder, seed=1007):
    import torch

    torch.set_num_threads(4)
    target, other, truth = examples(folder, seed)

    def ignore(*_):
        pass

    result = guitar.separate(target + other, ignore)

    def sdr(x):
        return 10 * np.log10(np.sum(target**2) / np.sum((x - target) ** 2))

    def si_sdr(x):
        ref = target * np.sum(target * x) / np.sum(target**2)
        return 10 * np.log10(np.sum(ref**2) / np.sum((x - ref) ** 2))

    print("SDR input, output", sdr(target + other), sdr(result), flush=True)
    print("SI-SDR input, output", si_sdr(target + other), si_sdr(result), flush=True)
    for name, x, rest in [
        ("isolated", target, None),
        ("separated", result, target + other - result),
    ]:
        tab = guitar.transcribe(x, ignore, rest)
        for tol in (0.05, 0.1):
            remaining = list(tab)
            correct = 0
            for i, ref in enumerate(truth):
                for note in ref:
                    matching = [
                        r
                        for r in remaining
                        if r[2] == note and abs(r[0] - i * 0.8) <= tol
                    ]
                    if matching:
                        remaining.remove(
                            min(matching, key=lambda r: abs(r[0] - i * 0.8))
                        )
                        correct += 1
            print(
                name,
                "onsets tolerance tp fp fn f1",
                tol,
                correct,
                len(remaining),
                sum(map(len, truth)) - correct,
                2 * correct / (len(tab) + sum(map(len, truth))),
            )
        tp = fp = fn = 0
        for i, ref in enumerate(truth):
            t = (i + 0.35) * 0.8
            est = {r[2] for r in tab if r[0] <= t < r[1]}
            tp += len(est.intersection(ref))
            fp += len(est.difference(ref))
            fn += len(set(ref).difference(est))
        print(
            name,
            "fixed-frame pitches tp fp fn f1",
            tp,
            fp,
            fn,
            2 * tp / (2 * tp + fp + fn),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("--seed", type=int, default=1007)
    args = parser.parse_args()
    evaluate(args.audio, args.seed)
