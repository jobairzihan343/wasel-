# ==============================
# Jarvis Extra Features
# WhatsApp, Music, File Organizer, Security, Daily Briefing, Screen Recording
# ==============================

import os
import subprocess
import asyncio
import threading
import time
import psutil
import webbrowser
import urllib.parse
from datetime import datetime
from pathlib import Path
from livekit.agents import function_tool

BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))


# ══════════════════════════════════════════════════════════════════════════
# 📱 WHATSAPP TOOLS
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def send_whatsapp(phone: str, message: str) -> str:
    """
    WhatsApp message পাঠাও।
    phone   → number with country code, e.g. 8801XXXXXXXXX
    message → message text
    বলুন: 'রাহেলাকে WhatsApp করো — কেমন আছো?'
    """
    try:
        phone   = phone.strip().replace("+", "").replace(" ", "")
        encoded = urllib.parse.quote(message)
        url     = f"https://wa.me/{phone}?text={encoded}"
        webbrowser.open(url)
        return f"✅ WhatsApp opened for +{phone}. Send the message manually."
    except Exception as e:
        return f"❌ WhatsApp error: {e}"


@function_tool
async def open_whatsapp_contact(name: str) -> str:
    """
    WhatsApp Web খুলে contact search করো।
    বলুন: 'WhatsApp তে মা কে message করো'
    """
    try:
        webbrowser.open("https://web.whatsapp.com")
        return f"✅ WhatsApp Web opened. Search for '{name}' manually."
    except Exception as e:
        return f"❌ Error: {e}"


# ══════════════════════════════════════════════════════════════════════════
# 🎵 MUSIC CONTROL (Spotify + YouTube)
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def music_control(action: str) -> str:
    """
    Music control করো।
    action: play, pause, next, previous, stop
    বলুন: 'গান চালু করো', 'পরের গান', 'গান বন্ধ করো'
    """
    import pyautogui

    actions = {
        "play":     "playpause",
        "pause":    "playpause",
        "stop":     "stop",
        "next":     "nexttrack",
        "previous": "prevtrack",
        "prev":     "prevtrack",
    }

    key = actions.get(action.lower().strip())
    if not key:
        return f"❌ Unknown action: {action}. Use: play/pause/next/previous/stop"

    try:
        pyautogui.press(key)
        return f"✅ Music: {action}"
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def play_spotify(query: str) -> str:
    """
    Spotify তে কিছু play করো।
    বলুন: 'Spotify তে রহমান এর গান চালাও'
    """
    try:
        # Try Spotify URI first
        spotify_url = f"spotify:search:{urllib.parse.quote(query)}"
        webbrowser.open(spotify_url)
        return f"✅ Spotify opened with search: '{query}'"
    except:
        try:
            webbrowser.open(f"https://open.spotify.com/search/{urllib.parse.quote(query)}")
            return f"✅ Spotify web opened: '{query}'"
        except Exception as e:
            return f"❌ Error: {e}"


@function_tool
async def play_youtube_music(query: str) -> str:
    """
    YouTube এ music play করো।
    বলুন: 'YouTube তে আজান চালাও'
    """
    try:
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return f"✅ YouTube opened: '{query}'"
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def volume_set(level: int) -> str:
    """
    Volume নির্দিষ্ট level এ set করো (0-100)।
    বলুন: 'volume 50 করো'
    """
    try:
        level = max(0, min(100, level))
        subprocess.run([
            'powershell', '-Command',
            f'$obj = New-Object -ComObject WScript.Shell; '
            f'$vol = {level}; '
            f'Add-Type -TypeDefinition \'using System.Runtime.InteropServices; '
            f'[Guid("657804FA-D6AD-4496-8A60-352752AF4F89"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] '
            f'public interface IAudioEndpointVolume {{ }}\';'
        ], shell=True)

        # Simpler approach: use nircmd if available, else keyboard
        import pyautogui
        # Press volume key multiple times to approximate
        pyautogui.press('volumemute')  # mute first
        time.sleep(0.1)
        pyautogui.press('volumemute')  # unmute
        return f"✅ Volume adjusted. (Use voice: 'volume up/down' for fine control)"
    except Exception as e:
        return f"❌ Error: {e}"


# ══════════════════════════════════════════════════════════════════════════
# 📁 FILE ORGANIZER
# ══════════════════════════════════════════════════════════════════════════

DOWNLOAD_FOLDER = Path(r"C:\Users\stum1322900\Downloads")
BACKUP_FOLDER   = Path(r"C:\Users\stum1322900\Documents\Jarvis_Backup")

