"""Windows installation for one user, without administrator rights and without extra tools.

DownloadsCleaner-Setup.exe is the program itself under another name: it copies itself to
%LOCALAPPDATA%\\Programs\\DownloadsCleaner, makes shortcuts and an entry in "Installed apps".
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .i18n import tr
from .version import VERSION

NAME = "DownloadsCleaner"
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{NAME}"
NO_WINDOW = 0x08000000

MAKE_SHORTCUTS = """
$shell = New-Object -ComObject WScript.Shell
foreach ($folder in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
    $link = $shell.CreateShortcut((Join-Path $folder 'DownloadsCleaner.lnk'))
    $link.TargetPath = $env:DC_TARGET
    $link.WorkingDirectory = Split-Path -Parent $env:DC_TARGET
    $link.Save()
}
"""
REMOVE_SHORTCUTS = """
foreach ($folder in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
    $link = Join-Path $folder 'DownloadsCleaner.lnk'
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
}
"""


def is_setup(executable) -> bool:
    return bool(re.search(r"-setup(\s*\(\d+\))?$", Path(executable).stem, re.I))


def target() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / NAME / f"{NAME}.exe"


def powershell(script: str, exe: Path):
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], check=True,
                   env={**os.environ, "DC_TARGET": str(exe)}, creationflags=NO_WINDOW if sys.platform == "win32" else 0,
                   capture_output=True, timeout=60)


def register(exe: Path):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in (("DisplayName", tr("Очистка загрузок")), ("DisplayVersion", VERSION),
                            ("DisplayIcon", str(exe)), ("InstallLocation", str(exe.parent)),
                            ("Publisher", "Michael"), ("UninstallString", f'"{exe}" --uninstall')):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name in ("NoModify", "NoRepair"):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 1)


def unregister():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except FileNotFoundError:
        pass


def install(source: Path, run=powershell, add_entry=register) -> Path:
    exe = target()
    exe.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, exe)
    run(MAKE_SHORTCUTS, exe)
    add_entry(exe)
    return exe


def delete_later(exe: Path):
    """A running program cannot delete itself: a hidden command does it a few seconds after we close."""
    command = f'ping 127.0.0.1 -n 4 >nul & del /f /q "{exe}" & rmdir "{exe.parent}"'
    subprocess.Popen(f'cmd.exe /s /c "{command}"', creationflags=NO_WINDOW if sys.platform == "win32" else 0,
                     cwd=str(exe.parent.parent))


def uninstall(run=powershell, remove_entry=unregister, delete=delete_later):
    """Removes the program. Settings and journals in %LOCALAPPDATA%\\DownloadsCleaner stay."""
    exe = target()
    run(REMOVE_SHORTCUTS, exe)
    remove_entry()
    if exe.exists():
        delete(exe)
