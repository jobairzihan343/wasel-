# ==============================
# JARVIS FACE RECOGNITION v3.0
# Admin system + Smart dedup + WhatsApp alerts
# MediaPipe + LBPH — no dlib needed
# ==============================

import cv2
import numpy as np
import os, json, time, threading, subprocess, webbrowser, urllib.parse
from datetime import datetime
from pathlib import Path
from livekit.agents import function_tool

BASE_DIR     = Path(os.path.dirname(os.path.abspath(__file__)))
FACES_DIR    = BASE_DIR / "jarvis_faces"
FACES_DB     = FACES_DIR / "faces_db.json"
ABSENCE_LOG  = BASE_DIR / "absence_log.json"
PHOTOS_DIR   = FACES_DIR / "photos"
VISITORS_DIR = FACES_DIR / "visitors"

for d in [FACES_DIR, PHOTOS_DIR, VISITORS_DIR]:
    d.mkdir(exist_ok=True)

OWNER_NAME      = "Jobair"
CAMERA_INDEX    = 0
LBPH_CONFIDENCE = 160
DEDUP_MINUTES   = 5

# MediaPipe
try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    _model = BASE_DIR / "face_detector.tflite"
    _fd_opts = mp_vision.FaceDetectorOptions(
        base_options=mp_python.BaseOptions(
            model_asset_path=str(_model),
            delegate=mp_python.BaseOptions.Delegate.CPU
        ),
        min_detection_confidence=0.25,
    )
    _face_detector = mp_vision.FaceDetector.create_from_options(_fd_opts)
    MEDIAPIPE_OK = True
    print("✅ MediaPipe ready!")
except Exception as e:
    MEDIAPIPE_OK = False
    _face_detector = None
    print(f"⚠️ MediaPipe: {e}")

# LBPH
_lbph         = cv2.face.LBPHFaceRecognizer_create(radius=2, neighbors=16, grid_x=8, grid_y=8)
_lbph_trained = False
_label_map    = {}

# State
_camera_running     = False
_camera_thread      = None
_alarm_enabled      = True
_current_visitor    = None
_current_emotion    = "neutral"
_last_seen_owner    = None
_absence_events     = []
_known_faces        = {}
_admin_set          = False
_admin_phone        = "971508652103"
_last_unknown_photo = {}


# ── DB ─────────────────────────────────────────────────────────────────────
def _load_db():
    global _known_faces, _admin_set
    try:
        if FACES_DB.exists():
            with open(FACES_DB, "r", encoding="utf-8") as f:
                raw = json.load(f)
            _known_faces = {
                n: [np.array(e, dtype=np.uint8).reshape(128, 128) for e in es]
                for n, es in raw.items()
            }
            _admin_set = OWNER_NAME in _known_faces
        else:
            _known_faces = {}
            _admin_set = False
    except:
        _known_faces = {}

def _save_db():
    try:
        raw = {n: [f.flatten().tolist() for f in fs] for n, fs in _known_faces.items()}
        with open(FACES_DB, "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Save error: {e}")

def _load_absence():
    global _absence_events
    try:
        if ABSENCE_LOG.exists():
            with open(ABSENCE_LOG, "r", encoding="utf-8") as f:
                _absence_events = json.load(f)
        else:
            _absence_events = []
    except:
        _absence_events = []

def _save_absence():
    try:
        with open(ABSENCE_LOG, "w", encoding="utf-8") as f:
            json.dump(_absence_events[-200:], f, ensure_ascii=False, indent=2)
    except:
        pass

_load_db()
_load_absence()


# ── Face Detection ──────────────────────────────────────────────────────────
def _detect_faces(frame):
    if not MEDIAPIPE_OK:
        return []
    try:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mi  = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        res = _face_detector.detect(mi)
        h, w = frame.shape[:2]
        out = []
        for det in res.detections:
            b = det.bounding_box
            x, y = max(0, b.origin_x), max(0, b.origin_y)
            x2, y2 = min(w, x + b.width), min(h, y + b.height)
            if x2 > x and y2 > y:
                out.append((x, y, x2, y2))
        return out
    except:
        return []

