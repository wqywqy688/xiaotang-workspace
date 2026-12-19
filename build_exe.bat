@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv .venv || exit /b 1
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -B tools\bootstrap.py || exit /b 1
"%PY%" -B tools\build.py || exit /b 1
echo Check the ZIP and checksum in dist.
endlocal
