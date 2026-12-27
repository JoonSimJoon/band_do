import json
import os
import tempfile
import uuid
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from . import adtof, strings
from .audio import RATE, STEMS, analyze, enhance, peaks
from .drums import KIT, detect, estimate, suggest
from .player import stretch
from .score import GRIDS


def now():
    return datetime.now(UTC).isoformat()


def atomic(path, write):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=path.suffix)
    os.close(fd)
    try:
        write(Path(tmp))
        with open(tmp, "rb") as f:
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


EDIT_FIELDS = (
    "events",
    "bpm",
    "tempos",
    "grid",
    "meter",
    "offset",
    "threshold",
    "markers",
    "title",
    "artist",
)


def save(path, d, history=()):
    d["updatedAt"] = now()
    data = d.copy()
    try:
        data["sourceAudio"] = os.path.relpath(d["sourceAudio"], Path(path).parent)
    except ValueError:
        data["sourceAudio"] = d["sourceAudio"]
    data.pop("undo", None)
    # Limit history separately so a large project cannot become unreadable on save.
    if history:
        data["undo"] = history[-5:]
    while True:
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        if len(payload) <= 32_000_000:
            break
        if not data.get("undo"):
            raise ValueError("프로젝트 크기 초과")
        data["undo"] = data["undo"][1:]
    atomic(path, lambda p: p.write_bytes(payload))


def read(path):
    if path.stat().st_size > 32_000_000:
        raise ValueError("프로젝트 크기 초과")
    d = json.loads(path.read_text(encoding="utf-8"))
    validate(d)
    if len(d.get("undo", [])) > 5:
        raise ValueError("편집 기록 오류")
    for snapshot in d.get("undo", []):
        if set(snapshot) != set(EDIT_FIELDS):
            raise ValueError("편집 필드 오류")
        validate({**d, **snapshot})
    d["sourceAudio"] = str((path.parent / d["sourceAudio"]).resolve())
    return d


def validate(d):
    def check(valid):
        if not valid:
            raise ValueError("잘못된 프로젝트 형식 또는 지원하지 않는 버전")

    check(d["schemaVersion"] == 1 and d["mode"] in ("umxl", "direct", "dsp", "guitar"))
    check(d["meter"] in ("4/4", "3/4", "6/8") and d["grid"] in GRIDS)
    check(
        0 < d["duration"] <= 1201
        and 0 <= d["offset"] < d["duration"]
        and 0 <= d["a"] < d["b"] <= d["duration"]
    )
    check(30 <= d["bpm"] <= 300 and all(30 <= v <= 300 for v in d["tempos"].values()))
    check(0.5 <= d["speed"] <= 1.5 and 0 <= d["threshold"] <= 1)
    check(
        all(
            0 <= v["gain"] <= 2
            and isinstance(v["muted"], bool)
            and isinstance(v["solo"], bool)
            for v in d["mix"].values()
        )
    )
    check(all(isinstance(d[k], bool) for k in ["loop", "metro", "count"]))
    check(
        all(
            isinstance(d[k], str)
            for k in ["title", "artist", "sourceAudio", "sourceAudioHash"]
        )
    )
    for name, t in d["markers"]:
        check(isinstance(name, str) and 0 <= t <= d["duration"])
    for e in d["events"]:
        check(
            e["instrument"] in KIT
            and 0 <= e["onsetSeconds"] <= d["duration"]
            and 0 <= e["confidence"] <= 1
        )
        check(
            isinstance(e["velocity"], int)
            and 1 <= e["velocity"] <= 127
            and e["durationTicks"] in GRIDS.values()
        )
        check(
            e["sticking"] in ("", "R", "L")
            and isinstance(e["id"], str)
            and isinstance(e["manuallyEdited"], bool)
            and e["articulation"] in ("", "accent")
        )
    check(isinstance(d.get("enhanced", False), bool))
    check(not d.get("enhanced") or d["mode"] != "direct")
    if "strings" in d:
        chart = d["strings"]
        check(d["mode"] in ("umxl", "guitar"))
        expected = {"bass", "chords"}
        if d["mode"] == "guitar":
            from .guitar import OPEN

            expected.add("guitar")
            ends = [0.0] * 6
            pitches = {}
            previous = 0
            for start, end, pitch, velocity, string, fret in chart["guitar"]:
                check(all(type(n) is int for n in (pitch, velocity, string, fret)))
                check(1 <= string <= 6 and 0 <= fret <= 22 and 1 <= velocity <= 127)
                check(
                    pitch == OPEN[string - 1] + fret
                    and previous <= start < end <= d["duration"]
                )
                check(ends[string - 1] <= start and pitches.get(pitch, 0) <= start)
                ends[string - 1] = pitches[pitch] = end
                previous = start
        check(set(chart) == expected)
        for kind in ["bass", "chords"]:
            previous = 0
            for row in chart[kind]:
                check(len(row) == (4 if kind == "bass" else 3))
                start, end, code, *vel = row
                check(previous <= start < end <= d["duration"] and type(code) is int)
                if kind == "bass":
                    check(
                        23 <= code <= 67 and type(vel[0]) is int and 1 <= vel[0] <= 127
                    )
                else:
                    check(0 <= code < 24)
                previous = end
    if "preset" in d:
        check(set(d["preset"]) == set(d["mix"]))
        for v in d["preset"].values():
            check(
                0 <= v["gain"] <= 2
                and isinstance(v["muted"], bool)
                and isinstance(v["solo"], bool)
            )
    check(not d["sourceAudio"].startswith(("//", chr(92) * 2)))
    check(Path(d["sourceAudio"]).suffix.lower() in (".flac", ".mp3", ".wav"))


