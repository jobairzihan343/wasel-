# ==============================
# Jarvis Universal Downloader
# Photo, Video, Audio, File — সব download করতে পারে
# ==============================

import os
import re
import asyncio
import requests
import mimetypes
from threading import Thread
from datetime import datetime
from urllib.parse import urlparse, unquote
from livekit.agents import function_tool

try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except:
    CLIPBOARD_AVAILABLE = False

try:
    import yt_dlp
    YTDLP_AVAILABLE = True
except:
    YTDLP_AVAILABLE = False

# ── Download folder ──────────────────────────────
DOWNLOAD_BASE = os.path.normpath(r"C:\Users\stum1322900\Downloads\Jarvis_Downloads")

FOLDERS = {
    "photo":  os.path.join(DOWNLOAD_BASE, "Photos"),
    "video":  os.path.join(DOWNLOAD_BASE, "Videos"),
    "audio":  os.path.join(DOWNLOAD_BASE, "Audio"),
    "file":   os.path.join(DOWNLOAD_BASE, "Files"),
}

# Image extensions
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg",
              ".tiff", ".ico", ".heic", ".avif"}

# Video sites (yt-dlp handles these)
VIDEO_SITES = [
    "youtube.com", "youtu.be", "facebook.com", "fb.watch",
    "instagram.com", "twitter.com", "x.com", "tiktok.com",
    "vimeo.com", "dailymotion.com", "reddit.com", "twitch.tv",
    "bilibili.com", "pinterest.com"
]

# Audio extensions
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"}


def get_filename_from_url(url: str) -> str:
    """URL থেকে file নাম বের করো।"""
    parsed = urlparse(url)
    name = unquote(os.path.basename(parsed.path))
    if not name or "." not in name:
        name = f"jarvis_download_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return name


def detect_type(url: str) -> str:
    """URL দেখে file type বোঝো।"""
    url_lower = url.lower()
    parsed = urlparse(url_lower)
    ext = os.path.splitext(parsed.path)[1]

    if ext in IMAGE_EXTS:
        return "photo"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}:
        return "video"
    for site in VIDEO_SITES:
        if site in url_lower:
            return "video"
    return "file"


def download_photo_direct(url: str) -> tuple:
    """Direct HTTP request দিয়ে photo download করো।"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": url,
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
    }

    response = requests.get(url, headers=headers, timeout=30, stream=True)
    response.raise_for_status()

    # Extension বের করো content-type থেকে
    content_type = response.headers.get("content-type", "")
    ext = mimetypes.guess_extension(content_type.split(";")[0].strip()) or ""
    if ext == ".jpeg":
        ext = ".jpg"

    # URL থেকে নাম
    name = get_filename_from_url(url)
    if not any(name.lower().endswith(e) for e in IMAGE_EXTS):
        if ext:
            name = name + ext
        else:
            name = name + ".jpg"

    folder = FOLDERS["photo"]
    os.makedirs(folder, exist_ok=True)
    save_path = os.path.join(folder, name)

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    return save_path, os.path.getsize(save_path)


def download_video_ytdlp(url: str, audio_only: bool = False) -> tuple:
    """yt-dlp দিয়ে video/audio download করো।"""
    folder = FOLDERS["audio"] if audio_only else FOLDERS["video"]
    os.makedirs(folder, exist_ok=True)

    opts = {
        'outtmpl': os.path.join(folder, '%(title).120s.%(ext)s'),
        'restrictfilenames': True,
        'quiet': True,
        'no_warnings': True,
    }

    if audio_only:
        opts.update({
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        })
    else:
        opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "video")
        return title, folder


def download_file_direct(url: str) -> tuple:
    """যেকোনো file direct download করো।"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36"
        )
    }
    response = requests.get(url, headers=headers, timeout=60, stream=True)
    response.raise_for_status()

    name = get_filename_from_url(url)
    folder = FOLDERS["file"]
    os.makedirs(folder, exist_ok=True)
    save_path = os.path.join(folder, name)

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    return save_path, os.path.getsize(save_path)


# ==============================
# 🔧 TOOLS
# ==============================

@function_tool
async def download_photo() -> str:
    """
    Clipboard এ থাকা photo/image link download করো।
    Google, Bing, Pinterest, যেকোনো website এর photo link কাজ করবে।

    ব্যবহার:
    1. Browser এ photo তে right-click → "Copy image address"
    2. Jarvis কে বলো: "photo download করো"
    """
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"

    url = pyperclip.paste().strip()
    if not url.startswith("http"):
        return "❌ Clipboard এ valid link নেই। আগে photo link copy করুন।"

    def run():
        try:
            path, size = download_photo_direct(url)
            size_kb = round(size / 1024, 1)
            print(f"✅ Photo saved: {path} ({size_kb} KB)")
        except Exception as e:
            print(f"❌ Photo download error: {e}")

    Thread(target=run, daemon=True).start()
    folder = FOLDERS["photo"]
    return (
        f"✅ Photo download শুরু হয়েছে!\n"
        f"📁 Save হবে: {folder}\n"
        f"🔗 Link: {url[:60]}..."
    )


@function_tool
async def download_video() -> str:
    """
    Clipboard এ থাকা video link download করো।
    YouTube, Facebook, Instagram, TikTok, Twitter সব কাজ করবে।

    ব্যবহার:
    1. Video link copy করো
    2. বলো: "video download করো"
    """
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"
    if not YTDLP_AVAILABLE:
        return "❌ yt-dlp install নেই। pip install yt-dlp"

    url = pyperclip.paste().strip()
    if not url.startswith("http"):
        return "❌ Clipboard এ valid link নেই। আগে video link copy করুন।"

    def run():
        try:
            title, folder = download_video_ytdlp(url, audio_only=False)
            print(f"✅ Video saved: {title} → {folder}")
        except Exception as e:
            print(f"❌ Video download error: {e}")

    Thread(target=run, daemon=True).start()
    return (
        f"✅ Video download শুরু হয়েছে!\n"
        f"📁 Save হবে: {FOLDERS['video']}"
    )


