"""
preflight.py — Pre-Execution Safety & Sanity Check
────────────────────────────────────────────────────
Run this BEFORE starting the orchestrator to confirm every layer is healthy.
Nothing is executed on-screen. No API tokens are consumed (except one tiny
text-only ping to validate the API key).

Usage:
    python preflight.py

All checks must show [PASS] before running the orchestrator.
"""

import sys
import os
import json
import pathlib
import importlib

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR    = pathlib.Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"

PASS  = "  [PASS]"
FAIL  = "  [FAIL]"
WARN  = "  [WARN]"
INFO  = "  [INFO]"

failures = []
warnings = []

def ok(label, detail=""):
    msg = f"{PASS} {label}"
    if detail:
        msg += f"  ←  {detail}"
    print(msg)

def fail(label, detail=""):
    msg = f"{FAIL} {label}"
    if detail:
        msg += f"\n         {detail}"
    print(msg)
    failures.append(label)

def warn(label, detail=""):
    msg = f"{WARN} {label}"
    if detail:
        msg += f"\n         {detail}"
    print(msg)
    warnings.append(label)

def info(label):
    print(f"{INFO} {label}")

def section(title):
    print()
    print(f"  {'─' * 56}")
    print(f"  {title}")
    print(f"  {'─' * 56}")


# ── 1. CONFIG FILE ─────────────────────────────────────────────────────────────
section("1 / 8  Config File")

if not CONFIG_PATH.exists():
    fail("config.json not found", f"Expected at: {CONFIG_PATH}")
    print("\n  ❌  CRITICAL: Cannot continue without config.json. Restore it from template.")
    sys.exit(1)

try:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)
    ok("config.json parses as valid JSON")
except json.JSONDecodeError as e:
    fail("config.json has a JSON syntax error", str(e))
    sys.exit(1)


# ── 2. PROVIDER & MODEL ────────────────────────────────────────────────────────
section("2 / 8  Provider & Model")

provider = cfg.get("vlm", {}).get("provider", "")
if not provider:
    fail("vlm.provider is missing or empty")
else:
    ok(f"Provider set", provider)

valid_providers = ["gemini", "openai", "claude"]
if provider not in valid_providers:
    fail(f"'{provider}' is not a recognised provider", f"Valid: {valid_providers}")

model = cfg.get("vlm", {}).get(provider, {}).get("model", "")
if not model:
    fail(f"vlm.{provider}.model is missing or empty")
else:
    ok(f"Model set", model)

deprecated = cfg.get("vlm", {}).get(provider, {}).get("_deprecated_do_not_use", [])
if model in deprecated:
    fail(f"Model '{model}' is DEPRECATED", "Pick a current model from _model_options in config.json")
else:
    ok(f"Model is not deprecated")


# ── 3. API KEY ────────────────────────────────────────────────────────────────
section("3 / 8  API Key")

ENV_VARS = {
    "gemini": "GOOGLE_API_KEY",
    "openai": "OPENAI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
}

# Check config.json first
api_key = cfg.get("vlm", {}).get(provider, {}).get("api_key", "").strip()
key_source = "config.json"

if not api_key:
    # Fall back to environment variable
    env_name = ENV_VARS.get(provider, "")
    api_key  = os.environ.get(env_name, "").strip()
    key_source = f"env var {env_name}"

if not api_key:
    fail(
        f"No API key found for '{provider}'",
        f"Open config.json → vlm → {provider} → api_key  and paste your key."
    )
else:
    # Show only first/last 4 chars for security
    masked = api_key[:6] + "..." + api_key[-4:]
    ok(f"API key found", f"{masked}  (from {key_source})")


# ── 4. PYTHON PACKAGES ────────────────────────────────────────────────────────
section("4 / 8  Python Packages")

REQUIRED_ALWAYS = {
    "fastapi":      "Core API framework",
    "uvicorn":      "ASGI server",
    "mss":          "Screen capture",
    "pywinauto":    "Windows UI control",
    "pygetwindow":  "Window detection",
    "PIL":          "Screenshot resizing (Pillow)",
    "requests":     "HTTP client",
    "pydantic":     "Request validation",
}

PROVIDER_PACKAGES = {
    "gemini": {"google.genai": "Gemini Vision SDK (google-genai)"},
    "openai": {"openai":       "OpenAI SDK"},
    "claude": {"anthropic":    "Anthropic SDK"},
}

all_ok = True
for pkg, desc in REQUIRED_ALWAYS.items():
    try:
        importlib.import_module(pkg)
        ok(f"{pkg}", desc)
    except ImportError:
        fail(f"{pkg} not installed", f"Run: python -m pip install {pkg.lower()}")
        all_ok = False

for pkg, desc in PROVIDER_PACKAGES.get(provider, {}).items():
    try:
        importlib.import_module(pkg)
        ok(f"{pkg}", f"{desc}  [active provider]")
    except ImportError:
        fail(f"{pkg} not installed", f"Run: python -m pip install {pkg.split('.')[0]}")
        all_ok = False


# ── 5. ENGINE SERVER ──────────────────────────────────────────────────────────
section("5 / 8  Execution Engine Server")

engine_url = cfg.get("orchestrator", {}).get("engine_url", "http://127.0.0.1:8000")
try:
    import requests as http
    resp = http.get(f"{engine_url}/health", timeout=4)
    if resp.status_code == 200:
        health = resp.json()
        ok(f"Server reachable at {engine_url}")
        ok(f"Engine version",  health.get("version", "unknown"))
        ok(f"DPI scale factor", str(health.get("dpi_scaling_factor", "?")))
    else:
        fail(f"Server responded with HTTP {resp.status_code}")
