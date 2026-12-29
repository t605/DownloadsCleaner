@echo off
rem Starts DownloadsCleaner from the source folder. Finds Python and installs the libraries.
rem The finished program is DownloadsCleaner.exe, made by build.bat.
setlocal
cd /d "%~dp0"
set "DATA=%LOCALAPPDATA%\DownloadsCleaner"
set "VENV=%DATA%\venv"
set "PY=%VENV%\Scripts\python.exe"
if not exist "%DATA%" mkdir "%DATA%"

if not exist "%PY%" goto find
"%PY%" -c "pass" 2>nul
if not errorlevel 1 goto packages
rmdir /s /q "%VENV%"

:find
echo Creating a private Python environment...
py -3 -m venv "%VENV%" 2>nul
if exist "%PY%" goto packages
python -m venv "%VENV%" 2>nul
if exist "%PY%" goto packages
echo.
echo Python was not found. Get it from https://www.python.org/downloads/ and run this file again.
pause
exit /b 1

:packages
"%PY%" -c "import PySide6, av, pypdf, tesserocr, faster_whisper, wordfreq" 2>nul
if not errorlevel 1 goto ready
echo Installing libraries. This takes a few minutes and needs internet...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

:ready
if "%~1"=="--setup-only" exit /b 0
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0main.py"
exit /b 0

:failed
echo.
echo Could not install the libraries. Check the internet connection and run this file again.
pause
exit /b 1
