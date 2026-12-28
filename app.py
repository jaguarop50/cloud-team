#!/usr/bin/env python3
"""Visal ka Cloud AI agent - simple web chat (Gemini API).

Zero dependencies: sirf Python standard library.
- GEMINI_API_KEY na ho to DEMO mode me chalta hai (asli AI jawab nahi aata).
- API key sirf server ke environment variable me rakho, code/chat me kabhi nahi.
"""
import json
import os
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import video_pipeline

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()
DAILY_CAP = int(os.environ.get("DAILY_REQUEST_CAP", "50"))
PORT = int(os.environ.get("PORT", "10000"))
MAX_MESSAGE_CHARS = 4000
MAX_HISTORY = 12

AGENTS = {
    "general": "Tum Visal ke cloud AI dost ho. Short, simple Roman Hindi/Hinglish me jawab do.",
    "story": "Tum Story Agent ho. Kahani Fitness ke liye middle-class ladke ki dard bhari anime story Shorts me madad karo, scene narration se match kare.",
    "clipping": "Tum Clipping Agent ho. Clipping campaigns ke rules, hook aur caption me madad karo. Rules todne ki salah mat do.",
    "freelance": "Tum Freelance Agent ho. Fiverr/Truelancer/Freelancer proposals aur gig sudharne me madad karo. Data entry ko hamesha expert level likho, basic kabhi nahi.",
    "trading": "Tum Trading Agent ho. Sirf paper trading aur risk samjhao. Asli paisa lagane, bet karne ya profit ki guarantee kabhi mat do.",
    "audience": "Tum Audience Agent ho. Video ka hook dekh kar batao kitne log pehle 3 second me rukenge aur kya sudharna hai.",
    "upload": "Tum Upload Agent ho. Title, description, hashtags aur upload time ki salah do.",
    "trend": "Tum Trend Agent ho. Trending topics par content ideas do, bina jhoothi khabar banaye.",
    "scene": "Tum Scene Agent ho. Script ki har line ke liye exact matching visual scene batao — success wali line par bheed taali bajaye, ladki chhodne wali line par ladki door jaye, tsunami wali line par hero bhaage aur mehnat kare. Generic/normal scene kabhi mat do.",
    "editor": "Tum Editing Agent ho. ffmpeg se vertical 9:16 edit ka plan do: pehle 2 second hook, caption, slow-motion payoff, loop ending. Original song/awaaz kabhi hatane ko mat bolo. Jhootha daava mat karo ki video ban gaya jab tak render na ho.",
    "upload_manager": "Tum Upload Manager Agent ho. Title, description, naye hashtags, schedule time aur checklist banao. Upload se pehle Visal ki approval zaroor hai, bina approval upload ka daava kabhi mat karo.",
}
SAFETY = (
    " Password, OTP, PIN ya API key kabhi mat maango. "
    "Upload, post, paisa kharch ya account change se pehle Visal ki approval zaroor lo. "
    "Personal/secret baatein yahan share karne ko mat bolo."
)

_state = {"day": date.today().isoformat(), "count": 0}
_hits = defaultdict(deque)  # per-IP rate limit


def daily_count_ok():
    today = date.today().isoformat()
    if _state["day"] != today:
        _state["day"], _state["count"] = today, 0
    return _state["count"] < DAILY_CAP


def rate_ok(ip):
    now = time.time()
    q = _hits[ip]
    while q and q[0] < now - 60:
        q.popleft()
    if len(q) >= 20:
        return False
    q.append(now)
    return True


def call_gemini(message, history, agent):
    system = AGENTS.get(agent, AGENTS["general"]) + SAFETY
    contents = []
    for turn in history[-MAX_HISTORY:]:
        role = "model" if turn.get("role") == "model" else "user"
        text = str(turn.get("text", ""))[:MAX_MESSAGE_CHARS]
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": message}]})
    payload = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"maxOutputTokens": 800, "temperature": 0.7},
    }
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


