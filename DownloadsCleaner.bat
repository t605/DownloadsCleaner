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
"%PY%" -c "import sys; sys.exit(sys.version_info >= (3, 15))" 2>nul
if not errorlevel 1 goto packages
rmdir /s /q "%VENV%"

:find
echo Creating a private Python environment...
rem the newest Python may be too new for the libraries: the versions that work are tried first
for %%V in (3.14 3.13 3.12 3.11 3.10) do if not exist "%PY%" py -%%V -m venv "%VENV%" 2>nul
if exist "%PY%" goto packages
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
echo With Python 3.15 or newer, install Python 3.14 from https://www.python.org/downloads/ first.
pause
exit /b 1
