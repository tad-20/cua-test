"""
orchestrator.py — Phase 2: Visual AI Orchestration Loop
────────────────────────────────────────────────────────
Connects a Vision Language Model (VLM) to the local execution engine
to create the full AI-sees-and-clicks loop:

    1. Capture screenshot  →  GET /screenshot
    2. Resize to save cost →  max_width from config.json (default 1280px)
    3. Send to VLM         →  "What should I click/type to complete: <task>?"
    4. VLM responds        →  {"action_type": "click", "x": 320, "y": 415}
    5. Execute action      →  POST /action
    6. Repeat until task done or max_steps reached

CONFIGURATION:
    Edit config.json — no code changes needed.
    config.json key:  vlm.provider = "gemini" | "openai" | "claude"

API KEYS (never put in code — use environment variables):
    set GOOGLE_API_KEY=your_key_here      ← for Gemini
    set OPENAI_API_KEY=your_key_here      ← for OpenAI
    set ANTHROPIC_API_KEY=your_key_here   ← for Claude

USAGE:
    python orchestrator.py "Open Notepad and type Hello World"
"""

import sys
import os
import re
import json
import time
import base64
import pathlib
import requests as http
from io import BytesIO

sys.stdout.reconfigure(encoding="utf-8")


# ── LOAD CONFIG ────────────────────────────────────────────────────────────────
_CONFIG_PATH = pathlib.Path(__file__).parent / "config.json"

def _load_config() -> dict:
    if not _CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"config.json not found at {_CONFIG_PATH}.\n"
            "Please restore it from the project template."
        )
    with open(_CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)

_cfg = _load_config()

# ── RESOLVED SETTINGS ─────────────────────────────────────────────────────────
ENGINE_URL      = _cfg["orchestrator"]["engine_url"]
VLM_PROVIDER    = _cfg["vlm"]["provider"]
VLM_MODEL       = _cfg["vlm"][VLM_PROVIDER]["model"]
MAX_STEPS       = _cfg["orchestrator"]["max_steps"]
STEP_PAUSE      = _cfg["orchestrator"]["step_pause_seconds"]
IMAGE_MAX_WIDTH = _cfg["vlm"].get("image_max_width", 1280)   # Cost guard
MAX_CONSEC_ERR  = 3   # Abort after N consecutive safety blocks


# ── SYSTEM PROMPT ──────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """
You are a UI automation agent controlling a Windows 10 desktop.
You are given a screenshot of the current screen and a task to complete.
You must respond with a SINGLE JSON object describing the next action.

RULES:
1. Analyze the screenshot carefully before deciding — do not guess coordinates.
2. Respond ONLY with valid JSON. No markdown, no explanation outside the JSON.
3. Valid action_type values: "click", "right_click", "move", "type", "hotkey", "done"
4. Respond with "done" ONLY when the task is fully and verifiably complete.
5. Use "move" before "click" to visually highlight the target for the audience.
6. Hotkey notation (pywinauto): ^s=Ctrl+S, ^z=Ctrl+Z, {ENTER}=Enter, %{F4}=Alt+F4
7. If a previous action was BLOCKED, choose a different approach — do not retry the same action.
8. Coordinates (x, y) refer to the resized screenshot you receive, not the raw screen.

RESPONSE FORMAT (always include all fields, use null when not applicable):
{
    "action_type": "click",
    "x": 320,
    "y": 415,
    "text": null,
    "reason": "Clicking the Open button in the toolbar"
}
""".strip()


# ── SCREENSHOT UTILS ───────────────────────────────────────────────────────────

def resize_screenshot(b64_str: str, max_width: int = IMAGE_MAX_WIDTH) -> tuple[str, tuple]:
    """
    Resizes the screenshot to max_width pixels wide (preserving aspect ratio).
    Returns (resized_b64, (original_w, original_h, new_w, new_h)).

    This is critical for cost control — a full 1080p PNG is ~3MB per step.
    At 1280px wide, it drops to ~400KB while remaining fully readable for VLMs.
    """
    try:
        from PIL import Image
    except ImportError:
        # Pillow not available — send raw (works but costs more)
        return b64_str, (0, 0, 0, 0)

    img_bytes = base64.b64decode(b64_str)
    img = Image.open(BytesIO(img_bytes))
    orig_size = (img.width, img.height)

    if img.width > max_width:
        ratio    = max_width / img.width
        new_size = (max_width, int(img.height * ratio))
        img      = img.resize(new_size, Image.LANCZOS)
    else:
        new_size = orig_size

    buffered = BytesIO()
    img.save(buffered, format="PNG", optimize=True)
    resized_b64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
    return resized_b64, (*orig_size, *new_size)


def save_screenshot(b64_str: str, run_dir: pathlib.Path, step: int, label: str = "") -> pathlib.Path:
    """
    Decodes a base64 PNG and saves it to run_dir/step_NN_label.png.
    This creates a permanent visual proof of what was sent to the VLM at each step.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_{label}" if label else ""
    filepath = run_dir / f"step_{step:02d}{suffix}.png"
    with open(filepath, "wb") as f:
        f.write(base64.b64decode(b64_str))
    return filepath


