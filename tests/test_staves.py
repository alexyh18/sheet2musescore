import numpy as np

from sheet2mxl.staves import detect_staff_systems


def _blank(h=400, w=600):
    # adaptiveThreshold 규약: 배경=255(흰색), 전경=0(검정)
    return np.full((h, w), 255, dtype=np.uint8)


def test_detects_single_staff_system():
    img = _blank()
    # 오선 5줄을 가로로 길게 그린다(전경=0).
    for y in (100, 108, 116, 124, 132):
        img[y, :] = 0
    systems = detect_staff_systems(img)
    assert len(systems) == 1
    s = systems[0]
    assert s.top <= 100
    assert s.bottom >= 132
    # 코드 영역은 오선 위, 가사 영역은 오선 아래
    assert s.chord_top < s.top
    assert s.lyric_bottom > s.bottom


def test_detects_two_systems():
    img = _blank(h=800)
    for base in (100, 500):
        for off in range(0, 40, 8):
            img[base + off, :] = 0
    systems = detect_staff_systems(img)
    assert len(systems) == 2
    assert systems[0].bottom < systems[1].top


def test_no_staff_returns_empty():
    assert detect_staff_systems(_blank()) == []
