# UI Automation Engine

A Windows 10 desktop automation prototype that uses Python + pywinauto to physically
control the OS — clicking, typing, taking screenshots, and interacting with native
Windows UI elements through a local FastAPI server.

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Windows 10 | Any | Windows-only (pywinauto uses Win32/UIA APIs) |
| Python | 3.9 – 3.14 | Download from https://www.python.org/downloads/ |
| Internet | Required for setup only | To download pip packages |

> **IMPORTANT during Python install:** Check the box **"Add Python to PATH"**.
> If you miss this, `setup.bat` will not find Python and will warn you clearly.

---

## First-Time Setup (Any Machine)

Copy the project folder to the target machine, then simply double-click:

```
setup.bat
```

This script will:
1. ✅ Verify Python 3.9+ is installed and in PATH
2. ✅ Verify Python's SSL module is working (required for pip)
3. ✅ Create a local `venv/` virtual environment
4. ✅ Install all pinned dependencies from `requirements.txt`
5. ✅ Create the `Messy Folder/` with sample demo files

---

## Running the Project

### Option A — Demo (Standalone, no server needed)

```
run_demo.bat
```
Runs the full 7-step file automation demo:
- Creates `demo_target.txt` in `Messy Folder/`
- Opens it in Notepad and appends text
- Saves and closes Notepad
- Opens File Explorer, right-clicks the file
- Navigates Properties → ticks **Hidden** → clicks Apply/OK
- Verifies the file is hidden via `attrib`

> ⚠️ Do NOT move the mouse or click anything during the demo.
> The automation controls the screen for ~60 seconds.

---

### Option B — API Server + Test Suite

**Terminal 1** — Start the server:
```
run_server.bat
```
Server runs at: `http://127.0.0.1:8000`
Interactive API docs: `http://127.0.0.1:8000/docs`

**Terminal 2** — Run tests:
```
run_tests.bat
```

---

## Project Structure

```
UI Auto test/
│
├── main.py                  # FastAPI server (entry point)
├── demo_hide_file.py        # Standalone demo script
├── test_server.py           # API test suite
│
├── engine/
│   ├── __init__.py
│   ├── vision.py            # Screenshot capture + DPI scaling
│   ├── actions.py           # Mouse & keyboard execution
│   └── safety.py            # Loop detection + app whitelist
│
├── SKILL.md                 # AI Orchestrator system prompt / rules
│
├── Messy Folder/            # Demo target folder (created by setup.bat)
│   ├── invoice_jan.txt
│   ├── invoice_feb.txt
│   ├── notes.txt
│   └── random.txt
│
├── requirements.txt         # Pinned dependencies
├── setup.bat                # First-time setup
├── run_server.bat           # Start API server
├── run_demo.bat             # Run the demo
├── run_tests.bat            # Run test suite
└── .gitignore
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/screenshot` | Returns current screen as base64 PNG |
| `GET` | `/ui-tree` | Returns active window's UI element tree |
| `POST` | `/action` | Executes a mouse click or keyboard type |

### POST /action payload examples
```json
{ "action_type": "click", "x": 500, "y": 300 }
{ "action_type": "type",  "text": "Hello World" }
```

---

## Safety Features

| Feature | Details |
|---|---|
| **App Whitelist** | Actions only execute if the active window is in the allowed list (Notepad, File Explorer, Properties dialog, etc.) |
| **Infinite Loop Detection** | Blocks execution if the same coordinate is requested 3 times consecutively without a UI change |
| **Destructive Input Block** | Detects dangerous key combinations (e.g. `Alt+F4`, `Ctrl+A+Delete`) and refuses them |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `Python not found` | Reinstall Python and check **"Add Python to PATH"** |
| `SSL module not available` | Reinstall Python using the standard python.org installer (not MS Store) |
| `pip install fails` | Check internet connection. Corporate networks may block pypi.org — ask IT to whitelist it |
| `Could not connect to Notepad` | Ensure no UAC prompts or other dialog is blocking foreground focus |
| `Properties dialog not found` | Ensure file extensions are visible in Explorer, or the script will try both `demo_target` and `demo_target.txt` |
