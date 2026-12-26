"""The floating launcher and the assistant window it expands into."""
import queue
import subprocess
import sys
import threading
import tkinter as tk

import config
from ai.action_parser import PlanError, response_format
from ai.groq_client import AIError, GroqClient
from ai.prompt_manager import Conversation
from ai.offline import offline_plan
from automation import files
from core.assistant import Plan
from ui import icons
from ui.chat_view import ChatView
from ui.command_input import CommandInput
from ui.widgets import IconButton, text_button

ACTIVITY = {"find_files": "Searching files\u2026", "open_app": "Opening {app}\u2026",
            "open_project": "Opening {project}\u2026",
            "open_website": "Opening website\u2026", "open_path": "Opening\u2026",
            "create_folder": "Creating folder\u2026", "copy_file": "Copying\u2026",
            "move_item": "Moving\u2026", "rename_item": "Renaming\u2026"}
STATUS = {"ready": config.SUCCESS, "busy": config.ACCENT,
          "wait": config.WARNING, "error": config.ERROR}


class AssistantWindow:
    def __init__(self, root):
        self.root = root
        self.expanded = False
        self.hidden = False
        self.on_top = True
        self.ai = GroqClient()
        self.conversation = Conversation()
        self.replies = queue.Queue()  # filled by the background thread
        self.current = None           # (message, raw reply, plan)
        self.steps = queue.Queue()    # finished background action steps
        self.busy = False             # True while an action is running
        self.size = (config.CHAT_WIDTH, config.CHAT_HEIGHT)
        self.kind, self.hovering, self._status_timer = "ready", False, None

        root.title("Desktop Assistant")
        root.overrideredirect(True)          # no Windows title bar
        root.attributes("-topmost", True)    # stay above other windows
        root.configure(bg=icons.KEY_COLOUR)
        try:  # Windows only: makes the corners around the launcher invisible
            root.attributes("-transparentcolor", icons.KEY_COLOUR)
        except tk.TclError:
            pass

        self._build_launcher()
        self._build_panel()
        self.set_status("Ready", "ready")

        # Start as a launcher near the bottom-right corner.
        size = config.BUTTON_SIZE
        x = root.winfo_screenwidth() - size - config.SCREEN_MARGIN
        y = root.winfo_screenheight() - size - config.TASKBAR_SPACE
        self.button.pack(fill="both", expand=True)
        self._place(size, size, x, y)

    # --- building ---------------------------------------------------------
    def _build_launcher(self):
        self.button = tk.Label(self.root, bg=icons.KEY_COLOUR, bd=0,
                               padx=0, pady=0, cursor="hand2")
        self._make_draggable(self.button, on_click=self.expand)
        self.button.bind("<Enter>", lambda e: self._paint_launcher("hover", True))
        self.button.bind("<Leave>", lambda e: self._paint_launcher("rest", False))
        self.button.bind("<ButtonPress-1>",
                         lambda e: self._paint_launcher("press", True), add="+")

    def _paint_launcher(self, state=None, hovering=None):
        if hovering is not None:
            self.hovering = hovering
        state = state or ("hover" if self.hovering else "rest")
        dot = None if self.kind == "ready" else STATUS[self.kind]
        self.button.config(image=icons.launcher(config.BUTTON_SIZE, state, dot))

    def _build_panel(self):
        self.panel = tk.Frame(self.root, bg=config.BG, highlightthickness=1,
                              highlightbackground=config.BORDER,
                              highlightcolor=config.BORDER)
        self._build_header()
        self.input = CommandInput(self.panel, self.handle_message)
        self.input.pack(side="bottom", fill="x")

        # Progress row: what is happening now, and a Stop button.
        self.progress = tk.Frame(self.panel, bg=config.BG)
        self.activity = tk.Label(self.progress, bg=config.BG, fg=config.ACCENT,
                                 font=config.FONT_SMALL, anchor="w")
        self.activity.pack(side="left", fill="x", expand=True, padx=16)
        self.stop_button = text_button(self.progress, "Stop", self.stop)

        self._build_approval_card()
        self.body = tk.Frame(self.panel, bg=config.BG)
        self.body.pack(side="top", fill="both", expand=True)
        self.chat = ChatView(self.body)
        self.chat.pack(fill="both", expand=True)
        self._build_settings()
        self._build_grip()

    def _build_header(self):
        header = tk.Frame(self.panel, bg=config.BG)
        header.pack(side="top", fill="x")
        logo = tk.Label(header, bg=config.BG, bd=0,
                        image=icons.icon("mark", 26, config.ACCENT, config.BG))
        logo.pack(side="left", padx=(14, 8), pady=12)

        for name, command in (("close", self.quit), ("collapse", self.collapse),
                              ("settings", self.toggle_settings),
                              ("new", self.new_conversation)):
            button = IconButton(header, name, command)
            button.pack(side="right", padx=(0, 8 if name == "close" else 2))
            if name == "new":
                self.new_button = button

        names = tk.Frame(header, bg=config.BG)
        names.pack(side="left", fill="x", expand=True)
        title = tk.Label(names, text="Assistant", bg=config.BG, fg=config.TEXT,
                         font=config.FONT_BOLD, anchor="w", pady=0)
        title.pack(fill="x")
        self.status = tk.Label(names, bg=config.BG, fg=config.MUTED, pady=0,
                               font=config.FONT_SMALL, anchor="w")
        self.status.pack(fill="x")
        for widget in (header, logo, names, title, self.status):
            self._make_draggable(widget)
        tk.Frame(self.panel, bg=config.BORDER, height=1).pack(side="top", fill="x")

    def _build_approval_card(self):
        """Question with Run and Cancel buttons; packed only when needed."""
        self.approval = tk.Frame(self.panel, bg=config.SURFACE,
                                 highlightthickness=1,
                                 highlightbackground=config.BORDER)
        # The buttons are placed first, so long paths can't push them away.
        row = tk.Frame(self.approval, bg=config.SURFACE)
        row.pack(side="bottom", fill="x", padx=12, pady=(4, 10))
        self.run_button = text_button(row, "Run", lambda: self.answer(True),
                                      primary=True)
        self.run_button.pack(side="right")
        text_button(row, "Cancel", lambda: self.answer(False)).pack(
            side="right", padx=8)
        tk.Label(self.approval, text="APPROVAL NEEDED", bg=config.SURFACE,
                 fg=config.WARNING, font=("Segoe UI Semibold", 8),
                 anchor="w").pack(fill="x", padx=12, pady=(10, 0))
        self.question = tk.Label(
            self.approval, bg=config.SURFACE, fg=config.TEXT, font=config.FONT,
            anchor="w", justify="left", wraplength=config.CHAT_WIDTH - 56)
        self.question.pack(fill="x", padx=12, pady=(2, 0))

    def _build_settings(self):
        self.settings = tk.Frame(self.body, bg=config.BG)
        tk.Label(self.settings, text="Settings", bg=config.BG, fg=config.TEXT,
                 font=config.FONT_TITLE, anchor="w").pack(fill="x", padx=18,
                                                          pady=(14, 8))
        for label, value in (("Show or hide", config.HOTKEY_LABEL),
                             ("Model", config.MODEL),
                             ("File folders", "\n".join(config.APPROVED_FOLDERS) or "Not configured")):
            tk.Label(self.settings, text=label, bg=config.BG, fg=config.MUTED,
                     font=config.FONT_SMALL, anchor="w").pack(fill="x", padx=18)
            tk.Label(self.settings, text=value, bg=config.BG, fg=config.TEXT,
                     font=config.FONT, anchor="w", justify="left",
                     wraplength=config.CHAT_WIDTH - 40).pack(
                         fill="x", padx=18, pady=(0, 10))
        row = tk.Frame(self.settings, bg=config.BG)
        row.pack(fill="x", padx=18, pady=6)
        self.top_button = text_button(row, "Always on top: On", self.toggle_on_top)
        self.top_button.pack(side="left")
        text_button(row, "Edit config.py", self.edit_config).pack(side="left", padx=8)
        tk.Label(self.settings, text="Restart the assistant after editing.",
                 bg=config.BG, fg=config.MUTED, font=config.FONT_SMALL,
                 anchor="w").pack(fill="x", padx=18)

    def _build_grip(self):
        grip = tk.Canvas(self.panel, width=10, height=10, bg=config.BG,
                         highlightthickness=0, cursor="bottom_right_corner")
        for offset in (2, 6):
            grip.create_line(offset, 10, 10, offset, fill=config.MUTED)
        grip.place(relx=1.0, rely=1.0, anchor="se")
        start = {}

        def press(event):
            start.update(x=event.x_root, y=event.y_root,
                         width=self.size[0], height=self.size[1])

        def drag(event):
            width = max(config.MIN_WIDTH, min(
                config.MAX_WIDTH, start["width"] + event.x_root - start["x"]))
            height = max(config.MIN_HEIGHT, min(
                self.root.winfo_screenheight(),
                start["height"] + event.y_root - start["y"]))
            self.size = (width, height)
            self.root.geometry(f"{width}x{height}")
            self.question.config(wraplength=width - 56)

        grip.bind("<ButtonPress-1>", press)
        grip.bind("<B1-Motion>", drag)

    # --- header controls --------------------------------------------------
    def new_conversation(self):
        if not self.input.enabled:
            return  # wait until the current request has finished
        self.conversation = Conversation()
        self.chat.clear()
        self.set_status("Ready", "ready")
        self.input.focus()

    def toggle_settings(self):
        if self.settings.winfo_ismapped():
            self.settings.place_forget()
        else:
            self.settings.place(x=0, y=0, relwidth=1, relheight=1)

    def toggle_on_top(self):
        self.on_top = not self.on_top
        self.root.attributes("-topmost", self.on_top)
        self.top_button.config(text=f"Always on top: {'On' if self.on_top else 'Off'}")

    def edit_config(self):
        if sys.platform == "win32":
            subprocess.Popen(["notepad.exe", str(config.APP_FOLDER / "config.py")])

    # --- status -----------------------------------------------------------
    def set_status(self, text, kind, revert=False):
        if self._status_timer:
            self.root.after_cancel(self._status_timer)
            self._status_timer = None
        self.kind = kind
        self.status.config(text="\u25cf  " + text, fg=STATUS[kind]
                           if kind != "ready" else config.MUTED)
        self._paint_launcher()
        if revert:
            self._status_timer = self.root.after(
                3000, lambda: self.set_status("Ready", "ready"))

    def _show_activity(self, text):
        self.activity.config(text=text)
        self.progress.pack(side="bottom", fill="x", pady=2, before=self.body)

    # --- messages ---------------------------------------------------------
    def handle_message(self, message):
        if self.settings.winfo_ismapped():
            self.toggle_settings()
        self.chat.add_message("You", message)
        self.input.set_enabled(False)
        self.new_button.set_enabled(False)
        self.set_status("Understanding request\u2026", "busy")
        self._show_activity("Thinking\u2026")
        self.stop_button.pack_forget()  # only actions can be stopped
        messages = self.conversation.build_messages(message)
        threading.Thread(target=self._ask_ai, args=(message, messages),
                         daemon=True).start()
        self.root.after(config.POLL_MS, self._check_reply)

    def _ask_ai(self, message, messages):
        """Runs in the background thread, so it must not touch Tkinter."""
        try:
            raw = offline_plan(message)
            if raw is None:
                raw = self.ai.ask(messages, response_format())
            self.replies.put((message, raw, None))
        except AIError as error:
            self.replies.put((message, None, str(error)))

    def _check_reply(self):
        """Runs on the main thread until the answer has arrived."""
        if self.replies.empty():
            self.root.after(config.POLL_MS, self._check_reply)
            return
        message, raw, error = self.replies.get()
        self.progress.pack_forget()
        if error:
            self._finish(error)
            return
        try:
            plan = Plan(raw)
        except PlanError as problem:
            self._finish(f"I blocked that plan: {problem}.")
            return
        if plan.reply:
            self.chat.add_message("Assistant", plan.reply)
        self.current = (message, raw, plan)
        self.shown = 0
        files.cancel.clear()
        self._work(plan.advance, self._activity_text(plan, "Planning actions\u2026"))

    # --- actions ----------------------------------------------------------
    @staticmethod
    def _activity_text(plan, fallback):
        if not plan.pending:
            return fallback
        name, arguments = plan.pending[0]
        return ACTIVITY.get(name, fallback).format(**arguments)

    def _work(self, step, label):
        """Run a plan step in the background, so the window never freezes."""
        def run():
            try:
                self.steps.put((step(), None))
            except Exception as error:
                self.steps.put((None, f"Something went wrong: {error}"))

        self.busy = True
        self.set_status(label, "busy")
        self._show_activity(label)
        self.stop_button.pack(side="right", padx=12)
        threading.Thread(target=run, daemon=True).start()
        self.root.after(config.POLL_MS, self._check_step)

    def _check_step(self):
        if self.steps.empty():
            self.root.after(config.POLL_MS, self._check_step)
            return
        question, error = self.steps.get()
        message, raw, plan = self.current
        self.busy = False
        self.progress.pack_forget()
        for result in plan.results[self.shown:]:
            self.chat.add_result(result)
        self.shown = len(plan.results)
        if question and not plan.stopped:
            self.question.config(text=question)
            # Short pause, so a double-click can't also approve the next one.
            self.run_button.config(state="disabled")
            self.root.after(config.APPROVAL_PAUSE_MS,
                            lambda: self.run_button.config(state="normal"))
            self.approval.pack(side="bottom", fill="x", padx=12, pady=(4, 6),
                               before=self.body)
            self.set_status("Waiting for approval", "wait")
            return
        self.conversation.remember(message, raw, plan.summaries)
        self.current = None
        failed = any(" failed: " in r.split("\n", 1)[0] for r in plan.results)
        done = bool(plan.results) and not all(
            r.startswith("Cancelled") for r in plan.results)
        self._finish(error, failed=failed or bool(error), done=done)

    def answer(self, approved):
        if not self.current or self.busy:
            return
        self.approval.pack_forget()  # hide first, so it can't be clicked twice
        plan = self.current[2]

        def step():
            plan.answer(approved)
            return plan.advance()

        label = (self._activity_text(plan, "Working\u2026") if approved
                 else "Cancelling\u2026")
        self._work(step, label)

    def stop(self):
        """Stop the running action and drop the rest of the plan."""
        if self.current:
            self.current[2].stopped = True
            files.cancel.set()

    def _finish(self, notice=None, failed=None, done=False):
        if notice:
            self.chat.add_notice(notice)
        if failed is None:
            failed = bool(notice)
        if failed:
            self.set_status("Action failed", "error", revert=True)
        elif done:
            self.set_status("Task completed", "ready", revert=True)
        else:
            self.set_status("Ready", "ready")
        self.input.set_enabled(True)
        self.new_button.set_enabled(True)

    def show_notice(self, message):
        self.chat.add_notice(message)
        self.expand()

    # --- window states ----------------------------------------------------
    def expand(self):
        if self.expanded:
            return
        width, height = self.size
        # Grow up and to the left from the launcher's bottom-right corner.
        x = self.root.winfo_x() + config.BUTTON_SIZE - width
        y = self.root.winfo_y() + config.BUTTON_SIZE - height
        self.button.pack_forget()
        self.panel.pack(fill="both", expand=True)
        self._place(width, height, x, y)
        self.expanded = True
        self._fade_in()
        self.input.focus()

    def collapse(self):
        if not self.expanded:
            return
        x = self.root.winfo_x() + self.size[0] - config.BUTTON_SIZE
        y = self.root.winfo_y() + self.size[1] - config.BUTTON_SIZE
        self.panel.pack_forget()
        self._paint_launcher("rest", False)
        self.button.pack(fill="both", expand=True)
        self._place(config.BUTTON_SIZE, config.BUTTON_SIZE, x, y)
        self.expanded = False
        self._fade_in()

    def _fade_in(self, level=0.4):
        """A few quick steps, then nothing keeps running."""
        self.root.attributes("-alpha", min(level, 1.0))
        if level < 1.0:
            self.root.after(20, self._fade_in, level + 0.2)

    def toggle_visibility(self):
        if self.hidden:
            self.root.deiconify()
            self.root.attributes("-topmost", self.on_top)
            if self.expanded:
                self.input.focus()
        else:
            self.root.withdraw()
        self.hidden = not self.hidden

    def quit(self):
        # Let an active mutation finish or cancel cleanly before closing.
        if self.busy:
            self.stop()
            self.root.after(config.POLL_MS, self.quit)
            return
        self.root.destroy()

    # --- helpers ----------------------------------------------------------
    def _place(self, width, height, x, y):
        """Set size and position, keeping the window on the main screen."""
        x = max(0, min(x, self.root.winfo_screenwidth() - width))
        y = max(0, min(y, self.root.winfo_screenheight() - height))
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.update_idletasks()

    def _make_draggable(self, widget, on_click=None):
        start = {}

        def press(event):
            start.update(mouse_x=event.x_root, mouse_y=event.y_root,
                         x=self.root.winfo_x(), y=self.root.winfo_y(),
                         moved=False)

        def drag(event):
            dx = event.x_root - start["mouse_x"]
            dy = event.y_root - start["mouse_y"]
            # Ignore tiny movements so a shaky click still counts as a click.
            if abs(dx) + abs(dy) > 4:
                start["moved"] = True
            if start["moved"]:
                self.root.geometry(f"+{start['x'] + dx}+{start['y'] + dy}")

        def release(event):
            if on_click and not start.get("moved"):
                on_click()

        widget.bind("<ButtonPress-1>", press)
        widget.bind("<B1-Motion>", drag)
        widget.bind("<ButtonRelease-1>", release)
