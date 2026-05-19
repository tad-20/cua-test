from typing import List, Tuple
import pygetwindow as gw


class SafetyMonitor:
    def __init__(self):
        # Critical Pitfall #3: Infinite Loop Hallucination
        self.action_history: List[Tuple[int, int]] = []
        self.max_history = 5
        self.repeated_threshold = 3

        # Whitelisted app title substrings.
        # The check is case-insensitive substring match on the active window title.
        self.allowed_apps = [
            # ── Text editors ───────────────────────────────────────────────────
            "Notepad",
            "Untitled",             # New unsaved Notepad file title

            # ── File dialogs ───────────────────────────────────────────────────
            "Save As",              # Save As dialog (Notepad, Explorer, etc.)
            "Open",                 # Open file dialog

            # ── Archive tools ──────────────────────────────────────────────────
            "WinRAR",               # WinRAR main window and dialogs
            "Extraction path",      # WinRAR extraction dialog title
            "7-Zip",                # 7-Zip file manager
            "Extract",              # 7-Zip / WinRAR extraction dialogs
            "Compressed",           # Windows built-in zip folder viewer

            # ── Windows utilities ──────────────────────────────────────────────
            "Calculator",
            "File Explorer",        # Generic Explorer title fallback
            "Messy Folder",         # File Explorer showing the demo folder
            "demo_target",          # Notepad with the demo file open
            "Properties",           # File/folder Properties dialog
        ]

    # ── Whitelist ──────────────────────────────────────────────────────────────
    def check_app_whitelist(self) -> Tuple[bool, str]:
        """
        Returns (is_allowed: bool, active_window_title: str).
        The title is returned regardless so callers can include it in error messages.
        """
        active_window = gw.getActiveWindow()
        if not active_window:
            return False, "<no active window>"

        title = active_window.title
        for app in self.allowed_apps:
            if app.lower() in title.lower():
                return True, title

        print(f"Safety Block: '{title}' not in whitelist.")
        return False, title

    def add_to_whitelist(self, app_name: str) -> None:
        """Dynamically add an app to the whitelist at runtime (for Phase 2 orchestrator)."""
        if app_name not in self.allowed_apps:
            self.allowed_apps.append(app_name)
            print(f"Whitelist: Added '{app_name}'")

    # ── Loop Detection ─────────────────────────────────────────────────────────
    def log_and_check_loop(self, x: int, y: int) -> bool:
        """
        Logs the coordinate and returns False if the same coord was requested
        3+ consecutive times — indicating an AI hallucination loop.
        Critical Pitfall #3 fix.
        """
        self.action_history.append((x, y))
        if len(self.action_history) > self.max_history:
            self.action_history.pop(0)

        if len(self.action_history) >= self.repeated_threshold:
            last_n = self.action_history[-self.repeated_threshold:]
            if all(coord == last_n[0] for coord in last_n):
                print(f"Safety Block: Infinite loop at ({x}, {y}) — blocked.")
                return False
        return True

    def reset_loop_history(self) -> None:
        """Clears the coordinate history. Call this when starting a new task."""
        self.action_history.clear()
        print("Safety: Loop history reset.")

    # ── Destructive Input Check ────────────────────────────────────────────────
    def check_destructive_text(self, text: str) -> bool:
        """
        Blocks dangerous key sequences being sent via the 'type' action.
        Note: The 'hotkey' action bypasses this by design (intentional hotkeys).
        """
        dangerous_patterns = [
            "alt+f4",
            "ctrl+a{delete}",
            "%{F4}",        # pywinauto notation for Alt+F4
            "^a{DELETE}",   # pywinauto notation for Ctrl+A+Delete
        ]
        text_lower = text.lower()
        for pattern in dangerous_patterns:
            if pattern.lower() in text_lower:
                print(f"Safety Block: Destructive pattern '{pattern}' detected in text.")
                return False
        return True


safety_monitor = SafetyMonitor()
