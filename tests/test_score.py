from xml.etree import ElementTree as ET

import mido
import pytest

from band_do.drums import event
from band_do.score import GRIDS, Score, midi, xml


@pytest.mark.parametrize("meter", ["4/4", "3/4", "6/8"])
@pytest.mark.parametrize("grid", list(GRIDS))
def test_score(tmp_path, meter, grid):
    events = [
        event("kick", 0.23),
        event("snare", 0.23),
        event("hat", 0.23),
        event("open", 1.23),
        event("kick", 3.1),
    ]
    d = {
        "events": events,
        "threshold": 0,
        "offset": 0.2,
        "bpm": 120,
        "tempos": {"1": 90},
        "meter": meter,
        "grid": grid,
        "title": "드럼 & 練習",
        "artist": "",
        "duration": 5,
    }
    s = Score(d)
    assert s.bar(s.starts[1]) == 1 and s.bpms[1] == 90
    for b in range(len(s.bpms)):
        for foot in [True, False]:
            assert sum(dur for _, dur, _ in s.voice(b, foot)) == s.length
    p = tmp_path / "score.musicxml"
    xml(s, p)
    root = ET.parse(p)
    assert len(root.findall(".//unpitched")) == len(events)
    assert root.find(".//chord") is not None and root.find(".//backup") is not None
    for raw in [False, True]:
        p = tmp_path / "score.mid"
        midi(s, p, raw)
        track = mido.MidiFile(p).tracks[0]
        assert [m.channel for m in track if m.type == "note_on"] == [9] * 5
        assert sum(m.type == "set_tempo" for m in track) == 2
    assert events[0]["originalOnsetSeconds"] == 0.23
