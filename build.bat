@echo off
rem Builds DownloadsCleaner.exe and puts it into Finished tools.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_release.ps1"
pause
