"""Visal ka Internet PC — cloud desktop (pehla version, 2027-01-01).

PC jaisa desktop: file manager, app/tool installer, team members
ke desk, kaam baantne wala board, sabki report ek jagah.
Look: gulabi-safed-sunehri premium detailing (Visal ki bheji video
ki style se prerit, apni original design) — nakashdaar kinari,
satin chamak, sparkle sitare, naram roshni.
Sach wali had: ye pehla version hai. Board ke kaam browser me
save hote hain (localStorage), server par permanent nahi — server
restart par purana data ja sakta hai, isliye yahan jhootha daava
nahi. Asli file upload/install agle version me aayega; abhi
installer me kaun se tool lage hain aur naya jodne ka tareeka hai.
"""

PAGE = """<!DOCTYPE html><html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Visal ka Internet PC</title><style>
*{box-sizing:border-box}body{margin:0;font-family:sans-serif;color:#5a2438;
background:radial-gradient(1200px 700px at 50% -10%,#fff5f9,#fde3ee 45%,#f7c9dd 100%);
min-height:100vh;overflow-x:hidden}
#sparkle{position:fixed;inset:0;pointer-events:none;z-index:0}
.wrap{position:relative;z-index:1;max-width:980px;margin:auto;padding:14px}
.topbar{display:flex;align-items:center;gap:10px;padding:12px 16px;border-radius:20px;
background:linear-gradient(160deg,rgba(255,255,255,.92),rgba(255,231,240,.88));
border:2px solid #e9b8cd;outline:1px solid #d4af37;outline-offset:-6px;
box-shadow:0 10px 34px rgba(214,120,165,.35),inset 0 1px 0 #fff}
.logo{font-size:30px;filter:drop-shadow(0 3px 6px rgba(212,175,55,.6))}
h1{margin:0;font-size:22px;color:#a13d63;letter-spacing:.4px}
.sub{font-size:12.5px;color:#9a5b74}
.clock{margin-left:auto;text-align:right;font-weight:800;color:#a13d63;font-size:15px}
.clock small{display:block;font-weight:600;color:#b07a8f;font-size:11px}
.icons{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));gap:12px;margin:16px 0}
.icon{cursor:pointer;text-align:center;padding:16px 6px 12px;border-radius:18px;
background:linear-gradient(165deg,#ffffff,#ffeef5);border:1.5px solid #eec3d5;
box-shadow:0 6px 18px rgba(214,120,165,.28),inset 0 1px 0 #fff;
transition:transform .18s,box-shadow .18s;animation:rise .6s ease both}
.icon:hover{transform:translateY(-4px) scale(1.03);
box-shadow:0 14px 28px rgba(214,120,165,.42),0 0 0 2px #d4af37 inset}
.icon .e{font-size:34px;display:block;filter:drop-shadow(0 4px 6px rgba(190,90,130,.45))}
.icon b{font-size:13px;color:#8c3357}
@keyframes rise{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}
.win{display:none;border-radius:20px;padding:18px;margin:14px 0;
background:linear-gradient(165deg,rgba(255,255,255,.96),rgba(255,240,246,.94));
border:2px solid #e9b8cd;outline:1px solid #d4af37;outline-offset:-7px;
box-shadow:0 16px 44px rgba(190,90,130,.35);animation:rise .45s ease both}
.win.open{display:block}
.win h2{margin:0 0 4px;color:#a13d63;font-size:19px}
.win .note{font-size:12.5px;color:#9a5b74;margin-bottom:12px;line-height:1.5}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:11px}
.card{background:linear-gradient(160deg,#fff,#fff2f7);border:1.5px solid #f0c9da;
border-radius:16px;padding:13px;box-shadow:inset 0 1px 0 #fff,0 4px 12px rgba(214,120,165,.20)}
.card .e{font-size:26px}.card b{color:#8c3357;display:block;margin:4px 0 2px}
.card p{margin:0;font-size:12.5px;color:#8a5a6e;line-height:1.45}
.tag{display:inline-block;font-size:11px;font-weight:800;padding:2px 9px;border-radius:99px;
background:linear-gradient(90deg,#f6c453,#d4af37);color:#5c4300;margin-top:7px;
box-shadow:0 2px 6px rgba(212,175,55,.5)}
.tag.pink{background:linear-gradient(90deg,#f9a8c9,#e56ba0);color:#fff}
.tag.grey{background:#ead9e0;color:#8a5a6e;box-shadow:none}
.row{display:flex;gap:10px;align-items:center;padding:10px 4px;border-bottom:1px dashed #eec3d5;
font-size:14px;line-height:1.45}.row:last-child{border-bottom:0}
.row .e{font-size:20px}.row small{color:#9a5b74;display:block;font-size:12px}
a{color:#c2437c;font-weight:800;text-decoration:none}
.board{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.col{background:rgba(255,255,255,.65);border:1.5px dashed #e5aec6;border-radius:16px;padding:12px}
.col h3{margin:0 0 10px;font-size:14px;color:#a13d63}
.task{background:#fff;border:1.5px solid #f0c9da;border-left:5px solid #e56ba0;
border-radius:12px;padding:10px;margin-bottom:9px;font-size:13.5px;line-height:1.45;
box-shadow:0 3px 10px rgba(214,120,165,.22)}
.task b{color:#8c3357}.task small{color:#9a5b74;display:block}
.task button{margin-top:7px;margin-right:6px;border:0;cursor:pointer;font-weight:800;
font-size:11.5px;padding:5px 11px;border-radius:99px;color:#fff;
background:linear-gradient(90deg,#f08bb6,#d84f8c);box-shadow:0 3px 8px rgba(216,79,140,.45)}
.task button.gold{background:linear-gradient(90deg,#f6c453,#c99a1e);color:#4d3800}
form.add{display:grid;grid-template-columns:1fr;gap:9px;margin-bottom:14px}
form.add input,form.add select{padding:12px;border-radius:13px;border:1.5px solid #e5aec6;
font-size:14px;background:#fff;color:#5a2438;width:100%}
form.add button{border:0;cursor:pointer;font-weight:900;font-size:15px;padding:13px;
border-radius:13px;color:#fff;background:linear-gradient(90deg,#f08bb6,#d84f8c);
box-shadow:0 8px 20px rgba(216,79,140,.45)}
@media(min-width:640px){form.add{grid-template-columns:2fr 1fr auto}}
.dock{position:sticky;bottom:10px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap;
padding:10px;border-radius:99px;background:rgba(255,255,255,.85);border:1.5px solid #e9b8cd;
box-shadow:0 12px 30px rgba(190,90,130,.35);backdrop-filter:blur(8px);z-index:2}
.dock button{border:0;cursor:pointer;font-size:20px;width:48px;height:48px;border-radius:50%;
background:linear-gradient(160deg,#fff,#ffe3ef);box-shadow:0 4px 12px rgba(214,120,165,.4);
transition:transform .15s}.dock button:hover{transform:translateY(-5px) scale(1.12)}
.foot{text-align:center;font-size:12px;color:#a06a80;padding:16px 6px 26px;line-height:1.6}
</style></head><body><canvas id="sparkle"></canvas><div class="wrap">
<div class="topbar"><div class="logo">🎀</div><div>
<h1>Visal ka Internet PC</h1>
<div class="sub">Hamara AI yahin kaam karega — file, installer, team desk, kaam board, report</div>
</div><div class="clock"><span id="clk">--:--</span><small id="dt"></small></div></div>

<div class="icons" id="icons"></div>
<div id="wins"></div>

<div class="dock" id="dock"></div>
<div class="foot">Pehla version hai Visal — board ke kaam is browser me save hote hain,
server par permanent wala hissa agle version me aayega.<br>
Upload/post, paisa, login — in par tumhari permission pakki rahegi.</div>
</div><script>
const MEMBERS=[
["🌸","Maki","Main coordinator — saara kaam, report, Visal se baat"],
["🤖","Adam","Cloud dost — plan, script, team ko kaam baantna"],
["🎬","Editor","Video edit — hook, caption, beat cut, cinematic grade"],
["🔍","Quality Checker","Kami pakadna — hook, title, thumbnail, voice"],
["📈","Trend Scout","Trending topic aur first-frame idea"],
["💬","Community Dost","Comment padhna, jawab, best comment se agli video"],
["♟️","Ayanokoji","Overseer — sab par nazar, discipline"],
["🚨","Security","High Alert — sirf Visal ki awaaz pehchanna, account safety, spam/fraud pakadna"],
["🛡️","Jaguar Risk","Risk ginna — loss limit ki raksha"],
["💻","Jaguar Coding","Code likhna, app banana"],
["🔎","Jaguar Research","Search, jaankari, sach check"],
["🧭","Jaguar Navigator","Raasta, plan, agla step"],
["📚","Jaguar Knowledge","Yaad, note, purani baat"],
["🔧","Jaguar Developer","Tool banana, system sudharna"]];
const TOOLS=[
["🧠","Gemini AI","Team ki sochne wali taakat","Laga hai"],
["🎙️","Voice Room","Meeting room — bol kar baat, agent jawab","Laga hai"],
["🎬","Video Render","Script se draft video banana","Laga hai"],
["🖼️","Thumbnail Maker","3 cover option banana","Laga hai"],
["🔎","Web Search","Trend aur jaankari dhundhna","Laga hai"],
["📱","Jarvis Bridge","Phone se video/photo/screen Maki tak","Laga hai"],
["📊","Trading Analyzer","Teen timeframe, delta, footprint signal","Laga hai"],
["🎮","Game Maker","Cake Duniya, Survival game jaise game","Laga hai"],
["📁","File Upload","PC me apni file rakhna","Agle version me"],
["🧩","Naya Tool Jodo","Maki ko bolo kaun sa tool chahiye — pehle check hoga free hai ya nahi, phir lagega","Bol kar"]];
const FILES=[
["🎥","Videos","Kahani parts, Carry clips, 2027 video","/dashboard"],
["🎮","Games","Cake Duniya Game, RAAKH SE UTHA","/dashboard"],
["🏆","Team Dashboard","Channels, accounts, P&L, har agent ka kaam","/dashboard"],
["💬","Meeting Room","Team se bol kar baat karo","/room"],
["🐆","Jaguar AI","6 agent — Risk, Coding, Research, Navigator, Knowledge, Developer","/jaguar"],
["🎭","Personalities","Team ke anime roop aur awaaz","/personalities"]];
const WINS=[
["files","📁","Files","Hamari saari cheezein ek jagah — dabao, wahi khulega."],
["installer","🧩","App / Tool Installer","Kaun se tool lage hain, aur naya kaise lagega. Paisa wala tool bina tumhari permission kabhi nahi."],
["desks","🪑","Team ke Desk","Har member ka apna desk — kaun kya karta hai."],
["board","📌","Kaam Baantne Wala Board","Kaam likho, member chuno — board par dikhega kaun kya kar raha hai."],
["reports","📋","Sabki Report","Ek jagah saari report — dashboard, room aur server ki haalat."]];
const icons=document.getElementById('icons'),wins=document.getElementById('wins'),
dock=document.getElementById('dock');
WINS.forEach(function(w,i){
 const d=document.createElement('div');d.className='icon';
 d.style.animationDelay=(i*70)+'ms';
 d.innerHTML='<span class="e">'+w[1]+'</span><b>'+w[2]+'</b>';
 d.onclick=function(){openWin(w[0])};icons.appendChild(d);
 const b=document.createElement('button');b.textContent=w[1];b.title=w[2];
 b.onclick=function(){openWin(w[0])};dock.appendChild(b);
 const s=document.createElement('section');s.className='win';s.id='win-'+w[0];
 s.innerHTML='<h2>'+w[1]+' '+w[2]+'</h2><div class="note">'+w[3]+'</div><div id="body-'+w[0]+'"></div>';
 wins.appendChild(s);});
function openWin(id){
 document.querySelectorAll('.win').forEach(function(s){s.classList.remove('open')});
 const s=document.getElementById('win-'+id);s.classList.add('open');
 s.scrollIntoView({behavior:'smooth',block:'start'});}
/* Files */
document.getElementById('body-files').innerHTML=FILES.map(function(f){
 return '<div class="row"><span class="e">'+f[0]+'</span><div><a href="'+f[3]+'">'+f[1]+
 '</a><small>'+f[2]+'</small></div></div>'}).join('');
/* Installer */
document.getElementById('body-installer').innerHTML='<div class="grid">'+TOOLS.map(function(t){
 const cls=t[3]==='Laga hai'?'tag':(t[3]==='Bol kar'?'tag pink':'tag grey');
 return '<div class="card"><span class="e">'+t[0]+'</span><b>'+t[1]+'</b><p>'+t[2]+
 '</p><span class="'+cls+'">'+t[3]+'</span></div>'}).join('')+'</div>';
/* Desks */
document.getElementById('body-desks').innerHTML='<div class="grid">'+MEMBERS.map(function(m){
 return '<div class="card"><span class="e">'+m[0]+'</span><b>'+m[1]+'</b><p>'+m[2]+
 '</p><span class="tag pink" id="desk-'+m[1].replace(/\\s/g,'')+'">Desk khaali hai</span></div>'}).join('')+'</div>';
/* Board */
let tasks=[];try{tasks=JSON.parse(localStorage.getItem('visal-pc-board')||'[]')}catch(e){tasks=[]}
function saveBoard(){try{localStorage.setItem('visal-pc-board',JSON.stringify(tasks))}catch(e){}}
function renderBoard(){
 const cols=[['todo','📝 Karna hai'],['doing','⏳ Chal raha hai'],['done','✅ Ho gaya']];
 let h='<form class="add" id="addForm"><input id="taskText" maxlength="140" '+
 'placeholder="Kaam likho — jaise: Part 10 ki script ready karo" required>'+
 '<select id="taskWho">'+MEMBERS.map(function(m){return '<option>'+m[1]+'</option>'}).join('')+
 '</select><button type="submit">Kaam Baanto 🎀</button></form><div class="board">';
 cols.forEach(function(c){
  h+='<div class="col"><h3>'+c[1]+'</h3>';
  const list=tasks.filter(function(t){return t.st===c[0]});
  if(!list.length)h+='<div class="task"><small>Abhi kuch nahi</small></div>';
  list.forEach(function(t){
   h+='<div class="task"><b>'+t.who+'</b>'+t.text+'<small>'+t.at+'</small>';
   if(t.st==='todo')h+='<button data-i="'+t.id+'" data-go="doing">Shuru karo</button>';
   if(t.st==='doing')h+='<button class="gold" data-i="'+t.id+'" data-go="done">Ho gaya</button>';
   if(t.st==='done')h+='<button data-i="'+t.id+'" data-go="todo">Phir kholo</button>';
   h+='</div>';});
  h+='</div>';});
 h+='</div>';
 document.getElementById('body-board').innerHTML=h;
 document.getElementById('addForm').onsubmit=function(ev){ev.preventDefault();
  const text=document.getElementById('taskText').value.trim();if(!text)return;
  tasks.unshift({id:Date.now(),text:text.replace(/</g,'&lt;'),
   who:document.getElementById('taskWho').value,st:'todo',
   at:new Date().toLocaleString('hi-IN')});
  saveBoard();renderBoard();};
 document.querySelectorAll('#body-board .task button').forEach(function(b){
  b.onclick=function(){const t=tasks.find(function(x){return x.id==b.dataset.i});
   if(t){t.st=b.dataset.go;saveBoard();renderBoard();}};});
 /* Desk par haalat */
 MEMBERS.forEach(function(m){
  const el=document.getElementById('desk-'+m[1].replace(/\\s/g,''));
  if(!el)return;
  const mine=tasks.filter(function(t){return t.who===m[1]&&t.st!=='done'});
  el.textContent=mine.length?('Kaam chal raha hai: '+mine.length):'Desk khaali hai';});}
renderBoard();
/* Reports */
document.getElementById('body-reports').innerHTML=
 '<div class="row"><span class="e">🏆</span><div><a href="/dashboard">Team Dashboard</a>'+
 '<small>Channels, views, accounts, paper P&L, har agent ka kaam</small></div></div>'+
 '<div class="row"><span class="e">💬</span><div><a href="/room">Meeting Room</a>'+
 '<small>Team se baat, Quality Checker report, script polish</small></div></div>'+
 '<div class="row"><span class="e">☁️</span><div><b>Server ki haalat</b>'+
 '<small id="health">Check ho raha hai…</small></div></div>';
fetch('/health').then(function(r){return r.json()}).then(function(d){
 document.getElementById('health').textContent=
  'PC chal raha hai ✅ Model: '+(d.model||'?')+' | Aaj ke AI jawab: '+
  (d.used_today!=null?d.used_today:'?')+'/'+(d.daily_cap||'?')+
  ' | Maki ke pending sawaal: '+(d.maki_pending!=null?d.maki_pending:'?');
}).catch(function(){document.getElementById('health').textContent=
 'Server se jawab nahi aaya — internet jaanch karo.';});
/* Ghadi */
function tick(){const n=new Date();
 document.getElementById('clk').textContent=
  n.toLocaleTimeString('hi-IN',{hour:'2-digit',minute:'2-digit'});
 document.getElementById('dt').textContent=
  n.toLocaleDateString('hi-IN',{weekday:'long',day:'numeric',month:'long'});}
tick();setInterval(tick,20000);
/* Sparkle sitare — video wali chamak, halki */
const cv=document.getElementById('sparkle'),cx=cv.getContext('2d');let stars=[];
function sizeCv(){cv.width=innerWidth;cv.height=innerHeight;
 stars=Array.from({length:70},function(){return{x:Math.random()*cv.width,
 y:Math.random()*cv.height,r:Math.random()*2+0.6,p:Math.random()*6.28,
 s:0.008+Math.random()*0.02}});}
sizeCv();addEventListener('resize',sizeCv);
(function draw(){cx.clearRect(0,0,cv.width,cv.height);
 stars.forEach(function(st){st.p+=st.s;const a=0.25+0.65*Math.abs(Math.sin(st.p));
  cx.beginPath();cx.arc(st.x,st.y,st.r,0,6.28);
  cx.fillStyle='rgba(212,175,55,'+a+')';cx.shadowColor='rgba(240,180,90,.9)';
  cx.shadowBlur=8;cx.fill();});
 requestAnimationFrame(draw);})();
openWin('board');
</script></body></html>
"""
