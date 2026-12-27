import time
from copy import deepcopy

import pytest
import soundfile as sf
from PySide6.QtWidgets import QApplication, QMessageBox

from band_do import audio, guitar, project
from band_do.app import Window

from .test_audio import groove


def wait_for_jobs(w, app):
    deadline = time.monotonic() + 25
    while w.job:
        app.processEvents()
        assert time.monotonic() < deadline
        time.sleep(0.005)
    app.processEvents()


def test_expand_installs_resumes_and_restores_edits(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    w = Window(tmp_path)
    w.show()
    errors = []
    w.fail = errors.append
    path = tmp_path / "연습.wav"
    sf.write(path, groove(4)[0], audio.RATE)
    w.transcriber.setCurrentText("DSP · 3종")
    w.open_path(path)
    wait_for_jobs(w, app)
    assert not errors and set(w.tracks) == {"drums", "other"}
    w.remember()
    w.d["markers"] = [["여기", 1.1]]
    w.d["events"][0]["manuallyEdited"] = True
    w.d["mix"]["drums"]["gain"] = 0.62
    w.d["preset"] = deepcopy(w.d["mix"])
    w.path = tmp_path / "old.banddo"
    assert w.save()
    before = deepcopy(w.d)
    old_data = w.path.read_bytes()
    w.seek(1.25)
    w.mode.setCurrentIndex(1)
    assert w.expand_btn.isVisible() and "4트랙" in w.expand_btn.text()
    calls = []

    def install(folder, progress, local):
        assert folder == tmp_path / "models" and local is None
        calls.append("install")

    def analyze(src, home, mode, device, progress):
        calls.append(mode)
        if "install" not in calls:
            raise audio.ModelRequired("모델 필요")
        x = audio.decode(src)
        return audio.digest(src), dict.fromkeys(audio.NAMES, x / 4), False

    monkeypatch.setattr(project, "analyze", analyze)
    monkeypatch.setattr(audio, "install", install)
    monkeypatch.setattr(
        QMessageBox,
        "exec",
        lambda self: self.button(QMessageBox.StandardButton.Cancel).click(),
    )
    w.expand_btn.click()
    wait_for_jobs(w, app)
    assert w.d == before and not w.dirty and calls == ["umxl"]

    def accept(prompt):
        assert "모델 필요" in prompt.text()
        next(b for b in prompt.buttons() if "다운로드" in b.text()).click()

    monkeypatch.setattr(QMessageBox, "exec", accept)
    w.expand_btn.click()
    wait_for_jobs(w, app)
    assert not errors and calls == ["umxl", "umxl", "install", "umxl"]
    assert w.player.time == pytest.approx(1.25)
    assert w.dirty and w.path.read_bytes() == old_data
    assert w.d["events"] == before["events"] and w.d["markers"] == before["markers"]
    assert set(w.strips) == set(w.d["preset"]) == set(audio.NAMES)
    assert w.d["mix"]["drums"]["gain"] == 0.62
    assert w.past and w.save()
    assert project.read(w.path)["mode"] == "umxl"
    w.close()


def test_expand_failure_leaves_current_mix_intact(tmp_path, monkeypatch):
    path = tmp_path / "song.wav"
    sf.write(path, groove(2)[0], audio.RATE)
    current = project.load_song(
        path, tmp_path, "direct", "cpu", lambda *_: None, use_adtof=False
    )[0]
    before = deepcopy(current)

    def mismatch(*_):
        return "other", dict.fromkeys(audio.NAMES, audio.decode(path)), False

    monkeypatch.setattr(project, "analyze", mismatch)
    with pytest.raises(ValueError, match="일치"):
        project.expand_tracks(current, tmp_path, "umxl", "cpu", lambda *_: None)
    assert current == before


def test_cache_cancel_never_recomputes(tmp_path, monkeypatch):
    path = tmp_path / "song.wav"
    sf.write(path, groove(2)[0], audio.RATE)
    audio.analyze(path, tmp_path, "direct")

    def cancel(msg, fraction):
        if msg == "캐시 재사용":
            raise InterruptedError

    monkeypatch.setattr(audio, "separate", lambda *_: pytest.fail("cache cancelled"))
    with pytest.raises(InterruptedError):
        audio.analyze(path, tmp_path, "direct", progress=cancel)


def test_available_modes_and_saved_preference(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(audio, "available", lambda _: True)
    monkeypatch.setattr(guitar, "MODEL", tmp_path / "guitar.npz")
    w = Window(tmp_path)
    assert w.mode.currentIndex() == 1
    w.close()
    guitar.MODEL.touch()
    w = Window(tmp_path)
    assert w.mode.currentIndex() == 3
    w.settings.setValue("mode", 0)
    w.settings.sync()
    w.close()
    w = Window(tmp_path)
    assert w.mode.currentIndex() == 0
    w.close()
    app.processEvents()
