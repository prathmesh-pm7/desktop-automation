"""The floating launcher and the assistant window it expands into."""
import queue
import sys
import threading
import tkinter as tk

import config
from ai.action_parser import PlanError, response_format
from ai.groq_client import AIError, GroqClient
from ai.prompt_manager import Conversation
from ai.offline import offline_plan
from automation import files, applications
from core.assistant import Plan
from core.history import read_saved_excerpt, saved_excerpt
from core.recent import RecentCommands
from ui import dock, icons, connection, legal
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

# Local, deterministic commands only. Selecting a shortcut never executes it.
SHORTCUTS = (
    ("Calculator", "open calculator"), ("Notepad", "open notepad"),
    ("File Explorer", "open file explorer"), ("VS Code", "open vs code"),
    ("Time & date", "time"), ("System info", "system info"),
    ("Find PDFs", "find *.pdf"), ("Help", "help"),
)
RECENT_SHORTCUTS = dict((command, label) for label, command in SHORTCUTS
                        if command not in {"find *.pdf", "help"})
SHORTCUT_HINT = "Choose a local command, edit it if needed, then press Enter. Launches still need approval."


class AssistantWindow:
    def __init__(self, root):
        self.root = root
        self.expanded = False
        self.on_top = True
        self.ai = GroqClient()
        self.replies = queue.Queue()  # filled by the background thread
        self.current = None           # (message, raw reply, plan)
        self.recent = RecentCommands(RECENT_SHORTCUTS)
        self.request_cloud = False
        self.steps = queue.Queue()    # finished background action steps
        self.busy = False             # True while an action is running
        self.size = (config.CHAT_WIDTH, 490)
        self.kind, self.hovering, self._status_timer = "ready", False, None

        root.title("Iris")
        root.overrideredirect(True)          # no Windows title bar
        root.attributes("-topmost", True)    # stay above other windows
        self.key = icons.KEY_COLOUR
        root.configure(bg=self.key)
        try:  # Windows only: makes the corners around the launcher invisible
            root.attributes("-transparentcolor", icons.KEY_COLOUR)
        except tk.TclError:
            self.key = config.BG
            root.configure(bg=self.key)
        self.opacity = None
        self.scale = max(1, min(2, root.winfo_fpixels("1i") / 96))
        self.size = tuple(int(n * self.scale) for n in self.size)
        self.width, self.height = int(132*self.scale), int(42*self.scale)
        self.button = dock.Waveform(root, bg=self.key, highlightthickness=0,
                                 cursor="hand2", takefocus=True)
        self.button.bind("<Button-1>", lambda e: self.expand())
        self.button.bind("<Return>", lambda e: self.expand())
        self.button.bind("<space>", lambda e: self.expand())
        self.button.bind("<Enter>", lambda e: self._paint_launcher(True))
        self.button.bind("<Leave>", lambda e: self._paint_launcher())
        root.bind("<Escape>", lambda e: self.collapse())
        root.bind("<Control-q>", lambda e: self.quit())
        self.animation = None
        self._build_panel()
        self.set_status("Ready", "ready")
        self.collapse()
        self.history = config.APP_FOLDER / "logs" / "chat.txt"
        if config.SAVE_HISTORY:
            try:
                previous = read_saved_excerpt(self.history)
                self.chat.add_notice(previous)
            except FileNotFoundError:
                pass
            except (OSError, UnicodeError):
                self.chat.add_notice("Could not load local history.")

    def _paint_launcher(self, hover=False):
        if self.expanded:
            return
        colour = config.ACCENT if self.kind == "ready" else STATUS[self.kind]
        self.button.draw(self.width, self.height, config.ACCENT if hover else colour)
        if hover and not self.expanded:
            self.button.shimmer()

    def _build_panel(self):
        self.sheet = dock.Glass(self.root, bg=self.key, highlightthickness=0)
        self.sheet.bind("<Configure>", lambda e: self.sheet.surface(e.width, e.height, False))
        self.panel = tk.Frame(self.sheet, bg=config.BG)
        self.panel.pack(fill="both", expand=True, padx=12, pady=12)
        self.bar = dock.Glass(self.root, bg=self.key, highlightthickness=0)
        self.bar.bind("<Configure>", lambda e: self.bar.draw(
            e.width, e.height, config.ACCENT, bar=True))
        row = tk.Frame(self.bar, bg=config.BG)
        row.pack(fill="x", padx=23, pady=11)
        for label, command in (("Hide", self.collapse), ("Chat", self.toggle_chat),
                               ("Tools", self.toggle_shortcuts)):
            button = text_button(row, label, command)
            button.config(padx=7, font=config.FONT_SMALL, bg=config.BG, fg=config.MUTED)
            button.bind("<Leave>", lambda e: e.widget.config(bg=config.BG))
            button.pack(side="right", padx=2)
            if label == "Tools":
                self.tools_button = button
                button.bind("<Return>", lambda e: self.toggle_shortcuts())
        self.input_orb = orb = dock.emblem(row, 34)
        orb.pack(side="left", padx=(0, 6))
        orb.configure(cursor="hand2")
        orb.bind("<Button-1>", lambda e: self.toggle_chat())
        self.input = CommandInput(row, self.handle_message)
        self.input.pack(fill="x", expand=True)
        self.input.bind("<Configure>", lambda e: self.resize_bar())
        self.input.entry.bind("<Configure>", lambda e: self.resize_bar(), add="+")
        # Override the Text widget's own Ctrl+K deletion binding.
        self.input.entry.bind("<Control-k>", lambda e: self.toggle_shortcuts())
        self.root.bind("<Control-k>", lambda e: self.toggle_shortcuts())
        self.bar.pack(side="bottom", fill="x")
        self._build_header()
        tk.Frame(self.panel, bg=config.BORDER, height=1).pack(side="top", fill="x", padx=12, pady=(0, 6))

        # Progress row: what is happening now, and a Stop button.
        self.progress = tk.Frame(self.panel, bg=config.BG)
        self.activity = tk.Label(self.progress, bg=config.BG, fg=config.ACCENT,
                                 font=config.FONT_SMALL, anchor="w")
        self.activity.pack(side="left", fill="x", expand=True, padx=16)
        self.stop_button = text_button(self.progress, "Stop", self.stop)

        self.cloud = tk.Frame(self.panel, bg=config.SURFACE)
        self.prompt = None
        self.ask_button = text_button(self.cloud, "Ask Groq", lambda: self.choose_cloud(True), True)
        self.ask_button.pack(side="right", padx=8, pady=10)
        text_button(self.cloud, "Cancel", lambda: self.choose_cloud(False)).pack(side="right")
        tk.Label(self.cloud, text="Send this message to Groq? (18+ only)", bg=config.SURFACE,
                 fg=config.TEXT, font=config.FONT, wraplength=190).pack(side="left", padx=10)
        self._build_approval_card()
        self.body = tk.Frame(self.panel, bg=config.BG)
        self.body.pack(side="top", fill="both", expand=True)
        self.chat = ChatView(self.body)
        self.chat.pack(fill="both", expand=True)
        self.quick = tk.Frame(self.body, bg=config.BG)
        for label, command in (("Time", "time"), ("System info", "system info"), ("Help", "help")):
            text_button(self.quick, label, lambda c=command: self.handle_message(c)).pack(
                side="left", padx=4)
        self.quick.pack(side="bottom", pady=14, before=self.chat)
        self._build_settings()
        self._build_shortcuts()
        self._build_grip()

    def _build_header(self):
        header = tk.Frame(self.panel, bg=config.BG)
        header.pack(side="top", fill="x")
        logo = dock.emblem(header, 32)
        logo.pack(side="left", padx=(14, 8), pady=12)

        text_button(header, "Exit", self.quit).pack(side="right", padx=10)
        for name, command in (("collapse", self.collapse),
                              ("settings", self.toggle_settings),
                              ("new", self.new_conversation)):
            button = IconButton(header, name, command)
            button.pack(side="right", padx=(0, 8 if name == "close" else 2))
            if name == "new":
                self.new_button = button

        self.link = text_button(header, "Connect Groq", lambda: connection.connect(self))
        self.link.config(font=config.FONT_SMALL, fg=config.ACCENT, padx=9)
        self.link.pack(side="right", padx=7)
        names = tk.Frame(header, bg=config.BG)
        names.pack(side="left", fill="x", expand=True)
        title = tk.Label(names, text="Iris", bg=config.BG, fg=config.TEXT,
                         font=config.FONT_TITLE, anchor="w", pady=0)
        title.pack(fill="x")
        self.status = tk.Label(names, bg=config.BG, fg=config.MUTED, pady=0,
                               font=config.FONT_SMALL, anchor="w")
        self.status.pack(fill="x")
        for widget in (header, logo, names, title, self.status):
            self._make_draggable(widget)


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
        self.question = tk.Text(self.approval, bg=config.SURFACE, fg=config.TEXT,
                                font=config.FONT, height=5, width=1, wrap="word",
                                relief="flat", takefocus=True)
        scroll = tk.Scrollbar(self.approval, command=self.question.yview)
        scroll.pack(side="right", fill="y")
        self.question.configure(yscrollcommand=scroll.set)
        self.question.pack(fill="both", expand=True, padx=12)

    def _build_settings(self):
        self.settings = tk.Frame(self.body, bg=config.BG)
        heading = tk.Frame(self.settings, bg=config.BG)
        heading.pack(fill="x", padx=18, pady=(14, 8))
        tk.Label(heading, text="Settings", bg=config.BG, fg=config.TEXT,
                 font=config.FONT_TITLE, anchor="w").pack(side="left")
        self.legal_button = text_button(heading, "Privacy & terms", self.show_legal)
        self.legal_button.pack(side="right")
        for label, value in (("Show or hide", config.HOTKEY_LABEL),
                             ("Model", config.MODEL),
                             ("Account security", "Local Windows user · no network administration"),
                             ("File folders", "\n".join(config.APPROVED_FOLDERS) or "Not configured")):
            tk.Label(self.settings, text=label, bg=config.BG, fg=config.MUTED,
                     font=config.FONT_SMALL, anchor="w").pack(fill="x", padx=18)
            tk.Label(self.settings, text=value, bg=config.BG, fg=config.TEXT,
                     font=config.FONT, anchor="w", justify="left",
                     wraplength=config.CHAT_WIDTH - 40).pack(
                         fill="x", padx=18, pady=(0, 10))
        row = tk.Frame(self.settings, bg=config.BG)
        row.pack(fill="x", padx=18, pady=6)
        text_button(row, "Clear history", self.new_conversation).pack(side="right")
        self.top_button = text_button(row, "Always on top: On", self.toggle_on_top)
        self.top_button.pack(side="left")
        if not config.FROZEN:
            text_button(row, "Edit config.py", self.edit_config).pack(side="left", padx=8)
        tk.Label(self.settings, text=("Portable settings: edit .env and settings.local.json next to Iris.exe; restart."
                                      if config.FROZEN else "Restart the assistant after editing."),
                 bg=config.BG, fg=config.MUTED, font=config.FONT_SMALL,
                 anchor="w", justify="left", wraplength=config.MIN_WIDTH - 42).pack(fill="x", padx=18)

    def _build_shortcuts(self):
        self.shortcuts = tk.Frame(self.body, bg=config.BG)
        heading = tk.Frame(self.shortcuts, bg=config.BG)
        heading.pack(fill="x", padx=18, pady=(12, 4))
        tk.Label(heading, text="Local tools", bg=config.BG, fg=config.TEXT,
                 font=config.FONT_TITLE, anchor="w").pack(side="left")
        self.tools_close = text_button(heading, "Back", self.toggle_shortcuts)
        self.tools_close.pack(side="right")
        self.shortcuts_notice = tk.Label(self.shortcuts, text=SHORTCUT_HINT,
                                         bg=config.BG, fg=config.MUTED,
                                         font=config.FONT_SMALL, anchor="w",
                                         justify="left", wraplength=280)
        self.shortcuts_notice.pack(fill="x", padx=18, pady=(0, 8))
        self.recent_row = tk.Frame(self.shortcuts, bg=config.BG)
        self.recent_row.pack(fill="x", padx=18, pady=(0, 6))
        self.recent_title = tk.Label(self.recent_row, text="Recently completed · this session",
                                    bg=config.BG, fg=config.MUTED, font=config.FONT_SMALL,
                                    anchor="w")
        self.recent_title.pack(fill="x")
        self.recent_buttons = tk.Frame(self.recent_row, bg=config.BG)
        self.recent_buttons.pack(fill="x", pady=(3, 0))
        grid = tk.Frame(self.shortcuts, bg=config.BG)
        grid.pack(fill="x", padx=14)
        grid.columnconfigure(0, weight=1, uniform="tools")
        grid.columnconfigure(1, weight=1, uniform="tools")
        self.shortcut_buttons = {}
        for index, (label, command) in enumerate(SHORTCUTS):
            button = text_button(grid, label, lambda c=command: self.choose_shortcut(c))
            button.config(anchor="w", pady=5, padx=10)
            button.grid(row=index//2, column=index%2, sticky="ew", padx=4, pady=3)
            # If no folder has been opted in, never advertise a working search.
            if command == "find *.pdf" and not config.APPROVED_FOLDERS:
                button.config(state="disabled", cursor="arrow")
            self.shortcut_buttons[command] = button
        if not config.APPROVED_FOLDERS:
            tk.Label(self.shortcuts, text="File search needs an approved folder in local settings.",
                     bg=config.BG, fg=config.MUTED, font=config.FONT_SMALL,
                     wraplength=280, justify="left", anchor="w").pack(
                         fill="x", padx=18, pady=6)

    def _refresh_recents(self):
        for child in self.recent_buttons.winfo_children():
            child.destroy()
        for column in range(3):
            self.recent_buttons.columnconfigure(column, weight=1, uniform="recent")
        if not self.recent.commands:
            tk.Label(self.recent_buttons, text="Completed local commands appear here.",
                     bg=config.BG, fg=config.MUTED, font=config.FONT_SMALL,
                     anchor="w").grid(row=0, column=0, columnspan=3, sticky="ew")
            return
        for column, command in enumerate(self.recent.commands):
            button = text_button(self.recent_buttons, RECENT_SHORTCUTS[command],
                                 lambda c=command: self.choose_shortcut(c))
            button.config(font=config.FONT_SMALL, padx=4, pady=4)
            button.grid(row=0, column=column, sticky="ew", padx=(0, 4))

    def toggle_shortcuts(self):
        if not self.expanded or not self.input.enabled or self.animation is not None:
            return "break"
        if self.shortcuts.winfo_ismapped():
            self.shortcuts.place_forget()
            self.input.focus()
        else:
            self.show_chat()
            self.settings.place_forget()
            self.shortcuts_notice.config(text=SHORTCUT_HINT)
            self._refresh_recents()
            self.shortcuts.place(x=0, y=0, relwidth=1, relheight=1)
            self.shortcuts.lift()
            self.tools_close.focus_set()
        return "break"

    def choose_shortcut(self, command):
        if self.input.prefill(command):
            self.shortcuts.place_forget()
            self.input.focus()
        else:
            self.shortcuts_notice.config(text="Your draft is still here. Clear or submit it before choosing another command.")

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
            self.layout(width, height)

        grip.bind("<ButtonPress-1>", press)
        grip.bind("<B1-Motion>", drag)

    # --- header controls --------------------------------------------------
    def new_conversation(self):
        if not self.input.enabled:
            return  # wait until the current request has finished
        self.chat.clear()
        self.recent.clear()
        self.quick.pack(side="bottom", pady=14, before=self.chat)
        try:
            self.history.unlink(missing_ok=True)
        except OSError:
            self.chat.add_notice("Could not remove local history.")
        self.set_status("Ready", "ready")
        self.settings.place_forget()
        self.shortcuts.place_forget()
        self.input.focus()

    def toggle_settings(self):
        self.shortcuts.place_forget()
        if self.settings.winfo_ismapped():
            self.settings.place_forget()
        else:
            self.settings.place(x=0, y=0, relwidth=1, relheight=1)

    def show_legal(self):
        return legal.show(self.root)

    def toggle_on_top(self):
        self.on_top = not self.on_top
        self.root.attributes("-topmost", self.on_top)
        self.top_button.config(text=f"Always on top: {'On' if self.on_top else 'Off'}")

    def edit_config(self):
        if sys.platform == "win32":
            try:
                applications.edit_config()
            except OSError:
                self.chat.add_notice("Could not open the configured Notepad.")

    # --- status -----------------------------------------------------------
    def set_status(self, text, kind, revert=False):
        if self._status_timer:
            self.root.after_cancel(self._status_timer)
            self._status_timer = None
        if kind == "busy" and self.kind != "busy" and self.expanded:
            self.input_orb.shimmer()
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
        if not self.input.enabled:
            return
        self.quick.pack_forget()
        self.settings.place_forget()
        self.shortcuts.place_forget()
        if self.expanded:
            self.show_chat()
        self.chat.add_message("You", message)
        self.input.set_enabled(False)
        self.tools_button.config(state="disabled")
        self.new_button.set_enabled(False)
        if offline_plan(message) is None or message[:3].lower() == "ai:":
            self.prompt = message
            self.cloud.pack(side="bottom", fill="x", padx=12, pady=8, before=self.body)
            self.set_status("Local • Waiting for permission", "wait")
            return
        self.start_request(message, False)

    def choose_cloud(self, approved):
        if self.prompt is None:
            return
        message, self.prompt = self.prompt, None
        self.cloud.pack_forget()
        if approved:
            self.start_request(message, True)
        else:
            self._finish("Kept on this device.", failed=False)
        if self.expanded:
            self.input.focus()

    def start_request(self, message, cloud):
        self.request_cloud = cloud
        self.set_status("Asking Groq…" if cloud else "Working locally…", "busy")
        self._show_activity("Thinking\u2026")
        self.stop_button.pack(side="right", padx=12)
        self.replies = queue.Queue()
        threading.Thread(target=self._ask_ai, args=(message, self.replies, cloud),
                         daemon=True).start()
        self.root.after(config.POLL_MS, self._check_reply, self.replies)

    def _ask_ai(self, message, replies, cloud):
        try:
            if cloud:
                prompt = message[3:].strip() if message[:3].lower() == "ai:" else message
                if not prompt:
                    raise AIError("Enter a question first.")
                raw = self.ai.ask(Conversation().build_messages(prompt), response_format())
            else:
                raw = offline_plan(message)
            replies.put((message, raw, Plan(raw), None))
        except (AIError, PlanError) as error:
            replies.put((message, None, None, error))
        except Exception:
            replies.put((message, None, None, "Could not prepare this request."))

    def _check_reply(self, replies):
        """Runs on the main thread until the answer has arrived."""
        if replies is not self.replies:
            return
        if self.replies.empty():
            self.root.after(config.POLL_MS, self._check_reply, replies)
            return
        message, raw, plan, error = self.replies.get()
        self.progress.pack_forget()
        if error:
            if isinstance(error, AIError):
                self.link.config(text="Connect Groq", fg=config.WARNING)
            self._finish(str(error))
            return
        if raw and (message[:3].lower() == "ai:" or offline_plan(message) is None):
            self.link.config(text="Groq online", fg=config.SUCCESS)
        if plan.reply:
            self.chat.add_message("Assistant", plan.reply)
        self.current = (message, raw, plan)
        self.shown = 0
        files.cancel.clear()
        self._work(plan.advance, "Checking plan…")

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
            self.question.config(state="normal")
            self.question.delete("1.0", "end")
            self.question.insert("end", question)
            self.question.yview_moveto(0)
            self.question.config(state="disabled")
            # Short pause, so a double-click can't also approve the next one.
            self.run_button.config(state="disabled")
            self.root.after(config.APPROVAL_PAUSE_MS,
                            lambda: self.run_button.config(state="normal"))
            self.approval.pack(side="bottom", fill="x", padx=12, pady=(4, 6),
                               before=self.body)
            self.set_status("Waiting for approval", "wait")
            return
        if plan.stopped:
            self.chat.add_notice("Stopped. Completed steps remain in effect.")
        self.current = None
        failed = any(" failed: " in r.split("\n", 1)[0] for r in plan.results)
        done = bool(plan.results) and not all(
            r.startswith("Cancelled") for r in plan.results)
        self.recent.record(message, successful_local=(
            not self.request_cloud and not failed and not error and done and not plan.stopped
            and not any(r.startswith("Cancelled") for r in plan.results)))
        self._finish(error, failed=failed or bool(error), done=done and not plan.stopped)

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
        self._work(step, "Checking plan…" if plan.review else label)

    def stop(self):
        """Stop the running action and drop the rest of the plan."""
        if self.current:
            self.current[2].stopped = True
            files.cancel.set()
        elif not self.input.enabled:
            self.prompt = None
            self.cloud.pack_forget()
            self.replies = None
            self.progress.pack_forget()
            self._finish("Request cancelled. Any pending reply will be ignored.", failed=False)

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
        if config.SAVE_HISTORY:
            try:
                self.history.parent.mkdir(exist_ok=True)
                self.history.write_text(saved_excerpt(self.chat.text.get("1.0", "end-1c")),
                                        encoding="utf8")
            except OSError:
                self.chat.add_notice("Could not save local history.")
        self.input.set_enabled(True)
        self.tools_button.config(state="normal")
        self.new_button.set_enabled(True)

    def show_notice(self, message):
        self.chat.add_notice(message)
        self.set_status("Shortcut unavailable", "error")

    def layout(self, width, height):
        # Windows blends the entire window, including the type. Increase
        # contrast for longer reading and keep approval details legible.
        alpha = .91 if self.sheet.winfo_manager() else (.82 if self.expanded else .76)
        if self.opacity != alpha:
            try:
                self.root.attributes("-alpha", alpha)
            except tk.TclError:
                pass
            self.opacity = alpha
        left, top, right, bottom = dock.bounds(self.root)
        width = min(int(width), right-left-8)
        height = min(int(height), bottom-top-16)
        self._place(width, height, (left+right-width)//2, bottom-height-12)

    def resize_bar(self):
        if self.expanded and not self.sheet.winfo_manager() and self.animation is None:
            self.layout(self.size[0], max(64, self.bar.winfo_reqheight()))

    def expand(self):
        if self.expanded:
            return
        self.expanded = True
        self.button.stop_shimmer()
        self._frame(0 if dock.motion() else 13)

    def _frame(self, step):
        if step < 13:
            # A short vertical beat leads into the horizontal expansion.
            t = max(0, (step-3)/9)
            blend = t*t*(3-2*t)
            width = round(self.width + (self.size[0]-self.width)*blend)
            height = round(self.height + (max(64, self.bar.winfo_reqheight())-self.height)*blend)
            self.button.transition(width, height, step, blend)
            self.layout(width, height)
            self.animation = self.root.after(20, self._frame, step+1)
            return
        self.animation = None
        self.button.pack_forget()
        self.bar.pack(side="bottom", fill="x")
        if not self.input.enabled or self.kind == "error":
            self.show_chat()
        else:
            self.resize_bar()
        self.input.focus()

    def show_chat(self):
        self.sheet.pack(fill="both", expand=True, padx=3, pady=(0, 7))
        self.layout(*self.size)

    def toggle_chat(self):
        if self.sheet.winfo_manager():
            self.shortcuts.place_forget()
            self.sheet.pack_forget()
            self.resize_bar()
        else:
            self.show_chat()
        self.input.focus()

    def collapse(self):
        if self.animation:
            self.root.after_cancel(self.animation)
            self.animation = None
        self.expanded = False
        self.shortcuts.place_forget()
        self.sheet.pack_forget()
        self.bar.pack_forget()
        self._paint_launcher()
        self.button.pack(fill="both", expand=True)
        self.layout(self.width, self.height)

    def toggle_visibility(self):
        if self.expanded:
            self.collapse()
        else:
            self.expand()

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