def _crop_gray(frame, x, y, x2, y2, pad=30):
    h, w = frame.shape[:2]
    crop = frame[max(0, y-pad):min(h, y2+pad), max(0, x-pad):min(w, x2+pad)]
    if crop.size == 0:
        return None
    gray  = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray  = cv2.resize(gray, (128, 128))
    gray  = cv2.equalizeHist(gray)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


# ── LBPH ────────────────────────────────────────────────────────────────────
def _train_lbph():
    global _lbph_trained, _label_map
    if not _known_faces:
        _lbph_trained = False
        return
    try:
        fl, lb, _label_map = [], [], {}
        lid = 0
        for name, faces in _known_faces.items():
            _label_map[lid] = name
            for f in faces:
                fl.append(cv2.equalizeHist(f))
                lb.append(lid)
            lid += 1
        if fl:
            _lbph.train(fl, np.array(lb))
            _lbph_trained = True
            print(f"LBPH trained: {len(fl)} samples")
    except Exception as e:
        print(f"Train error: {e}")
        _lbph_trained = False

def _recognize(gray):
    global _lbph_trained
    if not _known_faces:
        return "Unknown", 999
    if not _lbph_trained:
        _train_lbph()
    if not _lbph_trained:
        return "Unknown", 999
    try:
        label, conf = _lbph.predict(cv2.equalizeHist(gray))
        print(f"LBPH: {_label_map.get(label,'?')} conf={conf:.1f}")
        if conf < LBPH_CONFIDENCE:
            return _label_map.get(label, "Unknown"), conf
        return "Unknown", conf
    except Exception as e:
        print(f"Predict: {e}")
        return "Unknown", 999

if _known_faces:
    try:
        _train_lbph()
    except:
        pass


# ── Notifications ────────────────────────────────────────────────────────────
def _beep():
    try:
        subprocess.run(
            ['powershell', '-Command',
             '[console]::beep(1200,250); Start-Sleep -Milliseconds 80; [console]::beep(1200,250)'],
            shell=True, timeout=3
        )
    except:
        pass

def _notify(title, msg):
    try:
        subprocess.run(
            ['powershell', '-Command',
             f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); '
             f'[System.Windows.Forms.MessageBox]::Show("{msg}","{title}")'],
            shell=True, timeout=5
        )
    except:
        pass

def _wa_alert(msg):
    """Start Menu থেকে WhatsApp (Chrome PWA) খুলে 15 sec পরে message পাঠাও।"""
    if not _admin_phone:
        return
    try:
        import pyautogui, pyperclip, time as _t
        pyautogui.FAILSAFE = False

        pyautogui.press("esc")
        _t.sleep(0.3)
        pyautogui.hotkey("win")
        _t.sleep(1.5)
        pyautogui.write("WhatsApp", interval=0.08)
        _t.sleep(1.5)
        pyautogui.press("enter")
        _t.sleep(1.0)

        print("Waiting 20 seconds for WhatsApp to load...")
        _t.sleep(20.0)

        pyautogui.hotkey("ctrl", "n")
        _t.sleep(2.0)
        pyperclip.copy(_admin_phone)
        pyautogui.hotkey("ctrl", "v")
        _t.sleep(2.0)
        pyautogui.press("enter")
        _t.sleep(2.0)
        pyperclip.copy(msg)
        _t.sleep(0.5)
        pyautogui.hotkey("ctrl", "v")
        _t.sleep(1.0)
        pyautogui.press("enter")
        _t.sleep(1.0)
        pyautogui.hotkey("win", "down")
        pyautogui.hotkey("win", "down")
        print("WhatsApp sent to +" + str(_admin_phone))
    except Exception as e:
        print("WhatsApp error:", e)


# ── Visitor Dedup ────────────────────────────────────────────────────────────
def _save_visitor(frame, bbox, name):
    now  = time.time()
    last = _last_unknown_photo.get(name, 0)
    if now - last < DEDUP_MINUTES * 60:
        return None, False
    _last_unknown_photo[name] = now

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    p  = VISITORS_DIR / f"{name}_{ts}.jpg"
    cv2.imwrite(str(p), frame)

    x, y, x2, y2 = bbox
    crop = frame[max(0,y-20):min(frame.shape[0],y2+20),
                  max(0,x-20):min(frame.shape[1],x2+20)]
    cp = VISITORS_DIR / f"{name}_{ts}_face.jpg"
    if crop.size > 0:
        cv2.imwrite(str(cp), crop)

    _absence_events.append({
        "time":       datetime.now().isoformat(),
        "type":       "unknown_visitor" if name == "Unknown" else "known_visitor",
        "name":       name,
        "photo":      str(p),
        "face_photo": str(cp) if crop.size > 0 else ""
    })
    _save_absence()
    return str(p), True


