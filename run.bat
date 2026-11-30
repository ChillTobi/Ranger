@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    call .venv\Scripts\activate.bat
)
python Ranger.py %*
if errorlevel 1 pause