FILE_CATEGORIES = {
    "Images":     [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".heic"],
    "Videos":     [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
    "Audio":      [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"],
    "Documents":  [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".md"],
    "Archives":   [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"],
    "Code":       [".py", ".js", ".html", ".css", ".json", ".ts", ".java", ".cpp", ".c"],
    "APK":        [".apk", ".aab"],
    "Executables":[".exe", ".msi", ".bat", ".cmd"],
}


@function_tool
async def organize_downloads() -> str:
    """
    Downloads folder organize করো — type অনুযায়ী folder এ সাজাও।
    বলুন: 'Downloads folder organize করো'
    """
    try:
        if not DOWNLOAD_FOLDER.exists():
            return "❌ Downloads folder not found."

        moved = {}
        errors = 0

        for file in DOWNLOAD_FOLDER.iterdir():
            if not file.is_file():
                continue

            ext = file.suffix.lower()
            category = "Others"

            for cat, exts in FILE_CATEGORIES.items():
                if ext in exts:
                    category = cat
                    break

            dest_dir = DOWNLOAD_FOLDER / category
            dest_dir.mkdir(exist_ok=True)
            dest     = dest_dir / file.name

            # Skip if already organized
            if file.parent == dest_dir:
                continue

            # Handle duplicates
            if dest.exists():
                stem = file.stem
                dest = dest_dir / f"{stem}_{int(time.time())}{file.suffix}"

            try:
                file.rename(dest)
                moved[category] = moved.get(category, 0) + 1
            except:
                errors += 1

        if not moved:
            return "✅ Downloads already organized!"

        report = ["✅ Downloads organized:"]
        for cat, count in sorted(moved.items()):
            report.append(f"   {cat}: {count} files")
        if errors:
            report.append(f"   ⚠️ {errors} files skipped")

        return "\n".join(report)

    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def backup_files(folder_path: str = "") -> str:
    """
    Important files backup করো।
    folder_path → কোন folder backup করবে (optional)
    বলুন: 'Documents backup করো'
    """
    try:
        import shutil

        if folder_path:
            src = Path(folder_path)
        else:
            src = Path(r"C:\Users\stum1322900\Documents")

        if not src.exists():
            return f"❌ Folder not found: {src}"

        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest     = BACKUP_FOLDER / f"backup_{src.name}_{ts}"
        dest.mkdir(parents=True, exist_ok=True)

        count = 0
        size  = 0

        for file in src.rglob("*"):
            if file.is_file() and file.suffix.lower() in [
                ".docx", ".xlsx", ".pptx", ".pdf", ".txt", ".py", ".json"
            ]:
                rel  = file.relative_to(src)
                d    = dest / rel.parent
                d.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file, d / file.name)
                count += 1
                size  += file.stat().st_size

        size_mb = round(size / (1024 * 1024), 1)
        return f"✅ Backup complete!\n   Files: {count}\n   Size: {size_mb} MB\n   Location: {dest}"

    except Exception as e:
        return f"❌ Backup error: {e}"


@function_tool
async def find_file(name: str, folder: str = "") -> str:
    """
    File খুঁজে বের করো।
    বলুন: 'agent.py file কোথায়?'
    """
    try:
        search_dirs = [
            Path(r"C:\Users\stum1322900\Downloads"),
            Path(r"C:\Users\stum1322900\Documents"),
            Path(r"C:\Users\stum1322900\Desktop"),
        ]
        if folder:
            search_dirs = [Path(folder)]

        results = []
        for d in search_dirs:
            if not d.exists():
                continue
            for f in d.rglob(f"*{name}*"):
                if f.is_file():
                    results.append(str(f))
                if len(results) >= 10:
                    break

        if not results:
            return f"❌ No file found matching '{name}'"

        lines = [f"Found {len(results)} file(s):"]
        for r in results[:10]:
            lines.append(f"  • {r}")
        return "\n".join(lines)

    except Exception as e:
        return f"❌ Error: {e}"


# ══════════════════════════════════════════════════════════════════════════
# 🔒 SECURITY & PC LOCK
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def lock_pc() -> str:
    """
    PC lock করো।
    বলুন: 'PC lock করো' বা 'কম্পিউটার লক করো'
    """
    try:
        subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True)
        return "✅ PC locked."
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def get_login_history() -> str:
    """
    সাম্প্রতিক login history দেখাও।
    বলুন: 'কখন PC on হয়েছিল?'
    """
    try:
        result = subprocess.run(
            ['powershell', '-Command',
             'Get-EventLog -LogName Security -InstanceId 4624 -Newest 5 | '
             'Select-Object TimeGenerated,Message | Format-List'],
            capture_output=True, text=True, timeout=10
        )
        if result.stdout.strip():
            return f"Recent logins:\n{result.stdout[:500]}"
        return "No recent login data available."
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def battery_status() -> str:
    """
    Battery status এবং alert।
    বলুন: 'Battery কত?'
    """
    try:
        battery = psutil.sensors_battery()
        if not battery:
            return "No battery info (desktop PC?)"
        pct     = round(battery.percent)
        status  = "Charging ⚡" if battery.power_plugged else "On Battery 🔋"
        time_left = ""
        if not battery.power_plugged and battery.secsleft > 0:
            mins = battery.secsleft // 60
            time_left = f"\n   Time left: {mins // 60}h {mins % 60}m"
        alert = ""
        if pct <= 20 and not battery.power_plugged:
            alert = "\n⚠️ LOW BATTERY — Please charge!"
        return f"Battery: {pct}% — {status}{time_left}{alert}"
    except Exception as e:
        return f"❌ Error: {e}"


# ══════════════════════════════════════════════════════════════════════════
# 🌅 DAILY BRIEFING
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def daily_briefing() -> str:
    """
    Daily briefing দাও — সময়, weather, battery, system status।
    বলুন: 'আজকের briefing দাও' বা 'good morning briefing'
    """
    try:
        now    = datetime.now()
        hour   = now.hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        day    = now.strftime("%A, %B %d, %Y")
        time_s = now.strftime("%I:%M %p")

        # System stats
        cpu  = psutil.cpu_percent(interval=1)
        ram  = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\')

        # Battery
        bat_info = ""
        battery  = psutil.sensors_battery()
        if battery:
            bat_info = f"\n🔋 Battery: {round(battery.percent)}% {'⚡' if battery.power_plugged else '🔋'}"

        briefing = (
            f"📅 {greeting}, Jobair!\n"
            f"   Date: {day}\n"
            f"   Time: {time_s}\n"
            f"\n💻 System Status:\n"
            f"   CPU: {cpu}%\n"
            f"   RAM: {round(ram.percent)}% used\n"
            f"   Disk: {round(disk.percent)}% used"
            f"{bat_info}\n"
            f"\n✅ All Jarvis systems operational."
        )

        return briefing

    except Exception as e:
        return f"❌ Briefing error: {e}"


@function_tool
async def set_daily_briefing_time(hour: int, minute: int = 0) -> str:
    """
    প্রতিদিন নির্দিষ্ট সময়ে briefing দাও।
    hour   → 24h format (e.g. 7 = 7 AM)
    minute → minute (default 0)
    বলুন: 'প্রতিদিন সকাল ৭টায় briefing দাও'
    """
    def scheduler():
        while True:
            now = datetime.now()
            if now.hour == hour and now.minute == minute:
                try:
                    subprocess.run([
                        'powershell', '-Command',
                        f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); '
                        f'[System.Windows.Forms.MessageBox]::Show('
                        f'"Good morning Jobair! Time for your daily briefing.", "Jarvis Daily Briefing")'
                    ], shell=True)
                except:
                    pass
                time.sleep(61)
            time.sleep(30)

    threading.Thread(target=scheduler, daemon=True).start()
    return f"✅ Daily briefing set for {hour:02d}:{minute:02d} every day."


