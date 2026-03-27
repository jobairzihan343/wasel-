import json
import os
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(BASE_DIR, "commands.json")

# ==============================
# 📂 LOAD / SAVE
# ==============================

def load_commands():
    try:
        if not os.path.exists(MEMORY_FILE):
            return {}
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("Load error:", e)
        return {}


def save_commands(commands):
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(commands, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print("Save error:", e)


# ==============================
# ➕ SAVE COMMAND
# ==============================

def add_command(name: str, steps: list) -> str:
    """
    Save a shortcut.
    name  → shortcut trigger word/phrase  (e.g. "open my web")
    steps → list of action strings        (e.g. ["open_start_menu", "open_chrome", ...])
    """
    try:
        commands = load_commands()
        if not isinstance(steps, list):
            steps = [str(steps)]
        commands[name.strip().lower()] = steps
        save_commands(commands)
        return f"✅ '{name}' shortcut saved with {len(steps)} steps!"
    except Exception as e:
        return f"❌ Error saving: {str(e)}"


# ==============================
# ▶ RUN COMMAND
# ==============================

async def run_command(name: str) -> str:
    """
    Execute a saved shortcut by name.
    Each step string maps to a real tool/action.
    """
    try:
        import pyautogui
        pyautogui.FAILSAFE = False

        commands = load_commands()
        key = name.strip().lower()

        if key not in commands:
            # fuzzy match attempt
            matches = [k for k in commands if key in k or k in key]
            if matches:
                key = matches[0]
            else:
                return f"❌ '{name}' command not found. Saved commands: {list(commands.keys())}"

        steps = commands[key]
        results = []

        for step in steps:
            step = step.strip().lower()
            await asyncio.sleep(0.5)   # small delay between steps

            # ── Start Menu ──────────────────────────────────────
            if step in ("open_start_menu", "open start menu", "start menu"):
                pyautogui.hotkey("win")
                await asyncio.sleep(0.8)
                result = "✅ Start Menu opened"

            # ── Open Chrome ──────────────────────────────────────
            elif step in ("open_chrome", "open chrome"):
                pyautogui.hotkey("win")
                await asyncio.sleep(0.8)
                pyautogui.write("chrome", interval=0.05)
                await asyncio.sleep(0.5)
                pyautogui.press("enter")
                await asyncio.sleep(1.5)
                result = "✅ Chrome opened"

            # ── New Tab ──────────────────────────────────────────
            elif step in ("open_new_tab", "new_tab", "open new tab", "new tab"):
                pyautogui.hotkey("ctrl", "t")
                await asyncio.sleep(0.5)
                result = "✅ New tab opened"

            # ── Close Tab ────────────────────────────────────────
            elif step in ("close_tab", "close tab"):
                pyautogui.hotkey("ctrl", "w")
                await asyncio.sleep(0.3)
                result = "✅ Tab closed"

            # ── Press Enter ──────────────────────────────────────
            elif step in ("press_enter", "press enter", "enter"):
                pyautogui.press("enter")
                result = "✅ Enter pressed"

            # ── Press Escape ─────────────────────────────────────
            elif step in ("press_escape", "press esc", "escape", "esc"):
                pyautogui.press("esc")
                result = "✅ Esc pressed"

            # ── Go Back (browser) ────────────────────────────────
            elif step in ("go_back", "go back", "browser back"):
                pyautogui.hotkey("alt", "left")
                result = "✅ Go back"

            # ── Refresh ──────────────────────────────────────────
            elif step in ("refresh", "reload", "f5"):
                pyautogui.press("f5")
                result = "✅ Refreshed"

            # ── Minimize window ──────────────────────────────────
            elif step in ("minimize", "minimize window"):
                pyautogui.hotkey("win", "down")
                result = "✅ Window minimized"

            # ── Maximize window ──────────────────────────────────
            elif step in ("maximize", "maximize window"):
                pyautogui.hotkey("win", "up")
                result = "✅ Window maximized"

            # ── Screenshot ───────────────────────────────────────
            elif step in ("screenshot", "take screenshot"):
                pyautogui.hotkey("win", "shift", "s")
                result = "✅ Screenshot tool opened"

            # ── Volume Up ────────────────────────────────────────
            elif step in ("volume_up", "volume up"):
                pyautogui.press("volumeup")
                result = "✅ Volume up"

            # ── Volume Down ──────────────────────────────────────
            elif step in ("volume_down", "volume down"):
                pyautogui.press("volumedown")
                result = "✅ Volume down"

            # ── Mute ─────────────────────────────────────────────
            elif step in ("mute", "volume_mute"):
                pyautogui.press("volumemute")
                result = "✅ Muted"

            # ── type:<text> ──────────────────────────────────────
            elif step.startswith("type:"):
                text = step[5:].strip()
                import pyperclip
                pyperclip.copy(text)
                pyautogui.hotkey("ctrl", "v")
                await asyncio.sleep(0.3)
                result = f"✅ Typed: {text}"

            # ── open_url:<url> ───────────────────────────────────
            elif step.startswith("open_url:"):
                url = step[9:].strip()
                import pyperclip
                pyperclip.copy(url)
                pyautogui.hotkey("ctrl", "l")
                await asyncio.sleep(0.3)
                pyautogui.hotkey("ctrl", "v")
                await asyncio.sleep(0.2)
                pyautogui.press("enter")
                await asyncio.sleep(1.0)
                result = f"✅ Opened URL: {url}"

            # ── open_app:<appname> ───────────────────────────────
            elif step.startswith("open_app:"):
                app = step[9:].strip()
                pyautogui.hotkey("win")
                await asyncio.sleep(0.8)
                pyautogui.write(app, interval=0.05)
                await asyncio.sleep(0.5)
                pyautogui.press("enter")
                await asyncio.sleep(1.5)
                result = f"✅ Opened app: {app}"

            # ── wait:<seconds> ───────────────────────────────────
            elif step.startswith("wait:"):
                secs = float(step[5:].strip())
                await asyncio.sleep(secs)
                result = f"✅ Waited {secs}s"

            # ── hotkey:<key1>+<key2> ─────────────────────────────
            elif step.startswith("hotkey:"):
                keys = step[7:].strip().split("+")
                pyautogui.hotkey(*keys)
                result = f"✅ Hotkey: {'+'.join(keys)}"

            # ── click_mouse ──────────────────────────────────────
            elif step in ("click", "click_mouse", "left click"):
                pyautogui.click()
                result = "✅ Mouse clicked"

            # ── right_click ──────────────────────────────────────
            elif step in ("right_click", "right click"):
                pyautogui.rightClick()
                result = "✅ Right clicked"

            # ── Unknown step ─────────────────────────────────────
            else:
                result = f"⚠️ Unknown step: '{step}' — skipped"

            results.append(result)
            print(f"  Step: {step} → {result}")

        return f"✅ '{key}' completed! Steps: {len(results)}"

    except Exception as e:
        return f"❌ Error running '{name}': {str(e)}"


# ==============================
# 📋 LIST ALL COMMANDS
# ==============================

def list_commands() -> str:
    commands = load_commands()
    if not commands:
        return "❌ No shortcuts saved yet."
    lines = [f"📋 Saved shortcuts ({len(commands)}):"]
    for name, steps in commands.items():
        lines.append(f"  • '{name}' → {len(steps)} steps")
    return "\n".join(lines)


# ==============================
# 🗑️ DELETE COMMAND
# ==============================

def delete_command(name: str) -> str:
    commands = load_commands()
    key = name.strip().lower()
    if key not in commands:
        return f"❌ '{name}' not found."
    del commands[key]
    save_commands(commands)
    return f"✅ '{name}' deleted."