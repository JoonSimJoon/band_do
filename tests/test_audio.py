import os
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from band_do.audio import RATE, analyze, decode, install


def groove(seconds=8):
    x = np.zeros((RATE * seconds, 2), "float32")
    rng = np.random.default_rng(8)
    t = np.arange(int(0.18 * RATE)) / RATE
    hits = []
    for i in range(seconds * 4 - 1):
        start = 0.2 + i * 0.25
        for name, w in [
            ("hat", np.sin(2 * np.pi * 9500 * t) * np.exp(-70 * t) * 0.25),
            ("kick", np.sin(2 * np.pi * 65 * t) * np.exp(-22 * t) * 0.6),
            (
                "snare",
                (np.sin(2 * np.pi * 190 * t) + rng.standard_normal(len(t)) * 0.26)
                * np.exp(-28 * t)
                * 0.4,
            ),
        ]:
            if name == "kick" and i % 4 != 0 or name == "snare" and i % 4 != 2:
                continue
            hits.append((name, start))
            s = round(start * RATE)
            x[s : s + len(t)] += w[:, None]
    return x, hits


@pytest.mark.parametrize("ext", ["mp3", "flac", "wav"])
def test_decode(tmp_path, ext):
    p = tmp_path / ("드럼 練習 " + "long" * 26 + "." + ext)
    sf.write(p, groove(2)[0], RATE)
    assert abs(len(decode(p)) - 2 * RATE) < 1500
    with pytest.raises(ValueError):
        decode(p.rename(tmp_path / "bad.txt"))


def test_cache(tmp_path):
    p = tmp_path / "x.wav"
    p.write_bytes(b"broken")
    with pytest.raises(sf.LibsndfileError):
        decode(p)
    x = groove(2)[0]
    sf.write(p, x, RATE, subtype="FLOAT")
    _, tracks, hit = analyze(p, tmp_path)
    assert not hit and np.allclose(sum(tracks.values()), x, atol=1e-6)
    assert analyze(p, tmp_path)[2]
    next((tmp_path / "cache").rglob("drums.wav")).write_bytes(b"bad")
    assert not analyze(p, tmp_path)[2]

    def cancel(*args):
        if args[0].startswith("저장"):
            raise InterruptedError()

    with pytest.raises(InterruptedError):
        analyze(p, tmp_path, "direct", progress=cancel)
    assert len(list((tmp_path / "cache").iterdir())) == 1


def test_failure(tmp_path, monkeypatch):
    def fail(*a, **kw):
        raise OSError("network")

    monkeypatch.setattr("urllib.request.urlopen", fail)
    with pytest.raises(OSError):
        install(tmp_path / "models", lambda *_: None)
    assert not list((tmp_path / "models").iterdir())
    p = tmp_path / "x.wav"
    sf.write(p, groove(1)[0], RATE)
    with pytest.raises(FileNotFoundError):
        analyze(p, tmp_path, "umxl")
    monkeypatch.setattr(shutil, "disk_usage", lambda *_: type("Disk", (), {"free": 1}))
    with pytest.raises(OSError, match="공간"):
        analyze(p, tmp_path)


@pytest.mark.skipif(not os.getenv("BAND_MODELS"), reason="optional UMX-L files")
def test_real_model(tmp_path):
    (tmp_path / "models").symlink_to(
        Path(os.environ["BAND_MODELS"]).resolve(), target_is_directory=True
    )
    x = groove(4)[0]
    p = tmp_path / "test.mp3"
    sf.write(p, x, RATE)
    for dev in os.getenv("BAND_DEVICES", "cpu").split(","):
        progress = []
        _, tracks, _ = analyze(
            p, tmp_path, "umxl", dev, lambda msg, f, log=progress: log.append(msg)
        )
        print(dev, progress, {k: float(np.max(np.abs(v))) for k, v in tracks.items()})
        assert not any("가속 실패" in m for m in progress)
        assert len(tracks) == 4 and np.allclose(
            sum(tracks.values()), decode(p), atol=2e-5
        )


def test_model_rejects_unverified_files(tmp_path):
    sample = tmp_path / "unverified"
    sample.mkdir()
    for name in ("bass", "other", "vocals", "drums"):
        (sample / (name + ".pth")).write_bytes(b"bad")
    with pytest.raises(ValueError, match="검증"):
        install(tmp_path / "models", lambda *_: None, sample)
    assert not list((tmp_path / "models").iterdir())


def test_safe_writes(tmp_path):
    from band_do.export import export_file
    from band_do.project import atomic

    p = tmp_path / "original.wav"
    p.write_bytes(b"keep")

    def fail(target):
        target.write_bytes(b"incomplete")
        raise OSError("disk full")

    with pytest.raises(OSError):
        atomic(p, fail)
    with pytest.raises(ValueError):
        export_file("Custom Mix", p, {"sourceAudio": str(p)}, {})
    assert p.read_bytes() == b"keep" and list(tmp_path.iterdir()) == [p]
