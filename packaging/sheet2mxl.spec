# PyInstaller spec — sheet2mxl.exe 단일 실행 파일 빌드
#
# 사용: pyinstaller packaging/sheet2mxl.spec --noconfirm
#
# EasyOCR/torch/opencv 는 데이터 파일과 숨은 임포트가 많아
# collect_all 로 통째로 수집한다. 그만큼 결과물이 크다(수백 MB~GB).

import os

from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

# spec 파일 위치 기준으로 경로를 해석해, 어느 디렉터리에서 호출해도 동작하게 한다.
SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))
PROJECT_ROOT = os.path.dirname(SPEC_DIR)
ENTRY = os.path.join(SPEC_DIR, "entry.py")

# 무거운 선택적 의존성은 "있으면 수집, 없으면 건너뜀"으로 처리해
# 최소 설치 환경에서도 spec 파싱이 깨지지 않게 한다.
datas, binaries, hiddenimports = [], [], []

for pkg in ("easyocr", "torch", "torchvision", "cv2", "skimage",
            "scipy", "PIL", "pdf2image"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        # 해당 패키지가 설치돼 있지 않으면 건너뛴다.
        pass

hiddenimports += collect_submodules("sheet2mxl")

a = Analysis(
    [ENTRY],
    pathex=[PROJECT_ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib"],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="sheet2mxl",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=True,   # CLI 도구이므로 콘솔 창 유지
)
