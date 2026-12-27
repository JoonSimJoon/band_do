from xml.etree import ElementTree as ET

import mido
import numpy as np
import pytest

from band_do import adtof
from band_do.audio import RATE
from band_do.detail import classify_cymbals, recover_snares
from band_do.drums import event, soft_snare
from band_do.score import Score, midi, xml
from scripts.evaluate import accumulate


def test_quiet_snare_near_other_hits():
    primary = event("snare", 0.108, source="adtof")
    hits = [
        primary,
        event("hat", 0.308),
        event("tom", 0.508),
        event("hat", 0.708),
        event("cymbal", 0.708),
    ]
    curve = np.zeros(100)
    curve[[12, 20, 30, 50, 70, 99]] = [0.35, 0.13, 0.13, 0.2, 0.36, 0.15]
    recover_snares(hits, curve, 0.995, 0.008)
    assert primary in hits and not primary.get("recovered")
    added = [h for h in hits if soft_snare(h)]
    assert len(added) == 2
    assert added[0]["onsetSeconds"] == pytest.approx(0.208)
    assert added[1]["onsetSeconds"] < 0.995
    assert all(0 < h["velocity"] < primary["velocity"] for h in added)
    recover_snares(hits, curve, 0.995, 0.008)
    assert len(hits) == 7
    added[0]["manuallyEdited"] = True
    assert not soft_snare(added[0])


@pytest.mark.parametrize("gain", [0.01, 1.0])
def test_cymbal_attack_decay_and_end(gain):
    rng = np.random.default_rng(23)
    x = np.zeros((2 * RATE, 2), np.float32)
    hits = []
    for t in (0.10, 0.35, 0.60, 1.5, 1.97):
        hits.append(event("cymbal", t, source="adtof"))
        start = round(t * RATE)
        buf = x[start : start + int(0.21 * RATE)]
        elapsed = np.arange(len(buf)) / RATE
        envelope = np.exp(-elapsed / 0.039) if t < 1 else np.minimum(1, elapsed / 0.09)
        buf[:] = (gain * envelope * rng.standard_normal(len(buf)))[:, None]
    original = [h["onsetSeconds"] for h in hits]
    classify_cymbals(hits, x)
    assert [h["instrument"] for h in hits] == [
        "ride",
        "ride",
        "ride",
        "crash",
        "cymbal",
    ]
    assert [h["onsetSeconds"] for h in hits] == original
    silent = [event("cymbal", 0.2)]
    classify_cymbals(silent, np.zeros_like(x))
    assert silent[0]["instrument"] == "cymbal"


def test_multiple_cymbal_batches():
    hits = [event("cymbal", i * 0.1) for i in range(130)]
    x = np.zeros((13 * RATE, 2), np.float32)
    classify_cymbals(hits, x)
    assert all(h["instrument"] == "cymbal" for h in hits)


def test_export_details(tmp_path):
    hits = [
        event("ride", 0),
        event("crash", 0.5),
        event("snare", 1, velocity=37, source="adtof"),
    ]
    hits[-1]["recovered"] = True
    score = Score(
        {
            "events": hits,
            "threshold": 0,
            "offset": 0,
            "bpm": 120,
            "tempos": {},
            "grid": "1/16",
            "meter": "4/4",
            "title": "",
            "artist": "",
            "duration": 2,
        }
    )
    xml(score, tmp_path / "score.xml")
    dom = ET.parse(tmp_path / "score.xml")
    assert [i.get("id") for i in dom.findall(".//note/instrument")] == [
        "P1-I51",
        "P1-I49",
        "P1-I38",
    ]
    assert [n.text for n in dom.findall(".//notehead")] == ["x", "x", "normal"]
    assert len(dom.findall('.//notehead[@parentheses="yes"]')) == 1
    midi(score, tmp_path / "score.mid")
    assert [
        (m.note, m.velocity)
        for m in mido.MidiFile(tmp_path / "score.mid")
        if m.type == "note_on"
    ] == [(51, 96), (49, 96), (38, 37)]


def test_no_double_counting_weak_reference():
    counts = {}
    accumulate(
        counts,
        [
            event("snare", 0.101),
            event("ride", 0.4),
            event("crash", 0.6),
            event("tom", 0.9),
        ],
        [(38, 0.1, 115), (38, 0.11, 24), (53, 0.4, 78), (55, 0.6, 91), (58, 0.9, 77)],
    )
    assert tuple(counts["weak_snare", 0.05]) == (0, 1)
    for k in ["ride", "crash", "tom"]:
        assert counts[k, 0.05][0] == 1
    assert counts["cymbal", 0.05][0] == 2


def test_cancel_before_boost(monkeypatch):
    calls = []

    def infer(data):
        calls.append(len(data))
        return np.zeros((len(data), 5), np.float32)

    monkeypatch.setattr(adtof, "network", lambda _: infer)

    def cancel(stage, fraction):
        if "스네어" in stage:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        adtof.detect(np.zeros((RATE, 2), np.float32), progress=cancel)
    assert calls == [100]
