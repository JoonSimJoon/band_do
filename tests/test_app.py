import os
import time

import numpy as np
import soundfile as sf
from PySide6.QtWidgets import QApplication

from band_do import project
from band_do.app import Window
from band_do.export import FORMATS, export_file

from .test_audio import groove


def test_studio(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = Window(tmp_path)
    w.show()
    p = tmp_path / "Midnight 연습 ドラム.mp3"
    sf.write(p, groove(8)[0], 44100)
    if os.getenv("BAND_MODELS"):
        (tmp_path / "models").symlink_to(
            os.path.abspath(os.environ["BAND_MODELS"]), target_is_directory=True
        )
        w.mode.setCurrentIndex(1)
    errors = []
    w.fail = errors.append
    w.open_path(p)
    for _ in range(3000):
        if not w.job:
            break
        app.processEvents()
        time.sleep(0.01)
    assert not errors and w.d, errors
    assert w.d["transcriber"] == ("adtof" if project.adtof.BUNDLED.is_file() else "dsp")
    w.seek(2.5)
    for width, height in [(1280, 800), (1440, 900), (1920, 1080)]:
        w.resize(width, height)
        app.processEvents()
        if os.getenv("BAND_SHOTS"):
            w.grab().save(f"artifacts/studio-{width}.png")
        assert w.width() == width and w.sheet.width() > 600
    w.edit.click()
    w.cell(3, 1)
    assert w.d["events"][-1]["manuallyEdited"]
    n = len(w.d["events"])
    w.delete()
    assert len(w.d["events"]) == n - 1
    w.history(False)
    assert len(w.d["events"]) == n
    w.history(True)
    assert len(w.d["events"]) == n - 1
    w.history(False)
    w.strips["drums"][0].click()
    assert w.d["mix"]["drums"]["muted"]
    w.loop_bar()
    w.backup()
    assert project.read(w.recovery)["loop"]
    w.path = tmp_path / "saved.banddo"
    assert w.save()
    d = project.read(w.path)
    assert d["undo"] and {k: v for k, v in d.items() if k != "undo"} == w.d
    w.loaded(
        project.load_song(p, tmp_path, d["mode"], "cpu", lambda *_: None, d), w.path
    )
    assert len(w.d["events"]) == n and w.d["loop"] and w.d["mix"]["drums"]["muted"]
    assert w.past
    w.history(False)
    assert len(w.d["events"]) == n - 1
    w.history(True)
    assert w.save()
    for kind, ext in FORMATS.items():
        target = tmp_path / (kind + ext)
        export_file(kind, target, d, w.tracks)
        assert target.stat().st_size > 40
    assert np.allclose(
        sf.read(tmp_path / "Drumless MR.wav")[0],
        sf.read(tmp_path / "Custom Mix.wav")[0],
    )
    w.close()