# ── Camera Loop ──────────────────────────────────────────────────────────────
def _camera_loop():
    global _camera_running, _current_visitor
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("Camera unavailable.")
        _camera_running = False
        return
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    owner_in   = False
    last_alarm = last_wa = 0
    fc         = 0

    print("Vision System started!")
    while _camera_running:
        ret, frame = cap.read()
        if not ret or frame is None:
            time.sleep(0.05)
            continue
        fc += 1
        display = frame.copy()

        if fc % 3 == 0:
            faces = _detect_faces(frame)
            names = []
            for (x, y, x2, y2) in faces:
                gray = _crop_gray(frame, x, y, x2, y2)
                if gray is None:
                    continue
                name, conf = _recognize(gray) if _lbph_trained else ("Unknown", 999)
                names.append(name)
                _current_visitor = name

                color = (0,255,0) if name == OWNER_NAME else (
                    (0,255,255) if name != "Unknown" else (0,0,255)
                )
                cv2.rectangle(display, (x,y), (x2,y2), color, 2)
                cv2.putText(display, name, (x, y-8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

                if name == "Unknown":
                    photo_path, saved = _save_visitor(frame, (x,y,x2,y2), "Unknown")
                    now = time.time()
                    # Continuous alarm — every 3 seconds while unknown is present
                    if _alarm_enabled and now - last_alarm > 3:
                        last_alarm = now
                        threading.Thread(target=_beep, daemon=True).start()
                    if saved:
                        threading.Thread(
                            target=_notify,
                            args=("JARVIS ALERT", "Unknown person detected!"),
                            daemon=True
                        ).start()
                        if _admin_phone and now - last_wa > 600:
                            last_wa = now
                            msg = (f"JARVIS ALERT: Unknown person at "
                                   f"{datetime.now().strftime('%H:%M:%S')}. Photo saved.")
                            threading.Thread(
                                target=_wa_alert, args=(msg,), daemon=True
                            ).start()
                elif name != OWNER_NAME:
                    _save_visitor(frame, (x,y,x2,y2), name)

            owner_now = OWNER_NAME in names
            if owner_now and not owner_in:
                owner_in = True
                report = _get_summary()
                global _absence_events
                _absence_events = []
                _save_absence()
                if report:
                    print(f"[JARVIS] Welcome back! {report}")
            elif not owner_now and owner_in:
                owner_in = False
                _last_seen_owner = time.time()

        # Overlay
        alarm_c = (0,0,255) if _alarm_enabled else (80,80,80)
        cv2.putText(display, "ALARM:ON" if _alarm_enabled else "ALARM:OFF",
                    (10,25), cv2.FONT_HERSHEY_SIMPLEX, 0.55, alarm_c, 2)
        cv2.putText(display,
                    f"JARVIS VISION | {datetime.now().strftime('%H:%M:%S')} | Known: {len(_known_faces)}",
                    (10, display.shape[0]-8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0,212,255), 1)

        try:
            cv2.imshow("JARVIS Vision System", display)
            cv2.waitKey(1)
        except:
            pass

    cap.release()
    try:
        cv2.destroyAllWindows()
        cv2.waitKey(1)
    except:
        pass
    _camera_running = False
    print("Camera stopped.")

def _get_summary():
    if not _absence_events:
        return ""
    u = sum(1 for e in _absence_events if e.get("type") == "unknown_visitor")
    k = [e.get("name") for e in _absence_events if e.get("type") == "known_visitor"]
    p = []
    if u: p.append(f"{u} unknown visitor(s)")
    if k: p.append(f"Known: {', '.join(set(k))}")
    return " | ".join(p)


# ── Registration ──────────────────────────────────────────────────────────────
def register_face_from_camera(name, num_samples=10, admin_check=True):
    global _admin_set
    name = name.strip()
    if not name:
        return "Name required."
    if admin_check and not _admin_set and name.lower() != OWNER_NAME.lower():
        return f"First register admin ({OWNER_NAME}) before adding others."
    if not MEDIAPIPE_OK:
        return "MediaPipe not available."

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        return "Camera unavailable."
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    poses = [
        "STRAIGHT - look directly at camera",
        "STRAIGHT - stay still",
        "LEFT - slowly turn left",
        "LEFT - a bit more left",
        "RIGHT - slowly turn right",
        "RIGHT - a bit more right",
        "UP - tilt head slightly up",
        "DOWN - tilt head slightly down",
        "STRAIGHT - normal position",
        "STRAIGHT - final scan",
    ]

    collected = []
    photo_saved = False
    count = 0
    last_cap = 0
    print(f"\nRegistering: {name} - 10 angles, 2 sec each. Q=cancel\n")

    while count < num_samples:
        ret, frame = cap.read()
        if not ret or frame is None:
            continue
        display = frame.copy()
        faces   = _detect_faces(frame)
        for (x,y,x2,y2) in faces:
            cv2.rectangle(display, (x,y), (x2,y2), (0,255,0), 2)

        pose_txt = poses[count] if count < len(poses) else "STRAIGHT"
        cv2.rectangle(display, (0,0), (640,85), (0,0,0), -1)
        cv2.putText(display, f"Step {count+1}/{num_samples}: {pose_txt}",
                    (10,32), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,150), 2)

        now  = time.time()
        wait = max(0, 2.0 - (now - last_cap))
        if faces:
            bar = int((1 - wait/2.0) * 200)
            cv2.rectangle(display, (10,50), (210,65), (40,40,40), -1)
            cv2.rectangle(display, (10,50), (10+bar,65), (0,220,0), -1)
            cv2.putText(display, f"Hold... {wait:.1f}s",
                        (220,63), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200,200,200), 1)
        else:
            cv2.putText(display, "No face — come closer!",
                        (10,63), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,80,255), 2)

        prog = int((count / num_samples) * 420)
        cv2.rectangle(display, (10,450), (430,468), (30,30,30), -1)
        cv2.rectangle(display, (10,450), (10+prog,468), (0,200,0), -1)

        cv2.imshow("JARVIS Face Registration", display)
        key = cv2.waitKey(30) & 0xFF
        if key in (ord('q'), 27):
            break
        if count >= num_samples:
            break

        if now - last_cap >= 2.0 and faces:
            gray = _crop_gray(frame, *faces[0])
            if gray is not None:
                collected.append(gray)
                count += 1
                last_cap = now
                print(f"  Sample {count}/{num_samples}: {pose_txt}")
                if not photo_saved:
                    cv2.imwrite(str(PHOTOS_DIR / f"{name}.jpg"), frame)
                    photo_saved = True
        elif not faces:
            last_cap = now - 0.3

    cap.release()
    cv2.waitKey(100)
    cv2.destroyWindow("JARVIS Face Registration")
    cv2.waitKey(100)
    cv2.destroyAllWindows()
    cv2.waitKey(100)

    if len(collected) < 3:
        return f"Only {len(collected)} samples. Need 3+. Try again."
    if name not in _known_faces:
        _known_faces[name] = []
    _known_faces[name].extend(collected)
    _save_db()
    _train_lbph()
    if name.lower() == OWNER_NAME.lower():
        _admin_set = True
    return f"Face saved: {name} ({len(collected)} samples)"