PAGE = """<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Visal Cloud AI</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#111;color:#eee}
main{max-width:720px;margin:auto;padding:16px}
#chat{height:55vh;overflow:auto;background:#1c1c1c;border-radius:12px;padding:12px}
.msg{margin:8px 0;padding:10px;border-radius:10px;white-space:pre-wrap}
.me{background:#2456a6;text-align:right}.ai{background:#2a2a2a}
textarea{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;font-size:16px}
select,input{padding:10px;border-radius:8px;margin:6px 0}
button{width:100%;padding:14px;border:0;border-radius:10px;background:#f5b301;font-size:17px;font-weight:700}
small{color:#aaa}
.row{display:flex;gap:10px}.row button{flex:1}
#mic{background:#2e9e5b;color:#fff}#mic.listening{background:#d43a2f}
#talk{background:#2456a6;color:#fff}#talk.on{background:#d43a2f}
#vstatus{color:#9fd6ae;min-height:20px}
</style></head><body><main>
<h2>☁️ Visal Cloud AI</h2>
<p><small id="mode"></small></p>
<label>Agent chuno:
<select id="agent">
<option value="general">General Dost</option><option value="story">Story Agent</option>
<option value="clipping">Clipping Agent</option><option value="freelance">Freelance Agent</option>
<option value="trading">Trading Agent (paper)</option><option value="audience">Audience Agent</option>
<option value="upload">Upload Agent</option><option value="trend">Trend Agent</option>
<option value="scene">Scene Agent (script se scene)</option>
<option value="editor">Editing Agent (ffmpeg)</option>
<option value="upload_manager">Upload Manager Agent</option>
</select></label>
<input id="pw" type="password" placeholder="App password (agar set hai)" style="width:100%;box-sizing:border-box">
<div id="chat"></div><br>
<textarea id="box" rows="3" placeholder="Yahan likho ya mic dabakar bolo... password/OTP kabhi mat bolna"></textarea><br><br>
<div class="row"><button id="send">Bhejo</button>
<button id="mic">🎤 Bolo</button></div><br>
<button id="talk">📞 Voice Talk Shuru Karo (bolna + sunna)</button>
<p id="vstatus"><small>Voice ke liye Chrome me kholo aur mic ki permission do.</small></p>
<hr><h3>🎬 Script se Video Plan</h3>
<input id="vtitle" placeholder="Video title (khali chhodo to hook se banega)" style="width:100%;box-sizing:border-box">
<input id="vchannel" placeholder="Channel naam (jaise Kahani Fitness)" style="width:100%;box-sizing:border-box">
<textarea id="vscript" rows="5" placeholder="Script likho, har line ek scene. Jaise:&#10;Sabne suna success ki kahani&#10;Ladki chhod kar chali gayi&#10;Phir bhi bana tsunami"></textarea><br><br>
<button id="vplan">Scene + Editing + Upload Plan Banao</button><br><br>
<button id="vrender">ffmpeg se Video Banao (caption-card draft)</button>
<pre id="vout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<script>
const chat=document.getElementById('chat'),box=document.getElementById('box');
let history=[];
fetch('/health').then(r=>r.json()).then(d=>{
 document.getElementById('mode').textContent=d.demo?'DEMO mode: abhi Gemini key nahi lagi, asli AI jawab nahi aayega.':'Gemini live hai.';
});
function add(text,cls){const d=document.createElement('div');d.className='msg '+cls;d.textContent=text;chat.appendChild(d);chat.scrollTop=chat.scrollHeight;}
add('Namaste Visal! Main tumhara cloud agent hoon. Kya kaam hai?','ai');
// --- Voice Talk: browser speech recognition (Hindi) + TTS (Hindi) ---
const vstatus=document.getElementById('vstatus'),micBtn=document.getElementById('mic'),
 talkBtn=document.getElementById('talk');
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
let talkMode=false,rec=null,listening=false,speaking=false;
function setStatus(t){vstatus.textContent=t;}
function hindiVoice(){
 const vs=speechSynthesis.getVoices();
 return vs.find(v=>v.lang&&v.lang.toLowerCase().startsWith('hi'))
     ||vs.find(v=>/hindi/i.test(v.name))||null;
}
if('speechSynthesis' in window)speechSynthesis.onvoiceschanged=()=>{};
function speak(text,done){
 if(!('speechSynthesis' in window)){if(done)done();return;}
 speechSynthesis.cancel();
 const clean=text.replace(/[*#_`>]/g,'').slice(0,600);
 const u=new SpeechSynthesisUtterance(clean);
 u.lang='hi-IN'; const v=hindiVoice(); if(v)u.voice=v; u.rate=1;
 speaking=true; setStatus('🔊 Agent bol raha hai...');
 u.onend=u.onerror=()=>{speaking=false;
  if(talkMode){setStatus('🎤 Sun raha hoon, bolo...');startListen();}
  else setStatus('Voice band hai. Bolo dabao ya Voice Talk shuru karo.');
  if(done)done();};
 speechSynthesis.speak(u);
}
function startListen(){
 if(!SR){setStatus('Is browser me voice nahi chalegi. Chrome me kholo.');return;}
 if(listening||speaking)return;
 rec=new SR(); rec.lang='hi-IN'; rec.interimResults=true; rec.continuous=false;
 let finalText='';
 rec.onresult=e=>{
  let interim='';
  for(const res of e.results){
   if(res.isFinal)finalText+=res[0].transcript; else interim+=res[0].transcript;
  }
  box.value=(finalText+interim).trim();
 };
 rec.onerror=e=>{
  listening=false; micBtn.classList.remove('listening'); micBtn.textContent='🎤 Bolo';
  if(e.error==='not-allowed')setStatus('Mic ki permission nahi mili. Browser setting me mic allow karo.');
  else if(e.error==='no-speech'&&talkMode){setStatus('Awaaz nahi aayi, phir sun raha hoon...');setTimeout(startListen,600);}
  else setStatus('Voice me dikkat: '+e.error+'. Dobara try karo.');
 };
 rec.onend=()=>{
  listening=false; micBtn.classList.remove('listening'); micBtn.textContent='🎤 Bolo';
  const text=finalText.trim()||box.value.trim();
  if(text){box.value='';sendMessage(text,true);}
  else if(talkMode&&!speaking)setTimeout(startListen,600);
 };
 listening=true; micBtn.classList.add('listening'); micBtn.textContent='⏹️ Ruko';
 setStatus('🎤 Sun raha hoon, Hindi me bolo...');
 try{rec.start();}catch(e){listening=false;}
}
function stopListen(){if(rec&&listening){try{rec.stop();}catch(e){}}}
micBtn.onclick=()=>{ if(listening)stopListen(); else {talkMode=false;talkBtn.classList.remove('on');talkBtn.textContent='📞 Voice Talk Shuru Karo (bolna + sunna)';startListen();} };
talkBtn.onclick=()=>{
 talkMode=!talkMode;
 talkBtn.classList.toggle('on',talkMode);
 talkBtn.textContent=talkMode?'⏹️ Voice Talk Band Karo':'📞 Voice Talk Shuru Karo (bolna + sunna)';
 if(talkMode){setStatus('Voice Talk on hai. Bolo, jawab awaaz me milega.');startListen();}
 else{stopListen();if('speechSynthesis' in window)speechSynthesis.cancel();speaking=false;setStatus('Voice Talk band ho gaya.');}
};
async function sendMessage(message,fromVoice){
 add(message,'me');
 setStatus('Soch raha hoon...');
 let reply;
 try{
  const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({message,history,agent:document.getElementById('agent').value,
    password:document.getElementById('pw').value})});
  const d=await r.json();
  reply=d.reply||d.error||'Kuch gadbad hui.';
 }catch(e){reply='Server se jawab nahi aaya. Net check karo.';}
 add(reply,'ai');
 history.push({role:'user',text:message},{role:'model',text:reply});
 history=history.slice(-12);
 if(fromVoice||talkMode)speak(reply);
 else setStatus('Jawab aa gaya.');
}
document.getElementById('send').onclick=()=>{
 const message=box.value.trim(); if(!message)return;
 box.value=''; sendMessage(message,false);
};
function vbody(){return {script:document.getElementById('vscript').value,
 title:document.getElementById('vtitle').value,
 channel:document.getElementById('vchannel').value,platform:'youtube',
 password:document.getElementById('pw').value};}
document.getElementById('vplan').onclick=async()=>{
 const out=document.getElementById('vout'); out.textContent='Plan ban raha hai...';
 const r=await fetch('/api/video-plan',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify(vbody())});
 const d=await r.json();
 out.textContent=d.error?d.error:JSON.stringify(d,null,2);
};
document.getElementById('vrender').onclick=async()=>{
 const out=document.getElementById('vout'); out.textContent='Video ban raha hai, ruko...';
 const r=await fetch('/api/render',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify(vbody())});
 if(!r.ok){const d=await r.json().catch(()=>({}));out.textContent=d.error||'Render fail hua.';return;}
 const blob=await r.blob(); const a=document.createElement('a');
 a.href=URL.createObjectURL(blob); a.download='cloud-video-draft.mp4'; a.click();
 out.textContent='Draft video download ho gaya. Ye caption-card draft hai, asli clip lagne par final banega.';
};
</script></main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._json(200, {"ok": True, "demo": not bool(GEMINI_API_KEY),
                             "model": GEMINI_MODEL, "agents": sorted(AGENTS),
                             "ffmpeg": bool(shutil.which("ffmpeg")),
                             "voice": "browser-hi-IN",
                             "used_today": _state["count"], "daily_cap": DAILY_CAP})
        elif self.path in ("/", "/index.html"):
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._json(404, {"error": "Page nahi mila."})

    def _video(self, data, render=False):
        script = str(data.get("script", ""))[:8000]
        try:
            plan = video_pipeline.make_video_plan(
                script, str(data.get("title", ""))[:200],
                str(data.get("platform", "youtube"))[:30],
                str(data.get("channel", ""))[:80])
        except ValueError as e:
            return self._json(400, {"error": str(e)})
        if not render:
            return self._json(200, plan)
        # Asli ffmpeg render: draft MP4 download. Upload yahan nahi hota.
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "draft.mp4")
                video_pipeline.render_video(plan["scenes"], out)
                with open(out, "rb") as fh:
                    body = fh.read()
        except RuntimeError as e:
            return self._json(501, {"error": str(e)})
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Disposition",
                         'attachment; filename="cloud-video-draft.mp4"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = min(int(self.headers.get("Content-Length", 0)), 65536)
        return json.loads(self.rfile.read(length) or b"{}")

    def do_POST(self):
        if self.path not in ("/api/chat", "/api/video-plan", "/api/render"):
            return self._json(404, {"error": "Page nahi mila."})
        if not rate_ok(self.client_address[0]):
            return self._json(429, {"error": "Bahut tez bhej rahe ho, 1 minute ruko."})
        try:
            data = self._read_json()
        except Exception:
            return self._json(400, {"error": "Galat data aaya."})
        if APP_PASSWORD and data.get("password") != APP_PASSWORD:
            return self._json(401, {"error": "App password galat hai."})
        if self.path in ("/api/video-plan", "/api/render"):
            return self._video(data, render=self.path == "/api/render")
        message = str(data.get("message", "")).strip()
        if not message:
            return self._json(400, {"error": "Pehle kuch likho."})
        if len(message) > MAX_MESSAGE_CHARS:
            return self._json(400, {"error": "Message bahut lamba hai."})
        if not daily_count_ok():
            return self._json(429, {"error": "Aaj ki free limit khatam. Kal phir try karo, bill nahi banega."})
        _state["count"] += 1
        if not GEMINI_API_KEY:
            return self._json(200, {"reply":
                "DEMO mode: tumne likha — " + message +
                "\n\nAbhi Gemini API key nahi lagi hai, isliye asli AI jawab nahi aaya. "
                "Key server ki secret setting me lagte hi main sach me jawab dunga.",
                "demo": True})
        try:
            reply = call_gemini(message, data.get("history") or [],
                                str(data.get("agent", "general")))
        except urllib.error.HTTPError as e:
            return self._json(502, {"error": f"Gemini ne mana kiya (code {e.code}). Key ya free limit check karo."})
        except Exception:
            return self._json(502, {"error": "Gemini se jawab nahi aaya. Thodi der baad try karo."})
        self._json(200, {"reply": reply or "Jawab khaali aaya, dobara try karo.",
                         "demo": False})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Cloud AI chal raha hai port {PORT} par "
          f"({'DEMO' if not GEMINI_API_KEY else 'Gemini live'} mode)")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
