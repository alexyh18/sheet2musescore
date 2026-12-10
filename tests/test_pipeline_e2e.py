"""엔드투엔드 파이프라인 연결 검증.

OCR(EasyOCR)과 OMR(Audiveris)은 무거운 외부 의존성이라 모킹한다.
합성 이미지로 전처리→오선 탐지→코드/가사 삽입→MusicXML 생성 경로를 확인한다.
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np
import pytest

from sheet2mxl import pipeline
from sheet2mxl.chords import ChordSymbol
from sheet2mxl.lyrics import LyricSyllable
from sheet2mxl.pipeline import ConvertOptions, convert


def _make_sheet_image(path: Path):
    """오선 묶음 하나가 있는 흰 배경 악보 이미지를 만든다."""
    img = np.full((400, 600, 3), 255, dtype=np.uint8)
    for y in (180, 190, 200, 210, 220):
        cv2.line(img, (50, y), (550, y), (0, 0, 0), 1)
    cv2.imwrite(str(path), img)


def test_e2e_skeleton_with_mocked_ocr(tmp_path, monkeypatch):
    img_path = tmp_path / "sheet.png"
    _make_sheet_image(img_path)

    # OCR을 모킹: 코드 2개, 가사 2음절을 반환하도록.
    def fake_chords(binary, systems, langs, gpu):
        return [
            ChordSymbol("C", "C", 0, "major", [], None, 0, cx=60, system_index=0),
            ChordSymbol("G7", "G", 0, "dominant", [], None, 0, cx=300, system_index=0),
        ]

    def fake_lyrics(binary, systems, langs, gpu):
        return [
            LyricSyllable("사", cx=60, system_index=0, syllabic="single"),
            LyricSyllable("랑", cx=300, system_index=0, syllabic="single"),
        ]

    monkeypatch.setattr(pipeline.chords_mod, "extract_chords", fake_chords)
    monkeypatch.setattr(pipeline.lyrics_mod, "extract_lyrics", fake_lyrics)

    # OMR은 미사용 → 골격 경로로 진입
    result = convert(img_path, ConvertOptions(skip_omr=True))

    assert result.page_count == 1
    assert len(result.chords) == 2
    assert len(result.lyrics) == 2
    assert result.used_omr is False

    root = ET.fromstring(result.musicxml[result.musicxml.index("<score-partwise"):])
    assert len(list(root.iter("harmony"))) == 2
    assert len(list(root.iter("lyric"))) == 2
    texts = {el.text for el in root.iter("text")}
    assert {"사", "랑"} <= texts


def test_e2e_merges_into_omr_output(tmp_path, monkeypatch):
    img_path = tmp_path / "sheet.png"
    _make_sheet_image(img_path)

    base_xml = """<?xml version="1.0"?>
    <score-partwise version="4.0">
      <part-list><score-part id="P1"><part-name>M</part-name></score-part></part-list>
      <part id="P1"><measure number="1">
        <attributes><divisions>1</divisions></attributes>
        <note><pitch><step>E</step><octave>4</octave></pitch>
          <duration>1</duration><type>quarter</type></note>
      </measure></part>
    </score-partwise>"""

    monkeypatch.setattr(
        pipeline.chords_mod, "extract_chords",
        lambda *a, **k: [ChordSymbol("Am", "A", 0, "minor", [], None, 0, 60, 0)],
    )
    monkeypatch.setattr(
        pipeline.lyrics_mod, "extract_lyrics",
        lambda *a, **k: [LyricSyllable("미", 60, 0, "single")],
    )
    monkeypatch.setattr(pipeline, "run_audiveris", lambda *a, **k: base_xml)

    result = convert(img_path, ConvertOptions(skip_omr=False))
    assert result.used_omr is True
    root = ET.fromstring(result.musicxml[result.musicxml.index("<score-partwise"):])
    # OMR이 준 E4 음표가 유지되고, 코드/가사가 붙었는지
    assert root.find(".//pitch/step").text == "E"
    assert root.find(".//kind").text == "minor"
    assert root.find(".//lyric/text").text == "미"
