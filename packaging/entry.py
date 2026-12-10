"""PyInstaller 빌드용 진입 스크립트.

콘솔에서 `sheet2mxl.exe ...`로 호출되거나, 인자 없이 더블클릭됐을 때
간단한 대화형 안내를 띄우기 위한 래퍼.
"""
import sys


def _interactive_fallback() -> int:
    """인자 없이 실행(더블클릭)됐을 때의 안내."""
    print("=" * 60)
    print(" sheet2musescore - 악보 이미지를 MusicXML로 변환")
    print("=" * 60)
    print()
    print("이 프로그램은 명령줄 도구입니다. 사용 예:")
    print()
    print("  sheet2mxl.exe score.png -o score.musicxml")
    print("  sheet2mxl.exe score.pdf --lyric-lang ko en -o out.musicxml")
    print()
    print("자세한 옵션: sheet2mxl.exe --help")
    print()
    path = input("변환할 이미지/PDF 경로를 입력하세요 (취소: 엔터): ").strip().strip('"')
    if not path:
        print("취소했습니다.")
        return 0
    sys.argv = [sys.argv[0], path]
    from sheet2mxl.cli import main
    return main()


def main() -> int:
    # 인자가 없으면(더블클릭 등) 대화형 안내로 전환.
    if len(sys.argv) <= 1:
        try:
            return _interactive_fallback()
        finally:
            try:
                input("\n종료하려면 엔터를 누르세요...")
            except EOFError:
                pass
    from sheet2mxl.cli import main as cli_main
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
