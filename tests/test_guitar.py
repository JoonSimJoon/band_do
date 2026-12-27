import json
from copy import deepcopy

import mido
import numpy as np
import pytest
import soundfile as sf

from band_do import audio, guitar, project, strings, umxl
from band_do.audio import RATE
from band_do.detail import resonant_snares
from band_do.drums import event
from band_do.export import export_file, formats_for


def ignore(*_):
    pass


def test_weak_attack_and_rejection():
    x = np.zeros((RATE * 3, 2), np.float32)
    t = np.arange(int(0.14 * RATE)) / RATE
    curve = np.zeros(300)
    hits = []
    for i in range(6):
        start = 0.25 + 0.45 * i
        loud = i < 3
        if loud:
            hits.append(event("snare", start, 0.9, source="adtof"))
        n = round(start * RATE)
        tone = np.sin(2 * np.pi * 190 * t) + 0.19 * np.sin(2 * np.pi * 2100 * t)
        if i == 4:
            tone = np.sin(2 * np.pi * 9300 * t) + 0.02 * np.sin(2 * np.pi * 190 * t)
        x[n : n + len(t)] += ((0.55 if loud else 0.04) * tone * np.exp(-28 * t))[
            :, None
        ]
        if i != 5:
            curve[round(start * 100)] = 0.91 if loud else 0.032
    resonant_snares(hits, curve, x, ignore)
    added = [h for h in hits if h.get("resonanceMatch")]
    assert len(added) == 1
    assert added[0]["onsetSeconds"] == pytest.approx(1.6, abs=0.025)
    assert added[0]["velocity"] <= 50
    resonant_snares(hits, curve, x, ignore)
    assert len(hits) == 4


def test_chords_no_string_conflicts():
    notes = [[0, 0.9, p, 80] for p in (40, 47, 52, 55, 59, 64)]
    notes.extend([[0.5, 1.3, 65, 90], [0.65, 1.5, 86, 90]])
    tab = guitar.fingering(notes)
    assert len(tab) == 8
    ends = [0.0] * 6
    assert len({row[4] for row in tab[:6]}) == 6
    for start, end, pitch, _velocity, string, fret in tab:
        assert ends[string - 1] <= start < end
        assert guitar.OPEN[string - 1] + fret == pitch
        assert 0 <= fret <= 22
        ends[string - 1] = end
    assert tab[-1][-2:] == [1, 22]


def test_polyphony_silence_and_repeats():
    frames = np.zeros((100, 47), np.float32)
    frames[6:24, [0, 7, 12]] = 0.92
    frames[40:80, 7] = 0.95
    frames[82:84, 20] = 0.99
    levels = np.ones(100, np.float32)
    assert not guitar.decode_notes(frames, levels * 0, 1.6)
    tab = guitar.decode_notes(frames, levels, 1.6)
    assert [r[2] for r in tab] == [40, 47, 52, 47]
    assert len({r[4] for r in tab[:3]}) == 3
    assert tab[1][1] < tab[-1][0]


def test_unverified_model_rejected(tmp_path):
    p = tmp_path / "other.npz"
    p.write_bytes(b"not the model")
    with pytest.raises(ValueError, match="검증 실패"):
        guitar.load_model(p)


def test_project_mix_and_midi(tmp_path, monkeypatch):
    t = np.arange(2 * RATE) / RATE
    g = np.repeat(
        (0.13 * np.sin(2 * np.pi * 330 * t)).astype("float32")[:, None], 2, axis=1
    )
    tracks = {
        "drums": g * 0,
        "bass": g * 0,
        "vocals": g * 0,
        "guitar": g,
        "other": g * 0.5,
    }
    tab = guitar.fingering(
        [[0.2, 0.65, 40, 91], [0.2, 0.85, 55, 84], [0.6, 1.4, 64, 93]]
    )
    monkeypatch.setattr(project, "analyze", lambda *_: ("sha", tracks, False))
    monkeypatch.setattr(
        strings, "analyze", lambda *_: {"bass": [], "chords": [], "guitar": tab}
    )
    d = project.load_song(
        tmp_path / "곡.mp3", tmp_path, "guitar", "cpu", ignore, use_adtof=False
    )[0]
    d["offset"] = 0.4
    d["tempos"] = {"0": 100.0}
    path = tmp_path / "곡.banddo"
    project.save(path, d)
    assert project.read(path)["strings"]["guitar"] == tab
    for index, value in [(4, 0), (5, 23), (2, 10), (0, -0.1), (3, 0)]:
        invalid = deepcopy(d)
        invalid["strings"]["guitar"][0][index] = value
        with pytest.raises(ValueError):
            project.validate(invalid)
    for kind, expected in [("Guitar Only", g), ("Guitarless MR", g * 0.5)]:
        p = tmp_path / (kind + formats_for(d)[kind])
        export_file(kind, p, d, tracks)
        assert np.max(abs(sf.read(p)[0] - expected)) < 2e-7
    p = tmp_path / "tab.mid"
    export_file("Guitar TAB MIDI", p, d, tracks)
    t = 0
    notes = []
    for msg in mido.MidiFile(p):
        t += msg.time
        if msg.type == "note_on":
            notes.append((t, msg.note, msg.velocity))
    np.testing.assert_allclose(notes, [(r[0], r[2], r[3]) for r in tab], atol=0.001)
    assert "Guitar TAB PDF" not in formats_for({"mode": "umxl"})


@pytest.mark.skipif(not guitar.MODEL.is_file(), reason="optional local guitar weights")
def test_guitar_cache_cancel_and_residual(tmp_path, monkeypatch):
    t = np.arange(RATE * 5 + 1) / RATE
    x = np.array(
        [0.3 * np.sin(2 * np.pi * t * 220), 0.12 * np.sin(2 * np.pi * 440 * t)],
        np.float32,
    ).T
    path = tmp_path / "band.wav"
    sf.write(path, x, RATE, subtype="FLOAT")

    def separator(*_):
        return lambda y: {k: y * float(k == "other") for k in audio.NAMES}

    monkeypatch.setattr(umxl, "make_separator", separator)

    def cancel(stage, fraction):
        if "기타 분리" in stage and fraction > 0:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        audio.analyze(path, tmp_path, "guitar", progress=cancel)
    assert not list((tmp_path / "cache").rglob("index.json"))
    _, tracks, cached = audio.analyze(path, tmp_path, "guitar")
    assert not cached and len(tracks) == 5
    assert np.max(abs(sum(tracks.values()) - x)) < 1e-6
    assert np.std(tracks["guitar"]) > 1e-4 and np.std(tracks["other"]) > 1e-4
    assert audio.analyze(path, tmp_path, "guitar")[2]
    index = next((tmp_path / "cache").rglob("index.json"))
    assert "guitar" in json.loads(index.read_text())
    index.with_name("guitar.wav").write_bytes(b"bad")
    assert not audio.analyze(path, tmp_path, "guitar")[2]
    assert not guitar.transcribe(np.zeros((40, 2), np.float32), ignore)
