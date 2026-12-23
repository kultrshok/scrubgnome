# How to install Python (for Scrubgnome)

Scrubgnome requires Python 3.9 or later; use the newest 3.x release. These manual steps apply only if the automatic setup fails. Automatic setup: on Windows, run **Launch Scrubgnome.cmd**; on Linux, run `Program/prepare_linux.sh`.

## Contents

- [Windows 10 and 11](#windows-10-and-11)
- [macOS](#macos)
- [Linux](#linux)
- [Verification](#verification)
- [Starting Scrubgnome](#starting-scrubgnome)
- [Troubleshooting](#troubleshooting)

---

## Windows 10 and 11

**Option A: installer**

1. Download Python 3.x from <https://www.python.org/downloads/>.
2. Run the installer and select **Add python.exe to PATH** on the first screen.
3. Select **Install Now**, then **Disable path length limit** if offered.

**Option B: winget.** Find the newest version, then install it, replacing `3.13` as required.

PowerShell:

```powershell
winget search Python.Python
```

PowerShell:

```powershell
winget install -e --id Python.Python.3.13
```

> [!NOTE]
> If `python` opens the Microsoft Store, disable both "App Installer python" entries under **Settings > Apps > Advanced app settings > App execution aliases** and open a new terminal.

---

## macOS

**Option A:** run the installer from <https://www.python.org/downloads/>, then **Install Certificates.command** in the Python folder under Applications.

**Option B:** Homebrew.

Shell:

```bash
brew install python
```

The command on macOS is `python3`.

---

## Linux

Ubuntu and Debian (shell):

```bash
sudo apt update
```

Shell:

```bash
sudo apt install -y python3 python3-pip python3-venv
```

RHEL, Rocky, Alma, CentOS Stream and Fedora (shell):

```bash
sudo dnf install -y python3 python3-pip
```

Arch (shell):

```bash
sudo pacman -S python python-pip
```

---

## Verification

Open a new terminal. The reported version must be 3.9 or later.

Windows (Command Prompt):

```bat
python --version
```

macOS and Linux (shell):

```bash
python3 --version
```

On Windows, `py --version` also works.

---

## Starting Scrubgnome

1. Extract or copy the Scrubgnome folder.
2. Open a terminal in its `Program` folder.
3. Start the UI.

Windows (Command Prompt):

```bat
python ui.py
```

macOS and Linux (shell):

```bash
python3 ui.py
```

4. In the browser page, select **Run prep check**. If components are missing, select **Install missing** and approve the administrator or password prompt.

The command-line check asks before installing.

Shell or Command Prompt:

```
python setup_check.py
```

---

## Troubleshooting

| Symptom | Resolution |
|---|---|
| `python` is not recognized | Python is not on PATH. Run the installer again, select **Modify** and enable **Add Python to environment variables**, or use `py`. |
| `pip` reports "externally managed environment" (Linux) | Create a virtual environment (commands below), then retry. |
| ffmpeg installed but reported missing | Reopen the terminal or restart `ui.py` to reload PATH. |
| Browser does not open | Open <http://127.0.0.1:8765>. |
| Port in use | Start with `python ui.py --port 8800`. |

Virtual environment (shell):

```bash
python3 -m venv .venv
```

Shell:

```bash
source .venv/bin/activate
```
