"""Multiline text box with a send icon. It knows nothing about chat or AI."""
import tkinter as tk

import config
from ui.widgets import IconButton

PLACEHOLDER = "Enter a command or question…"
MAX_LINES = 4


class CommandInput(tk.Frame):
    def __init__(self, parent, on_submit):
        super().__init__(parent, bg=config.BG)
        self.on_submit = on_submit  # function to call with the typed text
        self.enabled = True

        self.box = tk.Frame(self, bg=config.SURFACE, highlightthickness=1,
                            highlightbackground=config.BORDER,
                            highlightcolor=config.ACCENT)
        self.box.pack(fill="x", padx=0, pady=0)

        self.button = IconButton(self.box, "send", self.submit,
                                 background=config.SURFACE, size=30)
        self.button.pack(side="right", anchor="s", padx=6, pady=6)
        self.entry = tk.Text(
            self.box, height=1, width=1, wrap="word", bg=config.SURFACE,
            fg=config.TEXT, insertbackground=config.ACCENT, relief="flat",
            bd=0, highlightthickness=0, font=config.FONT, undo=True,
            padx=2, pady=2)
        self.entry.pack(side="left", fill="x", expand=True, padx=(8, 0), pady=6)
        self.hint = tk.Label(self.entry, text=PLACEHOLDER, bg=config.SURFACE,
                             fg=config.MUTED, font=config.FONT, bd=0,
                             cursor="xterm")
        self.hint.place(x=4, rely=0.5, anchor="w")
        self.hint.bind("<Button-1>", lambda e: self.focus())

        self.entry.bind("<Tab>", self._next)
        self.entry.bind("<Shift-Tab>", self._previous)
        self.entry.bind("<Return>", self._enter)
        self.entry.bind("<KP_Enter>", self._enter)
        self.entry.bind("<Shift-Return>", lambda e: None)  # new line
        self.entry.bind("<<Modified>>", self._changed)
        self.entry.bind("<Configure>", lambda e: self._resize())
        self.entry.bind("<FocusIn>", lambda e: self.box.config(highlightbackground=config.ACCENT))
        self.entry.bind("<FocusOut>", lambda e: self.box.config(highlightbackground=config.BORDER))

    def _next(self, event):
        self.entry.tk_focusNext().focus_set()
        return "break"

    def _previous(self, event):
        self.entry.tk_focusPrev().focus_set()
        return "break"

    def _enter(self, event):
        self.submit()
        return "break"  # don't also insert a new line

    def _changed(self, event=None):
        if self.entry.get("1.0", "end-1c"):
            self.hint.place_forget()
        else:
            self.hint.place(x=4, rely=0.5, anchor="w")
        self._resize()
        self.entry.edit_modified(False)

    def _resize(self):
        counted = self.entry.count("1.0", "end", "displaylines")
        lines = counted[0] if isinstance(counted, tuple) else counted or 1
        self.entry.config(height=max(1, min(MAX_LINES, lines)))
        self.entry.see("insert")

    def submit(self):
        message = self.entry.get("1.0", "end-1c").strip()
        if not message or not self.enabled:
            return
        self.entry.delete("1.0", "end")
        self.on_submit(message)

    def prefill(self, command):
        """Offer an editable shortcut without submitting or replacing a draft."""
        if not self.enabled or self.entry.get("1.0", "end-1c"):
            self.focus()
            return False
        self.entry.insert("1.0", command)
        self.entry.mark_set("insert", "end-1c")
        self.focus()
        return True

    def set_enabled(self, enabled):
        """Block sending while a reply is pending. Typing still works."""
        self.enabled = enabled
        self.button.set_enabled(enabled)

    def focus(self):
        self.entry.focus_force()
