"""
demo_hide_file.py
─────────────────
UI Automation Demo — Windows 10

Sequence of operations:
  1. Create a fresh demo_target.txt in the Messy Folder
  2. Open it in Notepad and append a modification
  3. Save (Ctrl+S) and close Notepad
  4. Open File Explorer to the Messy Folder
  5. Right-click demo_target.txt → Properties
  6. Tick the "Hidden" checkbox → Apply → OK
  7. Verify via attrib command that the file is now hidden

Uses pywinauto UIA backend throughout so element finding is
based on control names/types, NOT pixel coordinates — making
the demo resilient to different screen sizes and DPI settings.
"""

import sys
import os
import time
import subprocess

sys.stdout.reconfigure(encoding="utf-8")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys

# ──────────────────────────────────────────────────────────────
# CONFIG  — paths are relative to this script's location so the
#           demo works on any machine regardless of install folder
# ──────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DEMO_FOLDER = os.path.join(BASE_DIR, "Messy Folder")
DEMO_FILE   = os.path.join(DEMO_FOLDER, "demo_target.txt")
PAUSE_SHORT = 1.2   # seconds — between sub-actions within a step
PAUSE_LONG  = 2.0   # seconds — between major steps (gives audience time to see)


# ──────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────
def banner(step, total, title):
    print()
    print("━" * 62)
    print(f"  STEP {step}/{total}:  {title}")
    print("━" * 62)

def log(msg):
    print(f"  → {msg}")

def ok(msg):
    print(f"  ✅ {msg}")

def fail(msg):
    print(f"  ❌ {msg}")
    sys.exit(1)   # Abort demo on any hard failure

def pause(msg=None, duration=PAUSE_LONG):
    if msg:
        log(msg)
    time.sleep(duration)


# ──────────────────────────────────────────────────────────────
# STEP 1 — Create demo_target.txt
# ──────────────────────────────────────────────────────────────
banner(1, 7, "Create Demo File")
os.makedirs(DEMO_FOLDER, exist_ok=True)

# If previously hidden, un-hide so we can access it cleanly
if os.path.exists(DEMO_FILE):
    subprocess.run(["attrib", "-h", DEMO_FILE], capture_output=True)

with open(DEMO_FILE, "w", encoding="utf-8") as f:
    f.write("ORIGINAL CONTENT\n")
    f.write("This file was created by the UI Automation Engine demo.\n")

ok(f"Created: {DEMO_FILE}")
pause(duration=PAUSE_SHORT)


# ──────────────────────────────────────────────────────────────
# STEP 2 — Open file in Notepad and append text
# ──────────────────────────────────────────────────────────────
banner(2, 7, "Open & Modify File in Notepad")
pause("Launching Notepad with demo_target.txt ...", PAUSE_SHORT)

subprocess.Popen(["notepad.exe", DEMO_FILE])
time.sleep(2.5)  # Give Notepad time to fully load the file

try:
    notepad_app = Application(backend="uia").connect(
        title_re=".*demo_target.*", timeout=8
    )
    npad_win = notepad_app.top_window()
    ok("Notepad opened and connected.")
except Exception as e:
    fail(f"Could not connect to Notepad: {e}")

# Click the Edit area and append new text
edit = npad_win.child_window(control_type="Edit")
edit.click_input()
send_keys("^{END}")   # Move cursor to end of document
pause("Cursor moved to end of document.", PAUSE_SHORT)

send_keys("{ENTER}--- MODIFIED BY UI AUTOMATION DEMO ---{ENTER}", with_spaces=True)
pause("Modification typed into file.", PAUSE_SHORT)

# Save with Ctrl+S
send_keys("^s")
time.sleep(1.5)  # Wait for save to complete (no dialog on existing file)
ok("File saved (Ctrl+S).")
pause(duration=PAUSE_SHORT)

# Close Notepad
npad_win.close()
time.sleep(1.2)
ok("Notepad closed.")
pause(duration=PAUSE_LONG)


# ──────────────────────────────────────────────────────────────
# STEP 3 — Open File Explorer to Messy Folder
# ──────────────────────────────────────────────────────────────
banner(3, 7, "Open File Explorer → Messy Folder")
pause(f"Opening: {DEMO_FOLDER}", PAUSE_SHORT)

subprocess.Popen(f'explorer.exe "{DEMO_FOLDER}"')
time.sleep(3.0)  # Explorer takes a moment to fully render the file list

try:
    explorer_app = Application(backend="uia").connect(
        title_re=".*Messy Folder.*", timeout=10
    )
    explorer_win = explorer_app.top_window()
    ok("File Explorer window connected.")
except Exception as e:
    fail(f"Could not connect to File Explorer: {e}")

pause(duration=PAUSE_LONG)


# ──────────────────────────────────────────────────────────────
# STEP 4 — Right-click demo_target.txt
# ──────────────────────────────────────────────────────────────
banner(4, 7, "Right-Click demo_target.txt")

