@echo off
REM =====================================================================
REM  sheet2mxl.exe 빌드 스크립트 (Windows 전용)
REM  - Python 3.10+ 과 pip 가 설치돼 있어야 합니다.
REM  - 이 파일을 더블클릭하거나 명령 프롬프트에서 실행하세요.
REM =====================================================================
setlocal

echo.
echo [1/4] 가상환경(.venv-build) 준비...
if not exist ".venv-build" (
    python -m venv .venv-build
    if errorlevel 1 (
        echo [오류] Python 을 찾을 수 없습니다. Python 3.10+ 를 설치하고 PATH 에 추가하세요.
        pause
        exit /b 1
    )
)

call .venv-build\Scripts\activate.bat

echo.
echo [2/4] 의존성 설치 (시간이 걸립니다. torch 등 대용량 포함)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo [오류] 의존성 설치에 실패했습니다.
    pause
    exit /b 1
)

echo.
echo [3/4] PyInstaller 로 exe 빌드...
pyinstaller packaging\sheet2mxl.spec --noconfirm --distpath dist --workpath build
if errorlevel 1 (
    echo [오류] 빌드에 실패했습니다.
    pause
    exit /b 1
)

echo.
echo [4/4] 완료!
echo   생성된 파일: dist\sheet2mxl.exe
echo.
echo   사용 예:
echo     dist\sheet2mxl.exe score.png -o score.musicxml
echo.
pause
endlocal
