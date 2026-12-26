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

from .version import VERSION

NAME = "DownloadsCleaner"
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{NAME}"
NO_WINDOW = 0x08000000

MAKE_SHORTCUTS = """
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
foreach ($folder in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
    $link = $shell.CreateShortcut((Join-Path $folder 'DownloadsCleaner.lnk'))
    $link.TargetPath = $env:DC_TARGET
    $link.WorkingDirectory = Split-Path -Parent $env:DC_TARGET
    $link.Save()
}
"""
REMOVE_SHORTCUTS = """
$ErrorActionPreference = 'Stop'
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


def system32() -> Path:
    """Windows tools are started by their full path, never whatever lies next to the program."""
    return Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32"


def powershell(script: str, exe: Path):
    program = system32() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run([str(program), "-NoProfile", "-NonInteractive", "-Command", script],
                            env={**os.environ, "DC_TARGET": str(exe)},
                            creationflags=NO_WINDOW if sys.platform == "win32" else 0,
                            capture_output=True, timeout=60)
    if result.returncode:
        raise OSError(result.stderr.decode(errors="replace").strip()[:500] or f"PowerShell: {result.returncode}")


def register(exe: Path):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in (("DisplayName", "Downloads Cleaner"), ("DisplayVersion", VERSION),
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
    """A running program cannot delete itself: a hidden command keeps trying for about ten minutes,
    in case the program is also open in another window."""
    wait = f'"{system32() / "PING.EXE"}" 127.0.0.1 -n 2 >nul'
    command = (f'for /l %i in (1,1,600) do @(if exist "{exe}" ({wait} & del /f /q "{exe}" 2>nul))'
               f' & rmdir "{exe.parent}"')
    shell = system32() / "cmd.exe"
    subprocess.Popen(f'"{shell}" /s /c "{command}"', creationflags=NO_WINDOW if sys.platform == "win32" else 0,
                     cwd=str(system32()))


def uninstall(run=powershell, remove_entry=unregister, delete=delete_later):
    """Removes the program. Settings and journals in %LOCALAPPDATA%\\DownloadsCleaner stay."""
    exe = target()
    run(REMOVE_SHORTCUTS, exe)
    remove_entry()
    if exe.exists():
        delete(exe)
