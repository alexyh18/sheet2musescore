"""MusicXML 병합: Audiveris 음표 XML에 코드·가사를 삽입한다.

핵심 과제는 '정렬'이다. 코드/가사는 픽셀 x좌표를 가지고, MusicXML 음표는
measure 안의 순서만 가진다. 완전한 좌표 매핑은 Audiveris가 좌표를 내보내지
않는 한 불가능하므로, 현실적인 근사를 쓴다:

- 같은 오선 묶음(system) 안에서 음표들을 왼→오 순서로 세운다.
- 코드/가사 음절도 x좌표 순으로 세운다.
- 순서 기반으로 매핑한다(i번째 가사 음절 → i번째 음표).

이 근사는 음절 수와 음표 수가 비슷할 때 잘 맞고, MuseScore에서 사람이
미세 교정하기 쉬운 형태를 만든다.

Audiveris 결과가 없을 때는 코드/가사만 담은 최소 골격 악보를 생성한다.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

from .chords import ChordSymbol
from .lyrics import LyricSyllable

_MUSICXML_DOCTYPE = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<!DOCTYPE score-partwise PUBLIC '
    '"-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
    '"http://www.musicxml.org/dtds/partwise.dtd">\n'
)


def _harmony_element(chord: ChordSymbol) -> ET.Element:
    """ChordSymbol → MusicXML <harmony> 요소."""
    harmony = ET.Element("harmony")
    root = ET.SubElement(harmony, "root")
    step = ET.SubElement(root, "root-step")
    step.text = chord.root_step
    if chord.root_alter:
        alter = ET.SubElement(root, "root-alter")
        alter.text = str(chord.root_alter)

    kind = ET.SubElement(harmony, "kind")
    kind.text = chord.kind
    kind.set("text", chord.text)

    for deg in chord.degrees:
        degree = ET.SubElement(harmony, "degree")
        dv = ET.SubElement(degree, "degree-value")
        dv.text = str(deg)
        da = ET.SubElement(degree, "degree-alter")
        da.text = "0"
        dt = ET.SubElement(degree, "degree-type")
        dt.text = "add"

    if chord.bass_step:
        bass = ET.SubElement(harmony, "bass")
        bstep = ET.SubElement(bass, "bass-step")
        bstep.text = chord.bass_step
        if chord.bass_alter:
            balter = ET.SubElement(bass, "bass-alter")
            balter.text = str(chord.bass_alter)
    return harmony


def _lyric_element(syl: LyricSyllable, number: int = 1) -> ET.Element:
    lyric = ET.Element("lyric", number=str(number))
    syllabic = ET.SubElement(lyric, "syllabic")
    syllabic.text = syl.syllabic
    text = ET.SubElement(lyric, "text")
    text.text = syl.text
    return lyric


def _iter_pitched_notes(root: ET.Element):
    """쉼표가 아닌 실제 음표 요소를 등장 순서대로 순회한다.

    화음(chord)의 두 번째 이후 음표는 가사/코드 부착 대상에서 제외한다.
    """
    for note in root.iter("note"):
        if note.find("rest") is not None:
            continue
        if note.find("chord") is not None:
            continue
        yield note


def merge_into_musicxml(
    base_xml: str,
    chords: list[ChordSymbol],
    lyrics: list[LyricSyllable],
) -> str:
    """Audiveris MusicXML에 코드/가사를 순서 기반으로 삽입한다."""
    root = ET.fromstring(base_xml)
    notes = list(_iter_pitched_notes(root))

    # 가사: i번째 음절 → i번째 음표
    for i, syl in enumerate(lyrics):
        if i >= len(notes):
            break
        notes[i].append(_lyric_element(syl))

    # 코드: 음표 바로 앞에 harmony를 삽입해야 하므로 부모를 찾아 처리.
    # MusicXML에서 harmony는 note 앞에 오는 형제 요소다.
    if chords:
        _insert_chords(root, chords)

    return _MUSICXML_DOCTYPE + ET.tostring(root, encoding="unicode")


def _insert_chords(root: ET.Element, chords: list[ChordSymbol]) -> None:
    """코드들을 측정(measure) 내 음표 앞에 순서대로 삽입한다."""
    # (measure, note) 쌍을 순서대로 모은다.
    anchors: list[tuple[ET.Element, ET.Element]] = []
    for measure in root.iter("measure"):
        for child in list(measure):
            if child.tag == "note" and child.find("rest") is None \
                    and child.find("chord") is None:
                anchors.append((measure, child))

    for i, chord in enumerate(chords):
        if i >= len(anchors):
            break
        measure, note = anchors[i]
        harmony = _harmony_element(chord)
        children = list(measure)
        idx = children.index(note)
        measure.insert(idx, harmony)


def build_skeleton_musicxml(
    chords: list[ChordSymbol],
    lyrics: list[LyricSyllable],
    divisions: int = 1,
) -> str:
    """Audiveris 없이 코드/가사만으로 최소 편집 가능한 악보를 만든다.

    음정 정보가 없으므로 모든 음을 4분음표 C4로 배치하고, 코드/가사를 붙인다.
    MuseScore에서 열어 음정을 교정하는 출발점으로 쓴다.
    """
    count = max(len(lyrics), len(chords), 1)
    root = ET.Element("score-partwise", version="4.0")

    part_list = ET.SubElement(root, "part-list")
    score_part = ET.SubElement(part_list, "score-part", id="P1")
    pn = ET.SubElement(score_part, "part-name")
    pn.text = "Music"

    part = ET.SubElement(root, "part", id="P1")

    notes_per_measure = 4
    measure_no = 0
    measure: ET.Element | None = None

    for i in range(count):
        if i % notes_per_measure == 0:
            measure_no += 1
            measure = ET.SubElement(part, "measure", number=str(measure_no))
            if measure_no == 1:
                _add_first_measure_attributes(measure, divisions)

        assert measure is not None
        if i < len(chords):
            measure.append(_harmony_element(chords[i]))

        note = ET.SubElement(measure, "note")
        pitch = ET.SubElement(note, "pitch")
        ET.SubElement(pitch, "step").text = "C"
        ET.SubElement(pitch, "octave").text = "4"
        ET.SubElement(note, "duration").text = str(divisions)
        ET.SubElement(note, "type").text = "quarter"
        if i < len(lyrics):
            note.append(_lyric_element(lyrics[i]))

    return _MUSICXML_DOCTYPE + ET.tostring(root, encoding="unicode")


def _add_first_measure_attributes(measure: ET.Element, divisions: int) -> None:
    attributes = ET.SubElement(measure, "attributes")
    ET.SubElement(attributes, "divisions").text = str(divisions)
    key = ET.SubElement(attributes, "key")
    ET.SubElement(key, "fifths").text = "0"
    time = ET.SubElement(attributes, "time")
    ET.SubElement(time, "beats").text = "4"
    ET.SubElement(time, "beat-type").text = "4"
    clef = ET.SubElement(attributes, "clef")
    ET.SubElement(clef, "sign").text = "G"
    ET.SubElement(clef, "line").text = "2"
