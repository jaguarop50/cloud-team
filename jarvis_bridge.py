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
_security_sync = None      # latest security seal receipt (record kabhi nahi)
_security_history = []     # pichhle seal, rollback pakadne ke liye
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


def rate_ok(ip):
    """Jarvis ki apni rate hadh: sahi code wale phone ki voice,
    event aur result post aam website wali 20/minute hadh me na
    atkein (2027-01-01: status ping chal raha tha par voice post
    429 par ruk sakta tha, isliye voice_log khaali dikha). Phone
    har kuch second me halchal bhej sakta hai, isliye hadh zyada
    hai, lekin band nahi hai."""
    now = _now()
    with _lock:
        hits = [t for t in _jarvis_hits.get(ip, []) if t > now - 60]
        if len(hits) >= 180:
            _jarvis_hits[ip] = hits
            return False
        hits.append(now)
        _jarvis_hits[ip] = hits
        if len(_jarvis_hits) > 1000:
            _jarvis_hits.clear()
            _jarvis_hits[ip] = hits
    return True


def add_voice_text(text):
    """Suna gaya voice command, sirf likha hua. Recording kabhi nahi."""
    global _last_maki_connect
    clean = _LONG_DIGITS.sub("[number chhupaya]", str(text or "").strip())[:500]
    if not clean:
        return False
    with _lock:
        _voice_log.append({"at": _now(), "text": clean})
        del _voice_log[:-MAX_VOICE_LOG]
        # Connect wala command voice se aaya hai to wahi connect ka
        # saboot hai, chahe alag event post ruk gaya ho.
        if clean.startswith("[MAKI CONNECT KARO]"):
            _last_maki_connect = {"at": _now(), "kind": "maki_connect",
                                  "text": clean}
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



_HEX64 = re.compile(r"^[0-9a-f]{64}$")

def add_security_sync(data):
    """Jarvis security/blockchain seal server par (v3.7).

    Asal record kabhi nahi aata — sirf kul block, ghumte kram me
    head hash (A/B pehchan chhupi), aur bahar wali ghumti layer
    ka epoch/seal. Server receipt deta hai aur peeche jaana
    (rollback: total ghata, epoch peeche, wahi epoch par alag
    seal) pakad kar HIGH ALERT flag lagata hai. Galat data par
    (None, wajah)."""
    global _security_sync
    if not isinstance(data, dict):
        return None, "data galat hai"
    try:
        total = int(data.get("total", -1))
    except (TypeError, ValueError):
        return None, "total number nahi hai"
    if total < 0 or total > 400000:
        return None, "total hadh se bahar hai"
    heads = data.get("head_hashes") or []
    totals = data.get("chain_totals") or []
    if len(heads) != 4 or any(not _HEX64.match(str(h)) for h in heads):
        return None, "head hash sahi nahi hai"
    if len(totals) != 4:
        return None, "chain total sahi nahi hai"
    try:
        totals = [max(0, min(400000, int(t))) for t in totals]
    except (TypeError, ValueError):
        return None, "chain total number nahi hai"
    if sum(totals) != total:
        return None, "chain total kul se nahi milta"
    outer = data.get("outer") or {}
    try:
        epoch = int(outer.get("epoch", 0))
        angle = int(outer.get("angle", -1))
        decoys = int(outer.get("decoys", 0))
    except (TypeError, ValueError):
        return None, "outer layer number galat hai"
    seal = str(outer.get("seal", ""))
    egg = str(outer.get("egg", ""))
    perm = str(outer.get("perm", ""))
    if epoch < 1 or not _HEX64.match(seal) or not _HEX64.match(egg):
        return None, "outer layer seal sahi nahi hai"
    if sorted(perm) != ["0", "1", "2", "3"]:
        return None, "outer layer kram sahi nahi hai"
    alert = False
    reason = ""
    if not data.get("ok", True) or not outer.get("ok", True):
        alert = True
        reason = "phone ne khud HIGH ALERT bheja hai"
    with _lock:
        prev = _security_sync
        if prev:
            if total < prev["total"]:
                alert = True
                reason = "rollback: kul block peeche gaya"
            elif epoch < prev["outer"]["epoch"]:
                alert = True
                reason = "rollback: outer layer epoch peeche gaya"
            elif epoch == prev["outer"]["epoch"] \
                    and seal != prev["outer"]["seal"]:
                alert = True
                reason = "wahi epoch par alag seal — tamper shak"
        entry = {
            "at": _now(), "total": total, "chain_totals": totals,
            "head_hashes": [str(h) for h in heads],
            "app_version": str(data.get("app_version", ""))[:20],
            "ok": bool(data.get("ok", True)),
            "outer": {"epoch": epoch, "angle": angle, "perm": perm,
                      "seal": seal, "egg": egg, "decoys": decoys},
            "alert": alert, "reason": reason,
        }
        _security_sync = entry
        _security_history.append(entry)
        del _security_history[:-100]
        return {"accepted": True, "alert": alert, "reason": reason,
                "server_at": entry["at"], "total": total,
                "epoch": epoch, "sync_count": len(_security_history)}, ""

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
            "latest_video": video_meta(),
            "latest_screen": screen_meta(),
            # Security/blockchain seal: sirf total/epoch/seal, record nahi
            "security_sync": dict(_security_sync) if _security_sync else None,
        }