def choose_grid(events, bpm, origin):
    """Retain flams and rolls. Only increase resolution when it separates hits."""

    def occupied(divisor):
        return len(
            {
                (
                    e["instrument"],
                    round((e["onsetSeconds"] - origin) * bpm * divisor / 240),
                )
                for e in events
            }
        )

    return "1/32" if occupied(32) > occupied(16) else "1/16"


def expand_tracks(current, home, mode, device, progress):
    """Keep the current score intact until the new separation is ready."""
    if mode not in ("umxl", "guitar") or not set(current["mix"]) < set(STEMS[mode]):
        raise ValueError("현재 곡보다 트랙 수가 많은 분리 방식을 선택하세요.")
    draft = deepcopy(current)
    draft["mode"] = mode
    draft.pop("strings", None)
    for key in ("mix", "preset"):
        if key in draft:
            for name in STEMS[mode]:
                draft[key].setdefault(
                    name, {"gain": 1.0, "muted": False, "solo": False}
                )
    return load_song(Path(draft["sourceAudio"]), home, mode, device, progress, draft)


def load_song(
    path, home, mode, device, progress, existing=None, detector=None, *, use_adtof=True
):
    if existing:
        mode = existing["mode"]
    sha, tracks, hit = analyze(path, home, mode, device, progress)
    duration = len(tracks["drums"]) / RATE
    if existing:
        if (
            existing["sourceAudioHash"] != sha
            or set(existing["mix"]) != set(tracks)
            or abs(existing["duration"] - duration) > 0.001
        ):
            raise ValueError("프로젝트와 일치하는 원본을 선택하세요.")
        d = existing
        d["sourceAudio"] = str(path)
    else:
        progress("드럼 채보", 0)
        if detector is not None:
            events = detector(tracks["drums"])
            engine = "dsp" if detector is detect else "custom"
        elif use_adtof and adtof.BUNDLED.is_file():
            events = adtof.detect(tracks["drums"], progress=progress)
            engine = "adtof"
        else:
            events = detect(tracks["drums"])
            engine = "dsp"
        suggest(events)
        bpm, offset, score = estimate(events)
        d = {
            "schemaVersion": 1,
            "projectId": uuid.uuid4().hex,
            "createdAt": now(),
            "updatedAt": now(),
            "sourceAudio": str(path),
            "sourceAudioHash": sha,
            "title": path.stem,
            "artist": "",
            "duration": duration,
            "sampleRate": RATE,
            "channels": 2,
            "mode": mode,
            "events": events,
            "transcriber": engine,
            "transcriptionRevision": 4 if engine == "adtof" else None,
            "transcriberVersion": adtof.MANIFEST["modelVersion"]
            if engine == "adtof"
            else None,
            "bpm": bpm,
            "tempoScore": score,
            "offset": min(offset, duration * 0.99),
            "tempos": {},
            "meter": "4/4",
            "grid": choose_grid(events, bpm, offset) if engine == "adtof" else "1/16",
            "threshold": 0,
            "mix": {k: {"muted": False, "solo": False, "gain": 1.0} for k in tracks},
            "markers": [],
            "loop": False,
            "a": 0.0,
            "b": duration,
            "speed": 1.0,
            "metro": False,
            "count": False,
        }
    if mode in ("umxl", "guitar") and "strings" not in d:
        d["strings"] = strings.analyze(tracks, progress)
    mixed, stretched, waves = prepare_mix(
        tracks, d.get("enhanced", False), d["speed"], progress
    )
    return d, mixed, stretched, waves, hit, tracks


def prepare_mix(raw, enabled, speed, progress):
    tracks = enhance(raw, progress) if enabled else raw
    progress("파형 생성", 0)
    waves = {k: peaks(x) for k, x in tracks.items()}
    waves["master"] = peaks(sum(tracks.values()))
    stretched = stretch(tracks, speed, progress)
    progress("준비 완료", 1)
    return tracks, stretched, waves
