# Desktop Assistant

A lightweight, floating Windows desktop productivity assistant. Type commands in its compact Tkinter chat window; common commands run locally, and an optional Groq API connection interprets more natural-language requests. It proposes actions from a small allowlist, shows what it will do and waits for approval before launching apps, opening websites or changing files.

## Features

- Always-on-top, bottom-center floating waveform with a command bar, expandable chat and a `Ctrl+Alt+J` expand/collapse shortcut.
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

### Connect Groq

Open Chat → Connect Groq. Test the configured key, enter a masked session key,
or choose your existing .env using Select .env. Only GROQ_API_KEY is used
from the selected file. Test connection sends a fixed test prompt and action
schema to Groq. This can consume API quota. A valid reply with no actions
turns the indicator green. The indicator reflects the last request, with no
background polling. Session keys are discarded at exit. To persist settings,
configure the .env beside main.py yourself. Never paste credentials into chat.

The Windows side-by-side build can use app-local dependencies. From its folder
run `python -m pip install --target .runtime-packages -r requirements.txt`
for a fresh install. Keep this directory private and out of version control.

### Optional AI and file settings

Copy `.env.example` to `.env` and edit it locally. Never commit this file. Add a Groq API key only if you want natural-language requests beyond the built-in commands; `GROQ_MODEL` selects the model your account supports.

To enable file actions, set `ASSISTANT_ROOT` to one existing absolute folder that you own. Choose a narrow folder intended for assistant use, not an entire drive, sensitive directories or the application installation. File actions are disabled until a root is configured.

To save optional projects, copy `settings.example.json` to `settings.local.json`, substitute your own project folder paths, and restart. You can then type e.g. `open project example project`. Local settings are ignored by Git.

### Using the launcher

The voice-message waveform rises and falls briefly on appearance and hover. Clicking starts a short beat and stretches the bars into a search field. The waveform is decorative and never accesses a microphone. Orbit follows Windows animation preferences by default. Use `python main.py --motion` to enable animations just for this launch. `ASSISTANT_REDUCED_MOTION=1` always disables them.

Click the multicolour waveform or press Ctrl+Alt+J. Enter submits. Shift+Enter adds
another command (up to five actions). Chat toggles the panel above the bar.
Tab moves between controls, Space activates buttons, Escape or Hide returns
to the waveform and Ctrl+Q or Exit in the chat header quits. A failed hotkey registration leaves the
waveform clickable. The primary Windows work area sets the bottom edge. Tk uses
a transparent colour key around the waveform and between panels. Window opacity increases from 76% at rest to 82% for typing and 91% for chat where available, with solid
fallbacks. There is no acrylic blur or idle animation.

Optional environment settings (restart after changes)

- `ASSISTANT_REDUCED_MOTION=1` skips the short expansion. Windows animation preferences also apply.
- `ASSISTANT_HISTORY=1` saves the latest 12,000 displayed characters, including file names and results, in plaintext in ignored `logs/chat.txt`. Default off. Use Chat → Settings → Clear history while idle to erase the saved transcript and reset chat. Turning history off leaves the previous file on disk.

### Try it

- `help` — view supported local commands
- `time` or `system info` — report real local information
- `open notepad` — asks before launching
- `open https://example.com` — asks before opening in your browser
- `open project example project` — asks before opening the configured folder
- `find report`, `find *.pdf`, `open folder Notes`, `open file Notes/report.txt`
- `create folder Notes`, `copy report.txt to Notes`, `move draft.txt to Notes`, `rename Notes/draft.txt to final.txt`. Use paths relative to the approved root. Spaces are allowed. Avoid the separator “ to ” inside names.
- `Explain how to organize a project` offers **Ask Groq** or **Cancel**. Ask Groq sends only the displayed request with the action instructions and schema. Configured projects are local commands only.

Review the full list before a multi-step plan begins. Each launch or change then
has its own approval. Cancel drops all remaining steps. Stop requests cancellation
of a search or copy, or ignores an in-flight AI reply. Requests already transmitted
cannot be recalled. Completed changes remain in place.

## Design

`ui/` renders the launcher and chat. `ai/` builds requests and parses structured responses, with `ai/offline.py` handling the built-in commands locally. `core/` validates the action registry, controls approval and dispatch, and `automation/` runs the narrowly scoped Windows operations.

### Privacy and limitations

The AI only proposes actions; it cannot directly execute them. No arbitrary shell commands, background screen recording, screenshots, simulated keyboard/mouse input, network control, remote control, automated account login or file deletion are supported. Persistent history is opt-in. Only one local folder is enabled for file actions; the application folder, links/junctions, recognized credential extensions and settings files are refused. Local results and prior chat are excluded from Groq requests. Unrecognized requests stay local until you choose Ask Groq. The optional legacy `ai:` prefix still sends directly. Do not paste credentials or sensitive data into chat. The approval checks are a useful safeguard but **not an OS security sandbox**; do not configure folders that contain files you cannot risk moving or exposing.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The unit suite uses mock launches, mock browser calls and temporary directories; no API key, live network calls or personal files are needed. GitHub Actions runs the suite on Windows and Linux. The actual launcher and Windows hotkey must be exercised on a Windows desktop.

Built with Python and Tkinter.
