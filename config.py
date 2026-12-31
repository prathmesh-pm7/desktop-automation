"""All adjustable settings live here, so the UI code has no magic numbers."""
import json
import os
import sys
from pathlib import Path

BUNDLE_FOLDER = Path(__file__).resolve().parent
FROZEN = bool(getattr(sys, "frozen", False))
# Keep portable settings and optional history next to the executable, not
# inside the packaged runtime. The entire installation remains protected.
APP_FOLDER = Path(sys.executable).resolve().parent if FROZEN else BUNDLE_FOLDER
# Optional application-local SDK installation for source runs only.
_packages = APP_FOLDER / ".runtime-packages"
if not FROZEN and _packages.is_dir():
    sys.path.insert(0, str(_packages))

# Read .env without exporting secrets to subprocesses.
try:
    from dotenv import dotenv_values
    _dotenv = dotenv_values(APP_FOLDER / ".env", interpolate=False)
except ImportError:
    _dotenv = {}


def setting(name, default=""):
    return os.getenv(name) or _dotenv.get(name) or default


def _projects():
    path = APP_FOLDER / "settings.local.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not all(
                isinstance(k, str) and k.strip() and isinstance(v, str)
                for k, v in data.items()):
            raise ValueError("expected a mapping of project names to paths")
        return {k.strip().casefold(): os.path.expandvars(v) for k, v in data.items()}
    except (OSError, ValueError) as exc:
        raise ValueError("Check settings.local.json: expected valid project name/path pairs.") from exc

# AI settings (GROQ_MODEL in .env overrides the model)
MODEL = setting("GROQ_MODEL", "openai/gpt-oss-120b")
# Extra options that only the gpt-oss models understand
MODEL_OPTIONS = ({"reasoning_effort": "low", "include_reasoning": False}
                 if MODEL.startswith("openai/gpt-oss") else {})
TIMEOUT_SECONDS = 30
MAX_RETRIES = 2
MAX_REPLY_TOKENS = 1024
HISTORY_EXCHANGES = 5
MAX_ACTIONS = 5
APPROVAL_PAUSE_MS = 600

# Apps the assistant may open. Each has the places to look, in order.
APPS = {
    "notepad": [r"%SystemRoot%\System32\notepad.exe"],
    "calculator": [r"%SystemRoot%\System32\calc.exe"],
    "paint": [r"%SystemRoot%\System32\mspaint.exe",
              r"%LOCALAPPDATA%\Microsoft\WindowsApps\mspaint.exe"],
    "file explorer": [r"%SystemRoot%\explorer.exe"],
    "vs code": [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
                r"%ProgramFiles%\Microsoft VS Code\Code.exe"],
}

# Project folders that can be opened in VS Code.
PROJECTS = _projects()

# Paths must be explicitly opted in; no machine-specific defaults.
ROOT = setting("ASSISTANT_ROOT")
APPROVED_FOLDERS = [os.path.expandvars(ROOT)] if ROOT else []
# Only these file types may be opened: documents and media, no programs.
OPENABLE = {".txt", ".md", ".pdf", ".docx", ".xlsx", ".pptx", ".csv", ".png",
            ".jpg", ".jpeg", ".gif", ".mp3", ".mp4", ".wav"}
SKIP_FOLDERS = {".git", "node_modules", "venv", ".venv", "__pycache__"}
MAX_RESULTS = 50

# Global shortcut (Windows codes). Ctrl+Alt+J by default.
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
HOTKEY_MODIFIERS = MOD_CONTROL | MOD_ALT
HOTKEY_KEY = ord("J")
HOTKEY_LABEL = "Ctrl+Alt+J"
POLL_MS = 100      # active replies, actions and expanded hotkey checks
HOTKEY_IDLE_POLL_MS = 250  # collapsed launcher responsiveness without 10 idle checks/sec

# Sizes in pixels
BUTTON_SIZE = 56                 # the floating launcher
CHAT_WIDTH, CHAT_HEIGHT = 550, 560
MIN_WIDTH, MIN_HEIGHT = 380, 500
MAX_WIDTH = 640
SCREEN_MARGIN = 20
TASKBAR_SPACE = 60

# Colours (Cloud / Slate). Pearl glass with restrained ultramarine.
BG = "#f2f5f8"          # pearl window
SURFACE = "#e5ebf2"     # input, cards, your messages
HOVER = "#d9e2ed"
BORDER = "#a5b3c8"
TEXT = "#24334a"
MUTED = "#30445e"
ACCENT = "#2e4d97"
ACCENT_HOVER = "#24417e"
ACCENT_TEXT = "#ffffff"
SUCCESS = "#195637"
WARNING = "#63400f"
ERROR = "#852838"
CODE_SURFACE = "#e0e7ef"
SELECTION = "#c9d8ee"

# Fonts
FONT = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_BOLD = ("Segoe UI Semibold", 10)
FONT_TITLE = ("Segoe UI Semibold", 14)
FONT_CODE = ("Consolas", 9)

REDUCED_MOTION = setting("ASSISTANT_REDUCED_MOTION") == "1"
SAVE_HISTORY = setting("ASSISTANT_HISTORY") == "1"
