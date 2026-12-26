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
        orbit(self, x, y, height*.34)
        for side in (-1, 1):
            self.create_line(x+side*18, y, x+side*32, y, fill="#36637f")
            self.create_line(x+side*20, y, x+side*24, y, fill="#84eeff", width=2)
        self.create_line(x-19, 2, x+19, 2, fill="#a2f6ff")


def orbit(canvas, x, y, radius):
    """Static orbital light trails. Draw once at the requested size."""
    from math import cos, sin, tau
    for scale, colour in ((.94, "#102b44"), (.71, "#14355a"), (.47, "#19547a")):
        r = radius*scale
        canvas.create_oval(x-r, y-r, x+r, y+r, fill=colour, outline="")
    for angle, shade in ((-.55, "#837aff"), (.55, "#49cbff"), (0, "#b2ffff")):
        points = []
        for i in range(49):
            a = i*tau/48
            u, v = radius*cos(a), radius*.4*sin(a)
            points.extend((x+u*cos(angle)-v*sin(angle), y+u*sin(angle)+v*cos(angle)))
        canvas.create_line(*points, fill=shade, width=max(1, radius*.037), smooth=True)
    r = radius*.15
    canvas.create_oval(x-r, y-r, x+r, y+r, fill="#edffff", outline=config.ACCENT)


def emblem(parent, size):
    canvas = tk.Canvas(parent, width=size, height=size, bg=config.BG, highlightthickness=0)
    orbit(canvas, size/2, size/2, size*.46)
    return canvas
