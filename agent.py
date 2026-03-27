# ==============================
# Jarvis AI Agent - COMPLETE VERSION
# By Jobair | Version 5.0
# ==============================

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions, function_tool
from livekit.plugins import google, noise_cancellation
from livekit import api
from flask import Flask, jsonify
import os
import asyncio
import subprocess
import psutil
from threading import Thread
from datetime import datetime
import requests as _requests

load_dotenv()

# ── Live UI Server Connection ──────────────────────────────────────────────
UI_SERVER = "http://localhost:5001/api"

def ui_event(action, **kwargs):
    """UI server এ event পাঠাও।"""
    try:
        _requests.post(f"{UI_SERVER}/command",
                      json={"action": action, **kwargs},
                      timeout=0.5)
    except:
        pass

# ==============================
# 📦 IMPORTS
# ==============================

# Face Recognition
try:
    from jarvis_face_recognition import (
        start_face_system, stop_face_system,
        register_new_face, list_known_faces, delete_face,
        set_alarm, get_current_emotion,
        who_is_in_front, get_absence_report, take_visitor_photo
    )
    FACE_AVAILABLE = True
    print("✅ Face system loaded")
except Exception as e:
    print(f"⚠️ Face system: {e}")
    FACE_AVAILABLE = False

# Memory System
from jarvis_memory import add_command, run_command, list_commands, delete_command

# Universal Downloader
from jarvis_downloader import (
    download_photo, download_video, download_audio,
    download_file, smart_download,
    show_downloads, open_download_folder
)

# Screen Share
from jarvis_screen_share import (
    start_screen_share, stop_screen_share,
    read_current_screen, analyze_screen,
    get_screen_share_status
)

# Extra Features
try:
    from jarvis_extra_features import (
        send_whatsapp, open_whatsapp_contact,
        music_control, play_spotify, play_youtube_music, volume_set,
        organize_downloads, backup_files, find_file,
        lock_pc, get_login_history, battery_status,
        daily_briefing, set_daily_briefing_time,
        start_screen_recording, stop_screen_recording,
        toggle_dark_mode, auto_dark_mode,
        start_battery_monitor,
    )
    EXTRA_AVAILABLE = True
    print("✅ Extra features loaded")
except Exception as e:
    print(f"⚠️ Extra features: {e}")
    EXTRA_AVAILABLE = False

# Clipboard
try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except ImportError:
    CLIPBOARD_AVAILABLE = False

# Screenshot / OCR
try:
    import pyautogui
    import pytesseract
    import cv2
    import numpy as np
    SCREENSHOT_OCR_AVAILABLE = True
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
except ImportError:
    SCREENSHOT_OCR_AVAILABLE = False

from Jarvis_prompts import behavior_prompts, Reply_prompts
from Jarvis_google_search import google_search, get_current_datetime
from jarvis_get_whether import get_weather
from Jarvis_window_CTRL import (
    open_app, close_app, folder_file,
    wifi_toggle, bluetooth_toggle, airplane_mode_toggle, shutdown_pc
)
# Play_file removed — using open_app instead
from keyboard_mouse_CTRL import (
    move_cursor_tool, mouse_click_tool, scroll_cursor_tool, type_text_tool,
    press_key_tool, swipe_gesture_tool, press_hotkey_tool,
    control_volume_tool, open_start_menu_tool
)


# ==============================
# 🎥 FACE SYSTEM WRAPPERS
# ==============================

def ensure_camera_free():
    try:
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            cap.release()
            return True
        for proc in psutil.process_iter(['pid', 'name']):
            if proc.info['name'] and proc.info['name'].lower() in [
                'zoom.exe', 'teams.exe', 'obs.exe', 'camera.exe', 'skype.exe'
            ]:
                psutil.Process(proc.info['pid']).terminate()
        return True
    except:
        return False


@function_tool
async def start_jarvis_face_system() -> str:
    """
    Face recognition চালু করো।
    Camera খুলবে — Jobair এর মুখ চিনবে, emotion detect করবে,
    অপরিচিত ব্যক্তি আসলে alarm দেবে।
    বলুন: 'face system চালু করো' বা 'camera চালু করো'
    """
    if not FACE_AVAILABLE:
        return "❌ Face system install নেই। py -m pip install face-recognition dlib fer"
    ensure_camera_free()
    try:
        result = await start_face_system()
        return result
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def stop_jarvis_face_system() -> str:
    """Face recognition বন্ধ করো।"""
    if not FACE_AVAILABLE:
        return "❌ Face system install নেই।"
    try:
        result = await stop_face_system()
        return result
    except Exception as e:
        return f"❌ Error: {e}"


