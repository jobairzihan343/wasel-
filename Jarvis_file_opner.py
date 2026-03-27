# ==============================
# 🎭 JARVIS FACE RECOGNITION SYSTEM
# By Jobair | Version 1.1 (Camera auto-detect)
# ==============================
#
# 📦 Install করো:
#   pip install face-recognition opencv-python deepface fer pillow numpy
#
# ⚠️  প্রথমবার চালানোর আগে:
#   python jarvis_face_recognition.py --setup
#   (এটা তোমার face register করবে "Jobair" নামে)

import cv2
import numpy as np
import os
import json
import time
import base64
import threading
import subprocess
from datetime import datetime
from pathlib import Path
from livekit.agents import function_tool

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR       = Path(os.path.dirname(os.path.abspath(__file__)))
FACES_DIR      = BASE_DIR / "jarvis_faces"          # face encodings ও photos
FACES_DB       = FACES_DIR / "faces_db.json"        # সব face data
ABSENCE_LOG    = BASE_DIR / "absence_log.json"      # absence events
PHOTOS_DIR     = FACES_DIR / "photos"              # visitor photos

FACES_DIR.mkdir(exist_ok=True)
PHOTOS_DIR.mkdir(exist_ok=True)

# ── Constants ──────────────────────────────────────────────────────────────
OWNER_NAME      = "Jobair"           # মালিকের নাম — change করো না
ALARM_SOUND     = True               # অপরিচিত ব্যক্তি আসলে alarm
TOLERANCE       = 0.50               # face match tolerance (lower = stricter)
CAMERA_INDEX    = 0                  # 0 = default webcam

# ── Load face_recognition safely ──────────────────────────────────────────
try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    print("⚠️  face_recognition not installed! Run: pip install face-recognition")

# ── Load FER (emotion detection) safely ───────────────────────────────────
try:
    from fer import FER
    EMOTION_AVAILABLE = True
    emotion_detector = FER(mtcnn=True)
except ImportError:
    EMOTION_AVAILABLE = False
    emotion_detector = None
    print("⚠️  FER not installed! Run: pip install fer")

# ── Global state ──────────────────────────────────────────────────────────
_camera_running   = False
_camera_thread    = None
_alarm_enabled    = True          # শুধু Jobair বন্ধ করতে পারবে
_current_emotion  = "neutral"
_current_visitor  = None          # এখন সামনে কে আছে
_last_seen_owner  = None          # Jobair কখন চলে গেছে
_absence_events   = []            # owner না থাকলে কী হয়েছে
_intro_queue      = []            # নতুন মুখ — intro দরকার
_known_faces      = {}            # {name: [encoding, ...]}


# ══════════════════════════════════════════════════════════════════════════
# 💾 DATABASE
# ══════════════════════════════════════════════════════════════════════════

def _load_db():
    global _known_faces
    if FACES_DB.exists():
        with open(FACES_DB, "r", encoding="utf-8") as f:
            raw = json.load(f)
        _known_faces = {
            name: [np.array(enc) for enc in encs]
            for name, encs in raw.items()
        }
    else:
        _known_faces = {}


def _save_db():
    raw = {
        name: [enc.tolist() for enc in encs]
        for name, encs in _known_faces.items()
    }
    with open(FACES_DB, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2)


def _load_absence_log():
    global _absence_events
    if ABSENCE_LOG.exists():
        with open(ABSENCE_LOG, "r", encoding="utf-8") as f:
            _absence_events = json.load(f)
    else:
        _absence_events = []


def _save_absence_log():
    with open(ABSENCE_LOG, "w", encoding="utf-8") as f:
        json.dump(_absence_events[-100:], f, ensure_ascii=False, indent=2)


# startup এ load
_load_db()
_load_absence_log()


# ══════════════════════════════════════════════════════════════════════════
# 🔍 FACE MATCHING
# ══════════════════════════════════════════════════════════════════════════

