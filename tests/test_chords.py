import xml.etree.ElementTree as ET

from sheet2mxl.chords import parse_chord_token
from sheet2mxl.merge import _harmony_element


def test_parse_major_triad():
    c = parse_chord_token("C")
    assert c is not None
    assert c.root_step == "C"
    assert c.root_alter == 0
    assert c.kind == "major"


def test_parse_minor():
    c = parse_chord_token("Am")
    assert c is not None
    assert c.root_step == "A"
    assert c.kind == "minor"


def test_parse_dominant_seventh():
    c = parse_chord_token("G7")
    assert c is not None
    assert c.root_step == "G"
    assert c.kind == "dominant"


def test_parse_major_seventh():
    c = parse_chord_token("Fmaj7")
    assert c is not None
    assert c.root_step == "F"
    assert c.kind == "major-seventh"


def test_parse_sharp_root():
    c = parse_chord_token("C#m7b5")
    assert c is not None
    assert c.root_step == "C"
    assert c.root_alter == 1
    assert c.kind == "half-diminished"


def test_parse_flat_root():
    c = parse_chord_token("Bb")
    assert c is not None
    assert c.root_step == "B"
    assert c.root_alter == -1


def test_parse_slash_chord():
    c = parse_chord_token("G/B")
    assert c is not None
    assert c.root_step == "G"
    assert c.bass_step == "B"


def test_parse_unicode_accidentals():
    c = parse_chord_token("F♯")
    assert c is not None
    assert c.root_step == "F"
    assert c.root_alter == 1


def test_non_chord_returns_none():
    assert parse_chord_token("Hello") is None
    assert parse_chord_token("123") is None
    assert parse_chord_token("") is None


def test_harmony_element_has_root_and_kind():
    c = parse_chord_token("G7")
    el = _harmony_element(c)
    assert el.tag == "harmony"
    assert el.find("root/root-step").text == "G"
    assert el.find("kind").text == "dominant"


def test_harmony_slash_chord_has_bass():
    c = parse_chord_token("C/E")
    el = _harmony_element(c)
    assert el.find("bass/bass-step").text == "E"
