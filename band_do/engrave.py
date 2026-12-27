"""Vector drum engraving for widgets and print."""

import math

from PySide6.QtCore import QLineF, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)

from .drums import CYMBALS, KIT, soft_snare
from .strings import SHAPES, chord_name, position

INK = "#14212c"


def label(p, x, y, text, size=11, bold=False, color=INK):
    f = QFont()
    f.setPixelSize(size)
    f.setBold(bold)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QPointF(x, y), str(text))


def line(p, x, y, u, v, w=1, col=INK):
    p.setPen(QPen(QColor(col), w))
    p.drawLine(QLineF(x, y, u, v))


def rest(p, x, y, d):
    if d >= 480:
        for a, b, c, e in [
            (-2, -8, 3, -2),
            (3, -2, -2, 2),
            (-2, 2, 2, 6),
            (2, 6, -2, 6),
            (-2, 6, 0, 9),
        ]:
            line(p, x + a, y + b, x + c, y + e, 2)
    else:
        line(p, x + 3, y - 6, x - 1, y + 6, 1.5)
        for i in range(1 + (d <= 120) + (d == 60)):
            p.setBrush(QColor(INK))
            p.drawEllipse(QPointF(x - 1 - i, y - 5 + 4 * i), 1.5, 1.5)
            line(p, x - 1 - i, y - 4 + 4 * i, x + 3 - i, y - 6 + 4 * i)


def staff(p, rect, s, b, active=False, sticks=True, screen=True):
    p.save()
    p.translate(rect.topLeft())
    p.scale(rect.width() / 480, rect.height() / 180)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if active:
        p.fillRect(QRectF(0, 0, 480, 180), QColor("#d6f6ed"))
    label(p, 8, 18, b + 1, 12, True)
    if not b or s.bpms[b] != s.bpms[b - 1]:
        label(p, 40, 18, f"{s.bpms[b]:g} bpm", 11)
    for j in range(5):
        line(p, 6, 68 + j * 10, 476, 68 + j * 10, 0.85)
    for x in (6, 476):
        line(p, x, 68, x, 108, 1.4)
    for x in (16, 22):
        line(p, x, 77, x, 99, 3.5)
    label(p, 30, 87, s.num, 18, True)
    label(p, 30, 105, s.den, 18, True)
    for foot in (False, True):
        seq = list(s.voice(b, foot))
        direction = 1 if foot else -1

        def beamable(i, j, seq=seq):
            if j < 0 or j >= len(seq):
                return False
            t, d, h = seq[i]
            u, v, k = seq[j]
            return h and k and t // 480 == u // 480 and max(d, v) < 480

        for i, (t, d, hits) in enumerate(seq):
            x = 54 + 418 * t / s.length
            if not hits:
                rest(p, x, 88 + direction * 12, d)
                continue
            ys = []
            for e in hits:
                name = e["instrument"]
                _, step, octave, _ = KIT[name]
                y = 108 - 5 * ((octave - 4) * 7 + "CDEFGAB".index(step) - 2)
                ys.append(y)
                col = (
                    (
                        "#087765"
                        if e["manuallyEdited"]
                        else "#ba5d1c"
                        if e["confidence"] < 0.4
                        else INK
                    )
                    if screen
                    else INK
                )
                if name in CYMBALS:
                    line(p, x - 4, y - 4, x + 4, y + 4, 1.8, col)
                    line(p, x - 4, y + 4, x + 4, y - 4, 1.8, col)
                else:
                    p.save()
                    p.translate(x, y)
                    p.rotate(-22)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(col))
                    p.drawEllipse(QPointF(), 5.5, 3.9)
                    p.restore()
                if soft_snare(e):
                    # Parentheses identify tentative quiet notes even in a monochrome PDF.
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(col), 1.15))
                    bounds = QRectF(x - 8, y - 7, 16, 14)
                    for angle in (-44, 136):
                        p.drawArc(bounds, angle * 16, 88 * 16)
                if name == "open":
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QPointF(x, y - 10), 3, 3)
            if sticks and not foot:
                label(p, x - 4, 29, "".join(e["sticking"] for e in hits), 11, True)
            stem = x - 4 * direction
            end = 140 if foot else 39
            line(p, stem, min(ys) if foot else max(ys), stem, end, 1.55)
            if d < 480:
                for j in range(1 + int(d <= 120) + int(d == 60)):
                    y = end - j * direction * 5
                    if beamable(i, i + 1):
                        line(p, stem, y, stem + 418 * d / s.length, y, 3)
                    elif not beamable(i, i - 1):
                        line(p, stem, y, stem + 6, y - direction * 9, 2)
            if d in (80, 160) and t % (d * 3) == d:
                label(p, x, 158 if foot else 54, "3", 10)
    p.restore()


def spaced(anchors, left, right, gap):
    """Spread tightly clustered labels, preserving order and bar boundaries."""
    if not anchors:
        return []
    gap = min(gap, (right - left) / max(1, len(anchors) - 1))
    result = []
    for i, x in enumerate(anchors):
        lower = result[-1] + gap if i else left
        result.append(min(max(x, lower), right - (len(anchors) - 1 - i) * gap))
    return result


