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
        x, y = width / 2, height / 2
        if not bar:
            # Leave gaps between the hub and fins in the window colour key.
            r = height * .46
            for side in (-1, 1):
                a, b = x + side*(r+3), x + side*(x-2)
                self.create_polygon(a, y-8, b-side*8, y-8, b, y,
                                    b-side*8, y+8, a, y+8, a+side*2, y,
                                    fill="#062536", outline="#226480")
                self.create_line(a, y-8, b-side*8, y-8, b, y, fill=colour)
                self.create_line(a+side*6, y, b-side*9, y, fill="#92f5ff", width=2)
                for i in range(3):
                    u = a+side*(5+i*5)
                    self.create_line(u, y+5, u+side*2, y+3, fill=colour)
            reactor(self, x, y, r, colour)
            return
        # Connected bevels with a fine cyan outer rim and interrupted rails.
        for inset, shade in ((1, colour), (2, "#143e53"), (4, config.BG)):
            a, b, c = inset, width-inset, height-inset
            k = 18
            self.create_polygon(a+k, a, b-k, a, b, a+k, b, c-k,
                                b-k, c, a+k, c, a, c-k, a, a+k, fill=shade)
        for side in (-1, 1):
            self.create_line(x+side*27, 2, x+side*95, 2, fill="#b2ffff", width=2)
            for i in range(4):
                u = x+side*(102+i*6)
                self.create_line(u, 4, u+side*3, 1, fill="#78e8ff", width=2)
        self.create_line(x-34, height-2, x+34, height-2, fill="#42bfff", width=2)


def reactor(canvas, x, y, radius, accent=config.ACCENT):
    """Concentric light rings with a readable silhouette at small sizes."""
    from math import cos, sin, tau

    def box(scale):
        d = radius*scale
        return x-d, y-d, x+d, y+d

    canvas.create_oval(*box(.82), fill="#031923", outline="#226184")
    for scale, count, gap, shade, weight in (
        (.96, 3, 14, accent, .065), (.71, 6, 9, "#3297bc", .075),
        (.53, 3, 12, "#abffff", .06)):
        for i in range(count):
            canvas.create_arc(*box(scale), start=90+i*360/count+gap/2,
                              extent=360/count-gap, style=tk.ARC, outline=shade,
                              width=max(1, round(radius*weight)))
    if radius >= 20:
        for i in range(36):
            angle = i*tau/36
            u, v = radius*cos(angle), radius*sin(angle)
            canvas.create_line(x+.83*u, y+.83*v, x+.89*u, y+.89*v,
                               fill="#70d9f3" if i % 3 else "#ffffff")
    for scale, ink in ((.42, "#08577a"), (.34, "#139ace"),
                       (.26, "#59edff"), (.18, "#f0ffff")):
        canvas.create_oval(*box(scale), fill=ink, outline="")


def divider(parent):
    rail = tk.Canvas(parent, height=7, bg=config.BG, highlightthickness=0)
    rail.pack(fill="x")

    def paint(event):
        rail.delete("all")
        w = event.width
        rail.create_line(0, 3, w, 3, fill="#1f4c62")
        for i in range(8):
            x = 14 + 6*i
            rail.create_line(x, 6, x+3, 1, fill="#56dbef" if i < 3 else "#27627c", width=2)
        rail.create_line(w-84, 3, w-14, 3, fill="#59bddc")

    rail.bind("<Configure>", paint)


def emblem(parent, size):
    canvas = tk.Canvas(parent, width=size, height=size, bg=config.BG, highlightthickness=0)
    reactor(canvas, size/2, size/2, size*.46)
    return canvas
