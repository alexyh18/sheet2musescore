import xml.etree.ElementTree as ET

from sheet2mxl.chords import parse_chord_token
from sheet2mxl.lyrics import LyricSyllable
from sheet2mxl.merge import build_skeleton_musicxml, merge_into_musicxml

# 두 음표가 있는 최소 Audiveris 스타일 MusicXML
BASE = """<?xml version="1.0"?>
<score-partwise version="4.0">
  <part-list><score-part id="P1"><part-name>M</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>1</divisions></attributes>
      <note><pitch><step>C</step><octave>4</octave></pitch>
        <duration>1</duration><type>quarter</type></note>
      <note><pitch><step>D</step><octave>4</octave></pitch>
        <duration>1</duration><type>quarter</type></note>
    </measure>
  </part>
</score-partwise>"""


def _make_lyrics(words):
    return [
        LyricSyllable(text=w, cx=float(i), system_index=0, syllabic="single")
        for i, w in enumerate(words)
    ]


def test_merge_adds_lyrics_to_notes():
    lyrics = _make_lyrics(["도", "레"])
    out = merge_into_musicxml(BASE, [], lyrics)
    root = ET.fromstring(out.split("\n", 2)[-1] if "<!DOCTYPE" in out else out)
    texts = [el.text for el in root.iter("text")]
    assert "도" in texts
    assert "레" in texts


def test_merge_adds_harmony_before_notes():
    chords = [parse_chord_token("C"), parse_chord_token("G7")]
    out = merge_into_musicxml(BASE, chords, [])
    root = ET.fromstring(out[out.index("<score-partwise"):])
    kinds = [el.text for el in root.iter("kind")]
    assert "major" in kinds
    assert "dominant" in kinds


def test_merge_more_lyrics_than_notes_is_safe():
    lyrics = _make_lyrics(["a", "b", "c", "d"])  # 음표 2개보다 많음
    out = merge_into_musicxml(BASE, [], lyrics)
    # 예외 없이 동작하고 음표 수만큼만 붙음
    root = ET.fromstring(out[out.index("<score-partwise"):])
    assert len(list(root.iter("lyric"))) == 2


def test_skeleton_generation():
    chords = [parse_chord_token("C"), parse_chord_token("Am")]
    lyrics = _make_lyrics(["도", "라"])
    out = build_skeleton_musicxml(chords, lyrics)
    assert "score-partwise" in out
    root = ET.fromstring(out[out.index("<score-partwise"):])
    assert len(list(root.iter("note"))) == 2
    assert len(list(root.iter("harmony"))) == 2
    assert len(list(root.iter("lyric"))) == 2


def test_skeleton_empty_is_valid():
    out = build_skeleton_musicxml([], [])
    root = ET.fromstring(out[out.index("<score-partwise"):])
    # 최소 한 측정은 생성
    assert root.find("part/measure") is not None
