@echo off
cd /d "%~dp0"
start "" "%~dp0.venv\Scripts\pythonw.exe" app.py --tray --capture
if errorlevel 1 pause
