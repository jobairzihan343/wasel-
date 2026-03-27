# ==============================
# Jarvis Screen Vision Tool
# Jarvis আপনার screen দেখতে ও বুঝতে পারবে
# ==============================

import os
import asyncio
import subprocess
import threading
import time
import base64
import io
from livekit.agents import function_tool

try:
    import pyautogui
    import cv2
    import numpy as np
    from PIL import Image
    SCREEN_AVAILABLE = True
except ImportError:
    SCREEN_AVAILABLE = False

try:
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = r"C:\Users\stum1322900\Downloads\tesseract-main\tesseract.exe"
    OCR_AVAILABLE = True
except:
    OCR_AVAILABLE = False

# State
_live_server_process = None


# ==============================
# 📸 INTERNAL HELPERS
# ==============================

def capture_screen_text() -> str:
    if not OCR_AVAILABLE:
        return ""
    try:
        screenshot = pyautogui.screenshot()
        img = np.array(screenshot)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return pytesseract.image_to_string(gray, lang='eng').strip()
    except:
        return ""


# ==============================
# 🌐 LIVE SERVER CODE
# ==============================

LIVE_SERVER_CODE = '''
from flask import Flask, Response
import pyautogui
from PIL import Image
import io

app = Flask(__name__)

HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>Jarvis Screen Share</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body { background:#0c1117; color:#58a6ff; font-family:"Segoe UI",sans-serif; }
.header { padding:12px 20px; background:#161b22; border-bottom:1px solid #30363d; display:flex; align-items:center; gap:12px; }
.dot { width:10px; height:10px; background:#2ea043; border-radius:50%; animation:blink 1.5s infinite; }
@keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }
.title { font-size:16px; font-weight:bold; color:#00d2ff; }
.sub { font-size:12px; color:#8b949e; margin-left:auto; }
.wrap { padding:16px; }
img { width:100%; border-radius:10px; border:1.5px solid #21262d; box-shadow:0 0 30px rgba(0,210,255,0.1); }
.footer { text-align:center; padding:10px; color:#8b949e; font-size:12px; }
</style>
</head>
<body>
<div class="header">
  <div class="dot"></div>
  <span class="title">Jarvis Screen Share</span>
  <span class="sub">Live — 1 second refresh</span>
</div>
<div class="wrap"><img id="s" src="/stream" /></div>
<div class="footer">Jarvis AI • Screen Vision Active</div>
<script>
setInterval(()=>{ document.getElementById("s").src="/stream?t="+Date.now(); }, 1000);
</script>
</body>
</html>"""

@app.route("/")
def index():
    return HTML

@app.route("/stream")
def stream():
    img = pyautogui.screenshot()
    img = img.resize((1280, 720))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=65)
    buf.seek(0)
    return Response(buf.read(), mimetype="image/jpeg")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8765, debug=False, use_reloader=False)
'''


# ==============================
# 🔧 TOOLS
# ==============================

@function_tool
async def start_screen_share() -> str:
    """
    Screen share শুরু করো — Jarvis আপনার screen দেখতে পাবে।
    Browser এ http://localhost:8765 খুলবে।
    বলুন: 'screen share শুরু করো' বা 'আমার screen দেখো'
    """
    global _live_server_process

    if not SCREEN_AVAILABLE:
        return "❌ pyautogui বা Pillow install নেই।"

    try:
        server_path = os.path.join(
            os.path.expanduser("~"), "Downloads", "jarvis_screen_server.py"
        )
        with open(server_path, "w", encoding="utf-8") as f:
            f.write(LIVE_SERVER_CODE)

        # আগের server বন্ধ করো
        if _live_server_process:
            try:
                _live_server_process.terminate()
            except:
                pass

        # Background এ server চালাও
        _live_server_process = subprocess.Popen(
            ["python", server_path],
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        await asyncio.sleep(2)

        import webbrowser
        webbrowser.open("http://localhost:8765")

        return (
            "✅ Screen share শুরু হয়েছে!\n"
            "🌐 Browser এ দেখুন: http://localhost:8765\n"
            "আপনার screen এখন live দেখা যাচ্ছে — প্রতি ১ সেকেন্ডে update হবে।\n"
            "বন্ধ করতে বলুন: 'screen share বন্ধ করো'"
        )

    except Exception as e:
        return f"❌ Screen share error: {e}"


@function_tool
async def stop_screen_share() -> str:
    """Screen share বন্ধ করো।"""
    global _live_server_process

    if not _live_server_process:
        return "⚠️ Screen share এখন চলছে না।"

    try:
        _live_server_process.terminate()
        _live_server_process = None
        return "✅ Screen share বন্ধ করা হয়েছে।"
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def read_current_screen() -> str:
    """
    Screen এ এখন কী আছে সেটা পড়ো এবং বলো।
    বলুন: 'screen এ কী দেখছ?' বা 'এখন screen এ কী আছে?'
    """
    if not SCREEN_AVAILABLE:
        return "❌ প্রয়োজনীয় module নেই।"
    try:
        text = capture_screen_text()
        if not text or len(text.strip()) < 10:
            return "Screen এ কোনো readable text পাওয়া যায়নি — হয়তো video বা image চলছে।"
        if len(text) > 600:
            text = text[:600] + "\n...(আরো আছে)"
        return f"🖥️ Screen এ এখন দেখছি:\n\n{text}"
    except Exception as e:
        return f"❌ Screen read error: {e}"


@function_tool
async def analyze_screen() -> str:
    """
    Screen দেখে বিস্তারিত বলো — কী app চলছে, কী দেখা যাচ্ছে।
    বলুন: 'screen analyze করো' বা 'এখন কী করছি?'
    """
    if not SCREEN_AVAILABLE:
        return "❌ প্রয়োজনীয় module নেই।"
    try:
        active_window = ""
        try:
            import pygetwindow as gw
            win = gw.getActiveWindow()
            if win:
                active_window = win.title
        except:
            pass

        text = capture_screen_text()
        result = "🔍 Screen Analysis:\n"

        if active_window:
            result += f"📌 Active Window: {active_window}\n"

        if text and len(text.strip()) > 10:
            preview = text[:400] + "..." if len(text) > 400 else text
            result += f"\n📝 Screen এ দেখা যাচ্ছে:\n{preview}"
        else:
            result += "\n📝 Screen এ text কম — হয়তো video/image চলছে।"

        return result
    except Exception as e:
        return f"❌ Analyze error: {e}"


@function_tool
async def get_screen_share_status() -> str:
    """Screen share চলছে কিনা দেখো।"""
    global _live_server_process
    if _live_server_process and _live_server_process.poll() is None:
        return "✅ Screen share চলছে। দেখুন: http://localhost:8765"
    return "❌ Screen share বন্ধ আছে।"


def screen_share_via_browser():
    return None