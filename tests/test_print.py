import pypdfium2 as pdfium
from PySide6.QtWidgets import QApplication

from band_do.drums import detect, estimate, suggest
from band_do.engrave import pdf
from band_do.score import Score

from .test_audio import groove


def test_pdf(tmp_path):
    app = QApplication.instance() or QApplication([])
    events = detect(groove(8)[0])
    suggest(events)
    bpm, offset, _ = estimate(events)
    s = Score(
        {
            "events": events,
            "bpm": bpm,
            "offset": offset,
            "duration": 84,
            "tempos": {},
            "grid": "1/16",
            "threshold": 0,
            "meter": "4/4",
            "title": "한글 ドラム",
            "artist": "band_do",
        }
    )
    path = tmp_path / "score.pdf"
    pdf(s, path)
    assert app
    with pdfium.PdfDocument(path) as doc:
        assert len(doc) > 1
        img = doc[0].render(scale=1.4).to_pil()
        assert img.convert("L").getextrema()[0] < 128
        import os

        if os.getenv("BAND_SHOTS"):
            img.save("artifacts/score.png")
