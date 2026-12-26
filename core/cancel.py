"""One flag for the Stop button: the long loops call check()."""
import threading

_flag = threading.Event()


class Cancelled(BaseException):
    """Not an Exception: the places that forgive an unreadable file must not swallow it."""


def request():
    _flag.set()


def clear():
    _flag.clear()


def check():
    if _flag.is_set():
        raise Cancelled()
