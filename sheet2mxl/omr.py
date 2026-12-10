"""음표 인식(OMR) — Audiveris 호출.

Audiveris(https://github.com/Audiveris/audiveris)는 Java 기반 OMR 엔진으로,
이미지에서 음표/박자/조표를 인식해 MusicXML(.mxl, 압축)로 내보낸다.
여기서는 배치 모드로 호출하고 결과 MusicXML 문자열을 반환한다.

Audiveris가 없을 때를 대비해, 최소 골격 MusicXML을 생성하는 폴백도 둔다
(코드/가사만이라도 담은 편집 가능한 파일을 얻기 위함).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


class AudiverisNotFound(RuntimeError):
    pass


def _resolve_audiveris(explicit: str | None) -> str | None:
    """Audiveris 실행 경로를 결정한다(인자 > 환경변수 > PATH)."""
    if explicit:
        return explicit
    env = os.environ.get("AUDIVERIS_PATH")
    if env:
        return env
    for name in ("Audiveris", "audiveris"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_audiveris(
    image_path: str | Path,
    audiveris_path: str | None = None,
    timeout: int = 600,
) -> str:
    """이미지를 Audiveris로 인식해 MusicXML 문자열을 반환한다.

    실패/미설치 시 AudiverisNotFound 또는 RuntimeError를 던진다.
    """
    exe = _resolve_audiveris(audiveris_path)
    if not exe:
        raise AudiverisNotFound(
            "Audiveris 실행 파일을 찾을 수 없습니다. "
            "--audiveris 로 경로를 지정하거나 AUDIVERIS_PATH 환경변수를 설정하세요."
        )

    image_path = Path(image_path)
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            exe, "-batch", "-export",
            "-output", tmp,
            "--", str(image_path),
        ]
        try:
            subprocess.run(
                cmd, check=True, timeout=timeout,
                capture_output=True, text=True,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                f"Audiveris 실행 실패 (exit {exc.returncode}):\n{exc.stderr}"
            ) from exc

        return _read_exported_musicxml(Path(tmp))


def _read_exported_musicxml(out_dir: Path) -> str:
    """Audiveris가 내보낸 .mxl/.xml 중 첫 결과를 읽어 문자열로 반환."""
    mxl_files = sorted(out_dir.rglob("*.mxl"))
    for mxl in mxl_files:
        text = _extract_from_mxl(mxl)
        if text:
            return text

    xml_files = sorted(out_dir.rglob("*.xml"))
    for xml in xml_files:
        content = xml.read_text(encoding="utf-8", errors="replace")
        if "score-partwise" in content or "score-timewise" in content:
            return content

    raise RuntimeError("Audiveris 출력에서 MusicXML을 찾지 못했습니다.")


def _extract_from_mxl(mxl_path: Path) -> str | None:
    """압축된 .mxl에서 실제 MusicXML 엔트리를 추출한다.

    META-INF/container.xml이 rootfile 경로를 가리킨다.
    """
    with zipfile.ZipFile(mxl_path) as zf:
        rootfile = None
        if "META-INF/container.xml" in zf.namelist():
            container = zf.read("META-INF/container.xml").decode("utf-8", "replace")
            import re
            m = re.search(r'full-path="([^"]+)"', container)
            if m:
                rootfile = m.group(1)
        if rootfile is None:
            candidates = [n for n in zf.namelist() if n.endswith(".xml")
                          and not n.startswith("META-INF")]
            if not candidates:
                return None
            rootfile = candidates[0]
        return zf.read(rootfile).decode("utf-8", "replace")
