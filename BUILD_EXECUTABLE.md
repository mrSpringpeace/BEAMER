# Building a standalone executable (.exe)

The Windows release is a single `.exe` built with **Nuitka**.

## 1. Install Nuitka

In the project's virtual environment, with the pinned dependencies:

```bash
pip install -r requirements-lock.txt
pip install "nuitka[onefile]"
```

The `[onefile]` extra adds the compression that keeps the file small. If no C
compiler is installed, Nuitka downloads one on the first build.

## 2. Build

From the project root (where `main.py` is), run on one line, with the version
filled in:

```bash
python -m nuitka --onefile --assume-yes-for-downloads --enable-plugin=pyside6 --windows-console-mode=disable --windows-icon-from-ico=beam_icon.ico --include-data-files=beam_icon.png=beam_icon.png --include-data-files=beam_icon.ico=beam_icon.ico --nofollow-import-to=beamer.tests,pytest,tkinter --output-dir=build --output-filename=BEAMER_vX.XX.exe main.py
```

- `--onefile` – bundle everything into a single `.exe`,
- `--enable-plugin=pyside6` – include the Qt parts the app needs,
- `--windows-console-mode=disable` – launch without a console window,
- `--include-data-files=…` – bundle the window icons,
- `--nofollow-import-to=…` – leave out tests and unused packages.

The first build takes a long time because the libraries are compiled to C.

## 3. Result

The finished executable is `build/BEAMER_vX.XX.exe` and runs without a Python
installation. Start it from another folder before publishing it, and export a
DOCX report to check that the document template is included.