def has_pickup(s):
    chart = s.d.get("strings", {}).get("guitar")
    return bool(chart and chart[0][0] < s.starts[0])


def guitar_tab(p, rect, s, b, active=False, sticks=True, screen=True):
    tablature(p, rect, s, b, active, sticks, screen, guitar=True)


def tablature(p, rect, s, b, active=False, sticks=True, screen=True, *, guitar=False):
    chart = s.d["strings"]
    p.save()
    p.translate(rect.topLeft())
    p.scale(rect.width() / 480, rect.height() / 180)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bg = QColor("#d6f6ed" if active else "#fafbf9" if screen else "#ffffff")
    p.fillRect(QRectF(0, 0, 480, 180), bg)
    label(p, 9, 22, b + 1 if b >= 0 else "Intro", 13, True, "#536477")
    start, end = s.starts[b : b + 2] if b >= 0 else (0, s.starts[0])

    def x(t):
        return 54 + 418 * (t - start) / (end - start)

    strings = "GDAEB" if any(v[2] < 28 for v in chart["bass"]) else "GDAE"
    if guitar:
        strings = "eBGDAE"
    top = 55 if guitar else 70
    bottom = top + 20 * (len(strings) - 1)
    for i in range(s.num + 1):
        u = 54 + 418 * i / s.num
        line(p, u, top - 10, u, bottom + 9, 1.3 if i in (0, s.num) else 0.7, "#9eaebb")
    for i, name in enumerate(strings):
        y = top + 20 * i
        label(p, 22, y + 5, name, 13, True, "#536477")
        line(p, 44, y, 472, y, 0.85, "#536477")
    chords = [
        (x(t) - 4, code)
        for t, stop, code in chart["chords"]
        if t < end and stop > start and (t >= start or stop - start >= 0.12)
    ]
    chord_x = spaced([u for u, _ in chords], 49, 426, 54)
    for (_, code), u in zip(chords, chord_x, strict=True):
        label(p, u, 23, chord_name(code), 20, True, "#116657")
        if not guitar:
            label(p, u, 42, SHAPES[code], 11, False, "#526276")
    rows = [[] for _ in strings]
    for t, _, pitch, _velocity, *tab in chart["guitar" if guitar else "bass"]:
        if t >= end:
            break
        if t < start:
            continue
        i, fret = (tab[0] - 1, tab[1]) if guitar else position(pitch)
        rows[i].append((x(t), fret))
    for i, entries in enumerate(rows):
        y = top + 20 * i
        gap = 21 if any(fret >= 10 for _, fret in entries) else 15
        positions = spaced([u for u, _ in entries], 54, 461, gap)
        for (_, fret), u in zip(entries, positions, strict=True):
            width = 19 if fret >= 10 else 11
            p.fillRect(QRectF(u - width / 2, y - 8, width, 16), bg)
            label(p, u - width / 2 + 1, y + 5, fret, 14, True)
    p.restore()


def pdf(
    s,
    path,
    landscape=False,
    sticks=True,
    per_line=2,
    gap=12,
    *,
    strings=False,
    guitar=False,
):
    writer = QPdfWriter(str(path))
    writer.setResolution(144)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(
        QPageLayout.Orientation.Landscape
        if landscape
        else QPageLayout.Orientation.Portrait
    )
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
    p = QPainter(writer)
    if not p.isActive():
        raise OSError("PDF를 만들 수 없습니다.")
    try:
        width = writer.width() / per_line
        height = width * 180 / 480
        rows = max(1, int((writer.height() - 144) // (height + gap)))
        count = rows * per_line
        pickup = int(guitar and has_pickup(s))
        for index, b in enumerate(range(-pickup, len(s.notes))):
            i = index % count
            if not i:
                if index and not writer.newPage():
                    raise OSError("PDF 페이지 오류")
                label(p, 8, 42, s.d["title"][:45], 31, True)
                label(
                    p,
                    8,
                    79,
                    (
                        "GUITAR TAB   /   E A D G B E   ·   Draft"
                        if guitar
                        else "BASS TAB   /   GUITAR CHORDS   ·   E A D G B E"
                        if strings
                        else s.d["artist"][:55]
                    )
                    + "    /    "
                    + s.d["meter"]
                    + f"    /    {s.bpms[0]:g} BPM",
                    20,
                )
                label(
                    p,
                    writer.width() - 90,
                    writer.height() - 12,
                    f"{index // count + 1} / {math.ceil((len(s.notes) + pickup) / count)}",
                    16,
                )
            draw = guitar_tab if guitar else tablature if strings else staff
            draw(
                p,
                QRectF(
                    (i % per_line) * width,
                    105 + (i // per_line) * (height + gap),
                    width,
                    height,
                ),
                s,
                b,
                sticks=sticks,
                screen=False,
            )
    finally:
        p.end()