# ==============================
# 🧠 SHORTCUT MEMORY
# ==============================

@function_tool
async def teach_shortcut(name: str, steps: str) -> str:
    """
    নতুন shortcut শেখাও এবং save করো।
    name  → shortcut এর নাম
    steps → comma দিয়ে আলাদা steps

    Available steps:
      open_start_menu, open_chrome, open_new_tab, close_tab
      press_enter, press_escape, go_back, refresh
      minimize, maximize, volume_up, volume_down, mute
      click, right_click
      type:<text>     → type:hello
      open_url:<url>  → open_url:https://youtube.com
      open_app:<n>    → open_app:notepad
      wait:<sec>      → wait:2
      hotkey:<k>+<k>  → hotkey:ctrl+s
    """
    try:
        if not name or not steps:
            return "❌ name এবং steps দিতে হবে।"
        step_list = [s.strip() for s in steps.split(",") if s.strip()]
        if not step_list:
            return "❌ valid step নেই।"
        return add_command(name.strip().lower(), step_list)
    except Exception as e:
        return f"❌ Error: {str(e)}"


@function_tool
async def run_shortcut(name: str) -> str:
    """Saved shortcut চালাও।"""
    try:
        return await run_command(name.strip().lower())
    except Exception as e:
        return f"❌ Error: {str(e)}"


@function_tool
async def list_shortcuts() -> str:
    """সব saved shortcuts দেখাও।"""
    return list_commands()


@function_tool
async def delete_shortcut(name: str) -> str:
    """কোনো shortcut delete করো।"""
    return delete_command(name.strip().lower())


# ==============================
# 💻 SYSTEM INFO
# ==============================

@function_tool
async def get_system_info() -> str:
    """PC এর CPU, RAM, Battery, Disk status জানাও।"""
    try:
        cpu = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\')
        ram_used = round(ram.used / (1024**3), 1)
        ram_total = round(ram.total / (1024**3), 1)
        disk_used = round(disk.used / (1024**3), 1)
        disk_total = round(disk.total / (1024**3), 1)
        battery_info = ""
        battery = psutil.sensors_battery()
        if battery:
            status = "charging ⚡" if battery.power_plugged else "on battery 🔋"
            battery_info = f"\n🔋 Battery: {round(battery.percent)}% ({status})"
        return (
            f"💻 System Status:\n"
            f"🖥️ CPU: {cpu}%\n"
            f"🧠 RAM: {ram_used}GB / {ram_total}GB ({ram.percent}%)\n"
            f"💾 Disk (C:): {disk_used}GB / {disk_total}GB ({disk.percent}%)"
            f"{battery_info}"
        )
    except Exception as e:
        return f"❌ System info error: {e}"


@function_tool
async def get_running_apps() -> str:
    """এখন PC তে কী কী app চলছে দেখাও।"""
    try:
        apps = set()
        skip = {
            'svchost.exe', 'System', 'Registry', 'smss.exe', 'csrss.exe',
            'wininit.exe', 'services.exe', 'lsass.exe', 'fontdrvhost.exe',
            'dwm.exe', 'conhost.exe', 'taskhostw.exe', 'RuntimeBroker.exe'
        }
        for proc in psutil.process_iter(['name']):
            try:
                name = proc.info['name']
                if name and name.endswith('.exe') and name not in skip:
                    apps.add(name.replace('.exe', ''))
            except:
                pass
        return f"🖥️ চলমান apps ({len(apps)} টি):\n" + ", ".join(sorted(apps))
    except Exception as e:
        return f"❌ Error: {e}"


# ==============================
# ⏰ REMINDER
# ==============================

@function_tool
async def set_reminder(message: str, minutes: float) -> str:
    """নির্দিষ্ট সময় পরে reminder দাও।"""
    try:
        def remind():
            import time
            time.sleep(minutes * 60)
            subprocess.run([
                'powershell', '-Command',
                f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); '
                f'[System.Windows.Forms.MessageBox]::Show("{message}", "Jarvis Reminder")'
            ], shell=True)
        Thread(target=remind, daemon=True).start()
        time_str = f"{int(minutes)} মিনিট" if minutes >= 1 else f"{int(minutes*60)} সেকেন্ড"
        return f"✅ {time_str} পরে মনে করিয়ে দেব: '{message}'"
    except Exception as e:
        return f"❌ Reminder error: {e}"


# ==============================
# 📋 CLIPBOARD
# ==============================

@function_tool
async def smart_clipboard_ai() -> str:
    """Clipboard এ যা আছে পড়ো।"""
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"
    try:
        text = pyperclip.paste().strip()
        return f"📋 Clipboard:\n{text}" if text else "❌ Clipboard empty"
    except:
        return "❌ Clipboard error"