# ── JSON PARSING ───────────────────────────────────────────────────────────────

def _parse_vlm_json(raw: str) -> dict:
    """
    Robustly parses VLM response text into a dict.
    Handles markdown code fences (```json ... ```) that some models include
    despite being told not to, and strips stray whitespace.
    Uses regex to avoid fragile string splitting on ```.
    """
    raw = raw.strip()
    # Remove opening fence  (```json or ```)
    raw = re.sub(r'^```(?:json)?\s*\n?', '', raw, flags=re.IGNORECASE)
    # Remove closing fence
    raw = re.sub(r'\n?```\s*$', '', raw)
    return json.loads(raw.strip())


# ── VLM ADAPTERS ───────────────────────────────────────────────────────────────

# ── API KEY HELPER ────────────────────────────────────────────────────────────

def _get_api_key(provider: str) -> str:
    """
    Looks up the API key for the given provider.
    Priority order:
      1. config.json  vlm.<provider>.api_key  (paste key directly here)
      2. Environment variable (GOOGLE_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY)
    """
    env_names = {
        "gemini": "GOOGLE_API_KEY",
        "openai": "OPENAI_API_KEY",
        "claude": "ANTHROPIC_API_KEY",
    }

    # Check config.json first
    key = _cfg["vlm"].get(provider, {}).get("api_key", "").strip()
    if key:
        return key

    # Fall back to environment variable
    env_name = env_names.get(provider, "")
    key = os.environ.get(env_name, "").strip()
    if key:
        return key

    raise RuntimeError(
        f"No API key found for provider '{provider}'.\n"
        f"  Option 1 (easiest): Open config.json and paste your key into:\n"
        f"      vlm → {provider} → api_key\n"
        f"  Option 2: Set environment variable: set {env_names.get(provider)}=your_key\n"
        f"  Get a key at: {_cfg['vlm'].get(provider, {}).get('_api_key_help', '')}"
    )


def call_gemini(screenshot_b64: str, task: str, history: list) -> dict:
    """
    Calls Google Gemini Vision API using the new google-genai SDK.
    Migration from deprecated google-generativeai to google.genai (May 2026).
    """
    try:
        from google import genai          # type: ignore  # pip install google-genai
        from google.genai import types    # type: ignore
    except ImportError:
        raise RuntimeError(
            "google-genai is not installed.\n"
            "Run: python -m pip install google-genai\n"
            "(Note: the OLD google-generativeai package is deprecated — use google-genai)"
        )

    api_key = _get_api_key("gemini")
    client  = genai.Client(api_key=api_key)

    history_text = _build_history_text(history)
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"CURRENT TASK: {task}"
        f"{history_text}\n\n"
        "Respond with the next JSON action only."
    )

    response = client.models.generate_content(
        model=VLM_MODEL,
        contents=[
            types.Part.from_bytes(
                data=base64.b64decode(screenshot_b64),
                mime_type="image/png",
            ),
            prompt,
        ],
    )
    return _parse_vlm_json(response.text)


