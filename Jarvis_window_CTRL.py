# ==========================================
# Jarvis Window / System Control - UPDATED
# Start Menu দিয়ে যেকোনো app খুলতে পারে
# ==========================================

import os
import subprocess
import asyncio
import logging
import pyautogui
import time

# Optional fuzzy search
try:
    from fuzzywuzzy import process
except:
    process = None

# Optional LiveKit decorator
try:
    from livekit.agents import function_tool
except ImportError:
    def function_tool(func):
        return func

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Jarvis_PC_CTRL")

# ==========================================
# WINDOWS COMMON APP PATHS (fast open)
# ==========================================
WINDOWS_APP_PATHS = {
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "notepad": r"C:\Windows\system32\notepad.exe",
    "word": r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel": r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
    "powershell": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "cmd": "cmd.exe",
    "explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
    "control panel": "control.exe",
    "settings": "ms-settings:",
}


# ==========================================
# 🔍 START MENU দিয়ে যেকোনো APP খোলো
# ==========================================

async def open_via_start_menu(app_name: str) -> str:
    """
    Windows Start Menu তে গিয়ে app search করে open করে।
    pyperclip দিয়ে paste করে — Unicode/বাংলা সব কাজ করবে।
    """
    try:
        import pyperclip
        pyautogui.FAILSAFE = False

        # Step 1: Escape চাপো — যেকোনো open menu বন্ধ করো
        pyautogui.press("esc")
        time.sleep(0.3)

        # Step 2: Start Menu খোলো
        pyautogui.hotkey("win")
        time.sleep(1.2)  # Start Menu load হতে দাও

        # Step 3: Clipboard দিয়ে paste করো (pyautogui.write Unicode handle করে না)
        pyperclip.copy(app_name)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(1.0)  # Search result আসতে দাও

        # Step 4: Enter চাপো
        pyautogui.press("enter")
        time.sleep(0.5)

        logger.info(f"Start Menu দিয়ে খোলা হলো: {app_name}")
        return f"✅ '{app_name}' Start Menu থেকে খোলা হয়েছে।"

    except Exception as e:
        return f"❌ Start Menu error: {e}"


# ==========================================
# APP OPEN - SMART VERSION
# ==========================================

@function_tool
async def open_app(app_name: str) -> str:
    """
    যেকোনো app বা software খোলে।
    প্রথমে known path চেক করে, না পেলে Start Menu দিয়ে search করে খোলে।

    উদাহরণ:
    - "chrome" → Chrome browser
    - "vlc" → VLC media player
    - "discord" → Discord
    - "spotify" → Spotify
    - "vs code" → Visual Studio Code
    - "photoshop" → Adobe Photoshop
    - যেকোনো installed software এর নাম
    """
    try:
        app_lower = app_name.strip().lower()

        # ── Method 1: Known path থেকে direct open ──────────────
        if app_lower in WINDOWS_APP_PATHS:
            path = WINDOWS_APP_PATHS[app_lower]

            if path.startswith("ms-settings:"):
                subprocess.Popen(f"start {path}", shell=True)
                return f"✅ '{app_name}' খোলা হয়েছে।"

            if os.path.exists(path):
                subprocess.Popen(path, shell=True)
                logger.info(f"Direct path দিয়ে খোলা: {path}")
                return f"✅ '{app_name}' খোলা হয়েছে।"

        # ── Method 2: Windows shell দিয়ে চেষ্টা (calc, notepad ইত্যাদি) ──
        result = subprocess.run(
            f"where {app_lower}.exe",
            shell=True,
            capture_output=True,
            text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            exe_path = result.stdout.strip().split("\n")[0]
            subprocess.Popen(exe_path, shell=True)
            logger.info(f"'where' দিয়ে পাওয়া: {exe_path}")
            return f"✅ '{app_name}' খোলা হয়েছে।"

        # ── Method 3: Start Menu দিয়ে search করে open ──────────
        return await open_via_start_menu(app_name)

    except Exception as e:
        return f"❌ '{app_name}' খুলতে সমস্যা হয়েছে: {e}"


# ==========================================
# APP CLOSE
# ==========================================

@function_tool
async def close_app(app_name: str) -> str:
    """যেকোনো চলমান app বন্ধ করে।"""
    try:
        # .exe ছাড়া নাম দিলেও কাজ করবে
        name = app_name.lower().replace(".exe", "")
        subprocess.run(
            ["taskkill", "/im", f"{name}.exe", "/f"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return f"✅ '{app_name}' বন্ধ করা হয়েছে।"
    except Exception as e:
        return f"❌ Error closing app: {e}"


# ==========================================
# FOLDER / FILE
# ==========================================

@function_tool
async def folder_file(command: str) -> str:
    try:
        command = command.lower()

        if "open folder" in command:
            folder_name = command.replace("open folder", "").strip()
            path = os.path.join("D:/", folder_name)
            if os.path.exists(path):
                os.startfile(path)
                return f"✅ Folder '{folder_name}' খোলা হয়েছে।"
            else:
                return "❌ Folder পাওয়া যায়নি।"

        if os.path.exists(command):
            os.startfile(command)
            return f"✅ '{command}' খোলা হয়েছে।"

        return "❌ File/Folder পাওয়া যায়নি।"

    except Exception as e:
        return f"❌ Folder/File error: {e}"


# ==========================================
# WIFI CONTROL
# ==========================================

@function_tool
async def wifi_toggle(state: str) -> str:
    try:
        state = state.lower()
        if state == "off":
            subprocess.run(["netsh", "interface", "set", "interface", "Wi-Fi", "disable"])
            return "✅ WiFi বন্ধ করা হয়েছে।"
        elif state == "on":
            subprocess.run(["netsh", "interface", "set", "interface", "Wi-Fi", "enable"])
            return "✅ WiFi চালু করা হয়েছে।"
        return "❌ Invalid WiFi command"
    except Exception as e:
        return f"❌ WiFi error: {e}"


# ==========================================
# BLUETOOTH CONTROL
# ==========================================

@function_tool
async def bluetooth_toggle(state: str) -> str:
    try:
        state = state.lower()
        ps_cmd = f"""
        Get-PnpDevice -Class Bluetooth |
        Where-Object {{$_.Status -eq 'OK'}} |
        ForEach-Object {{
            {'Disable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false' if state=='off'
            else 'Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false'}
        }}
        """
        subprocess.run(["powershell", "-Command", ps_cmd])
        return f"✅ Bluetooth {'বন্ধ' if state=='off' else 'চালু'} করা হয়েছে।"
    except Exception as e:
        return f"❌ Bluetooth error: {e}"


# ==========================================
# AIRPLANE MODE
# ==========================================

@function_tool
async def airplane_mode_toggle(state: str) -> str:
    state = state.lower()
    if state not in ["on", "off"]:
        return "❌ Invalid Airplane command"
    return f"✈ Airplane mode {state} (simulation)"


# ==========================================
# SHUTDOWN / RESTART
# ==========================================

@function_tool
async def shutdown_pc(mode: str = "shutdown") -> str:
    try:
        if mode == "restart":
            subprocess.run("shutdown /r /t 0", shell=True)
            return "♻ PC restart হচ্ছে..."
        elif mode == "shutdown":
            subprocess.run("shutdown /s /t 0", shell=True)
            return "🛑 PC shutdown হচ্ছে..."
        return "❌ Invalid shutdown mode"
    except Exception as e:
        return f"❌ Shutdown error: {e}"