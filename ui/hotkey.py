"""System-wide shortcut using the Windows RegisterHotKey function.

Windows delivers the key press to the thread that registered it, so that
thread waits for messages in the background and the UI stays responsive.
"""
import ctypes
import sys
import threading

MOD_NOREPEAT = 0x4000  # holding the keys fires only once
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
HOTKEY_ID = 1


class GlobalHotkey:
    def __init__(self, modifiers, key, on_press):
        self.modifiers = modifiers
        self.key = key
        self.on_press = on_press
        self._thread = None
        self._thread_id = None
        self._ready = threading.Event()
        self._registered = False

    def start(self):
        """Start listening. Returns False if the shortcut can't be registered."""
        if sys.platform != "win32":
            return False
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=5)
        return self._registered

    def stop(self):
        if self._thread and self._thread.is_alive():
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(timeout=2)

    def _listen(self):
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        # Creates this thread's message queue, so stop() can reach it.
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._registered = bool(user32.RegisterHotKey(
            None, HOTKEY_ID, self.modifiers | MOD_NOREPEAT, self.key))
        self._ready.set()
        if not self._registered:
            return
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    self.on_press()
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)
