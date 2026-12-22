@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment not found. See README.md
  pause
  exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" app.py --tray --open
if errorlevel 1 pause