@function_tool
async def copy_to_clipboard(text: str) -> str:
    """কোনো text clipboard এ copy করো।"""
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"
    try:
        pyperclip.copy(text)
        return "✅ Clipboard এ copy হয়েছে।"
    except Exception as e:
        return f"❌ Error: {e}"


# ==============================
# 📸 SCREENSHOT & OCR
# ==============================

@function_tool
async def screenshot_ai() -> str:
    """Screen এর text OCR দিয়ে পড়ো।"""
    if not SCREENSHOT_OCR_AVAILABLE:
        return "❌ OCR not available"
    try:
        screenshot = pyautogui.screenshot()
        img = np.array(screenshot)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        text = pytesseract.image_to_string(gray).strip()
        return text if text else "❌ Screen এ text নেই।"
    except Exception as e:
        return f"❌ OCR error: {str(e)}"


@function_tool
async def take_screenshot_tool(filename: str = "") -> str:
    """Screenshot তুলে save করো।"""
    try:
        path = r"C:\Users\stum1322900\Pictures\Jarvis_Screenshots"
        os.makedirs(path, exist_ok=True)
        if not filename:
            filename = f"ss_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        full_path = os.path.join(path, filename)
        pyautogui.screenshot().save(full_path)
        return f"✅ Screenshot: {full_path}"
    except Exception as e:
        return f"❌ Error: {e}"


# ==============================
# 🌐 WEB
# ==============================

@function_tool
async def open_website(url: str) -> str:
    """Website খোলো।"""
    try:
        import webbrowser
        if not url.startswith("http"):
            url = "https://" + url
        webbrowser.open(url)
        return f"✅ খোলা হয়েছে: {url}"
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def search_on_youtube(query: str) -> str:
    """YouTube এ search করো।"""
    try:
        import webbrowser
        webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
        return f"✅ YouTube search: '{query}'"
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def search_on_google(query: str) -> str:
    """Google এ search করো।"""
    try:
        import webbrowser
        webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        return f"✅ Google search: '{query}'"
    except Exception as e:
        return f"❌ Error: {e}"


# ==============================
# 🤖 INSTRUCTIONS
# ==============================

INSTRUCTIONS = f"""
{behavior_prompts}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🛠️ TOOLS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📱 APP: open_app, close_app, get_running_apps
🧠 SHORTCUT: teach_shortcut, run_shortcut, list_shortcuts, delete_shortcut
👁️ FACE: start_jarvis_face_system, stop_jarvis_face_system, register_new_face,
         list_known_faces, delete_face, set_alarm, get_current_emotion,
         who_is_in_front, get_absence_report, take_visitor_photo
💻 SYSTEM: get_system_info, shutdown_pc, wifi_toggle, bluetooth_toggle
⏰ REMINDER: set_reminder(message, minutes)
🌐 WEB: google_search, open_website, search_on_youtube, search_on_google
📥 DOWNLOAD: smart_download, download_photo, download_video, download_audio,
             download_file, show_downloads, open_download_folder
🖥️ SCREEN: start_screen_share, stop_screen_share, read_current_screen, analyze_screen
📁 FILES: Play_file, folder_file, take_screenshot_tool, screenshot_ai
⌨️ KEYBOARD: type_text_tool, press_key_tool, press_hotkey_tool,
             mouse_click_tool, control_volume_tool, open_start_menu_tool
📋 CLIPBOARD: smart_clipboard_ai, copy_to_clipboard
🌤️ WEATHER: get_weather

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎯 RULES:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. App খুলতে → open_app()
2. Shortcut শেখাতে → teach_shortcut()
3. Reminder → set_reminder()
4. PC status → get_system_info()
5. Screen share → start_screen_share()
6. Face চিনতে → start_jarvis_face_system()
7. Download → smart_download()
8. সবসময় বাংলায় উত্তর দাও
"""


# ==============================
# 🤖 AGENT
# ==============================

# Face tools (only if available)
_face_tools = []
if FACE_AVAILABLE:
    _face_tools = [
        register_new_face, list_known_faces, delete_face,
        set_alarm, get_current_emotion,
        who_is_in_front, get_absence_report, take_visitor_photo
    ]


