@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --windowed --name HaichangWave --hidden-import openpyxl --hidden-import xlrd app.py
if errorlevel 1 goto fail
echo EXE: dist\HaichangWave\HaichangWave.exe
pause
exit /b 0
:fail
pause
exit /b 1