except Exception as e:
    fail(f"Cannot reach server at {engine_url}",
         "Start it first:  run_server.bat  (in a separate window)")

# ── 6. SCREENSHOT ─────────────────────────────────────────────────────────────
section("6 / 8  Screenshot Capture")

try:
    resp = http.get(f"{engine_url}/screenshot", timeout=10)
    if resp.status_code == 200:
        b64 = resp.json().get("image_base64", "")
        size_kb = len(b64) * 3 // 4 // 1024
        ok(f"Screenshot captured", f"{size_kb} KB raw PNG")

        # Test resize
        try:
            import base64
            from io import BytesIO
            from PIL import Image
            img = Image.open(BytesIO(base64.b64decode(b64)))
            ok(f"Screenshot dimensions", f"{img.width}×{img.height}px")
        except Exception as e:
            warn("Could not decode screenshot for size check", str(e))

        # Test disk write
        test_path = BASE_DIR / "screenshots" / "_preflight_test.png"
        test_path.parent.mkdir(parents=True, exist_ok=True)
        with open(test_path, "wb") as f:
            f.write(base64.b64decode(b64))
        ok(f"Screenshots folder writable", str(test_path.parent))
        test_path.unlink()  # clean up test file
    else:
        fail(f"Screenshot endpoint returned HTTP {resp.status_code}")
except Exception as e:
    fail("Screenshot capture failed", str(e))


# ── 7. SAFETY CONFIG ──────────────────────────────────────────────────────────
section("7 / 8  Safety Configuration")

try:
    resp = http.get(f"{engine_url}/whitelist", timeout=4)
    whitelist = resp.json().get("whitelist", [])
    ok(f"Whitelist loaded", f"{len(whitelist)} entries")

    required_for_test = ["Notepad"]
    for entry in required_for_test:
        if any(entry.lower() in w.lower() for w in whitelist):
            ok(f"'{entry}' in whitelist")
        else:
            warn(f"'{entry}' not in whitelist — test scenario may be blocked",
                 f"Add it via POST /whitelist/add or in safety.py")
except Exception as e:
    warn("Could not read whitelist", str(e))


# ── 8. VLM API KEY VALIDATION ─────────────────────────────────────────────────
section("8 / 8  VLM API Key Validation (text-only ping — no image, minimal cost)")

if api_key and provider == "gemini":
    try:
        from google import genai as _genai   # type: ignore
        _client = _genai.Client(api_key=api_key)
        _resp = _client.models.generate_content(
            model=model,
            contents="Reply with exactly the word: OK",
        )
        reply = _resp.text.strip()
        if "ok" in reply.lower():
            ok("Gemini API key is valid — model responded", f"Reply: '{reply}'")
        else:
            warn("Gemini responded but unexpectedly", f"Reply: '{reply}'")
    except Exception as e:
        fail("Gemini API call failed", str(e))

elif api_key and provider == "openai":
    try:
        from openai import OpenAI  # type: ignore
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=5,
        )
        reply = response.choices[0].message.content.strip()
        if "ok" in reply.lower():
            ok("OpenAI API key is valid", f"Reply: '{reply}'")
        else:
            warn("OpenAI responded unexpectedly", f"Reply: '{reply}'")
    except Exception as e:
        fail("OpenAI API call failed", str(e))

elif api_key and provider == "claude":
    try:
        import anthropic  # type: ignore
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model, max_tokens=5,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}]
        )
        reply = response.content[0].text.strip()
        if "ok" in reply.lower():
            ok("Anthropic API key is valid", f"Reply: '{reply}'")
        else:
            warn("Anthropic responded unexpectedly", f"Reply: '{reply}'")
    except Exception as e:
        fail("Anthropic API call failed", str(e))

else:
    warn("Skipping API validation — no key found")


# ── SUMMARY ───────────────────────────────────────────────────────────────────
print()
print("  " + "═" * 58)
print("  PREFLIGHT SUMMARY")
print("  " + "═" * 58)

if not failures and not warnings:
    print("  ✅  ALL CHECKS PASSED — System is ready.")
    print()
    print("  TEST SCENARIO:")
    print("   1. Open Notepad manually (Win+R → notepad → Enter)")
    print("   2. Run: python orchestrator.py \"Notepad is open.")
    print("      Type 'Visual AI Test written by Gemini' into it")
    print("      then save with Ctrl+S then close Notepad\"")
    print()
    print("   The VLM will VISUALLY look at the screen, find the")
    print("   text area, determine its coordinates, and interact.")
    print("   Screenshots saved to: screenshots/run_YYYYMMDD_HHMMSS/")

elif failures:
    print(f"  ❌  {len(failures)} FAILURE(S) — Fix these before running:\n")
    for f in failures:
        print(f"    • {f}")
    if warnings:
        print(f"\n  ⚠️  {len(warnings)} WARNING(S):\n")
        for w in warnings:
            print(f"    • {w}")
    print()
    print("  Fix all failures then run preflight.py again.")

else:
    print(f"  ⚠️  {len(warnings)} WARNING(S) — Review before running:\n")
    for w in warnings:
        print(f"    • {w}")
    print()
    print("  Warnings are non-blocking. You may proceed with caution.")

print("  " + "═" * 58)
print()
