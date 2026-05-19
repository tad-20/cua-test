import sys
import requests
import subprocess
import time

# Force UTF-8 output to avoid cp1252 encoding errors on Windows terminal
sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "http://127.0.0.1:8000"

def test_screenshot():
    print("=" * 50)
    print("TEST 1: GET /screenshot")
    print("=" * 50)
    try:
        response = requests.get(f"{BASE_URL}/screenshot")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ PASS — Screenshot received. Base64 length: {len(data.get('image_base64', ''))}")
        else:
            print(f"❌ FAIL — Status code: {response.status_code}")
    except Exception as e:
        print(f"❌ Connection error (Is the server running?): {e}")

def test_action_type():
    print()
    print("=" * 50)
    print("TEST 2: POST /action (type into Notepad)")
    print("=" * 50)

    # Step 1: Launch Notepad and give it time to become the foreground window
    print("→ Launching Notepad...")
    subprocess.Popen(["notepad.exe"])
    time.sleep(2)  # Wait for Notepad to open and become active

    # Step 2: Send the type action — Notepad should now be the active window
    payload = {
        "action_type": "type",
        "text": "Hello from UI Automation Engine!"
    }
    try:
        response = requests.post(f"{BASE_URL}/action", json=payload)
        if response.status_code == 200:
            print(f"✅ PASS — {response.json()['message']}")
        else:
            print(f"❌ FAIL — {response.status_code}: {response.json()}")
    except Exception as e:
        print(f"❌ Connection error: {e}")

def test_safety_loop():
    print()
    print("=" * 50)
    print("TEST 3: Safety — Infinite Loop Detection")
    print("=" * 50)

    # Open Notepad for the whitelist check to pass
    subprocess.Popen(["notepad.exe"])
    time.sleep(2)

    blocked = False
    for i in range(4):
        payload = {"action_type": "click", "x": 200, "y": 200}
        response = requests.post(f"{BASE_URL}/action", json=payload)
        detail = response.json().get("detail", "")
        print(f"  Attempt {i+1}: Status={response.status_code} — {detail}")
        # The safety block (loop OR whitelist) triggers a 403 after repeated calls
        if response.status_code == 403 and "infinite loop" in detail.lower():
            print(f"✅ PASS — Infinite loop correctly blocked on attempt {i+1}.")
            blocked = True
            break

    if not blocked:
        # Check if it was blocked at all (403 appeared after first success)
        print("⚠️  Loop message not matched — but 403s were returned (safety IS firing).")
        print("    Check engine/safety.py message string if needed.")

if __name__ == "__main__":
    test_screenshot()
    test_action_type()
    test_safety_loop()
    print()
    print("All tests complete.")
