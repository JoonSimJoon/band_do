"""A sample clock for all stems. Stretch offline with shared WSOLA offsets."""

import numpy as np
from scipy import signal

from .audio import RATE
from .score import Score


def stretch(tracks, speed, progress=lambda *_: None):
    if speed == 1:
        return tracks
    n = len(next(iter(tracks.values())))
    length = round(n / speed)
    hop = 1024
    radius = 384
    ref = sum(v.mean(axis=1) for v in tracks.values())
    ref = np.pad(ref, (0, hop * 4))
    outputs = {k: np.zeros((length + hop * 2, 2), np.float32) for k in tracks}
    fade = np.linspace(0, 1, hop, dtype=np.float32)[:, None]
    last = 0
    for i in range(0, length, hop):
        if i % (hop * 64) == 0:
            progress("피치 유지 · 속도 조절", i / length)
        start = round(i * speed)
        if i:
            lo = max(0, start - radius)
            buf = ref[lo : start + radius + hop]
            search = signal.correlate(
                buf, ref[last + hop : last + 2 * hop], mode="valid"
            )
            energy = np.cumsum(np.r_[0.0, buf * buf], dtype=np.float64)
            score = search / np.sqrt(
                np.maximum(energy[hop:] - energy[:-hop], 0) + 1e-10
            )
            start = lo + int(np.argmax(score)) if score.max() > 1e-6 else start
        for k, v in tracks.items():
            block = v[start : start + 2 * hop]
            if len(block) < hop * 2:
                block = np.pad(block, ((0, hop * 2 - len(block)), (0, 0)))
            y = outputs[k][i : i + 2 * hop]
            if i:
                y[:hop] += (block[:hop] - y[:hop]) * fade
            else:
                y[:hop] = block[:hop]
            y[hop:] = block[hop:]
        last = start
    return {k: v[:length] for k, v in outputs.items()}


def gains(settings):
    solo = any(v["solo"] and not v["muted"] for v in settings.values())
    return {
        k: v["gain"] if not v["muted"] and (not solo or v["solo"]) else 0.0
        for k, v in settings.items()
    }


def mix(tracks, settings):
    y = np.zeros_like(next(iter(tracks.values())))
    for k, g in gains(settings).items():
        if g:
            y += tracks[k] * g
    peak = float(np.abs(y).max())
    if peak > 1:
        y *= 0.999 / peak
    return y, peak


def click(tone):
    t = np.arange(900) / RATE
    return (0.19 * np.sin(t * 2 * np.pi * tone) * np.exp(-180 * t)).astype("float32")[
        :, None
    ]


class Player:
    def __init__(self):
        self.stream = None
        self.playing = False
        self.pos = self.pre = 0
        self.speed = 1.0
        self.tracks = {}
        self.high, self.low = click(1500), click(1000)
        self.warning = ""

    def set_audio(self, tracks, d):
        self.pause()
        self.tracks = tracks
        self.size = len(next(iter(tracks.values())))
        self.speed = d["speed"]
        self.configure(d)

    def configure(self, d):
        self.levels = gains(d["mix"])
        self.loop = d["loop"]
        self.a = max(0, min(self.size - 1, round(d["a"] * RATE / self.speed)))
        self.b = max(self.a + 1, min(self.size, round(d["b"] * RATE / self.speed)))
        self.met = d["metro"]
        self.count = d["count"]
        s = Score(d)
        self.beats = np.array(
            [
                (round(s.time(i, j * 1920 / s.den) * RATE / self.speed), j == 0)
                for i in range(len(s.notes))
                for j in range(s.num)
            ],
            dtype=[("at", "i8"), ("accent", "?")],
        )
        self.score = s

    @property
    def time(self):
        return self.pos * self.speed / RATE

    def seek(self, sec):
        self.pos = min(self.size, max(0, round(sec * RATE / self.speed)))
        self.pre = 0

    def play(self):
        import sounddevice as sd

        if self.stream is None:
            self.stream = sd.OutputStream(
                samplerate=RATE,
                channels=2,
                dtype="float32",
                blocksize=512,
                callback=self.callback,
            )
            try:
                self.stream.start()
            except sd.PortAudioError:
                self.stream.close()
                self.stream = None
                raise
        if self.pos >= self.size:
            self.pos = 0
        if self.loop and not self.a <= self.pos < self.b:
            self.pos = self.a
        self.interval = round(
            RATE
            * 60
            / self.score.bpms[self.score.bar(self.time)]
            / self.speed
            * 4
            / self.score.den
        )
        self.pre = self.interval * self.score.num if self.count else 0
        self.playing = True

    def pause(self):
        self.playing = False
        self.pre = 0

    def close(self):
        self.pause()
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def callback(self, out, frames, clock, status):
        out.fill(0)
        if status:
            self.warning = str(status)
        index = 0
        while self.playing and index < frames:
            if self.pre:
                offset = (-self.pre) % self.interval
                n = min(frames - index, self.interval - offset, self.pre)
                m = min(n, len(self.high) - offset)
                if m > 0:
                    out[index : index + m] = self.high[offset : offset + m]
                index += n
                self.pre -= n
                continue
            a, b = (self.a, self.b) if self.loop else (0, self.size)
            pos = self.pos
            if pos >= b:
                if not self.loop:
                    self.playing = False
                    break
                pos = a
            n = min(b - pos, frames - index)
            dest = out[index : index + n]
            for k, g in self.levels.items():
                if g:
                    dest += self.tracks[k][pos : pos + n] * g
            if self.met:
                beats = self.beats
                first = beats["at"].searchsorted(pos - len(self.high) + 1)
                for at, accent in beats[first:]:
                    if at >= pos + n:
                        break
                    sample = self.high if accent else self.low
                    start = max(0, at - pos)
                    off = max(0, pos - at)
                    m = min(n - start, len(sample) - off)
                    dest[start : start + m] += sample[off : off + m]
            self.pos = pos + n
            index += n
        np.clip(out, -1, 1, out=out)
