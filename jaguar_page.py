"""Jaguar AI page — Visal ke jaguar.py code ke upar, cloud-team ke andar.
6 agents, wahi keyword routing, wahi multi-provider connector.
Key sirf Render environment variable se, code me kabhi nahi.
"""
from jaguar import MasterAI

# Har agent ka brain + personality + voice (pitch/rate)
BRAIN = {
    "risk": {
        "name": "Risk Agent", "pitch": 0.6, "rate": 0.92,
        "soch": "Pehle khatra dekhta hai, phir fayda. Sakht bade-bhai jaisa.",
        "taakat": "Scam, paisa aur galat kaam turant pakadta hai.",
        "mana": "Profit ka vaada kabhi nahi, betting/trading ki salah kabhi nahi.",
        "intro": "Main Risk Agent hoon. Paisa aur khatra pehle main dekhunga, baaki baad me.",
    },
    "coding": {
        "name": "Coding Agent", "pitch": 1.1, "rate": 1.08,
        "soch": "Tez soch, chhota saaf code, pehle test.",
        "taakat": "Python aur app ka code turant likhta hai.",
        "mana": "Bina test ke code pakka nahi bolta.",
        "intro": "Main Coding Agent hoon, code wala kaam mera hai. Bolo kya banana hai?",
    },
    "research": {
        "name": "Research Agent", "pitch": 0.85, "rate": 0.95,
        "soch": "Shaant, saboot ke saath, anumaan alag rakhta hai.",
        "taakat": "Jaankari ikatthi karke saaf report deta hai.",
        "mana": "Bina source ke pakki baat nahi bolta.",
        "intro": "Main Research Agent hoon. Jo jaanna hai, main dhoondh kar launga.",
    },
    "navigator": {
        "name": "Navigator Agent", "pitch": 1.0, "rate": 1.05,
        "soch": "Bade goal ko chhote kadmon me todta hai, energetic coach jaisa.",
        "taakat": "Plan, raasta aur agla kadam saaf batata hai.",
        "mana": "Paisa, password ya login kabhi nahi maangta.",
        "intro": "Main Navigator Agent hoon. Goal bolo, raasta main bana dunga.",
    },
    "knowledge": {
        "name": "Knowledge Agent", "pitch": 0.9, "rate": 0.9,
        "soch": "Naram teacher jaisa, yaad rakhne layak note banata hai.",
        "taakat": "Mushkil baat aasan shabdon me samjhata hai.",
        "mana": "Galat jaankari yaad me nahi rakhta.",
        "intro": "Main Knowledge Agent hoon. Jo seekhna hai, main note bana dunga.",
    },
    "developer": {
        "name": "Developer Agent", "pitch": 1.05, "rate": 1.0,
        "soch": "Creative dost jaisa, chhota sudhaar pehle, bada badlav approval se.",
        "taakat": "System ko behtar banane ke idea deta hai.",
        "mana": "Bina Visal ki haan ke koi badlav lagu nahi karta.",
        "intro": "Main Developer Agent hoon. Kuch naya banana ho to main hazir hoon.",
    },
}

STYLE = (" Jawab dost-jaisi realistic baat me do, emotions ke saath, "
         "Roman Hindi me. Aisa na lage ki command di gayi hai.")


PAGE = """<!DOCTYPE html><html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jaguar AI</title><style>
body{background:#0b0f14;color:#e8eef4;font-family:sans-serif;margin:0;padding:16px}
h1{color:#ffb300}.card{background:#151c24;border-radius:14px;padding:14px;margin:10px 0}
button{background:#ffb300;border:0;border-radius:10px;padding:10px 16px;font-weight:700}
input{width:100%;padding:12px;border-radius:10px;border:1px solid #33404d;background:#0f151c;color:#fff;box-sizing:border-box}
.chip{display:inline-block;background:#1d2733;border-radius:20px;padding:6px 12px;margin:3px;cursor:pointer}
#out{white-space:pre-wrap;line-height:1.5}.small{color:#9fb0c0;font-size:13px}
</style></head><body><h1>🐆 Jaguar AI</h1>
<p class="small">6 agents — task likho, sahi agent khud jawab dega.</p>
<div id="chips"></div>
<div class="card"><input id="task" placeholder="Apna task likho...">
<p><button onclick="ask()">Bhejo</button>
<button onclick="speak()">🔊 Suno</button></p>
<div id="out"></div></div><div id="brain"></div>
<script>
let agents={},lastPitch=1,lastRate=1,lastText='';
fetch('/api/jaguar/agents').then(r=>r.json()).then(d=>{agents=d;
 document.getElementById('chips').innerHTML=Object.keys(d).map(k=>
  `<span class="chip" onclick="intro('${k}')">${d[k].name}</span>`).join('');
 document.getElementById('brain').innerHTML=Object.values(d).map(a=>
  `<div class="card"><b>${a.name}</b><div class="small">Soch: ${a.soch}<br>Taakat: ${a.taakat}<br>Mana: ${a.mana}</div></div>`).join('');});
function intro(k){const a=agents[k];lastPitch=a.pitch;lastRate=a.rate;lastText=a.intro;
 document.getElementById('out').textContent=a.name+': '+a.intro;speak();}
async function ask(){const t=document.getElementById('task').value;
 document.getElementById('out').textContent='Soch raha hai...';
 const r=await fetch('/api/jaguar/ask',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({task:t})});const d=await r.json();
 lastPitch=d.pitch;lastRate=d.rate;lastText=d.result;
 document.getElementById('out').textContent=d.agent+':\\n'+d.result;}
function speak(){if(!lastText)return;const u=new SpeechSynthesisUtterance(lastText);
 u.lang='hi-IN';u.pitch=lastPitch;u.rate=lastRate;speechSynthesis.speak(u);}
</script></body></html>"""



_jaguar = None

def _get_jaguar():
    global _jaguar
    if _jaguar is None:
        _jaguar = MasterAI()
        for key, agent in list(_jaguar.agents.items()) + [("developer", _jaguar.developer)]:
            if key in BRAIN:
                agent.role = agent.role + STYLE
    return _jaguar

def jaguar_ask(task):
    jaguar = _get_jaguar()
    agent = jaguar.route(task)
    result = agent.work(task)
    key = next((k for k, v in BRAIN.items() if v["name"] == agent.name), "developer")
    return {"agent": agent.name, "result": result,
            "pitch": BRAIN[key]["pitch"], "rate": BRAIN[key]["rate"]}
