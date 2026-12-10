"""오선(staff system) 탐지.

코드 기호는 오선 '위' 영역, 가사는 오선 '아래' 영역에 위치하므로
각 오선 묶음의 세로 범위를 찾아야 코드/가사 OCR 영역을 잘라낼 수 있다.

수평 투영(horizontal projection) 기반의 가벼운 방법을 사용한다:
가로로 긴 검은 선(오선)이 있는 행은 전경 픽셀 비율이 높다.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class StaffSystem:
    """한 오선 묶음의 세로 범위와, 코드/가사를 찾을 주변 영역."""

    top: int          # 오선 묶음 최상단 y
    bottom: int       # 오선 묶음 최하단 y
    chord_top: int    # 코드 기호 검색 영역 상단 y
    chord_bottom: int # 코드 기호 검색 영역 하단 y (= top)
    lyric_top: int    # 가사 검색 영역 상단 y (= bottom)
    lyric_bottom: int # 가사 검색 영역 하단 y

    @property
    def height(self) -> int:
        return self.bottom - self.top


def _foreground_row_profile(binary: np.ndarray) -> np.ndarray:
    """행별 전경(검은 픽셀) 개수 프로파일.

    입력은 adaptiveThreshold 결과(전경=검정=0, 배경=흰색=255)를 가정한다.
    """
    foreground = (binary == 0).astype(np.uint8)
    return foreground.sum(axis=1)


def detect_staff_systems(
    binary: np.ndarray,
    min_run_ratio: float = 0.5,
    gap_merge_ratio: float = 0.08,
) -> list[StaffSystem]:
    """이진 이미지에서 오선 묶음들을 탐지한다.

    Parameters
    ----------
    binary : np.ndarray
        전처리된 이진 이미지 (전경=0).
    min_run_ratio : float
        한 행이 '오선 행'으로 간주되려면 폭 대비 전경 비율이 이 값 이상이어야 한다.
    gap_merge_ratio : float
        이 비율(이미지 높이 대비)보다 좁은 세로 간격은 같은 묶음으로 합친다.
    """
    h, w = binary.shape
    profile = _foreground_row_profile(binary)
    threshold = w * min_run_ratio

    staff_rows = profile >= threshold
    bands = _rows_to_bands(staff_rows)
    if not bands:
        return []

    bands = _merge_close_bands(bands, max_gap=int(h * gap_merge_ratio))

    systems: list[StaffSystem] = []
    # 코드/가사 영역은 오선 묶음 높이에 비례해 위아래로 확장한다.
    for i, (top, bottom) in enumerate(bands):
        band_h = max(bottom - top, 1)
        prev_bottom = bands[i - 1][1] if i > 0 else 0
        next_top = bands[i + 1][0] if i + 1 < len(bands) else h

        chord_margin = int(band_h * 0.8)
        lyric_margin = int(band_h * 0.8)

        chord_top = max(prev_bottom, top - chord_margin)
        lyric_bottom = min(next_top, bottom + lyric_margin)

        systems.append(
            StaffSystem(
                top=top,
                bottom=bottom,
                chord_top=chord_top,
                chord_bottom=top,
                lyric_top=bottom,
                lyric_bottom=lyric_bottom,
            )
        )
    return systems


def _rows_to_bands(mask: np.ndarray) -> list[tuple[int, int]]:
    """True 구간들을 (start, end) 밴드 리스트로 변환."""
    bands: list[tuple[int, int]] = []
    start: int | None = None
    for y, val in enumerate(mask):
        if val and start is None:
            start = y
        elif not val and start is not None:
            bands.append((start, y))
            start = None
    if start is not None:
        bands.append((start, len(mask)))
    return bands


def _merge_close_bands(
    bands: list[tuple[int, int]], max_gap: int
) -> list[tuple[int, int]]:
    """세로로 가까운 밴드들을 하나의 오선 묶음으로 합친다.

    오선 다섯 줄은 각각 얇은 밴드로 나뉘어 잡히므로 반드시 병합해야 한다.
    """
    if not bands:
        return []
    merged = [list(bands[0])]
    for top, bottom in bands[1:]:
        if top - merged[-1][1] <= max_gap:
            merged[-1][1] = bottom
        else:
            merged.append([top, bottom])
    return [(t, b) for t, b in merged]


def crop(binary: np.ndarray, top: int, bottom: int) -> np.ndarray:
    """세로 범위로 이미지를 잘라낸다(경계 보정 포함)."""
    h = binary.shape[0]
    top = max(0, min(top, h))
    bottom = max(0, min(bottom, h))
    if bottom <= top:
        return np.empty((0, binary.shape[1]), dtype=binary.dtype)
    return binary[top:bottom, :]
