"""Scrollable, read-only conversation with light formatting."""
import re
import tkinter as tk

import config
from core.history import retention_excess
from ui import icons, dock

INLINE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`)")


class ChatView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=config.BG)
        self.text = tk.Text(
            self, wrap="word", state="disabled", bg=config.BG, fg=config.TEXT,
            font=config.FONT, relief="flat", highlightthickness=0, bd=0,
            padx=16, pady=10, width=1, height=1, spacing2=3, cursor="arrow",
            selectbackground=config.SELECTION, selectforeground=config.TEXT, yscrollcommand=self._scrolled)
        self.text.pack(side="left", fill="both", expand=True)
        # A thin position marker instead of the bulky Windows scrollbar.
        self.marker = tk.Frame(self, bg=config.BORDER, width=3)
        self.retention = tk.Label(self, text="Older messages trimmed from this view",
                                  bg=config.SURFACE, fg=config.MUTED,
                                  font=config.FONT_SMALL, anchor="w", padx=12, pady=4)
        self.hero = dock.emblem(self, 94)
        self._tags()
        self.clear()

    def _tags(self):
        tag = self.text.tag_config
        tag("you", background=config.SURFACE, lmargin1=56, lmargin2=56,
            lmargincolor=config.BG, rmargin=2, rmargincolor=config.BG,
            spacing1=8, spacing3=8)
        tag("who", foreground=config.ACCENT, font=config.FONT_SMALL, spacing3=3)
        tag("body", spacing3=2)
        tag("bold", font=config.FONT_BOLD)
        tag("inline", font=config.FONT_CODE, background=config.SURFACE)
        tag("code", font=config.FONT_CODE, background=config.CODE_SURFACE,
            lmargin1=10, lmargin2=10, rmargin=10, lmargincolor=config.CODE_SURFACE,
            rmargincolor=config.CODE_SURFACE, spacing1=2, spacing2=0)
        tag("notice", foreground=config.MUTED, font=config.FONT_SMALL,
            lmargin2=14, spacing3=2)
        tag("gap", font=("Segoe UI", 5))
        tag("title", font=config.FONT_TITLE, justify="center", spacing1=8,
            spacing3=8)
        tag("hint", foreground=config.MUTED, justify="center", spacing3=4)

    def clear(self):
        """Empty the view and show the welcome text."""
        self.retention.pack_forget()
        self.hero.pack(side="top", before=self.text, pady=(16, 0))
        self.empty = True
        self._write(("Your desktop, at your command.\n", "title"),
                    ("Open Tools for everyday commands, or type a question.\n", "hint"),
                    (f"{config.HOTKEY_LABEL} toggles the launcher.\n", "hint"),
                    replace=True)

    def add_message(self, sender, message):
        if sender == "You":
            self._write((f"{message}\n", "you"), ("\n", "gap"))
        else:
            self._write((f"{sender}\n", "who"), *self._format(message),
                        ("\n", "gap"))

    def add_notice(self, message):
        self._write((f"{message}\n", "notice"), ("\n", "gap"))

    def add_result(self, result):
        first = result.split("\n", 1)[0]
        if first.startswith("Cancelled"):
            name, colour = "skip", config.MUTED
        elif " failed: " in first:
            name, colour = "fail", config.ERROR
        else:
            name, colour = "ok", config.SUCCESS
        self._write((f"  {result}\n", "notice"), ("\n", "gap"))
        # Put the drawn status mark in front of the line just written.
        line = int(self.text.index("end-1c").split(".")[0])
        start = self.text.search(f"  {first}", f"{line}.0", backwards=True)
        self.text.config(state="normal")
        if start:  # the start of an exceptionally long result may be trimmed
            self.text.image_create(start, image=icons.icon(name, 14, colour, config.BG))
            self.text.tag_add("notice", start)
        self._trim()
        self.text.config(state="disabled")
        self.text.see("end")

    def _format(self, message):
        """Turn simple Markdown into (text, tag) pieces."""
        pieces = []
        for index, block in enumerate(message.split("```")):
            if index % 2:  # inside a code block
                code = re.sub(r"\A[\w+#.-]*\n", "", block).strip("\n")
                pieces.append((code + "\n", "code"))
                continue
            for row in block.strip("\n").split("\n") if block.strip("\n") else []:
                base = "body"
                if row.startswith("#"):
                    row, base = row.lstrip("# "), "bold"
                row = re.sub(r"^(\s*)[-*] ", "\\1\u2022  ", row)
                for part in INLINE.split(row):
                    if part.startswith("**") and part.endswith("**") and len(part) > 4:
                        pieces.append((part[2:-2], "bold"))
                    elif part.startswith("`") and part.endswith("`") and len(part) > 2:
                        pieces.append((part[1:-1], "inline"))
                    elif part:
                        pieces.append((part, base))
                pieces.append(("\n", base))
        return pieces

    def _write(self, *pieces, replace=False):
        if not replace:
            self.hero.pack_forget()
        # The box is unlocked only while we write, so the user can't edit it.
        self.text.config(state="normal")
        if replace or self.empty and pieces[0][1] != "title":
            self.text.delete("1.0", "end")
            self.empty = replace
        for content, tag in pieces:
            self.text.insert("end", content, tag)
        self._trim()
        self.text.config(state="disabled")
        if replace:
            self.text.yview_moveto(0)
        else:
            self.text.see("end")

    def _trim(self):
        """Keep the Tk widget small on an always-open, older desktop.

        Count indices, not just printable characters, so status images count
        toward the limit too. Trim at line boundaries when possible.
        """
        counted = self.text.count("1.0", "end-1c", "indices")
        indices = counted[0] if counted else 0
        lines = int(self.text.index("end-1c").split(".")[0])
        extra, extra_lines = retention_excess(indices, lines)
        if not extra and not extra_lines:
            return
        cut = self.text.index(f"1.0 + {extra} indices")
        line_cut = f"{extra_lines + 1}.0"
        if self.text.compare(line_cut, ">", cut):
            cut = line_cut
        if not cut.endswith(".0"):
            next_line = self.text.index(f"{cut} lineend + 1 indices")
            if self.text.compare(next_line, "<", "end-1c"):
                cut = next_line
        self.text.delete("1.0", cut)
        if not self.retention.winfo_manager():
            self.retention.pack(side="top", fill="x", before=self.text, padx=10)

    def _scrolled(self, first, last):
        first, last = float(first), float(last)
        if last - first >= 0.999:
            self.marker.place_forget()
        else:
            self.marker.place(relx=1.0, x=-6, rely=first,
                              relheight=max(last - first, 0.06), width=3)
