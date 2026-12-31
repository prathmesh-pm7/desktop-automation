"""Contrast checks for the selected glass palette (not a physical display test)."""
import unittest

import config
from ui.dock import Waveform


def luminance(rgb):
    return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055)**2.4)
               for w, v in zip((.2126, .7152, .0722), rgb))


def contrast(a, b, alpha, wallpaper):
    def blended(c):
        return tuple(int(c[i:i+2], 16) / 255 * alpha + wallpaper * (1-alpha)
                     for i in (1, 3, 5))
    x, y = sorted((luminance(blended(a)), luminance(blended(b))))
    return (y + .05) / (x + .05)


class CloudSlateTests(unittest.TestCase):
    def test_text_and_buttons_contrast_on_black_and_white(self):
        for wallpaper in (0, 1):
            for foreground, background in (
                (config.TEXT, config.BG), (config.TEXT, config.SURFACE),
                (config.TEXT, config.CODE_SURFACE), (config.TEXT, config.SELECTION),
                (config.TEXT, config.HOVER), (config.MUTED, config.BG),
                (config.MUTED, config.SURFACE), (config.ACCENT, config.BG),
                (config.ACCENT_TEXT, config.ACCENT), (config.ACCENT_TEXT, config.ACCENT_HOVER),
                (config.SUCCESS, config.BG), (config.WARNING, config.SURFACE),
                (config.ERROR, config.BG),
            ):
                with self.subTest(foreground=foreground, background=background, wallpaper=wallpaper):
                    self.assertGreaterEqual(contrast(foreground, background, .82, wallpaper), 4.5)

    def test_collapsed_waveform_visible_at_existing_opacity(self):
        for wallpaper in (0, 1):
            for stroke in Waveform.colours:
                with self.subTest(stroke=stroke, wallpaper=wallpaper):
                    self.assertGreaterEqual(contrast(stroke, config.BG, .76, wallpaper), 3)
