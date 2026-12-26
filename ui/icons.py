"""Draws the logo and icons with smooth edges, without any image library.

Tkinter's own shapes look jagged on Windows. Here each pixel is coloured by
how close it is to a shape, which gives anti-aliased edges. Images are drawn
once and cached, so there is no ongoing cost.
"""
import math
import tkinter as tk
from functools import lru_cache

import config

KEY_COLOUR = "#010203"  # pixels of this colour become see-through on Windows


# --- shapes: each returns the distance from a point to the shape's edge ------
def disc(cx, cy, radius):
    return lambda x, y: math.hypot(x - cx, y - cy) - radius


def ring(cx, cy, radius, width):
    return lambda x, y: abs(math.hypot(x - cx, y - cy) - radius) - width / 2


def line(points, width):
    segments = list(zip(points, points[1:]))

    def distance(x, y):
        best = 1e9
        for (ax, ay), (bx, by) in segments:
            dx, dy = bx - ax, by - ay
            t = ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1)
            t = max(0.0, min(1.0, t))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return best - width / 2

    return distance


def _orbit_point(angle):
    """A point on the tilted orbit, on a 24 x 24 grid."""
    tilt = math.radians(-32)
    x, y = 10 * math.cos(angle), 4.6 * math.sin(angle)
    return (12 + x * math.cos(tilt) - y * math.sin(tilt),
            12 + x * math.sin(tilt) + y * math.cos(tilt))


def _mark(colour):
    """The assistant's symbol: a core with one orbit and its satellite."""
    orbit = [_orbit_point(i * math.tau / 36) for i in range(37)]
    sx, sy = _orbit_point(-0.25)
    return [(line(orbit, 1.5), colour), (disc(12, 12, 3.3), config.TEXT),
            (disc(sx, sy, 2.2), colour)]


def _icon(name, colour):
    stroke = lambda *points: (line(points, 1.6), colour)
    if name == "mark":
        return _mark(colour)
    if name == "new":
        return [stroke((12, 5), (12, 19)), stroke((5, 12), (19, 12))]
    if name == "settings":
        return [stroke((4, 8), (20, 8)), stroke((4, 16), (20, 16)),
                (disc(9, 8, 2.6), colour), (disc(15, 16, 2.6), colour)]
    if name == "collapse":
        return [stroke((6, 12), (18, 12))]
    if name == "close":
        return [stroke((7, 7), (17, 17)), stroke((17, 7), (7, 17))]
    if name == "ok":
        return [stroke((5, 13), (10, 18), (19, 7))]
    if name == "fail":
        return [stroke((7, 7), (17, 17)), stroke((17, 7), (7, 17))]
    if name == "skip":
        return [stroke((6, 12), (18, 12))]
    if name == "send":
        return [stroke((12, 19), (12, 5)), stroke((6, 11), (12, 5), (18, 11))]
    raise ValueError(name)


# --- painting ----------------------------------------------------------------
def _rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def _blend(under, over, amount):
    return tuple(round(u + (o - u) * amount) for u, o in zip(under, over))


def _coverage(distance):
    return max(0.0, min(1.0, 0.5 - distance))


def _paint(size, layers, pixel_under):
    """layers are (shape on a 24 grid, colour); pixel_under gives the base."""
    scale = size / 24
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            x, y = (px + 0.5) / scale, (py + 0.5) / scale
            base = pixel_under(px, py)
            if base != _rgb(KEY_COLOUR):
                for shape, colour in layers:
                    base = _blend(base, _rgb(colour),
                                  _coverage(shape(x, y) * scale))
            row.append("#%02x%02x%02x" % base)
        rows.append("{" + " ".join(row) + "}")
    image = tk.PhotoImage(width=size, height=size)
    image.put(" ".join(rows))
    return image


@lru_cache(maxsize=None)
def icon(name, size, colour, background):
    return _paint(size, _icon(name, colour), lambda px, py: _rgb(background))


@lru_cache(maxsize=None)
def launcher(size, state, status_colour):
    """The round floating launcher. state: 'rest', 'hover' or 'press'."""
    face = {"rest": "#1c1d22", "hover": "#25262e", "press": "#141519"}[state]
    edge = {"rest": "#43454f", "hover": config.ACCENT, "press": config.ACCENT}[state]
    centre, radius = size / 2, size / 2 - 0.5

    def background(px, py):
        d = math.hypot(px + 0.5 - centre, py + 0.5 - centre) - radius
        if _coverage(d) < 0.35:
            return _rgb(KEY_COLOUR)
        # A dark outer rim hides the hard edge of a see-through window.
        colour = _blend((12, 12, 15), _rgb(edge), _coverage(d + 1.0))
        return _blend(colour, _rgb(face), _coverage(d + 2.2))

    # The symbol fills the middle; the status dot sits at the lower right.
    scale = size / 24
    layers = []
    for shape, colour in _mark(config.ACCENT):
        inner = lambda x, y, s=shape: s((x - 12) / 0.62 + 12,
                                        (y - 12) / 0.62 + 12) * 0.62
        layers.append((inner, colour))
    if status_colour:
        at = 24 * 0.77
        layers += [(disc(at, at, 4.6 / scale), face),
                   (disc(at, at, 3.2 / scale), status_colour)]
    return _paint(size, layers, background)