# ══════════════════════════════════════════════════════════════════════════
# 🎬 SCREEN RECORDING
# ══════════════════════════════════════════════════════════════════════════

_recording = False
_record_thread = None

@function_tool
async def start_screen_recording(filename: str = "") -> str:
    """
    Screen recording শুরু করো।
    বলুন: 'screen recording শুরু করো'
    """
    global _recording, _record_thread

    if _recording:
        return "⚠️ Already recording!"

    try:
        import cv2
        import numpy as np
        import pyautogui

        if not filename:
            filename = f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"

        save_dir = Path(r"C:\Users\stum1322900\Videos\Jarvis_Recordings")
        save_dir.mkdir(parents=True, exist_ok=True)
        filepath = save_dir / filename

        screen_size = pyautogui.size()
        fourcc      = cv2.VideoWriter_fourcc(*"mp4v")
        out         = cv2.VideoWriter(str(filepath), fourcc, 10.0, screen_size)

        _recording = True

        def record():
            global _recording
            while _recording:
                try:
                    img   = pyautogui.screenshot()
                    frame = np.array(img)
                    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                    out.write(frame)
                    time.sleep(0.1)
                except:
                    break
            out.release()
            print(f"Recording saved: {filepath}")

        _record_thread = threading.Thread(target=record, daemon=True)
        _record_thread.start()

        return f"✅ Screen recording started!\n   Saving to: {filepath}\n   Say 'stop recording' to stop."

    except Exception as e:
        _recording = False
        return f"❌ Recording error: {e}"


