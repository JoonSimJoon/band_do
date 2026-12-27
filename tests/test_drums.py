import numpy as np

from band_do.drums import detect, estimate, suggest

from .test_audio import groove


def evaluate(events, truth, tol):
    for name in ["kick", "snare", "hat"]:
        left = [e["onsetSeconds"] for e in events if e["instrument"] == name]
        expected = [t for k, t in truth if k == name]
        found = len(left)
        errors = []
        for t in expected:
            if not left:
                break
            match = min(left, key=lambda v: abs(v - t))
            if abs(t - match) <= tol:
                errors.append(abs(t - match))
                left.remove(match)
        tp = len(errors)
        print(
            name,
            tol,
            "TP FP FN",
            tp,
            found - tp,
            len(expected) - tp,
            "MAE",
            np.mean(errors) if errors else None,
        )
        assert 2 * tp / (found + len(expected)) > 0.9


def test_hits():
    x, truth = groove()
    events = detect(x)
    for tol in [0.025, 0.05]:
        evaluate(events, truth, tol)
    bpm, offset, _ = estimate(events)
    assert abs(bpm - 120) < 2 and abs(offset - 0.2) < 0.03
    suggest(events)
    assert any(e["sticking"] == "L" for e in events)
    assert not detect(x * 0)
