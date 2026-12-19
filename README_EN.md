<div align="center">

<img src="assets/app.png" width="80" alt="Xiaotang blossom">

# Xiaotang Workspace

A digital desk of your own.

Free for Non-Commercial Use · Source Available · AI-Assisted Development

Windows 10/11 x64 · Simplified Chinese interface · [中文](README.md)

[GitHub](https://github.com/wqywqy688/xiaotang-workspace) · [Windows downloads](https://github.com/wqywqy688/xiaotang-workspace/releases) · [Issues](https://github.com/wqywqy688/xiaotang-workspace/issues)

</div>

![Today with synthetic data](docs/screenshots/today.png)

Plan the week on a calendar, sort priorities in four quadrants, jot down notes and review recurring tasks. Search across entries and check reminders while the app is running. No account or network connection is required for everyday use.

## Try the beta

Look for v1.0.0-beta.1 under [Releases](https://github.com/wqywqy688/xiaotang-workspace/releases). While the repository is private, only authorized accounts can access these pages. If no release is available yet, build locally. Choose the Windows x64 ZIP, verify its SHA-256 against the maintainer’s checksum file and scan it. This build is unsigned. Stop if your security software reports a threat. Keep the extracted folder intact and launch XiaotangWorkspace.exe. See [security guidance in Chinese](WINDOWS_SECURITY.md).

Use Ctrl + N to add an entry and Ctrl + F to search. The Today panel can export a date range as [PNG or an image-based PDF](docs/screenshots/agenda.png). The optional companion starts disabled. In Settings → General → Companion, select your own transparent PNG for the subject and another for the hand. Click or hold in normal mode, or hover for rapid pats. No built-in character images are distributed.

## Local files and backups

Data normally lives under `%LOCALAPPDATA%\XiaotangWorkspace`. Use Settings → Backup to save a full database. Quit, copy the whole data directory and verify a backup in an empty folder before switching. The database does not include imported artwork or companion preferences. JSON and CSV are partial exports. [Privacy details](PRIVACY.md)

## Build and contribute

Install 64-bit CPython 3.13 with Tcl/Tk on Windows. From the repository root run `build_exe.bat`. To run from source in PowerShell use the following commands.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe tools\bootstrap.py
.\.venv\Scripts\python.exe app.py
.\.venv\Scripts\python.exe tools\test.py
```

[Gallery](docs/screenshots/README.md) · [Development](DEVELOPMENT.md) · [Contributing](CONTRIBUTING.md) · [AI workflow](AI_WORKFLOW.md) · [Credits](CREDITS.md)

QY leads the project and makes release decisions. Share bugs and suggestions in [Issues](https://github.com/wqywqy688/xiaotang-workspace/issues). Report security issues privately under [SECURITY.md](SECURITY.md). Project rights are offered under [PolyForm Noncommercial 1.0.0](LICENSE). Keep the [required notices](NOTICE) when redistributing. Commercial uses outside the license require separate permission. This is a source-available license with use restrictions. [Third-party terms](THIRD_PARTY_NOTICES.md) remain in effect.
