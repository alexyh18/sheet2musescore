"""이미지 전처리: PDF→이미지 변환, 기울기 보정, 이진화, 노이즈 제거.

OMR/OCR 정확도는 입력 이미지 품질에 크게 좌우되므로, 인식 전에
기울어진 스캔을 바로잡고 배경 잡음을 줄이는 단계를 둔다.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


def load_pages(input_path: str | Path, dpi: int = 300) -> list[np.ndarray]:
    """입력 파일을 페이지별 BGR 이미지 리스트로 로드한다.

    PDF면 각 페이지를 이미지로 렌더링하고, 일반 이미지면 단일 원소 리스트를 반환한다.
    """
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"입력 파일을 찾을 수 없습니다: {path}")

    if path.suffix.lower() == ".pdf":
        return _load_pdf_pages(path, dpi=dpi)

    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"이미지를 읽을 수 없습니다(지원 형식인지 확인): {path}")
    return [img]


def _load_pdf_pages(path: Path, dpi: int) -> list[np.ndarray]:
    try:
        from pdf2image import convert_from_path
    except ImportError as exc:  # pragma: no cover - 설치 안내용
        raise ImportError(
            "PDF 입력에는 pdf2image와 poppler가 필요합니다. "
            "`pip install pdf2image` 후 poppler를 설치하세요."
        ) from exc

    pil_pages = convert_from_path(str(path), dpi=dpi)
    pages: list[np.ndarray] = []
    for pil in pil_pages:
        rgb = np.array(pil)
        pages.append(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    return pages


def to_grayscale(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def deskew(gray: np.ndarray, max_angle: float = 15.0) -> tuple[np.ndarray, float]:
    """스캔 기울기를 추정해 수평으로 보정한다.

    이진화 후 전경 픽셀의 최소 외접 사각형 각도를 이용한다.
    반환값: (보정된 이미지, 적용한 각도).
    """
    binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(binary > 0))
    if coords.size == 0:
        return gray, 0.0

    angle = cv2.minAreaRect(coords)[-1]
    # OpenCV 각도 규약 보정 (-90~0 범위로 수렴)
    if angle < -45:
        angle = 90 + angle
    # 극단적인 각도는 오검출로 보고 무시한다.
    if abs(angle) > max_angle:
        return gray, 0.0

    h, w = gray.shape
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(
        gray, matrix, (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return rotated, float(angle)


def binarize(gray: np.ndarray) -> np.ndarray:
    """조명 불균일에 강인하도록 적응형 이진화를 적용한다."""
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    return cv2.adaptiveThreshold(
        denoised, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=31,
        C=15,
    )


def preprocess_page(img: np.ndarray, do_deskew: bool = True) -> np.ndarray:
    """한 페이지에 대한 전체 전처리 파이프라인."""
    gray = to_grayscale(img)
    if do_deskew:
        gray, _ = deskew(gray)
    return binarize(gray)


def save_image(img: np.ndarray, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), img)
    return out