def call_openai(screenshot_b64: str, task: str, history: list) -> dict:
    """Calls OpenAI GPT-4o Vision API."""
    try:
        from openai import OpenAI  # type: ignore  # pip install openai
    except ImportError:
        raise RuntimeError(
            "openai is not installed.\n"
            "Run: python -m pip install openai"
        )

    api_key = _get_api_key("openai")

    # Image detail level: "auto" is cheaper, "high" is more accurate but expensive
    # Configurable in config.json under vlm.openai.image_detail
    image_detail = _cfg["vlm"]["openai"].get("image_detail", "auto")

    client = OpenAI(api_key=api_key)
    history_text = _build_history_text(history)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"CURRENT TASK: {task}{history_text}\n\n"
                        "Respond with the next JSON action only."
                    ),
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{screenshot_b64}",
                        "detail": image_detail,
                    },
                },
            ],
        },
    ]

    response = client.chat.completions.create(
        model=VLM_MODEL,
        messages=messages,
        max_tokens=300,
    )
    return _parse_vlm_json(response.choices[0].message.content)


def _build_history_text(history: list) -> str:
    if not history:
        return ""
    lines = "\n".join(
        f"  Step {i+1}: {json.dumps(a)}" for i, a in enumerate(history)
    )
    return f"\n\nPREVIOUS ACTIONS (for context):\n{lines}"


def call_claude(screenshot_b64: str, task: str, history: list) -> dict:
    """
    Calls Anthropic Claude Vision API.
    Claude receives base64 string directly (unlike Gemini which needs raw bytes).
    Claude 3.5 Sonnet is recommended — strong at spatial reasoning over screenshots.
    """
    try:
        import anthropic  # type: ignore  # pip install anthropic
    except ImportError:
        raise RuntimeError(
            "anthropic is not installed.\n"
            "Run: python -m pip install anthropic"
        )

    api_key = _get_api_key("claude")

    client = anthropic.Anthropic(api_key=api_key)
    history_text = _build_history_text(history)

    message = client.messages.create(
        model=VLM_MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": screenshot_b64,  # Claude takes base64 string directly
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            f"CURRENT TASK: {task}{history_text}\n\n"
                            "Respond with the next JSON action only."
                        ),
                    },
                ],
            }
        ],
    )
    return _parse_vlm_json(message.content[0].text)


def call_vlm(screenshot_b64: str, task: str, history: list) -> dict:
    """Dispatches to the configured VLM provider."""
    if VLM_PROVIDER == "gemini":
        return call_gemini(screenshot_b64, task, history)
    elif VLM_PROVIDER == "openai":
        return call_openai(screenshot_b64, task, history)
    elif VLM_PROVIDER == "claude":
        return call_claude(screenshot_b64, task, history)
    else:
        raise ValueError(
            f"Unknown VLM_PROVIDER: '{VLM_PROVIDER}' in config.json.\n"
            "Valid values: 'gemini', 'openai', 'claude'"
        )


# ── ENGINE HELPERS ─────────────────────────────────────────────────────────────

def engine_get(endpoint: str) -> dict:
    r = http.get(f"{ENGINE_URL}{endpoint}", timeout=15)
    r.raise_for_status()
    return r.json()

def engine_post(endpoint: str, payload: dict) -> dict:
    r = http.post(f"{ENGINE_URL}{endpoint}", json=payload, timeout=15)
    if r.status_code == 403:
        return {"status": "error", "detail": r.json().get("detail", "blocked")}
    r.raise_for_status()
    return r.json()


# ── MAIN ORCHESTRATION LOOP ────────────────────────────────────────────────────

