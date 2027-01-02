"""Deleting always means the Recycle Bin."""
import os
import sys
from pathlib import Path

from .i18n import tr


def no_recycle_bin(folder) -> bool:
    """A memory stick or a network folder: Windows deletes there for good, after asking."""
    if sys.platform != "win32":
        return False
    import ctypes
    drive = Path(folder).anchor
    return bool(drive) and ctypes.windll.kernel32.GetDriveTypeW(drive) in (2, 4)  # removable, network


def to_recycle_bin(path: Path):
    path = os.path.abspath(str(path))
    if sys.platform != "win32":
        from send2trash import send2trash  # only for trying the program outside Windows
        send2trash(path)
        return
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE = 3
    FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI, FOF_WANTNUKEWARNING = 0x10, 0x40, 0x400, 0x4000
    operation = SHFILEOPSTRUCTW()
    operation.wFunc = FO_DELETE
    names = ctypes.create_unicode_buffer(path + "\0")  # the list of names ends with two zeros
    operation.pFrom = ctypes.addressof(names)
    # WANTNUKEWARNING: Windows asks before it would delete for good instead of recycling
    operation.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_WANTNUKEWARNING
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
    if code or operation.fAnyOperationsAborted or os.path.exists(path):
        raise OSError(tr("Windows не переместила файл в Корзину"))
