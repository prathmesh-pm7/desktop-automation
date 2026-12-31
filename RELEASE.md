# Iris Windows release candidate

Iris is a native Windows desktop utility, not an Android app. This release procedure creates an **unsigned, portable x64 test build** containing the Python and Tcl/Tk runtimes and optional Groq SDK; it is not a submitted or approved Store app.

## Try the candidate

1. Open the successful [Iris GitHub Actions run](https://github.com/prathmesh-pm7/iris/actions) for the commit you want to test. Download the `Iris-Windows-x64-test` artifact, extract it, then extract the contained `Iris-Windows-x64-test.zip`.
2. Keep `Iris.exe` and all its accompanying files together in a private writable folder. Do not run this unsigned test build from Program Files or as administrator. Windows may warn about untrusted or unsigned executables; do not disable Windows security or bypass a warning for an untrusted build.
3. The local launcher needs no system Python installation, login or network access. Try `time` and `help`. In Chat → Settings → Privacy & terms, read both documents offline.
4. To configure optional local file commands, copy the example `.env.example` beside Iris.exe to `.env`, set a narrow ASSISTANT_ROOT and restart. For project shortcuts, use `settings.local.json` alongside Iris.exe. Cloud use is optional; follow the provider's minimum age and eligibility requirements.
5. Back up any existing local settings and logs before changing builds. A new folder starts fresh, and never imports personal files automatically. Only copy your own local settings/history to a new installation if you intend to. To uninstall a portable copy, quit it, clear optional history, remove its extracted app folder and any additional manually created shortcut. Completed file actions remain.

The archive includes public [Privacy Policy](PRIVACY.md) and [Terms and Conditions](TERMS.md), a build-time dependency/license inventory and no actual .env, settings.local.json, keys, personal files or chat history. The Actions artifact is a test build, not an official distribution.

## Build on Windows

Use Python 3.12 x64 in a clean checkout and virtual environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\build_windows.py
```

The script builds a portable directory using PyInstaller, executes its offline entry-point check, copies documentation and example settings, and creates the unsigned archive in `dist/`. It never copies your real configuration or history. Repeat builds in a fresh checkout/output directory. The GitHub workflow runs the same packaging and smoke check on Windows.

## Remaining distribution checks

- Verify the release candidate on a clean Windows 10/11 x64 device: normal launch, global hotkey, keyboard navigation, policies, local commands and action cancellation, and a narrow disposable file folder. Existing Windows GitHub Actions tests cover the source launcher; the package check covers startup and document/SDK imports, not a real user's physical device. An actual Groq request is not required for offline use.
- For public distribution, select a distribution license for Iris and review all included third-party licenses; the build inventory is not a licensing audit. Check the frozen dependencies for vulnerabilities and confirm the public legal notices accurately describe the tested version.
- A Microsoft Store submission needs the owner's eligible and verified Partner Center account, store listing assets, privacy URL, package identity and certification. The portable ZIP is **not MSIX or a certified installer**. For MSI/EXE installer submission, Microsoft requires suitable code signing. Store MSIX packaging/signing is a separate route; a public direct-download release also needs trusted signing/reputation considerations.
- Policy URLs: https://github.com/prathmesh-pm7/iris/blob/main/PRIVACY.md and https://github.com/prathmesh-pm7/iris/blob/main/TERMS.md. If hosting elsewhere, keep the URLs public and match the actual app version. No store account, publication, payment, signing credential or certification has been requested by this build.

Microsoft guidance: [Publish your first Windows app](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/publish-first-app), [Store readiness](https://learn.microsoft.com/en-gb/windows/apps/publish/store-readiness-checklist), [Code signing](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options). The current requirements should be checked again before submission.
