# Iris Privacy Policy

Effective: 31 December 2026

Iris is a Windows desktop assistant developed by Prathmesh Masurkar. There is no Iris account, hosted Iris backend, advertising, analytics or background remote-control service. This policy describes this version of the desktop application, not the separate websites or services you choose to open.

## Information used on your device

- Iris processes your typed commands, replies and action results in memory. The visible conversation keeps only a bounded recent window; older displayed entries are trimmed during long sessions. The launcher waveform is decorative; Iris does not record your microphone, camera or screen.
- Local commands can read the time and basic system information. File operations are disabled until you configure a folder. When enabled, Iris uses names, paths and necessary file contents locally to find, open, copy, move or rename files, as directed by you. Iris does not automatically upload those files.
- The optional project list (settings.local.json) and configuration (.env) remain in the app folder. A configured API key may be read from your environment or .env. A key entered into the connection dialog or selected from another .env is held in memory for the session; Iris does not write that key into its own settings.
- Chat history is off by default. If you explicitly enable it with ASSISTANT_HISTORY=1, the last 12,000 displayed characters can be saved in plaintext to logs/chat.txt in the app folder, including file names and results. The app does not encrypt that file. Keep it on a private Windows account.

## Optional external processing and sharing

Built-in commands work offline. Iris sends an AI request only when you choose Ask Groq. The current typed request, action instructions and response schema are sent to https://api.groq.com with the selected model and your API credentials. Previous chat, local file results and file contents are not automatically appended. If you type sensitive information into a request and approve sending, that information will be sent too. A separate Test connection action sends a fixed sample prompt and schema. These requests may use your provider quota or incur provider charges.

Groq operates independently and handles data according to its own account settings, retention controls and policies, including normal service/network metadata. Review its Privacy Policy (https://groq.com/privacy-policy), data controls (https://console.groq.com/docs/your-data) and Services Agreement (https://console.groq.com/docs/legal/services-agreement). Iris does not control Groq's processing or deletion. Groq currently requires users of its cloud services to be 18 or older. Leave optional cloud AI unused if you are not eligible.

If you approve opening a website, your browser may send information to that site. Opening a document or launching another application is also subject to that application's own privacy practices. Iris does not control those external services.

## Retention, choices and security

Session chat and in-memory keys are discarded when Iris exits. To clear an optional saved chat and the current conversation, use Chat → Settings → Clear history while idle. Turning history off does not erase an older saved file; clear it separately. Remove the local .env and settings.local.json when no longer needed, or remove just the relevant settings. Delete the optional logs folder and extracted app folder to remove the local copy of Iris's settings and history. Files you moved or copied remain where those actions placed them.

Do not put passwords, sensitive personal data or confidential file contents into a cloud request. Iris is not an operating-system sandbox: it runs with your current Windows permissions. Choose a narrow folder, keep backups, lock your Windows account and do not run Iris as administrator. You can cancel a proposed action, though completed changes and already transmitted requests cannot be recalled.

Iris does not maintain a server account or database from which a developer could retrieve or erase your local conversation. Any data rights requests about your Groq account must be directed to Groq. Questions about Iris, this policy or your local data can be sent to the developer through the contact details on https://prathmesh-pm7.vercel.app/. Do not post private information in public GitHub issues.

The local copy of this policy is available offline in Chat → Settings → Privacy & terms. Changes to this policy will be documented with the corresponding release.

The Local tools panel retains at most three completed, fixed local command labels in memory during the current session. It does not retain file paths, searches, cloud prompts, credentials or cancelled commands. Clearing history or exiting resets this list.