@function_tool
async def download_audio() -> str:
    """
    Clipboard এ থাকা link থেকে শুধু audio/mp3 download করো।
    YouTube music, SoundCloud সব কাজ করবে।

    ব্যবহার:
    1. Music/video link copy করো
    2. বলো: "audio download করো" বা "mp3 download করো"
    """
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"
    if not YTDLP_AVAILABLE:
        return "❌ yt-dlp install নেই।"

    url = pyperclip.paste().strip()
    if not url.startswith("http"):
        return "❌ Clipboard এ valid link নেই।"

    def run():
        try:
            title, folder = download_video_ytdlp(url, audio_only=True)
            print(f"✅ Audio saved: {title} → {folder}")
        except Exception as e:
            print(f"❌ Audio download error: {e}")

    Thread(target=run, daemon=True).start()
    return (
        f"✅ Audio/MP3 download শুরু হয়েছে!\n"
        f"📁 Save হবে: {FOLDERS['audio']}"
    )


@function_tool
async def download_file() -> str:
    """
    Clipboard এ থাকা যেকোনো file link download করো।
    PDF, ZIP, EXE, DOC — যেকোনো file কাজ করবে।

    ব্যবহার:
    1. File link copy করো
    2. বলো: "file download করো"
    """
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"

    url = pyperclip.paste().strip()
    if not url.startswith("http"):
        return "❌ Clipboard এ valid link নেই।"

    def run():
        try:
            path, size = download_file_direct(url)
            size_mb = round(size / (1024 * 1024), 2)
            print(f"✅ File saved: {path} ({size_mb} MB)")
        except Exception as e:
            print(f"❌ File download error: {e}")

    Thread(target=run, daemon=True).start()
    return (
        f"✅ File download শুরু হয়েছে!\n"
        f"📁 Save হবে: {FOLDERS['file']}"
    )


@function_tool
async def smart_download() -> str:
    """
    Clipboard এর link দেখে নিজে বুঝে download করো।
    Photo হলে photo, video হলে video — আলাদা করে বলতে হবে না।

    ব্যবহার:
    1. যেকোনো link copy করো
    2. বলো: "download করো" বা "এটা download করো"
    """
    if not CLIPBOARD_AVAILABLE:
        return "❌ pyperclip install নেই।"

    url = pyperclip.paste().strip()
    if not url.startswith("http"):
        return "❌ Clipboard এ valid link নেই। আগে link copy করুন।"

    file_type = detect_type(url)

    if file_type == "photo":
        def run():
            try:
                path, size = download_photo_direct(url)
                print(f"✅ Photo saved: {path}")
            except Exception as e:
                print(f"❌ Photo error: {e}")
        Thread(target=run, daemon=True).start()
        return f"✅ Photo download শুরু! 📁 {FOLDERS['photo']}"

    elif file_type == "video":
        if not YTDLP_AVAILABLE:
            return "❌ yt-dlp install নেই।"
        def run():
            try:
                title, folder = download_video_ytdlp(url)
                print(f"✅ Video saved: {title}")
            except Exception as e:
                print(f"❌ Video error: {e}")
        Thread(target=run, daemon=True).start()
        return f"✅ Video download শুরু! 📁 {FOLDERS['video']}"

    elif file_type == "audio":
        if not YTDLP_AVAILABLE:
            return "❌ yt-dlp install নেই।"
        def run():
            try:
                title, folder = download_video_ytdlp(url, audio_only=True)
                print(f"✅ Audio saved: {title}")
            except Exception as e:
                print(f"❌ Audio error: {e}")
        Thread(target=run, daemon=True).start()
        return f"✅ Audio download শুরু! 📁 {FOLDERS['audio']}"

    else:
        def run():
            try:
                path, size = download_file_direct(url)
                print(f"✅ File saved: {path}")
            except Exception as e:
                print(f"❌ File error: {e}")
        Thread(target=run, daemon=True).start()
        return f"✅ File download শুরু! 📁 {FOLDERS['file']}"


@function_tool
async def show_downloads() -> str:
    """
    Download folder এ কী কী আছে দেখাও।
    বলো: "কী download হয়েছে?" বা "downloads দেখাও"
    """
    try:
        result = []
        total = 0

        for dtype, folder in FOLDERS.items():
            if os.path.exists(folder):
                files = os.listdir(folder)
                if files:
                    result.append(f"📂 {dtype.title()} ({len(files)} টি):")
                    for f in sorted(files)[-5:]:  # শেষ ৫টা দেখাও
                        fp = os.path.join(folder, f)
                        size = round(os.path.getsize(fp) / 1024, 1)
                        result.append(f"   • {f} ({size} KB)")
                    total += len(files)

        if not result:
            return "📂 Download folder এ এখনো কিছু নেই।"

        result.insert(0, f"📦 মোট {total} টি file আছে:\n")
        return "\n".join(result)

    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def open_download_folder() -> str:
    """Download folder খুলে দেখাও।"""
    try:
        os.makedirs(DOWNLOAD_BASE, exist_ok=True)
        os.startfile(DOWNLOAD_BASE)
        return f"✅ Download folder খোলা হয়েছে: {DOWNLOAD_BASE}"
    except Exception as e:
        return f"❌ Error: {e}"