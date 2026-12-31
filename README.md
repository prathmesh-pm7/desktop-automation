# Iris

[Iris for Windows](https://irisbyprathmesh.vercel.app/)

A floating command bar for Windows built with Python and Tkinter. Press **Ctrl+Alt+J**, type `open notepad` and review the proposed launch. The built-in commands work offline. Groq is optional.

[Run on Windows](#run-on-windows) · [Command examples](#try-it) · [File access](#optional-ai-and-file-settings) · [Privacy Policy](PRIVACY.md) · [Terms & Conditions](TERMS.md) · [Windows release candidate](RELEASE.md) · [Tests](#tests)

## Run on Windows

For the unsigned portable Windows x64 test build with Python included, see [release instructions](RELEASE.md).

With Python 3.12+ and Tkinter installed, open PowerShell in the repository folder and start the local launcher from source.

```powershell
py main.py
```

If `py` is unavailable, use `python`. Click the waveform at the bottom of the screen and try `help`. The waveform is decorative and never uses the microphone.

| Shortcut | Action |
| --- | --- |
| Ctrl+Alt+J | Expand or collapse the launcher |
| Ctrl+K | Open or close Local tools while expanded |
| Enter | Submit the command |
| Shift+Enter | Add another line for a plan of up to five actions |
| Tab / Shift+Tab / Space | Move between controls / activate a button |
| Escape | Hide the panel |
| Ctrl+Q | Quit the application |

If Windows has already assigned the shortcut, click the waveform instead. Use **Chat** to open the conversation above the command bar. **Tools** (or Ctrl+K) opens an offline command chooser even after previous requests. Select Calculator, Notepad, File Explorer, VS Code, Time & date, System info, Help, or Find PDFs (if a folder is configured). The choice only fills the editable command bar; it does not execute, overwrite a draft, or send anything to Groq. Press Enter to request it; launches still require approval. The Tools panel also recalls the last three successfully completed fixed local commands from the current session. They only prefill a draft; cancellations, cloud prompts, file searches and custom paths never enter this list. Clearing history or closing Iris resets it. No mobile or remote-control app is provided.

## Try it

| Goal | Type |
| --- | --- |
| Read local information | `time`, `date` or `system info` |
| Launch an app | `open notepad`, `open calculator`, `open paint`, `open file explorer` or `open vs code` |
| Visit a site | `open https://example.com` |
| Open a saved project | `open project example project` |
| Search the configured folder | `find report` or `find *.pdf` |
| Open an item | `open folder Notes` or `open file Notes/report.txt` |
| Organize sample files | `create folder Notes`, `copy report.txt to Notes`, `move draft.txt to Notes` or `rename Notes/draft.txt to final.txt` |

File commands require a configured root. Use relative paths and avoid the separator “ to ” inside names. Choose a fresh destination because existing files cannot be overwritten.

Review the full list before a multi-step plan begins. Each launch or change then
has its own approval. Cancel drops all remaining steps. Stop requests cancellation
of a search or copy, or ignores an in-flight AI reply. Requests already transmitted
cannot be recalled. Completed changes remain in place.

## Optional dependencies

Install the Groq client and dotenv support in a virtual environment. Use the same interpreter for subsequent launches and tests.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### Optional AI and file settings

Copy `.env.example` to `.env` and edit it locally. Never commit this file. Optional cloud AI requires your own eligible Groq account; Groq currently requires its cloud service users to be 18 or older. If eligible, add a Groq API key only if you want natural-language requests beyond the built-in commands; `GROQ_MODEL` selects the model your account supports.

To enable file actions, set `ASSISTANT_ROOT` to one existing absolute folder that you own. Choose a narrow folder intended for assistant use, not an entire drive, sensitive directories or the application installation. File actions are disabled until a root is configured.

To save optional projects, copy `settings.example.json` to `settings.local.json`, substitute your own project folder paths, and restart. You can then type e.g. `open project example project`. Local settings are ignored by Git.

### Connect Groq

Try `Explain how to organize a project`. Choose **Ask Groq** to send the displayed request with action instructions and a schema, or **Cancel** to keep it local. Saved project names work through local commands only.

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

### Appearance and history

Iris uses Cloud / Slate pearl glass with an ultramarine waveform, dark slate text and a distinct command well. Animation is limited to short interaction-driven transitions and can be disabled.

The launcher follows Windows animation preferences. Its hotkey queue is checked every 250 ms while collapsed and every 100 ms while expanded; if the shortcut cannot register, there is no periodic hotkey check. Use `python main.py --motion` to enable animations for one launch. The launcher uses transparent areas around the waveform and switches to a solid fallback when needed.

The chat keeps a bounded recent view (up to 24,000 text/item indices and 600 lines) for long sessions. When the cap is reached, the conversation is trimmed and a notice is shown. No new disk storage is enabled.

Optional environment settings (restart after changes)

- `ASSISTANT_REDUCED_MOTION=1` skips the short expansion. Windows animation preferences also apply.
- `ASSISTANT_HISTORY=1` saves the latest 12,000 displayed characters, including file names and results, in plaintext in ignored `logs/chat.txt`. Default off. Use Chat → Settings → Clear history while idle to erase the saved transcript and reset chat. Turning history off leaves the previous file on disk.

## Design

`ui/` renders the launcher and chat. `ai/` builds requests and parses structured responses, with [ai/offline.py](ai/offline.py) handling the built-in commands locally. `core/` validates the action registry, controls approval and dispatch, and `automation/` runs the narrowly scoped Windows operations.

### Privacy and limitations

Read the full [Privacy Policy](PRIVACY.md) and [Terms and Conditions](TERMS.md) online or offline inside Chat → Settings → Privacy & terms.


The AI only proposes actions; it cannot directly execute them. No arbitrary shell commands, background screen recording, screenshots, simulated keyboard/mouse input, network control, remote control, automated account login or file deletion are supported. Persistent history is opt-in. Only one local folder is enabled for file actions; the application folder, links/junctions, Windows reparse points, hard-linked files, recognized credential names/extensions and settings files are refused. Changes are checked again at approval time and rejected if the displayed destination changes. Local results and prior chat are excluded from Groq requests. Unrecognized requests stay local until you choose Ask Groq. Even the optional `ai:` prefix requires separate confirmation before sending your message. Do not paste credentials or sensitive data into chat. The approval checks are a useful safeguard but **not an OS security sandbox**; do not configure folders that contain files you cannot risk moving or exposing.

### Owner access

Iris has no hosted backend, shared administrator account, remote-control API,
or network listener. It uses your current Windows session and the file permissions
of that OS account. There is no elevated admin mode. Google OAuth would not
protect a desktop process or its files from another process running as the same
Windows account, so Iris deliberately does not require a Google sign-in to run.
The local owner can edit configuration; AI-generated plans cannot do that.
Use a password-protected Windows account, lock your computer when unattended,
keep Windows and its document viewers updated, and never run Iris as administrator.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The unit suite uses mock launches, mock browser calls and temporary directories; no API key, live network calls or personal files are needed. GitHub Actions runs the suite on Windows and Linux. The actual launcher and Windows hotkey must be exercised on a Windows desktop.

### Accelerated daily-use test

Run the synthetic lifecycle model without Windows launches, real data or Groq calls:

```powershell
py tools/simulate_daily.py
py tools/simulate_daily.py --days 4383 --checkpoint-days 2922
```

The first run covers Jan 2027–Dec 2034 (2,922 dates). The longer run continues
the same synthetic archive, approval counters and transcript for another 1,461
dates through Dec 2038. The test uses the real local parser, validator and
approval model, genuine file operations **only in disposable fixture folders**,
plus mocked system/app/browser/AI boundaries. It checks declined approvals,
unsafe paths and changed destinations, offline use, mocked outages, and recent
history limits. The output includes an estimated timer-callback count under a
stated awake/expanded assumption; it is **not a CPU or physical-device
benchmark**. A separate Windows CI test verifies the actual chat widget bounds.
