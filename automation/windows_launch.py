"""Restore normal Windows DLL lookup for external programs from a frozen build."""
from contextlib import contextmanager
import sys


@contextmanager
def normal_dll_lookup():
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        yield
        return

    import ctypes

    set_directory = ctypes.windll.kernel32.SetDllDirectoryW
    if not set_directory(None):
        raise OSError("Could not restore normal Windows program library lookup")
    try:
        yield
    finally:
        # Restore the packaged runtime's location for imports in this process.
        if not set_directory(sys._MEIPASS):
            raise OSError("Could not restore Iris runtime library lookup")
