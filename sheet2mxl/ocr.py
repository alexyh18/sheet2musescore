"""OCR 백엔드 래퍼.

EasyOCR을 기본 엔진으로 쓴다(한글 내장, pip 설치, GPU 선택).
무겁고 설치가 없을 수 있는 의존성이라 지연 임포트하고,
인식 결과는 엔진 중립적인 `OcrResult`로 정규화한다.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np


@dataclass
class OcrResult:
    """OCR로 인식한 텍스트 조각 하나.

    bbox는 원본 좌표계 기준 (x1, y1, x2, y2).
    """

    text: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2.0


@lru_cache(maxsize=4)
def _get_reader(langs: tuple[str, ...], gpu: bool):
    """EasyOCR Reader를 언어 조합별로 캐싱해 재사용한다(초기화 비용이 큼)."""
    try:
        import easyocr
    except ImportError as exc:  # pragma: no cover - 설치 안내용
        raise ImportError(
            "OCR에는 easyocr가 필요합니다. `pip install easyocr` 로 설치하세요."
        ) from exc
    return easyocr.Reader(list(langs), gpu=gpu)


def run_ocr(
    image: np.ndarray,
    langs: tuple[str, ...] = ("ko", "en"),
    gpu: bool = False,
    y_offset: int = 0,
) -> list[OcrResult]:
    """이미지 영역에 OCR을 돌려 결과 리스트를 반환한다.

    y_offset: 잘라낸 영역을 원본 좌표계로 되돌리기 위한 보정값.
    """
    if image.size == 0:
        return []

    reader = _get_reader(tuple(langs), gpu)
    raw = reader.readtext(image)

    results: list[OcrResult] = []
    for box, text, conf in raw:
        cleaned = text.strip()
        if not cleaned:
            continue
        xs = [int(p[0]) for p in box]
        ys = [int(p[1]) for p in box]
        results.append(
            OcrResult(
                text=cleaned,
                confidence=float(conf),
                x1=min(xs),
                y1=min(ys) + y_offset,
                x2=max(xs),
                y2=max(ys) + y_offset,
            )
        )
    results.sort(key=lambda r: r.x1)
    return results
