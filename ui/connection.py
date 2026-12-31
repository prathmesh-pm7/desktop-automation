"""User-initiated Groq connection test. Never save or display credentials."""
import queue
import threading
import tkinter as tk
from tkinter import filedialog

import config
from ai.action_parser import parse_plan, response_format
from ai.groq_client import AIError, GroqClient
from ai.prompt_manager import Conversation
from ui.widgets import text_button


def probe(client):
    messages = Conversation().build_messages("Reply with OK and an empty actions array.")
    reply, actions = parse_plan(client.ask(messages, response_format()))
    if not reply or actions:
        raise AIError("Unexpected model reply. Try another model.")


def connect(window):
    if getattr(window, "checking", False):
        return
    dialog = tk.Toplevel(window.root, bg=config.BG)
    dialog.title("Groq connection")
    dialog.transient(window.root)
    dialog.attributes("-topmost", True)
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.bind("<Escape>", lambda e: dialog.destroy())

    def label(text, colour=config.TEXT, font=config.FONT):
        item = tk.Label(dialog, text=text, fg=colour, bg=config.BG, font=font,
                        anchor="w", wraplength=350, justify="left")
        item.pack(fill="x", padx=20, pady=5)
        return item

    label("Connect Groq", config.ACCENT, config.FONT_TITLE)
    label(f"Model   /   {config.MODEL}", config.MUTED)
    label("Test with a fixed prompt. Your chat and local results stay on this device.")
    label("Groq cloud services are for eligible users aged 18+. Use your own key.", config.MUTED)
    label("Use the configured key or enter a session key below.", config.MUTED)
    entry = tk.Entry(dialog, show="•", bg=config.SURFACE, fg=config.TEXT,
                     insertbackground=config.ACCENT, relief="flat", font=config.FONT)
    entry.pack(fill="x", padx=20, ipady=7)
    status = label("Session keys are forgotten on exit.", config.MUTED)

    def select():
        path = filedialog.askopenfilename(parent=dialog, title="Choose your Groq .env",
                                          filetypes=[("Environment files", "*.env")])
        if not path:
            return
        try:
            from dotenv import dotenv_values
            key = dotenv_values(path, interpolate=False).get("GROQ_API_KEY")
            if not key:
                raise ValueError()
        except (ValueError, OSError, ImportError):
            status.config(text="Could not load GROQ_API_KEY. Enter a session key.", fg=config.ERROR)
            return
        entry.delete(0, "end")
        entry.insert(0, key)
        status.config(text="Key selected for this session. Click Test connection.")

    def test():
        candidate = GroqClient(entry.get().strip()) if entry.get().strip() else window.ai
        entry.delete(0, "end")
        window.checking = True
        window.link.config(text="Testing…", state="disabled")
        status.config(text="Testing the model…", fg=config.ACCENT)
        check.config(state="disabled")
        choose.config(state="disabled")
        entry.config(state="disabled")
        result = queue.Queue()

        def worker():
            try:
                probe(candidate)
            except AIError as error:
                result.put(str(error))
            except Exception:
                result.put("Connection test failed. Check the model and SDK.")
            else:
                result.put(None)

        def poll():
            if result.empty():
                window.root.after(120, poll)
                return
            error = result.get()
            window.checking = False
            window.link.config(state="normal", text="Connect Groq" if error else "Groq online",
                               fg=config.WARNING if error else config.SUCCESS)
            if not error:
                window.ai = candidate
            if dialog.winfo_exists():
                if not error:
                    dialog.destroy()
                    return
                status.config(text=error, fg=config.ERROR)
                for item in (check, choose, entry):
                    item.config(state="normal")

        threading.Thread(target=worker, daemon=True).start()
        window.root.after(120, poll)

    row = tk.Frame(dialog, bg=config.BG)
    row.pack(padx=20, pady=15)
    choose = text_button(row, "Select .env", select)
    choose.pack(side="left", padx=5)
    check = text_button(row, "Test connection", test, True)
    check.pack(side="left", padx=5)
    dialog.update_idletasks()
    x = window.root.winfo_x() + (window.root.winfo_width()-dialog.winfo_width())//2
    dialog.geometry(f"+{max(0, x)}+{max(0, window.root.winfo_y()+16)}")
    entry.focus_set()