# ── Function Tools ────────────────────────────────────────────────────────────

@function_tool
async def start_face_system() -> str:
    """Face recognition চালু করো।"""
    global _camera_running, _camera_thread
    if _camera_running:
        return "Vision system already running."
    _camera_running = True
    _camera_thread  = threading.Thread(target=_camera_loop, daemon=True)
    _camera_thread.start()
    import asyncio
    await asyncio.sleep(0.5)
    return "Vision System started!"

@function_tool
async def stop_face_system() -> str:
    """Face recognition বন্ধ করো।"""
    global _camera_running
    _camera_running = False
    return "Vision System stopping..."

@function_tool
async def register_new_face(name: str) -> str:
    """নতুন face register করো। Jobair আগে register করতে হবে।"""
    import concurrent.futures, asyncio
    try:
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as pool:
            result = await loop.run_in_executor(
                pool, register_face_from_camera, name.strip()
            )
        return result
    except Exception as e:
        return f"Error: {e}"

@function_tool
async def list_known_faces() -> str:
    """Saved faces দেখাও।"""
    if not _known_faces:
        return "No faces saved."
    lines = [f"Saved ({len(_known_faces)}):"]
    for n, f in _known_faces.items():
        lines.append(f"  {n}{' [ADMIN]' if n==OWNER_NAME else ''} — {len(f)} samples")
    return "\n".join(lines)

