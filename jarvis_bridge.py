#!/usr/bin/env python3
"""Maki <-> Jaguar Jarvis bridge (Visal, 2026-12-31).

Maki yahan command bhejti hai, Visal ke phone par Jaguar Jarvis app
har kuch second me poll karke command leta hai, accessibility se kaam
karta hai aur result wapas bhejta hai. App me suna gaya voice command
sirf LIKHA HUA TEXT bankar yahan aata hai — asli awaaz ki recording
kabhi nahi bheji jati.

Suraksha:
- Har request par X-Jarvis-Code header chahiye. Sahi code sirf server
  ke environment variable JARVIS_BRIDGE_CODE me rakha jata hai; wahi
  code Visal khud Jarvis app me dalta hai. Code code/chat me kabhi nahi.
- JARVIS_BRIDGE_CODE set na ho (ya 8 akshar se chhota ho) to bridge
  band rehta hai — koi command nahi chalta.
- Sirf whitelist wale action chalte hain. Screen padhna, text type
  karna, OTP/password bharna is bridge me hai hi nahi.
- Command 2 minute me expire ho jata hai; purana command dobara nahi
  chalta. Voice text me lambe number (OTP jaise) chhupa diye jate hain.
- "Maki Dekho" camera (v2.4): photo sirf tab aati hai jab Visal khud
  Jarvis app me camera on kare. Server par sirf SABSE LATEST ek photo
  rehti hai (purani overwrite, history nahi), bina sahi code photo
  na aati hai na milti hai, aur photo ka koi public link nahi banta.
"""
import hmac
import os
import re
import threading
import time
import uuid

CODE = os.environ.get("JARVIS_BRIDGE_CODE", "").strip()
COMMAND_TTL = 120          # second; iske baad command expire
MAX_QUEUE = 20
MAX_VOICE_LOG = 100
MAX_EVENTS = 300
EVENT_KINDS = {"app_open", "app_close", "battery_low", "battery",
               "app_installed", "app_removed", "security", "danger", "info",
               "heartbeat", "maki_connect", "screen"}
ACTIONS = {
    "text_command",   # app ke apne command engine se: "whatsapp kholo" aadi
    "tap", "swipe", "scroll_down", "scroll_up",
    "back", "home", "recents", "notifications", "lock",
    "open_app", "speak", "ping",
    "instagram_messenger",  # Instagram khol kar upar message icon tap
}

_lock = threading.RLock()  # status() photo_meta() ko lock ke andar bulata hai
_queue = []                # pending/delivered commands
_results = {}              # id -> result dict
_voice_log = []            # [{at, text}] sirf likha hua, recording nahi
_events = []               # [{at, kind, text}] phone ki halchal, Maki status me padhti hai
_last_seen = 0.0           # app ne aakhri baar kab poll kiya
_last_heartbeat = None     # {at, text} har minute wali phone ki haalat
_last_maki_connect = None  # {at, text} Visal ne kab "Maki connect karo" bola
_latest_photo = None       # {at, data(bytes), content_type} sirf ek, latest
MAX_PHOTO_BYTES = 400000   # chhoti compressed photo hi chalegi

_LONG_DIGITS = re.compile(r"\d[\d\s-]{3,}\d")


def enabled():
    return len(CODE) >= 8


def auth_ok(header_value):
    if not enabled() or not header_value:
        return False
    return hmac.compare_digest(str(header_value).strip(), CODE)


def _now():
    return time.time()


def _pct(value):
    try:
        return max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return None


def add_command(data):
    """Maki ka command queue me dalo. Galat action par (None, wajah)."""
    action = str(data.get("action", "")).strip()
    if action not in ACTIONS:
        return None, "Ye action allowed nahi hai: " + action[:40]
    cmd = {"id": uuid.uuid4().hex[:16], "action": action,
           "created": _now(), "status": "pending"}
    if action in ("text_command", "speak"):
        text = str(data.get("text", "")).strip()[:300]
        if not text:
            return None, "text khaali hai"
        cmd["text"] = text
    if action == "open_app":
        app = str(data.get("app", "")).strip()[:80]
        if not app:
            return None, "app ka naam khaali hai"
        cmd["app"] = app
    if action in ("tap", "swipe"):
        cmd["x_pct"] = _pct(data.get("x_pct", 50))
        cmd["y_pct"] = _pct(data.get("y_pct", 50))
        if cmd["x_pct"] is None or cmd["y_pct"] is None:
            return None, "x_pct/y_pct number hona chahiye (0-100)"
    if action == "swipe":
        cmd["x2_pct"] = _pct(data.get("x2_pct", cmd["x_pct"]))
        cmd["y2_pct"] = _pct(data.get("y2_pct", cmd["y_pct"]))
        if cmd["x2_pct"] is None or cmd["y2_pct"] is None:
            return None, "x2_pct/y2_pct number hona chahiye (0-100)"
    with _lock:
        _prune()
        if len(_queue) >= MAX_QUEUE:
            return None, "Queue bhar gayi hai, thodi der ruko"
        _queue.append(cmd)
    return dict(cmd), ""


