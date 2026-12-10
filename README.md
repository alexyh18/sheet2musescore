# sheet2musescore

악보 이미지(또는 PDF)를 인식해 **MuseScore에서 바로 편집할 수 있는 MusicXML**로 변환하는 도구입니다.
음표·박자·조표뿐 아니라 **코드 기호(C, Am, G7 …)** 와 **가사(한글/영어)** 까지 인식해 넣는 것을 목표로 합니다.

> ⚠️ **정확도에 대한 솔직한 안내**
> 광학 악보 인식(OMR)은 본질적으로 어려운 작업입니다. 이 도구는 "자동 변환 → MuseScore에서 사람이 교정"하는 워크플로를 전제로 설계되었습니다.
> 깨끗한 인쇄 악보에서 가장 잘 동작하며, 손글씨 악보는 정확도가 크게 떨어집니다.

## 처리 파이프라인

```
이미지/PDF
   │
   ├─ 1. 전처리        (preprocess.py)  기울기 보정 · 이진화 · 노이즈 제거
   ├─ 2. 음표 인식 OMR (omr.py)         Audiveris → 기본 MusicXML (음표/박자/조표)
   ├─ 3. 코드 기호     (chords.py)      오선 위쪽 텍스트 OCR → <harmony>
   ├─ 4. 가사          (lyrics.py)      음표 아래 텍스트 OCR → <lyric>
   └─ 5. 병합          (merge.py)       → 최종 .musicxml
```

음표 인식은 검증된 오픈소스 OMR 엔진 **[Audiveris](https://github.com/Audiveris/audiveris)** 를 호출합니다.
코드·가사는 위치 기반 OCR로 인식해 Audiveris 결과에 보강합니다.

## 설치

### 1) Python 패키지

```bash
pip install -r requirements.txt
```

### 2) Audiveris (음표 인식 엔진) — 필수

Audiveris는 Java 기반입니다. Java 17 이상이 필요합니다.

- 릴리스 다운로드: https://github.com/Audiveris/audiveris/releases
- 설치 후 실행 파일 경로를 확인하세요. (예: `/opt/audiveris/bin/Audiveris`, Windows는 `Audiveris.exe`)
- 환경변수로 경로를 알려주면 편합니다:

```bash
export AUDIVERIS_PATH=/opt/audiveris/bin/Audiveris
```

> Audiveris가 없어도 코드/가사 OCR 단계는 독립적으로 테스트할 수 있습니다(`--skip-omr`).

### 3) OCR 백엔드

가사/코드 텍스트 인식에는 **EasyOCR**(기본, pip로 설치되며 한글 내장)을 사용합니다.
GPU가 없어도 CPU로 동작합니다(느릴 수 있음).

## 사용법

```bash
# 가장 기본: 이미지 한 장 → MusicXML
sheet2mxl score.png -o score.musicxml

# PDF 입력 (여러 페이지)
sheet2mxl score.pdf -o score.musicxml

# 가사 언어 지정 (기본: 한글+영어)
sheet2mxl score.png --lyric-lang ko en -o score.musicxml

# Audiveris 경로 직접 지정
sheet2mxl score.png --audiveris /opt/audiveris/bin/Audiveris -o score.musicxml

# 음표 인식(OMR)을 건너뛰고 코드/가사만 뽑아보기 (디버깅용)
sheet2mxl score.png --skip-omr -o score.musicxml
```

변환이 끝나면 `.musicxml` 파일을 MuseScore에서 **열기(Open)** 로 바로 불러올 수 있습니다.

## Windows 실행 파일(.exe) 만들기

Python 설치 없이 `sheet2mxl.exe` 하나로 쓰고 싶다면 두 가지 방법이 있습니다.

### 방법 A — 내 Windows PC에서 직접 빌드 (가장 간단)

1. 이 저장소를 내려받습니다.
2. `build_exe.bat` 파일을 **더블클릭**합니다. (Python 3.10+ 필요)
3. 빌드가 끝나면 `dist\sheet2mxl.exe` 가 생성됩니다.

```cmd
dist\sheet2mxl.exe score.png -o score.musicxml
```

### 방법 B — GitHub Actions 로 자동 빌드 (Windows PC 불필요)

이 저장소에는 Windows용 exe 를 자동으로 빌드하는 워크플로가 포함돼 있습니다
(`.github/workflows/build-exe.yml`).

- GitHub 저장소의 **Actions** 탭 → **Build Windows exe** → **Run workflow** 를 누르면
  Windows 러너가 `.exe` 를 빌드해 **Artifacts** 로 올려줍니다. 거기서 내려받으면 됩니다.
- 버전 태그를 push 하면(`git tag v0.1.0 && git push --tags`) 자동으로 **릴리스**에도 첨부됩니다.

> ⚠️ exe 는 EasyOCR/PyTorch 등을 통째로 담아 **용량이 큽니다(수백 MB 이상)**.
> 또한 음표 인식에는 여전히 Audiveris 가 PC 에 별도로 설치돼 있어야 합니다.
> (exe 는 이 Python 프로그램을 번들한 것이고, Audiveris 는 포함하지 않습니다.)

> 참고: `.exe` 는 **Windows 에서만** 빌드/실행됩니다. macOS/Linux 에서는 같은 방식으로
> `pyinstaller packaging/sheet2mxl.spec` 를 실행하면 해당 OS용 실행 파일이 만들어집니다.

## 결과물에 대한 기대치

| 요소 | 담당 | 비고 |
|------|------|------|
| 음표 · 박자 · 조표 | Audiveris | 인쇄 악보에서 실용적, 손글씨 약함 |
| 코드 기호 | 위치기반 OCR | 인쇄체면 양호 |
| 가사(한글) | EasyOCR | 영어보다 어려움, 음표 매핑은 근접 정렬 |

## 라이선스

MIT
