"""코드 기호 인식 및 파싱.

오선 '위쪽' 영역을 OCR한 뒤, 코드 기호처럼 보이는 토큰을 골라
MusicXML <harmony>로 쓸 수 있도록 구조화한다.

지원 예: C, Am, G7, Fmaj7, Dm7, C#m7b5, Bb, G/B(분수코드), Csus4, Cadd9
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from .ocr import OcrResult, run_ocr
from .staves import StaffSystem, crop

# 루트음 + 변화표
_ROOT = r"[A-G](?:#|b|♯|♭)?"
# 코드 품질/텐션 (느슨하게 허용하고 사후 정규화)
_QUALITY = r"(?:maj|min|m|M|dim|aug|sus|add|°|\+)?[0-9]*(?:[#b][0-9]+)*"
# 전체 코드 토큰 (분수코드 /베이스 허용)
_CHORD_RE = re.compile(
    rf"^(?P<root>{_ROOT})(?P<quality>{_QUALITY})(?:/(?P<bass>{_ROOT}))?$"
)

# OCR이 흔히 혼동하는 문자 교정 (코드 문맥 한정)
_OCR_FIXES = {
    "0": "O",  # 거의 안 쓰이지만 방지
}


@dataclass
class ChordSymbol:
    """구조화된 코드 기호."""

    text: str          # 정규화된 표기 (예: "Cmaj7", "G/B")
    root_step: str     # A~G
    root_alter: int    # -1(b), 0, +1(#)
    kind: str          # MusicXML harmony kind (major, minor, dominant, ...)
    degrees: list[int] # 텐션/변화음 숫자 (예: [7], [9])
    bass_step: str | None
    bass_alter: int
    cx: float          # 원본 x 중심 (음표 정렬용)
    system_index: int  # 소속 오선 묶음 인덱스


_KIND_MAP = [
    # (정규식 조각, MusicXML kind) — 긴 패턴 우선
    (r"maj7|M7|Δ7|Δ", "major-seventh"),
    (r"maj9|M9", "major-ninth"),
    (r"m7b5|ø", "half-diminished"),
    (r"dim7|°7", "diminished-seventh"),
    (r"dim|°", "diminished"),
    (r"aug|\+", "augmented"),
    (r"m7", "minor-seventh"),
    (r"m9", "minor-ninth"),
    (r"m6", "minor-sixth"),
    (r"m", "minor"),
    (r"7", "dominant"),
    (r"9", "dominant-ninth"),
    (r"6", "major-sixth"),
    (r"sus4", "suspended-fourth"),
    (r"sus2", "suspended-second"),
    (r"add9", "major"),  # add9는 major + degree로 표현
]


def _root_to_alter(root: str) -> tuple[str, int]:
    step = root[0].upper()
    alter = 0
    if len(root) > 1:
        if root[1] in "#♯":
            alter = 1
        elif root[1] in "b♭":
            alter = -1
    return step, alter


def _classify_kind(quality: str) -> tuple[str, list[int]]:
    """품질 문자열을 MusicXML kind와 추가 degree 숫자로 변환."""
    degrees: list[int] = []
    m = re.search(r"add(\d+)", quality)
    if m:
        degrees.append(int(m.group(1)))

    for pattern, kind in _KIND_MAP:
        if re.search(pattern, quality):
            return kind, degrees
    return "major", degrees


def parse_chord_token(token: str) -> ChordSymbol | None:
    """단일 토큰을 코드로 파싱한다. 코드가 아니면 None."""
    t = token.strip()
    # 유니코드 변화표 정규화
    t = t.replace("♯", "#").replace("♭", "b")
    for bad, good in _OCR_FIXES.items():
        if t == bad:
            t = good

    m = _CHORD_RE.match(t)
    if not m:
        return None

    root = m.group("root")
    quality = m.group("quality") or ""
    bass = m.group("bass")

    # 루트만 있고 품질이 공백이면 major 삼화음.
    root_step, root_alter = _root_to_alter(root)
    kind, degrees = _classify_kind(quality)

    bass_step: str | None = None
    bass_alter = 0
    if bass:
        bass_step, bass_alter = _root_to_alter(bass)

    # 표준 표기 재구성(화면 표시용)
    text = root
    if quality:
        text += quality
    if bass_step:
        text += "/" + bass + ("" if len(bass) > 1 else "")

    return ChordSymbol(
        text=text,
        root_step=root_step,
        root_alter=root_alter,
        kind=kind,
        degrees=degrees,
        bass_step=bass_step,
        bass_alter=bass_alter,
        cx=0.0,
        system_index=-1,
    )


def extract_chords(
    binary: np.ndarray,
    systems: list[StaffSystem],
    langs: tuple[str, ...] = ("en",),
    gpu: bool = False,
) -> list[ChordSymbol]:
    """각 오선 묶음 위쪽 영역에서 코드 기호를 추출한다.

    코드 기호는 보통 영문/숫자이므로 기본 언어를 영어로 둔다.
    """
    chords: list[ChordSymbol] = []
    for idx, sys in enumerate(systems):
        region = crop(binary, sys.chord_top, sys.chord_bottom)
        results = run_ocr(region, langs=langs, gpu=gpu, y_offset=sys.chord_top)
        for res in results:
            # OCR 한 덩어리에 여러 코드가 공백으로 붙어 올 수 있어 분리 시도.
            for piece in _split_tokens(res):
                chord = parse_chord_token(piece.text)
                if chord and piece.confidence >= 0.2:
                    chord.cx = piece.cx
                    chord.system_index = idx
                    chords.append(chord)
    chords.sort(key=lambda c: (c.system_index, c.cx))
    return chords


def _split_tokens(res: OcrResult) -> list[OcrResult]:
    """공백으로 구분된 여러 코드를 개별 결과로 쪼갠다(x좌표는 근사 분배)."""
    parts = res.text.split()
    if len(parts) <= 1:
        return [res]
    width = res.x2 - res.x1
    total_len = sum(len(p) for p in parts) or 1
    out: list[OcrResult] = []
    cursor = res.x1
    for p in parts:
        seg_w = int(width * (len(p) / total_len))
        out.append(
            OcrResult(
                text=p,
                confidence=res.confidence,
                x1=cursor,
                y1=res.y1,
                x2=cursor + seg_w,
                y2=res.y2,
            )
        )
        cursor += seg_w
    return out
