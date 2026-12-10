"""커맨드라인 진입점.

예:
    sheet2mxl score.png -o score.musicxml
    sheet2mxl score.pdf --lyric-lang ko en -o out.musicxml
    sheet2mxl score.png --skip-omr -o out.musicxml
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .pipeline import ConvertOptions, convert


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sheet2mxl",
        description="악보 이미지/PDF를 MuseScore용 MusicXML로 변환합니다 "
                    "(음표·코드·가사 인식).",
    )
    p.add_argument("input", help="입력 이미지(PNG/JPG 등) 또는 PDF 경로")
    p.add_argument("-o", "--output", help="출력 .musicxml 경로 (기본: 입력명.musicxml)")
    p.add_argument("--audiveris", help="Audiveris 실행 파일 경로")
    p.add_argument("--skip-omr", action="store_true",
                   help="음표 인식(OMR)을 건너뛰고 코드/가사만 추출")
    p.add_argument("--lyric-lang", nargs="+", default=["ko", "en"],
                   help="가사 OCR 언어 코드 (기본: ko en)")
    p.add_argument("--chord-lang", nargs="+", default=["en"],
                   help="코드 기호 OCR 언어 코드 (기본: en)")
    p.add_argument("--gpu", action="store_true", help="OCR에 GPU 사용")
    p.add_argument("--dpi", type=int, default=300, help="PDF 렌더링 DPI (기본: 300)")
    p.add_argument("--no-deskew", action="store_true", help="기울기 보정 비활성화")
    p.add_argument("-v", "--verbose", action="store_true", help="상세 로그 출력")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"오류: 입력 파일이 없습니다: {input_path}", file=sys.stderr)
        return 2

    output_path = Path(args.output) if args.output \
        else input_path.with_suffix(".musicxml")

    opts = ConvertOptions(
        audiveris_path=args.audiveris,
        skip_omr=args.skip_omr,
        lyric_langs=tuple(args.lyric_lang),
        chord_langs=tuple(args.chord_lang),
        gpu=args.gpu,
        dpi=args.dpi,
        deskew=not args.no_deskew,
    )

    try:
        result = convert(input_path, opts)
    except Exception as exc:  # noqa: BLE001
        print(f"변환 실패: {exc}", file=sys.stderr)
        return 1

    output_path.write_text(result.musicxml, encoding="utf-8")

    print(f"✓ 변환 완료: {output_path}")
    print(f"  페이지: {result.page_count} | 코드: {len(result.chords)}개 "
          f"| 가사 음절: {len(result.lyrics)}개 "
          f"| OMR: {'사용' if result.used_omr else '미사용(골격)'}")
    for note in result.notes:
        print(f"  · {note}")
    print("  MuseScore에서 이 파일을 열어 결과를 확인/교정하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
