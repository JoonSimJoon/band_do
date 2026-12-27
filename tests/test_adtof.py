import numpy as np
import pytest

from band_do import adtof, project
from band_do.drums import estimate, event


def test_feature_bank():
    bank = adtof.filters()
    assert bank.shape == (1025, 84)
    assert bank.min() >= 0
    np.testing.assert_allclose(bank.sum(axis=0), 1, atol=1e-6)


def test_polyphony_boundaries_and_repeat():
    scores = np.zeros((21, 5), np.float32)
    scores[0, :] = 0.9
    scores[2, 0] = 0.7
    scores[5, 0] = 0.8
    scores[20, 4] = 0.9
    hits = adtof.pick(scores, 0.201)
    assert {h["instrument"] for h in hits[:5]} == {
        "kick",
        "snare",
        "tom",
        "hat",
        "cymbal",
    }
    assert [e["instrument"] for e in hits[5:]] == ["kick", "cymbal"]
    assert all(
        0 <= h["onsetSeconds"] < 0.201 and 1 <= h["velocity"] <= 127 for h in hits
    )
    assert [
        e["onsetSeconds"] for e in hits if e["instrument"] == "kick"
    ] == pytest.approx([0.006, 0.056])
    assert adtof.pick(np.zeros_like(scores), 0.21) == []


def test_reject_unknown_weights(tmp_path):
    p = tmp_path / "bad"
    p.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="검증 실패"):
        adtof.verified(p)


@pytest.mark.skipif(
    not adtof.BUNDLED.is_file(), reason="optional ADTOF checkpoint absent"
)
def test_pytorch_matches_tf_checkpoint():
    # Values from the original TensorFlow model, including both sequence edges.
    spec = np.random.default_rng(2).uniform(0, 1.5, (143, 84)).astype("float32")
    y = adtof.network(adtof.BUNDLED)(spec)
    expected = [
        [0.005811573, 0.000732447, 0.001192373, 0.023047646, 0.008121509],
        [0.000087952, 0.000105279, 0.000171457, 0.006823681, 0.019502476],
        [0.008904982, 0.008541437, 0.009606761, 0.031477362, 0.102069035],
    ]
    np.testing.assert_allclose(y[[0, 71, 142]], expected, atol=2e-6)


@pytest.mark.parametrize("target", [80, 95, 135])
def test_backbeat(target):
    hits = []
    for i in range(64):
        t = 0.25 + i * 30 / target
        if i % 2 == 0:
            hits.append(event("kick" if i % 4 == 0 else "snare", t, source="adtof"))
        hits.append(event("cymbal", t, source="adtof"))
    bpm, offset, _ = estimate(hits)
    assert abs(bpm - target) < 0.05
    assert abs(offset - 0.25) < 0.01


def test_grid_preserves_fast_hits():
    hits = [event("kick", 0), event("hat", 0)]
    assert project.choose_grid(hits, 80, 0) == "1/16"
    assert project.choose_grid(hits + [event("kick", 0.08)], 80, 0) == "1/32"


def test_no_weights_and_manual_dsp(tmp_path, monkeypatch):
    samples = np.zeros((44100, 2), np.float32)
    monkeypatch.setattr(
        project, "analyze", lambda *_: ("hash", {"drums": samples}, False)
    )
    monkeypatch.setattr(adtof, "BUNDLED", tmp_path / "missing")
    args = (tmp_path / "song.wav", tmp_path, "direct", "cpu", lambda *_: None)
    assert project.load_song(*args)[0]["transcriber"] == "dsp"
    adtof.BUNDLED.touch()
    assert project.load_song(*args, use_adtof=False)[0]["transcriber"] == "dsp"
