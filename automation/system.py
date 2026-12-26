"""Actions that read information from this computer."""
from datetime import datetime


def get_time():
    return datetime.now().strftime("It is %I:%M %p on %A, %d %B %Y.")


def get_system_info():
    """Small, read-only summary. No file or screen enumeration."""
    import os
    import platform
    extra = ""
    if os.name == "nt":
        import ctypes
        import shutil
        try:
            memory = (ctypes.c_ulonglong * 8)()
            memory[0] = ctypes.sizeof(memory)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                extra += f"\nRAM available: {memory[2]/2**30:.1f} of {memory[1]/2**30:.1f} GiB"
            disk = shutil.disk_usage(os.environ["SystemRoot"])
            extra += f"\nSystem drive free: {disk.free/2**30:.1f} GiB"
        except (OSError, KeyError):
            pass
    return (f"System: {platform.system()} {platform.release()}\n"
            f"Architecture: {platform.machine()}\n"
            f"Logical CPU count: {os.cpu_count() or 'Unknown'}" + extra)
