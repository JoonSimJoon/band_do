from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .engrave import guitar_tab, has_pickup, label, line, staff, tablature

COLORS = {
    "drums": "#f9af73",
    "bass": "#b29afc",
    "guitar": "#f38fad",
    "other": "#6ab3fa",
    "vocals": "#55d8bb",
    "master": "#87a3bb",
}
NAMES = {
    "drums": "Drums",
    "bass": "Bass",
    "guitar": "Guitar",
    "other": "Other",
    "vocals": "Vocals",
    "master": "Overview",
}


def clock(t):
    return f"{int(t // 60):02}:{t % 60:05.2f}"


class Wave(QWidget):
    seek = Signal(float)

    def __init__(self, win, key):
        super().__init__()
        self.win, self.key = win, key
        self.setMinimumHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("클릭하거나 드래그하여 재생 위치 이동")
        self.setAccessibleName(NAMES[key] + " 파형")
        self.path = None

    def region(self):
        d = self.win.d
        width = d["duration"] / (1 if self.key == "master" else self.win.zoom)
        start = max(
            0, min(d["duration"] - width, self.win.player.time // width * width)
        )
        return start, width

    def mousePressEvent(self, e):
        start, width = self.region()
        self.seek.emit(start + width * e.position().x() / self.width())

    def mouseMoveEvent(self, e):
        self.mousePressEvent(e)

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        d = self.win.d
        s = self.win.player.score
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#141c25"))
        start, width = self.region()
        scale = w / width

        def x(t):
            return (t - start) * scale

        if d["loop"]:
            p.fillRect(
                QRectF(x(d["a"]), 0, (d["b"] - d["a"]) * scale, h), QColor("#174039")
            )
        master = self.key == "master"
        last = -90
        for i, t in enumerate(s.starts):
            u = x(t)
            if u < 0 or u - last < (86 if master else 14):
                continue
            if u > w:
                break
            line(p, u, 0, u, h, 1, "#334352")
            if master:
                label(
                    p,
                    u + 3,
                    13,
                    f"{i + 1}  ·  {int(t // 60)}:{int(t % 60):02}",
                    10,
                    False,
                    "#aec2d4",
                )
            last = u
        key = (w, h, start, width)
        if self.path != key:
            vals = self.win.waves[self.key]
            center = h * 0.6 if master else h * 0.5
            amp = (h - center - 3) / max(0.02, float(vals.max()))
            step = len(vals) * width / d["duration"] / w
            idx = len(vals) * start / d["duration"]
            path = QPainterPath()
            for i in range(w):
                a = int(idx + i * step)
                v = max(
                    0.6,
                    amp
                    * float(
                        vals[a : max(a + 1, int(idx + (i + 1) * step))].max(initial=0)
                    ),
                )
                path.moveTo(i, center - v)
                path.lineTo(i, center + v)
            self.shape = path
            self.path = key
        p.setPen(QPen(QColor(COLORS[self.key]), 1))
        p.drawPath(self.shape)
        for _, t in d["markers"]:
            line(p, x(t), 0, x(t), h, 1.5, "#ffd170")
        line(p, x(self.win.player.time), 0, x(self.win.player.time), h, 2, "#ffffff")
        p.end()


class Sheet(QWidget):
    seek = Signal(float)

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("마디를 클릭해 해당 박으로 이동")
        self.setMinimumHeight(130)

    def geometry_info(self):
        s = self.win.player.score
        pickup = int(self.win.chart.currentIndex() == 2 and has_pickup(s))
        b = (
            -1
            if pickup and self.win.player.time < s.starts[0]
            else s.bar(self.win.player.time)
        )
        cols = max(1, self.width() // 400)
        w = self.width() / cols
        h = min(w * 0.375, self.height())
        rows = max(1, int(self.height() / h))
        n = rows * cols
        start = (
            (b + pickup) // n * n - pickup
            if self.win.page.isChecked()
            else min(b, max(-pickup, len(s.notes) - n))
        )
        return s, b, start, cols, w, h, rows

    def mousePressEvent(self, e):
        s, _, start, cols, w, h, rows = self.geometry_info()
        pt = e.position()
        b = start + int(pt.y() / h) * cols + int(pt.x() / w)
        if b < len(s.notes) and pt.y() < h * rows:
            fraction = max(0, min(1, ((pt.x() % w) / w * 480 - 54) / 418))
            self.seek.emit(
                s.time(b, fraction * s.length) if b >= 0 else fraction * s.starts[0]
            )

    def paintEvent(self, e):
        s, b, start, cols, w, h, rows = self.geometry_info()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#fafbf9"))
        for i in range(min(rows * cols, len(s.notes) - start)):
            r = QRectF(i % cols * w, i // cols * h, w, h)
            active = start + i == b
            draw = (staff, tablature, guitar_tab)[self.win.chart.currentIndex()]
            draw(p, r, s, start + i, active)
            if active:
                t = (
                    max(0, s.tick(self.win.player.time) - b * s.length)
                    if b >= 0
                    else self.win.player.time / s.starts[0] * s.length
                )
                x = r.x() + w * (54 + 418 * t / s.length) / 480
                line(p, x, r.top() + h * 0.17, x, r.bottom() - h * 0.1, 1.5, "#009373")
        p.end()
