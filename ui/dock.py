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
    if "--motion" in sys.argv[1:]:
        return True
    enabled = wintypes.BOOL()
    return (sys.platform == "win32" and
            ctypes.windll.user32.SystemParametersInfoW(
                0x1042, 0, ctypes.byref(enabled), 0) and enabled.value)


def orb_image(widget, size):
    """Rasterize once per size and Tk interpreter, leaving corners clear."""
    from math import exp, sin, sqrt
    root = widget.winfo_toplevel()
    if not hasattr(root, "_orbs"):
        root._orbs = {}
    if size in root._orbs:
        return root._orbs[size]
    image = tk.PhotoImage(master=root, width=size, height=size)
    radius = size / 2
    for j in range(size):
        y = (j+.5)/radius - 1
        start = round(radius*(1-sqrt(1-y*y)))
        row = []
        for i in range(start, size-start):
            x = (i+.5)/radius - 1
            r = sqrt(x*x+y*y)
            # Two crossing ribbons under a luminous, cool glass rim.
            wave = .39*sin(3*x+.65)
            blue = exp(-13*(y-wave)**2 - 1.4*(x+.38)**2)
            ice = exp(-10*(y+.36*sin(3*x-.7))**2 - 1.8*(x-.5)**2)
            shine = exp(-60*(y-wave)**2 - 5*(x+.17)**2)
            rim = exp(-170*(r-.94)**2)
            rgb = (15+105*ice+100*shine+rim*(95+45*x),
                   41+151*blue+90*ice+65*shine+rim*(139-45*x),
                   48+143*blue+115*ice+70*shine+145*rim)
            row.append("#%02x%02x%02x" % tuple(min(255, int(v)) for v in rgb))
        if row:
            image.put("{"+" ".join(row)+"}", to=(start, j))
    root._orbs[size] = image
    return image


class Glass(tk.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.timer = None
        self.bind("<Map>", lambda e: self.shimmer())
        self.bind("<Unmap>", lambda e: self.stop_shimmer())

    def stop_shimmer(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        self.delete("light")

    def shimmer(self):
        """One short sweep per interaction. Never stack timers."""
        self.stop_shimmer()
        if self.winfo_ismapped() and self.find_withtag("orb") and motion():
            self._sweep(0)

    def _sweep(self, frame):
        from math import cos, sin, tau
        self.timer = None
        self.delete("light")
        bounds = self.bbox("orb")
        if not bounds or frame >= 32 or not self.winfo_ismapped():
            return
        left, top, right, bottom = bounds
        x, y = (left+right)/2, (top+bottom)/2
        radius = (right-left)/2
        phase = tau*frame/32
        swell = sin(phase/2)**2
        # Three refracted waves converge at opposite edges of the sphere.
        for i, shade in enumerate(("#76ffff", "#a2d9ee", "#f3ffff")):
            path = []
            for j in range(21):
                u = (j-10)/10
                wave = sin(3.5*u + phase + i*1.65)
                path.extend((x+radius*.96*u,
                             y+radius*(1-u*u)*(.12+.38*swell)*wave))
            self.create_line(*path, fill=shade, smooth=True, splinesteps=4,
                             width=max(1, radius*.055*swell), tags="light")
        for i, shade in enumerate(("#8efbff", "#b7e5ff")):
            angle = phase+i*tau/2
            r = radius*(.85+.1*swell)
            self.create_arc(x-r, y-r, x+r, y+r, start=angle*360/tau,
                            extent=20+60*swell, style=tk.ARC, width=2,
                            outline=shade, tags="light")
            px, py = x+r*cos(angle), y-r*sin(angle)
            self.create_oval(px-1.5, py-1.5, px+1.5, py+1.5, fill="white",
                             outline="", tags="light")
        self.timer = self.after(34, self._sweep, frame+1)

    def surface(self, width, height, bar):
        self.delete("all")
        radius = min(32 if bar else 25, height/2, width/2)
        for inset, colour in ((1, "#79dce4" if bar else config.BORDER),
                              (2, "#29484e"), (3, config.BG)):
            a, b, c = inset, width-inset, height-inset
            r = radius
            self.create_polygon(a, r, a, a, r, a, b-r, a, b, a, b, r,
                                b, c-r, b, c, b-r, c, r, c, a, c, a, c-r,
                                smooth=True, splinesteps=20, fill=colour)
        if not bar:
            self.create_line(width/2-17, 7, width/2+17, 7, fill=config.BORDER,
                             width=3, capstyle="round")
            return
        stops = [(69,145,161), (129,233,237), (211,252,255), (69,145,161)]
        for i in range(36):
            k, part = divmod(i, 12)
            rgb = tuple(round(a+(b-a)*part/12) for a, b in zip(stops[k], stops[k+1]))
            step = (width-2*radius)/36
            x = radius+i*step
            self.create_line(x, height-2, x+step+1, height-2,
                             width=2, fill="#%02x%02x%02x" % rgb)

    def draw(self, width, height, colour, *, bar=False):
        self.surface(width, height, bar)


class Waveform(Glass):
    """A visual voice-note motif. No recording or audio input."""
    colours = ("#4fa8b9", "#58bbca", "#61cdd6", "#72e0e5", "#81e9ed",
               "#95f1f3", "#a6f5f8", "#b9fafd", "#d1fdff", "#efffff",
               "#d1fdff", "#b9fafd", "#a6f5f8", "#95f1f3", "#81e9ed",
               "#72e0e5", "#61cdd6", "#58bbca", "#4fa8b9")

    def draw(self, width, height, colour):
        self.stop_shimmer()
        self.transition(width, height, 0, 0)
        if colour != "#55d4ed":
            self.itemconfigure(self.find_all()[0], fill=colour)

    def transition(self, width, height, step, blend):
        self.surface(width, height, True)
        self.bars = [self.create_line(0, 0, 0, 1, fill=ink, tags="wave",
                                     width=max(2, round(height*.071)), capstyle="round")
                     for ink in self.colours]
        self._pose(width, height, step*.52, blend)

    def _pose(self, width, height, phase, blend):
        from math import sin
        for i, bar in enumerate(self.bars):
            u = (i-9)/9
            x = width/2 + u*(width*.37 + width*.04*blend)
            y = height/2 + blend*(height/2-4)
            pulse = (.5 + .5*sin(i*1.7-phase))*(.72+.28*sin(phase*.73+i*.65))
            half = height*(.035 + (.07+.23*pulse)*(1-u*u))*(1-blend)
            self.coords(bar, x, y-half, x, y+half+.25)

    def shimmer(self):
        self.stop_shimmer()
        if self.winfo_ismapped() and hasattr(self, "bars") and motion():
            self._sweep(0)

    def _sweep(self, frame):
        self.timer = None
        if not self.winfo_ismapped():
            return
        self._pose(self.winfo_width(), self.winfo_height(), frame*.36 if frame < 32 else 0, 0)
        if frame < 32:
            self.timer = self.after(36, self._sweep, frame+1)


def emblem(parent, size):
    canvas = Glass(parent, width=size, height=size, bg=config.BG, highlightthickness=0)
    canvas.create_image(size/2, size/2, image=orb_image(canvas, size), tags="orb")
    canvas.bind("<Enter>", lambda e: canvas.shimmer())
    return canvas
