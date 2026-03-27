# ==============================
# Jarvis Live Server
# UI এবং AI এর মধ্যে bridge
# ==============================

from flask import Flask, jsonify, request, Response
from flask_cors import CORS
import json
import time
import threading
import queue
import base64
import cv2
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

# ── Live State ─────────────────────────────────────────────────────────────
state = {
    "status": "online",
    "is_speaking": False,
    "is_listening": False,
    "current_command": "",
    "last_response": "",
    "emotion": "neutral",
    "face_detected": False,
    "face_name": "",
    "alarm_enabled": True,
    "uptime_start": time.time(),
    "messages": [],
    "active_tools": [],
    "system": {
        "cpu": 0,
        "ram": 0,
        "battery": 0,
        "battery_charging": False,
    }
}

# Event queue for SSE
event_queue = queue.Queue()

# ── Helper ─────────────────────────────────────────────────────────────────

def push_event(event_type, data):
    """Push event to all connected clients."""
    event_queue.put({"type": event_type, "data": data, "time": datetime.now().isoformat()})


def add_message(role, text, tool=None, status="done"):
    """Add message to conversation log."""
    msg = {
        "id": int(time.time() * 1000),
        "role": role,
        "text": text,
        "tool": tool,
        "status": status,
        "time": datetime.now().strftime("%H:%M:%S")
    }
    state["messages"].append(msg)
    if len(state["messages"]) > 100:
        state["messages"] = state["messages"][-100:]
    push_event("message", msg)
    return msg


# ── System Stats Thread ────────────────────────────────────────────────────

def update_system_stats():
    """Background thread — system stats update করো।"""
    import psutil
    while True:
        try:
            cpu = psutil.cpu_percent(interval=1)
            ram = psutil.virtual_memory().percent
            battery = psutil.sensors_battery()
            state["system"]["cpu"] = cpu
            state["system"]["ram"] = ram
            if battery:
                state["system"]["battery"] = round(battery.percent)
                state["system"]["battery_charging"] = battery.power_plugged
            push_event("system", state["system"])
        except:
            pass
        time.sleep(3)

threading.Thread(target=update_system_stats, daemon=True).start()


# ── Face Camera Thread ─────────────────────────────────────────────────────

_camera_active = False
_camera_thread = None
_latest_frame = None

def camera_loop():
    global _camera_active, _latest_frame
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    while _camera_active:
        ret, frame = cap.read()
        if not ret:
            continue

        # Draw overlay
        cv2.putText(frame, f"JARVIS VISION | {datetime.now().strftime('%H:%M:%S')}",
                    (10, frame.shape[0]-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0,212,255), 1)

        # Encode to JPEG
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        _latest_frame = base64.b64encode(buffer).decode('utf-8')

        # Try face detection
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision
            # Simple detection
        except:
            pass

        time.sleep(0.1)  # ~10 fps

    cap.release()
    _latest_frame = None


# ── API Routes ─────────────────────────────────────────────────────────────

@app.route('/api/state')
def get_state():
    """Current state return করো।"""
    return jsonify({
        **state,
        "uptime": int(time.time() - state["uptime_start"]),
        "messages": state["messages"][-50:]
    })


@app.route('/api/message', methods=['POST'])
def post_message():
    """UI থেকে message আসলে handle করো।"""
    data = request.json
    text = data.get('text', '').strip()
    if not text:
        return jsonify({"error": "empty"})

    add_message("user", text)
    state["current_command"] = text
    state["is_listening"] = False
    push_event("state_change", {"current_command": text, "is_listening": False})

    return jsonify({"ok": True})


@app.route('/api/command', methods=['POST'])
def jarvis_command():
    """Jarvis এর action update করো।"""
    data = request.json
    action = data.get('action')

    if action == 'speaking_start':
        state["is_speaking"] = True
        state["last_response"] = data.get('text', '')
        add_message("jarvis", data.get('text', ''), status="speaking")
        push_event("state_change", {"is_speaking": True})

    elif action == 'speaking_end':
        state["is_speaking"] = False
        push_event("state_change", {"is_speaking": False})

    elif action == 'listening_start':
        state["is_listening"] = True
        push_event("state_change", {"is_listening": True})

    elif action == 'listening_end':
        state["is_listening"] = False
        push_event("state_change", {"is_listening": False})

    elif action == 'tool_start':
        tool_name = data.get('tool', '')
        state["active_tools"].append(tool_name)
        state["current_command"] = f"Running: {tool_name}"
        add_message("tool", f"⚡ {tool_name} চালানো হচ্ছে...", tool=tool_name, status="running")
        push_event("tool_start", {"tool": tool_name})

    elif action == 'tool_end':
        tool_name = data.get('tool', '')
        result = data.get('result', '')
        if tool_name in state["active_tools"]:
            state["active_tools"].remove(tool_name)
        add_message("tool_result", result, tool=tool_name, status="done")
        push_event("tool_end", {"tool": tool_name, "result": result})

    elif action == 'face_detected':
        state["face_detected"] = True
        state["face_name"] = data.get('name', 'Unknown')
        state["emotion"] = data.get('emotion', 'neutral')
        push_event("face", {"name": state["face_name"], "emotion": state["emotion"]})

    elif action == 'face_lost':
        state["face_detected"] = False
        state["face_name"] = ""
        push_event("face", {"name": "", "emotion": "neutral"})

    return jsonify({"ok": True})


@app.route('/api/camera/start', methods=['POST'])
def start_camera():
    global _camera_active, _camera_thread
    if not _camera_active:
        _camera_active = True
        _camera_thread = threading.Thread(target=camera_loop, daemon=True)
        _camera_thread.start()
    return jsonify({"ok": True})


@app.route('/api/camera/stop', methods=['POST'])
def stop_camera():
    global _camera_active
    _camera_active = False
    return jsonify({"ok": True})


@app.route('/api/camera/frame')
def get_frame():
    """Latest camera frame return করো।"""
    if _latest_frame:
        return jsonify({"frame": _latest_frame, "active": True})
    return jsonify({"frame": None, "active": False})


@app.route('/api/events')
def sse_events():
    """Server-Sent Events — real-time updates।"""
    def generate():
        while True:
            try:
                event = event_queue.get(timeout=30)
                yield f"data: {json.dumps(event)}\n\n"
            except queue.Empty:
                yield f"data: {json.dumps({'type': 'ping'})}\n\n"

    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Access-Control-Allow-Origin': '*',
        }
    )


@app.route('/api/clear', methods=['POST'])
def clear_messages():
    state["messages"] = []
    push_event("clear", {})
    return jsonify({"ok": True})


if __name__ == '__main__':
    print("🚀 Jarvis Live Server starting on http://localhost:5001")
    app.run(host='0.0.0.0', port=5001, debug=False, threaded=True)