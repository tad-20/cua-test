from typing import Tuple, Optional
import pywinauto
from pywinauto import Desktop
from engine.vision import vision_core
from engine.safety import safety_monitor


class ActionEngine:
    def __init__(self):
        self.mouse = pywinauto.mouse
        self.keyboard = pywinauto.keyboard

    def _adjust_coordinates(self, x: int, y: int) -> Tuple[int, int]:
        """
        Adjusts AI-provided logical coordinates to DPI-scaled physical pixels.
        Critical Pitfall #1 fix — without this, clicks miss on high-DPI displays.
        """
        scale = vision_core.get_scaling_factor()
        return int(x / scale), int(y / scale)

    def execute_move(self, x: int, y: int) -> dict:
        """
        Moves the mouse visually to a coordinate without clicking.
        Useful for showing the audience what the AI is targeting before clicking.
        """
        adj_x, adj_y = self._adjust_coordinates(x, y)
        try:
            self.mouse.move(coords=(adj_x, adj_y))
            return {"status": "success", "message": f"Mouse moved to ({x}, {y}) [Scaled: {adj_x}, {adj_y}]"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def execute_click(self, x: int, y: int, button: str = "left") -> dict:
        """
        Executes a mouse click safely after whitelist and loop checks.
        """
        allowed, active_title = safety_monitor.check_app_whitelist()
        if not allowed:
            return {"status": "error", "message": f"Active window '{active_title}' is not in whitelist."}

        if not safety_monitor.log_and_check_loop(x, y):
            return {"status": "error", "message": "Infinite loop detected. Action blocked."}

        adj_x, adj_y = self._adjust_coordinates(x, y)
        try:
            self.mouse.click(button=button, coords=(adj_x, adj_y))
            return {"status": "success", "message": f"Clicked ({button}) at ({x}, {y}) [Scaled: {adj_x}, {adj_y}]"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def execute_right_click(self, x: int, y: int) -> dict:
        """Convenience wrapper for right-click."""
        return self.execute_click(x, y, button="right")

    def execute_type(self, text: str) -> dict:
        """
        Executes keyboard input safely after whitelist and destructive text checks.
        """
        allowed, active_title = safety_monitor.check_app_whitelist()
        if not allowed:
            return {"status": "error", "message": f"Active window '{active_title}' is not in whitelist."}

        if not safety_monitor.check_destructive_text(text):
            return {"status": "error", "message": f"Destructive text pattern blocked: '{text}'"}

        try:
            self.keyboard.send_keys(text, with_spaces=True)
            return {"status": "success", "message": f"Typed: '{text}'"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def execute_hotkey(self, keys: str) -> dict:
        """
        Sends a hotkey (e.g. '^s' for Ctrl+S, '%{F4}' for Alt+F4).
        Hotkeys bypass the destructive-text check — they are intentional by design.
        """
        allowed, active_title = safety_monitor.check_app_whitelist()
        if not allowed:
            return {"status": "error", "message": f"Active window '{active_title}' is not in whitelist."}
        try:
            self.keyboard.send_keys(keys)
            return {"status": "success", "message": f"Hotkey sent: '{keys}'"}
        except Exception as e:
            return {"status": "error", "message": str(e)}


action_engine = ActionEngine()
