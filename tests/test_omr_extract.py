import io
import zipfile
from pathlib import Path

from sheet2mxl.omr import _extract_from_mxl


def test_extract_from_mxl_with_container(tmp_path: Path):
    mxl = tmp_path / "score.mxl"
    container = (
        '<?xml version="1.0"?><container><rootfiles>'
        '<rootfile full-path="score.xml"/></rootfiles></container>'
    )
    music = '<score-partwise version="4.0"></score-partwise>'
    with zipfile.ZipFile(mxl, "w") as zf:
        zf.writestr("META-INF/container.xml", container)
        zf.writestr("score.xml", music)
    out = _extract_from_mxl(mxl)
    assert "score-partwise" in out


def test_extract_from_mxl_without_container(tmp_path: Path):
    mxl = tmp_path / "score.mxl"
    music = '<score-partwise version="4.0"></score-partwise>'
    with zipfile.ZipFile(mxl, "w") as zf:
        zf.writestr("whatever.xml", music)
    out = _extract_from_mxl(mxl)
    assert "score-partwise" in out