@function_tool
async def delete_face(name: str) -> str:
    """Face delete করো।"""
    name = name.strip()
    if name == OWNER_NAME:
        return "Cannot delete admin."
    if name not in _known_faces:
        return f"'{name}' not found."
    del _known_faces[name]
    _save_db()
    _train_lbph()
    p = PHOTOS_DIR / f"{name}.jpg"
    if p.exists():
        p.unlink()
    return f"'{name}' deleted."

@function_tool
async def set_alarm(enabled: bool) -> str:
    """Stranger alarm on/off করো।"""
    global _alarm_enabled
    _alarm_enabled = enabled
    return f"Alarm {'ON' if enabled else 'OFF'}."

@function_tool
async def set_whatsapp_number(phone: str) -> str:
    """WhatsApp number set করো। Format: 971XXXXXXXXX"""
    global _admin_phone
    _admin_phone = phone.strip().replace("+","").replace(" ","")
    return f"WhatsApp number: +{_admin_phone}"

@function_tool
async def get_current_emotion() -> str:
    """Emotion জানো।"""
    return f"Emotion: {_current_emotion}"

@function_tool
async def who_is_in_front() -> str:
    """Camera তে কে আছে।"""
    if not _camera_running:
        return "Vision system not running."
    if not _current_visitor:
        return "No one detected."
    if _current_visitor == OWNER_NAME:
        return f"{OWNER_NAME} is here."
    if _current_visitor == "Unknown":
        return "Unknown person detected!"
    return f"Person: {_current_visitor}"

@function_tool
async def get_absence_report() -> str:
    """Absence report দেখাও।"""
    if not _absence_events:
        return "Nothing happened while away."
    u = [e for e in _absence_events if e.get("type") == "unknown_visitor"]
    k = [e for e in _absence_events if e.get("type") == "known_visitor"]
    lines = [f"Absence Report ({len(_absence_events)} events):"]
    if u:
        lines.append(f"\nUnknown: {len(u)}")
        for e in u[-5:]:
            t = e.get("time","")[:16].replace("T"," ")
            lines.append(f"   [{t}] Face: {e.get('face_photo','')}")
    if k:
        seen = {}
        for e in k:
            seen[e.get("name","?")] = e.get("time","")[:16].replace("T"," ")
        lines.append(f"\nKnown: {len(k)}")
        for n, t in seen.items():
            lines.append(f"   {n} — {t}")
    return "\n".join(lines)

@function_tool
async def get_visitor_stats() -> str:
    """Visitor statistics দেখাও।"""
    total  = len(_absence_events)
    u      = sum(1 for e in _absence_events if e.get("type") == "unknown_visitor")
    photos = list(VISITORS_DIR.glob("*.jpg"))
    return f"Stats:\n  Total: {total}\n  Unknown: {u}\n  Known: {total-u}\n  Photos: {len(photos)}"

@function_tool
async def take_visitor_photo(name: str = "visitor") -> str:
    """Photo তোলো।"""
    try:
        cap = cv2.VideoCapture(CAMERA_INDEX)
        ret, frame = cap.read()
        cap.release()
        if not ret:
            return "Could not capture."
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        p  = VISITORS_DIR / f"{name}_{ts}.jpg"
        cv2.imwrite(str(p), frame)
        return f"Photo: {p}"
    except Exception as e:
        return f"Error: {e}"

@function_tool
async def clear_absence_log() -> str:
    """Absence log clear করো।"""
    global _absence_events
    _absence_events = []
    _save_absence()
    return "Absence log cleared."


# ── Setup ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    if "--setup" in sys.argv:
        print("=" * 55)
        print(f"  JARVIS Setup — Register {OWNER_NAME} (Admin)")
        print("=" * 55)
        result = register_face_from_camera(OWNER_NAME, num_samples=10, admin_check=False)
        print(result)
    else:
        print(f"Usage: python {__file__} --setup")