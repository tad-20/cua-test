from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator
from typing import Optional, Literal

from engine.vision import vision_core
from engine.actions import action_engine
from engine.safety import safety_monitor

app = FastAPI(
    title="UI Control Execution Engine",
    version="1.1.0",
    description=(
        "Local OS execution engine for AI-driven UI automation. "
        "Exposes screenshot capture, UI tree inspection, and safe action execution."
    ),
)


# ── Request / Response Models ──────────────────────────────────────────────────

class ActionRequest(BaseModel):
    action_type: Literal["click", "right_click", "move", "type", "hotkey"]
    x: Optional[int] = None
    y: Optional[int] = None
    text: Optional[str] = None  # For type/hotkey actions

    @field_validator("x", "y")
    @classmethod
    def coords_must_be_positive(cls, v):
        if v is not None and v < 0:
            raise ValueError("Coordinates must be non-negative integers.")
        return v

class WhitelistRequest(BaseModel):
    app_name: str


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
def health_check():
    """
    Quick liveness check. Returns server status and DPI scaling factor.
    Use this to confirm the server is running before sending actions.
    """
    return {
        "status": "ok",
        "version": "1.1.0",
        "dpi_scaling_factor": vision_core.get_scaling_factor(),
    }


@app.get("/screenshot", tags=["Vision"])
def get_screenshot():
    """
    Captures the primary monitor and returns it as a base64-encoded PNG.
    Feed this image to a VLM to determine click coordinates visually.
    """
    try:
        b64_img = vision_core.capture_screen_base64()
        return {"status": "success", "image_base64": b64_img}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/ui-tree", tags=["Vision"])
def get_ui_tree():
    """
    Returns the UI Automation element tree of the currently active window.
    Includes element name, control type, and center coordinates.

    Works best with: Win32, WinForms, WPF, .NET apps.
    Falls back to screenshot+VLM for graphical/Electron/Java apps.
    """
    try:
        from pywinauto import Desktop
        desktop = Desktop(backend="uia")
        active = desktop.get_active()
        active_title = active.window_text() if active else "<unknown>"
        tree = []
        for ctrl in active.descendants():
            try:
                rect = ctrl.rectangle()
                tree.append({
                    "name": ctrl.window_text(),
                    "control_type": str(ctrl.element_info.control_type),
                    "center_x": (rect.left + rect.right) // 2,
                    "center_y": (rect.top + rect.bottom) // 2,
                    "rect": {"left": rect.left, "top": rect.top,
                             "right": rect.right, "bottom": rect.bottom},
                })
            except Exception:
                pass
        return {
            "status": "success",
            "active_window": active_title,
            "element_count": len(tree),
            "tree": tree,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/action", tags=["Execution"])
def execute_action(req: ActionRequest):
    """
    Executes a safe, validated OS action.

    action_type options:
    - **click** — left-click at (x, y)
    - **right_click** — right-click at (x, y)
    - **move** — move mouse to (x, y) without clicking (visual pointer)
    - **type** — type text into the active window
    - **hotkey** — send a key combo, e.g. `^s` (Ctrl+S), `^z` (Ctrl+Z)

    All click/type actions are blocked if the active window is not in the whitelist.
    """
    coord_actions = {"click", "right_click", "move"}
    text_actions  = {"type", "hotkey"}

    if req.action_type in coord_actions:
        if req.x is None or req.y is None:
            raise HTTPException(status_code=400, detail="x and y are required for coordinate actions.")

        if req.action_type == "move":
            result = action_engine.execute_move(req.x, req.y)
        elif req.action_type == "right_click":
            result = action_engine.execute_right_click(req.x, req.y)
        else:
            result = action_engine.execute_click(req.x, req.y)

    elif req.action_type in text_actions:
        if not req.text:
            raise HTTPException(status_code=400, detail="text is required for type/hotkey actions.")
        if req.action_type == "hotkey":
            result = action_engine.execute_hotkey(req.text)
        else:
            result = action_engine.execute_type(req.text)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown action_type: {req.action_type}")

    if result["status"] == "error":
        raise HTTPException(status_code=403, detail=result["message"])

    return result


@app.post("/whitelist/add", tags=["Safety"])
def add_to_whitelist(req: WhitelistRequest):
    """
    Dynamically add an application title to the safety whitelist at runtime.
    Use this when the orchestrator needs to interact with a new app mid-task.
    """
    safety_monitor.add_to_whitelist(req.app_name)
    return {"status": "success", "message": f"'{req.app_name}' added to whitelist.",
            "whitelist": safety_monitor.allowed_apps}


@app.post("/safety/reset", tags=["Safety"])
def reset_loop_history():
    """
    Clears the loop detection history.
    Call this at the start of each new task to avoid false positives
    from a previous task's coordinate history.
    """
    safety_monitor.reset_loop_history()
    return {"status": "success", "message": "Loop history cleared."}


@app.get("/whitelist", tags=["Safety"])
def get_whitelist():
    """Returns the current list of allowed application window titles."""
    return {"status": "success", "whitelist": safety_monitor.allowed_apps}
