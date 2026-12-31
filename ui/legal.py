"""Show bundled legal documents locally, without launching a browser."""
import tkinter as tk
from tkinter import ttk

import config
from ui.widgets import text_button

DOCUMENTS = (
    ("Privacy Policy", "PRIVACY.md"),
    ("Terms & Conditions", "TERMS.md"),
)


def read_documents():
    """Only these known local files; no user paths, network or execution."""
    return [(label, (config.BUNDLE_FOLDER / name).read_text(encoding="utf-8"))
            for label, name in DOCUMENTS]


def show(parent):
    dialog = tk.Toplevel(parent)
    dialog.title("Iris · Privacy & terms")
    dialog.configure(bg=config.BG)
    dialog.transient(parent)
    dialog.minsize(350, 260)
    width = min(680, parent.winfo_screenwidth() - 40)
    height = min(550, parent.winfo_screenheight() - 70)
    dialog.geometry(f"{width}x{height}")
    dialog.attributes("-topmost", True)
    dialog.bind("<Escape>", lambda event: dialog.destroy())

    notebook = ttk.Notebook(dialog)
    notebook.pack(fill="both", expand=True, padx=12, pady=(12, 4))
    try:
        documents = read_documents()
    except (OSError, UnicodeError):
        documents = [("Documents unavailable",
                      "The bundled legal documents are missing or damaged. "
                      "See PRIVACY.md and TERMS.md in the official Iris repository.")]

    for label, content in documents:
        frame = tk.Frame(notebook, bg=config.BG)
        notebook.add(frame, text=label)
        area = tk.Text(frame, bg=config.BG, fg=config.TEXT,
                       font=config.FONT, wrap="word", relief="flat",
                       padx=12, pady=12, takefocus=True)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=area.yview)
        area.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        area.pack(fill="both", expand=True)
        area.insert("1.0", content)
        area.config(state="disabled")
    text_button(dialog, "Close", dialog.destroy).pack(pady=(4, 12))
    return dialog
