"""전체 변환 파이프라인을 조립한다.

이미지/PDF → 전처리 → (OMR) → 코드 → 가사 → 병합 → MusicXML 문자열.
각 단계는 독립 모듈이며, 여기서 순서대로 호출하고 결과를 합친다.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import chords as chords_mod
from . import lyrics as lyrics_mod
from . import merge as merge_mod
from . import preprocess, staves
from .chords import ChordSymbol
from .lyrics import LyricSyllable
from .omr import AudiverisNotFound, run_audiveris

log = logging.getLogger("sheet2mxl")


@dataclass
class ConvertOptions:
    audiveris_path: str | None = None
    skip_omr: bool = False
    lyric_langs: tuple[str, ...] = ("ko", "en")
    chord_langs: tuple[str, ...] = ("en",)
    gpu: bool = False
    dpi: int = 300
    deskew: bool = True


@dataclass
class ConvertResult:
    musicxml: str
    page_count: int
    chords: list[ChordSymbol] = field(default_factory=list)
    lyrics: list[LyricSyllable] = field(default_factory=list)
    used_omr: bool = False
    notes: list[str] = field(default_factory=list)


def convert(input_path: str | Path, options: ConvertOptions | None = None) -> ConvertResult:
    opts = options or ConvertOptions()
    pages = preprocess.load_pages(input_path, dpi=opts.dpi)
    log.info("페이지 %d개 로드", len(pages))

    all_chords: list[ChordSymbol] = []
    all_lyrics: list[LyricSyllable] = []
    system_offset = 0
    notes: list[str] = []

    # 코드/가사는 전 페이지에서 수집한다. (OMR은 아래에서 원본 페이지로 수행)
    binaries: list[np.ndarray] = []
    for page_idx, page in enumerate(pages):
        binary = preprocess.preprocess_page(page, do_deskew=opts.deskew)
        binaries.append(binary)
        systems = staves.detect_staff_systems(binary)
        log.info("페이지 %d: 오선 묶음 %d개", page_idx + 1, len(systems))

        page_chords = chords_mod.extract_chords(
            binary, systems, langs=opts.chord_langs, gpu=opts.gpu
        )
        page_lyrics = lyrics_mod.extract_lyrics(
            binary, systems, langs=opts.lyric_langs, gpu=opts.gpu
        )
        # system_index를 전역 인덱스로 보정해 순서를 유지한다.
        for c in page_chords:
            c.system_index += system_offset
        for ly in page_lyrics:
            ly.system_index += system_offset
        all_chords.extend(page_chords)
        all_lyrics.extend(page_lyrics)
        system_offset += len(systems)

    all_chords.sort(key=lambda c: (c.system_index, c.cx))
    all_lyrics.sort(key=lambda s: (s.system_index, s.cx))
    log.info("코드 %d개, 가사 음절 %d개 추출", len(all_chords), len(all_lyrics))

    base_xml: str | None = None
    used_omr = False
    if not opts.skip_omr:
        base_xml, omr_note = _try_omr(input_path, pages, binaries, opts)
        if omr_note:
            notes.append(omr_note)
        used_omr = base_xml is not None

    if base_xml is not None:
        musicxml = merge_mod.merge_into_musicxml(base_xml, all_chords, all_lyrics)
    else:
        notes.append(
            "OMR 결과가 없어 골격 악보를 생성했습니다. 음정은 MuseScore에서 교정하세요."
        )
        musicxml = merge_mod.build_skeleton_musicxml(all_chords, all_lyrics)

    return ConvertResult(
        musicxml=musicxml,
        page_count=len(pages),
        chords=all_chords,
        lyrics=all_lyrics,
        used_omr=used_omr,
        notes=notes,
    )


def _try_omr(input_path, pages, binaries, opts: ConvertOptions):
    """Audiveris OMR을 시도한다. 실패 시 (None, 안내문) 반환."""
    try:
        # Audiveris는 원본 파일 경로를 직접 받는 게 가장 안정적이다.
        xml = run_audiveris(input_path, audiveris_path=opts.audiveris_path)
        return xml, None
    except AudiverisNotFound as exc:
        return None, f"Audiveris 미설치: {exc}"
    except Exception as exc:  # noqa: BLE001 - 어떤 실패든 폴백으로 전환
        return None, f"Audiveris 실행 실패, 골격 악보로 대체: {exc}"
