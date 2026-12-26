"""Actions that read information from this computer."""
from datetime import datetime


def get_time():
    return datetime.now().strftime("It is %I:%M %p on %A, %d %B %Y.")


def get_system_info():
    """Small, read-only summary. No file or screen enumeration."""
    import os
    import platform
    return (f"System: {platform.system()} {platform.release()}\n"
            f"Architecture: {platform.machine()}\n"
            f"Logical CPU count: {os.cpu_count() or 'Unknown'}")
