"""One grid for engraving, editing, export and playback. Tempo changes at bar boundaries."""

import bisect
from xml.etree import ElementTree as ET

import mido

from .drums import CYMBALS, KIT, soft_snare

PPQ = 480
GRIDS = {"1/4": 480, "1/8": 240, "1/16": 120, "1/32": 60, "1/8 T": 160, "1/16 T": 80}
TYPES = {
    480: "quarter",
    240: "eighth",
    120: "16th",
    60: "32nd",
    160: "eighth",
    80: "16th",
}


class Score:
    def __init__(self, d):
        self.d = d
        self.num, self.den = map(int, d["meter"].split("/"))
        self.length = PPQ * 4 * self.num // self.den
        self.step = GRIDS[d["grid"]]
        self.starts = [d["offset"]]
        self.bpms = []
        bpm = d["bpm"]
        while self.starts[-1] < d["duration"] or not self.bpms:
            bpm = d["tempos"].get(str(len(self.bpms)), bpm)
            self.bpms.append(bpm)
            self.starts.append(self.starts[-1] + self.length / PPQ * 60 / bpm)
        self.notes = [{} for _ in self.bpms]
        for e in d["events"]:
            if e["confidence"] < d["threshold"] and not e["manuallyEdited"]:
                continue
            tick = max(0, round(self.tick(e["onsetSeconds"]) / self.step) * self.step)
            b, t = divmod(tick, self.length)
            if b >= len(self.notes):
                b, t = len(self.notes) - 1, self.length - self.step
            self.notes[b].setdefault(t, []).append(e)

    def bar(self, t):
        return max(0, min(len(self.bpms) - 1, bisect.bisect_right(self.starts, t) - 1))

    def tick(self, t):
        b = self.bar(t)
        return b * self.length + (t - self.starts[b]) * self.bpms[b] * PPQ / 60

    def time(self, b, tick):
        return self.starts[b] + tick * 60 / (PPQ * self.bpms[b])

    def voice(self, b, foot):
        """Quantized chords and rests, without losing a second attack at the next cell."""
        t = 0
        while t < self.length:
            chord = [
                e for e in self.notes[b].get(t, []) if KIT[e["instrument"]][3] == foot
            ]
            beat = min(480 - t % 480, self.length - t)
            length = min(beat, max([e["durationTicks"] for e in chord], default=beat))
            if self.step in (80, 160):
                length = self.step
            for pos in range(t + self.step, t + length, self.step):
                if any(
                    KIT[e["instrument"]][3] == foot for e in self.notes[b].get(pos, ())
                ):
                    length = pos - t
                    break
            dur = (
                next(v for v in (480, 240, 120, 60) if v <= max(self.step, length))
                if self.step not in (80, 160)
                else self.step
            )
            dur = min(dur, self.length - t)
            yield t, dur, chord
            t += dur


def midi(score, path, raw=False):
    file = mido.MidiFile(ticks_per_beat=PPQ)
    track = mido.MidiTrack()
    file.tracks.append(track)
    events = [
        (
            0,
            mido.MetaMessage(
                "time_signature", numerator=score.num, denominator=score.den
            ),
        )
    ]
    origin = round(score.starts[0] * score.bpms[0] * PPQ / 60)
    for b, bar in enumerate(score.notes):
        if not b or score.bpms[b] != score.bpms[b - 1]:
            events.append(
                (
                    origin + b * score.length if b else 0,
                    mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(score.bpms[b])),
                )
            )
        for tick, chord in bar.items():
            for e in chord:
                start = max(
                    0,
                    origin
                    + (
                        round(score.tick(e["onsetSeconds"]))
                        if raw
                        else b * score.length + tick
                    ),
                )
                for at, kind, vel in [
                    (start, "note_on", e["velocity"]),
                    (start + e["durationTicks"], "note_off", 0),
                ]:
                    events.append(
                        (
                            at,
                            mido.Message(
                                kind,
                                note=KIT[e["instrument"]][0],
                                channel=9,
                                velocity=vel,
                            ),
                        )
                    )
    last = 0
    for at, msg in sorted(events, key=lambda p: p[0]):
        msg.time = at - last
        last = at
        track.append(msg)
    file.save(str(path))


def xml(score, path):
    def sub(parent, tag, text=None, **attrs):
        el = ET.SubElement(parent, tag, attrs)
        if text is not None:
            el.text = str(text)
        return el

    root = ET.Element("score-partwise", version="4.0")
    sub(root, "movement-title", score.d["title"])
    sub(sub(root, "identification"), "creator", score.d["artist"], type="composer")
    part = sub(sub(root, "part-list"), "score-part", id="P1")
    sub(part, "part-name", "Drums")
    for name, (num, *_) in KIT.items():
        sub(sub(part, "score-instrument", id=f"P1-I{num}"), "instrument-name", name)
    for num, *_ in KIT.values():
        inst = sub(part, "midi-instrument", id=f"P1-I{num}")
        sub(inst, "midi-channel", 10)
        sub(inst, "midi-unpitched", num + 1)
    staff = sub(root, "part", id="P1")
    for b, bpm in enumerate(score.bpms):
        measure = sub(staff, "measure", number=str(b + 1))
        if not b:
            attrs = sub(measure, "attributes")
            sub(attrs, "divisions", PPQ)
            time = sub(attrs, "time")
            sub(time, "beats", score.num)
            sub(time, "beat-type", score.den)
            clef = sub(attrs, "clef")
            sub(clef, "sign", "percussion")
            sub(clef, "line", 2)
        if not b or bpm != score.bpms[b - 1]:
            direct = sub(measure, "direction")
            sub(sub(direct, "direction-type"), "words", f"BPM {bpm}")
            sub(direct, "sound", tempo=str(bpm))
        for foot in (False, True):
            if foot:
                sub(sub(measure, "backup"), "duration", score.length)
            for _t, dur, hits in score.voice(b, foot):
                for i, e in enumerate(hits or [None]):
                    note = sub(measure, "note")
                    if i:
                        sub(note, "chord")
                    if e:
                        name = e["instrument"]
                        num, step, octave, _ = KIT[name]
                        u = sub(note, "unpitched")
                        sub(u, "display-step", step)
                        sub(u, "display-octave", octave)
                    else:
                        sub(note, "rest")
                    sub(note, "duration", dur)
                    if e:
                        sub(note, "instrument", id=f"P1-I{num}")
                    sub(note, "voice", 1 + foot)
                    sub(note, "type", TYPES[dur])
                    if dur in (80, 160):
                        tm = sub(note, "time-modification")
                        sub(tm, "actual-notes", 3)
                        sub(tm, "normal-notes", 2)
                    if e:
                        sub(note, "stem", "down" if foot else "up")
                        head = sub(
                            note, "notehead", "x" if name in CYMBALS else "normal"
                        )
                        if soft_snare(e):
                            head.set("parentheses", "yes")
                        if name == "open" or e["articulation"]:
                            nt = sub(note, "notations")
                            if name == "open":
                                sub(sub(nt, "technical"), "open-string")
                            if e["articulation"]:
                                sub(sub(nt, "articulations"), "accent")
                        if e["sticking"]:
                            sub(sub(note, "lyric"), "text", e["sticking"])
    ET.indent(root)
    ET.ElementTree(root).write(str(path), encoding="utf-8", xml_declaration=True)