class Assistant(Agent):
    def __init__(self):
        super().__init__(
            instructions=INSTRUCTIONS,
            tools=[
                google_search, get_current_datetime, get_weather,
                open_app, close_app, folder_file,
                get_system_info, get_running_apps,
                wifi_toggle, bluetooth_toggle, airplane_mode_toggle, shutdown_pc,
                teach_shortcut, run_shortcut, list_shortcuts, delete_shortcut,
                start_jarvis_face_system, stop_jarvis_face_system,
                *_face_tools,
                set_reminder,
                open_website, search_on_youtube, search_on_google,
                move_cursor_tool, mouse_click_tool, scroll_cursor_tool,
                type_text_tool, press_key_tool, press_hotkey_tool,
                control_volume_tool, swipe_gesture_tool, open_start_menu_tool,
                smart_clipboard_ai, copy_to_clipboard,
                screenshot_ai, take_screenshot_tool,
                smart_download, download_photo, download_video,
                download_audio, download_file,
                show_downloads, open_download_folder,
                start_screen_share, stop_screen_share,
                read_current_screen, analyze_screen,
                get_screen_share_status,
                # Extra features
                *([ send_whatsapp, open_whatsapp_contact,
                    music_control, play_spotify, play_youtube_music, volume_set,
                    organize_downloads, backup_files, find_file,
                    lock_pc, battery_status,
                    daily_briefing, set_daily_briefing_time,
                    start_screen_recording, stop_screen_recording,
                    toggle_dark_mode, auto_dark_mode,
                    start_battery_monitor,
                ] if EXTRA_AVAILABLE else []),
            ]
        )


# ==============================
# 🚀 ENTRY POINT
# ==============================

async def entrypoint(ctx: agents.JobContext):
    session = AgentSession(llm=google.beta.realtime.RealtimeModel())

    # ── Live UI Events ──────────────────────────────────────────────────
    @session.on("user_speech_committed")
    def on_user_speech(ev):
        Thread(target=ui_event, args=("listening_end",), daemon=True).start()
        Thread(target=lambda: ui_event("message_user", text=str(ev.transcript) if hasattr(ev, 'transcript') else ""), daemon=True).start()

    @session.on("agent_speech_committed")
    def on_agent_speech(ev):
        text = str(ev.transcript) if hasattr(ev, 'transcript') else ""
        Thread(target=lambda: ui_event("speaking_start", text=text), daemon=True).start()

    @session.on("agent_speech_interrupted")
    def on_interrupted(ev):
        Thread(target=ui_event, args=("speaking_end",), daemon=True).start()

    @session.on("tool_calls_collected")
    def on_tool_calls(ev):
        if hasattr(ev, 'tool_calls'):
            for tc in ev.tool_calls:
                name = getattr(tc.function, 'name', 'tool') if hasattr(tc, 'function') else 'tool'
                Thread(target=lambda n=name: ui_event("tool_start", tool=n), daemon=True).start()

    @session.on("tool_calls_result")
    def on_tool_result(ev):
        if hasattr(ev, 'tool_calls'):
            for tc in ev.tool_calls:
                name = getattr(tc.function, 'name', 'tool') if hasattr(tc, 'function') else 'tool'
                result = str(tc.result) if hasattr(tc, 'result') else ""
                Thread(target=lambda n=name, r=result: ui_event("tool_end", tool=n, result=r), daemon=True).start()

    # Notify UI that Jarvis is starting
    Thread(target=lambda: ui_event("speaking_start", text="Jarvis online"), daemon=True).start()

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
            video_enabled=True
        ),
    )
    await ctx.connect()
    try:
        await session.generate_reply(instructions=Reply_prompts)
    except Exception as e:
        print("Reply Error:", e)


# ==============================
# 🔐 TOKEN SERVER
# ==============================

flask_app = Flask(__name__)

@flask_app.route("/get-token")
def get_token():
    token = (
        api.AccessToken(
            os.getenv("LIVEKIT_API_KEY"),
            os.getenv("LIVEKIT_API_SECRET")
        )
        .with_identity("user")
        .with_grants(api.VideoGrant(room_join=True, room="jarvis-room"))
        .to_jwt()
    )
    return jsonify({"token": token, "url": os.getenv("LIVEKIT_URL")})


# ==============================
# ▶ RUN
# ==============================

if __name__ == "__main__":
    def open_ui():
        import webbrowser, time
        time.sleep(2)
        ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_ui.html")
        try:
            chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
            if os.path.exists(chrome_path):
                subprocess.Popen([
                    chrome_path,
                    f"--app=file:///{ui_path.replace(os.sep, '/')}",
                    "--window-size=1400,900",
                    "--disable-extensions",
                ])
            else:
                webbrowser.open(f"file:///{ui_path}")
        except Exception as e:
            print(f"UI error: {e}")
            webbrowser.open(f"file:///{ui_path}")

    Thread(target=open_ui, daemon=True).start()
    Thread(target=lambda: flask_app.run(port=5000), daemon=True).start()
    agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))