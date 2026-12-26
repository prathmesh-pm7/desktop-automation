"""Primary work area and event-driven glass surface."""
import ctypes
from ctypes import wintypes
import sys
import tkinter as tk

import config


def bounds(root):
    if sys.platform == "win32":
        area = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
            return area.left, area.top, area.right, area.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 60


def motion():
    if config.REDUCED_MOTION:
        return False
    enabled = wintypes.BOOL()
    return (sys.platform == "win32" and
            ctypes.windll.user32.SystemParametersInfoW(
                0x1042, 0, ctypes.byref(enabled), 0) and enabled.value)


class Glass(tk.Canvas):
    def draw(self, width, height, colour, *, bar=False):
        self.delete("all")
        r = min(height // 2, 30)
        for inset, ink in enumerate((colour, "#20435b", config.BG)):
            a, b, c = inset + 1, width - inset - 1, height - inset - 1
            self.create_polygon(a, r, a, a, r, a, b-r, a, b, a, b, r,
                                b, c-r, b, c, b-r, c, r, c, a, c, a, c-r,
                                smooth=True, splinesteps=18, fill=ink)
        if bar:
            for i, shade in enumerate(("#265b79", "#44aec9", "#8de9ff", "#699bf2", "#695dc4")):
                x = width // 2 + (i - 2) * 24
                self.create_line(x-12, 2, x+12, 2, fill=shade)
            return
        x, y = width // 2, height // 2
        for i, shade in enumerate(("#347fb2", "#62dff5", "#d4ffff", "#77baff", "#938bf2")):
            h = (3, 6, 9, 5, 3)[i]
            u = x + (i - 2) * 6
            self.create_line(u, y-h, u, y+h, width=3, capstyle="round", fill=shade)
        self.create_line(x-21, 2, x+21, 2, fill="#a2f6ff")
