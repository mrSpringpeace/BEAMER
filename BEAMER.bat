@echo off
rem Starts BEAMER without a console window. Uses the project's virtual
rem environment (venv or .venv) when there is one, otherwise the system Python.
cd /d "%~dp0"
set "PYDIR="
if exist ".venv\Scripts\pythonw.exe" set "PYDIR=.venv\Scripts\"
if exist "venv\Scripts\pythonw.exe" set "PYDIR=venv\Scripts\"
"%PYDIR%python" -c "import sys, importlib.util as u; sys.exit(any(u.find_spec(m) is None for m in ('PySide6', 'matplotlib', 'numpy', 'scipy', 'shapely', 'docx')))" >nul 2>nul
if errorlevel 1 goto missing
start "" "%PYDIR%pythonw" main.py
exit /b 0

:missing
echo BEAMER cannot start: Python or its libraries were not found.
echo.
echo Run these two commands in this folder, then start BEAMER.bat again:
echo   py -3 -m venv venv
echo   venv\Scripts\python -m pip install -r requirements.txt
echo.
pause
exit /b 1
