"""Small reusable controls with hover and press feedback."""
import tkinter as tk

import config
from ui import icons


class IconButton(tk.Label):
    def __init__(self, parent, name, command, background=config.BG, size=28):
        super().__init__(parent, bg=background, width=size, height=size,
                         cursor="hand2", bd=0)
        self.configure(takefocus=True)
        self.bind("<FocusIn>", lambda e: self._show(config.ACCENT, config.HOVER))
        self.bind("<FocusOut>", lambda e: self._show(config.MUTED, self.base))
        self.bind("<space>", lambda e: self.enabled and self.command())
        self.bind("<Return>", lambda e: self.enabled and self.command())
        self.name, self.command, self.base = name, command, background
        self.enabled = True
        self._show(config.MUTED, background)
        self.bind("<Enter>", lambda e: self.enabled and self._show(config.TEXT, config.HOVER))
        self.bind("<Leave>", lambda e: self.enabled and self._show(config.MUTED, self.base))
        self.bind("<ButtonPress-1>", lambda e: self.enabled and self._show(config.ACCENT, config.HOVER))
        self.bind("<ButtonRelease-1>", self._release)

    def _show(self, colour, background):
        self.config(image=icons.icon(self.name, 16, colour, background),
                    bg=background)

    def _release(self, event):
        inside = (0 <= event.x < self.winfo_width()
                  and 0 <= event.y < self.winfo_height())
        if self.enabled:
            self._show(config.TEXT if inside else config.MUTED,
                       config.HOVER if inside else self.base)
            if inside:
                self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow")
        self._show(config.MUTED if enabled else config.BORDER, self.base)


def text_button(parent, text, command, primary=False):
    colours = ((config.ACCENT, config.ACCENT_HOVER, config.ACCENT_TEXT) if primary
               else (config.HOVER, config.BORDER, config.TEXT))
    rest, over, ink = colours
    button = tk.Button(
        parent, text=text, command=command, font=config.FONT_BOLD, bg=rest,
        fg=ink, activebackground=over, activeforeground=ink, relief="flat",
        bd=0, highlightthickness=1, highlightbackground=rest, highlightcolor=config.ACCENT,
        padx=12, pady=3, cursor="hand2",
        disabledforeground=config.MUTED)
    button.bind("<Enter>", lambda e: button.config(bg=over))
    button.bind("<Leave>", lambda e: button.config(bg=rest))
    return button