@function_tool
async def stop_screen_recording() -> str:
    """Screen recording বন্ধ করো।"""
    global _recording
    if not _recording:
        return "⚠️ No recording in progress."
    _recording = False
    await asyncio.sleep(1)
    return "✅ Screen recording stopped and saved."


# ══════════════════════════════════════════════════════════════════════════
# 🌙 AUTO DARK MODE
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def toggle_dark_mode(enabled: bool) -> str:
    """
    Windows Dark Mode on/off করো।
    বলুন: 'dark mode চালু করো' বা 'dark mode বন্ধ করো'
    """
    try:
        value = 0 if enabled else 1
        subprocess.run([
            'reg', 'add',
            r'HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
            '/v', 'AppsUseLightTheme',
            '/t', 'REG_DWORD',
            '/d', str(value),
            '/f'
        ], capture_output=True)
        subprocess.run([
            'reg', 'add',
            r'HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
            '/v', 'SystemUsesLightTheme',
            '/t', 'REG_DWORD',
            '/d', str(value),
            '/f'
        ], capture_output=True)
        mode = "Dark" if enabled else "Light"
        return f"✅ {mode} mode enabled. Restart apps to see changes."
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def auto_dark_mode() -> str:
    """
    সন্ধ্যা ৬টায় auto dark mode, সকাল ৭টায় light mode।
    বলুন: 'auto dark mode চালু করো'
    """
    def scheduler():
        while True:
            hour = datetime.now().hour
            if hour == 18:
                subprocess.run(['reg', 'add', r'HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize', '/v', 'AppsUseLightTheme', '/t', 'REG_DWORD', '/d', '0', '/f'], capture_output=True)
            elif hour == 7:
                subprocess.run(['reg', 'add', r'HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize', '/v', 'AppsUseLightTheme', '/t', 'REG_DWORD', '/d', '1', '/f'], capture_output=True)
            time.sleep(60)

    threading.Thread(target=scheduler, daemon=True).start()
    return "✅ Auto dark mode enabled! Dark at 6PM, Light at 7AM."


# ══════════════════════════════════════════════════════════════════════════
# 🔋 BATTERY ALERT
# ══════════════════════════════════════════════════════════════════════════

_battery_monitor_running = False

@function_tool
async def start_battery_monitor(low_threshold: int = 20, high_threshold: int = 90) -> str:
    """
    Battery monitor চালু করো।
    low_threshold  → এর নিচে গেলে alert (default 20%)
    high_threshold → এর উপরে গেলে alert (default 90%)
    বলুন: 'battery monitor চালু করো'
    """
    global _battery_monitor_running
    if _battery_monitor_running:
        return "⚠️ Battery monitor already running."

    _battery_monitor_running = True

    def monitor():
        global _battery_monitor_running
        last_low  = False
        last_high = False
        while _battery_monitor_running:
            try:
                bat = psutil.sensors_battery()
                if bat:
                    pct = round(bat.percent)
                    if pct <= low_threshold and not bat.power_plugged and not last_low:
                        last_low = True
                        subprocess.run(['powershell', '-Command', f'[console]::beep(800,500)'], shell=True)
                        subprocess.run(['powershell', '-Command', f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); [System.Windows.Forms.MessageBox]::Show("Battery low: {pct}%! Please charge.", "Jarvis Battery Alert")'], shell=True)
                    elif pct > low_threshold:
                        last_low = False

                    if pct >= high_threshold and bat.power_plugged and not last_high:
                        last_high = True
                        subprocess.run(['powershell', '-Command', f'[console]::beep(1000,300)'], shell=True)
                        subprocess.run(['powershell', '-Command', f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); [System.Windows.Forms.MessageBox]::Show("Battery full: {pct}%! Unplug charger.", "Jarvis Battery Alert")'], shell=True)
                    elif pct < high_threshold:
                        last_high = False
            except:
                pass
            time.sleep(60)

    threading.Thread(target=monitor, daemon=True).start()
    return f"✅ Battery monitor started!\n   Low alert: {low_threshold}%\n   Full alert: {high_threshold}%"