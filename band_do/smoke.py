"""Local bundle diagnostic using a generated tone and a temporary workspace."""

import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from . import guitar
from .export import export_file
from .project import load_song


def smoke(app, window, folder=None):
    import sounddevice
    import torch

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "리듬 テスト.mp3"
        t = np.arange(88200) / 44100
        sf.write(src, np.sin(t * 2 * np.pi * 64) * np.exp(-(t % 0.5) * 20) * 0.5, 44100)
        if folder:
            (root / "models").symlink_to(
                Path(folder).resolve(), target_is_directory=True
            )
        result = load_song(
            src,
            root,
            ("guitar" if guitar.MODEL.exists() else "umxl") if folder else "dsp",
            "cpu",
            lambda *_: None,
        )
        window.loaded(result)
        app.processEvents()
        if window.grab().isNull() or not window.d["events"]:
            raise RuntimeError("UI or detection")
        checks = [
            ("PDF", "pdf"),
            ("MIDI", "mid"),
            ("MusicXML", "musicxml"),
            ("Custom Mix", "wav"),
        ]
        if folder:
            window.chart.setCurrentIndex(1)
            window.select_chart(1)
            app.processEvents()
            if window.sheet.grab().isNull():
                raise RuntimeError("TAB")
            checks.extend([("Bass TAB + Guitar PDF", "pdf"), ("Bass Only", "wav")])
            if "guitar" in window.tracks:
                window.chart.setCurrentIndex(2)
                window.select_chart(2)
                app.processEvents()
                if window.sheet.grab().isNull():
                    raise RuntimeError("Guitar TAB")
                checks.extend(
                    [
                        ("Guitar TAB PDF", "pdf"),
                        ("Guitar TAB MIDI", "mid"),
                        ("Guitar Only", "wav"),
                        ("Guitarless MR", "wav"),
                    ]
                )
        for kind, ext in checks:
            p = root / ("score." + ext)
            export_file(kind, p, window.d, window.tracks)
            if p.stat().st_size < 40:
                raise RuntimeError(kind)
        print(
            "band_do smoke OK",
            torch.__version__,
            sounddevice.get_portaudio_version(),
            list(window.tracks),
            window.d["transcriber"],
        )
        window.close()
    return 0
