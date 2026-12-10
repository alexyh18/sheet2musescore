"""가사 인식.

오선 '아래쪽' 영역을 OCR해 음절 단위로 쪼갠다.
각 음절의 x중심 좌표를 보존해 두었다가, 병합 단계에서 가장 가까운
음표에 붙인다(근접 정렬). 한글은 공백/글자 단위, 영어는 하이픈/공백 단위로 분리한다.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .ocr import run_ocr
from .staves import StaffSystem, crop


@dataclass
class LyricSyllable:
    """가사 음절 하나."""

    text: str
    cx: float
    system_index: int
    syllabic: str  # "single" | "begin" | "middle" | "end"


def _is_hangul(ch: str) -> bool:
    return "\uac00" <= ch <= "\ud7a3"


def _split_syllables(text: str) -> list[tuple[str, str]]:
    """텍스트를 (음절, syllabic) 튜플 리스트로 분리.

    규칙:
    - 영어 단어 내 하이픈("be-au-ti-ful")은 이어지는 음절(begin/middle/end).
    - 한글은 글자 단위로 분리하되, 한 어절은 보통 한 음표에 대응하므로
      공백 기준 단어를 그대로 single로 둔다(과분할 방지).
    """
    out: list[tuple[str, str]] = []
    for word in text.split():
        if "-" in word:
            parts = [p for p in word.split("-") if p]
            for i, p in enumerate(parts):
                if len(parts) == 1:
                    syll = "single"
                elif i == 0:
                    syll = "begin"
                elif i == len(parts) - 1:
                    syll = "end"
                else:
                    syll = "middle"
                out.append((p, syll))
        else:
            out.append((word, "single"))
    return out


def extract_lyrics(
    binary: np.ndarray,
    systems: list[StaffSystem],
    langs: tuple[str, ...] = ("ko", "en"),
    gpu: bool = False,
) -> list[LyricSyllable]:
    """각 오선 묶음 아래 영역에서 가사 음절을 추출한다."""
    syllables: list[LyricSyllable] = []
    for idx, sys in enumerate(systems):
        region = crop(binary, sys.lyric_top, sys.lyric_bottom)
        results = run_ocr(region, langs=langs, gpu=gpu, y_offset=sys.lyric_top)
        for res in results:
            if res.confidence < 0.1:
                continue
            pieces = _split_syllables(res.text)
            if not pieces:
                continue
            # 한 OCR 덩어리 폭을 음절 수로 나눠 x중심을 근사 분배.
            width = max(res.x2 - res.x1, 1)
            step = width / len(pieces)
            for i, (syl_text, syllabic) in enumerate(pieces):
                cx = res.x1 + step * (i + 0.5)
                syllables.append(
                    LyricSyllable(
                        text=syl_text,
                        cx=cx,
                        system_index=idx,
                        syllabic=syllabic,
                    )
                )
    syllables.sort(key=lambda s: (s.system_index, s.cx))
    return syllables
