# Desktop Assistant

A lightweight, floating Windows desktop productivity assistant. Type commands in its compact Tkinter chat window; common commands run locally, and an optional Groq API connection interprets more natural-language requests. It proposes actions from a small allowlist, shows what it will do and waits for approval before launching apps, opening websites or changing files.

## Features (v0.1)

- Always-on-top, draggable launcher with an expandable chat, recent conversation context and a `Ctrl+Alt+Space` show/hide shortcut.
- Offline text commands: time, system information, help, allowlisted apps and HTTP/HTTPS websites.
- Optional Groq-powered conversation and structured multi-action plans. Network and filesystem work run in background threads.
- Launch Notepad, Calculator, Paint, File Explorer and VS Code, or open a locally configured project.
- Search for files, open documents/folders, create folders, and copy, move or rename individual files (empty folders can be moved or renamed too).
- Explicit Run/Cancel approval for launches and file changes, path validation, a Stop action for searches/copies, and no overwrite by design on Windows.

This is a local Windows application. It is not a web service and does not need to be hosted on Vercel. A hosted page could not access or safely automate the user's Windows desktop.

## Run on Windows

Requires Python 3.12+ with Tkinter (included in the standard Windows Python installer). Open PowerShell in the extracted project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

If the Python launcher is unavailable, substitute `python` for `py` when creating the virtual environment. The basic built-in commands work without Groq or the optional packages; use `python main.py` if Python/Tkinter are already installed.

### Optional AI and file settings

Copy `.env.example` to `.env` and edit it locally. Never commit this file. Add a Groq API key only if you want natural-language requests beyond the built-in commands; `GROQ_MODEL` selects the model your account supports.

To enable file actions, set `ASSISTANT_ROOT` to one existing absolute folder that you own. Choose a narrow folder intended for assistant use, not an entire drive, sensitive directories or the application installation. File actions are disabled until a root is configured.

To save optional projects, copy `settings.example.json` to `settings.local.json`, substitute your own project folder paths, and restart. You can then type e.g. `open project example project`. Local settings are ignored by Git.

### Try it

- `help` — view supported local commands
- `time` or `system info` — report real local information
- `open notepad` — asks before launching
- `open https://example.com` — asks before opening in your browser
- `open project example project` — asks before opening the configured folder
- With AI and file settings enabled: "find PDFs with report in the name", "create a folder called Notes", or "copy report.txt into Notes"

## Design

`ui/` renders the launcher and chat. `ai/` builds requests and parses structured responses, with `ai/offline.py` handling the built-in commands locally. `core/` validates the action registry, controls approval and dispatch, and `automation/` runs the narrowly scoped Windows operations.

### Privacy and limitations

The AI only proposes actions; it cannot directly execute them. No arbitrary shell commands, background screen recording, screenshots, simulated keyboard/mouse input, network control, remote control, automated account login or file deletion are supported. No persistent chat history is created. Only one local folder is enabled for file actions; the application folder, links/junctions, recognized credential extensions and settings files are refused. File names returned by local search are displayed locally, not included in the action-result summary sent to Groq. With AI enabled, typed messages and recent conversation context may be sent to Groq, so do not paste credentials or sensitive data into chat. The approval checks are a useful safeguard but **not an OS security sandbox**; do not configure folders that contain files you cannot risk moving or exposing.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The unit suite uses mock launches, mock browser calls and temporary directories; no API key, live network calls or personal files are needed. GitHub Actions runs the suite on Windows and Linux. The actual launcher and Windows hotkey must be exercised on a Windows desktop.

Later ideas (not part of v0.1): local history and additional settings, richer system information and optional packaging. Higher-risk desktop controls require their own explicit safety design.

Built with Python and Tkinter.
