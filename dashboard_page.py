"""Hamari Team Dashboard — group meeting room ke andar, sem waise ke waise.
Saare hisse: clips count, channels clickable, har account, paper P&L, har agent ka kaam.
Animation: entry, cards ek-ek karke, numbers gin kar, glow/particles — phone par halka.
Numbers 2026-12-31 subah ki briefing ke hisaab se, date ke saath.
"""

PAGE = """<!DOCTYPE html><html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hamari Team Dashboard</title><style>
*{box-sizing:border-box}body{background:#070b12;color:#e8eef4;font-family:sans-serif;margin:0;padding:16px;overflow-x:hidden}
#stars{position:fixed;inset:0;pointer-events:none;z-index:0}
.wrap{position:relative;z-index:1;max-width:900px;margin:auto}
h1{color:#ffb300;text-shadow:0 0 24px rgba(255,179,0,.55);animation:drop .7s ease both;margin:4px 0}
.sub{color:#9fb0c0;animation:fade 1s .2s ease both}
@keyframes drop{from{opacity:0;transform:translateY(-26px) scale(.96)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes rise{from{opacity:0;transform:translateY(28px)}to{opacity:1;transform:none}}
.card{background:linear-gradient(160deg,#141e2a,#0e1622);border:1px solid #24344a;border-radius:16px;padding:16px;margin:12px 0;box-shadow:0 0 18px rgba(0,180,255,.10);animation:rise .65s ease both}
.card:nth-of-type(2){animation-delay:.10s}.card:nth-of-type(3){animation-delay:.20s}
.card:nth-of-type(4){animation-delay:.30s}.card:nth-of-type(5){animation-delay:.40s}
.card:nth-of-type(6){animation-delay:.50s}.card:nth-of-type(7){animation-delay:.60s}
.card:nth-of-type(8){animation-delay:.70s}
h2{color:#38d6ff;margin:0 0 10px;font-size:19px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.stat{background:#0b1420;border:1px solid #22354d;border-radius:14px;padding:14px;text-align:center}
.num{font-size:30px;font-weight:800;color:#ffb300;text-shadow:0 0 16px rgba(255,179,0,.5)}
.lab{color:#9fb0c0;font-size:13px;margin-top:4px}
a{color:#38d6ff;text-decoration:none;font-weight:700}
.row{padding:9px 0;border-bottom:1px solid #1b2a3d;line-height:1.5}
.row:last-child{border-bottom:0}
.small{color:#9fb0c0;font-size:13px}
.pill{display:inline-block;background:#17304a;color:#8fe3ff;border-radius:20px;padding:3px 10px;font-size:12px;margin-left:6px}
.nav a{display:inline-block;background:#ffb300;color:#111;border-radius:10px;padding:9px 14px;margin:4px 4px 0 0}
.teamgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.member{background:#0b1420;border:1px solid #22354d;border-radius:14px;padding:12px;text-align:center;line-height:1.45}
.member .face{font-size:30px}.member b{display:block;font-size:16px;margin:4px 0 2px}
.member .role{color:#9fb0c0;font-size:12.5px}.member .pill{margin:6px 0 0}
.subhead{color:#ffb300;font-weight:800;margin:16px 0 8px}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
</style></head><body>
<canvas id="stars"></canvas><div class="wrap">
<h1>🏆 Hamari Team Dashboard</h1>
<p class="sub">Visal ki poori team ka kaam ek jagah — numbers 31 December 2026 subah ke hisaab se.</p>
<p class="nav"><a href="/room">🎙️ Group Meeting</a><a href="/jaguar">🐆 Jaguar AI</a><a href="/personalities">✨ Personalities</a></p>

<!-- Poori team sabse upar, hamesha static list: server restart par bhi
     koi member gayab nahi hoga. Naye bane agents neeche JS se judte hain. -->
<div class="card"><h2>🤖 Poori Team — Sab Hazir</h2>
<div class="subhead">👑 Boss aur khaas members</div>
<div class="teamgrid">
<div class="member"><div class="face">👑</div><b>Visal</b><div class="role">Boss — sab kaam inke liye</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🌸</div><b>Maki</b><div class="role">Main Agent — team ki head, saara kaam chalati aur report deti hai</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">☁️</div><b>Adam</b><div class="role">Cloud team ka lead — agents se kaam karwata hai</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🎬</div><b>Video Editor</b><div class="role">Shorts aur clips ki editing — “Cut ready hai, Sir!”</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🔍</div><b>Quality Checker</b><div class="role">Har 2 ghante Kahani Fitness ki kami nikaalta hai</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">📈</div><b>Trend Scout</b><div class="role">Trending topic aur first-frame idea laata hai</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">💬</div><b>Community Dost</b><div class="role">Comments padhta, jawab deta, best comment agla video banta hai</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">👁️</div><b>Kiyotaka Ayanokoji</b><div class="role">Overseer — sab par nazar, shaant strategy wala</div><span class="pill">🟢 Hazir</span></div>
</div>
<div class="subhead">🧑‍🤝‍🧑 Baaki saare agents</div>
<div class="teamgrid">
<div class="member"><div class="face">📸</div><b>Instagram Agent</b><div class="role">Reels, caption, hook</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">▶️</div><b>YouTube Agent</b><div class="role">Shorts, title, schedule</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🖼️</div><b>Thumbnail Agent</b><div class="role">Cover, bada text</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">📖</div><b>Story Agent</b><div class="role">Kahani, script, hook</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🎭</div><b>Scene Agent</b><div class="role">Scene, camera, on-screen text</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🎞️</div><b>Clipping Agent</b><div class="role">Campaign, rules, submit</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">💼</div><b>Freelance Agent</b><div class="role">Proposal, gig, client</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🔎</div><b>Jobs Scout Agent</b><div class="role">Freelance jobs, scam check</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">📊</div><b>Trading Agent</b><div class="role">Paper trading, trend, risk</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">👀</div><b>Audience Agent</b><div class="role">Score, hook check, sudhaar</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">📈</div><b>Trend Agent</b><div class="role">Trend, source, idea</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">⬆️</div><b>Upload Agent</b><div class="role">Checklist, copyright</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🗓️</div><b>Upload Manager Agent</b><div class="role">Calendar, schedule, hashtags</div><span class="pill">🟢 Hazir</span></div>
</div>
<div id="extra-agents"></div>
<div class="subhead">🐆 Jaguar AI ke 6 agents — <a href="/jaguar">yahan baat karo</a></div>
<div class="teamgrid">
<div class="member"><div class="face">🛡️</div><b>Risk</b><div class="role">Jaguar AI — risk jaanch</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">💻</div><b>Coding</b><div class="role">Jaguar AI — code wala kaam</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🔬</div><b>Research</b><div class="role">Jaguar AI — khoj aur jaankari</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🧭</div><b>Navigator</b><div class="role">Jaguar AI — raasta aur plan</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">📚</div><b>Knowledge</b><div class="role">Jaguar AI — yaad aur gyaan</div><span class="pill">🟢 Hazir</span></div>
<div class="member"><div class="face">🛠️</div><b>Developer</b><div class="role">Jaguar AI — banana aur sudhaarna</div><span class="pill">🟢 Hazir</span></div>
</div>
<p class="small">Koi member delete nahi hota — poori team hamesha yahi dikhegi. Group Meeting me sabse baat bhi ho sakti hai.</p></div>

<div class="card"><h2>📊 Aaj Ke Numbers</h2><div class="grid">
<div class="stat"><div class="num" data-count="1342">0</div><div class="lab">Kahani Part 1 views</div></div>
<div class="stat"><div class="num" data-count="456">0</div><div class="lab">VICE car-flip views</div></div>
<div class="stat"><div class="num" data-count="1409">0</div><div class="lab">Instagram followers</div></div>
<div class="stat"><div class="num" data-count="7">0</div><div class="lab">Kahani subscribers</div></div>
</div></div>

<div class="card"><h2>🎬 Clips Count</h2>
<div class="row">Daily Clips US — TwinClips clip live, 2 views, approval pending</div>
<div class="row">Daily Clips US — GROWEFX clip live, 2 views, approval pending</div>
<div class="row">31 Dec subah 9 naye campaign check hue, koi eligible nahi, 0 posted</div>
<div class="row">Bullseye 3 clips submitted 28 Dec, approval pending</div>
<div class="row small">Clipping sirf naye campaign, roz ka target 3 reels. Ad disclosure video ke andar zaroori.</div></div>

<div class="card"><h2>📺 Channels — tap karke kholo</h2>
<div class="row"><a href="https://www.youtube.com/@KahaniFitness" target="_blank">Kahani Fitness (YouTube)</a> — 7 subscribers, Part 7 aaj 6:30 pm, Part 8 kal 6:30 pm<span class="pill">Aarav Bina Gym Wala</span></div>
<div class="row"><a href="https://youtube.com/shorts/UvECdSGmRH4" target="_blank">Kahani Part 1</a> — 1,342 views, sabse best</div>
<div class="row"><a href="https://youtube.com/shorts/SbCl2fpxrbM" target="_blank">Kahani Part 6</a> — 380 views</div>
<div class="row"><a href="https://youtube.com/shorts/TgNUjnVz9Y8" target="_blank">Kahani Part 7</a> — aaj 31 Dec 6:30 pm public</div>
<div class="row"><a href="https://youtube.com/shorts/H7Osmdg1TkI" target="_blank">Kahani Part 8</a> — kal 1 Jan 6:30 pm, suspense wala</div>
<div class="row"><a href="https://www.youtube.com/playlist?list=PLIO31Ia2x4-Y" target="_blank">Aarav Series Playlist</a> — Part 1 se 8</div>
<div class="row"><a href="https://www.youtube.com/@VICECITYX-t3d" target="_blank">VICE CITY X. (YouTube)</a> — Carry GTA 6 clips, aaj raat 9 baje naya clip</div>
<div class="row"><a href="https://youtube.com/shorts/mTSU2NbScZI" target="_blank">Car-flip clip</a> — 456 views, 4 likes</div>
<div class="row"><a href="https://youtu.be/N2Jx04AYOF8" target="_blank">Carry full video</a> — Hindi subtitles, 4 views</div>
<div class="row"><a href="https://youtu.be/-zCaIUMdHmU" target="_blank">IShowSpeed full video</a> — English subtitles, 1 view</div>
<div class="row"><a href="https://www.youtube.com/@DailyClipsUS50" target="_blank">Daily Clips US (YouTube)</a> — clipping campaigns</div>
<div class="row"><a href="https://www.youtube.com/@ZYSOON-e3s" target="_blank">ZYSOON (YouTube)</a> — apne gaane, 8 subscribers</div>
<div class="row"><a href="https://www.instagram.com/official_vishal_sain______" target="_blank">Instagram @official_vishal_sain______</a> — 1,409 followers, 251 posts</div>
<div class="row"><a href="https://www.instagram.com/clips.daily50" target="_blank">Instagram @clips.daily50</a> — clipping account</div></div>

<div class="card"><h2>💼 Har Account</h2>
<div class="row"><a href="https://www.truelancer.com/freelancer/tluser3f8f8107" target="_blank">Truelancer</a> — 2 services approval pending (editing ₹499, expert data entry ₹999)</div>
<div class="row">Fiverr poojaedits1 (Pooja ka) — dono gigs live, 0 orders</div>
<div class="row">Fiverr vishaltanwar4 — ID verification baki</div>
<div class="row"><a href="https://www.freelancer.in/u/VTanwarEdits" target="_blank">Freelancer.in VTanwarEdits</a> — ₹100/hr, abhi client nahi</div>
<div class="row"><a href="https://adverrastudio.com/profile/model-najafgarh-168/" target="_blank">Adverra Studio (modelling)</a> — profile live, score 7.2/10, 2 photo + 4 video aur chahiye</div>
<div class="row">DPS Casting Hub — registration ho gaya, jawab ka intezaar</div>
<div class="row"><a href="https://feelingsout.com/dashboard" target="_blank">FeelingsOut</a> — listener approved, pehli call baki</div>
<div class="row">Stake Vishaltanwar42 — Silver VIP, Weekly Boost lagbhag 2 Jan</div>
<div class="row">GoLiveGram — 50 followers, blue badge live</div>
<div class="row">WorkIndia — Vaiga Sales Executive application gayi, Saawariya AI job ka intezaar</div></div>

<div class="card"><h2>📈 Paper Trading P&amp;L</h2><div class="grid">
<div class="stat"><div class="num" data-count="9942" data-prefix="$">0</div><div class="lab">Paper capital (shuruaat $10,000)</div></div>
<div class="stat"><div class="num" data-count="0" data-prefix="$">0</div><div class="lab">Aaj ka P&amp;L</div></div>
</div>
<div class="row">Bot abhi ruka hai — 3 haar ke baad pause, koi trade khula nahi. Ye paper hai, asli paisa nahi.</div>
<div class="row">Blue Guardian January competition — MAIN, 1 Jan se, EA allowed nahi, trade Visal khud karega</div>
<div class="row">FundedNext January competition — BACKUP, $100,000 account, 1 Jan se</div>
<div class="row">BrightFunded free $1,000 challenge — aaj raat 8:45 claim, WhatsApp code aayega</div></div>

<div class="card"><h2>🎮 Game Earning — RAAKH SE UTHA</h2>
<div class="row"><b>itch.io</b> — Pending, account ban raha hai</div>
<div class="row"><b>CrazyGames</b> — Pending, account ban raha hai</div>
<div class="row"><b>Poki</b> — Pending, submission package ready, public play link aur screenshots baki</div>
<div class="row small">Teeno free wale raaste hain. Poki exclusivity/paid terms Visal ki saaf haan ke bina nahi.</div></div>

<div class="card"><h2>🎯 Aaj Ka Plan</h2>
<div class="row">Shaam 6:30 — Kahani Part 7 public</div>
<div class="row">Raat 8:45 — BrightFunded claim, phone paas rakhna</div>
<div class="row">Raat 9:00 — Carry clip public</div>
<div class="row">Kal 1 Jan — Blue Guardian competition shuru, pehle login aur lot size check</div>
<div class="row">Push-Up Combat APK test — camera counting check karna hai</div></div>

<p class="small">Kuch delete nahi hota. Numbers purane ho sakte hain, date upar likhi hai.</p>
</div>
<script>
// Numbers gin kar badhein
document.querySelectorAll('.num').forEach(el=>{
  const target=+el.dataset.count, pre=el.dataset.prefix||'', t0=performance.now(), dur=1400;
  function tick(t){const p=Math.min(1,(t-t0)/dur), e=1-Math.pow(1-p,3);
    el.textContent=pre+Math.round(target*e).toLocaleString('en-IN');
    if(p<1)requestAnimationFrame(tick);}
  requestAnimationFrame(tick);});
// Halke particles, phone slow na ho isliye sirf 45
const c=document.getElementById('stars'),x=c.getContext('2d');let W,H,ps=[];
function size(){W=c.width=innerWidth;H=c.height=innerHeight;}
size();addEventListener('resize',size);
for(let i=0;i<45;i++)ps.push({x:Math.random()*innerWidth,y:Math.random()*innerHeight,r:Math.random()*1.8+.4,s:Math.random()*.35+.08});
(function loop(){x.clearRect(0,0,W,H);x.fillStyle='rgba(255,200,80,.75)';
  ps.forEach(p=>{p.y-=p.s;if(p.y<-4){p.y=H+4;p.x=Math.random()*W;}
    x.beginPath();x.arc(p.x,p.y,p.r,0,7);x.fill();});
  requestAnimationFrame(loop);})();
// Adam ke banaye naye agents bhi team me dikhein (static list ke alawa).
// Server restart par ye list khaali ho sakti hai, par upar wali poori
// static team hamesha rahegi — koi khaas member gayab nahi hoga.
fetch('/api/agents-data').then(r=>r.json()).then(d=>{
  const known=new Set(['Quality Checker Agent','Trend Scout Agent',
    'Community Dost Agent','Ayanokoji Agent']);
  const extra=(d.created_agents||[]).filter(a=>a&&a.name&&!known.has(a.name));
  if(!extra.length)return;
  const box=document.getElementById('extra-agents');
  let h='<div class="subhead">⭐ Naye bane agents</div><div class="teamgrid">';
  extra.forEach(a=>{
    const esc=s=>String(s||'').replace(/[&<>"']/g,
      ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    h+='<div class="member"><div class="face">'+esc(a.emoji||'⭐')+'</div><b>'
      +esc(a.name)+'</b><div class="role">Team ka naya member</div>'
      +'<span class="pill">🟢 Hazir</span></div>';});
  box.innerHTML=h+'</div>';
}).catch(()=>{});
</script></body></html>"""