def run(task: str):
    print()
    print("━" * 64)
    print(f"  UI AUTOMATION ORCHESTRATOR")
    print(f"  VLM   : {VLM_PROVIDER.upper()} / {VLM_MODEL}")
    print(f"  Task  : {task}")
    print(f"  Limit : {MAX_STEPS} steps  |  Image max-width: {IMAGE_MAX_WIDTH}px")
    print("━" * 64)

    # ── Create timestamped folder for this run's screenshots ──────────────────
    import datetime
    ts       = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir  = pathlib.Path(__file__).parent / "screenshots" / f"run_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)
    run_log  = []   # will be saved as JSON at the end
    print(f"  Screenshots → {run_dir}")

    # ── Pre-flight: confirm engine is alive ────────────────────────────────────
    try:
        health = engine_get("/health")
        print(f"  Engine: OK  |  DPI scale: {health['dpi_scaling_factor']}")
    except Exception as e:
        print(f"  ❌ Cannot reach execution engine at {ENGINE_URL}.")
        print(f"     Start it with: run_server.bat")
        print(f"     Error: {e}")
        sys.exit(1)

    # ── Reset loop-detection history for this fresh task ───────────────────────
    engine_post("/safety/reset", {})
    print("  Safety loop-history reset.")

    history       = []
    consec_errors = 0

    for step in range(1, MAX_STEPS + 1):
        print()
        print(f"  ── Step {step}/{MAX_STEPS} " + "─" * 44)

        # 1. Capture screenshot
        print("  [1/5] Capturing screenshot ...")
        try:
            screenshot_data = engine_get("/screenshot")
            raw_b64 = screenshot_data["image_base64"]
        except Exception as e:
            print(f"  ❌ Screenshot failed: {e}")
            break

        # 2. Resize to reduce API cost + save proof of what VLM will see
        resized_b64, sizes = resize_screenshot(raw_b64)
        orig_kb  = len(raw_b64) * 3 // 4 // 1024
        small_kb = len(resized_b64) * 3 // 4 // 1024
        if sizes[0]:
            print(f"  [2/5] Resized: {sizes[0]}×{sizes[1]} → {sizes[2]}×{sizes[3]}  "
                  f"({orig_kb}KB → {small_kb}KB  saved {orig_kb - small_kb}KB)")
        else:
            print(f"  [2/5] Screenshot: {orig_kb}KB (Pillow not available — no resize)")

        # Save the exact image that will be sent to the VLM — visual proof
        shot_path = save_screenshot(resized_b64, run_dir, step, "sent_to_vlm")
        print(f"        Saved: {shot_path.name}")

        # 3. Send to VLM
        print(f"  [3/5] Sending to {VLM_PROVIDER.upper()} ({VLM_MODEL}) ...")
        try:
            action = call_vlm(resized_b64, task, history)
        except json.JSONDecodeError as e:
            print(f"  ⚠️  VLM returned non-JSON. Raw response parsing failed: {e}")
            consec_errors += 1
            if consec_errors >= MAX_CONSEC_ERR:
                print(f"  ❌ {MAX_CONSEC_ERR} consecutive VLM errors — aborting.")
                break
            continue
        except Exception as e:
            print(f"  ❌ VLM call failed: {e}")
            break

        print(f"  [4/5] VLM decision:")
        print(f"        action : {action.get('action_type')}")
        if action.get("x") is not None:
            print(f"        coords : ({action.get('x')}, {action.get('y')})")
        if action.get("text"):
            print(f"        text   : {action.get('text')}")
        print(f"        reason : {action.get('reason', '—')}")

        # 4. Done?
        if action.get("action_type") == "done":
            print()
            print("  ✅ Task COMPLETE — VLM confirmed.")
            consec_errors = 0
            break

        # 5. Execute
        print(f"  [5/5] Executing ...")
        result = engine_post("/action", {
            "action_type": action.get("action_type"),
            "x": action.get("x"),
            "y": action.get("y"),
            "text": action.get("text"),
        })

        error_detail = result.get("detail") or result.get("message", "")
        is_error = result.get("status") == "error" or "detail" in result

        if is_error:
            consec_errors += 1
            print(f"  ⚠️  Blocked ({consec_errors}/{MAX_CONSEC_ERR}): {error_detail}")
            history.append({"action": action, "result": f"BLOCKED: {error_detail}"})

            if consec_errors >= MAX_CONSEC_ERR:
                print(f"  ❌ {MAX_CONSEC_ERR} consecutive blocks — aborting to prevent runaway.")
                break

            print("      Informing VLM and retrying with a fresh screenshot ...")
            time.sleep(STEP_PAUSE)
            continue   # Let VLM see the block reason and choose a different action
        else:
            consec_errors = 0
            print(f"  ✅ {result.get('message', 'OK')}")
            history.append({"action": action, "result": result.get("message", "ok")})

        time.sleep(STEP_PAUSE)
    else:
        print(f"\n  ⚠️  Reached MAX_STEPS ({MAX_STEPS}) without task completion.")

    print()
    print("━" * 64)
    print("  ORCHESTRATION COMPLETE")
    print(f"  Steps executed : {len(history)}")
    print(f"  VLM            : {VLM_PROVIDER.upper()} / {VLM_MODEL}")
    print("━" * 64)
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python orchestrator.py \"<task description>\"")
        print("Example: python orchestrator.py \"Open Notepad and type Hello World\"")
        sys.exit(1)

    task = " ".join(sys.argv[1:])
    run(task)