# Explorer may show filenames with or without extension depending on settings
file_item = None
for title_candidate in ["demo_target", "demo_target.txt"]:
    try:
        list_view = explorer_win.child_window(control_type="List", found_index=0)
        file_item = list_view.child_window(title=title_candidate, control_type="ListItem")
        file_item.exists(timeout=3)
        log(f"Found file item as: '{title_candidate}'")
        break
    except Exception:
        continue

if file_item is None:
    fail("Could not find demo_target.txt in the Explorer file list. Is the file visible?")

try:
    file_item.ensure_visible()
except Exception:
    file_item.set_focus()  # Fallback — just focus the item
pause("Scrolled file into view. Right-clicking ...", PAUSE_SHORT)
file_item.right_click_input()
time.sleep(1.5)  # Wait for context menu to fully render
ok("Context menu opened.")
pause(duration=PAUSE_SHORT)


# ──────────────────────────────────────────────────────────────
# STEP 5 — Click "Properties" in the context menu
# ──────────────────────────────────────────────────────────────
banner(5, 7, "Click 'Properties' in Context Menu")
pause("Locating Properties menu item ...", PAUSE_SHORT)

try:
    context_menu = Desktop(backend="uia").window(control_type="Menu", found_index=0)
    props_item = context_menu.child_window(title="Properties", control_type="MenuItem")
    props_item.click_input()
    time.sleep(2.0)  # Wait for Properties dialog to open
    ok("Properties dialog opened.")
except Exception as e:
    fail(f"Could not click Properties in context menu: {e}")

pause(duration=PAUSE_SHORT)


# ──────────────────────────────────────────────────────────────
# STEP 6 — Tick the "Hidden" checkbox
# ──────────────────────────────────────────────────────────────
banner(6, 7, "Tick the 'Hidden' Attribute Checkbox")
pause("Locating Properties dialog and Hidden checkbox ...", PAUSE_SHORT)

try:
    props_dlg = Desktop(backend="uia").window(
        title_re=r".*(demo_target|demo_target\.txt) Properties.*",
        control_type="Window"
    )
    props_dlg.wait("visible", timeout=6)
except Exception as e:
    fail(f"Properties dialog did not appear: {e}")

try:
    hidden_cb = props_dlg.child_window(title="Hidden", control_type="CheckBox")
    current_state = hidden_cb.get_toggle_state()
    log(f"Hidden checkbox is currently: {'CHECKED' if current_state else 'UNCHECKED'}")

    if not current_state:
        hidden_cb.click_input()
        pause("Hidden checkbox ticked.", PAUSE_SHORT)
        ok("Hidden attribute selected.")
    else:
        ok("File was already marked Hidden — re-applying to confirm.")
except Exception as e:
    fail(f"Could not find or click the Hidden checkbox: {e}")


# ──────────────────────────────────────────────────────────────
# STEP 7 — Click Apply, then OK
# ──────────────────────────────────────────────────────────────
banner(7, 7, "Apply & Confirm")
pause("Clicking Apply ...", PAUSE_SHORT)

try:
    props_dlg.child_window(title="Apply", control_type="Button").click_input()
    time.sleep(1.5)

    # Windows may show a confirmation dialog: "Apply changes to this folder only?"
    # We check for it and dismiss it if it appears
    try:
        confirm_dlg = Desktop(backend="uia").window(
            title_re=".*Confirm Attribute.*", control_type="Window"
        )
        if confirm_dlg.exists(timeout=2):
            confirm_dlg.child_window(title="OK", control_type="Button").click_input()
            log("Dismissed attribute confirmation dialog.")
            time.sleep(1.0)
    except Exception:
        pass  # No confirmation dialog — that's fine

    ok("Apply clicked.")
    pause("Clicking OK to close Properties ...", PAUSE_SHORT)
    props_dlg.child_window(title="OK", control_type="Button").click_input()
    time.sleep(1.2)
    ok("Properties dialog closed.")

except Exception as e:
    fail(f"Could not click Apply/OK: {e}")


# ──────────────────────────────────────────────────────────────
# VERIFICATION — Confirm hidden attribute via attrib
# ──────────────────────────────────────────────────────────────
print()
print("━" * 62)
print("  VERIFICATION")
print("━" * 62)

result = subprocess.run(["attrib", DEMO_FILE], capture_output=True, text=True)
attrib_out = result.stdout.strip()
log(f"attrib output: {attrib_out}")

if "H" in attrib_out:
    ok("CONFIRMED — File is HIDDEN!")
    print()
    print("  The file will no longer appear in File Explorer")
    print("  unless 'Show hidden files' is enabled in Folder Options.")
else:
    print("  ⚠️  WARNING — Hidden attribute not detected in attrib output.")
    print("       The Properties dialog interaction may need review.")

print()
print("━" * 62)
print("  DEMO COMPLETE")
print("━" * 62)
print()
