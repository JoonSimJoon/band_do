import numpy as np

from band_do.audio import RATE
from band_do.player import Player, mix, stretch


def data():
    x = (
        np.sin(np.arange(RATE * 2) * 2 * np.pi * 440 / RATE)
        .astype("float32")[:, None]
        .repeat(2, axis=1)
        * 0.3
    )
    tracks = {"drums": x, "other": x * 0.5}
    d = {
        "speed": 1.0,
        "duration": 2.0,
        "mix": {k: {"gain": 1.0, "muted": k == "drums", "solo": False} for k in tracks},
        "a": 0.1,
        "b": 0.2,
        "loop": True,
        "bpm": 120,
        "offset": 0,
        "tempos": {},
        "grid": "1/16",
        "meter": "4/4",
        "threshold": 0,
        "events": [],
        "metro": False,
        "count": False,
    }
    return tracks, d


def test_loop():
    tracks, d = data()
    p = Player()
    p.set_audio(tracks, d)
    p.seek(0.1)
    p.playing = True
    out = np.empty((RATE, 2), np.float32)
    p.callback(out, RATE, None, None)
    assert np.allclose(out, np.tile(tracks["other"][4410:8820], (10, 1)))
    assert np.array_equal(mix(tracks, d["mix"])[0], tracks["other"])
    p.pause()
    p.callback(out, RATE, None, None)
    assert not out.any()
    d["metro"] = True
    d["loop"] = False
    p.configure(d)
    p.seek(0)
    p.playing = True
    p.callback(out, RATE, None, None)
    assert np.max(abs(out[:800] - tracks["other"][:800])) > 0.1


def test_speed():
    tracks, _ = data()
    for speed in [0.6, 0.85, 1.25]:
        r = stretch(tracks, speed)
        assert np.array_equal(r["drums"], 2 * r["other"])
        hz = np.argmax(np.abs(np.fft.rfft(r["drums"][:, 0]))) * RATE / len(r["drums"])
        assert abs(hz - 440) < 2


def test_count_in_and_long_loop():
    tracks, d = data()
    d.update(count=True, metro=False)
    p = Player()
    p.set_audio(tracks, d)
    p.seek(0.1)
    p.playing = True
    p.interval = RATE // 2
    p.pre = RATE * 2
    out = np.empty((RATE * 2, 2), "float32")
    p.callback(out, len(out), None, None)
    assert p.pos == 4410 and np.max(np.abs(out)) > 0.1
    ref = np.tile(tracks["other"][4410:8820], (20, 1))
    for _ in range(90):
        p.callback(out, len(out), None, None)
        assert np.array_equal(out, ref)
