@echo off
setlocal
cd /d "%~dp0"
title Build BloxGuard EXE

echo ==========================================
echo   BloxGuard - EXE Builder
echo ==========================================
echo.

where py >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python Launcher was not found.
    echo Install Python 3 from python.org and enable the Python Launcher.
    pause
    exit /b 1
)

echo Installing build requirements...
py -3 -m pip install --upgrade pip
if errorlevel 1 goto :failed
py -3 -m pip install pystray Pillow pyinstaller
if errorlevel 1 goto :failed

echo.
echo Building a standalone Windows executable...
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name BloxGuard --icon "%~dp0BloxGuard.ico" --distpath "%~dp0dist" --workpath "%TEMP%\rgb_build" --specpath "%TEMP%\rgb_build" ^
  --collect-all pystray ^
  --collect-all PIL ^
  parental.py
if errorlevel 1 goto :failed

echo.
echo ==========================================
echo BUILD COMPLETE
echo Your single-file app is:
echo %~dp0dist\BloxGuard.exe
echo ==========================================
echo Copy that EXE wherever you want. The build folder is no longer needed to run it.
pause
exit /b 0

:failed
echo.
echo BUILD FAILED. Read the error above and send me a screenshot.
pause
exit /b 1
