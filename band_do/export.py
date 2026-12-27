import json
import zipfile
from pathlib import Path

import soundfile as sf

from .audio import RATE
from .engrave import pdf
from .player import mix
from .project import atomic
from .score import Score, midi, xml
from .strings import string_midi

FORMATS = {
    "PDF": ".pdf",
    "MusicXML": ".musicxml",
    "MIDI": ".mid",
    "MIDI original": ".mid",
    "Score JSON": ".json",
    "Drumless MR": ".wav",
    "Drums Only": ".wav",
    "Custom Mix": ".wav",
    "Individual Stems": ".zip",
}


def formats_for(d):
    result = FORMATS.copy()
    if d["mode"] == "direct":
        del result["Drumless MR"]
    if d["mode"] in ("umxl", "guitar"):
        result.update(
            {
                "Bassless MR": ".wav",
                "Bass Only": ".wav",
                "No Vocals MR": ".wav",
                "Vocals Only": ".wav",
                "Other Only": ".wav",
                "No Other MR": ".wav",
            }
        )
    if d["mode"] == "guitar":
        result.update(
            {
                "Guitar Only": ".wav",
                "Guitarless MR": ".wav",
                "Guitar TAB PDF": ".pdf",
                "Guitar TAB MIDI": ".mid",
            }
        )
    if "strings" in d:
        result.update(
            {
                "Bass TAB + Guitar PDF": ".pdf",
                "Bass MIDI": ".mid",
                "Guitar Chords MIDI": ".mid",
            }
        )
    return result


def export_file(kind, path, d, tracks, opts=(False, True, 2, 12)):
    if path.resolve() == Path(d["sourceAudio"]).resolve():
        raise ValueError("원본 음원을 덮어쓸 수 없습니다.")
    s = Score(d)
    msg = "내보내기 완료 · " + path.name

    def write(p):
        nonlocal msg
        if kind == "Guitar TAB PDF":
            pdf(s, p, *opts, guitar=True)
        elif kind == "Guitar TAB MIDI":
            string_midi(s, p, tab=True)
        elif kind == "Bass TAB + Guitar PDF":
            pdf(s, p, *opts, strings=True)
        elif kind in ("Bass MIDI", "Guitar Chords MIDI"):
            string_midi(s, p, guitar=kind == "Guitar Chords MIDI")
        elif kind == "PDF":
            pdf(s, p, *opts)
        elif kind == "MusicXML":
            xml(s, p)
        elif kind.startswith("MIDI"):
            midi(s, p, kind.endswith("original"))
        elif kind == "Score JSON":
            p.write_text(
                json.dumps(
                    {
                        "title": d["title"],
                        "meter": d["meter"],
                        "bpm": s.bpms,
                        "events": d["events"],
                        "strings": d.get("strings"),
                        "measures": s.notes,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        elif kind == "Individual Stems":
            import io

            with zipfile.ZipFile(p, "w") as z:
                for k, x in tracks.items():
                    wav = io.BytesIO()
                    sf.write(wav, x, RATE, format="WAV", subtype="FLOAT")
                    z.writestr(k + ".wav", wav.getvalue())
        else:
            if kind == "Drumless MR" and len(tracks) == 1:
                raise ValueError("반주 트랙이 없습니다.")
            exclude = {
                "Drumless MR": "drums",
                "Bassless MR": "bass",
                "Guitarless MR": "guitar",
                "No Vocals MR": "vocals",
                "No Other MR": "other",
            }
            target = exclude.get(kind) or kind.split()[0].lower()
            if kind != "Custom Mix" and (
                target not in tracks or kind not in formats_for(d)
            ):
                raise ValueError("해당 트랙을 사용할 수 없습니다.")
            settings = (
                d["mix"]
                if kind == "Custom Mix"
                else {
                    k: {
                        "solo": False,
                        "muted": (k == target) == (kind in exclude),
                        "gain": 1.0,
                    }
                    for k in tracks
                }
            )
            y, peak = mix(tracks, settings)
            if peak > 1:
                msg += " · 클리핑 방지를 위해 정규화함"
            sf.write(p, y, RATE, format="WAV", subtype="PCM_24")

    atomic(path, write)
    return msg
