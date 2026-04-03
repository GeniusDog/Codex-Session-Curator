@echo off
rem Codex Session Curator
rem Developer: ZhuLong
rem Homepage: https://github.com/GeniusDog
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --windowed --onefile --name "Codex-Session-Curator" app.py
echo.
echo Build finished. Output:
echo %~dp0dist\Codex-Session-Curator.exe
pause
