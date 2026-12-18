@echo off
cd /d "%~dp0"
env\Scripts\python.exe -m PyInstaller --distpath release --windowed --onedir --name HaichangWave --hidden-import python_calamine --hidden-import pandas.io.excel._calamine --hidden-import mpl_toolkits.mplot3d --exclude-module scipy --exclude-module IPython --exclude-module PyQt6 --exclude-module PySide6 app.py