def _recognize_frame(frame_bgr):
    """Frame এ কাদের মুখ আছে সেটা return করে।"""
    if not FACE_REC_AVAILABLE:
        return []

    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    locations = face_recognition.face_locations(rgb)
    if not locations:
        return []

    encodings = face_recognition.face_encodings(rgb, locations)
    results = []

    for enc, loc in zip(encodings, locations):
        name = "Unknown"
        best_dist = 1.0

        for known_name, known_encs in _known_faces.items():
            distances = face_recognition.face_distance(known_encs, enc)
            if len(distances) > 0:
                d = float(np.min(distances))
                if d < TOLERANCE and d < best_dist:
                    best_dist = d
                    name = known_name

        results.append((name, loc, enc))

    return results


def _detect_emotion(frame_bgr):
    """Frame থেকে emotion detect করো।"""
    if not EMOTION_AVAILABLE:
        return "neutral"
    try:
        result = emotion_detector.detect_emotions(frame_bgr)
        if result:
            emotions = result[0]["emotions"]
            return max(emotions, key=emotions.get)
    except Exception:
        pass
    return "neutral"


# ══════════════════════════════════════════════════════════════════════════
# 📸 FACE REGISTRATION
# ══════════════════════════════════════════════════════════════════════════

def register_face_from_camera(name: str, num_samples: int = 5) -> str:
    """Camera খুলে real-time এ face register করো।"""
    if not FACE_REC_AVAILABLE:
        return "❌ face_recognition library install করো আগে।"

    name = name.strip()
    if not name:
        return "❌ নাম দাও।"

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        return "❌ Camera খুলতে পারলাম না।"

    encodings_collected = []
    photo_saved         = False
    count               = 0
    last_capture        = 0

    print(f"📸 {name} এর face register করছি — camera র সামনে দেখাও...")

    while count < num_samples:
        ret, frame = cap.read()
        if not ret:
            break

        cv2.putText(frame, f"Registering: {name} ({count}/{num_samples})",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow("JARVIS — Face Registration (press Q to cancel)", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

        now = time.time()
        if now - last_capture >= 0.8:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            locs = face_recognition.face_locations(rgb)
            if locs:
                encs = face_recognition.face_encodings(rgb, locs)
                if encs:
                    encodings_collected.append(encs[0])
                    count += 1
                    last_capture = now

                    if not photo_saved:
                        photo_path = PHOTOS_DIR / f"{name}.jpg"
                        cv2.imwrite(str(photo_path), frame)
                        photo_saved = True

    cap.release()
    cv2.destroyAllWindows()

    if len(encodings_collected) < 2:
        return f"❌ মাত্র {len(encodings_collected)} টা face পেয়েছি। কমপক্ষে 2 টা দরকার। আবার চেষ্টা করো।"

    if name not in _known_faces:
        _known_faces[name] = []
    _known_faces[name].extend(encodings_collected)
    _save_db()

    return f"✅ {name} এর face save হয়েছে! ({len(encodings_collected)} samples)"


# ══════════════════════════════════════════════════════════════════════════
# 🚨 ALARM
# ══════════════════════════════════════════════════════════════════════════

def _play_alarm():
    """Windows alarm sound।"""
    try:
        subprocess.run(['powershell', '-Command',
            '[console]::beep(1200,300); Start-Sleep -Milliseconds 100; '
            '[console]::beep(1200,300); Start-Sleep -Milliseconds 100; '
            '[console]::beep(1200,300)'], shell=True)
    except Exception:
        pass


def _show_notification(title: str, message: str):
    """Windows toast notification।"""
    try:
        subprocess.run(['powershell', '-Command',
            f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); '
            f'[System.Windows.Forms.MessageBox]::Show("{message}", "{title}")'],
            shell=True, timeout=5)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════
# 🔧 CAMERA AUTO DETECT
# ══════════════════════════════════════════════════════════════════════════

def _check_camera_running():
    """Check যদি camera আগে থেকেই open থাকে।"""
    global _camera_running
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if cap.isOpened():
        _camera_running = True
        cap.release()
        return True
    return False


# ══════════════════════════════════════════════════════════════════════════
# 🎥 CAMERA LOOP
# ══════════════════════════════════════════════════════════════════════════

def _get_absence_summary():
    pass


def _camera_loop():
    global _camera_running, _current_emotion, _current_visitor
    global _last_seen_owner, _absence_events, _intro_queue

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("❌ Camera খুলতে পারলাম না।")
        _camera_running = False
        return

    owner_in_frame      = False
    last_unknown_alarm  = 0
    last_emotion_check  = 0
    last_faces          = []

    print("✅ Camera loop শুরু হয়েছে...")

    while _camera_running:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        now = time.time()
        if now % 0.5 < 0.05 or not last_faces:
            last_faces = _recognize_frame(frame)

        names_in_frame = [n for n, *_ in last_faces]
        owner_now = OWNER_NAME in names_in_frame

        if owner_now and not owner_in_frame:
            owner_in_frame    = True
            _current_visitor  = None
            absence_report    = _get_absence_summary()
            _absence_events   = []
            _save_absence_log()
            _last_seen_owner  = now
            if absence_report:
                print(f"[JARVIS] Welcome back! {absence_report}")

        elif not owner_now and owner_in_frame:
            owner_in_frame   = False
            _last_seen_owner = now
            print(f"[JARVIS] {OWNER_NAME} চলে গেছে — monitoring mode on")

        for name, loc, enc in last_faces:
            if name == OWNER_NAME:
                continue
            _current_visitor = name
            if name == "Unknown":
                if _alarm_enabled and (now - last_unknown_alarm > 10):
                    last_unknown_alarm = now
                    threading.Thread(target=_play_alarm, daemon=True).start()
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    photo_path = PHOTOS_DIR / f"unknown_{ts}.jpg"
                    cv2.imwrite(str(photo_path), frame)
                    event = {
                        "time":    datetime.now().isoformat(),
                        "type":    "unknown_visitor",
                        "photo":   str(photo_path),
                        "owner_present": owner_now
                    }
                    _absence_events.append(event)
                    _save_absence_log()
                    if not owner_now:
                        print(f"[ALARM] অপরিচিত ব্যক্তি detected! Photo: {photo_path}")
            else:
                event = {
                    "time":   datetime.now().isoformat(),
                    "type":   "known_visitor",
                    "name":   name,
                    "owner_present": owner_now
                }
                _absence_events.append(event)
                _save_absence_log()

        if owner_now and (now - last_emotion_check > 2):
            last_emotion_check = now
            _current_emotion   = _detect_emotion(frame)

        for name, (top, right, bottom, left), *_ in last_faces:
            color = (0, 255, 0) if name == OWNER_NAME else (
                (0, 255, 255) if name != "Unknown" else (0, 0, 255)
            )
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            label = name
            if name == OWNER_NAME and _current_emotion != "neutral":
                label += f" [{_current_emotion}]"
            cv2.putText(frame, label, (left, top - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        alarm_txt = "ALARM: ON" if _alarm_enabled else "ALARM: OFF"
        alarm_clr = (0, 0, 255) if _alarm_enabled else (100, 100, 100)
        cv2.putText(frame, alarm_txt, (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, alarm_clr, 2)
        cv2.putText(frame, f"JARVIS VISION | {datetime.now().strftime('%H:%M:%S')}",
                    (10, frame.shape[0] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 212, 255), 1)

        cv2.imshow("JARVIS — Vision System", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    _camera_running = False
    print("📷 Camera বন্ধ হয়েছে।")


# ══════════════════════════════════════════════════════════════════════════
# 🛠️ LIVEKIT FUNCTION TOOLS
# ══════════════════════════════════════════════════════════════════════════

@function_tool
async def start_face_system() -> str:
    global _camera_running, _camera_thread
    if _camera_running:
        return "📷 Vision system আগে থেকেই চলছে।"
    # auto detect camera
    _check_camera_running()
    _camera_running = True
    _camera_thread  = threading.Thread(target=_camera_loop, daemon=True)
    _camera_thread.start()
    return "✅ Jarvis Vision System চালু হয়েছে! Camera window খুলবে।"


@function_tool
async def stop_face_system() -> str:
    global _camera_running
    if not _camera_running:
        return "📷 Vision system আগে থেকেই বন্ধ।"
    _camera_running = False
    return "✅ Vision system বন্ধ হচ্ছে..."


# ══════════════════════════════════════════════════════════════════════════
# ⚙️ SETUP MODE
# ══════════════════════════════════════════════════════════════════════════

def setup_owner():
    print("=" * 50)
    print(f"  JARVIS Vision Setup — {OWNER_NAME} এর face register")
    print("=" * 50)
    result = register_face_from_camera(OWNER_NAME, num_samples=8)
    print(result)
    if "✅" in result:
        print(f"\n✅ Setup complete! এখন agent.py তে এই tools add করো:")
        print("""
  from jarvis_face_recognition import (
      start_face_system, stop_face_system,
      register_new_face, list_known_faces, delete_face,
      set_alarm, get_current_emotion,
      who_is_in_front, get_absence_report, take_visitor_photo
  )
""")


@function_tool
async def register_new_face(name: str) -> str:
    """
    নতুন কারো face register করো।
    name → যার face save করতে চাও তার নাম
    বলুন: 'রাহেলার face save করো'
    """
    if not FACE_REC_AVAILABLE:
        return "❌ face_recognition library install করো আগে।"
    try:
        result = register_face_from_camera(name.strip(), num_samples=6)
        return result
    except Exception as e:
        return f"❌ Error: {e}"


@function_tool
async def list_known_faces() -> str:
    """
    কাদের face save আছে সেটা দেখো।
    বলুন: 'কাদের face চিনো?'
    """
    if not _known_faces:
        return "📋 কোনো face save নেই। আগে register করো।"
    lines = [f"📋 Saved faces ({len(_known_faces)} জন):"]
    for name, encs in _known_faces.items():
        lines.append(f"  • {name} ({len(encs)} samples)")
    return "\n".join(lines)


@function_tool
async def delete_face(name: str) -> str:
    """
    কারো face delete করো।
    name → যার face delete করতে চাও
    বলুন: 'রাহেলার face delete করো'
    """
    name = name.strip()
    if name not in _known_faces:
        return f"❌ '{name}' এর face পাওয়া যায়নি।"
    del _known_faces[name]
    _save_db()
    # Photo ও delete করো
    photo = PHOTOS_DIR / f"{name}.jpg"
    if photo.exists():
        photo.unlink()
    return f"✅ '{name}' এর face delete হয়েছে।"


@function_tool
async def set_alarm(enabled: bool) -> str:
    """
    Stranger alarm on বা off করো।
    শুধু Jobair এই কাজ করতে পারবে।
    enabled → True = alarm on, False = alarm off
    বলুন: 'alarm বন্ধ করো' বা 'alarm চালু করো'
    """
    global _alarm_enabled
    _alarm_enabled = enabled
    status = "চালু ✅" if enabled else "বন্ধ ❌"
    return f"🚨 Stranger alarm {status} করা হয়েছে।"


@function_tool
async def get_current_emotion() -> str:
    """
    Jobair এখন কেমন আছে — emotion জানো।
    বলুন: 'আমি কেমন দেখাচ্ছি?' বা 'আমার emotion কী?'
    """
    if not _camera_running:
        return "📷 Vision system চালু নেই। আগে চালু করো।"
    if not EMOTION_AVAILABLE:
        return "⚠️ Emotion detection install নেই।"

    emotion_map = {
        "happy":    "😊 খুশি",
        "sad":      "😢 মন খারাপ",
        "angry":    "😠 রাগান্বিত",
        "fear":     "😨 ভয় পাচ্ছেন",
        "surprise": "😲 অবাক",
        "disgust":  "😒 বিরক্ত",
        "neutral":  "😐 স্বাভাবিক",
    }
    bangla = emotion_map.get(_current_emotion, _current_emotion)
    return f"🎭 Jobair এখন {bangla} মনে হচ্ছে।"


@function_tool
async def who_is_in_front() -> str:
    """
    Camera তে এখন কে আছে সেটা বলো।
    বলুন: 'সামনে কে আছে?' বা 'camera তে কী দেখছ?'
    """
    if not _camera_running:
        return "📷 Vision system চালু নেই। আগে চালু করো।"
    if _current_visitor is None and OWNER_NAME not in str(_current_visitor):
        return "👤 Camera তে এখন কেউ নেই।"
    if _current_visitor == OWNER_NAME or _current_visitor is None:
        emotion = ""
        if _current_emotion != "neutral":
            emotion = f" — emotion: {_current_emotion}"
        return f"✅ Jobair সামনে আছেন{emotion}।"
    if _current_visitor == "Unknown":
        return "⚠️ একজন অপরিচিত ব্যক্তি সামনে আছেন!"
    return f"👤 সামনে আছেন: {_current_visitor}"


@function_tool
async def get_absence_report() -> str:
    """
    Jobair না থাকার সময় কী হয়েছে সেটা জানো।
    বলুন: 'আমি না থাকতে কী হয়েছে?' বা 'absence report দাও'
    """
    if not _absence_events:
        return "✅ আপনার অনুপস্থিতিতে কিছু হয়নি।"

    report = [f"📋 Absence Report ({len(_absence_events)} events):"]
    unknown_count = 0
    known_visitors = []

    for event in _absence_events[-20:]:
        t = event.get("time", "")[:16].replace("T", " ")
        etype = event.get("type", "")

        if etype == "unknown_visitor":
            unknown_count += 1
            photo = event.get("photo", "")
            report.append(f"  🚨 [{t}] অপরিচিত ব্যক্তি detected! Photo: {photo}")
        elif etype == "known_visitor":
            name = event.get("name", "Unknown")
            known_visitors.append(name)
            report.append(f"  👤 [{t}] {name} এসেছিলেন।")

    summary = []
    if unknown_count > 0:
        summary.append(f"⚠️ {unknown_count} জন অপরিচিত ব্যক্তি এসেছিলেন")
    if known_visitors:
        unique = list(set(known_visitors))
        summary.append(f"✅ পরিচিত visitors: {', '.join(unique)}")

    if summary:
        report.insert(1, " | ".join(summary))

    return "\n".join(report)


@function_tool
async def take_visitor_photo(name: str = "visitor") -> str:
    """
    Camera দিয়ে visitor এর photo তোলো।
    name → visitor এর নাম (optional)
    বলুন: 'এই ব্যক্তির photo তোলো' বা 'visitor photo তোলো'
    """
    if not _camera_running:
        return "📷 Vision system চালু নেই। আগে চালু করো।"
    try:
        cap = cv2.VideoCapture(CAMERA_INDEX)
        if not cap.isOpened():
            return "❌ Camera খুলতে পারলাম না।"

        ret, frame = cap.read()
        cap.release()

        if not ret:
            return "❌ Photo তুলতে পারলাম না।"

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{ts}.jpg"
        photo_path = PHOTOS_DIR / filename
        cv2.imwrite(str(photo_path), frame)

        return f"✅ Photo তোলা হয়েছে: {photo_path}"
    except Exception as e:
        return f"❌ Photo error: {e}"


# ══════════════════════════════════════════════════════════════════════════
# ⚙️ SETUP MODE
# ══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    if "--setup" in sys.argv:
        setup_owner()
    else:
        print("Usage: python jarvis_face_recognition.py --setup")
        print("       (এটা তোমার face register করবে Jarvis এ)")


class Play_file:
    pass