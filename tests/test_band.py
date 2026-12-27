import mido
import numpy as np
import pytest
import soundfile as sf

from band_do import audio, project, strings
from band_do.audio import RATE
from band_do.detail import recover_snares
from band_do.drums import event
from band_do.engrave import spaced
from band_do.export import export_file, formats_for
from band_do.player import gains


def stereo(x):
    return np.repeat(x.astype("float32")[:, None], 2, axis=1)


def ignore(*_):
    pass


@pytest.mark.parametrize(
    "partials", [[1, 0.5, 0.25], [0.35, 1, 0.4, 0.3], [0.6, 1, 0.5, 0.2]]
)
def test_bass_octaves(partials):
    pitches = [
        28,
        30,
        33,
        35,
        37,
        38,
        42,
        45,
        48,
        50,
        52,
        54,
        57,
        60,
        63,
        65,
        35,
        31,
        23,
        26,
        29,
        40,
        45,
        46,
    ]
    t = np.arange(RATE // 2) / RATE

    def tone(n):
        phase = 2 * np.pi * t * 440 * 2 ** ((n - 69) / 12)
        return sum(v * np.sin(i * phase) for i, v in enumerate(partials, 1)) * np.exp(
            -2.4 * t
        )

    x = np.concatenate([tone(n) for n in pitches])
    x += np.random.default_rng(316).normal(0, 0.002, x.shape)
    notes = strings.bass_notes(stereo(x), ignore)
    assert [n[2] for n in notes] == pitches
    assert all(
        a <= i * 0.5 + 0.25 < b and 0 < v <= 127 for i, (a, b, _, v) in enumerate(notes)
    )
    for note in pitches:
        i, fret = strings.position(note)
        assert (*strings.BASS, 23)[i] + fret == note


def test_triads_and_fingerings():
    t = np.arange(RATE) / RATE
    for code, fingering in enumerate(strings.SHAPES):
        notes = [
            n + int(f)
            for n, f in zip(strings.TUNING, fingering, strict=True)
            if f != "x"
        ]
        assert {n % 12 for n in notes} == {
            code % 12,
            (code + (3 if code >= 12 else 4)) % 12,
            (code + 7) % 12,
        }
        chord = sum(np.sin(2 * np.pi * t * 440 * 2 ** ((n - 69) / 12)) for n in notes)
        assert strings.guitar_chords(stereo(chord), [], ignore)[0][2] == code
    silent = np.zeros((RATE, 2), np.float32)
    assert strings.analyze({"bass": silent, "other": silent}, ignore) == {
        "bass": [],
        "chords": [],
    }


def test_separation_leakage_and_cancel():
    t = np.arange(RATE * 5) / RATE
    bass = stereo(0.4 * np.sin(2 * np.pi * 100 * t))
    other = stereo(0.25 * np.sin(2 * np.pi * 950 * t))
    source = {"bass": bass * 0.85 + other * 0.1, "other": bass * 0.15 + other * 0.9}
    mixed = audio.enhance(source, ignore)
    assert np.max(abs(sum(mixed.values()) - bass - other)) < 1e-6
    assert np.vdot(mixed["other"], bass) < 0.45 * np.vdot(source["other"], bass)
    assert np.vdot(mixed["other"], other) > 0.95 * np.vdot(other, other)

    def cancel(*_):
        raise InterruptedError

    with pytest.raises(InterruptedError):
        audio.enhance(source, cancel)
    assert gains(
        {
            "a": {"gain": 1, "solo": True, "muted": True},
            "b": {"gain": 0.5, "solo": False, "muted": False},
        }
    ) == {"a": 0, "b": 0.5}


def test_cymbal_leak_and_body():
    t = np.arange(RATE) / RATE
    curve = np.zeros(100)
    curve[50] = 0.36
    for body, expected in [(0, False), (0.3, True)]:
        x = stereo(
            body * np.sin(2 * np.pi * 190 * t)
            + 0.1 * np.sin(2 * np.pi * 9000 * t)
            + 0.03 * np.sin(2 * np.pi * 600 * t)
        )
        hits = [event("cymbal", 0.51)]
        recover_snares(hits, curve, 1, 0.008, audio=x)
        assert any(e["instrument"] == "snare" for e in hits) == expected
        primary = [event("hat", 0.5), event("snare", 0.505, 0.42, source="adtof")]
        recover_snares(primary, curve, 1, 0.008, audio=x)
        assert any(e["instrument"] == "snare" for e in primary) == expected


def test_string_project(tmp_path, monkeypatch):
    t = np.arange(RATE * 2) / RATE
    tracks = {
        "bass": stereo(0.2 * np.sin(2 * np.pi * 110 * t)),
        "other": stereo(
            0.1 * sum(np.sin(2 * np.pi * f * t) for f in (220, 277.18, 329.63))
        ),
        "drums": stereo(t * 0),
        "vocals": stereo(t * 0),
    }
    monkeypatch.setattr(project, "analyze", lambda *_: ("test", tracks, False))
    d = project.load_song(
        tmp_path / "track.wav", tmp_path, "umxl", "cpu", ignore, use_adtof=False
    )[0]
    assert d["strings"]["bass"][0][2] == 45
    assert d["strings"]["chords"][0][2] == 9
    d["enhanced"] = True
    target = tmp_path / "test.banddo"
    project.save(target, d)
    assert project.read(target)["strings"] == d["strings"]
    for kind in [
        "Bass MIDI",
        "Guitar Chords MIDI",
        "Bass Only",
        "Bassless MR",
        "No Vocals MR",
        "Other Only",
        "No Other MR",
    ]:
        path = tmp_path / (kind + formats_for(d)[kind])
        export_file(kind, path, d, tracks)
        if path.suffix == ".mid":
            assert any(m.type == "note_on" for m in mido.MidiFile(path))
        else:
            expected = {
                "Bass Only": tracks["bass"],
                "Bassless MR": tracks["other"],
                "No Vocals MR": sum(tracks.values()),
                "Other Only": tracks["other"],
                "No Other MR": tracks["bass"],
            }[kind]
            assert np.max(abs(sf.read(path)[0] - expected)) < 2e-7
    d["strings"]["chords"][0][2] = 24
    with pytest.raises(ValueError):
        project.validate(d)
    assert spaced([407, 419, 425], 49, 426, 54) == [318, 372, 426]