def _prune():
    now = _now()
    _queue[:] = [c for c in _queue if now - c["created"] <= COMMAND_TTL]
    for cid in [k for k, v in _results.items()
                if now - v.get("at", 0) > 3600]:
        del _results[cid]


def poll():
    """App ke liye: sabse purana pending command do, delivered mark karo."""
    global _last_seen
    with _lock:
        _last_seen = _now()
        _prune()
        for cmd in _queue:
            if cmd["status"] == "pending":
                cmd["status"] = "delivered"
                return dict(cmd)
    return None


def add_result(data):
    cid = str(data.get("id", "")).strip()[:32]
    if not cid:
        return False
    with _lock:
        _queue[:] = [c for c in _queue if c["id"] != cid]
        _results[cid] = {"id": cid, "ok": bool(data.get("ok")),
                         "message": str(data.get("message", ""))[:500],
                         "at": _now()}
    return True


def add_voice_text(text):
    """Suna gaya voice command, sirf likha hua. Recording kabhi nahi."""
    clean = _LONG_DIGITS.sub("[number chhupaya]", str(text or "").strip())[:500]
    if not clean:
        return False
    with _lock:
        _voice_log.append({"at": _now(), "text": clean})
        del _voice_log[:-MAX_VOICE_LOG]
    return True


def add_event(data):
    """Phone ki halchal: app khulna/band, kaun sa app khula hai, screen
    on/off, battery, naya app, jaanch, danger, heartbeat, Maki connect.
    Sirf app ke banaye varnan; lambe number (OTP jaise) chhupa diye jate
    hain. Heartbeat har minute aata hai, isliye wo alag rakha jata hai
    taaki baaki halchal uske neeche dab na jaye."""
    global _last_heartbeat, _last_maki_connect
    kind = str(data.get("kind", "")).strip()
    if kind not in EVENT_KINDS:
        return False
    clean = _LONG_DIGITS.sub("[number chhupaya]",
                             str(data.get("text", "")).strip())[:900]
    if not clean:
        return False
    with _lock:
        if kind == "heartbeat":
            _last_heartbeat = {"at": _now(), "kind": kind, "text": clean}
            return True
        entry = {"at": _now(), "kind": kind, "text": clean}
        if kind == "maki_connect":
            _last_maki_connect = entry
        _events.append(entry)
        del _events[:-MAX_EVENTS]
    return True


def add_photo(data):
    """Visal ke on kiye camera ki latest photo rakho. Sirf ek photo:
    nayi aate hi purani mit jati hai, history kabhi nahi banti.
    Sirf chhoti JPEG chalegi; galat/badi photo par False."""
    global _latest_photo
    if not data or len(data) > MAX_PHOTO_BYTES:
        return False
    if data[:2] != b"\xff\xd8":        # JPEG ka nishan
        return False
    with _lock:
        _latest_photo = {"at": _now(), "data": bytes(data),
                         "content_type": "image/jpeg"}
    return True


def latest_photo():
    """Latest photo {at, data, content_type} ya None. Sirf code wale
    ko milti hai (app.py auth jaanchta hai); public link nahi hai."""
    with _lock:
        return dict(_latest_photo) if _latest_photo else None


def clear_photo():
    """Latest photo mita do (test ke baad / Visal bole to)."""
    global _latest_photo
    with _lock:
        _latest_photo = None


def photo_meta():
    with _lock:
        if not _latest_photo:
            return None
        return {"at": _latest_photo["at"],
                "bytes": len(_latest_photo["data"]),
                "seconds_ago": round(_now() - _latest_photo["at"])}


def status():
    with _lock:
        _prune()
        return {
            "enabled": enabled(),
            "app_last_seen_seconds_ago": (
                round(_now() - _last_seen) if _last_seen else None),
            "queue": [dict(c) for c in _queue],
            "results": list(_results.values())[-20:],
            "voice_log": list(_voice_log[-50:]),
            "events": list(_events[-100:]),
            # Maki ki nazar: phone zinda hai ya nahi, ek nazar me
            "last_heartbeat": dict(_last_heartbeat) if _last_heartbeat else None,
            "heartbeat_seconds_ago": (
                round(_now() - _last_heartbeat["at"])
                if _last_heartbeat else None),
            "last_maki_connect": (
                dict(_last_maki_connect) if _last_maki_connect else None),
            # Maki Dekho camera: sirf samay/size, photo status me nahi
            "latest_photo": photo_meta(),
        }