# --- Video Maki ko bhejo (v2.5) + Maki Dekho Screen ---
# Video sirf tab aati hai jab Visal khud Jarvis app me video chune
# aur bhejna confirm kare. Server par sirf SABSE LATEST ek video ki
# detail, thumbnail aur (agar Visal ne bheji ho to) poori file rehti
# hai; nayi aate hi purani overwrite. Public link kabhi nahi.
# Screen frame sirf tab aata hai jab Visal khud 'Maki Dekho Screen'
# chalu kare aur Android permission popup par Allow dabaye; remote
# command se screen capture kabhi start nahi hota.
_latest_video = None       # {at, meta, thumb(bytes|None), file(bytes|None), file_type}
_latest_screen = None      # {at, data, content_type} sirf latest frame
_jarvis_hits = {}          # ip -> [samay] Jarvis ki apni rate hadh
MAX_VIDEO_BYTES = 20 * 1024 * 1024   # poori video ki hadh 20 MB
MAX_THUMB_BYTES = 400000


def add_video_meta(meta, thumb=None):
    global _latest_video
    if not isinstance(meta, dict):
        return False
    clean = {}
    for k in ("name", "mime"):
        clean[k] = str(meta.get(k, ""))[:200]
    for k in ("size", "duration_ms", "width", "height"):
        try:
            clean[k] = max(0, int(meta.get(k, 0)))
        except (TypeError, ValueError):
            clean[k] = 0
    if thumb is not None and (len(thumb) > MAX_THUMB_BYTES
                              or thumb[:2] != b"\xff\xd8"):
        thumb = None
    with _lock:
        _latest_video = {"at": _now(), "meta": clean,
                         "thumb": bytes(thumb) if thumb else None,
                         "file": None, "file_type": ""}
    return True


def add_video_file(data, content_type="video/mp4"):
    global _latest_video
    if not data or len(data) > MAX_VIDEO_BYTES:
        return False
    if not str(content_type).startswith("video/"):
        content_type = "video/mp4"
    with _lock:
        if _latest_video is None:
            _latest_video = {"at": _now(), "meta": {}, "thumb": None,
                             "file": None, "file_type": ""}
        _latest_video["file"] = bytes(data)
        _latest_video["file_type"] = content_type
        _latest_video["at"] = _now()
    return True


def latest_video():
    with _lock:
        return dict(_latest_video) if _latest_video else None


def video_meta():
    with _lock:
        if not _latest_video:
            return None
        return {"at": _latest_video["at"],
                "seconds_ago": round(_now() - _latest_video["at"]),
                "meta": dict(_latest_video["meta"]),
                "has_thumb": bool(_latest_video["thumb"]),
                "has_file": bool(_latest_video["file"]),
                "file_bytes": len(_latest_video["file"] or b"")}


def add_screen_frame(data):
    global _latest_screen
    if not data or len(data) > MAX_PHOTO_BYTES or data[:2] != b"\xff\xd8":
        return False
    with _lock:
        _latest_screen = {"at": _now(), "data": bytes(data),
                          "content_type": "image/jpeg"}
    return True


def latest_screen():
    with _lock:
        return dict(_latest_screen) if _latest_screen else None


def screen_meta():
    with _lock:
        if not _latest_screen:
            return None
        return {"at": _latest_screen["at"],
                "bytes": len(_latest_screen["data"]),
                "seconds_ago": round(_now() - _latest_screen["at"])}
