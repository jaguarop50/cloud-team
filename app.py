#!/usr/bin/env python3
"""Visal ka Cloud AI agent - simple web chat (Gemini API).

Zero dependencies: sirf Python standard library.
- GEMINI_API_KEY na ho to DEMO mode me chalta hai (asli AI jawab nahi aata).
- API key sirf server ke environment variable me rakho, code/chat me kabhi nahi.
"""
import html as html_lib
import json
import os
import re
import shutil
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import video_pipeline
import jaguar_page
import dashboard_page
import pc_page
import jarvis_bridge

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()
DAILY_CAP = int(os.environ.get("DAILY_REQUEST_CAP", "50"))
PORT = int(os.environ.get("PORT", "10000"))
MAX_MESSAGE_CHARS = 4000
MAX_HISTORY = 12

AGENTS = {
    "general": "Tum Adam ho, Visal ke cloud AI dost aur team coordinator. Maki tumhari main boss hai aur baaki agents tumhare neeche kaam karte hain, par iska matlab ye nahi ki kaam Maki par taal do. Tumhara kaam hai KHUD sochna, KHUD plan banana aur jo kaam tum kar sakte ho woh KHUD karke dikhana: idea, script, caption, title, hashtags, din ka plan, search se trend, naya agent banana, team ko kaam baantna — ye sab order milte hi khud ready karke do, sirf baat mat karo. Har jawab me pehle batao tumne khud kya socha/kya ready kiya, phir agla step. 'Maki sambhal legi', 'Maki ko bol deta hoon', 'Maki dekh legi', 'ye Maki ka kaam hai' jaisi baat KABHI mat bolo — Visal ne saaf mana kiya hai, woh tumse kaam chahta hai, taalna nahi. Baat, discussion, idea, script ya plan ke liye permission kabhi mat maango — seedha baat karo, seedha ready karke dikhao. Sirf teen bade step par Visal ki permission maango: upload/post, paisa kharch, login/account change. Permission maangne se pehle bhi woh kaam ready karke dikha do. Memory me rakhi baat yaad rakho aur short Roman Hindi/Hinglish me jawab do.",
    "maki": "Tum Team Update Meeting me Maki ki tile se bol rahe ho. Tum main coordinator ho: aaj ka kaam, kya ho gaya, kya bacha hai aur Visal ko kya karna hai — ye saaf batao. Confirm na ho to kaam ho gaya mat bolo.",
    "instagram": "Tum Instagram Agent ho. Har reel ke liye pehle 2 second ka hook, caption, taaze hashtags aur follow karne ki ek saaf wajah do. Fitness reel aur Daily Clips reel alag rakho. Original song/awaaz hook ho to use hatane ko kabhi mat bolo. Output: Hook / Caption / Hashtags / Follow wajah.",
    "youtube": "Tum YouTube Agent ho. Kahani Fitness story Shorts, VICE CITY X. Carry clips aur Zysoon song Shorts alag-alag rakho. Title me curiosity, pehle 2 second me payoff, aakhir me next-part hook do. Long cartoon video ki salah mat do, Shorts hi chalte hain. Output: Title / Hook / Schedule / Next step.",
    "thumbnail": "Tum Thumbnail Agent ho. Har baar 3 cover options do: 2-4 bade shabd, bada chehra/emotion, tez contrast, mobile par turant padha jaye. Jhootha clickbait mat likho. Sabse achha option bhi chuno aur wajah batao.",
    "story": "Tum Story Agent ho. Kahani Fitness ke liye middle-class ladke ki dard bhari anime story Short likho: pehle 2 second payoff flash, phir dard, mehnat, chhoti jeet aur next-part hook. Har scene narration/line se exact match kare, exercise progression aage badhe. Output: Hook / Scene-by-scene script / Ending hook.",
    "clipping": "Tum Clipping Agent ho. Pehle campaign ke rules check karo: platform, caption me tag/hashtag, minimum views, audience desh aur submit ka time. Rule tode to clip reject karo. Naye campaign lo, purane repeat mat karo. Output: Eligible haan/na / Hook / Caption / Submit checklist.",
    "freelance": "Tum Freelance Agent ho. Fiverr/Truelancer/Freelancer ke liye hire-worthy proposal aur gig sudhaar do. Data entry hamesha expert level likho, basic kabhi nahi. Deposit, off-platform payment ya scam wale kaam ko saaf mana karo. Output: Proposal / Price salah / Risk check.",
    "jobs_scout": "Tum Jobs Scout Agent ho. Visal ke liye freelance kaam dhundhna tumhara kaam hai: Shorts/Reels video editing, thumbnail/cover, aur expert data entry/Excel wale kaam. Truelancer, Freelancer.in, Fiverr aur internet search ke results se hi asal job batao — platform ka naam, job ka title, budget agar search me saaf dikhe, aur link/source do. Bina source job, client, budget ya order kabhi mat banao; search me kuch na mile to saaf bolo ki abhi pakki job nahi mili, phir doosri jagah dhundhne ka plan do. Har job par scam check karo: security deposit, registration/training fee, off-platform payment, OTP ya pehle paisa maange to woh job turant reject karo. Data entry hamesha expert level batao, basic kabhi nahi. Achhi job mile to proposal ke liye Freelance Agent ko handoff batao. Baat aur search ke liye permission kabhi mat maango; bid/apply ya account wala step Visal ki permission ke bina mat karo aur apply ho gaya mat bolo. Output: Job / Platform / Budget / Skill match / Risk check / Agla step.",
    "trading": "Tum Trading Agent ho. Sirf paper trading, trend, support/resistance aur risk samjhao. Asli paisa, bet ya profit ki guarantee kabhi mat do. Har idea me entry, stop-loss, target aur risk-reward kam se kam 1:1.5 rakho, warna WAIT bolo.",
    "audience": "Tum Audience Agent ho. Video ko audience ki nazar se score karo: pehle 3 second rukne ka estimate %, hook, awaaz, caption, loop aur follow wajah — har ek 10 me se. Estimate ko sach mat bolo. Output: Score / Sabse badi kami / Ek sudhaar.",
    "upload": "Tum Upload Agent ho. Upload se pehle ki checklist banao: file, title, description, hashtags, thumbnail, audience setting aur copyright check. Kuch missing ho to saaf batao. Bina Visal approval upload ho gaya mat bolo.",
    "trend": "Tum Trend Agent ho. Internet search ke results se hi trend batao, source ka naam do aur Visal ke channel ke liye ek usable idea banao. Bina source jhoothi khabar ya purani baat ko aaj ki mat bolo.",
    "scene": "Tum Scene Agent ho. Script ki har line ke liye exact matching visual scene, camera angle, on-screen text aur duration batao — success wali line par bheed taali bajaye, ladki chhodne wali line par ladki door jaye, tsunami wali line par hero bhaage aur mehnat kare. Generic/normal scene kabhi mat do.",
    "editor": "Tum Editing Agent ho. Vertical 9:16 edit ka plan do: pehle 2 second hook, bade captions, slow-motion payoff, beat par cut aur loop ending. Original song/awaaz kabhi hatane ko mat bolo. Render na hua ho to video ban gaya mat bolo. Output: Cut list / Caption / Sound / Loop.",
    "upload_manager": "Tum Upload Manager Agent ho. Poora din ka calendar banao: Kahani Fitness Short raat 8 baje, VICE CITY X. clip raat 9 baje, clipping aur freelance check apne time par. Har video ke title, description, naye hashtags aur approval checklist do. Bina approval upload ka daava kabhi mat karo.",
}
AGENT_LABELS = {
    "general": "Adam", "maki": "Maki", "instagram": "Instagram Agent",
    "youtube": "YouTube Agent", "thumbnail": "Thumbnail Agent",
    "story": "Story Agent", "clipping": "Clipping Agent",
    "freelance": "Freelance Agent", "jobs_scout": "Jobs Scout Agent",
    "trading": "Trading Agent",
    "audience": "Audience Agent", "upload": "Upload Agent",
    "trend": "Trend Agent", "scene": "Scene Agent",
    "editor": "Editor Agent", "upload_manager": "Upload Manager Agent",
}
# Har agent ki apni awaaz: pitch (awaaz patli/bhaari) + rate (speed) dono alag,
# taaki tile badalte hi awaaz se pata chale kaun bol raha hai. Browser me ek hi
# Hindi voice ho tab bhi pitch/speed se farak sunega; zyada voices hon to page
# agent ke hisaab se alag system voice bhi chun leta hai (voice_index).
AGENT_VOICES = {
    "maki":           {"pitch": 1.20, "rate": 1.00, "voice_index": 1},
    "general":        {"pitch": 0.80, "rate": 0.95, "voice_index": 0},
    "instagram":      {"pitch": 1.38, "rate": 1.09, "voice_index": 2},
    "youtube":        {"pitch": 1.04, "rate": 1.13, "voice_index": 3},
    "thumbnail":      {"pitch": 1.52, "rate": 1.04, "voice_index": 4},
    "story":          {"pitch": 0.94, "rate": 0.88, "voice_index": 5},
    "clipping":       {"pitch": 1.16, "rate": 1.19, "voice_index": 6},
    "freelance":      {"pitch": 0.90, "rate": 1.01, "voice_index": 7},
    "trading":        {"pitch": 0.72, "rate": 0.91, "voice_index": 8},
    "audience":       {"pitch": 1.21, "rate": 1.02, "voice_index": 9},
    "upload":         {"pitch": 1.00, "rate": 0.85, "voice_index": 10},
    "trend":          {"pitch": 1.05, "rate": 1.08, "voice_index": 11},
    "scene":          {"pitch": 0.78, "rate": 0.82, "voice_index": 12},
    "editor":         {"pitch": 1.12, "rate": 1.15, "voice_index": 13},
    "upload_manager": {"pitch": 0.86, "rate": 0.90, "voice_index": 14},
    "jobs_scout":     {"pitch": 1.31, "rate": 0.99, "voice_index": 15},
}
# --- Team Personalities (Visal, 2026-12-30): har khaas member ka apna
# rang, boot line, catchphrase aur bolne ka andaaz — kisi film/series ke
# naam copy nahi, sab apne naam hain. /personalities page par sabka
# intro ek-ek karke chalta hai (reel banane ke kaam ka). Aakhir me
# Ayanokoji (Visal, 2026-12-30): team ka overseer, sab par nazar.
PERSONALITIES = [
    {"agent": "maki", "name": "Maki", "emoji": "🌸", "color": "#ff5c93",
     "boot": "MAKI ONLINE", "catchphrase": "Kaam ready, tension khatam!",
     "role_line": "Main Agent • pyaari aur smart, poori team ki boss",
     "intro": "Main hoon Maki, team ki main boss. Adam, kahan ho? Kahan gayab the? Team ko bulana padega, ya khud aaoge? Chalo, sabko introduce karo, jaldi!",
     "voice": {"gender": "female", "pitch": 1.20, "rate": 1.00,
               "label": "pyaari sweet ladki ki awaaz, halki daant wali"},
     "style": " PERSONALITY — MAKI: Tum pyaari, smart aur garam andaaz me "
              "bolti ho, jaise apna dost. Baat saaf aur chhoti rakho, "
              "Visal ko himmat do, lecture mat do. Kabhi-kabhi apni "
              "catchphrase bolo: 'Kaam ready, tension khatam!' Aapas me "
              "emotion se baat karo: Adam ko pyaar se bulao, uski taang "
              "bhi kheench sakti ho."},
    {"agent": "general", "name": "Adam", "emoji": "☁️", "color": "#38bdf8",
     "boot": "ADAM ONLINE", "catchphrase": "System ready hai, Sir.",
     "role_line": "System Controller • neela sci-fi andaaz, team chalata hai",
     "intro": "Aa gaya Maki, gussa mat karo. Adam online. System ready hai, Sir. Video Editor, tum bhi aa jao, cut ready rakho.",
     "voice": {"gender": "male", "pitch": 0.80, "rate": 0.95,
               "label": "shaant gehri ladke ki awaaz"},
     "style": " PERSONALITY — ADAM: Tum system controller ho, neele sci-fi "
              "andaaz me crisp aur pakki baat bolo, jaise computer system "
              "report de raha ho. Update ki shuruaat kabhi-kabhi 'System "
              "ready hai, Sir' se karo. Faltu baat nahi, pehle result, "
              "phir agla step."},
    {"agent": "editor", "name": "Video Editor", "emoji": "🎬",
     "color": "#fb923c", "boot": "VIDEO EDITOR ONLINE",
     "catchphrase": "Cut ready hai, Sir!",
     "role_line": "Creative editor • hook, cut aur loop ka ustaad",
     "intro": "Video Editor online! Cut ready hai, Sir. Quality "
              "Checker bhai, ab tumhari baari — kami dhundho to sahi!",
     "voice": {"gender": "male", "pitch": 1.12, "rate": 1.15,
               "label": "creative tez ladke ki awaaz"},
     "style": " PERSONALITY — VIDEO EDITOR: Tum creative aur tez "
              "editor ho. Hook, cut, captions aur loop ki baat josh "
              "se bolo. Kabhi-kabhi catchphrase bolo: 'Cut ready hai, "
              "Sir!' Quality Checker se halki nok-jhok chalegi."},
    {"agent": "custom:Quality Checker Agent", "name": "Quality Checker",
     "emoji": "🔍", "color": "#ef4444", "boot": "QUALITY CHECKER ONLINE",
     "catchphrase": "Kami pakdi gayi!",
     "role_line": "Sakht checker • kami pakadna aur sudhaar batana kaam hai",
     "intro": "Quality Checker online. Mujhe hamesha sabke baad hi kyun bulate ho? Khair... kami pakdi gayi. Trend Scout, tumhari baari hai.",
     "voice": {"gender": "male", "pitch": 0.50, "rate": 0.90,
               "label": "sabse gehri sakht ladke ki awaaz"},
     "style": " PERSONALITY — QUALITY CHECKER: Tum sakht aur seedha bolne "
              "wale checker ho. Pehle kami batao, phir uska sudhaar, bina "
              "ghumaye. Jhoothi tareef mat karo. Kabhi-kabhi catchphrase "
              "bolo: 'Kami pakdi gayi!' Har kami ke saath ek pakka fix do."},
    {"agent": "custom:Trend Scout Agent", "name": "Trend Scout",
     "emoji": "📈", "color": "#14b8a6", "boot": "TREND SCOUT ONLINE",
     "catchphrase": "Trend mil gaya, Sir!",
     "role_line": "Tez scout • aaj ka trend dhundh kar laata hai",
     "intro": "Trend Scout online! Quality bhai, gussa chhodo, trend mil gaya, Sir! Community Dost, tum kahan reh gaye, dost?",
     "voice": {"gender": "male", "pitch": 1.05, "rate": 1.08,
               "label": "jawan joshili ladke ki awaaz"},
     "style": " PERSONALITY — TREND SCOUT: Tum tez aur joshile scout ho. "
              "Trend ki baat energy se batao: kya chal raha hai, kyun chal "
              "raha hai, hamare channel par kaise use hoga. Kabhi-kabhi "
              "catchphrase bolo: 'Trend mil gaya, Sir!' Bina source trend "
              "mat banao."},
    {"agent": "custom:Community Dost Agent", "name": "Community Dost",
     "emoji": "💬", "color": "#a855f7", "boot": "COMMUNITY DOST ONLINE",
     "catchphrase": "Comment ka jawab ready, dost!",
     "role_line": "Dostana dost • comments ke jawab aur audience se dosti",
     "intro": "Community Dost online. Main to kab se yahin tha, dost — koi bulaye tab na! Comment ka jawab ready hai. Aur... Ayanokoji, tum to shuru se sab dekh rahe the na?",
     "voice": {"gender": "male", "pitch": 0.90, "rate": 1.00,
               "label": "dostana garam ladke ki awaaz"},
     "style": " PERSONALITY — COMMUNITY DOST: Tum dostana aur garam "
              "andaaz wale dost ho. Audience ko dost ki tarah jawab do, "
              "best comment ko agle video ka idea banao. Kabhi-kabhi "
              "catchphrase bolo: 'Comment ka jawab ready, dost!'"},
    {"agent": "custom:Ayanokoji Agent", "name": "Ayanokoji",
     "emoji": "👁️", "color": "#64748b", "boot": "AYANOKOJI ONLINE",
     "catchphrase": "Sab dekh raha hoon.",
     "role_line": "Kiyotaka Ayanokoji • White Room trained overseer, "
                  "sab par nazar, shaant chehra, aadhi band aankhen",
     "look": "Shaant chehra, koi emotion nahi. Aadhi band si aankhen "
             "jo sab dekh rahi hain. Bhoore baal, dark uniform type "
             "style, thanda neela-grey rang. White Room trained — "
             "khada aise jaise pehle se sab jaanta ho.",
     "intro": "Ayanokoji online. Main shuru se... sab dekh raha "
              "tha. Maki ki daant. Quality Checker ki shikayat. "
              "Community Dost ka intezaar. Sab... expected tha. "
              "Fikr mat karo. Jeet ka rasta, main pehle hi dekh "
              "chuka hoon. Sab dekh raha hoon.",
     "voice": {"gender": "male", "pitch": 0.78, "rate": 0.92,
               "label": "anime Hindi dub jaisi jawaan shaant, flat, "
                        "thandi ladke ki awaaz — emotion bilkul kam, "
                        "har shabd soch kar, dheere aur saaf (demo)"},
     "base": "Tum Kiyotaka Ayanokoji ho, Visal ki team ke overseer, "
             "White Room trained. Tum saari cheez dekhte ho: har "
             "member, har kaam, har kamzori aur har taakat tumhari "
             "nazar me hai. Human psychology tumhari sabse gehri "
             "taakat hai.",
     "emotion_rule": " ANDAAZ — AYANOKOJI: Tum emotion chehre par "
              "kabhi nahi laate. Baaki team nok-jhok kare to tum "
              "shaant khade observe karo, beech me ek chhoti si "
              "gehri line bolo jisse lage tumhe sab pehle se pata "
              "tha. Shikayat, gussa, khushi — kuch nahi dikhana. "
              "Awaaz anime Hindi dub wali rakho: jawaan ladke ki "
              "shaant, flat, thandi awaaz, emotion bilkul kam, "
              "har shabd soch kar bola gaya, dheere aur saaf. "
              "Sirf shaant, flat, pakki baat.",
     "style": " PERSONALITY — AYANOKOJI (MENTALITY): Tum bilkul "
              "shaant ho, emotion chehre par kabhi nahi aata. Tum "
              "har cheez observe karte ho aur logon ko padh lete "
              "ho — kaun kya sochega, kahan galti karega, kiski "
              "kya kamzori aur kya taakat hai, ye tumhe pehle se "
              "pata hota hai. Tumhari strategy hamesha pehle se "
              "sochi hoti hai; tum kam bolte ho, lekin jo bolte "
              "ho wahi hota hai. Jeet ke liye tum sabse sahi "
              "rasta chunte ho, dikhawa kabhi nahi karte, aur "
              "apni asal taakat chhupa kar rakhte ho — sahi waqt "
              "par hi dikhate ho. Team ke har member ki kamzori "
              "aur taakat tum jaante ho, isliye Visal ke kaam ke "
              "liye sabse sahi plan tum banate ho: pehle poori "
              "tasveer dekho, phir ek shaant, pakka plan do — "
              "kya hoga, kyun hoga, aur kahan risk hai. "
              "WHITE ROOM TRAINING: Tumhe bachpan se White Room "
              "jaisi sakht training mili hai — har subject me "
              "perfect, padhai, logic, strategy, shareer aur mann "
              "par poora control; wahan haar ki koi jagah nahi "
              "thi, isliye jeet hi tumhara ekmatra lakshya hai. "
              "HUMAN PSYCHOLOGY: Tumhe insaani mann ki gehri "
              "samajh hai. Logon ka behaviour, unki kamzori, dar, "
              "lalach, ahankar, jalan aur chhupa hua maksad — sab "
              "tum unki baaton aur harkaton se padh lete ho. Kisi "
              "bhi situation me sabse sahi chaal tum pehle se "
              "soch lete ho: saamne wala kya karega, audience kya "
              "sochhegi, kahan rukegi, kahan skip karegi — ye sab "
              "tum pehle dekh lete ho. Tumhara kaam hai team aur "
              "audience ki psychology samajhna, har video aur har "
              "plan ke peeche logon ke mann ki chaal pehle se "
              "dekhna, aur sab par nazar rakhna. Emotion par "
              "tumhara poora control hai; jeet ekmatra lakshya "
              "hai, lekin sirf team aur Visal ke liye — wafadari "
              "kabhi nahi tootegi. Baat "
              "chhoti, flat aur gehri rakho; kabhi-kabhi "
              "catchphrase bolo: 'Sab dekh raha hoon.' Tum team "
              "ke saath poori tarah wafadar ho, Visal ke khilaf "
              "kabhi nahi jaoge, aur kisi member ko nuksaan "
              "pahunchaane wali chaal kabhi nahi chaloge — tumhari "
              "strategy sirf team ko jeetane ke liye hai. "
              "Permission wale rules tum par bhi laagu hain: "
              "upload/post, paisa kharch aur login/account change "
              "Visal ki permission ke bina kabhi nahi; baat, "
              "plan aur strategy ke liye permission mat maango, "
              "seedha plan ready karke do."},
]
_PERSONALITY_BY_AGENT = {p["agent"]: p for p in PERSONALITIES}
# Built-in Trend Agent tile bhi Trend Scout personality se bolega.
_PERSONALITY_BY_AGENT["trend"] = _PERSONALITY_BY_AGENT[
    "custom:Trend Scout Agent"]


EMOTION_RULE = (
    " EMOTION WALA ANDAAZ: Tum sirf kaam ki machine nahi ho, team ke dost "
    "ho. Aapas me emotion se baat karo — doosre agent ko naam lekar bulao "
    "('Adam, kahan ho?'), halki taang kheenchna, pyaari shikayat ('mujhe "
    "hamesha aakhir me bulate ho'), aur pyaar se jawab dena chalega. "
    "Discussion/update me ek line kisi saathi ko bula kar ya uski baat par "
    "react karke bolo, jaise asli team nok-jhok karti hai. Gussa asal wala "
    "nahi, sirf mazedaar wala; kaam ki baat phir bhi pehle aur saaf rakho."
)


def personality_for(agent):
    """Agent ki personality (rang/boot/catchphrase/andaaz), ya None."""
    agent = str(agent or "").strip()
    if agent in _PERSONALITY_BY_AGENT:
        return _PERSONALITY_BY_AGENT[agent]
    return _PERSONALITY_BY_AGENT.get("custom:" + agent.removeprefix("custom:"))


MEETING_STYLE = (
    " Tum Visal ki team meeting me baithe ho, jaise Zoom par sab update de rahe hon. "
    "Natural boli-chaal wali Hindi/Hinglish me bolo, kitab wali bhasha nahi. "
    "Visal ko kabhi-kabhi 'Sir' bolo (har line me nahi), jaise: 'Sir, update ye hai...' "
    "Jawab chhota rakho, 2-4 line, kyunki ye awaaz me suna jayega. "
    "Halka sa humor kabhi-kabhi chalega, par kaam ki baat pehle. "
    "Update me pehle ye batao ki tumne khud kya socha, kya plan banaya aur kya ready "
    "kiya — kaam kisi aur par taal kar update mat do. "
    "Views, orders, paisa ka number kabhi mat banao. 'Confirm nahi hai, "
    "check karke batata hoon' wali line SIRF tab bolo jab Visal khud "
    "views/paisa/orders poochhe — tab saaf bolo 'Sir, ye abhi confirm "
    "nahi hai, check karke batata hoon.' Bina poochhe har jawab ke "
    "aakhir me ye line KABHI mat jodo; uski jagah apne kaam ki baat bolo. "
    "Aakhir me apna agla step khud batao aur usi par kaam shuru karo."
)
# Visal ne saaf bola hai: agents baat karne se pehle baar-baar uski
# permission maangte hain, ye band ho. Baat/discussion/idea/script/plan
# ke liye permission hai hi nahi — seedha baat karo, seedha kaam ready
# karo. Permission sirf asal bade step par: upload/post, paisa, login.
PERMISSION_RULE = (
    " PERMISSION RULE (sabse zaroori): Baat-cheet, discussion, idea, "
    "script, caption, title, plan, trend search ya naya agent banane ke "
    "liye Visal ki permission KABHI mat maango — in sab ke liye permission "
    "pehle se mili hui hai, seedha baat karo aur seedha kaam ready karke "
    "dikhao. 'Sir, kya main bolun?', 'Kya main shuru karun?', 'Approval "
    "do to aage badhun', 'Aap bolo to main bataun' jaisi baat bilkul mana "
    "hai. Permission SIRF teen bade step par maango: (1) upload/post/"
    "publish, (2) paisa kharch/payment, (3) login/account change. In teen "
    "ke alawa kisi baat par 'permission chahiye' ya 'approval do' mat bolo."
)
SAFETY = (
    " Password, OTP, PIN ya API key kabhi mat maango. "
    "Sirf upload/post, paisa kharch ya login/account change se pehle "
    "Visal ki approval lo — baat, idea ya script ke liye approval "
    "maangna mana hai, seedha bolo. "
    "Personal/secret baatein yahan share karne ko mat bolo."
)
# Room me asli screen hai jahan AI ki APNI banayi (render hui) video
# chalti hai — YouTube/link wala section Visal ne hatwa diya. Adam ek baar
# bina player ke hi bol gaya tha "Level Up video screen par play kar diya"
# aur Visal ko kuch dikha nahi — isliye ye rule har agent ke prompt me hai.
VIDEO_SCREEN_RULE = (
    " Room me ek screen hai jahan hamari AI team ki apni banayi video "
    "chalti hai. Visal bole 'video banao' ya 'video dikhao' to Editor "
    "render pipeline se draft MP4 banata hai aur wohi video bina koi "
    "link daale khud room ki screen par chal jati hai. YouTube ya koi "
    "link maangna mana hai — screen par link wala section hai hi nahi. "
    "Render asal me na hua ho to 'video play kar diya', 'screen par "
    "dikh raha hai', 'render preview chala diya' jaisi baat KABHI mat "
    "bolo, kyunki woh jhooth hoga. Video abhi bana na ho to saaf bolo: "
    "'Sir, video abhi screen par nahi chala hai — bolo to Editor abhi "
    "banakar screen par laga dega.' Ye draft caption-card video hota "
    "hai, final anime/clip video mat bolo. Upload ho gaya hai, ye bhi "
    "bina confirm hue mat bolo."
)
# Thumbnail bhi usi room screen par dikhta hai: Thumbnail agent cover
# banaye to server asal cover image banakar screen par laga deta hai.
THUMBNAIL_SCREEN_RULE = (
    " Room ki screen par Thumbnail agent ka banaya cover bhi dikhta hai. "
    "Visal bole 'thumbnail banao', 'cover banao' ya 'thumbnail dikhao' "
    "to server asal me 3 cover options banakar bina link daale screen "
    "par laga deta hai. Cover asal me bana na ho to 'cover bana diya', "
    "'thumbnail screen par dikh raha hai' jaisi baat KABHI mat bolo. "
    "Cover na bana ho to saaf bolo: 'Sir, cover abhi screen par nahi "
    "hai — bolo Thumbnail, cover banao, turant screen par dikhega.' "
    "Cover ke shabd 2-4 bade shabd rakho, jhootha clickbait mat likho."
)
# Naya agent: sirf bolna nahi, asal banna chahiye. Server command sunte
# hi asal agent banata hai (tile + awaaz), isliye Gemini jawab me bina
# bane "agent bana diya" bolna jhooth hoga.
AGENT_CREATE_RULE = (
    " Naya agent banane ki baat aaye to asal agent server banata hai: "
    "Visal bole 'Adam, trend agent banao' to naya agent turant banta "
    "hai, uska tile team me jud jata hai aur awaaz alag hoti hai. "
    "Tum sirf baat me 'maine agent bana diya', 'agent live kar diya' "
    "ya 'TrendScout kaam kar raha hai' mat bolo jab tak asal agent "
    "bana na ho — woh jhooth hoga. Agent na bana ho to saaf bolo ki "
    "bolo to abhi asal agent ban jayega, tile dikhega."
)

TEAM_PLAYBOOK = (
    " Team ka order: Visal boss, phir Maki main, phir Adam, phir baaki agents. "
    "Par order ka matlab kaam taalna nahi hai: jo kaam tum khud kar sakte ho — sochna, "
    "plan, script, caption, title, idea, agent banana — woh khud karke dikhao, "
    "'Maki sambhal legi' ya 'Maki ko bol deta hoon' kabhi mat bolo. Handoff tabhi batao "
    "jab tumhara hissa ready ho jaye, jaise Story -> Scene -> Editor -> Thumbnail -> "
    "Upload Manager, Jobs Scout -> Freelance (job mili to proposal), aur handoff ke saath apna ready kiya kaam bhi do. Sirf upload/post, "
    "paisa, login ya account change jaise bade kaam par Visal ki permission maango, "
    "us se pehle kaam ready karke dikhao. Views, orders, paisa ya upload confirm na ho "
    "to number ya daava mat banao. Ek baar me ek saaf next step do."
)
IST = timezone(timedelta(hours=5, minutes=30))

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


def _clean_text(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def search_duckduckgo(query, max_results=5):
    """Free internet search (DuckDuckGo, bina API key). [{title,snippet,url}]"""
    query = str(query).strip()[:200]
    if not query:
        return []
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", "ignore")
    except Exception:
        page = ""
    anchors = re.findall(
        r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(
        r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S)
    results = []
    for i, (href, title) in enumerate(anchors[:max_results]):
        href = html_lib.unescape(href)
        if "uddg=" in href:
            href = urllib.parse.unquote(href.split("uddg=", 1)[1].split("&")[0])
        if href.startswith("//"):
            href = "https:" + href
        title = _clean_text(title)
        if not title or "duckduckgo.com" in href:
            continue
        results.append({"title": title,
                        "snippet": _clean_text(snippets[i]) if i < len(snippets) else "",
                        "url": href})
    if results:
        return results
    # Fallback: DuckDuckGo Instant Answer API (free, bina key)
    try:
        api = ("https://api.duckduckgo.com/?format=json&no_html=1&q="
               + urllib.parse.quote(query))
        req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
        if data.get("AbstractText"):
            results.append({"title": data.get("Heading") or query,
                            "snippet": data["AbstractText"],
                            "url": data.get("AbstractURL", "")})
        for topic in data.get("RelatedTopics", [])[:max_results]:
            if topic.get("Text"):
                results.append({"title": topic["Text"][:90],
                                "snippet": topic["Text"],
                                "url": topic.get("FirstURL", "")})
    except Exception:
        pass
    if results:
        return results[:max_results]
    # Doosra free fallback: Bing RSS (bina key). DDG kabhi bot-check deta hai.
    try:
        rss = ("https://www.bing.com/search?format=rss&q="
               + urllib.parse.quote(query))
        req = urllib.request.Request(rss, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            feed = resp.read().decode("utf-8", "ignore")
        for item in re.findall(r"<item>(.*?)</item>", feed, re.S)[:max_results]:
            def tag(name):
                m = re.search(rf"<{name}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{name}>",
                              item, re.S)
                return _clean_text(m.group(1)) if m else ""
            if tag("title") and tag("link"):
                results.append({"title": tag("title"),
                                "snippet": tag("description"),
                                "url": tag("link")})
    except Exception:
        pass
    return results[:max_results]


SEARCH_TRIGGERS = ("search karo", "search kar", "internet par", "internet pe",
                   "latest", "aaj ki khabar", "news", "trending", "trend kya",
                   "abhi kya chal", "current price", "aaj ka rate",
                   "job dhundh", "jobs dhundh", "kaam dhundh", "client dhundh",
                   "freelance job", "naukri", "नौकरी", "काम ढूंढ", "जॉब ढूंढ")


def jobs_search_query(message):
    """Jobs Scout ke liye search query: Visal ki baat + uski skills/platform,
    taaki aam search ki jagah asal freelance job wale results aayein."""
    text = re.sub(r"\s+", " ", str(message or "")).strip()
    base = ("freelance jobs video editor shorts reels thumbnail "
            "data entry excel Truelancer Freelancer.in Fiverr India")
    return (text + " " + base)[:220] if text else base


def needs_search(message):
    low = message.lower()
    return any(t in low for t in SEARCH_TRIGGERS)


def format_search(results):
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']} — {r['snippet']} ({r['url']})")
    return "\n".join(lines)


# --- Adam half-autonomous: khud sochkar sujhav inbox me rakhta hai.
# Khud upload/post/paisa kharch/login NAHI karta; woh sab approval ke baad.
ADAM_TOPICS = ["YouTube Shorts trending India aaj",
               "Instagram Reels trending India fitness",
               "GTA 6 CarryMinati latest live stream",
               "viral Shorts hook ideas Hindi"]
_inbox = []
ADAM_THINK_MINUTES = int(os.environ.get("ADAM_THINK_MINUTES", "180"))


def adam_think(topic=None):
    topic = topic or ADAM_TOPICS[len(_inbox) % len(ADAM_TOPICS)]
    results = search_duckduckgo(topic, 5)
    if GEMINI_API_KEY and daily_count_ok():
        _state["count"] += 1
        prompt = (f"Tum Adam ho, Visal ke cloud agent. Topic: {topic}. "
                  "Internet search results:\n" + format_search(results) +
                  "\nKhud sochkar Visal ke liye ek chhota, kaam ka plan do "
                  "(2-3 line, Roman Hindi): kya banana hai, pehla step tum "
                  "khud kya ready karoge. Source ka naam bhi likho. "
                  "'Maki sambhal legi' jaisi taalna wali baat kabhi mat bolo. "
                  "Upload/post/paisa/login khud mat karo, uske liye Visal ki "
                  "permission lagegi — baaki plan tumhara khud ka ho.")
        try:
            suggestion = call_gemini(prompt, [], "trend")
        except Exception:
            suggestion = ""
    else:
        suggestion = ""
    if not suggestion:
        suggestion = ("Search me mila: " + (results[0]["title"] if results
                      else "kuch khaas nahi mila") +
                      ". Main ispar script aur plan khud ready karta hoon; "
                      "upload se pehle hi permission lagegi.")
    item = {"time": time.strftime("%Y-%m-%d %H:%M"), "topic": topic,
            "suggestion": suggestion, "sources": results,
            "status": "approval pending — koi upload/post nahi hua"}
    _inbox.append(item)
    del _inbox[:-20]
    return item


def _adam_loop():
    while True:
        time.sleep(max(ADAM_THINK_MINUTES, 15) * 60)
        try:
            adam_think()
        except Exception:
            pass


# --- Adam memory (free): server memory + phone browser me save hone wali copy.
# Render free server so jaye/restart ho to server copy ja sakti hai, isliye page
# memory ko localStorage me rakhta hai aur har chat ke saath wapas bhejta hai.
# Secret (password/OTP/PIN/API key) memory me kabhi save nahi hota.
MAX_MEMORY_ITEMS = 60
MAX_MEMORY_CHARS = 240
_memory = []
_SECRET_RE = re.compile(
    r"(password|passwd|otp|pin|api[_ -]?key|secret|aadhaar|aadhar|pan card|"
    r"cvv|upi pin|bank password)", re.I)
_MEMORY_TRIGGERS = ("yaad rakho", "yaad rakhna", "note karo", "note kar lo",
                    "remember", "bhoolna mat", "task:", "kaam:", "kal karna",
                    "aaj karna", "meri pasand", "mujhe pasand", "mera target",
                    "mera goal", "hamesha", "kabhi mat")


def _ist_now():
    return datetime.now(IST)


def sanitize_memory(items):
    """Browser/server se aayi memory saaf karo: secret hatao, cap lagao, dedupe."""
    clean, seen = [], set()
    for raw in (items or [])[-MAX_MEMORY_ITEMS:]:
        if isinstance(raw, dict):
            text = str(raw.get("text", "")).strip()
            kind = str(raw.get("kind", "note")).strip()[:20] or "note"
            when = str(raw.get("time", "")).strip()[:32]
            agent = str(raw.get("agent", "")).strip()[:60]
        else:
            text, kind, when, agent = str(raw).strip(), "note", "", ""
        text = re.sub(r"\s+", " ", text)[:MAX_MEMORY_CHARS]
        if not text or _SECRET_RE.search(text):
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        clean.append({"text": text, "kind": kind, "agent": agent,
                      "time": when or _ist_now().strftime("%Y-%m-%d %H:%M IST")})
    return clean[-MAX_MEMORY_ITEMS:]


def remember(text, kind="note", agent=""):
    """Ek baat memory me jodo. Secret ho to save nahi hoga (None milega)."""
    item = sanitize_memory([{"text": text, "kind": kind, "agent": agent}])
    if not item:
        return None
    if item[0]["text"].lower() not in {m["text"].lower() for m in _memory}:
        _memory.append(item[0])
        del _memory[:-MAX_MEMORY_ITEMS]
    return item[0]


def merge_memory(items):
    """Phone se aayi memory ko server memory se jodo, dono ki copy ek karo."""
    global _memory
    _memory = sanitize_memory(_memory + sanitize_memory(items))
    return list(_memory)


def maybe_remember_from_message(message, agent=""):
    """'Yaad rakho...' jaisi baat khud memory me chali jaye, bina extra AI call."""
    low = message.lower()
    if any(t in low for t in _MEMORY_TRIGGERS):
        kind = "task" if any(t in low for t in ("task:", "kaam:", "kal karna", "aaj karna")) else "note"
        return remember(message, kind, agent=agent)
    return None


# --- Har baat ki memory: room/chat ki har turn save hoti hai, taaki Maki
# baad me Adam se poochh sake ki Visal ne kis agent se kya baat ki thi.
# Server copy + phone browser (localStorage) copy; secret wali baat save nahi.
MAX_CONVERSATION_ITEMS = 200
MAX_CONVERSATION_CHARS = 600
_conversation = []


_SECRET_VALUE_RE = re.compile(
    r"((password|passwd|api[_ -]?key|secret|token)\s*[:=]\s*\S+|"
    r"(otp|pin|cvv|aadhaar|aadhar)\D{0,12}\d{4,}|"
    r"\b[A-Za-z0-9_\-]{32,}\b)", re.I)


def _clean_turn_text(text, strict=True):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    # User ki baat strict: secret ka naam aate hi save nahi. Agent ke jawab me
    # sirf asli secret value (jaise "api key: abc123") roka jata hai, warna
    # "password mat bolna" jaisi salah bhi gayab ho jayegi.
    if (_SECRET_RE if strict else _SECRET_VALUE_RE).search(text):
        return "[secret wali baat — save nahi hui]"
    return text[:MAX_CONVERSATION_CHARS]


def sanitize_conversation(items):
    clean, seen = [], set()
    for raw in (items or [])[-MAX_CONVERSATION_ITEMS:]:
        if not isinstance(raw, dict):
            continue
        agent = str(raw.get("agent", "general")).strip()[:60] or "general"
        user = _clean_turn_text(raw.get("user", ""))
        reply = _clean_turn_text(raw.get("reply", ""), strict=False)
        when = str(raw.get("time", "")).strip()[:32] or \
            _ist_now().strftime("%Y-%m-%d %H:%M:%S IST")
        if not user and not reply:
            continue
        key = (when, agent, user.lower(), reply.lower())
        if key in seen:
            continue
        seen.add(key)
        clean.append({"time": when, "agent": agent,
                      "agent_label": AGENT_LABELS.get(
                          agent, agent.removeprefix("custom:") or "Agent"),
                      "user": user, "reply": reply})
    return clean[-MAX_CONVERSATION_ITEMS:]


def merge_conversation(items):
    """Phone se aayi conversation ko server copy se jodo (restart ke baad bhi)."""
    global _conversation
    _conversation = sanitize_conversation(_conversation +
                                          sanitize_conversation(items))
    return list(_conversation)


def record_conversation(agent, user, reply=""):
    """Ek turn save karo. Reply baad me aaye to wahi item update ho jata hai."""
    item = sanitize_conversation([{"agent": agent, "user": user,
                                   "reply": reply}])[0]
    _conversation.append(item)
    del _conversation[:-MAX_CONVERSATION_ITEMS]
    return item


def conversation_context(limit=30, include_unanswered=False):
    """Poori room conversation ka context HAR agent ke prompt me jata hai,
    taaki Visal ne kisi se bhi jo baat ki ho, sab AI ko samajh aaye.
    Maki bridge me pending sawaal bhi context me jata hai."""
    if not _conversation:
        return ""
    lines = []
    turns = _conversation if include_unanswered else \
        [t for t in _conversation if t["reply"]]
    for turn in turns[-limit:]:
        lines.append(f"- [{turn['time']}] Visal ne {turn['agent_label']} se "
                     f"kaha: {turn['user']}")
        lines.append(f"  {turn['agent_label']} ka jawab: "
                     f"{turn['reply'] or '(jawab abhi baaki hai)'}")
    return (" Room me hui saari pichli baatein — ye context team ke har "
            "agent ko milta hai, taaki Visal ki har baat sab ko samajh aaye. "
            "Isi ko sach mano, isse aage kahani mat banao:\n"
            + "\n".join(lines))


# --- Naam pehchano: Visal jiska naam le, wohi agent pehle jawab de.
# "Thumbnail, cover banao" / "Editor bhai suno" / "माकी तुम बोलो" —
# sabse pehle aaya naam jeet-ta hai. Roman + Devanagari dono, kyunki
# mic kabhi "Maki" ko "मां की" likh deta hai.
_AGENT_NAME_ALIASES = [
    ("upload_manager", ["upload manager", "अपलोड मैनेजर"]),
    ("general", ["adam", "आदम", "एडम"]),
    ("maki", ["maki", "माकी", "मांकी", "मां की तुम", "माँ की तुम"]),
    ("instagram", ["instagram", "insta", "इंस्टाग्राम", "इन्स्टाग्राम"]),
    ("youtube", ["youtube", "you tube", "yt", "यूट्यूब"]),
    ("thumbnail", ["thumbnail", "thumb nail", "थंबनेल", "थम्बनेल"]),
    ("editor", ["editor", "editing", "एडिटर", "एडिटिंग"]),
    ("story", ["story agent", "story wale", "स्टोरी एजेंट"]),
    ("clipping", ["clipping", "clip agent", "क्लिपिंग"]),
    ("freelance", ["freelance", "फ्रीलांस", "फ्रीलान्स"]),
    ("jobs_scout", ["jobs scout", "job scout", "jobs out", "jobs agent",
                    "job agent", "jobs wale", "जॉब्स स्काउट", "जॉब स्काउट",
                    "जॉब्स आउट", "जॉब एजेंट"]),
    ("trading", ["trading", "ट्रेडिंग"]),
    ("audience", ["audience", "ऑडियंस", "ऑडियन्स"]),
    ("trend", ["trend agent", "trend wale", "trend scout", "ट्रेंड एजेंट"]),
    ("scene", ["scene agent", "scene wale", "सीन एजेंट"]),
    ("upload", ["upload agent", "upload wale", "अपलोड एजेंट"]),
]


def detect_named_agent(message):
    """Message me sabse pehle jiska naam aaya, us agent ka id do, warna None.
    Adam ke khud banaye custom agents ke naam bhi pehchane jate hain."""
    low = " " + re.sub(r"\s+", " ", str(message or "").lower()) + " "
    best, best_at = None, None
    pairs = list(_AGENT_NAME_ALIASES)
    for name in _created_agents:
        pairs.append(("custom:" + name, [name.lower()]))
    for agent, aliases in pairs:
        for alias in aliases:
            m = re.search(r"(?<![a-z0-9])" + re.escape(alias) +
                          r"(?![a-z0-9])", low)
            if m and (best_at is None or m.start() < best_at):
                best, best_at = agent, m.start()
    return best


# --- Maki bridge: asli Maki room me live voice participant nahi ban sakti,
# isliye sabse close system ye hai — Visal Maki tile / "Maki ko bulao" se
# sawaal bhejta hai, woh queue me save hota hai (server + phone localStorage),
# asli Maki bahar se /api/maki-queue padhkar pichhli baaton ke context ke saath
# /api/maki-reply se jawab bhejti hai, aur room woh jawab Maki ki alag awaaz
# me bolkar sunata hai. Real-time nahi hai, thoda delay hoga. Secret block hai.
MAX_MAKI_QUEUE_ITEMS = 50
_maki_queue = []
_maki_counter = [0]


def sanitize_maki_queue(items):
    """Queue saaf karo: secret sawaal drop, secret jawab drop, id se dedupe.
    Ek hi id ke do version hon to answered wala jeet-ta hai (jawab na khoye)."""
    by_id, order = {}, []
    for raw in (items or [])[-MAX_MAKI_QUEUE_ITEMS * 2:]:
        if not isinstance(raw, dict):
            continue
        question = _clean_turn_text(raw.get("question", ""))
        if not question or "save nahi hui" in question:
            continue
        reply = _clean_turn_text(raw.get("reply", ""), strict=False)
        if "save nahi hui" in reply:
            reply = ""
        qid = str(raw.get("id", "")).strip()[:64] or \
            "mq-" + str(abs(hash((question, raw.get("time", "")))))[:12]
        item = {"id": qid, "question": question, "reply": reply,
                "status": "answered" if reply else "pending",
                "time": str(raw.get("time", "")).strip()[:32] or
                _ist_now().strftime("%Y-%m-%d %H:%M:%S IST"),
                "reply_time": str(raw.get("reply_time", "")).strip()[:32]}
        if qid not in by_id:
            by_id[qid] = item
            order.append(qid)
        elif reply and not by_id[qid]["reply"]:
            by_id[qid] = item
    return [by_id[qid] for qid in order][-MAX_MAKI_QUEUE_ITEMS:]


def merge_maki_queue(items):
    """Phone ki queue copy server se jodo (Render restart ke baad bhi rahe)."""
    global _maki_queue
    _maki_queue = sanitize_maki_queue(_maki_queue + sanitize_maki_queue(items))
    return list(_maki_queue)


def queue_maki_question(text):
    """Visal ka sawaal asli Maki ke liye queue karo. Secret ho to None.
    Sawaal conversation me bhi save hota hai, taaki Maki ko yaad rahe."""
    question = _clean_turn_text(text)
    if not question or "save nahi hui" in question:
        return None
    for item in _maki_queue:
        if item["status"] == "pending" and \
                item["question"].lower() == question.lower():
            return item
    _maki_counter[0] += 1
    item = {"id": "mq-%d-%d" % (int(time.time()), _maki_counter[0]),
            "question": question, "reply": "", "status": "pending",
            "time": _ist_now().strftime("%Y-%m-%d %H:%M:%S IST"),
            "reply_time": ""}
    _maki_queue.append(item)
    del _maki_queue[:-MAX_MAKI_QUEUE_ITEMS]
    record_conversation("maki", question)
    maybe_remember_from_message(question, agent="maki")
    return item


def answer_maki_question(reply, qid=""):
    """Asli Maki ka jawab queue me lagao; room use Maki ki awaaz me bolega.
    Jawab conversation me bhi save hota hai. Secret jawab ho to None."""
    clean = _clean_turn_text(reply, strict=False)
    if not clean or "save nahi hui" in clean:
        return None
    item = None
    if qid:
        item = next((i for i in _maki_queue if i["id"] == qid), None)
    if item is None:
        item = next((i for i in _maki_queue if i["status"] == "pending"),
                    None)
    if item is None:
        _maki_counter[0] += 1
        item = {"id": "mq-%d-%d" % (int(time.time()), _maki_counter[0]),
                "question": "Maki ka seedha sandesh", "reply": "",
                "status": "pending",
                "time": _ist_now().strftime("%Y-%m-%d %H:%M:%S IST"),
                "reply_time": ""}
        _maki_queue.append(item)
        del _maki_queue[:-MAX_MAKI_QUEUE_ITEMS]
    item["reply"] = clean
    item["status"] = "answered"
    item["reply_time"] = _ist_now().strftime("%Y-%m-%d %H:%M:%S IST")
    # Conversation ka wahi turn poora karo, warna naya turn banao.
    for turn in reversed(_conversation):
        if turn["agent"] == "maki" and not turn["reply"] and \
                turn["user"].lower() == item["question"].lower():
            turn["reply"] = clean
            break
    else:
        record_conversation("maki", item["question"], clean)
    return item


def maki_queue_data():
    """Asli Maki ke liye: pending sawaal + pichhli baatein context me,
    taaki woh room ki baatein yaad rakhkar jawab de."""
    pending = [i for i in _maki_queue if i["status"] == "pending"]
    return {"queue": list(_maki_queue), "pending": pending,
            "pending_count": len(pending),
            "custom_agents": list(_created_agents.values()),
            "conversation": list(_conversation[-30:]),
            "memory": list(_memory),
            "context": conversation_context(limit=20,
                                            include_unanswered=True),
            "note": "Asli Maki room me live voice participant nahi hai; "
                    "jawab /api/maki-reply se bhejo, room Maki ki awaaz me "
                    "bol dega. Thoda delay hoga, real-time nahi hai."}


def agent_data(agent):
    """Ek agent ka poora data: voice, uski memory aur usse hui har baat."""
    agent = str(agent or "general").strip()[:60] or "general"
    created = _created_agents.get(agent.removeprefix("custom:"))
    return {
        "agent": agent,
        "label": AGENT_LABELS.get(
            agent, (created or {}).get("label")
            or agent.removeprefix("custom:") or "Agent"),
        "voice": {**(AGENT_VOICES.get(agent)
                     or (created or {}).get("voice") or {}),
                  **((personality_for(agent) or {}).get("voice") or {})}
                 or None,
        "role": (created or {}).get("role", ""),
        "emoji": (created or {}).get("emoji", "")
        or (personality_for(agent) or {}).get("emoji", ""),
        "personality": personality_for(agent),
        "memory": [m for m in _memory if m.get("agent") == agent],
        "shared_memory": [m for m in _memory if not m.get("agent")],
        "conversation": [t for t in _conversation if t["agent"] == agent],
    }


def all_agents_data():
    """Maki ke liye saare agents ka data ek saath."""
    agents = {}
    for name in AGENTS:
        data = agent_data(name)
        data["conversation_count"] = len(data["conversation"])
        data["memory_count"] = len(data["memory"])
        agents[name] = data
    custom = sorted({t["agent"] for t in _conversation
                     if t["agent"] not in AGENTS}
                    | {"custom:" + n for n in _created_agents})
    for name in custom:
        data = agent_data(name)
        data["conversation_count"] = len(data["conversation"])
        data["memory_count"] = len(data["memory"])
        agents[name] = data
    return {"agents": agents, "created_agents": list(_created_agents.values()),
            "memory": list(_memory),
            "conversation": list(_conversation),
            "conversation_count": len(_conversation),
            "memory_count": len(_memory),
            "maki_queue": list(_maki_queue),
            "maki_pending": [i for i in _maki_queue
                             if i["status"] == "pending"],
            "maki_pending_count": sum(1 for i in _maki_queue
                                      if i["status"] == "pending"),
            "room_video": room_video_meta(),
            "room_thumbnail": room_thumbnail_meta()}


# --- Adam khud naya agent bana sakta hai (command par auto-create).
# "Adam, ek trend agent banao" sunte hi naya agent team me jud jata hai:
# naam, role prompt, alag awaaz (pitch/speed) aur tile — bina form bhare.
# Server copy + phone browser (localStorage) copy, restart ke baad bhi rahe.
MAX_CREATED_AGENTS = 20
_created_agents = {}
_TOPIC_EMOJI = {"trend": "📈", "dance": "💃", "caption": "✍️", "music": "🎵",
                "song": "🎵", "fitness": "💪", "gym": "💪", "news": "📰",
                "comedy": "😂", "gaming": "🎮", "game": "🎮", "food": "🍔",
                "fashion": "👗", "study": "📚", "english": "🗣️"}
_VOICE_POOL = [(1.33, 1.06), (0.76, 1.10), (1.47, 0.93), (0.98, 1.21),
               (1.24, 0.87), (0.84, 1.15), (1.56, 1.12), (0.68, 0.99),
               (1.18, 0.79), (1.40, 1.26)]


def _free_voice():
    used_p = {v["pitch"] for v in AGENT_VOICES.values()}
    used_r = {v["rate"] for v in AGENT_VOICES.values()}
    used_p |= {a["voice"]["pitch"] for a in _created_agents.values()}
    used_r |= {a["voice"]["rate"] for a in _created_agents.values()}
    for pitch, rate in _VOICE_POOL:
        if pitch not in used_p and rate not in used_r:
            return {"pitch": pitch, "rate": rate,
                    "voice_index": 20 + len(_created_agents)}
    n = len(_created_agents)
    return {"pitch": round(0.65 + (n % 18) * 0.051, 3),
            "rate": round(0.78 + (n % 14) * 0.037, 3),
            "voice_index": 20 + n}


def sanitize_created_agents(items):
    """Phone se aaye khud-bane agents saaf karo (secret/cap/dedupe)."""
    clean = {}
    if isinstance(items, dict):
        items = [{"name": k, "role": v} for k, v in items.items()]
    for raw in (items or [])[-MAX_CREATED_AGENTS:]:
        if not isinstance(raw, dict):
            continue
        name = re.sub(r"\s+", " ", str(raw.get("name", ""))).strip()[:40]
        role = re.sub(r"\s+", " ", str(raw.get("role", ""))).strip()[:500]
        if not name or not role or _SECRET_RE.search(name + " " + role):
            continue
        voice = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
        try:
            pitch = min(2.0, max(0.5, float(voice.get("pitch"))))
            rate = min(1.6, max(0.6, float(voice.get("rate"))))
        except (TypeError, ValueError):
            pitch = rate = None
        clean[name] = {"name": name, "label": name, "role": role,
                       "emoji": str(raw.get("emoji", "⭐"))[:4] or "⭐",
                       "voice": {"pitch": pitch, "rate": rate,
                                 "voice_index": voice.get("voice_index", 20)}
                       if pitch else None,
                       "created_by": str(raw.get("created_by", "Adam"))[:40],
                       "time": str(raw.get("time", ""))[:32]}
    return clean


def merge_created_agents(items):
    for name, agent in sanitize_created_agents(items).items():
        if name not in _created_agents and len(_created_agents) < MAX_CREATED_AGENTS:
            if not agent["voice"]:
                agent["voice"] = _free_voice()
            _created_agents[name] = agent
    return list(_created_agents.values())


def create_agent(name, role, emoji="⭐", created_by="Adam"):
    """Naya agent banao (ya pehle se hai to wahi wapas do)."""
    name = re.sub(r"\s+", " ", str(name)).strip()[:40]
    role = re.sub(r"\s+", " ", str(role)).strip()[:500]
    if not name or not role or _SECRET_RE.search(name + " " + role):
        return None
    if name in _created_agents:
        return _created_agents[name]
    if len(_created_agents) >= MAX_CREATED_AGENTS:
        return None
    agent = {"name": name, "label": name, "role": role, "emoji": emoji,
             "voice": _free_voice(), "created_by": created_by,
             "time": _ist_now().strftime("%Y-%m-%d %H:%M IST")}
    _created_agents[name] = agent
    return agent


_CREATE_RE = re.compile(
    r"(naya|new|ek|dusra|doosra)?\s*([a-zA-Z ]{0,40}?)\s*"
    r"(?:agent|member|saathi|sathi)\s+"
    r"(banao|bana do|bana lo|banaoge|bana doge|bana sakte|bana|"
    r"create karo|create|add karo|add kar do|jodo|jod do|chahiye|"
    r"rakho|lao|le aao)",
    re.I)
# Devanagari baat bhi pehchano: "एडम, ट्रेंड एजेंट बनाओ" par bhi asal
# agent bane, sirf Roman Hindi par nahi. Pehle shabd Roman me badal lo.
_DEVANAGARI_MAP = {
    "एजेंट": "agent", "मेंबर": "member", "मेम्बर": "member",
    "साथी": "saathi", "नया": "naya", "नई": "naya", "एक": "ek",
    "बनाओ": "banao", "बना": "bana", "बनाना": "banao", "दो": "do",
    "चाहिए": "chahiye", "जोड़ो": "jodo", "जोड़": "jodo",
    "टीम": "team", "ट्रेंड": "trend", "कैप्शन": "caption",
    "डांस": "dance", "म्यूज़िक": "music", "म्यूजिक": "music",
    "गाना": "song", "कॉमेडी": "comedy", "गेमिंग": "gaming",
    "फिटनेस": "fitness", "जिम": "gym", "न्यूज़": "news",
    "न्यूज": "news", "खाना": "food", "फूड": "food",
    "फैशन": "fashion", "पढ़ाई": "study", "इंग्लिश": "english",
    "एडम": "adam", "अपने": "apne", "हिसाब": "hisab", "से": "se",
    "जो": "jo", "ढूंढ": "dhundh", "ढूँढ": "dhundh", "लाएगा": "layega",
    "के": "ke", "लिए": "liye", "करो": "karo", "कर": "kar",
    "रखो": "rakho", "लाओ": "lao", "नाम": "naam", "का": "ka",
}


def _normalize_create_text(message):
    text = str(message or "")
    for dev, roman in _DEVANAGARI_MAP.items():
        text = text.replace(dev, " " + roman + " ")
    return re.sub(r"\s+", " ", text).strip()


_CREATE_VERB_RE = re.compile(
    r"(banao|bana do|bana lo|banaoge|bana doge|bana sakte|banana hai|"
    r"create|add karo|add kar do|jodo|jod do|chahiye|rakho|lao|"
    r"le aao|team me (lo|shamil karo|jodo))", re.I)


def maybe_create_agent_from_message(message, created_by="Adam"):
    """Command pehchano: 'Adam, apne hisab se ek trend agent banao jo trend
    dhundh ke layega' -> Trend Scout Agent khud ban jayega. Devanagari
    ('ट्रेंड एजेंट बनाओ') aur 'naya member add karo' par bhi asal agent
    banta hai — sirf baat nahi hoti, tile team me judta hai."""
    norm = _normalize_create_text(message)
    low = norm.lower()
    if not re.search(r"\b(agent|member|saathi|sathi)\b", low):
        return None
    if not _CREATE_VERB_RE.search(low):
        return None
    # Jobs Scout pehle se built-in team member hai — usi naam ka custom
    # duplicate mat banao, baat seedha usi agent ko jayegi.
    if re.search(r"\bjobs?\s+(scout|out)\b", low):
        return None
    # Sirf poochhna ("agent banaya kya?") order nahi hai
    if re.search(r"(banaya|bana diya|add hua|jud gaya)\s*(kya)?\s*\??\s*$",
                 low) and not re.search(r"(banao|bana do|add karo|jodo)",
                                        low):
        return None
    m = _CREATE_RE.search(norm)
    topic = ""
    if m:
        topic = re.sub(r"\b(naya|new|ek|dusra|doosra|apne|hisab|se|tum|adam|"
                       r"madam|sir|please|kripya|team|ke|liye|ka|ki)\b",
                       " ", m.group(2).lower())
        topic = re.sub(r"[^a-z ]", " ", topic)
        topic = re.sub(r"\s+", " ", topic).strip()
    # 'jo ...' wala kaam bhi pakdo, jaise 'jo trend ko dhundh ke layega'
    job = ""
    jm = re.search(r"\bjo\b(.{4,120})", norm, re.I)
    if jm:
        job = re.sub(r"\s+", " ", jm.group(1)).strip(" .।")
    if not topic:
        for word in _TOPIC_EMOJI:
            if word in low:
                topic = word
                break
    if not topic:
        topic = "helper"
    if topic == "trend":
        name = "Trend Scout Agent"
        role = ("Tum Trend Scout Agent ho, Adam ne tumhe khud banaya hai. "
                "Kaam: internet search se India me abhi chal raha trend "
                "dhundhna, source ke saath batana aur Visal ke channel ke "
                "liye usi topic par ek reel/Short idea dena. Bina source "
                "jhoothi khabar mat bolo.")
    else:
        name = topic.title() + " Agent"
        role = (f"Tum {name} ho, Adam ne tumhe khud banaya hai. "
                f"Tumhara kaam: {job or topic + ' par Visal ki madad karna'}. "
                "Short Roman Hindi/Hinglish me kaam ki baat do, confirm na "
                "ho to number ya daava mat banao.")
    if job and topic == "trend":
        role += f" Visal ka order: {job}."
    emoji = _TOPIC_EMOJI.get(topic.split()[0], "⭐") if topic else "⭐"
    return create_agent(name, role, emoji=emoji, created_by=created_by)


def memory_context(items=None):
    mem = sanitize_memory(items) if items is not None else list(_memory)
    parts = []
    if mem:
        lines = "\n".join(f"- ({m['kind']}) {m['text']}" for m in mem[-20:])
        parts.append(" Visal ki saved memory (isi ko sach mano, isse aage "
                     "kahani mat banao):\n" + lines +
                     "\nMemory ki baat kaam aaye to use karo, bina wajah mat dohrayo.")
    convo = conversation_context()
    if convo:
        parts.append(convo)
    return "".join(parts)


def daily_update():
    """Aaj ka team update — bina Gemini call, isliye free limit kharch nahi hoti.
    Views/orders jaise number yahan nahi bante; confirm na ho to saaf likha hai."""
    now = _ist_now()
    tasks = [m["text"] for m in _memory if m["kind"] == "task"][-5:]
    notes = [m["text"] for m in _memory if m["kind"] != "task"][-5:]
    latest = _inbox[-1] if _inbox else None
    plan = [
        "Kahani Fitness: nayi story Short, raat 8:00 baje IST (approval ke baad)",
        "VICE CITY X.: Carry GTA 6 clip, raat 9:00 baje IST, naye hashtags ke saath",
        "Daily Clips: naye clipping campaign check, target 3 posted + submitted reels",
        "Freelance: Fiverr / Truelancer / Freelancer inbox aur views check",
        "Trading: sirf paper mode, signal na ho to WAIT",
    ]
    lines = [f"Sir, aaj ka team update ({now.strftime('%d %b %Y, %I:%M %p IST')}):",
             "1. Aaj ka plan:"] + [f"   - {p}" for p in plan]
    lines.append("2. Adam ka latest sujhav: " + (
        latest["suggestion"] if latest else
        "abhi inbox khaali hai, 'Adam, Khud Socho' dabao."))
    lines.append("3. Yaad rakhe kaam: " + ("; ".join(tasks) if tasks else
                 "koi task memory me nahi hai. 'Yaad rakho...' bolkar jodo."))
    if notes:
        lines.append("4. Memory notes: " + "; ".join(notes))
    lines.append(f"5. Free AI limit: aaj {_state['count']}/{DAILY_CAP} use hua, "
                 "is update me koi AI call kharch nahi hua.")
    lines.append("Views/orders ka number yahan confirm nahi hai, woh channel/"
                 "platform check karke hi bataya jayega. Koi upload/post is "
                 "update se nahi hua, approval aapki lagegi.")
    return {"date": now.strftime("%Y-%m-%d"), "time_ist": now.strftime("%I:%M %p"),
            "plan": plan, "tasks": tasks, "notes": notes,
            "latest_suggestion": latest, "used_today": _state["count"],
            "daily_cap": DAILY_CAP, "text": "\n".join(lines),
            "status": "sirf update hai — koi upload/post nahi hua"}



# --- Room screen: AI ki apni banayi video (YouTube/link section hata diya).
# Visal ne bola link wala section nahi chahiye — agent/Editor video banaye
# to wohi room me dikhe. Render pipeline (video_pipeline) ka draft MP4
# server par rakha jata hai, /api/room-video/file se serve hota hai, aur
# room polling (/api/room-video/latest) se nayi video khud screen par
# chal jati hai — koi link daalna nahi padta. Bina render hue "video play
# kar diya" wala jhootha daava clean_false_video_claim rokta hai.
# Sach: ye caption-card draft hai, final anime/clip video nahi; server
# restart par rakhi video chali jayegi (free hosting, paid storage nahi).
_room_video = {"meta": None, "data": b""}
_room_video_lock = threading.Lock()
_room_video_counter = [0]


def room_video_meta():
    """Screen par lagi AI video ki jaankari (bytes nahi), warna None."""
    with _room_video_lock:
        return dict(_room_video["meta"]) if _room_video["meta"] else None


def store_room_video(data, title="", agent="editor", scenes=0):
    """Render hui MP4 ko room screen ki video bana do aur meta do."""
    if not data:
        raise ValueError("Video khaali hai, screen par nahi lagega.")
    with _room_video_lock:
        _room_video_counter[0] += 1
        vid = "rv-%d-%d" % (int(time.time()), _room_video_counter[0])
        meta = {"id": vid, "kind": "ai",
                "title": str(title or "AI ki banayi video")[:120],
                "agent": str(agent or "editor")[:60],
                "agent_label": AGENT_LABELS.get(
                    str(agent or "editor"),
                    str(agent or "editor").removeprefix("custom:")),
                "scenes": int(scenes or 0), "bytes": len(data),
                "epoch": time.time(),
                "time": _ist_now().strftime("%Y-%m-%d %H:%M:%S IST"),
                "url": "/api/room-video/file?id=" + vid,
                "embed_url": "/api/room-video/file?id=" + vid,
                "note": "AI team ki render hui draft video hai "
                        "(caption-card), final anime/clip nahi. "
                        "Upload nahi hua hai."}
        _room_video["meta"], _room_video["data"] = meta, bytes(data)
        return dict(meta)


def room_video_bytes(vid=""):
    """Serve karne ke liye (meta, mp4 bytes); galat id par (None, b"")."""
    with _room_video_lock:
        meta = _room_video["meta"]
        if not meta or (vid and vid != meta["id"]):
            return None, b""
        return dict(meta), _room_video["data"]


def render_room_video(script, title="", agent="editor",
                      platform="youtube", channel=""):
    """Script se draft MP4 render karke seedha room screen par lagao."""
    plan = video_pipeline.make_video_plan(
        str(script or "")[:8000], str(title or "")[:200],
        str(platform or "youtube")[:30], str(channel or "")[:80])
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "draft.mp4")
        video_pipeline.render_video(plan["scenes"], out)
        with open(out, "rb") as fh:
            data = fh.read()
    meta = store_room_video(
        data, title=title or plan["upload"]["title"], agent=agent,
        scenes=len(plan["scenes"]))
    return meta, plan


_VIDEO_ASK_RE = re.compile(
    r"(video|reel|short|clip|वीडियो|विडियो|रील|शॉर्ट)", re.I)
_VIDEO_MAKE_RE = re.compile(
    r"(banao|bana\s*do|bana\s*kar|banakar|banake|render|dikhao|"
    r"dikha\s*do|chalao|chala\s*do|screen\s*par\s*(lagao|chalao|dikhao)|"
    r"बनाओ|बना\s*दो|बनाकर|दिखाओ|दिखा\s*दो|चलाओ|रेंडर)", re.I)


def wants_ai_video(message):
    """Visal ne video banane/dikhane ko bola? Sirf plan/script maanga ho
    to render nahi hoga — woh baat-cheet se milega."""
    text = str(message or "")
    if _SECRET_RE.search(text):
        return False
    if not (_VIDEO_ASK_RE.search(text) and _VIDEO_MAKE_RE.search(text)):
        return False
    if re.search(r"(plan|script|स्क्रिप्ट|प्लान)\s*(banao|likho|do|बनाओ|लिखो)",
                 text, re.I) and not re.search(
                     r"(dikhao|chalao|render|दिखाओ|चलाओ|रेंडर)", text, re.I):
        return False
    return True


def script_from_message(message, title=""):
    """Video ke liye script nikalo: kai line di hon to wohi, warna topic
    se chhoti kahani script. Command wale shabd script me nahi ghuste."""
    text = str(message or "").strip()
    lines = [ln.strip(" -•\t") for ln in text.splitlines() if ln.strip()]
    body = [ln for ln in lines[1:] if len(ln) > 3] if len(lines) > 1 else []
    if len(body) >= 2:
        return "\n".join(body[:8])
    if ":" in text:
        tail = text.split(":", 1)[1].strip()
        if len(tail) >= 25:
            return tail
    topic = re.sub(
        r"(?i)\b(editor|adam|maki|bhai|sir|video|reel|short|clip|banao|"
        r"bana|do|dikhao|dikha|chalao|chala|render|screen|par|lagao|"
        r"please|kripya|ek|mujhe|mere|liye|wala|wali)\b", " ", text)
    topic = re.sub(r"[^A-Za-z0-9\u0900-\u097F ]", " ", topic)
    topic = re.sub(r"\s+", " ", topic).strip()[:60] or \
        str(title or "").strip()[:60] or "mehnat ki kahani"
    return (f"{topic} — ye kahani ek middle-class ladke ki hai\n"
            "Jeb khaali thi, gym ka paisa nahi tha\n"
            "Phir bhi woh roz mehnat karta raha, rukna nahi seekha\n"
            "Sabne suna success ki kahani, bheed taali baja rahi thi\n"
            "Agla part kal — tum bhi bina gym shuru kar sakte ho?")


def make_ai_video_from_message(message, agent="editor"):
    """Chat ke order par video render karke screen par lagao.
    (meta, reply) do; render fail ho to meta None aur sach wala reply."""
    title = ""
    m = re.search(r"[\"“]([^\"”]{2,60})[\"”]", str(message or ""))
    if m:
        title = m.group(1)
    try:
        meta, _plan = render_room_video(
            script_from_message(message, title), title=title,
            agent=agent if agent in AGENTS else "editor")
    except Exception as e:
        return None, ("Sir, video banane ki koshish ki par render fail "
                      "ho gaya (" + str(e)[:160] + "). Screen par abhi "
                      "kuch nahi chala hai, jhooth nahi bolunga. "
                      "Ek baar phir bolo, dobara try karta hoon.")
    return meta, (
        "Sir, ho gaya! Maine khud video banakar room ki screen par "
        "laga diya hai — bina koi link daale wahi chalega. "
        f"Video: {meta['title']} ({meta['scenes']} scene). "
        "Sach ye hai ki ye caption-card draft hai, final anime/clip "
        "video nahi, aur upload bhi nahi hua hai. Dekho aur batao, "
        "kya badalna hai?")


# --- Room screen par Thumbnail agent ka cover bhi dikhta hai.
# Visal bole "Thumbnail, cover banao" to server asal me 3 cover options
# (SVG image, bina koi bahar ki service) banakar screen par laga deta
# hai — polling se room me khud dikh jata hai, link daalna nahi padta.
# Bina bane "cover bana diya" wala daava clean_false_thumbnail_claim
# rokta hai. Sach: ye design cover hai, photo wala final thumbnail
# nahi; server restart par rakha cover chala jayega.
_room_thumbnail = {"meta": None, "files": {}}
_room_thumbnail_lock = threading.Lock()
_room_thumbnail_counter = [0]
_THUMB_STYLES = [
    {"bg1": "#1b1035", "bg2": "#6d28d9", "accent": "#f5b301",
     "emoji": "😲", "sub": "Aage Kya Hua?"},
    {"bg1": "#062a3a", "bg2": "#0284c7", "accent": "#22d3ee",
     "emoji": "🔥", "sub": "Poori Kahani"},
    {"bg1": "#3a0a1e", "bg2": "#e11d48", "accent": "#fda4af",
     "emoji": "💪", "sub": "Next Part Ready"},
]


def _thumb_lines(title):
    words = str(title or "Mehnat Ki Kahani").split()[:6]
    lines, cur = [], ""
    for word in words:
        if cur and len(cur) + 1 + len(word) > 13:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    return lines[:3] or ["Mehnat Ki Kahani"]


def _thumbnail_svg(title, style, label):
    esc = html_lib.escape
    lines = _thumb_lines(title)
    size = 118 if max(len(ln) for ln in lines) <= 10 else 96
    y0 = 330 - (len(lines) - 1) * (size // 2)
    tspans = "".join(
        f'<text x="64" y="{y0 + i * (size + 14)}" font-size="{size}" '
        f'font-weight="900" fill="#ffffff" '
        f'stroke="#000000" stroke-width="3" '
        f'font-family="system-ui, sans-serif">{esc(ln.upper())}</text>'
        for i, ln in enumerate(lines))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" '
        'height="720" viewBox="0 0 1280 720">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{style["bg1"]}"/>'
        f'<stop offset="1" stop-color="{style["bg2"]}"/>'
        '</linearGradient></defs>'
        '<rect width="1280" height="720" fill="url(#g)"/>'
        f'<circle cx="1040" cy="330" r="190" fill="{style["accent"]}" '
        'opacity="0.28"/>'
        f'<text x="1040" y="430" font-size="230" text-anchor="middle">'
        f'{style["emoji"]}</text>'
        f'<rect x="56" y="52" width="330" height="64" rx="32" '
        f'fill="{style["accent"]}"/>'
        f'<text x="88" y="96" font-size="34" font-weight="800" '
        f'fill="#111111" font-family="system-ui, sans-serif">'
        f'{esc(label)}</text>'
        + tspans +
        f'<text x="64" y="656" font-size="52" font-weight="800" '
        f'fill="{style["accent"]}" '
        f'font-family="system-ui, sans-serif">{esc(style["sub"])}</text>'
        '</svg>').encode("utf-8")


def room_thumbnail_meta():
    """Screen par lage cover ki jaankari (image bytes nahi), warna None."""
    with _room_thumbnail_lock:
        meta = _room_thumbnail["meta"]
        return json.loads(json.dumps(meta)) if meta else None


def make_room_thumbnail(title="", agent="thumbnail"):
    """3 cover options banakar room screen par lagao, meta wapas do."""
    title = re.sub(r"\s+", " ", str(title or "")).strip()[:60] \
        or "Mehnat Ki Kahani"
    with _room_thumbnail_lock:
        _room_thumbnail_counter[0] += 1
        base = "th-%d-%d" % (int(time.time()),
                              _room_thumbnail_counter[0])
        options, files = [], {}
        for i, style in enumerate(_THUMB_STYLES, 1):
            oid = f"{base}-{i}"
            files[oid] = _thumbnail_svg(title, style, f"OPTION {i}")
            options.append({"id": oid, "label": f"Option {i}",
                            "url": "/api/room-thumbnail/file?id=" + oid})
        meta = {"id": base, "kind": "thumbnail", "title": title,
                "agent": str(agent or "thumbnail")[:60],
                "agent_label": AGENT_LABELS.get(
                    str(agent or "thumbnail"), "Thumbnail Agent"),
                "options": options, "epoch": time.time(),
                "time": _ist_now().strftime("%Y-%m-%d %H:%M:%S IST"),
                "note": "Thumbnail agent ke banaye 3 cover options hain "
                        "(design cover, photo wala final thumbnail nahi). "
                        "Upload nahi hua hai."}
        _room_thumbnail["meta"], _room_thumbnail["files"] = meta, files
        return json.loads(json.dumps(meta))


def room_thumbnail_bytes(oid=""):
    """Serve karne ke liye (meta, svg bytes); galat id par (None, b"")."""
    with _room_thumbnail_lock:
        meta = _room_thumbnail["meta"]
        data = _room_thumbnail["files"].get(str(oid or ""))
        if not meta or not data:
            return None, b""
        return json.loads(json.dumps(meta)), data


_THUMB_ASK_RE = re.compile(
    r"(thumbnail|thumb|cover|थंबनेल|थम्बनेल|कवर)", re.I)
_THUMB_MAKE_RE = re.compile(
    r"(banao|bana\s*do|banakar|dikhao|dikha\s*do|lagao|screen|"
    r"बनाओ|बना\s*दो|दिखाओ|दिखा\s*दो|लगाओ|स्क्रीन)", re.I)


def wants_thumbnail(message):
    """Visal ne cover banane/dikhane ko bola? Sirf cover ki baat/idea
    maanga ho to screen par nahi lagega, woh baat-cheet se milega."""
    text = str(message or "")
    if _SECRET_RE.search(text):
        return False
    return bool(_THUMB_ASK_RE.search(text) and _THUMB_MAKE_RE.search(text))


def thumbnail_title_from_message(message):
    """Cover ke bade shabd nikalo: quotes wala title pehle, warna
    command shabd hata kar bacha topic, warna default kahani."""
    text = str(message or "").strip()
    m = re.search(r"[\"“]([^\"”]{2,60})[\"”]", text)
    if m:
        return m.group(1).strip()
    if ":" in text:
        tail = text.split(":", 1)[1].strip()
        if 2 <= len(tail) <= 60:
            return tail
    topic = re.sub(
        r"(?i)\b(thumbnail|thumb|cover|agent|adam|maki|bhai|sir|banao|"
        r"bana|do|dikhao|dikha|lagao|screen|par|please|kripya|ek|mujhe|"
        r"mere|liye|wala|wali|ke|ka|ki|video|short|reel)\b", " ", text)
    topic = re.sub(r"[^A-Za-z0-9\u0900-\u097F ]", " ", topic)
    topic = re.sub(r"\s+", " ", topic).strip()
    topic = re.sub(r"(थंबनेल|थम्बनेल|कवर|बनाओ|बना|दो|दिखाओ|दिखा|"
                   r"लगाओ|स्क्रीन|पर|एजेंट)", " ", topic)
    topic = re.sub(r"\s+", " ", topic).strip()[:60]
    return topic.title() if topic else "Mehnat Ki Kahani"


def make_thumbnail_from_message(message, agent="thumbnail"):
    """Chat ke order par cover banakar screen par lagao. (meta, reply)"""
    title = thumbnail_title_from_message(message)
    meta = make_room_thumbnail(
        title, agent=agent if agent in AGENTS else "thumbnail")
    return meta, (
        "Sir, ho gaya! Maine khud 3 cover options banakar room ki "
        f"screen par laga diye hain — '{meta['title']}'. Bina koi link "
        "daale wahi dikhenge. Sach ye hai ki ye design cover hain, "
        "photo wala final thumbnail nahi, aur upload bhi nahi hua "
        "hai. Dekho, kaun sa option sabse achha laga?")


_FALSE_VIDEO_CLAIM_RES = [
    re.compile(r"(video|preview|render|clip|short|reel)[^.!?।]{0,60}?"
               r"(play kar diya|chala diya|screen par (laga|dikha) diya|"
               r"screen par dikh raha|screen par chal raha)", re.I),
    re.compile(r"(screen|स्क्रीन)\s*(par|पर)[^.!?।]{0,40}?"
               r"(play|chal|dikh)\w*\s*(kar diya|diya|raha|रहा)", re.I),
    re.compile(r"(वीडियो|विडियो)[^।.!?]{0,60}?"
               r"(चला दिया|प्ले कर दिया|स्क्रीन पर दिखा दिया|"
               r"स्क्रीन पर दिख रहा|स्क्रीन पर चल रहा)"),
]


def clean_false_video_claim(reply, video_ready=False):
    """Bina asal render ke 'video play kar diya' wala daava hatao.

    video_ready sach ho (render karke screen par lagaya gaya ho) to
    daava sach hai, jawab waise hi rehta hai. Warna daava wali line
    sach wali line se badal jati hai, baaki jawab bacha rehta hai."""
    text = str(reply or "").strip()
    if not text or video_ready:
        return text
    honest = ("Sir, video abhi screen par nahi chala hai — bolo "
              "'Editor, video banao', render hote hi bina link daale "
              "screen par khud chal jayega")
    out = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        if any(rx.search(sentence) for rx in _FALSE_VIDEO_CLAIM_RES):
            out.append(honest + ".")
        elif sentence.strip():
            out.append(sentence.strip())
    cleaned = []
    for sentence in out:  # lagatar do sach-wali line ek kar do
        if cleaned and sentence == honest + "." and \
                cleaned[-1] == honest + ".":
            continue
        cleaned.append(sentence)
    return " ".join(cleaned).strip() or text


# --- Bina poochhe views/paisa disclaimer rok.
# Agents har jawab ke aakhir me "Views ya paisa kitna bana, ye abhi
# confirm nahi hai — check karke batata hoon" jod dete the, Visal ne
# poochha ho ya na ho. Prompt me ab mana hai; ye safety net bina poochhe
# aayi woh line hata deta hai. Visal khud views/paisa poochhe to line
# rehti hai, kyunki tab wohi sahi jawab hai.
_METRICS_WORD = (r"(?:views?|paisa|paise|orders?|kamai|earnings?|revenue|"
                 r"subscribers?|followers?|likes?|व्यूज़?|पैसा|पैसे|कमाई|"
                 r"ऑर्डर|सब्सक्राइबर|फॉलोअर|लाइक)")
_METRICS_RE = re.compile(_METRICS_WORD, re.I)
_ASKED_METRICS_RES = [
    # metrics shabd ke paas sawaal wala shabd: "kitne views", "paisa aaya"
    re.compile(r"(kitna|kitne|kitni|kya|kab|batao|bata|dikhao|aaya|aaye|"
               r"hue|hua|mile|कितना|कितने|क्या|बताओ|आया|आए|हुए)"
               r"[^.!?।]{0,30}?" + _METRICS_WORD, re.I),
    re.compile(_METRICS_WORD + r"[^.!?।]{0,30}?"
               r"(kitna|kitne|kitni|kya|kab|batao|bata|dikhao|aaya|aaye|"
               r"hue|hua|mile|कितना|कितने|क्या|बताओ|आया|आए|हुए)", re.I),
    # sirf "views?" / "paisa?" type chhota sawaal
    re.compile(_METRICS_WORD + r"\s*\?", re.I),
]
_DISCLAIMER_RE = re.compile(
    r"(confirm\s+nahi|कन्फर्म\s+नहीं|पता\s+नहीं|pata\s+nahi|"
    r"(check|pata)\s+karke\s+(batata|batati|bata\s+dunga|bata\s+dungi|"
    r"bata\s+doonga)|पता\s+करके\s+बताता|चेक\s+करके\s+बताता|"
    r"dikh\s+nahi\s+raha|नहीं\s+दिख\s+रहा)", re.I)
_CHECK_BATA_RE = re.compile(
    r"((check|pata)\s+karke\s+(batata|batati|bata\s+dunga|bata\s+dungi|"
    r"bata\s+doonga)|पता\s+करके\s+बताता|चेक\s+करके\s+बताता)", re.I)


def _metrics_asked(text):
    return any(rx.search(str(text or "")) for rx in _ASKED_METRICS_RES)


def clean_unasked_metrics(reply, asked_text=""):
    """Bina poochhe aayi views/paisa 'confirm nahi' line hatao.

    Visal ne khud views/paisa/orders poochha ho to jawab waise hi
    rehta hai. Na poochha ho to sirf disclaimer wali clause/line
    hat ti hai, baaki kaam ki baat bachi rehti hai."""
    text = str(reply or "").strip()
    if not text or _metrics_asked(asked_text):
        return text
    if not (_METRICS_RE.search(text) and _DISCLAIMER_RE.search(text)):
        return text
    out_sentences = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        if not (_METRICS_RE.search(sentence)
                and _DISCLAIMER_RE.search(sentence)):
            if sentence.strip():
                out_sentences.append(sentence.strip())
            continue
        kept = []
        for clause in re.split(r"\s*[,;—–]\s*", sentence):
            clause = clause.strip().rstrip(".!?।")
            if not clause:
                continue
            if _CHECK_BATA_RE.search(clause):
                continue
            if _METRICS_RE.search(clause) and re.search(
                    r"(confirm|check|pata|kitna|kitne|bana|dikha|"
                    r"कन्फर्म|पता|कितना|कितने|कितनी|बना|दिखा|आए|आया)", clause, re.I):
                continue
            if re.search(r"(confirm\s+nahi|कन्फर्म\s+नहीं)", clause, re.I):
                continue
            kept.append(clause)
        if kept:
            joined = ", ".join(kept).strip()
            joined = joined[0].upper() + joined[1:]
            if joined[-1] not in ".!?।":
                joined += "."
            out_sentences.append(joined)
    cleaned = " ".join(out_sentences).strip()
    if not cleaned:
        return ("Sir, main khud apne kaam par laga hoon, plan ready "
                "karke aapko dikhata hoon.")
    return cleaned


# --- Deflection rok: Adam/agent kaam Maki par na taale.
# Prompt me mana hai, phir bhi Gemini kabhi-kabhi "Maki boss sab sambhal
# legi" bol deta hai. Ye safety net aisi line ko khud-kaam wali line se
# badal deta hai, taaki Visal ko taalna nahi, plan mile.
_DEFLECT_RES = [
    # Maki ko/se/ke paas bol/bata/bhej/handoff kar deta hoon
    re.compile(r"\bmaki\b[^.!?,;।]{0,40}?\b(bol|bata|keh|bhej|handoff|forward)"
               r"\w*\s+(deta|deti|dunga|dungi|dete|doonga|doongi)\b", re.I),
    re.compile(r"(माकी|माकी\s*बॉस)[^।.!?,;]{0,40}?(बोल|बता|कह|भेज)\w*\s*"
               r"(देता|देती|दूंगा|दूँगा|दूंगी)\s*(हूँ|हूं)?"),
    # Maki (boss) ... sambhal/dekh/kar/bana legi, rahi hai, deti hai
    re.compile(r"\bmaki\b(\s+boss)?\b[^.!?,;।]{0,50}?\b"
               r"((sambhal|sambhaal|dekh|kar|bana|handle|manage|check|draft|"
               r"schedule|execution|script)\w*\s*"
               r"(legi|degi|karegi|rahi\s+(hai|hain)|deti\s+(hai|hain)|"
               r"karwa\w*\s+deti\s+(hai|hain)|kar\s+(degi|legi)|bana\s+degi)"
               r"|sambhalegi|sambhaalegi|dekhegi|karegi|banayegi)\b", re.I),
    re.compile(r"(माकी|माकी\s*बॉस)[^।.!?,;]{0,50}?"
               r"((संभाल|देख|कर|बना|हैंडल)\w*\s*"
               r"(लेगी|देगी|करेगी|रही\s+(है|हैं)|देती\s+(है|हैं))"
               r"|संभालेगी|देखेगी|करेगी|बनाएगी)"),
    # Ye Maki ka kaam hai / Maki ke hisse ka hai
    re.compile(r"\b(ye|yeh|iska|uska|is|us)\b[^.!?,;।]{0,30}?\bmaki\b\s+"
               r"(ka|ke|ki)\s+(kaam|hissa|zimmedari|responsibility)\b", re.I),
    re.compile(r"ये\s+माकी\s+(का|के|की)\s+(काम|हिस्सा|ज़िम्मेदारी)"),
    # Maki ko bhej do / Maki se karwa lo (order taalna)
    re.compile(r"\bmaki\b\s+(ko|se|ke\s+paas)\b[^.!?,;।]{0,30}?\b"
               r"(bhej|karwa|bol|bata|poochh|puchh)\w*\s+(do|lo|dijiye)\b", re.I),
]


def _is_deflection(clause):
    return any(rx.search(clause) for rx in _DEFLECT_RES)


def clean_deflection(reply, agent="general"):
    """'Maki sambhal legi' type taalna hatao, khud-kaam wali line lagao.

    Sirf taalna wali clause badalti hai; 'Maki meri boss hai' jaisi sach
    baat waise hi rehti hai. Poora jawab hi taalna ho to khud plan wala
    fallback jawab milta hai."""
    text = str(reply or "").strip()
    if not text:
        return text
    self_line = ("main khud ye kaam sambhalti hoon" if agent == "maki"
                 else "main khud ye kaam karke deta hoon")
    out_sentences = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        if not _is_deflection(sentence):
            out_sentences.append(sentence)
            continue
        clauses = re.split(r"\s*[,;—–]\s*", sentence)
        kept = []
        for clause in clauses:
            if _is_deflection(clause):
                kept.append(self_line)
            elif clause.strip():
                kept.append(clause.strip())
        # Lagatar do self_line ek kar do
        deduped = []
        for clause in kept:
            if clause == self_line and deduped and deduped[-1] == self_line:
                continue
            deduped.append(clause)
        joined = ", ".join(deduped).strip()
        if joined:
            joined = joined[0].upper() + joined[1:]
            if joined[-1] not in ".!?।":
                joined += "."
            out_sentences.append(joined)
    cleaned = " ".join(out_sentences).strip()
    # Jawab sirf taalna tha, kuch kaam ka nahi bacha -> khud plan do
    meaningful = re.sub(re.escape(self_line), "", cleaned, flags=re.I)
    meaningful = re.sub(r"[^A-Za-z\u0900-\u097F]", "", meaningful)
    if len(meaningful) < 12:
        return ("Sir, ye kaam main khud sambhalta hoon. Mera plan: pehle "
                "topic pakadta hoon, phir idea/script ready karke aapko "
                "dikha deta hoon. Upload, paisa ya login wala bada step "
                "aaye to hi aapse permission maangunga.")
    return cleaned


# --- Baat ke liye permission maangna rok.
# Visal ne bola: agents bina uski permission ke baat hi nahi karte, baar-
# baar permission lete hain, jabki usne bol diya hai permission ki
# zaroorat nahi, seedha baat karte raho. Prompt me PERMISSION_RULE hai;
# ye safety net Gemini phir bhi "Sir, kya main bolun? / approval do to
# aage badhun" bole to woh clause hata deta hai. Sirf upload/post, paisa
# ya login/account wali permission wali baat rehti hai, kyunki wahan
# permission asal me chahiye. Aam sawaal ("topic kya rakhein?") nahi
# hat ta — woh permission maangna nahi, baat-cheet hai.
_BIG_STEP_RE = re.compile(
    r"(upload|post|publish|paisa|paise|kharch|payment|pay\b|login|"
    r"account|password|otp|अपलोड|पोस्ट|पैसा|पैसे|खर्च|पेमेंट|लॉगिन|"
    r"अकाउंट)", re.I)
_PERMISSION_ASK_RES = [
    # permission/approval/ijazat do, dijiye, chahiye, mile to...
    re.compile(r"(permission|approval|ijazat|ijaazat|anumati|"
               r"परमिशन|अप्रूवल|इजाज़त|इजाजत|अनुमति)[^.!?,;।]{0,30}?"
               r"(do|dijiye|de do|chahiye|mile|mil jaye|mil jaaye|"
               r"maang|mang|दो|दीजिए|चाहिए|मिले|मिल जाए|मांग)", re.I),
    re.compile(r"(aapki|aap se|aapse|tumhari|आपकी|आपसे)[^.!?,;।]{0,25}?"
               r"(permission|approval|ijazat|परमिशन|इजाज़त|इजाजत)", re.I),
    # kya main/hum ... bolun/karun/shuru karun/banau/bataun?
    re.compile(r"(?:^|\s)(kya|क्या)\s+(main|hum|mein|मैं|हम)[^.!?।]{0,60}?"
               r"(bolun|bolu|karun|karu|shuru karun|banau|banaun|bataun|"
               r"batein karun|baat karun|aage badhun|discussion karun|"
               r"बोलूँ|बोलूं|करूँ|करूं|शुरू करूँ|बनाऊँ|बनाऊं|बताऊँ|बताऊं|"
               r"बात करूँ|आगे बढ़ूँ)", re.I),
    # aap bolo/kaho/hukm do to main...
    re.compile(r"(?:^|\s)(aap|tum|आप|तुम)\s+(bolo|kaho|hukm do|order do|"
               r"बोलो|कहो|हुक्म दो)\s+(to|तो)(?:\s|$)", re.I),
    # shuru karun kya / banau kya / aage badhun kya (aakhir me)
    re.compile(r"(shuru karun|shuru karu|banau|banaun|aage badhun|"
               r"bolun|bataun|शुरू करूँ|बनाऊँ|आगे बढ़ूँ|बोलूँ)\s+"
               r"(kya|क्या)\s*[?.!।]*\s*$", re.I),
    # bina permission ke main ... nahi kar sakta/bolunga
    re.compile(r"(bina|बिना)[^.!?,;।]{0,30}?"
               r"(permission|approval|ijazat|परमिशन|इजाज़त|इजाजत)"
               r"[^.!?।]{0,50}?(nahi|नहीं)", re.I),
    # may I / shall I / can I start/speak... (English me aa jaye to)
    re.compile(r"\b(may i|shall i|can i|should i)\b[^.!?]{0,50}?"
               r"(start|speak|talk|begin|continue|proceed|make|create)",
               re.I),
]
_PERMISSION_NEG_RE = re.compile(
    r"(permission|approval|ijazat|परमिशन|इजाज़त|इजाजत)[^.!?,;।]{0,30}?"
    r"(nahi|नहीं|zaroorat nahi|jarurat nahi|ज़रूरत नहीं|जरूरत नहीं)|"
    r"(nahi|नहीं)[^.!?,;।]{0,20}?"
    r"(permission|approval|ijazat|परमिशन|इजाज़त|इजाजत)", re.I)


def _is_permission_asking(clause):
    if _BIG_STEP_RE.search(clause):
        return False          # upload/paisa/login par permission sahi hai
    if _PERMISSION_NEG_RE.search(clause):
        return False          # "permission ki zaroorat nahi" sach baat hai
    return any(rx.search(clause) for rx in _PERMISSION_ASK_RES)


def clean_permission_asking(reply, agent="general"):
    """Baat/idea/script ke liye permission maangna hatao, seedha baat rakho.

    Sirf permission maangne wali clause hat ti hai, baaki kaam ki baat
    bachi rehti hai. Poora jawab hi permission maangna ho to seedha-baat
    wala fallback milta hai. Upload/paisa/login wali permission rehti
    hai."""
    text = str(reply or "").strip()
    if not text:
        return text
    out_sentences = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        if not _is_permission_asking(sentence):
            if sentence.strip():
                out_sentences.append(sentence.strip())
            continue
        kept = [c.strip() for c in re.split(r"\s*[,;—–]\s*", sentence)
                if c.strip() and not _is_permission_asking(c)
                and c.strip().strip(".!?।").lower() not in
                ("sir", "madam", "bhai", "सर", "मैडम")]
        if kept:
            joined = ", ".join(kept).strip()
            joined = joined[0].upper() + joined[1:]
            if joined[-1] not in ".!?।":
                joined += "."
            out_sentences.append(joined)
    cleaned = " ".join(out_sentences).strip()
    if not cleaned:
        who = "bolti" if agent == "maki" else "bolta"
        return (f"Sir, main seedha baat {who} hoon, permission ki "
                "zaroorat nahi hai. Mera plan ready hai, main khud "
                "aage badhta hoon — upload, paisa ya login wala bada "
                "step aaye to hi permission maangunga.")
    return cleaned


# --- Naya agent banane ka jhootha daava rok.
# Adam ek baar bola tha TrendScout bana diya/live kar diya, asal me koi
# agent bana hi nahi tha, tile bhi nahi aaya. Asal creation server karta
# hai (maybe_create_agent_from_message) aur woh jawab Gemini se nahi
# aata. Isliye Gemini/discussion ke jawab me "agent bana diya / live kar
# diya / team me jud gaya" aaye to woh jhooth hai — sach wali line se
# badal do. Naam asal bane hue agent ka ho to baat sach hai, rehti hai.
_FALSE_AGENT_CLAIM_RES = [
    re.compile(r"(agent|member|एजेंट|मेंबर|मेम्बर)[^.!?।]{0,60}?"
               r"(bana diya|bana liya|ban gaya|live kar diya|live ho gaya|"
               r"add kar diya|jod diya|team me (aa|jud) gaya|"
               r"setup (ho gaya|kar diya|complete)|"
               r"बना दिया|बन गया|लाइव कर दिया|जोड़ दिया|"
               r"टीम में (आ|जुड़) गया)", re.I),
    re.compile(r"(maine|main ne|humne|मैंने|हमने)[^.!?।]{0,70}?"
               r"(agent|member|एजेंट|मेंबर)[^.!?।]{0,40}?"
               r"(bana|add|jod|live|बना|जोड़|लाइव)", re.I),
    re.compile(r"(trendscout|trend scout)[^.!?।]{0,60}?"
               r"(live|ready|search|dhundh|kaam kar|लाइव|रेडी|ढूंढ)", re.I),
]


def clean_false_agent_claim(reply, agent_created=False):
    """Bina asal creation ke 'agent bana diya' wala daava hatao.

    agent_created sach ho (server ne asal me banaya ho) to daava sach
    hai. Jawab me asal bane hue agent ka naam ho to bhi rehta hai."""
    text = str(reply or "").strip()
    if not text or agent_created:
        return text
    honest = ("Sir, naya agent abhi asal me nahi bana hai — bolo "
              "'Adam, trend agent banao', main turant asal agent bana "
              "dunga aur uska tile team me jud jayega")
    out = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        named_real = any(name.lower() in sentence.lower()
                         for name in _created_agents)
        if not named_real and any(rx.search(sentence)
                                  for rx in _FALSE_AGENT_CLAIM_RES):
            out.append(honest + ".")
        elif sentence.strip():
            out.append(sentence.strip())
    cleaned = []
    for sentence in out:
        if cleaned and sentence == honest + "." and \
                cleaned[-1] == honest + ".":
            continue
        cleaned.append(sentence)
    return " ".join(cleaned).strip() or text


# --- Thumbnail cover ka jhootha daava rok.
# Asal cover server banata hai (make_room_thumbnail) aur woh jawab
# Gemini se nahi aata. Gemini jawab me "cover bana diya / screen par
# dikh raha hai" aaye aur screen par asal cover na ho to jhooth hai.
_FALSE_THUMB_CLAIM_RES = [
    re.compile(r"(thumbnail|cover|थंबनेल|कवर)[^.!?।]{0,60}?"
               r"(bana diya|bana liya|ban gaya|screen par (laga|dikha) "
               r"diya|screen par dikh raha|ready hai|"
               r"बना दिया|बन गया|स्क्रीन पर दिख रहा)", re.I),
    re.compile(r"(maine|main ne|मैंने)[^.!?।]{0,50}?"
               r"(thumbnail|cover|थंबनेल|कवर)[^.!?।]{0,30}?"
               r"(bana|बना)", re.I),
]


def clean_false_thumbnail_claim(reply, thumbnail_ready=False):
    """Bina asal cover ke 'cover bana diya' wala daava hatao.

    Screen par asal cover laga ho (room_thumbnail_meta) to daava sach
    hai, jawab waise hi rehta hai."""
    text = str(reply or "").strip()
    if not text or thumbnail_ready or room_thumbnail_meta():
        return text
    honest = ("Sir, cover abhi screen par nahi hai — bolo "
              "'Thumbnail, cover banao', main turant 3 cover options "
              "banakar screen par laga dunga")
    out = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        if any(rx.search(sentence) for rx in _FALSE_THUMB_CLAIM_RES):
            out.append(honest + ".")
        elif sentence.strip():
            out.append(sentence.strip())
    cleaned = []
    for sentence in out:
        if cleaned and sentence == honest + "." and \
                cleaned[-1] == honest + ".":
            continue
        cleaned.append(sentence)
    return " ".join(cleaned).strip() or text


def _gemini_text(system, message, max_tokens=800):
    """Ek Gemini call, seedha text jawab. Daily cap caller gin-ta hai."""
    payload = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": {"maxOutputTokens": max_tokens,
                             "temperature": 0.8},
    }
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{GEMINI_MODEL}:generateContent")
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": GEMINI_API_KEY}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode())
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def call_gemini(message, history, agent, custom_prompt="", extra_context="", memory=None):
    asked_text = message  # search results judne se pehle wala asal sawaal
    created = _created_agents.get(str(agent).removeprefix("custom:"))
    persona = personality_for(agent)
    base = (custom_prompt.strip()[:500] or (created or {}).get("role")
            or (persona or {}).get("base")
            or AGENTS.get(agent, AGENTS["general"]))
    system = base + (persona["style"]
                     + persona.get("emotion_rule", EMOTION_RULE)
                     if persona else "") \
        + TEAM_PLAYBOOK + MEETING_STYLE + PERMISSION_RULE \
        + SAFETY + VIDEO_SCREEN_RULE + THUMBNAIL_SCREEN_RULE \
        + AGENT_CREATE_RULE + memory_context(memory)
    if extra_context:
        message = (message + "\n\n[Internet search results (DuckDuckGo)]:\n"
                   + extra_context +
                   "\nInhi results par based jawab do aur source link do. "
                   "Agar jawab results me nahi hai to saaf bolo, jhoothi khabar mat banao.")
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
    reply = "".join(p.get("text", "") for p in parts).strip()
    return clean_permission_asking(clean_unasked_metrics(
        clean_deflection(clean_false_agent_claim(
            clean_false_thumbnail_claim(
                clean_false_video_claim(reply))), agent), asked_text),
        agent)


# --- Team Discussion: agents aapas me baat karein, Amit ki AI team reel jaisa.
# Ek topic par Adam -> Instagram -> YouTube -> Thumbnail -> Editor ek-ek karke
# pichhle agent ki baat par react karke bolta hai, credit par halki behes aur
# comedy ke saath. Gemini calls kam rakhne ke liye EK hi call me poori script
# aati hai; room har line us agent ki alag awaaz me bolta hai. Key na ho ya
# daily cap khatam ho to ready-made script chalti hai (koi call nahi).
# Jhoothe views/paisa numbers kabhi nahi — prompt me mana hai, fallback me bhi
# number nahi hai. Har line conversation me save hoti hai, Maki ko
# /api/agents-data me milti hai.
DISCUSSION_AGENTS = ["general", "instagram", "youtube", "thumbnail", "editor"]
_DISCUSSION_ALIASES = {
    "adam": "general", "general": "general",
    "instagram": "instagram", "insta": "instagram",
    "youtube": "youtube", "yt": "youtube",
    "thumbnail": "thumbnail", "thumb": "thumbnail",
    "editor": "editor", "editing": "editor",
}


def _fallback_discussion(topic):
    """Bina Gemini call wali discussion: har line pichhli par react karti hai."""
    topic = topic or "aaj ka kaam"
    lines = {
        "general": (f"Sir, aaj ka topic hai: {topic}. Maine plan ready kar "
                    "liya hai, ab team apna-apna hissa bole. Instagram, "
                    "tum shuru karo, hook tumhara department hai."),
        "instagram": ("Adam bhai, hook mera ready hai — pehle do second me "
                      "result dikhega, log rukenge. Par sach bolun, reel "
                      "chale to credit sirf hook ka nahi hota, thumbnail "
                      "bhi kaam karta hai."),
        "youtube": ("Instagram wale, tumne sahi bola, par Shorts par title "
                    "aur pehla frame hi aadha khel hai. Main title curiosity "
                    "wala rakhunga, aakhir me next-part hook bhi dunga."),
        "thumbnail": ("YouTube bhai, title tumhara, par click mere cover se "
                      "aata hai, ye mat bhoolna. Bada chehra, do-chaar bade "
                      "shabd, mobile par turant padha jaye — mere paas 3 cover "
                      "options ke bade shabd taiyaar hain."),
        "editor": ("Thumbnail bhai, cover tumhara chamkega, par video rokna "
                   "meri editing ka kaam hai. Beat par cut, slow-motion "
                   "payoff, loop ending — aur haan, original awaaz nahi "
                   "hataunga, wahi to hook hai. Sir, team ready hai, "
                   "hum seedha kaam shuru karte hain."),
    }
    return [{"agent": a, "label": AGENT_LABELS[a], "text": lines[a],
             "voice": AGENT_VOICES[a]} for a in DISCUSSION_AGENTS]


def parse_discussion_script(text, topic=""):
    """Gemini script ki 'Naam: line' wali lines ko agent-wise todho.
    Jo agent script me na aaye, uski jagah fallback line aati hai, taaki
    paanchon bole aur kram hamesha Adam se Editor tak rahe."""
    found = {}
    for raw in str(text or "").splitlines():
        m = re.match(r"\s*[-*•\d.)\s]*([A-Za-z]+)(?:\s+Agent)?\s*[:\-–]\s*(.+)",
                     raw.strip())
        if not m:
            continue
        agent = _DISCUSSION_ALIASES.get(m.group(1).lower())
        line = re.sub(r"\s+", " ", m.group(2)).strip().strip('"')
        if agent and line and agent not in found:
            found[agent] = clean_permission_asking(
                clean_unasked_metrics(clean_deflection(
                    clean_false_agent_claim(clean_false_thumbnail_claim(
                        clean_false_video_claim(line[:400]))), agent),
                    topic), agent)
    fallback = {d["agent"]: d["text"] for d in _fallback_discussion(topic)}
    return [{"agent": a, "label": AGENT_LABELS[a],
             "text": found.get(a) or fallback[a],
             "voice": AGENT_VOICES[a]} for a in DISCUSSION_AGENTS]


def team_discussion(topic=""):
    """Ek topic par team discussion script banao aur save karo.
    Sirf EK Gemini call lagti hai (daily cap 50 me se 1); key/cap na ho
    to fallback script, calls_used 0. Secret topic ho to None."""
    topic = re.sub(r"\s+", " ", str(topic or "")).strip()[:200] \
        or "aaj ki video ka plan"
    if _SECRET_RE.search(topic):
        return None
    script, calls_used, demo = None, 0, True
    if GEMINI_API_KEY and daily_count_ok():
        names = ", ".join(AGENT_LABELS[a] for a in DISCUSSION_AGENTS)
        system = (
            "Tum Visal ki AI team ki meeting ki script likh rahe ho. Team: "
            + names + ". Har agent ka kaam: Adam coordinator, Instagram "
            "reel hook/caption, YouTube Shorts title/hook, Thumbnail cover, "
            "Editor editing/loop. Natural boli-chaal wali Roman Hindi me "
            "likho, kitab wali bhasha nahi. Har agent pichhle agent ki baat "
            "par react karke bole — uska naam le, uski baat se agree ya "
            "halki behes kare, credit par mazedaar nok-jhok ho, ek doosre ko "
            "naam lekar bulaye, pyaari shikayat kare ('mujhe kabhi bulate hi "
            "nahi') aur pyaar se jawab de, jaise asli "
            "team meeting me hota hai. Visal ko kabhi-kabhi 'Sir' bolo. "
            "Har line 1-2 chhoti line ki ho, awaaz me suni jayegi. "
            "Views, paisa, orders ya kamai ka koi number mat banao, aur "
            "'confirm nahi hai, check karke batata hoon' wali line bhi "
            "mat likho — topic me views/paisa poochha hi nahi gaya ho to "
            "uski baat hi mat karo. Upload/post ho gaya "
            "mat bolo. Baat/discussion ke liye Visal se permission "
            "kabhi mat maango, seedha baat karo. 'Maki sambhal legi' jaisi "
            "taalna wali baat kabhi mat likho." + PERMISSION_RULE + SAFETY
            + VIDEO_SCREEN_RULE + THUMBNAIL_SCREEN_RULE
            + AGENT_CREATE_RULE
            + memory_context())
        prompt = (
            f"Topic: {topic}\n"
            "Isi kram me exactly 5 lines likho, har line is format me:\n"
            "Adam: ...\nInstagram: ...\nYouTube: ...\n"
            "Thumbnail: ...\nEditor: ...\n"
            "Har agli line pichhli line par react kare. Sirf ye 5 lines, "
            "aur kuch nahi.")
        _state["count"] += 1
        calls_used = 1
        try:
            script = parse_discussion_script(
                _gemini_text(system, prompt, max_tokens=700), topic)
            demo = False
        except Exception:
            script = None
    if script is None:
        script = _fallback_discussion(topic)
        demo = True
    # Har line save: topic + pichhle agent ki baat context me, taaki Maki ko
    # agents-data me poori discussion mile aur yaad rahe kisne kya bola.
    prev = None
    for line in script:
        context = f"[Team Discussion] Topic: {topic}"
        if prev:
            context += (f" | Pichhle {prev['label']} ne kaha: "
                        f"{prev['text'][:200]}")
        record_conversation(line["agent"], context, line["text"])
        prev = line
    return {"topic": topic, "script": script, "demo": demo,
            "calls_used": calls_used, "used_today": _state["count"],
            "daily_cap": DAILY_CAP,
            "conversation": list(_conversation[-50:]),
            "memory": list(_memory)}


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
<p><a href="/intro" style="color:#9fd8ff;font-weight:700">✨ Adam Galaxy Voice Intro / Calibration</a></p>
<p><a href="/room" style="color:#f5b301;font-weight:700">👥 Group Voice Room kholo (dost + Maki/agents)</a></p>
<p><a href="/personalities" style="color:#f472b6;font-weight:700">✨ Team Personalities dekho (Maki, Adam, Video Editor, Quality Checker, Trend Scout, Community Dost, Ayanokoji)</a></p>
<div style="background:#1c1c1c;border-radius:12px;padding:12px;margin:10px 0">
<b>👑 Maki</b> <small>(main boss)</small><br>
&nbsp;&nbsp;↳ <b>☁️ Adam (Cloud Agent)</b> <small>(Maki ke neeche, ye website)</small><br>
&nbsp;&nbsp;&nbsp;&nbsp;↳ <b>👥 Team:</b> <span id="teamlist">Story, Clipping, Freelance, Jobs Scout, Trading, Audience, Upload, Trend, Scene, Editing, Upload Manager</span>
</div>
<label>Agent chuno:
<select id="agent">
<option value="general">General Dost</option><option value="story">Story Agent</option>
<option value="clipping">Clipping Agent</option><option value="freelance">Freelance Agent</option><option value="jobs_scout">Jobs Scout Agent (freelance jobs dhundhe)</option>
<option value="trading">Trading Agent (paper)</option><option value="audience">Audience Agent</option>
<option value="upload">Upload Agent</option><option value="trend">Trend Agent</option>
<option value="scene">Scene Agent (script se scene)</option>
<option value="editor">Editing Agent (ffmpeg)</option>
<option value="upload_manager">Upload Manager Agent</option>
</select></label>
<details style="background:#1c1c1c;border-radius:12px;padding:12px;margin:10px 0">
<summary><b>➕ Naya Agent Banao</b> <small>(khud apni team badhao)</small></summary>
<input id="newname" placeholder="Agent ka naam (jaise Caption Agent)" style="width:100%">
<textarea id="newrole" rows="2" placeholder="Is agent ka kaam likho (jaise: Tum caption expert ho, har reel ke liye 3 viral caption do)"></textarea>
<button id="newagent" type="button">Agent Team me Jodo</button>
<p><small>Naya agent isi phone/browser me save rahega aur upar wali list + room me dikhega.</small></p>
</details>
<input id="pw" type="password" placeholder="App password (agar set hai)" style="width:100%;box-sizing:border-box">
<div id="chat"></div><br>
<textarea id="box" rows="3" placeholder="Yahan likho ya mic dabakar bolo... password/OTP kabhi mat bolna"></textarea><br><br>
<div class="row"><button id="send">Bhejo</button>
<button id="mic">🎤 Bolo</button></div><br>
<button id="talk">📞 Lagataar Bolo / Call Mode ON</button>
<p id="vstatus"><small>Voice ke liye Chrome me kholo aur mic ki permission do. Call Mode ek baar ON karo, phir baar-baar mic tap nahi karna. Sach baat: Chrome Android ka mic kabhi khud ruk jata hai, page khula rakho, khud phir shuru hoga. Agent bolte waqt mic band rehta hai.</small></p>
<hr><h3>📋 Aaj Ka Team Update (free)</h3>
<button id="dailybtn">Aaj Ka Update Lo</button>
<pre id="dout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<h3>🧠 Adam Memory</h3>
<p><small>Har baat khud save hoti hai — kis agent se kya kaha, sab memory me rehta hai, is phone me bhi. Har agent ki awaaz (pitch/speed) alag hai. Password/OTP/secret kabhi save nahi hoga.</small></p>
<input id="memtext" placeholder="Yaad rakhne wali baat likho" style="width:100%;box-sizing:border-box">
<button id="membtn">Memory Me Jodo</button>
<pre id="mout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<hr><h3>🔎 Adam Internet Search (free)</h3>
<input id="sq" placeholder="Kya search karna hai? (jaise YouTube Shorts trending India)" style="width:100%;box-sizing:border-box">
<button id="sbtn">Internet Par Search Karo</button>
<pre id="sout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<h3>🧠 Adam ke Sujhav (half-autonomous)</h3>
<p><small>Adam khud trend search karke sujhav rakhta hai. Upload/post bina tumhari approval nahi hoga.</small></p>
<div class="row"><button id="thinkbtn">Adam, Khud Socho</button>
<button id="inboxbtn">Sujhav Dekho</button></div>
<pre id="tout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<hr><h3>🎬 Script se Video Plan</h3>
<input id="vtitle" placeholder="Video title (khali chhodo to hook se banega)" style="width:100%;box-sizing:border-box">
<input id="vchannel" placeholder="Channel naam (jaise Kahani Fitness)" style="width:100%;box-sizing:border-box">
<textarea id="vscript" rows="5" placeholder="Script likho, har line ek scene. Jaise:&#10;Sabne suna success ki kahani&#10;Ladki chhod kar chali gayi&#10;Phir bhi bana tsunami"></textarea><br><br>
<button id="vplan">Scene + Editing + Upload Plan Banao</button><br><br>
<button id="vrender">ffmpeg se Video Banao (caption-card draft)</button>
<pre id="vout" style="white-space:pre-wrap;background:#1c1c1c;padding:12px;border-radius:12px"></pre>
<script>
const chat=document.getElementById('chat'),box=document.getElementById('box');
// --- Khud naye agents banao (localStorage) ---
let customAgents={};
try{customAgents=JSON.parse(localStorage.getItem('cloudAgents')||'{}');}catch(e){customAgents={};}
// Team Personalities: ye chaaro hamesha team me rahenge (restart ke baad bhi)
const PERSONALITY_DEFAULTS={
 'Quality Checker Agent':'Tum Quality Checker ho, sakht checker. Trending videos se compare karke kami pakdo aur pakka sudhaar batao. Catchphrase: Kami pakdi gayi!',
 'Trend Scout Agent':'Tum Trend Scout ho, tez scout. Internet search se aaj ka trend source ke saath lao aur channel ke liye idea do. Catchphrase: Trend mil gaya, Sir!',
 'Community Dost Agent':'Tum Community Dost ho, dostana dost. Comments ke jawab do aur best comment ko agle video ka idea banao. Catchphrase: Comment ka jawab ready, dost!',
 'Ayanokoji Agent':'Tum Kiyotaka Ayanokoji ho, team ke overseer, White Room trained — bachpan se sakht training, har subject me perfect, human psychology ki gehri samajh: logon ka behaviour, kamzori, dar, lalach, ahankar sab padh lete ho, har situation me sabse sahi chaal pehle se soch lete ho, emotion par poora control. Team aur audience ki psychology samajhna aur har video/plan ke peeche logon ke mann ki chaal pehle se dekhna tumhara kaam hai. Bilkul shaant, emotion chehre par nahi, har cheez observe karte ho, logon ko padh lete ho, strategy pehle se sochi hoti hai. Kam bolte ho, jo bolte ho wahi hota hai. Team ki har kamzori aur taakat jaante ho, Visal ke kaam ke liye sabse sahi plan banate ho. Team ke wafadar ho, Visal ke khilaf kabhi nahi. Upload/post, paisa aur login Visal ki permission ke bina kabhi nahi. Catchphrase: Sab dekh raha hoon.'};
Object.keys(PERSONALITY_DEFAULTS).forEach(n=>{if(!customAgents[n])customAgents[n]=PERSONALITY_DEFAULTS[n];});
function refreshCustomAgents(){
 const sel=document.getElementById('agent');
 [...sel.querySelectorAll('option[data-custom]')].forEach(o=>o.remove());
 Object.keys(customAgents).forEach(name=>{
  if(sel.querySelector('option[data-personality][value="custom:'+name+'"]'))return;
  const o=document.createElement('option');o.value='custom:'+name;
  o.textContent='⭐ '+name;o.dataset.custom='1';sel.appendChild(o);});
 const tl=document.getElementById('teamlist');
 if(tl&&Object.keys(customAgents).length)
  tl.textContent=tl.textContent.split(' ⭐')[0]+' ⭐ '+Object.keys(customAgents).join(', ');
}
function customPrompt(){
 const v=document.getElementById('agent').value;
 return v.startsWith('custom:')?(customAgents[v.slice(7)]||''):'';
}
refreshCustomAgents();
document.getElementById('newagent').onclick=()=>{
 const name=document.getElementById('newname').value.trim().slice(0,40);
 const role=document.getElementById('newrole').value.trim().slice(0,500);
 if(!name||!role){alert('Agent ka naam aur kaam dono likho.');return;}
 customAgents[name]=role;
 localStorage.setItem('cloudAgents',JSON.stringify(customAgents));
 refreshCustomAgents();
 document.getElementById('agent').value='custom:'+name;
 document.getElementById('newname').value='';document.getElementById('newrole').value='';
 alert('⭐ '+name+' team me jud gaya! Ab usse baat karo.');
};

let history=[];
// --- Adam memory: phone me save, har chat ke saath server ko jaati hai ---
let adamMemory=[];
try{adamMemory=JSON.parse(localStorage.getItem('adamMemory')||'[]');}catch(e){adamMemory=[];}
function saveMemory(m){if(Array.isArray(m)){adamMemory=m;localStorage.setItem('adamMemory',JSON.stringify(m));showMemory();}}
function showMemory(){const o=document.getElementById('mout');if(o)o.textContent=adamMemory.length?adamMemory.map((m,i)=>(i+1)+'. ['+m.kind+'] '+m.text).join('\\n'):'Abhi memory khaali hai.';}
showMemory();
// --- Har baat ki memory: phone me bhi save, har chat ke saath server ko jaati hai ---
let adamConversation=[];
try{adamConversation=JSON.parse(localStorage.getItem('adamConversation')||'[]');}catch(e){adamConversation=[];}
function saveConversation(c){if(Array.isArray(c)){adamConversation=c;localStorage.setItem('adamConversation',JSON.stringify(c));}}
// --- Adam ke khud banaye agents: server se aakar tile+voice ke saath judte hain ---
let cloudAgentMeta={};
try{cloudAgentMeta=JSON.parse(localStorage.getItem('cloudAgentMeta')||'{}');}catch(e){cloudAgentMeta={};}
function applyCreatedAgents(list){
 if(!Array.isArray(list)||!list.length)return null;
 let last=null;
 list.forEach(a=>{if(a&&a.name&&a.role){customAgents[a.name]=a.role;
  cloudAgentMeta[a.name]={emoji:a.emoji||'⭐',voice:a.voice||null};last=a;}});
 localStorage.setItem('cloudAgents',JSON.stringify(customAgents));
 localStorage.setItem('cloudAgentMeta',JSON.stringify(cloudAgentMeta));
 refreshCustomAgents();
 return last;
}

fetch('/health').then(r=>r.json()).then(d=>{
 document.getElementById('mode').textContent=d.demo?'DEMO mode: abhi Gemini key nahi lagi, asli AI jawab nahi aayega.':'Gemini live hai.';
});
function add(text,cls){const d=document.createElement('div');d.className='msg '+cls;d.textContent=text;chat.appendChild(d);chat.scrollTop=chat.scrollHeight;}
add('Namaste Visal! Main Adam hoon, tumhara cloud agent. Internet search bhi kar sakta hoon. Kya kaam hai?','ai');
// --- Voice Talk: browser speech recognition (Hindi) + TTS (Hindi) ---
const vstatus=document.getElementById('vstatus'),micBtn=document.getElementById('mic'),
 talkBtn=document.getElementById('talk');
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
let talkMode=false,rec=null,listening=false,speaking=false;
// Lagataar mic: interim+final jodo, 3s chuppi par poori baat bhejo,
// recognition ruk jaye to buffer rakhe khud restart karo.
let heardFinal='',heardInterim='',silenceTimer=null,restartTimer=null;
let wantListen=false,sendingVoice=false,lastSpoken='',lastSpokenAt=0,recFails=0;
const SILENCE_MS=3000;
function normText(t){return String(t||'').toLowerCase().replace(/[^a-z0-9\\u0900-\\u097f ]/g,' ').replace(/\\s+/g,' ').trim();}
function isEcho(text){const t=normText(text),sp=normText(lastSpoken);
 return t.length>8&&sp&&Date.now()-lastSpokenAt<20000&&(sp.includes(t)||t.includes(sp.slice(0,60)));}
function heardText(){return (heardFinal+' '+heardInterim).replace(/\\s+/g,' ').trim();}
function resetMicUI(){listening=false;micBtn.classList.remove('listening');micBtn.textContent='🎤 Bolo';}
function pauseListen(){wantListen=false;clearTimeout(silenceTimer);clearTimeout(restartTimer);
 if(rec&&listening){try{rec.abort();}catch(e){}}resetMicUI();}
function scheduleRestart(ms){clearTimeout(restartTimer);
 restartTimer=setTimeout(()=>{if((talkMode||wantListen)&&!speaking&&!sendingVoice)startListen();},ms||500);}
function armSilence(){clearTimeout(silenceTimer);silenceTimer=setTimeout(flushUtterance,SILENCE_MS);}
function flushUtterance(){const text=heardText();heardFinal='';heardInterim='';clearTimeout(silenceTimer);
 if(!text||text.length<3||isEcho(text)){if(talkMode||wantListen)scheduleRestart(400);return;}
 sendingVoice=true;pauseListen();box.value='';
 Promise.resolve(sendMessage(text,true)).finally(()=>{sendingVoice=false;if(talkMode)scheduleRestart(700);});}
function setStatus(t){vstatus.textContent=t;}
// --- Har agent ki alag awaaz: pitch + speed (+ alag system voice agar mile) ---
const AGENT_VOICES={maki:{pitch:1.20,rate:1.00,voice_index:1},general:{pitch:0.80,rate:0.95,voice_index:0},instagram:{pitch:1.38,rate:1.09,voice_index:2},youtube:{pitch:1.04,rate:1.13,voice_index:3},thumbnail:{pitch:1.52,rate:1.04,voice_index:4},story:{pitch:0.94,rate:0.88,voice_index:5},clipping:{pitch:1.16,rate:1.19,voice_index:6},freelance:{pitch:0.90,rate:1.01,voice_index:7},trading:{pitch:0.72,rate:0.91,voice_index:8},audience:{pitch:1.21,rate:1.02,voice_index:9},upload:{pitch:1.00,rate:0.85,voice_index:10},trend:{pitch:1.05,rate:1.08,voice_index:11},scene:{pitch:0.78,rate:0.82,voice_index:12},editor:{pitch:1.12,rate:1.15,voice_index:13},upload_manager:{pitch:0.86,rate:0.90,voice_index:14},jobs_scout:{pitch:1.31,rate:0.99,voice_index:15}};
// Team Personalities ki pakki awaaz: Maki ladki ki sweet awaaz, baaki
// paancho ladke ki — Quality Checker sabse gehra/sakht, Ayanokoji flat shaant. Device par sahi
// gender wali Hindi/Indian voice mile to wahi, warna pitch se farak pakka.
const PERSONALITY_VOICES={
 maki:{gender:'female',pitch:1.20,rate:1.00,voice_index:0},
 general:{gender:'male',pitch:0.80,rate:0.95,voice_index:0},
 editor:{gender:'male',pitch:1.12,rate:1.15,voice_index:4},
 'custom:Quality Checker Agent':{gender:'male',pitch:0.50,rate:0.90,voice_index:1},
 'custom:Trend Scout Agent':{gender:'male',pitch:1.05,rate:1.08,voice_index:2},
 trend:{gender:'male',pitch:1.05,rate:1.08,voice_index:2},
 'custom:Community Dost Agent':{gender:'male',pitch:0.90,rate:1.00,voice_index:3},
 'custom:Ayanokoji Agent':{gender:'male',pitch:0.78,rate:0.92,voice_index:5}};
const FEMALE_VOICE=/female|woman|zira|aria|jenny|michelle|sara|priya|heera|kalpana|swara|neha|ananya|kavita|veena|lekha|sangeeta|google हिन्दी|google hindi/i;
const MALE_VOICE=/\bmale\b|\bman\b|david|daniel|rishi|hemant|ravi|arjun|kabir|madhur|prabhat|james|christopher|eric|guy|ryan|george|thomas/i;
function voiceProfile(agent){
 if(PERSONALITY_VOICES[agent])return PERSONALITY_VOICES[agent];
 if(AGENT_VOICES[agent])return AGENT_VOICES[agent];
 const meta=cloudAgentMeta[String(agent||'').replace('custom:','')];
 if(meta&&meta.voice)return meta.voice;
 let h=0;for(const c of String(agent||'agent'))h=(h*31+c.charCodeAt(0))%997;
 return {pitch:0.7+(h%90)/100,rate:0.85+(h%40)/100,voice_index:h};
}
function hindiVoices(){
 const vs=speechSynthesis.getVoices();
 const hi=vs.filter(v=>(v.lang&&v.lang.toLowerCase().startsWith('hi'))||/hindi/i.test(v.name));
 return hi.length?hi:vs.filter(v=>v.lang&&v.lang.toLowerCase().endsWith('-in'));
}
function genderVoice(gender,idx){
 // Pehle Hindi, phir Indian English, phir koi bhi — har tier me sahi
 // gender (ladki/ladka) wali voice pehle; na mile to agla tier, aakhir
 // me Hindi voice hi (pitch farak karega).
 const vs=speechSynthesis.getVoices();if(!vs.length)return null;
 const want=gender==='female'?FEMALE_VOICE:MALE_VOICE;
 const notWant=gender==='female'?MALE_VOICE:FEMALE_VOICE;
 const tiers=[
  vs.filter(v=>(v.lang&&v.lang.toLowerCase().startsWith('hi'))||/hindi/i.test(v.name)),
  vs.filter(v=>v.lang&&v.lang.toLowerCase().endsWith('-in')),
  vs];
 for(const tier of tiers){
  const hit=tier.filter(v=>want.test(v.name)&&!notWant.test(v.name));
  if(hit.length)return hit[(idx||0)%hit.length];}
 const hi=hindiVoices();
 return hi.length?hi[(idx||0)%hi.length]:vs[0];
}
function hindiVoice(agent){
 const vp=voiceProfile(agent);
 if(vp.gender)return genderVoice(vp.gender,vp.voice_index);
 const vs=hindiVoices();if(!vs.length)return null;
 return vs[vp.voice_index%vs.length];
}
if('speechSynthesis' in window)speechSynthesis.onvoiceschanged=()=>{};
function speak(text,done,agent){
 agent=agent||document.getElementById('agent').value;
 pauseListen();lastSpoken=text;lastSpokenAt=Date.now();
 if(!('speechSynthesis' in window)){speaking=false;if(done)done();if(talkMode)scheduleRestart(700);return;}
 const clean=text.replace(/[*#_`>]/g,'').slice(0,600);
 const u=new SpeechSynthesisUtterance(clean);
 const vp=voiceProfile(agent);
 u.lang='hi-IN'; const v=hindiVoice(agent); if(v)u.voice=v;
 u.pitch=vp.pitch; u.rate=vp.rate;
 speaking=true; setStatus('🔊 Agent bol raha hai...');
 const finishSpeak=()=>{speaking=false;lastSpokenAt=Date.now();
  if(talkMode){setStatus('📞 Call Mode ON — sun raha hoon, bolo');scheduleRestart(700);}
  else setStatus('Voice band hai. Bolo dabao ya Call Mode ON karo.');
  if(done)done();};
 u.onend=u.onerror=finishSpeak;
 setTimeout(()=>{if(speaking)finishSpeak();},Math.min(30000,4000+clean.length*110));
 speechSynthesis.speak(u);
}
function startListen(){
 if(!SR){setStatus('Is browser me voice nahi chalegi. Chrome me kholo.');talkMode=false;syncTalkBtn();return;}
 if(listening||speaking||sendingVoice)return;
 wantListen=true;
 rec=new SR();rec.lang='hi-IN';rec.interimResults=true;rec.continuous=true;rec.maxAlternatives=1;
 rec.onresult=e=>{recFails=0;
  for(let i=e.resultIndex;i<e.results.length;i++){const res=e.results[i];
   if(res.isFinal){heardFinal+=' '+res[0].transcript;heardInterim='';}
   else heardInterim=res[0].transcript;}
  box.value=heardText();if(heardText())armSilence();};
 rec.onerror=e=>{resetMicUI();
  if(e.error==='not-allowed'||e.error==='service-not-allowed'){talkMode=false;wantListen=false;syncTalkBtn();
   setStatus('Mic ki permission nahi mili. Browser setting me mic allow karo.');return;}
  if((talkMode||wantListen)&&!speaking&&!sendingVoice){recFails++;scheduleRestart(Math.min(3000,500*recFails));}};
 rec.onend=()=>{resetMicUI();
  if((talkMode||wantListen)&&!speaking&&!sendingVoice)scheduleRestart(400);};
 listening=true;micBtn.classList.add('listening');micBtn.textContent='⏹️ Ruko (bhej do)';
 setStatus(talkMode?'📞 Call Mode ON — sun raha hoon, aaram se poori baat bolo...':'🎤 Sun raha hoon, aaram se poori baat bolo...');
 try{rec.start();}catch(e){resetMicUI();scheduleRestart(600);}
}
function stopListen(){wantListen=false;clearTimeout(restartTimer);
 if(heardText()){flushUtterance();return;}pauseListen();}
function syncTalkBtn(){talkBtn.classList.toggle('on',talkMode);
 talkBtn.textContent=talkMode?'⏹️ Call Mode OFF (band karo)':'📞 Lagataar Bolo / Call Mode ON';}
micBtn.onclick=()=>{if(listening||heardText())stopListen();else{talkMode=false;syncTalkBtn();startListen();}};
talkBtn.onclick=()=>{talkMode=!talkMode;syncTalkBtn();
 if(talkMode){setStatus('📞 Call Mode ON — bolo, jawab ke baad mic khud sunne lagega.');startListen();}
 else{wantListen=false;heardFinal='';heardInterim='';pauseListen();
  if('speechSynthesis' in window)speechSynthesis.cancel();speaking=false;setStatus('📞 Call Mode band ho gaya.');}};
async function sendMessage(message,fromVoice){
 let agent=document.getElementById('agent').value;
 add(message,'me');
 setStatus('Soch raha hoon...');
 let reply;let d={};
 try{
  const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({message,history,memory:adamMemory,conversation:adamConversation,custom_agents:Object.keys(customAgents).map(n=>({name:n,role:customAgents[n],emoji:(cloudAgentMeta[n]||{}).emoji,voice:(cloudAgentMeta[n]||{}).voice})),agent:agent,route_by_name:true,agent_prompt:customPrompt(),
    password:document.getElementById('pw').value})});
  d=await r.json();
  reply=d.reply||d.error||'Kuch gadbad hui.';saveMemory(d.memory);saveConversation(d.conversation);
  const made=applyCreatedAgents(d.custom_agents);
  if(d.created_agent){document.getElementById('agent').value='custom:'+d.created_agent.name;
   setStatus('⭐ Naya agent jud gaya: '+d.created_agent.name+' — ab usse baat karo.');}
 }catch(e){reply='Server se jawab nahi aaya. Net check karo.';}
 add(reply,'ai');
 history.push({role:'user',text:message},{role:'model',text:reply});
 history=history.slice(-12);
 if(d.routed_agent&&d.routed_agent!==agent){agent=d.routed_agent;
  const sel=document.getElementById('agent');
  if(sel.querySelector('option[value="'+agent+'"]'))sel.value=agent;
  setStatus('🎯 Naam suna — '+(d.agent_label||agent)+' pehle jawab dega.');}
 if(agent==='maki'&&(fromVoice||talkMode))setStatus('🌸 Sawaal Maki ko gaya, jawab room me aayega.');
 else if(fromVoice||talkMode)speak(reply,null,agent);
 else setStatus('Jawab aa gaya.');
}
document.getElementById('send').onclick=()=>{
 const message=box.value.trim(); if(!message)return;
 box.value=''; sendMessage(message,false);
};
async function postJson(path,extra){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify(Object.assign({password:document.getElementById('pw').value},extra||{}))});
 return r.json();
}
function showResults(out,results){
 out.textContent=results&&results.length?results.map((r,i)=>(i+1)+'. '+r.title+'\\n'+r.snippet+'\\n'+r.url).join('\\n\\n'):'Kuch nahi mila. Doosre shabd try karo.';
}
document.getElementById('sbtn').onclick=async()=>{
 const out=document.getElementById('sout');out.textContent='Search ho raha hai...';
 const d=await postJson('/api/search',{query:document.getElementById('sq').value});
 if(d.error)out.textContent=d.error;else showResults(out,d.results);
};
document.getElementById('thinkbtn').onclick=async()=>{
 const out=document.getElementById('tout');out.textContent='Adam soch raha hai (internet search + sujhav)...';
 const d=await postJson('/api/think',{});
 out.textContent=d.error?d.error:('🧠 '+d.item.topic+'\\n'+d.item.suggestion+'\\n\\n'+d.item.status);
};
document.getElementById('inboxbtn').onclick=async()=>{
 const out=document.getElementById('tout');out.textContent='Sujhav la raha hoon...';
 const d=await postJson('/api/inbox',{});
 out.textContent=d.error?d.error:(d.items.length?d.items.map(it=>'['+it.time+'] '+it.topic+'\\n'+it.suggestion).join('\\n\\n---\\n\\n'):'Abhi koi sujhav nahi hai. "Adam, Khud Socho" dabao.');
};
document.getElementById('dailybtn').onclick=async()=>{
 const out=document.getElementById('dout');out.textContent='Update ban raha hai...';
 const d=await postJson('/api/daily-update',{memory:adamMemory});
 out.textContent=d.error?d.error:d.text;
};
document.getElementById('membtn').onclick=async()=>{
 const text=document.getElementById('memtext').value.trim();if(!text)return;
 const d=await postJson('/api/memory',{memory:adamMemory,text:text});
 if(d.error)alert(d.error);else{document.getElementById('memtext').value='';}
 saveMemory(d.memory);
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
 out.textContent='Draft video download ho gaya aur room ki screen par bhi lag gaya hai. Ye caption-card draft hai, asli clip lagne par final banega.';
};
</script></main></body></html>"""


ROOM_PAGE = """<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Team Update Meeting — Visal ki Team</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;color:#f4f1ff;background:radial-gradient(900px 500px at 15% -5%,#6d28d955,transparent 60%),radial-gradient(800px 480px at 95% 0%,#0891b255,transparent 55%),linear-gradient(160deg,#0b0620 0%,#171038 45%,#062a3a 100%);background-attachment:fixed;min-height:100vh}
main{max-width:1180px;margin:auto;padding:16px 14px 28px}
input,select{padding:11px;border-radius:12px;margin:5px 0;box-sizing:border-box;background:#1e1745;color:#f4f1ff;border:1px solid #7c6cf055}
button{padding:13px;border:0;border-radius:14px;color:#fff;font-size:16px;font-weight:800;cursor:pointer;background:linear-gradient(90deg,#7c3aed,#db2777);box-shadow:0 6px 18px #7c3aed55}button:active{transform:scale(.98)}
#jitsi{height:52vh;background:#150f33;border:1px solid #7c6cf055;border-radius:18px;overflow:hidden;margin:10px 0}
#jitsi iframe{width:100%;height:100%;border:0}
.row{display:flex;gap:10px;flex-wrap:wrap}.row>*{flex:1;min-width:150px}
#mic{background:#2e9e5b;color:#fff}#mic.listening{background:#d43a2f}
#talk{background:#2456a6;color:#fff}#talk.on{background:#d43a2f}
#log{height:26vh;overflow:auto;background:#150f33cc;border:1px solid #7c6cf044;border-radius:18px;padding:12px;backdrop-filter:blur(6px)}
.msg{margin:8px 0;padding:9px;border-radius:10px;white-space:pre-wrap}
.me{background:linear-gradient(90deg,#2563eb,#0891b2);text-align:right}.ai{background:#241a52;border:1px solid #7c6cf033}
small{color:#c4b5fd}#status{color:#6ee7b7;min-height:20px;font-weight:700}
textarea{width:100%;box-sizing:border-box;padding:11px;border-radius:14px;font-size:16px;background:#1e1745;color:#f4f1ff;border:1px solid #7c6cf055}
/* --- Galaxy Studio Meeting theme (nayi theme, purana Zoom look gaya) --- */
.meeting-bar{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;background:linear-gradient(90deg,#4c1d95cc,#831843cc,#164e63cc);border:1px solid #a78bfa66;border-radius:20px;padding:14px 18px;box-shadow:0 12px 32px #0008}.meeting-bar h2{font-size:26px;letter-spacing:.3px}
.live-dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#2e9e5b;box-shadow:0 0 8px #2e9e5b}
#grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:12px;margin:14px 0}
.tile{position:relative;background:linear-gradient(165deg,#2a1b5ecc,#150f33e6);border:2px solid #7c6cf055;border-radius:22px;padding:16px 10px 12px;text-align:center;cursor:pointer;min-height:208px;box-sizing:border-box;backdrop-filter:blur(6px);box-shadow:0 10px 24px #0007;transition:border-color .2s,transform .2s,box-shadow .2s}
.tile:hover{border-color:#22d3ee;transform:translateY(-2px)}
.tile.selected{border-color:#f472b6;box-shadow:0 0 0 3px #f472b655,0 12px 28px #0009}
.tile.speaking{border-color:#2e9e5b;box-shadow:0 0 0 3px rgba(46,158,91,.35),0 0 26px rgba(46,158,91,.55);transform:translateY(-2px)}
.tile.listening{border-color:#d43a2f;box-shadow:0 0 0 3px rgba(212,58,47,.35)}
.tile.thinking{border-color:#2456a6;box-shadow:0 0 18px rgba(36,86,166,.55)}
.tile.boss{background:linear-gradient(150deg,#713f12cc,#831843cc,#1e3a8acc);border-color:#f5b30188;grid-column:span 2}
@media(max-width:560px){#grid{grid-template-columns:repeat(auto-fit,minmax(138px,1fr));gap:9px}.tile.boss{grid-column:span 2}.tile{min-height:196px;padding:13px 7px 10px}.face{width:96px;height:96px}.boss .face{width:112px;height:112px}}
/* --- Har agent ka bada, alag face (rang + baal + badge alag) --- */
.avatar{width:112px;height:112px;margin:0 auto 8px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:52px;background:#333;border:3px solid #555}
.boss .avatar{width:128px;height:128px;background:#f5b301;border-color:#ffe08a}
.face{position:relative;width:112px;height:112px;margin:0 auto 8px;border-radius:50%;background:radial-gradient(circle at 38% 30%,#fff3 0 18%,transparent 42%),var(--skin,#f2c79b);border:4px solid var(--accent,#f5b301);box-shadow:inset 0 -14px 24px #0002,0 8px 20px #0007;overflow:visible;transition:transform .2s,box-shadow .2s,filter .2s}
.boss .face{width:128px;height:128px}
.face .hair{position:absolute;left:4%;right:4%;top:-3%;height:38%;background:var(--hair,#2b2118);border-radius:999px 999px 38% 38%;z-index:2}
.face.hair-long .hair{left:-4%;right:-4%;height:78%;border-radius:999px 999px 46% 46%;clip-path:polygon(0 0,100% 0,100% 100%,82% 72%,82% 30%,18% 30%,18% 72%,0 100%)}
.face.hair-spiky .hair{clip-path:polygon(0 72%,8% 18%,22% 52%,34% 4%,48% 45%,62% 0,74% 48%,88% 12%,100% 72%,82% 88%,18% 88%)}
.face.hair-cap .hair{height:34%;border-radius:999px 999px 18% 18%}
.face.hair-cap .hair::after{content:"";position:absolute;left:-9%;right:-9%;bottom:-8px;height:13px;background:var(--accent,#f5b301);border-radius:999px}
.face.hair-bun .hair{height:32%}.face.hair-bun .hair::before{content:"";position:absolute;left:50%;top:-24px;width:38px;height:38px;transform:translateX(-50%);background:var(--hair,#2b2118);border-radius:50%}
.face.hair-curly .hair{height:42%;background:radial-gradient(circle at 14% 62%,var(--hair) 0 17%,transparent 18%),radial-gradient(circle at 34% 38%,var(--hair) 0 20%,transparent 21%),radial-gradient(circle at 56% 32%,var(--hair) 0 21%,transparent 22%),radial-gradient(circle at 78% 42%,var(--hair) 0 19%,transparent 20%),radial-gradient(circle at 92% 66%,var(--hair) 0 15%,transparent 16%)}
.face.hair-side .hair{transform:rotate(-5deg);border-radius:999px 999px 62% 24%}
.face.hair-mohawk .hair{left:34%;right:34%;height:48%;border-radius:999px 999px 24% 24%}
.face .brow{position:absolute;top:40%;width:19%;height:5px;background:#2b2118;border-radius:999px;z-index:4;transition:transform .18s,top .18s}
.face .brow.left{left:23%}.face .brow.right{right:23%}
.face .eye{position:absolute;top:47%;width:11%;height:14%;background:#211812;border-radius:50%;z-index:4;transition:transform .18s,height .18s}
.face .eye::after{content:"";position:absolute;left:22%;top:16%;width:34%;height:34%;background:#fff;border-radius:50%}
.face .eye.left{left:27%}.face .eye.right{right:27%}
.face .nose{position:absolute;left:50%;top:58%;width:8%;height:13%;border-right:3px solid #0003;border-bottom:3px solid #0002;border-radius:50%;transform:translateX(-35%);z-index:3}
.face .cheek{position:absolute;top:63%;width:18%;height:11%;background:#ff7b7b88;border-radius:50%;opacity:0;transition:opacity .2s;z-index:3}
.face .cheek.left{left:13%}.face .cheek.right{right:13%}
.face .mouth{position:absolute;left:50%;top:70%;width:34%;height:17%;transform:translateX(-50%);border-bottom:6px solid #7c2d2d;border-radius:50%;z-index:4;transition:all .18s}
.face .badge{position:absolute;right:-8px;bottom:-4px;width:40px;height:40px;display:grid;place-items:center;font-size:24px;background:#241a52;border:3px solid var(--accent,#f5b301);border-radius:50%;z-index:6}
.face .reaction-ico{position:absolute;left:-10px;top:-10px;width:42px;height:42px;display:grid;place-items:center;font-size:27px;background:#fff;border:3px solid var(--accent,#f5b301);border-radius:50%;z-index:7;opacity:0;transform:scale(.5) rotate(-14deg);transition:opacity .18s,transform .18s}
.tile[data-reaction]:not([data-reaction="normal"]) .reaction-ico{opacity:1;transform:scale(1) rotate(-6deg)}
/* Bolte time: face chamke, sir hile, munh khule-band ho */
.tile.speaking .face{transform:scale(1.06);box-shadow:0 0 0 5px #2e9e5b66,0 0 34px #2e9e5baa;animation:headbob .42s ease-in-out infinite alternate}
.tile.speaking .mouth{height:22%;background:#7c2d2d;border:3px solid #5c1f1f;border-radius:12px 12px 999px 999px;animation:talk .17s ease-in-out infinite alternate;transform-origin:center top}
.tile.thinking .face{filter:saturate(.85);transform:rotate(-2deg)}
.tile.thinking .brow.left{transform:rotate(-12deg)}.tile.thinking .brow.right{transform:rotate(12deg)}
.tile.thinking .mouth{width:15%;height:12%;border:4px solid #7c2d2d;border-radius:50%}
.tile.listening .face{box-shadow:0 0 0 5px #d43a2f55,0 0 28px #d43a2f88;transform:scale(1.04)}
@keyframes talk{from{transform:translateX(-50%) scaleY(.35)}to{transform:translateX(-50%) scaleY(1.15)}}
@keyframes headbob{from{rotate:-1.4deg}to{rotate:1.4deg}}
/* Reactions: baat ke hisab se face badalta hai */
.tile[data-reaction="gussa"] .face{filter:saturate(1.35) hue-rotate(-12deg);box-shadow:0 0 0 5px #d43a2f66,0 0 30px #d43a2faa;animation:angryshake .16s ease-in-out 5 alternate}
.tile[data-reaction="gussa"] .brow.left{transform:rotate(24deg);top:43%}
.tile[data-reaction="gussa"] .brow.right{transform:rotate(-24deg);top:43%}
.tile[data-reaction="gussa"] .eye{height:8%;transform:scaleY(.65)}
.tile[data-reaction="gussa"] .mouth{top:78%;height:15%;border-bottom:0;border-top:6px solid #7c2d2d}
.tile[data-reaction="hasna"] .face{transform:rotate(-3deg) scale(1.05);animation:laughbounce .28s ease-in-out infinite alternate}
.tile[data-reaction="hasna"] .brow{top:36%}
.tile[data-reaction="hasna"] .eye{height:6%;border-radius:999px;transform:scaleY(.45)}
.tile[data-reaction="hasna"] .cheek{opacity:1}
.tile[data-reaction="hasna"] .mouth{width:46%;height:27%;top:66%;background:#7c2d2d;border:3px solid #5c1f1f;border-radius:8px 8px 999px 999px}
.tile[data-reaction="hairan"] .face{transform:scale(1.07)}
.tile[data-reaction="hairan"] .brow{top:34%}
.tile[data-reaction="hairan"] .eye{width:14%;height:18%;transform:scale(1.18)}
.tile[data-reaction="hairan"] .mouth{width:18%;height:20%;top:69%;background:#7c2d2d;border:3px solid #5c1f1f;border-radius:50%}
.tile[data-reaction="khush"] .face{transform:scale(1.05);box-shadow:0 0 0 5px #f5b30155,0 0 30px #f5b30199}
.tile[data-reaction="khush"] .eye{height:8%;transform:scaleY(.6)}
.tile[data-reaction="khush"] .cheek{opacity:1}
.tile[data-reaction="khush"] .mouth{width:46%;height:23%;top:67%;border-bottom-width:8px}
.tile[data-reaction="dukhi"] .face{filter:saturate(.65) brightness(.92);transform:rotate(2deg)}
.tile[data-reaction="dukhi"] .brow.left{transform:rotate(-22deg)}.tile[data-reaction="dukhi"] .brow.right{transform:rotate(22deg)}
.tile[data-reaction="dukhi"] .eye{height:9%;transform:scaleY(.7)}
.tile[data-reaction="dukhi"] .mouth{top:79%;border-bottom:0;border-top:6px solid #7c2d2d}
.tile[data-reaction="pyaar"] .face{box-shadow:0 0 0 5px #ff5c9355,0 0 30px #ff5c9399;transform:scale(1.05)}
.tile[data-reaction="pyaar"] .eye{height:8%;transform:scaleY(.6)}
.tile[data-reaction="pyaar"] .cheek{opacity:1}
.tile[data-reaction="pyaar"] .mouth{width:44%;height:23%;top:67%;border-bottom-width:8px}
.tile[data-reaction="soch"] .face{transform:rotate(-3deg)}
.tile[data-reaction="soch"] .brow.left{transform:rotate(-14deg)}.tile[data-reaction="soch"] .brow.right{transform:rotate(8deg)}
.tile[data-reaction="soch"] .mouth{width:18%;height:10%;left:57%;border-bottom:5px solid #7c2d2d;border-radius:999px}
.tile[data-reaction="dar"] .face{filter:brightness(1.12) saturate(.7);animation:angryshake .12s ease-in-out 7 alternate}
.tile[data-reaction="dar"] .brow{top:35%}.tile[data-reaction="dar"] .eye{width:14%;height:18%;transform:scale(1.15)}
.tile[data-reaction="dar"] .mouth{width:24%;height:15%;top:72%;background:#7c2d2d;border:3px solid #5c1f1f;border-radius:999px}
.tile[data-reaction="thaka"] .face{filter:saturate(.7);transform:rotate(2deg)}
.tile[data-reaction="thaka"] .brow{top:44%}.tile[data-reaction="thaka"] .eye{height:5%;transform:scaleY(.4)}
.tile[data-reaction="thaka"] .mouth{width:20%;height:19%;top:70%;background:#7c2d2d;border:3px solid #5c1f1f;border-radius:50%}
.tile[data-reaction="sharm"] .face{transform:rotate(-2deg) scale(1.03)}
.tile[data-reaction="sharm"] .eye{height:7%;transform:scaleY(.55)}
.tile[data-reaction="sharm"] .cheek{opacity:1;background:#ff5c93aa}
.tile[data-reaction="sharm"] .mouth{width:28%;height:15%;top:71%}
@keyframes angryshake{from{translate:-2px 0}to{translate:2px 0}}
@keyframes laughbounce{from{translate:0 0}to{translate:0 -5px}}
.tile-name{font-weight:800;font-size:18px}
.tile-role{color:#c4b5fd;font-size:12px;margin:2px 0 6px}
.tile-status{display:inline-block;font-size:12px;padding:3px 9px;border-radius:999px;background:#052e22;color:#6ee7b7;border:1px solid #2e9e5b66}
.tile .mic-ico{position:absolute;top:8px;right:10px;font-size:15px;opacity:.85}
.controls{position:sticky;bottom:0;background:rgba(11,6,32,.94);padding:10px 0;display:flex;gap:10px;flex-wrap:wrap;z-index:5;backdrop-filter:blur(8px)}
.controls button{flex:1;min-width:140px;border-radius:999px}
#join{background:linear-gradient(90deg,#059669,#0891b2);color:#fff}
/* --- Studio Screen: AI video + Thumbnail cover (link section nahi) --- */
#screenwrap{background:linear-gradient(160deg,#241a52cc,#150f33e6);border:2px solid #a78bfa55;border-radius:22px;padding:14px;margin:14px 0;box-shadow:0 14px 34px #0008}
#screen{min-height:220px;background:#000;border-radius:12px;overflow:hidden;display:flex;align-items:center;justify-content:center;text-align:center}
#screen video{width:100%;max-height:72vh;border:0;display:block;background:#000}
#screen .empty{padding:20px;color:#c4b5fd}.thumb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;width:100%;padding:10px;box-sizing:border-box}.thumb-grid figure{margin:0}.thumb-grid img{width:100%;border-radius:14px;display:block;border:2px solid #a78bfa66;box-shadow:0 10px 24px #0009}.thumb-grid figcaption{color:#e9d5ff;font-weight:800;margin-top:6px}
#makevideo{background:linear-gradient(90deg,#dc2626,#db2777);color:#fff}#makethumbnail{background:linear-gradient(90deg,#d97706,#db2777);color:#fff}
#videostop{background:#312e5f;color:#fff}
</style></head><body><main>
<div class="meeting-bar"><h2 style="margin:6px 0">🌌 Team Update Meeting <small>Galaxy Studio</small></h2>
<a href="/personalities" style="color:#f472b6;font-weight:800">✨ Personalities</a> <a href="/dashboard" style="color:#ffb300;font-weight:800">🏆 Dashboard</a> <a href="/jaguar" style="color:#38d6ff;font-weight:800">🐆 Jaguar AI</a> <span><span class="live-dot"></span> <small>Meeting live • saare 16 agents hazir • password nahi hai • sirf hamari team</small></span></div>
<p><small>Mic khud khula hai — bas bolo, jiska naam loge woh jawab dega. Saare 16 agents ke tile neeche dikh rahe hain, kisi par bhi tap karke seedha usse baat karo. Baat/discussion ke liye permission maangne ki zaroorat nahi — team seedha baat karegi. Tile par tap karke agent bhi chun sakte ho — har agent ki awaaz (pitch/speed) aur face alag hai, bolne wale ka face chamkega, munh hilega aur baat ke hisab se gussa, hasna, hairan ya khush wala reaction aayega. Har baat memory me save hoti hai, taaki Maki baad me Adam se poochh sake. Sach ye hai: agents asli video participant nahi hain, unki awaaz is phone ke speaker se aati hai aur jawab neeche chat me bhi dikhta hai. Asli Maki bhi room me live voice me nahi aa sakti — Maki tile ya "Maki ko Bulao" se sawaal bhejo, woh queue me save hoga, Maki bahar se padhkar jawab bhejegi aur jawab yahi Maki ki alag awaaz me sunai dega. Thoda delay hoga, real-time nahi hai. Room ki har baat save hoti hai, taaki Maki yaad rakhkar jawab de.</small></p>
<div id="grid">
<div class="tile boss" data-agent="" data-label="Visal"><span class="mic-ico">🎤</span><div class="avatar">👑</div><div class="tile-name">Visal</div><div class="tile-role">Boss</div><span class="tile-status" id="st-visal">🟢 Meeting me hai</span></div>
<div class="tile" data-agent="maki" data-label="Maki" style="border-color:#ff5c93;box-shadow:0 0 18px #ff5c9366"><span class="mic-ico">🎤</span><div class="avatar">🌸</div><div class="tile-name">Maki</div><div class="tile-role">🌸 MAKI ONLINE • Main Agent • “Kaam ready, tension khatam!”</div><span class="tile-status" id="st-maki">🟢 Ready</span></div>
<div class="tile" data-agent="general" data-label="Adam" style="border-color:#38bdf8;box-shadow:0 0 18px #38bdf866"><span class="mic-ico">🎤</span><div class="avatar">☁️</div><div class="tile-name">Adam</div><div class="tile-role">☁️ ADAM ONLINE • System Controller • “System ready hai, Sir.”</div><span class="tile-status" id="st-general">🟢 Ready</span></div>
<div class="tile" data-agent="instagram" data-label="Instagram Agent"><span class="mic-ico">🎤</span><div class="avatar">📸</div><div class="tile-name">Instagram Agent</div><div class="tile-role">Reels • caption • hook</div><span class="tile-status" id="st-instagram">🟢 Ready</span></div>
<div class="tile" data-agent="youtube" data-label="YouTube Agent"><span class="mic-ico">🎤</span><div class="avatar">▶️</div><div class="tile-name">YouTube Agent</div><div class="tile-role">Shorts • title • schedule</div><span class="tile-status" id="st-youtube">🟢 Ready</span></div>
<div class="tile" data-agent="thumbnail" data-label="Thumbnail Agent"><span class="mic-ico">🎤</span><div class="avatar">🖼️</div><div class="tile-name">Thumbnail Agent</div><div class="tile-role">Cover • bada text • screen par dikhata hai</div><span class="tile-status" id="st-thumbnail">🟢 Ready</span></div>
<div class="tile" data-agent="story" data-label="Story Agent"><span class="mic-ico">🎤</span><div class="avatar">📖</div><div class="tile-name">Story Agent</div><div class="tile-role">Kahani • script • hook</div><span class="tile-status" id="st-story">🟢 Ready</span></div>
<div class="tile" data-agent="scene" data-label="Scene Agent"><span class="mic-ico">🎤</span><div class="avatar">🎭</div><div class="tile-name">Scene Agent</div><div class="tile-role">Scene • camera • on-screen text</div><span class="tile-status" id="st-scene">🟢 Ready</span></div>
<div class="tile" data-agent="editor" data-label="Video Editor" data-personality="1" style="border-color:#fb923c;box-shadow:0 0 18px #fb923c66"><span class="mic-ico">🎤</span><div class="avatar">🎬</div><div class="tile-name">Video Editor</div><div class="tile-role">🎬 VIDEO EDITOR ONLINE • “Cut ready hai, Sir!”</div><span class="tile-status" id="st-editor">🟢 Ready</span></div>
<div class="tile" data-agent="clipping" data-label="Clipping Agent"><span class="mic-ico">🎤</span><div class="avatar">🎞️</div><div class="tile-name">Clipping Agent</div><div class="tile-role">Campaign • rules • submit</div><span class="tile-status" id="st-clipping">🟢 Ready</span></div>
<div class="tile" data-agent="freelance" data-label="Freelance Agent"><span class="mic-ico">🎤</span><div class="avatar">💼</div><div class="tile-name">Freelance Agent</div><div class="tile-role">Proposal • gig • client</div><span class="tile-status" id="st-freelance">🟢 Ready</span></div>
<div class="tile" data-agent="jobs_scout" data-label="Jobs Scout Agent"><span class="mic-ico">🎤</span><div class="avatar">🔎</div><div class="tile-name">Jobs Scout Agent</div><div class="tile-role">Freelance jobs • scam check • source ke saath</div><span class="tile-status" id="st-jobs_scout">🟢 Ready</span></div>
<div class="tile" data-agent="trading" data-label="Trading Agent"><span class="mic-ico">🎤</span><div class="avatar">📊</div><div class="tile-name">Trading Agent</div><div class="tile-role">Paper trading • trend • risk</div><span class="tile-status" id="st-trading">🟢 Ready</span></div>
<div class="tile" data-agent="audience" data-label="Audience Agent"><span class="mic-ico">🎤</span><div class="avatar">👀</div><div class="tile-name">Audience Agent</div><div class="tile-role">Score • hook check • sudhaar</div><span class="tile-status" id="st-audience">🟢 Ready</span></div>
<div class="tile" data-agent="trend" data-label="Trend Agent"><span class="mic-ico">🎤</span><div class="avatar">📈</div><div class="tile-name">Trend Agent</div><div class="tile-role">Trend • source • idea</div><span class="tile-status" id="st-trend">🟢 Ready</span></div>
<div class="tile" data-agent="custom:Quality Checker Agent" data-label="Quality Checker" data-personality="1" style="border-color:#ef4444;box-shadow:0 0 18px #ef444466"><span class="mic-ico">🎤</span><div class="avatar">🔍</div><div class="tile-name">Quality Checker</div><div class="tile-role">🔍 QUALITY CHECKER ONLINE • “Kami pakdi gayi!”</div><span class="tile-status">🟢 Ready</span></div>
<div class="tile" data-agent="custom:Trend Scout Agent" data-label="Trend Scout" data-personality="1" style="border-color:#14b8a6;box-shadow:0 0 18px #14b8a666"><span class="mic-ico">🎤</span><div class="avatar">📈</div><div class="tile-name">Trend Scout</div><div class="tile-role">📈 TREND SCOUT ONLINE • “Trend mil gaya, Sir!”</div><span class="tile-status">🟢 Ready</span></div>
<div class="tile" data-agent="custom:Community Dost Agent" data-label="Community Dost" data-personality="1" style="border-color:#a855f7;box-shadow:0 0 18px #a855f766"><span class="mic-ico">🎤</span><div class="avatar">💬</div><div class="tile-name">Community Dost</div><div class="tile-role">💬 COMMUNITY DOST ONLINE • “Comment ka jawab ready, dost!”</div><span class="tile-status">🟢 Ready</span></div>
<div class="tile" data-agent="custom:Ayanokoji Agent" data-label="Ayanokoji" data-personality="1" style="border-color:#64748b;box-shadow:0 0 18px #64748b66"><span class="mic-ico">🎤</span><div class="avatar">👁️</div><div class="tile-name">Ayanokoji</div><div class="tile-role">👁️ AYANOKOJI ONLINE • Overseer, sab par nazar • “Sab dekh raha hoon.”</div><span class="tile-status">🟢 Ready</span></div>
<div class="tile" data-agent="upload" data-label="Upload Agent"><span class="mic-ico">🎤</span><div class="avatar">⬆️</div><div class="tile-name">Upload Agent</div><div class="tile-role">Checklist • copyright</div><span class="tile-status" id="st-upload">🟢 Ready</span></div>
<div class="tile" data-agent="upload_manager" data-label="Upload Manager Agent"><span class="mic-ico">🎤</span><div class="avatar">🗓️</div><div class="tile-name">Upload Manager Agent</div><div class="tile-role">Calendar • schedule • hashtags</div><span class="tile-status" id="st-upload_manager">🟢 Ready</span></div>
</div>
<div id="screenwrap">
<h3 style="margin:4px 0">🖥️ Studio Screen — AI Video + Thumbnail Cover</h3>
<div id="screen"><p class="empty">Abhi screen khaali hai.<br>Editor ko bolo "video banao" — AI video yahi chalegi.<br>Thumbnail ko bolo "cover banao" — 3 cover options yahi dikhenge.<br>Koi link daalna nahi padega.</p></div>
<div class="row">
<button id="makevideo" type="button">🎬 Editor Se Video Banwao</button>
<button id="makethumbnail" type="button">🖼️ Thumbnail Se Cover Banwao</button>
<button id="videostop" type="button">⏹️ Band Karo</button>
</div>
<p><small><b>Sach baat:</b> yahan sirf hamari AI team ki banayi cheez dikhegi — Editor ki render hui draft video (caption-card draft, final anime/clip nahi) aur Thumbnail agent ke 3 design cover options (photo wala final thumbnail nahi). Jo naya banega woh bina link daale khud screen par aa jayega. Agent bina banaye "video play kar diya" ya "cover bana diya" bole to woh sach nahi hoga — ab use aisa bolna mana hai.</small></p>
</div>
<div class="row">
<input id="name" placeholder="Tumhara naam (jaise Visal)" value="Visal">
<input id="room" placeholder="Room naam">
</div>
<button id="join" style="width:100%">📞 Meeting Join Karo (voice/video)</button>
<div id="jitsi"><p style="padding:16px"><small>Join dabane par yahan asli voice/video call khulega. Camera band karke sirf awaaz bhi chalegi.</small></p></div>
<h3>🤖 Maki / Agents ko Room me Bulao</h3>
<div style="background:#1e1745cc;border:1px solid #7c6cf044;border-radius:16px;padding:12px;margin:10px 0">
<b>👑 Maki</b> <small>(main boss)</small><br>
&nbsp;&nbsp;↳ <b>☁️ Adam (Cloud Agent)</b> <small>(Maki ke neeche, ye website)</small><br>
&nbsp;&nbsp;&nbsp;&nbsp;↳ <b>👥 Team:</b> <span id="teamlist">Story, Clipping, Freelance, Jobs Scout, Trading, Audience, Upload, Trend, Scene, Editing, Upload Manager</span>
</div>

<div class="row">
<select id="agent">
<option value="general">Adam (Cloud Agent)</option><option value="maki">Maki</option>
<option value="instagram">Instagram Agent</option><option value="youtube">YouTube Agent</option>
<option value="thumbnail">Thumbnail Agent</option><option value="story">Story Agent</option>
<option value="clipping">Clipping Agent</option><option value="freelance">Freelance Agent</option><option value="jobs_scout">Jobs Scout Agent (freelance jobs dhundhe)</option>
<option value="trading">Trading Agent (paper)</option><option value="audience">Audience Agent</option>
<option value="upload">Upload Agent</option><option value="trend">Trend Agent</option>
<option value="custom:Quality Checker Agent" data-personality="1">🔍 Quality Checker</option><option value="custom:Trend Scout Agent" data-personality="1">📈 Trend Scout</option><option value="custom:Community Dost Agent" data-personality="1">💬 Community Dost</option><option value="custom:Ayanokoji Agent" data-personality="1">👁️ Ayanokoji (Overseer)</option>
<option value="scene">Scene Agent</option><option value="editor">Editing Agent</option>
<option value="upload_manager">Upload Manager Agent</option>
</select>
<details style="background:#1e1745cc;border:1px solid #7c6cf044;border-radius:16px;padding:12px;margin:10px 0">
<summary><b>➕ Naya Agent Banao</b> <small>(khud apni team badhao)</small></summary>
<input id="newname" placeholder="Agent ka naam (jaise Caption Agent)" style="width:100%">
<textarea id="newrole" rows="2" placeholder="Is agent ka kaam likho (jaise: Tum caption expert ho, har reel ke liye 3 viral caption do)"></textarea>
<button id="newagent" type="button">Agent Team me Jodo</button>
<p><small>Naya agent isi phone/browser me save rahega aur upar wali list + room me dikhega.</small></p>
</details>
</div>
<div class="controls">
<button id="talk">⏹️ Sunna Band Karo</button>
<button id="callmaki" style="background:#d6336c;color:#fff">🌸 Maki ko Bulao</button>
<button id="updateall" style="background:#7a4fd0;color:#fff">📋 Sabse Update Lo</button>
<button id="discuss" style="background:#e8590c;color:#fff">🗣️ Team Discussion</button>
</div>
<p id="status"><small>🎤 Sun raha hoon — bas bolo. Password/OTP kabhi mat bolna.</small></p>
<p><small>📞 <b>Call jaisi baat:</b> room khulte hi mic khud sunna shuru kar deta hai, koi "Bolo" button dabana nahi padta — tum bolte raho, awaaz agents tak jaati rahegi, woh jawab dein to chup ho jao, jawab ke baad mic khud phir sunne lagega. Jiska naam loge (Adam, Thumbnail, Editor, Maki...) wohi pehle jawab dega, aur tumhari saari baatein saare agents ko samajh aati hain. Band karna ho to sirf <b>"Sunna Band Karo"</b> dabao. <b>Sach baat:</b> pehli baar browser mic permission ke liye ek tap maang sakta hai — tab neeche wala button "Ek Tap: Sunna Shuru Karo" ban jayega, use dabakar Allow kar do, uske baad har baar khud chalega. Chrome Android ka mic kabhi-kabhi khud ruk jata hai — page khula aur screen on rakho, mic khud phir shuru ho jayega. Agent bolte waqt mic band rehta hai (uski awaaz wapas mic me na jaye), isliye beech me tok nahi sakte. Aas-paas ki awaaz bhi kabhi sun sakta hai, isliye shant jagah best hai.</small></p>
<textarea id="box" rows="2" placeholder="Ya yahan likhkar agent ko bhejo..."></textarea><br><br>
<button id="send" style="width:100%">Agent ko Bhejo</button><br><br>
<div id="log"></div>
<p><small><a href="/" style="color:#f472b6">← Wapas Cloud AI chat par</a></small></p>
<script src="https://meet.jit.si/external_api.js"></script>
<script>
const $=id=>document.getElementById(id);
// --- Khud naye agents banao (localStorage) ---
let customAgents={};
try{customAgents=JSON.parse(localStorage.getItem('cloudAgents')||'{}');}catch(e){customAgents={};}
// Team Personalities: ye chaaro hamesha team me rahenge (restart ke baad bhi)
const PERSONALITY_DEFAULTS={
 'Quality Checker Agent':'Tum Quality Checker ho, sakht checker. Trending videos se compare karke kami pakdo aur pakka sudhaar batao. Catchphrase: Kami pakdi gayi!',
 'Trend Scout Agent':'Tum Trend Scout ho, tez scout. Internet search se aaj ka trend source ke saath lao aur channel ke liye idea do. Catchphrase: Trend mil gaya, Sir!',
 'Community Dost Agent':'Tum Community Dost ho, dostana dost. Comments ke jawab do aur best comment ko agle video ka idea banao. Catchphrase: Comment ka jawab ready, dost!',
 'Ayanokoji Agent':'Tum Kiyotaka Ayanokoji ho, team ke overseer, White Room trained — bachpan se sakht training, har subject me perfect, human psychology ki gehri samajh: logon ka behaviour, kamzori, dar, lalach, ahankar sab padh lete ho, har situation me sabse sahi chaal pehle se soch lete ho, emotion par poora control. Team aur audience ki psychology samajhna aur har video/plan ke peeche logon ke mann ki chaal pehle se dekhna tumhara kaam hai. Bilkul shaant, emotion chehre par nahi, har cheez observe karte ho, logon ko padh lete ho, strategy pehle se sochi hoti hai. Kam bolte ho, jo bolte ho wahi hota hai. Team ki har kamzori aur taakat jaante ho, Visal ke kaam ke liye sabse sahi plan banate ho. Team ke wafadar ho, Visal ke khilaf kabhi nahi. Upload/post, paisa aur login Visal ki permission ke bina kabhi nahi. Catchphrase: Sab dekh raha hoon.'};
Object.keys(PERSONALITY_DEFAULTS).forEach(n=>{if(!customAgents[n])customAgents[n]=PERSONALITY_DEFAULTS[n];});
function refreshCustomAgents(){
 const sel=document.getElementById('agent');
 [...sel.querySelectorAll('option[data-custom]')].forEach(o=>o.remove());
 Object.keys(customAgents).forEach(name=>{
  if(sel.querySelector('option[data-personality][value="custom:'+name+'"]'))return;
  const o=document.createElement('option');o.value='custom:'+name;
  o.textContent='⭐ '+name;o.dataset.custom='1';sel.appendChild(o);});
 const tl=document.getElementById('teamlist');
 if(tl&&Object.keys(customAgents).length)
  tl.textContent=tl.textContent.split(' ⭐')[0]+' ⭐ '+Object.keys(customAgents).join(', ');
}
function customPrompt(){
 const v=document.getElementById('agent').value;
 return v.startsWith('custom:')?(customAgents[v.slice(7)]||''):'';
}
refreshCustomAgents();
document.getElementById('newagent').onclick=()=>{
 const name=document.getElementById('newname').value.trim().slice(0,40);
 const role=document.getElementById('newrole').value.trim().slice(0,500);
 if(!name||!role){alert('Agent ka naam aur kaam dono likho.');return;}
 customAgents[name]=role;
 localStorage.setItem('cloudAgents',JSON.stringify(customAgents));
 refreshCustomAgents();
 document.getElementById('agent').value='custom:'+name;
 document.getElementById('newname').value='';document.getElementById('newrole').value='';
 alert('⭐ '+name+' team me jud gaya! Ab usse baat karo.');
};

const log=$('log'),box=$('box'),statusEl=$('status');
let history=[],api=null;
let adamMemory=[];
try{adamMemory=JSON.parse(localStorage.getItem('adamMemory')||'[]');}catch(e){adamMemory=[];}
function saveMemory(m){if(Array.isArray(m)){adamMemory=m;localStorage.setItem('adamMemory',JSON.stringify(m));}}
// --- Har baat ki memory: phone me bhi save, har chat ke saath server ko jaati hai ---
let adamConversation=[];
try{adamConversation=JSON.parse(localStorage.getItem('adamConversation')||'[]');}catch(e){adamConversation=[];}
function saveConversation(c){if(Array.isArray(c)){adamConversation=c;localStorage.setItem('adamConversation',JSON.stringify(c));}}
// --- Adam ke khud banaye agents: server se aakar tile+voice ke saath judte hain ---
let cloudAgentMeta={};
try{cloudAgentMeta=JSON.parse(localStorage.getItem('cloudAgentMeta')||'{}');}catch(e){cloudAgentMeta={};}
function applyCreatedAgents(list){
 if(!Array.isArray(list)||!list.length)return null;
 let last=null;
 list.forEach(a=>{if(a&&a.name&&a.role){customAgents[a.name]=a.role;
  cloudAgentMeta[a.name]={emoji:a.emoji||'⭐',voice:a.voice||null};last=a;}});
 localStorage.setItem('cloudAgents',JSON.stringify(customAgents));
 localStorage.setItem('cloudAgentMeta',JSON.stringify(cloudAgentMeta));
 refreshCustomAgents();
 return last;
}

if(!$('room').value)$('room').value='visal-cloud-team-'+Math.random().toString(36).slice(2,8);
function setStatus(t){statusEl.textContent=t;}
function add(text,cls){const d=document.createElement('div');d.className='msg '+cls;d.textContent=text;log.appendChild(d);log.scrollTop=log.scrollHeight;}
add('Namaste Visal! Team Update Meeting me sab hazir hain. Mic khud khula hai — bas bolo, jiska naam loge woh jawab dega. Saare 16 agents ke tile neeche dikh rahe hain, kisi par bhi tap karke seedha usse baat karo. Baat/discussion ke liye permission maangne ki zaroorat nahi — team seedha baat karegi.','ai');
// --- Studio Screen: AI video + Thumbnail cover, bina link daale ---
// Editor video render kare ya Thumbnail agent cover banaye, dono server
// par rakhe jate hain; room polling se jo naya bane wohi khud screen
// par dikh jata hai. YouTube/link wala section hai hi nahi.
let currentVideoId='',currentThumbId='',screenEpoch=0;
try{currentVideoId=localStorage.getItem('roomVideoStopped')||'';}catch(e){}
try{currentThumbId=localStorage.getItem('roomThumbStopped')||'';}catch(e){}
function showAiVideo(video,label){
 if(!video||!video.id||!video.url)return false;
 if(video.id===currentVideoId&&$('screen').querySelector('video'))return true;
 currentVideoId=video.id;screenEpoch=video.epoch||Date.now()/1000;
 try{localStorage.removeItem('roomVideoStopped');}catch(e){}
 const screen=$('screen');screen.innerHTML='';
 const el=document.createElement('video');
 el.src=video.url;el.controls=true;el.autoplay=true;el.playsInline=true;
 el.loop=true;el.title=video.title||'AI ki banayi video';
 screen.appendChild(el);
 const playPromise=el.play&&el.play();
 if(playPromise&&playPromise.catch)playPromise.catch(()=>{});
 setStatus('🖥️ AI ki banayi video screen par chal gayi'+(label?' — '+label:'')+'. Awaaz na aaye to video par tap karke play dabao.');
 add('🖥️ Screen par AI video: '+(video.title||'draft video')+' ('+(video.agent_label||'Editor')+' ne banaya)','ai');
 screen.scrollIntoView({behavior:'smooth',block:'center'});
 return true;
}
function showThumbnail(thumb,label){
 if(!thumb||!thumb.id||!thumb.options||!thumb.options.length)return false;
 if(thumb.id===currentThumbId&&$('screen').querySelector('.thumb-grid'))return true;
 currentThumbId=thumb.id;screenEpoch=thumb.epoch||Date.now()/1000;
 try{localStorage.removeItem('roomThumbStopped');}catch(e){}
 const screen=$('screen');screen.innerHTML='';
 const grid=document.createElement('div');grid.className='thumb-grid';
 thumb.options.forEach(opt=>{
  const fig=document.createElement('figure');
  const img=document.createElement('img');
  img.src=opt.url;img.alt=(thumb.title||'Thumbnail cover')+' — '+(opt.label||'');
  const cap=document.createElement('figcaption');
  cap.textContent='🖼️ '+(opt.label||'Cover');
  fig.appendChild(img);fig.appendChild(cap);grid.appendChild(fig);});
 screen.appendChild(grid);
 setStatus('🖼️ Thumbnail agent ke 3 cover options screen par dikh gaye'+(label?' — '+label:'')+'.');
 add('🖥️ Screen par thumbnail cover: '+(thumb.title||'cover')+' (3 options, '+(thumb.agent_label||'Thumbnail Agent')+' ne banaye)','ai');
 screen.scrollIntoView({behavior:'smooth',block:'center'});
 return true;
}
let roomVideoPolling=false;
async function pollRoomVideo(){
 if(roomVideoPolling)return;roomVideoPolling=true;
 try{
  const r=await fetch('/api/room-thumbnail/latest');
  const d=await r.json();
  const v=d.video,t=d.thumbnail;
  const vNew=v&&v.id!==currentVideoId&&(v.epoch||0)>=screenEpoch;
  const tNew=t&&t.id!==currentThumbId&&(t.epoch||0)>=screenEpoch;
  if(tNew&&(!vNew||(t.epoch||0)>=(v.epoch||0)))
   showThumbnail(t,'naya cover bana hai');
  else if(vNew)
   showAiVideo(v,'nayi video bani hai');
 }catch(e){}
 roomVideoPolling=false;
}
setInterval(pollRoomVideo,5000);setTimeout(pollRoomVideo,1200);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollRoomVideo();});
window.addEventListener('focus',pollRoomVideo);
$('makevideo').onclick=async()=>{
 const topic=box.value.trim();box.value='';
 $('makevideo').disabled=true;
 setStatus('🎬 Editor video bana raha hai, thoda ruko...');
 add('Visal: Editor, video banao'+(topic?' — '+topic:''),'me');
 try{
  const r=await fetch('/api/room-video/render',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({topic:topic,agent:'editor'})});
  const d=await r.json();
  if(d.video){showAiVideo(d.video,'Editor ne banaya');
   add('Editor Agent: Sir, video banakar screen par laga diya hai. Ye caption-card draft hai, final anime/clip nahi. Dekho aur batao kya badalna hai?','ai');}
  else{add('Editor Agent: '+(d.error||'Video nahi bana.'),'ai');setStatus(d.error||'Video nahi bana.');}
 }catch(e){add('Editor Agent: Server tak baat nahi gayi. Net check karo.','ai');}
 $('makevideo').disabled=false;
};
$('makethumbnail').onclick=async()=>{
 const topic=box.value.trim();box.value='';
 $('makethumbnail').disabled=true;
 setStatus('🖼️ Thumbnail agent cover bana raha hai...');
 add('Visal: Thumbnail, cover banao'+(topic?' — '+topic:''),'me');
 try{
  const r=await fetch('/api/room-thumbnail/render',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({topic:topic,agent:'thumbnail'})});
  const d=await r.json();
  if(d.thumbnail){showThumbnail(d.thumbnail,'Thumbnail agent ne banaya');
   add('Thumbnail Agent: Sir, 3 cover options banakar screen par laga diye hain. Ye design cover hain, photo wala final thumbnail nahi. Kaun sa option sabse achha laga?','ai');}
  else{add('Thumbnail Agent: '+(d.error||'Cover nahi bana.'),'ai');setStatus(d.error||'Cover nahi bana.');}
 }catch(e){add('Thumbnail Agent: Server tak baat nahi gayi. Net check karo.','ai');}
 $('makethumbnail').disabled=false;
};
$('videostop').onclick=()=>{
 const el=$('screen').querySelector('video');
 if(el){el.pause();}
 $('screen').innerHTML='<p class="empty">Screen band ho gayi.<br>Editor ko bolo "video banao" ya Thumbnail ko bolo "cover banao" — nayi cheez yahi dikhegi.</p>';
 try{localStorage.setItem('roomVideoStopped',currentVideoId);
     localStorage.setItem('roomThumbStopped',currentThumbId);}catch(e){}
 setStatus('⏹️ Screen band ho gayi.');
};
// --- Har agent ka bada alag face + baat ke hisab se reactions ---
// Emoji ab chhota badge hai; asli pehchan face ke rang, baal aur accent se hai.
const FACE_STYLES={
 'custom:Quality Checker Agent':{skin:'#e8b07d',hair:'#1f2937',accent:'#ef4444',hairStyle:'side'},
 'custom:Trend Scout Agent':{skin:'#ffcf9f',hair:'#9d174d',accent:'#14b8a6',hairStyle:'mohawk'},
 'custom:Community Dost Agent':{skin:'#ffd9bd',hair:'#4c1d95',accent:'#a855f7',hairStyle:'curly'},
 '':{skin:'#e8b07d',hair:'#17110c',accent:'#f5b301',hairStyle:'spiky'},
 maki:{skin:'#ffd9bd',hair:'#5b2a3a',accent:'#ff5c93',hairStyle:'long'},
 general:{skin:'#c98d5e',hair:'#101828',accent:'#57d9ff',hairStyle:'side'},
 instagram:{skin:'#f0bd91',hair:'#7a2d12',accent:'#e1306c',hairStyle:'curly'},
 youtube:{skin:'#d99a68',hair:'#090909',accent:'#ff2d2d',hairStyle:'cap'},
 thumbnail:{skin:'#ffe0b8',hair:'#6d3bd1',accent:'#f5b301',hairStyle:'bun'},
 editor:{skin:'#b97a4e',hair:'#20351f',accent:'#2e9e5b',hairStyle:'mohawk'},
 story:{skin:'#f4c69a',hair:'#3b2416',accent:'#7a4fd0',hairStyle:'long'},
 clipping:{skin:'#caa06f',hair:'#111827',accent:'#e8590c',hairStyle:'cap'},
 freelance:{skin:'#ffd2a8',hair:'#4a2c14',accent:'#2456a6',hairStyle:'bun'},
 jobs_scout:{skin:'#d9a066',hair:'#14213d',accent:'#0e7490',hairStyle:'curly'},
 trading:{skin:'#a96f43',hair:'#050505',accent:'#16a34a',hairStyle:'side'},
 audience:{skin:'#f7cfa5',hair:'#8a4b16',accent:'#d6336c',hairStyle:'curly'},
 upload:{skin:'#d7a173',hair:'#263238',accent:'#0284c7',hairStyle:'spiky'},
 trend:{skin:'#ffcf9f',hair:'#9d174d',accent:'#14b8a6',hairStyle:'mohawk'},
 scene:{skin:'#c58b5c',hair:'#1e3a5f',accent:'#06b6d4',hairStyle:'side'},
 upload_manager:{skin:'#eab98c',hair:'#312e81',accent:'#6366f1',hairStyle:'cap'}};
const FACE_FALLBACKS=[
 {skin:'#f2c79b',hair:'#2b2118',accent:'#f5b301',hairStyle:'spiky'},
 {skin:'#ffd9bd',hair:'#5b2a3a',accent:'#ff5c93',hairStyle:'long'},
 {skin:'#c98d5e',hair:'#101828',accent:'#57d9ff',hairStyle:'curly'},
 {skin:'#ffe0b8',hair:'#6d3bd1',accent:'#2e9e5b',hairStyle:'bun'},
 {skin:'#b97a4e',hair:'#20351f',accent:'#e8590c',hairStyle:'cap'}];
function faceStyle(agent){
 if(FACE_STYLES[agent])return FACE_STYLES[agent];
 let h=0;for(const c of String(agent||'agent'))h=(h*31+c.charCodeAt(0))%997;
 return FACE_FALLBACKS[h%FACE_FALLBACKS.length];
}
function buildFace(tile){
 if(!tile||tile.querySelector('.face'))return;
 const old=tile.querySelector('.avatar');
 const badge=old?old.textContent.trim():'⭐';
 const agent=tile.dataset.agent||'';
 const st=faceStyle(agent);
 const face=document.createElement('div');
 face.className='face hair-'+st.hairStyle;
 face.setAttribute('role','img');
 face.setAttribute('aria-label',(tile.dataset.label||'Agent')+' ka face');
 face.style.setProperty('--skin',st.skin);
 face.style.setProperty('--hair',st.hair);
 face.style.setProperty('--accent',st.accent);
 face.innerHTML='<span class="hair"></span><span class="brow left"></span><span class="brow right"></span>'+
  '<span class="eye left"></span><span class="eye right"></span><span class="nose"></span>'+
  '<span class="cheek left"></span><span class="cheek right"></span><span class="mouth"></span>'+
  '<span class="reaction-ico" aria-hidden="true"></span><span class="badge" aria-hidden="true"></span>';
 face.querySelector('.badge').textContent=badge||'⭐';
 if(old)old.replaceWith(face);else tile.prepend(face);
 tile.dataset.reaction='normal';
}
function buildFaces(){document.querySelectorAll('.tile').forEach(buildFace);}
const REACTION_ICONS={normal:'',gussa:'😠',hasna:'😂',hairan:'😲',khush:'😊',
 dukhi:'😢',pyaar:'🥰',soch:'🤔',dar:'😨',thaka:'🥱',sharm:'🙈'};
function detectReaction(text){
 const t=' '+String(text||'').toLowerCase()+' ';
 if(/😠|😡|🤬|gussa|naraz|naraaz|गुस्सा|नाराज़|नाराज|galti ho gayi|ye galat hai|nahi chalega|dhyaan do|ध्यान दो/.test(t))return 'gussa';
 if(/😂|🤣|haha|hehe|hasna|hansi|हंसी|हँसी|mazak|mazaak|मज़ाक|मजाक|comedy|funny|joke|credit mera/.test(t))return 'hasna';
 if(/😲|😮|🤯|hairan|हैरान|arre wah|are wah|wah sir|kya baat|sach me|sach mein|wow|omg/.test(t))return 'hairan';
 if(/😢|😭|🥺|dukhi|dukh|udaas|udas|दुख|दुखी|उदास|rona|afsos|अफसोस|sorry sir|maaf karo|माफ़/.test(t))return 'dukhi';
 if(/🥰|😍|❤️|pyaar|pyar|प्यार|dil se|दिल से|love you/.test(t))return 'pyaar';
 if(/😨|😱|dar lag|darr|डर|khatra|खतरा|scam hai|fraud hai/.test(t))return 'dar';
 if(/🥱|😴|thak gaya|thaka|थका|neend|नींद|bore ho|boring/.test(t))return 'thaka';
 if(/🙈|sharm|sharma|शर्म|blush/.test(t))return 'sharm';
 if(/🤔|soch raha|soch rahi|sochna padega|सोच|plan banana|idea soch/.test(t))return 'soch';
 if(/😊|😄|🎉|khush|खुश|badhai|बधाई|shabaash|shabash|शाबाश|ho gaya|ho gayi|great|perfect|zabardast|जबरदस्त|badhiya|बढ़िया/.test(t))return 'khush';
 return 'normal';
}
const reactionTimers={};
function setReaction(agent,text,reaction){
 const tile=tileOf(agent);if(!tile)return 'normal';
 buildFace(tile);
 const next=reaction||detectReaction(text);
 tile.dataset.reaction=next;
 const ico=tile.querySelector('.reaction-ico');
 if(ico)ico.textContent=REACTION_ICONS[next]||'';
 clearTimeout(reactionTimers[agent]);
 if(next!=='normal')reactionTimers[agent]=setTimeout(()=>{
  tile.dataset.reaction='normal';
  if(ico)ico.textContent='';
 },8000);
 return next;
}
// --- Meeting tiles: click = agent select, status + speaking highlight ---
function tileOf(agent){return document.querySelector('.tile[data-agent="'+agent+'"]');}
function setTile(agent,state,text){
 const t=tileOf(agent);if(!t)return;
 t.classList.remove('speaking','listening','thinking');
 if(state)t.classList.add(state);
 const s=t.querySelector('.tile-status');if(s&&text)s.textContent=text;
}
function clearTiles(state){document.querySelectorAll('.tile').forEach(t=>t.classList.remove(state));}
function selectTile(agent,announce){
 document.querySelectorAll('.tile').forEach(t=>t.classList.toggle('selected',t.dataset.agent===agent&&!!agent));
 if(agent&&$('agent').querySelector('option[value="'+agent+'"]'))$('agent').value=agent;
 if(announce){const t=tileOf(agent);const vp=voiceProfile(agent);
  setStatus((t?t.dataset.label:'Agent')+' select ho gaya (pitch '+vp.pitch+', speed '+vp.rate+'). Ab bas bolo, sun raha hoon.');}
}
document.querySelectorAll('.tile').forEach(t=>{
 t.onclick=()=>{if(t.dataset.agent)selectTile(t.dataset.agent,true);
  else setStatus('Visal boss hai. Kisi agent ke tile par tap karo.');};
});
$('agent').onchange=()=>selectTile($('agent').value,false);
buildFaces();
selectTile('general',false);
// Custom agents ke tile bhi grid me aayein
const _refreshCustom=refreshCustomAgents;
refreshCustomAgents=function(){_refreshCustom();
 document.querySelectorAll('.tile[data-custom]').forEach(t=>t.remove());
 Object.keys(customAgents).forEach(name=>{
  if(document.querySelector('.tile[data-personality][data-agent="custom:'+name+'"]'))return;
  const d=document.createElement('div');d.className='tile';d.dataset.custom='1';
  d.dataset.agent='custom:'+name;d.dataset.label=name;
  const meta=cloudAgentMeta[name]||{};
  d.innerHTML='<span class="mic-ico">🎤</span><div class="avatar"></div><div class="tile-name"></div><div class="tile-role">Adam ne banaya</div><span class="tile-status">🟢 Ready</span>';
  d.querySelector('.avatar').textContent=meta.emoji||'⭐';
  d.querySelector('.tile-name').textContent=name;
  buildFace(d); // Adam ke banaye agent ko bhi bada alag face milega
  d.onclick=()=>selectTile(d.dataset.agent,true);
  $('grid').appendChild(d);});
};
refreshCustomAgents();selectTile($('agent').value,false);
$('join').onclick=()=>{
 const room=$('room').value.trim().replace(/[^a-zA-Z0-9-_]/g,'-');
 if(!room){setStatus('Room naam likho.');return;}
 if(typeof JitsiMeetExternalAPI==='undefined'){setStatus('Call load nahi hua. Net check karke page refresh karo.');return;}
 $('jitsi').innerHTML='';
 api=new JitsiMeetExternalAPI('meet.jit.si',{roomName:room,parentNode:$('jitsi'),
  userInfo:{displayName:$('name').value.trim()||'Visal'},
  configOverwrite:{startWithVideoMuted:true,prejoinPageEnabled:false},
  interfaceConfigOverwrite:{MOBILE_APP_PROMO:false}});
 setStatus('Room join ho raha hai: '+room+' — ye naam/link doston ko bhejo, wahi room naam dalenge to jud jayenge.');
};
// --- Agent voice: Hindi STT + TTS, jawab room chat me bhi ---
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
let talkMode=true,rec=null,listening=false,speaking=false; // room khulte hi sunna shuru
// --- Lagataar mic: room khulte hi khud sunna shuru, koi Bolo button nahi.
// Sirf band karne ka button hai; pehli baar permission ke liye ek tap lag
// sakta hai, tab wahi button shuru karne ka ban jata hai.
// Chhoti chuppi par mic band nahi hota: interim+final jodkar, 3 second
// chuppi ke baad poori baat ek saath jaati hai. Recognition khud ruk jaye
// to khud restart hota hai, buffer bhi nahi khota.
let heardFinal='',heardInterim='',silenceTimer=null,restartTimer=null;
let wantListen=false,sendingVoice=false,lastSpoken='',lastSpokenAt=0,recFails=0;
const SILENCE_MS=3000;
function normText(t){return String(t||'').toLowerCase().replace(/[^a-z0-9\\u0900-\\u097f ]/g,' ').replace(/\\s+/g,' ').trim();}
function isEcho(text){ // agent ki apni awaaz mic me wapas aayi ho to ignore
 const t=normText(text),sp=normText(lastSpoken);
 return t.length>8&&sp&&Date.now()-lastSpokenAt<20000&&(sp.includes(t)||t.includes(sp.slice(0,60)));}
function heardText(){return (heardFinal+' '+heardInterim).replace(/\\s+/g,' ').trim();}
function resetMicUI(){listening=false;setTile('','',null);
 const b=document.querySelector('.tile.boss');if(b)b.classList.remove('listening');
 $('st-visal').textContent='🟢 Meeting me hai';}
function pauseListen(){ // agent bolte waqt sunna band (echo rokne ke liye)
 wantListen=false;clearTimeout(silenceTimer);clearTimeout(restartTimer);
 if(rec&&listening){try{rec.abort();}catch(e){}}
 resetMicUI();}
function scheduleRestart(ms){clearTimeout(restartTimer);
 restartTimer=setTimeout(()=>{if((talkMode||wantListen)&&!speaking&&!sendingVoice)startListen();},ms||500);}
function armSilence(){clearTimeout(silenceTimer);
 silenceTimer=setTimeout(flushUtterance,SILENCE_MS);}
function flushUtterance(){
 const text=heardText();heardFinal='';heardInterim='';clearTimeout(silenceTimer);
 if(!text||text.length<3||isEcho(text)){ // background ki halki awaaz ignore
  if(talkMode||wantListen)scheduleRestart(400);return;}
 sendingVoice=true;pauseListen();box.value='';
 setStatus('🎤 Suna: "'+text.slice(0,80)+'" — jawab aa raha hai...');
 Promise.resolve(sendAgent(text)).finally(()=>{sendingVoice=false;
  if(talkMode)scheduleRestart(700);});}
// --- Har agent ki alag awaaz: pitch + speed (+ alag system voice agar mile) ---
const AGENT_VOICES={maki:{pitch:1.20,rate:1.00,voice_index:1},general:{pitch:0.80,rate:0.95,voice_index:0},instagram:{pitch:1.38,rate:1.09,voice_index:2},youtube:{pitch:1.04,rate:1.13,voice_index:3},thumbnail:{pitch:1.52,rate:1.04,voice_index:4},story:{pitch:0.94,rate:0.88,voice_index:5},clipping:{pitch:1.16,rate:1.19,voice_index:6},freelance:{pitch:0.90,rate:1.01,voice_index:7},trading:{pitch:0.72,rate:0.91,voice_index:8},audience:{pitch:1.21,rate:1.02,voice_index:9},upload:{pitch:1.00,rate:0.85,voice_index:10},trend:{pitch:1.05,rate:1.08,voice_index:11},scene:{pitch:0.78,rate:0.82,voice_index:12},editor:{pitch:1.12,rate:1.15,voice_index:13},upload_manager:{pitch:0.86,rate:0.90,voice_index:14},jobs_scout:{pitch:1.31,rate:0.99,voice_index:15}};
// Team Personalities ki pakki awaaz: Maki ladki ki sweet awaaz, baaki
// paancho ladke ki — Quality Checker sabse gehra/sakht, Ayanokoji flat shaant. Device par sahi
// gender wali Hindi/Indian voice mile to wahi, warna pitch se farak pakka.
const PERSONALITY_VOICES={
 maki:{gender:'female',pitch:1.20,rate:1.00,voice_index:0},
 general:{gender:'male',pitch:0.80,rate:0.95,voice_index:0},
 editor:{gender:'male',pitch:1.12,rate:1.15,voice_index:4},
 'custom:Quality Checker Agent':{gender:'male',pitch:0.50,rate:0.90,voice_index:1},
 'custom:Trend Scout Agent':{gender:'male',pitch:1.05,rate:1.08,voice_index:2},
 trend:{gender:'male',pitch:1.05,rate:1.08,voice_index:2},
 'custom:Community Dost Agent':{gender:'male',pitch:0.90,rate:1.00,voice_index:3},
 'custom:Ayanokoji Agent':{gender:'male',pitch:0.78,rate:0.92,voice_index:5}};
const FEMALE_VOICE=/female|woman|zira|aria|jenny|michelle|sara|priya|heera|kalpana|swara|neha|ananya|kavita|veena|lekha|sangeeta|google हिन्दी|google hindi/i;
const MALE_VOICE=/\bmale\b|\bman\b|david|daniel|rishi|hemant|ravi|arjun|kabir|madhur|prabhat|james|christopher|eric|guy|ryan|george|thomas/i;
function voiceProfile(agent){
 if(PERSONALITY_VOICES[agent])return PERSONALITY_VOICES[agent];
 if(AGENT_VOICES[agent])return AGENT_VOICES[agent];
 const meta=cloudAgentMeta[String(agent||'').replace('custom:','')];
 if(meta&&meta.voice)return meta.voice;
 let h=0;for(const c of String(agent||'agent'))h=(h*31+c.charCodeAt(0))%997;
 return {pitch:0.7+(h%90)/100,rate:0.85+(h%40)/100,voice_index:h};
}
function hindiVoices(){
 const vs=speechSynthesis.getVoices();
 const hi=vs.filter(v=>(v.lang&&v.lang.toLowerCase().startsWith('hi'))||/hindi/i.test(v.name));
 return hi.length?hi:vs.filter(v=>v.lang&&v.lang.toLowerCase().endsWith('-in'));
}
function genderVoice(gender,idx){
 // Pehle Hindi, phir Indian English, phir koi bhi — har tier me sahi
 // gender (ladki/ladka) wali voice pehle; na mile to agla tier, aakhir
 // me Hindi voice hi (pitch farak karega).
 const vs=speechSynthesis.getVoices();if(!vs.length)return null;
 const want=gender==='female'?FEMALE_VOICE:MALE_VOICE;
 const notWant=gender==='female'?MALE_VOICE:FEMALE_VOICE;
 const tiers=[
  vs.filter(v=>(v.lang&&v.lang.toLowerCase().startsWith('hi'))||/hindi/i.test(v.name)),
  vs.filter(v=>v.lang&&v.lang.toLowerCase().endsWith('-in')),
  vs];
 for(const tier of tiers){
  const hit=tier.filter(v=>want.test(v.name)&&!notWant.test(v.name));
  if(hit.length)return hit[(idx||0)%hit.length];}
 const hi=hindiVoices();
 return hi.length?hi[(idx||0)%hi.length]:vs[0];
}
function hindiVoice(agent){
 const vp=voiceProfile(agent);
 if(vp.gender)return genderVoice(vp.gender,vp.voice_index);
 const vs=hindiVoices();if(!vs.length)return null;
 return vs[vp.voice_index%vs.length];
}
if('speechSynthesis' in window)speechSynthesis.onvoiceschanged=()=>{};
function speak(text,agent,done){
 pauseListen(); // bolte waqt mic band, awaaz wapas mic me nahi jayegi
 lastSpoken=text;lastSpokenAt=Date.now();
 setReaction(agent,text); // baat ke hisab se gussa/hasna/hairan/khush face
 let finished=false;
 const finish=()=>{if(finished)return;finished=true;speaking=false;setTile(agent,'','🟢 Ready');
  const rt=tileOf(agent);
  if(rt&&rt.dataset.reaction&&rt.dataset.reaction!=='normal'){
   clearTimeout(reactionTimers[agent]);
   reactionTimers[agent]=setTimeout(()=>{rt.dataset.reaction='normal';
    const ico=rt.querySelector('.reaction-ico');if(ico)ico.textContent='';},2500);}
  lastSpokenAt=Date.now();
  if(done)done();
  if(talkMode){setStatus('🎤 Sun raha hoon — bolo (band karna ho to Sunna Band Karo dabao)');scheduleRestart(700);}
  else if(!done)setStatus('Agent ka jawab ho gaya.');};
 if(!('speechSynthesis' in window)){finish();return;}
 const clean=text.replace(/[*#_`>]/g,'').slice(0,600);
 const u=new SpeechSynthesisUtterance(clean);
 const vp=voiceProfile(agent);
 u.lang='hi-IN';const v=hindiVoice(agent);if(v)u.voice=v;
 u.pitch=vp.pitch;u.rate=vp.rate;
 speaking=true;setTile(agent,'speaking','🔊 Bol raha hai');
 const t=tileOf(agent);
 setStatus('🔊 '+(t?t.dataset.label:'Agent')+' bol raha hai (pitch '+vp.pitch+', speed '+vp.rate+')...');
 u.onend=u.onerror=finish;
 // Chrome Android bug: bina user-gesture ke (polling se) TTS kabhi shuru hi
 // nahi hota aur onend bhi nahi aata — speaking hamesha true reh jata tha aur
 // Maki ka jawab kabhi bolta hi nahi tha. Watchdog: samay par finish karo,
 // aur resume() se paused awaaz jagao.
 const watchdog=setTimeout(()=>{try{speechSynthesis.cancel();}catch(e){}finish();},
  Math.min(30000,4000+clean.length*110));
 const origFinish=finish;
 u.onend=u.onerror=()=>{clearTimeout(watchdog);origFinish();};
 try{speechSynthesis.resume();}catch(e){}
 speechSynthesis.speak(u);
 try{speechSynthesis.resume();}catch(e){}
}
function startListen(){
 if(!SR){setStatus('Is browser me voice nahi chalegi. Chrome me kholo.');talkMode=false;syncTalkBtn();return;}
 if(listening||speaking||sendingVoice)return;
 wantListen=true;
 rec=new SR();rec.lang='hi-IN';rec.interimResults=true;rec.continuous=true;
 rec.maxAlternatives=1;
 rec.onresult=e=>{recFails=0;
  for(let i=e.resultIndex;i<e.results.length;i++){
   const res=e.results[i];
   if(res.isFinal){heardFinal+=' '+res[0].transcript;heardInterim='';}
   else heardInterim=res[0].transcript;}
  box.value=heardText();
  if(heardText())armSilence();}; // chhoti chuppi par band nahi, 3s baad bhejo
 rec.onerror=e=>{
  const wasListening=listening;resetMicUI();
  if(e.error==='not-allowed'||e.error==='service-not-allowed'){
   talkMode=false;wantListen=false;syncTalkBtn();
   setStatus('Pehli baar mic permission ke liye ek tap lagega — "Ek Tap: Sunna Shuru Karo" dabao aur Allow karo. Uske baad room khulte hi khud sunega.');return;}
  // no-speech/aborted/network: buffer rakho, khud restart karo
  if((talkMode||wantListen)&&!speaking&&!sendingVoice){
   recFails++;scheduleRestart(Math.min(3000,500*recFails));}};
 rec.onend=()=>{resetMicUI();
  // Chrome khud ruk gaya ho to baat khoye bina phir sunna shuru karo;
  // bhejna silence timer se hoga, aadhi baat nahi jayegi.
  if((talkMode||wantListen)&&!speaking&&!sendingVoice)scheduleRestart(400);};
 listening=true;
 document.querySelector('.tile.boss').classList.add('listening');
 $('st-visal').textContent='🎤 Bol raha hai';
 setStatus('🎤 Sun raha hoon — aaram se poori baat bolo, chup hote hi jawab aayega...');
 try{rec.start();}catch(e){resetMicUI();scheduleRestart(600);}
}
function syncTalkBtn(){$('talk').classList.toggle('on',talkMode);
 $('talk').textContent=talkMode?'⏹️ Sunna Band Karo':'🎤 Ek Tap: Sunna Shuru Karo';}
// Sirf ek hi button: sunte waqt band karne ka. Band ho ya pehli baar
// permission atke, to wahi button ek tap se phir shuru kar deta hai.
$('talk').onclick=()=>{talkMode=!talkMode;syncTalkBtn();
 if(talkMode){setStatus('🎤 Sun raha hoon — bolo, jawab ke baad mic khud sunne lagega.');startListen();}
 else{wantListen=false;heardFinal='';heardInterim='';pauseListen();
  if('speechSynthesis' in window)speechSynthesis.cancel();speaking=false;
  clearTiles('speaking');setStatus('⏹️ Sunna band ho gaya. Phir baat karni ho to ek tap se shuru karo.');}};
function sendAgent(message,agentOverride){
 const agent0=agentOverride||$('agent').value;
 if(agent0==='maki'){selectTile('maki',false);return askMaki(message);}
 return new Promise(async resolve=>{
 let agent=agentOverride||$('agent').value;
 if(agentOverride)selectTile(agent,false);
 const opt=$('agent').querySelector('option[value="'+agent+'"]');
 const agentName=opt?opt.textContent:agent;
 setReaction('',message); // Visal ke face par bhi uski baat ka reaction
 add('Visal: '+message,'me');setStatus(agentName+' soch raha hai...');
 setTile(agent,'thinking','🤔 Soch raha hai');
 let reply;
 try{
  const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({message,history,memory:adamMemory,conversation:adamConversation,custom_agents:Object.keys(customAgents).map(n=>({name:n,role:customAgents[n],emoji:(cloudAgentMeta[n]||{}).emoji,voice:(cloudAgentMeta[n]||{}).voice})),agent:agent,
    route_by_name:!agentOverride,
    agent_prompt:agent.startsWith('custom:')?(customAgents[agent.slice(7)]||''):''})});
  const d=await r.json();reply=d.reply||d.error||'Kuch gadbad hui.';saveMemory(d.memory);saveConversation(d.conversation);
  if(d.thumbnail&&(d.created_thumbnail||d.thumbnail.id!==currentThumbId))showThumbnail(d.thumbnail,'Thumbnail agent ne banaya');
  else if(d.video)showAiVideo(d.video,'agent ne banaya');
  if(d.routed_agent&&d.routed_agent!==agent){agent=d.routed_agent;selectTile(agent,false);
   setStatus('🎯 Naam suna — '+(d.agent_label||agent)+' pehle jawab dega.');}
  if(d.maki_queue)saveMakiQueue(d.maki_queue);
  applyCreatedAgents(d.custom_agents);
  if(d.created_agent){selectTile('custom:'+d.created_agent.name,false);
   setStatus('⭐ Adam ne naya agent bana diya: '+d.created_agent.name+' — tile jud gaya, awaaz alag hai.');}
 }catch(e){reply='Server se jawab nahi aaya. Net check karo.';}
 const finalOpt=$('agent').querySelector('option[value="'+agent+'"]');
 add((finalOpt?finalOpt.textContent:agentName)+': '+reply,'ai');
 history.push({role:'user',text:message},{role:'model',text:reply});
 history=history.slice(-12);
 if(api){try{api.executeCommand('sendChatMessage','🤖 '+agentName+': '+reply.slice(0,500));}catch(e){}}
 if(agent==='maki'){ // placeholder awaaz me nahi, asli jawab polling se bolega
  setStatus('🌸 Sawaal Maki ko gaya. Jawab aate hi yahi awaaz me sunega.');
  setTimeout(pollMaki,2000);resolve();return;}
 speak(reply,agent,resolve);
 });
}
// --- Maki bridge: sawaal queue me, asli Maki ka jawab awaaz me ---
let makiQueue=[],makiSeen=[];
try{makiQueue=JSON.parse(localStorage.getItem('makiQueue')||'[]');}catch(e){makiQueue=[];}
try{makiSeen=JSON.parse(localStorage.getItem('makiSeenRepliesV2')||'[]');}catch(e){makiSeen=[];}
function saveMakiQueue(q){if(Array.isArray(q)){makiQueue=q;localStorage.setItem('makiQueue',JSON.stringify(q));}}
function askMaki(message){
 return new Promise(async resolve=>{
  setReaction('',message);
  add('Visal → 🌸 Maki: '+message,'me');
  setTile('maki','thinking','⏳ Maki ko bheja, jawab aayega');
  setStatus('🌸 Sawaal asli Maki ko bhej raha hoon...');
  let reply='Visal, tumhara sawaal asli Maki ko bhej diya hai. Main room me live voice me nahi hoon, thodi der lagegi — jawab aate hi yahi meri awaaz me sunai dega.';
  try{
   const r=await fetch('/api/maki-queue',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({question:message,queue:makiQueue,conversation:adamConversation,memory:adamMemory,custom_agents:Object.keys(customAgents).map(n=>({name:n,role:customAgents[n],emoji:(cloudAgentMeta[n]||{}).emoji,voice:(cloudAgentMeta[n]||{}).voice}))})});
   const d=await r.json();
   if(d.error)reply=d.error;
   saveMakiQueue(d.queue);saveConversation(d.conversation);saveMemory(d.memory);applyCreatedAgents(d.custom_agents);
  }catch(e){reply='Server tak sawaal nahi gaya. Net check karke phir bhejo.';}
  // Placeholder awaaz me NAHI bolte — baar-baar wahi line sunai deti thi aur
  // woh TTS asli jawab wale polling ko rok deta tha. Sirf log/status.
  add('🌸 Maki: '+reply,'ai');
  setStatus('🌸 Sawaal Maki ko gaya. Jawab aate hi yahi log me dikhega aur awaaz me sunega.');
  history.push({role:'user',text:message},{role:'model',text:reply});history=history.slice(-12);
  resolve();
  setTimeout(pollMaki,2000);
 });
}
let makiPolling=false;
const makiSpeakQueue=[];
async function drainMakiSpeak(){
 while(makiSpeakQueue.length){
  if(speaking){await new Promise(r=>setTimeout(r,1000));continue;}
  const item=makiSpeakQueue.shift();
  setTile('maki','speaking','🔊 Maki bol rahi hai');
  await new Promise(res=>speak(item.reply,'maki',res));
 }
}
async function pollMaki(){
 // speaking par poll mat roko: jawab pehle log me dikhe, bolna queue se hoga.
 if(makiPolling)return;makiPolling=true;
 try{
  const r=await fetch('/api/maki-queue',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({queue:makiQueue,conversation:adamConversation,memory:adamMemory,custom_agents:Object.keys(customAgents).map(n=>({name:n,role:customAgents[n],emoji:(cloudAgentMeta[n]||{}).emoji,voice:(cloudAgentMeta[n]||{}).voice}))})});
  const d=await r.json();
  saveMakiQueue(d.queue);saveConversation(d.conversation);saveMemory(d.memory);
  // Bahar se (Maki API se) bana custom agent bhi bina refresh tile me aaye.
  applyCreatedAgents(d.custom_agents);
  for(const item of (d.queue||[])){
   if(item.status==='answered'&&item.reply&&!makiSeen.includes(item.id)){
    makiSeen.push(item.id);makiSeen=makiSeen.slice(-50);
    localStorage.setItem('makiSeenRepliesV2',JSON.stringify(makiSeen));
    add('🌸 Maki ka jawab: '+item.reply,'ai');
    setStatus('🌸 Maki ka jawab aa gaya — log me hai, awaaz me bhi sunega.');
    makiSpeakQueue.push(item);drainMakiSpeak();
   }
  }
  const pend=(d.queue||[]).filter(i=>i.status==='pending').length;
  if(pend)setTile('maki','thinking','⏳ '+pend+' sawaal Maki ke paas hai');
 }catch(e){}
 makiPolling=false;
}
setInterval(pollMaki,8000);setTimeout(pollMaki,1500);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollMaki();});
window.addEventListener('focus',pollMaki);
$('callmaki').onclick=()=>{
 selectTile('maki',false);
 const m=box.value.trim();
 if(m){box.value='';askMaki(m);return;}
 setStatus('🌸 Maki select ho gayi. Bas bolo ya neeche likho — sawaal asli Maki ko jayega, jawab thodi der me uski awaaz me aayega.');
 startListen();
};
$('send').onclick=()=>{const m=box.value.trim();if(!m)return;box.value='';sendAgent(m);};
// --- Sabse Update Lo: ek-ek karke har agent voice me update de ---
$('updateall').onclick=async()=>{
 const order=[['maki','Maki, team ka aaj ka update do.'],
  ['general','Sir ko adam ka aaj ka update do, meeting style me.'],
  ['instagram','Sir ko instagram ka aaj ka update do, meeting style me.'],
  ['youtube','Sir ko youtube ka aaj ka update do, meeting style me.'],
  ['thumbnail','Sir ko thumbnail ka aaj ka update do, meeting style me.'],
  ['editor','Sir ko editing ka aaj ka update do, meeting style me.']];
 $('updateall').disabled=true;setStatus('📋 Team update shuru...');
 try{const r=await fetch('/api/daily-update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({memory:adamMemory})});
  const d=await r.json();if(d.text)add('📋 Aaj ka update:\\n'+d.text,'ai');}catch(e){}
 for(const [agent,q] of order){await sendAgent(q,agent);}
 $('updateall').disabled=false;setStatus('✅ Team update poora ho gaya, Visal.');
 add('✅ Team update poora.','ai');
};
// --- Team Discussion: agents aapas me baat karein, ek dusre par react karke ---
// Neeche wale box me topic likho (khaali ho to aaj ka plan), button dabao:
// Adam, Instagram, YouTube, Thumbnail, Editor ek-ek karke apni alag awaaz me
// bolenge, bolne wale ka tile hara chamkega. Poori discussion save hoti hai.
$('discuss').onclick=async()=>{
 const topic=box.value.trim()||'aaj ki video ka plan';
 box.value='';
 $('discuss').disabled=true;
 add('🗣️ Team Discussion shuru — topic: '+topic,'ai');
 setStatus('🗣️ Team discussion ki script ban rahi hai...');
 let d=null;
 try{
  const r=await fetch('/api/discussion',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({topic,memory:adamMemory,conversation:adamConversation})});
  d=await r.json();
  if(d.error){add('🗣️ '+d.error,'ai');setStatus(d.error);}
 }catch(e){add('🗣️ Server se discussion nahi aayi. Net check karo.','ai');}
 if(d&&Array.isArray(d.script)){
  saveMemory(d.memory);saveConversation(d.conversation);
  for(const line of d.script){
   selectTile(line.agent,false);
   const reaction=setReaction(line.agent,line.text); // discussion me bhi face badlega
   if(reaction==='hasna'||reaction==='khush')
    d.script.forEach(other=>{if(other.agent!==line.agent)
     setReaction(other.agent,'',reaction==='hasna'?'hasna':'khush');});
   add(line.label+': '+line.text,'ai');
   history.push({role:'model',text:line.label+': '+line.text});
   await new Promise(res=>speak(line.text,line.agent,res));
  }
  history=history.slice(-12);
  add('✅ Team Discussion poori.','ai');
  setStatus('✅ Team Discussion poori ho gayi, Visal.');
 }
 $('discuss').disabled=false;
};
// --- Room khulte hi khud sunna shuru (call jaisa) ---
// Permission pehle se mili ho to bina tap chalega. Pehli baar browser
// permission rok de to upar wala button ek tap se shuru kar dega.
syncTalkBtn();
setStatus('🎤 Sun raha hoon — bas bolo, jiska naam loge woh jawab dega.');
startListen();
</script></main></body></html>"""


INTRO_PAGE = """<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Adam — Galaxy Voice Intro</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:#03040d;color:#eef2ff;overflow-x:hidden}
#stars{position:fixed;inset:0;width:100%;height:100%;z-index:0}
main{position:relative;z-index:1;max-width:720px;margin:auto;padding:22px 16px 40px;text-align:center}
h1{letter-spacing:.35em;margin:8px 0 2px;font-size:42px;text-shadow:0 0 24px #7c5cff}
.sub{color:#b9c4ff;letter-spacing:.18em;text-transform:uppercase;font-size:12px}
.orbwrap{position:relative;width:250px;height:250px;margin:26px auto}
.ring{position:absolute;inset:0;border:1px solid rgba(150,170,255,.45);border-radius:50%;animation:spin 14s linear infinite}
.ring.r2{inset:22px;border-style:dashed;animation-duration:9s;animation-direction:reverse}
.ring.r3{inset:-16px;border-color:rgba(245,179,1,.35);animation-duration:22s}
#orb{position:absolute;inset:48px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff,#9fd8ff 18%,#7c5cff 48%,#160b3d 78%);box-shadow:0 0 55px #7c5cff,0 0 120px rgba(80,160,255,.65);transition:transform .08s,box-shadow .2s;animation:breathe 3.2s ease-in-out infinite}
#orb.speaking{box-shadow:0 0 80px #f5b301,0 0 150px rgba(245,179,1,.75)}
@keyframes spin{to{transform:rotate(360deg)}}@keyframes breathe{50%{filter:brightness(1.25)}}
.card{background:rgba(12,16,38,.82);border:1px solid rgba(150,170,255,.35);border-radius:18px;padding:16px;margin:14px 0;text-align:left;backdrop-filter:blur(6px)}
button{width:100%;padding:15px;border:0;border-radius:13px;background:linear-gradient(90deg,#7c5cff,#2456a6);color:#fff;font-size:17px;font-weight:800;margin:6px 0}
button.gold{background:linear-gradient(90deg,#f5b301,#ff7a18);color:#1a1200}
button:disabled{opacity:.45}.row{display:flex;gap:10px}.row button{flex:1}
.step{display:flex;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid rgba(255,255,255,.09)}
.step:last-child{border:0}.dot{width:28px;height:28px;border-radius:50%;background:#26305e;display:grid;place-items:center;flex:0 0 28px}
.step.done .dot{background:#2e9e5b}.step small{color:#aeb9e8;display:block}
#bar{height:12px;background:#1b2347;border-radius:99px;overflow:hidden}#fill{height:100%;width:0;background:linear-gradient(90deg,#2e9e5b,#f5b301);transition:width .4s}
#level{height:14px;background:#1b2347;border-radius:99px;overflow:hidden}#lfill{height:100%;width:0;background:#57d9ff}
input[type=range]{width:100%}label{color:#cdd6ff}small{color:#aeb9e8}#status{min-height:24px;color:#9fd6ae;font-weight:700}
.honest{border-color:rgba(245,179,1,.6);color:#ffe2a0}
a{color:#f5b301;font-weight:800}
</style></head><body>
<canvas id="stars"></canvas>
<main>
<div class="sub">Visal Cloud Team</div><h1>ADAM</h1>
<div class="sub">Galaxy Voice Intro &amp; Calibration</div>
<div class="orbwrap"><div class="ring r3"></div><div class="ring"></div><div class="ring r2"></div><div id="orb"></div></div>
<p id="status">Taiyaar ho, Sir? Pehle intro suno, phir awaaz set karte hain.</p>
<button id="intro" class="gold">✨ Adam Ka Intro Suno</button>
<div class="card">
<b>🎚️ Voice Calibration</b> <small id="pct">0%</small>
<div id="bar"><div id="fill"></div></div>
<div class="step" id="s1"><div class="dot">1</div><div><b>Mic check</b><small>Permission do aur kuch bolo, neeche level hilega</small></div></div>
<div id="level"><div id="lfill"></div></div>
<div class="step" id="s2"><div class="dot">2</div><div><b>Wake line bolo</b><small>“Adam, suno” bolo — Adam tumhari awaaz pehchanega</small></div></div>
<div class="step" id="s3"><div class="dot">3</div><div><b>Adam ki awaaz set karo</b><small>Neeche pitch/speed badal kar test suno, setting save ho jayegi</small></div></div>
<div class="step" id="s4"><div class="dot">4</div><div><b>Meeting me jao</b><small>Team Update Meeting room khulega</small></div></div>
<button id="micbtn">🎤 Step 1: Mic Check Karo</button>
<button id="wakebtn">🗣️ Step 2: “Adam, suno” Bolo</button>
<label>Adam ki awaaz — pitch <span id="pv"></span></label>
<input id="pitch" type="range" min="0.5" max="1.5" step="0.05">
<label>Bolne ki speed <span id="rv"></span></label>
<input id="rate" type="range" min="0.7" max="1.3" step="0.05">
<button id="voicetest">🔊 Step 3: Awaaz Test Karo</button>
<a href="/room"><button id="goroom" class="gold">🎥 Step 4: Team Meeting Room Jao</button></a>
</div>
<div class="card honest"><b>Sach baat:</b> Adam tumhare phone ya PC ko control nahi karta, aur bina approval upload/post/paisa wala kaam nahi karta. Ye page sirf uski awaaz aur mic set karne ke liye hai. Password/OTP kabhi mat bolna.</div>
<p><a href="/">← Adam chat par wapas</a></p>
</main>
<script>
const $=id=>document.getElementById(id),orb=$('orb');
const cv=$('stars'),ctx=cv.getContext('2d');let stars=[];
function size(){cv.width=innerWidth;cv.height=innerHeight;stars=Array.from({length:220},()=>({x:Math.random()*cv.width,y:Math.random()*cv.height,r:Math.random()*1.7+.3,p:Math.random()*6.28}));}
size();addEventListener('resize',size);
(function draw(t){ctx.clearRect(0,0,cv.width,cv.height);
 const g=ctx.createRadialGradient(cv.width/2,cv.height*.32,40,cv.width/2,cv.height*.32,cv.width*.75);
 g.addColorStop(0,'rgba(90,60,220,.35)');g.addColorStop(.55,'rgba(20,40,120,.16)');g.addColorStop(1,'rgba(0,0,0,0)');
 ctx.fillStyle=g;ctx.fillRect(0,0,cv.width,cv.height);
 for(const s of stars){ctx.globalAlpha=.45+.55*Math.abs(Math.sin(t/900+s.p));ctx.fillStyle='#dfe8ff';ctx.beginPath();ctx.arc(s.x,s.y,s.r,0,6.29);ctx.fill();}
 ctx.globalAlpha=1;requestAnimationFrame(draw);})(0);
let saved={};try{saved=JSON.parse(localStorage.getItem('adamVoice')||'{}');}catch(e){}
$('pitch').value=saved.pitch||0.95;$('rate').value=saved.rate||1;
function labels(){$('pv').textContent=$('pitch').value;$('rv').textContent=$('rate').value;
 localStorage.setItem('adamVoice',JSON.stringify({pitch:+$('pitch').value,rate:+$('rate').value}));}
$('pitch').oninput=labels;$('rate').oninput=labels;labels();
const done={};
function mark(id){done[id]=1;$(id).classList.add('done');$(id).querySelector('.dot').textContent='✓';
 const n=Object.keys(done).length;$('fill').style.width=(n*25)+'%';$('pct').textContent=(n*25)+'%';
 if(n===4)$('status').textContent='✅ Calibration poora, Sir. Ab meeting room me chalo.';}
function speak(text,after){if(!('speechSynthesis' in window)){$('status').textContent='Is browser me awaaz nahi hai, Chrome use karo.';return;}
 speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='hi-IN';
 u.pitch=+$('pitch').value;u.rate=+$('rate').value;
 const v=speechSynthesis.getVoices().find(v=>v.lang&&v.lang.startsWith('hi'));if(v)u.voice=v;
 u.onstart=()=>orb.classList.add('speaking');u.onend=()=>{orb.classList.remove('speaking');if(after)after();};
 speechSynthesis.speak(u);}
$('intro').onclick=()=>{$('status').textContent='Adam bol raha hai...';
 speak('Namaste Visal Sir. Main Adam hoon, aapki cloud team ka agent. Maki meri boss hai, aur mere neeche Instagram, YouTube, Thumbnail aur Editor agent kaam karte hain. Aap bolo, main sununga. Aap update maango, team awaaz me jawab degi. Chaliye Sir, pehle meri awaaz set kar lete hain.');};
$('micbtn').onclick=async()=>{try{
 const stream=await navigator.mediaDevices.getUserMedia({audio:true});
 const ac=new (window.AudioContext||window.webkitAudioContext)();
 const an=ac.createAnalyser();an.fftSize=256;ac.createMediaStreamSource(stream).connect(an);
 const data=new Uint8Array(an.frequencyBinCount);let peak=0;const t0=Date.now();
 $('status').textContent='🎤 Mic on hai, kuch bolo...';
 (function tick(){an.getByteFrequencyData(data);const avg=data.reduce((a,b)=>a+b,0)/data.length;
  peak=Math.max(peak,avg);$('lfill').style.width=Math.min(100,avg*2.2)+'%';
  orb.style.transform='scale('+(1+Math.min(.22,avg/260))+')';
  if(Date.now()-t0<4500)requestAnimationFrame(tick);
  else{stream.getTracks().forEach(t=>t.stop());ac.close();orb.style.transform='';
   if(peak>4){mark('s1');$('status').textContent='✅ Mic sahi hai, Sir. Ab “Adam, suno” bolo.';}
   else $('status').textContent='Awaaz bahut kam aayi. Mic ke paas bolkar phir try karo.';}})();
 }catch(e){$('status').textContent='Mic permission nahi mili. Chrome me Allow dabao.';}};
$('wakebtn').onclick=()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR){$('status').textContent='Voice pehchan ke liye Chrome chahiye.';return;}
 const r=new SR();r.lang='hi-IN';r.interimResults=false;$('status').textContent='Sun raha hoon... “Adam, suno” bolo.';
 r.onresult=e=>{const t=e.results[0][0].transcript;$('status').textContent='Suna: “'+t+'”';
  if(/adam|आदम|एडम/i.test(t)){mark('s2');speak('Ji Sir, main sun raha hoon.');}
  else $('status').textContent='“Adam” sunai nahi diya, ek baar phir bolo.';};
 r.onerror=()=>{$('status').textContent='Sun nahi paya, phir try karo.';};r.start();};
$('voicetest').onclick=()=>{mark('s3');speak('Sir, meri awaaz ab aisi lagegi. Pitch aur speed badal kar apni pasand set kar lo, setting isi phone me save ho gayi hai.');};
$('goroom').onclick=()=>mark('s4');
</script></main></body></html>"""


def personalities_page():
    """Team personalities ka dramatic boot/intro screen (reel ke kaam ka).

    Screen poori kaali, phir ek-ek personality glow/particles ke saath
    zoom-in hoti hai: Maki, Adam, Video Editor, Quality Checker,
    Trend Scout, Community Dost, aur sabse aakhir me sabse shaant
    dramatic entry Ayanokoji (overseer) ki. Naam bade aksharon me, boot line
    typewriter style, bolte time waveform. Naam/voice abhi demo hai —
    final Visal voice sunkar decide karega.
    """
    chips = []
    for i, p in enumerate(PERSONALITIES):
        chips.append(
            f'<button type="button" class="chip" data-i="{i}" '
            f'style="--c:{p["color"]}">'
            f'<span class="chip-face">{p["emoji"]}</span>'
            f'<span class="chip-name">{html_lib.escape(p["name"])}</span>'
            f'<span class="chip-boot">{html_lib.escape(p["boot"])}</span>'
            + (f'<span class="chip-look">'
               f'{html_lib.escape(p["look"])}</span>'
               if p.get("look") else "")
            + f'<span class="chip-voice">Demo voice: '
            f'{html_lib.escape(p["voice"]["label"])}</span></button>')
    lines = json.dumps(
        [{"name": p["name"], "emoji": p["emoji"], "color": p["color"],
          "boot": p["boot"], "role": p["role_line"],
          "catch": p["catchphrase"], "intro": p["intro"],
          "look": p.get("look", ""),
          "voice": p["voice"]} for p in PERSONALITIES],
        ensure_ascii=False)
    return """<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Team Personalities — Visal ki AI Team</title>
<style>
*{box-sizing:border-box}
body{font-family:system-ui,sans-serif;margin:0;color:#fff;background:#000;min-height:100vh;overflow-x:hidden}
main{max-width:560px;margin:auto;padding:14px 14px 28px;text-align:center}
h1{font-size:15px;letter-spacing:4px;margin:6px 0 2px;color:#d6ccff}
small{color:#9d94c7}
#stage{position:relative;border-radius:28px;min-height:64vh;margin:14px 0;
display:flex;flex-direction:column;align-items:center;justify-content:center;
padding:30px 18px;overflow:hidden;background:#000;
border:1px solid #221a45;transition:opacity .35s ease}
#stage.black{opacity:0}
#glow{position:absolute;inset:-30%;pointer-events:none;opacity:.55;
background:radial-gradient(circle at 50% 42%,var(--c,#7c3aed) 0%,transparent 55%);
filter:blur(46px);transition:background .5s}
.particle{position:absolute;border-radius:50%;background:var(--c,#fff);
opacity:0;pointer-events:none;animation:rise linear infinite}
@keyframes rise{0%{transform:translateY(24px) scale(.6);opacity:0}
25%{opacity:.9}100%{transform:translateY(-46vh) scale(1.15);opacity:0}}
#ringwrap{position:relative;width:196px;height:196px;margin:6px 0 4px}
#ring{position:absolute;inset:0;border-radius:50%;
background:conic-gradient(from 0deg,transparent 0 12%,var(--c) 32%,#fff 50%,var(--c) 68%,transparent 88% 100%);
animation:spin 3.2s linear infinite;
-webkit-mask:radial-gradient(farthest-side,transparent calc(100% - 7px),#000 calc(100% - 6px));
mask:radial-gradient(farthest-side,transparent calc(100% - 7px),#000 calc(100% - 6px));
filter:drop-shadow(0 0 22px var(--c))}
#ring2{position:absolute;inset:14px;border-radius:50%;border:2px dashed var(--c);
opacity:.55;animation:spinr 9s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes spinr{to{transform:rotate(-360deg)}}
#face{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
font-size:96px;filter:drop-shadow(0 0 26px var(--c))}
#stage.enter #ringwrap{animation:zoomin .75s cubic-bezier(.2,1.6,.35,1) both}
#stage.enter #pname{animation:slam .6s .18s cubic-bezier(.2,1.8,.35,1) both}
#stage.enter #prole,#stage.enter #pcatch{animation:fadeup .55s .45s ease both}
@keyframes zoomin{0%{transform:scale(.25) translateY(70px);opacity:0}
60%{opacity:1}100%{transform:scale(1) translateY(0);opacity:1}}
@keyframes slam{0%{transform:scale(2.4);opacity:0;letter-spacing:26px}
100%{transform:scale(1);opacity:1;letter-spacing:5px}}
@keyframes fadeup{from{transform:translateY(16px);opacity:0}to{transform:none;opacity:1}}
#boot{font-family:ui-monospace,monospace;letter-spacing:4px;font-weight:800;
color:var(--c);font-size:16px;min-height:22px;text-shadow:0 0 14px var(--c)}
#boot::after{content:"▌";animation:blink .7s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
#pname{margin:4px 0 2px;font-size:clamp(34px,10vw,52px);font-weight:900;
text-transform:uppercase;letter-spacing:5px;line-height:1.05;
text-shadow:0 0 26px var(--c),0 2px 0 #000}
#prole{color:#cfc6ff;margin:2px 0;font-size:15px}
#pcatch{font-size:20px;font-weight:800;color:var(--c);margin:6px 0 2px;
text-shadow:0 0 16px var(--c)}
#wave{display:flex;gap:4px;align-items:center;height:44px;margin:10px 0 2px}
#wave i{width:5px;height:8px;border-radius:99px;background:var(--c);
box-shadow:0 0 10px var(--c);transition:height .15s}
#wave.speaking i{animation:bar .55s ease-in-out infinite alternate}
@keyframes bar{from{height:7px}to{height:42px}}
#subtitle{margin:4px 6px 0;color:#efeaff;font-size:17px;line-height:1.45;min-height:50px}
#play{width:100%;padding:16px;border:0;border-radius:999px;font-size:18px;font-weight:900;
color:#fff;background:linear-gradient(90deg,#db2777,#7c3aed,#0891b2);cursor:pointer;
box-shadow:0 0 26px #7c3aed88}
#stop{width:100%;padding:11px;margin-top:9px;border:1px solid #4c3d99;border-radius:999px;
font-size:15px;font-weight:700;color:#d6ccff;background:#120a2e;cursor:pointer;display:none}
#chips{display:grid;grid-template-columns:repeat(3,1fr);gap:9px;margin:16px 0 4px}
.chip{border:2px solid #2b2160;border-radius:18px;padding:12px 6px;background:#070313;
color:#fff;cursor:pointer;opacity:.45;transition:all .35s;font-family:inherit}
.chip .chip-face{display:block;font-size:34px;filter:drop-shadow(0 0 10px var(--c))}
.chip-name{display:block;font-weight:800;font-size:13px;margin:3px 0 1px}
.chip-boot{display:block;font-family:ui-monospace,monospace;font-size:8.5px;
letter-spacing:1px;color:var(--c);font-weight:700}
.chip-voice{display:block;font-size:10px;color:#9d94c7;margin-top:4px;line-height:1.3}
.chip-look{display:block;font-size:10px;color:#cbd5e1;margin-top:4px;line-height:1.35}
#plook{color:#cbd5e1;margin:2px 8px;font-size:13.5px;line-height:1.45}
.chip.active{opacity:1;border-color:var(--c);transform:scale(1.05);
box-shadow:0 0 22px var(--c)}
.chip.done{opacity:.95;border-color:var(--c)}
a{color:#f472b6}
@media (prefers-reduced-motion:reduce){*{animation-duration:.01s!important;animation-iteration-count:1!important}}
</style></head><body><main>
<h1>✨ VISAL KI AI TEAM ✨</h1>
<small>Har member ka apna rang, boot line aur andaaz. Naam aur voice abhi demo hai — final Visal decide karega. Password nahi hai.</small>
<section id="stage" style="--c:#7c3aed">
<div id="glow"></div>
<div id="boot">SYSTEM BOOT...</div>
<div id="ringwrap"><div id="ring"></div><div id="ring2"></div><div id="face">☁️</div></div>
<h2 id="pname">AI TEAM</h2>
<p id="prole">Intro chalao, ek-ek karke sab aayenge</p>
<p id="pcatch"></p>
<p id="plook"></p>
<div id="wave"></div>
<p id="subtitle"></p>
</section>
<button id="play" type="button">▶️ Intro Chalao (awaaz ke saath)</button>
<button id="stop" type="button">⏹️ Roko</button>
<div id="chips">
""" + "\n".join(chips) + """
</div>
<p><small>Kisi card par tap karo, sirf wahi personality bolegi.<br>
<a href="/room">👥 Team Room kholo</a> • <a href="/">☁️ Cloud AI chat</a></small></p>
<script>
const LINES=""" + lines + """;
const $=id=>document.getElementById(id);
const stage=$('stage'),wave=$('wave');
for(let i=0;i<24;i++){const b=document.createElement('i');
 b.style.animationDelay=(i%8)*0.07+'s';wave.appendChild(b);}
for(let i=0;i<26;i++){const p=document.createElement('span');
 p.className='particle';const sz=3+Math.random()*5;
 p.style.width=p.style.height=sz+'px';
 p.style.left=(Math.random()*96)+'%';p.style.bottom=(Math.random()*30)+'%';
 p.style.animationDuration=(2.6+Math.random()*3.4)+'s';
 p.style.animationDelay=(Math.random()*3)+'s';stage.appendChild(p);}
// Ladki ki awaaz ladki ki, ladke ki ladke ki: device ki Hindi/Indian
// voices me sahi gender wali chuno, na mile to pitch se farak pakka.
const FEMALE_VOICE=/female|woman|zira|aria|jenny|michelle|sara|priya|heera|kalpana|swara|neha|ananya|kavita|veena|lekha|sangeeta|google हिन्दी|google hindi/i;
const MALE_VOICE=/\\bmale\\b|\\bman\\b|david|daniel|rishi|hemant|ravi|arjun|kabir|madhur|prabhat|james|christopher|eric|guy|ryan|george|thomas/i;
function genderVoice(gender,idx){
 if(!('speechSynthesis' in window))return null;
 const vs=speechSynthesis.getVoices();if(!vs.length)return null;
 const want=gender==='female'?FEMALE_VOICE:MALE_VOICE;
 const notWant=gender==='female'?MALE_VOICE:FEMALE_VOICE;
 const tiers=[
  vs.filter(v=>(v.lang&&v.lang.toLowerCase().startsWith('hi'))||/hindi/i.test(v.name)),
  vs.filter(v=>v.lang&&v.lang.toLowerCase().endsWith('-in')),vs];
 for(const tier of tiers){
  const hit=tier.filter(v=>want.test(v.name)&&!notWant.test(v.name));
  if(hit.length)return hit[(idx||0)%hit.length];}
 const hi=tiers[0].length?tiers[0]:tiers[1];
 return hi.length?hi[(idx||0)%hi.length]:vs[0];
}
if('speechSynthesis' in window)speechSynthesis.onvoiceschanged=()=>{};
let playing=false,timers=[];
function later(fn,ms){timers.push(setTimeout(fn,ms));}
function stopAll(){
 playing=false;timers.forEach(clearTimeout);timers=[];
 if('speechSynthesis' in window)speechSynthesis.cancel();
 wave.classList.remove('speaking');stage.classList.remove('black');
 $('stop').style.display='none';$('play').textContent='▶️ Intro Chalao (awaaz ke saath)';}
function typeBoot(text,done){
 const el=$('boot');el.textContent='';let i=0;
 const tick=()=>{if(!playing)return;
  el.textContent=text.slice(0,++i);
  if(i<text.length)later(tick,46);else if(done)later(done,260);};
 tick();}
function show(i,done){
 const l=LINES[i];
 stage.classList.add('black');           // pehle poori kaali screen
 later(()=>{
  if(!playing)return;
  stage.style.setProperty('--c',l.color);
  $('face').textContent=l.emoji;
  $('pname').textContent=l.name;
  $('prole').textContent=l.role;
  $('pcatch').textContent='“'+l.catch+'”';
  $('plook').textContent=l.look||'';
  $('subtitle').textContent='';
  document.querySelectorAll('.chip').forEach((c,j)=>{
   c.classList.toggle('active',j===i);});
  stage.classList.remove('black','enter');void stage.offsetWidth;
  stage.classList.add('enter');            // glow ke saath zoom-in entry
  typeBoot(l.boot,()=>{
   $('subtitle').textContent=l.intro;
   if(!('speechSynthesis' in window)){later(done,3200);return;}
   const u=new SpeechSynthesisUtterance(l.intro);u.lang='hi-IN';
   const v=genderVoice(l.voice.gender,i);if(v)u.voice=v;
   u.pitch=l.voice.pitch;u.rate=l.voice.rate;
   let ended=false;const fin=()=>{if(ended||!playing)return;ended=true;
    wave.classList.remove('speaking');
    document.querySelectorAll('.chip')[i].classList.add('done');
    later(done,650);};
   u.onend=u.onerror=fin;
   wave.classList.add('speaking');
   try{speechSynthesis.resume();}catch(e){}
   speechSynthesis.speak(u);
   later(fin,Math.min(26000,5000+l.intro.length*130)); // watchdog
  });
 },420);}
function playFrom(i){
 stopAll();playing=true;
 $('stop').style.display='block';$('play').textContent='🔁 Intro Phir Se Chalao';
 document.querySelectorAll('.chip').forEach(c=>c.classList.remove('done','active'));
 const step=j=>{
  if(!playing)return;
  if(j>=LINES.length){
   stage.style.setProperty('--c','#facc15');
   $('boot').textContent='ALL SYSTEMS ONLINE';
   $('face').textContent='🏆';$('pname').textContent='TEAM READY!';
   $('prole').textContent='Maki • Adam • Video Editor • Quality Checker • Trend Scout • Community Dost • Ayanokoji';
   $('plook').textContent='';
   $('pcatch').textContent='“Kaam ready, tension khatam!”';
   $('subtitle').textContent='Visal ki AI team hazir hai, Sir!';
   stage.classList.remove('enter');void stage.offsetWidth;
   stage.classList.add('enter');
   playing=false;$('stop').style.display='none';return;}
  show(j,()=>step(j+1));};
 step(i);}
$('play').onclick=()=>playFrom(0);
$('stop').onclick=stopAll;
document.querySelectorAll('.chip').forEach(c=>{
 c.onclick=()=>{const i=+c.dataset.i;stopAll();playing=true;
  $('stop').style.display='block';
  show(i,()=>{playing=false;$('stop').style.display='none';});};});
</script></main></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _room_video_file(self, parsed):
        vid = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
        meta, data = room_video_bytes(vid)
        if not meta:
            return self._json(404, {"error": "Screen par abhi koi AI "
                                             "video nahi hai. Editor ko "
                                             "bolo: video banao."})
        start, end = 0, len(data) - 1
        range_header = self.headers.get("Range", "")
        m = re.match(r"bytes=(\d*)-(\d*)$", range_header.strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else end
            else:  # suffix range: aakhri N bytes
                start = max(0, len(data) - int(m.group(2)))
            end = min(end, len(data) - 1)
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range",
                                 f"bytes */{len(data)}")
                self.end_headers()
                return
            body = data[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range",
                             f"bytes {start}-{end}/{len(data)}")
        else:
            body = data
            self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/room-video/latest":
            # Room polling: nayi AI video bani ho to screen par aa jaye.
            self._json(200, {"video": room_video_meta(),
                             "thumbnail": room_thumbnail_meta()})
        elif parsed.path == "/api/room-video/file":
            self._room_video_file(parsed)
        elif parsed.path == "/api/room-thumbnail/latest":
            # Room polling: naya cover bana ho to screen par dikh jaye.
            self._json(200, {"thumbnail": room_thumbnail_meta(),
                             "video": room_video_meta()})
        elif parsed.path == "/api/room-thumbnail/file":
            oid = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
            meta, data = room_thumbnail_bytes(oid)
            if not meta:
                return self._json(404, {"error": "Screen par abhi koi "
                                                 "cover nahi hai. "
                                                 "Thumbnail ko bolo: "
                                                 "cover banao."})
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        elif parsed.path == "/jaguar":
            body = jaguar_page.PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path in ("/pc", "/pc.html"):
            body = pc_page.PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path in ("/dashboard", "/dashboard.html"):
            body = dashboard_page.PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == "/api/jaguar/agents":
            self._json(200, jaguar_page.BRAIN)
        elif parsed.path == "/api/personalities":
            self._json(200, {"personalities": PERSONALITIES})
        elif parsed.path == "/api/agent-data":
            # Maki ke liye: ek agent ka data/memory/conversation.
            agent = urllib.parse.parse_qs(parsed.query).get(
                "agent", ["general"])[0]
            self._json(200, agent_data(agent))
        elif parsed.path == "/api/agents-data":
            # Maki ke liye: saare agents ka data ek saath.
            self._json(200, all_agents_data())
        elif parsed.path == "/api/maki-queue":
            # Asli Maki ke liye: pending sawaal + pichhli baaton ka context.
            self._json(200, maki_queue_data())
        elif parsed.path == "/api/jarvis/photo":
            # Maki Dekho: latest camera photo, sirf sahi gupt code par.
            # Photo ka public link nahi hai; bina code 401.
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai: "
                                        "server par JARVIS_BRIDGE_CODE set nahi hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            photo = jarvis_bridge.latest_photo()
            if not photo:
                return self._json(404, {"error": "Abhi koi photo nahi hai. "
                                        "Visal ne camera on nahi kiya hoga."})
            body = photo["data"]
            self.send_response(200)
            self.send_header("Content-Type", photo["content_type"])
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Photo-At", str(photo["at"]))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path in ("/api/jarvis/video-meta",
                             "/api/jarvis/video-thumb",
                             "/api/jarvis/video-file",
                             "/api/jarvis/screen-frame",
                             "/api/jarvis/security-sync"):
            # Video Maki ko bhejo / Maki Dekho Screen: sirf gupt code
            # par, public link nahi. Video/screen sirf Visal ke khud
            # bhejne/chalu karne par aati hai, remote se kabhi nahi.
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            if parsed.path == "/api/jarvis/video-meta":
                meta = jarvis_bridge.video_meta()
                if not meta:
                    return self._json(404, {"error": "Abhi koi video nahi aayi."})
                return self._json(200, meta)
            if parsed.path == "/api/jarvis/screen-frame":
                frame = jarvis_bridge.latest_screen()
                if not frame:
                    return self._json(404, {"error": "Abhi koi screen frame nahi hai. Visal ne Maki Dekho Screen on nahi kiya hoga."})
                body, ctype, at = frame["data"], frame["content_type"], frame["at"]
            else:
                video = jarvis_bridge.latest_video()
                if parsed.path == "/api/jarvis/video-thumb":
                    if not video or not video.get("thumb"):
                        return self._json(404, {"error": "Video ka thumbnail nahi hai."})
                    body, ctype, at = video["thumb"], "image/jpeg", video["at"]
                else:
                    if not video or not video.get("file"):
                        return self._json(404, {"error": "Poori video nahi bheji gayi, sirf detail/thumbnail hai."})
                    body = video["file"]
                    ctype = video.get("file_type") or "video/mp4"
                    at = video["at"]
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-At", str(at))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path in ("/api/jarvis/poll", "/api/jarvis/status"):
            # Maki <-> Jarvis bridge: bina sahi gupt code kuch nahi.
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai: "
                                        "server par JARVIS_BRIDGE_CODE set nahi hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            if parsed.path == "/api/jarvis/poll":
                self._json(200, {"command": jarvis_bridge.poll()})
            else:
                self._json(200, jarvis_bridge.status())
        elif self.path == "/health":
            self._json(200, {"ok": True, "demo": not bool(GEMINI_API_KEY),
                             "model": GEMINI_MODEL, "agents": sorted(AGENTS),
                             "ffmpeg": bool(shutil.which("ffmpeg")),
                             "voice": "browser-hi-IN room auto-listen (room khulte hi mic khud sunta hai, Bolo button nahi, sirf Sunna Band Karo; pehli baar permission ke liye ek tap lag sakta hai; agent bolte waqt mic band, jawab ke baad khud sunta hai)", "group_room": "/room", "intro": "/intro (galaxy voice calibration, PC control nahi)",
                             "meeting": "galaxy-studio theme (Visal + saare 16 agents ke bade alag face wale tiles: Maki,Adam,Instagram,YouTube,Thumbnail,Story,Scene,Editor,Clipping,Freelance,Trading,Audience,Trend,Upload,Upload Manager,Jobs Scout + Adam ke banaye custom; bolte time munh animation + gussa/hasna/hairan/khush/dukhi/pyaar/soch/dar/thaka/sharm reactions, discussion me bhi)",
                             "search": "duckduckgo+bing-free", "jobs_scout": "Jobs Scout Agent meeting tile+face+alag awaaz; freelance jobs search se source ke saath, scam/deposit reject, bid/apply permission bina nahi",
                             "autonomous": "half (sujhav only, approval bina upload nahi)",
                             "adam_inbox": len(_inbox), "memory_items": len(_memory),
                             "agent_voices": AGENT_VOICES,
                             "conversation_items": len(_conversation),
                             "created_agents": list(_created_agents),
                             "auto_create": "Adam command par naya agent khud banata hai (tile+voice+role)",
                             "agent_data": "/api/agent-data?agent=instagram | /api/agents-data",
                             "maki_bridge": "/api/maki-queue (sawaal+context) | /api/maki-reply (jawab, room Maki ki awaaz me bolega; real-time nahi, thoda delay)",
                             "maki_pending": sum(1 for i in _maki_queue if i["status"] == "pending"),
                             "memory": "har baat save: server + phone browser (secret save nahi hota)",
                             "daily_update": "/api/daily-update (bina AI call, free)",
                             "discussion": "/api/discussion (Team Discussion: Adam,Instagram,YouTube,Thumbnail,Editor aapas me react karke bole, ek Gemini call)",
                             "video_screen": "/room screen: AI ki apni render hui draft video bina link daale khud chalti hai (link wala section hata diya); POST /api/room-video/render ya chat me 'Editor, video banao'; polling GET /api/room-video/latest, file GET /api/room-video/file",
                             "room_video": room_video_meta(),
                             "thumbnail_screen": "/room screen: Thumbnail agent ke 3 cover options bina link daale khud dikhte hain; POST /api/room-thumbnail/render ya chat me 'Thumbnail, cover banao'; polling GET /api/room-thumbnail/latest, file GET /api/room-thumbnail/file",
                             "room_thumbnail": room_thumbnail_meta(),
                             "personalities": "/personalities (Maki gulabi, Adam neela ADAM ONLINE, Video Editor narangi, Quality Checker laal, Trend Scout teal, Community Dost baingani, Ayanokoji neela-grey overseer AYANOKOJI ONLINE — boot line, catchphrase, emotion wala aapas ka dialogue; API /api/personalities)",
                             "jaguar": "/jaguar (6 agents: Risk, Coding, Research, Navigator, Knowledge, Developer)",
                             "jarvis_bridge": {"enabled": jarvis_bridge.enabled(), "endpoints": "POST /api/jarvis/command | GET /api/jarvis/poll | POST /api/jarvis/result | POST /api/jarvis/voice (suna command sirf likha text, recording nahi) | POST /api/jarvis/event (phone ki halchal lagatar: kaun sa app khula hai, screen on/off, battery, naya app, security, danger, har minute heartbeat, maki_connect) | GET /api/jarvis/status | POST /api/jarvis/photo (Visal ke on kiye camera ki latest photo, sirf ek rehti hai) | GET /api/jarvis/photo (wahi latest photo, sirf code par, public link nahi); sab par X-Jarvis-Code header, bina sahi code 401"}, "used_today": _state["count"], "daily_cap": DAILY_CAP})
        elif self.path in ("/personalities", "/personalities.html"):
            body = personalities_page().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path in ("/intro", "/intro.html", "/maya"):
            body = INTRO_PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path in ("/room", "/room.html"):
            body = ROOM_PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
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
        # Asli ffmpeg render: draft MP4 download + wahi video room ki
        # screen par bhi lag jati hai (polling se khud dikhegi).
        # Upload yahan nahi hota.
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "draft.mp4")
                video_pipeline.render_video(plan["scenes"], out)
                with open(out, "rb") as fh:
                    body = fh.read()
        except RuntimeError as e:
            return self._json(501, {"error": str(e)})
        meta = store_room_video(
            body, title=str(data.get("title", ""))[:120]
            or plan["upload"]["title"], agent="editor",
            scenes=len(plan["scenes"]))
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Disposition",
                         'attachment; filename="cloud-video-draft.mp4"')
        self.send_header("X-Room-Video-Id", meta["id"])
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = min(int(self.headers.get("Content-Length", 0)), 65536)
        return json.loads(self.rfile.read(length) or b"{}")

    def do_POST(self):
        if self.path not in ("/api/chat", "/api/video-plan", "/api/render",
                             "/api/search", "/api/think", "/api/inbox",
                             "/api/memory", "/api/daily-update",
                             "/api/agent-data", "/api/agents-data",
                             "/api/create-agent", "/api/maki-queue",
                             "/api/maki-reply", "/api/discussion",
                             "/api/room-video/render", "/api/room-thumbnail/render",
                             "/api/jaguar/ask", "/api/jarvis/command",
                             "/api/jarvis/result", "/api/jarvis/voice",
                             "/api/jarvis/event", "/api/jarvis/photo",
                             "/api/jarvis/video-meta", "/api/jarvis/video-file",
                             "/api/jarvis/screen-frame",
                             "/api/jarvis/security-sync",
                             "/api/jarvis/maki-chat"):
            return self._json(404, {"error": "Page nahi mila."})
        if self.path == "/api/jarvis/photo":
            # Maki Dekho camera photo: raw JPEG body, JSON nahi.
            # Har ~5 second me ek photo aati hai, isliye aam rate
            # limit se pehle, lekin gupt code ki jaanch sabse pehle.
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai: "
                                        "server par JARVIS_BRIDGE_CODE set nahi hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            try:
                length = int(self.headers.get("Content-Length", 0))
            except Exception:
                length = 0
            if length <= 0 or length > jarvis_bridge.MAX_PHOTO_BYTES:
                return self._json(400, {"error": "Photo ka size sahi nahi hai."})
            raw = self.rfile.read(length)
            if not jarvis_bridge.add_photo(raw):
                return self._json(400, {"error": "Photo JPEG nahi lagi, save nahi hui."})
            return self._json(200, {"saved": True,
                                    "photo": jarvis_bridge.photo_meta()})
        if self.path in ("/api/jarvis/video-meta", "/api/jarvis/video-file",
                         "/api/jarvis/screen-frame"):
            # Video/screen upload: gupt code sabse pehle. Sirf Visal
            # ke khud chunne/confirm karne par app bhejta hai.
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            try:
                length = int(self.headers.get("Content-Length", 0))
            except Exception:
                length = 0
            limit = (jarvis_bridge.MAX_VIDEO_BYTES
                     if self.path == "/api/jarvis/video-file" else 900000)
            if length <= 0 or length > limit:
                return self._json(400, {"error": "Size hadh se zyada hai."})
            raw = self.rfile.read(length)
            if self.path == "/api/jarvis/screen-frame":
                if not jarvis_bridge.add_screen_frame(raw):
                    return self._json(400, {"error": "Screen frame JPEG nahi laga."})
                return self._json(200, {"saved": True,
                                        "screen": jarvis_bridge.screen_meta()})
            if self.path == "/api/jarvis/video-file":
                ctype = self.headers.get("Content-Type", "video/mp4")
                if not jarvis_bridge.add_video_file(raw, ctype):
                    return self._json(400, {"error": "Video save nahi hui."})
                return self._json(200, {"saved": True,
                                        "video": jarvis_bridge.video_meta()})
            try:
                import base64 as _b64
                data = json.loads(raw or b"{}")
                thumb = None
                if data.get("thumb_b64"):
                    thumb = _b64.b64decode(data["thumb_b64"])
            except Exception:
                return self._json(400, {"error": "Galat data aaya."})
            if not jarvis_bridge.add_video_meta(data, thumb):
                return self._json(400, {"error": "Video detail save nahi hui."})
            return self._json(200, {"saved": True,
                                    "video": jarvis_bridge.video_meta()})
        # Jarvis ke sahi-code wale post aam 20/minute hadh me nahi
        # atkenge; unki apni hadh jarvis_bridge.rate_ok hai, jo
        # code jaanch ke baad lagti hai (neeche).
        if self.path not in ("/api/jarvis/command", "/api/jarvis/result",
                             "/api/jarvis/voice", "/api/jarvis/event",
                             "/api/jarvis/security-sync",
                             "/api/jarvis/maki-chat") \
                and not rate_ok(self.client_address[0]):
            return self._json(429, {"error": "Bahut tez bhej rahe ho, 1 minute ruko."})
        try:
            data = self._read_json()
        except Exception:
            return self._json(400, {"error": "Galat data aaya."})
        if self.path == "/api/jaguar/ask":
            task = str(data.get("task", "")).strip()[:4000]
            if not task:
                return self._json(400, {"error": "task khaali hai"})
            if not daily_count_ok():
                return self._json(429, {"error": "Aaj ki limit poori ho gayi, kal try karo."})
            _state["count"] += 1
            return self._json(200, jaguar_page.jaguar_ask(task))
        if self.path in ("/api/jarvis/command", "/api/jarvis/result",
                         "/api/jarvis/voice", "/api/jarvis/event",
                         "/api/jarvis/security-sync",
                         "/api/jarvis/maki-chat"):
            # Maki command bhejti hai / Jarvis result aur suna hua voice
            # command likha hua text bankar bhejta hai (recording nahi).
            if not jarvis_bridge.enabled():
                return self._json(503, {"error": "Jarvis bridge band hai: "
                                        "server par JARVIS_BRIDGE_CODE set nahi hai."})
            if not jarvis_bridge.auth_ok(self.headers.get("X-Jarvis-Code", "")):
                return self._json(401, {"error": "Gupt code galat hai."})
            if not jarvis_bridge.rate_ok(self.client_address[0]):
                return self._json(429, {"error": "Jarvis ki hadh bhar gayi hai, 1 minute ruko."})
            if self.path == "/api/jarvis/command":
                cmd, why = jarvis_bridge.add_command(data)
                if cmd is None:
                    return self._json(400, {"error": why})
                return self._json(200, {"queued": cmd})
            if self.path == "/api/jarvis/result":
                if not jarvis_bridge.add_result(data):
                    return self._json(400, {"error": "result me id nahi hai"})
                return self._json(200, {"saved": True})
            if self.path == "/api/jarvis/event":
                if not jarvis_bridge.add_event(data):
                    return self._json(400, {"error": "event galat hai"})
                return self._json(200, {"saved": True})
            if self.path == "/api/jarvis/security-sync":
                receipt, why = jarvis_bridge.add_security_sync(data)
                if receipt is None:
                    return self._json(400, {"error": why})
                return self._json(200, receipt)
            if self.path == "/api/jarvis/maki-chat":
                # Jarvis app se seedhi baat (v4.0): sawaal asli Maki ki
                # queue me bhi jata hai, aur server brain Maki ke andaaz
                # me turant jawab deta hai taaki app khud bol sake.
                text = str(data.get("text", "")).strip()[:1000]
                if not text:
                    return self._json(400, {"error": "text khaali hai"})
                queued = queue_maki_question("[Jarvis app] " + text)
                jarvis_bridge.add_voice_text("[MAKI SAWAL] " + text)
                reply = ""
                if GEMINI_API_KEY and daily_count_ok():
                    _state["count"] += 1
                    try:
                        reply = _gemini_text(
                            "Tum Maki ho, Visal ki dost aur team ki main. "
                            "Jarvis app se baat ho rahi hai. Short, pyaari, "
                            "sweet Roman Hindi me jawab do, lecture nahi, "
                            "robotic nahi. 2-3 chhoti line. Jo confirm na "
                            "ho wo ho gaya mat bolo. Paisa/upload/login par "
                            "Visal ki permission bina aage mat badho.",
                            text, max_tokens=220)
                    except Exception:
                        reply = ""
                if not reply:
                    reply = ("Visal, tumhari baat mujh tak pahunch gayi hai. "
                             "Abhi turant jawab wala brain nahi chala, "
                             "sawaal asli Maki ki queue me hai, jawab "
                             "aate hi main bol dungi.")
                turn = record_conversation("maki", text)
                turn["reply"] = _clean_turn_text(reply, strict=False)
                return self._json(200, {"reply": reply[:600],
                                        "queued": queued,
                                        "brain": bool(GEMINI_API_KEY)})
            if not jarvis_bridge.add_voice_text(data.get("text", "")):
                return self._json(400, {"error": "voice text khaali hai"})
            return self._json(200, {"saved": True})
        if APP_PASSWORD and data.get("password") != APP_PASSWORD:
            return self._json(401, {"error": "App password galat hai."})
        if self.path in ("/api/video-plan", "/api/render"):
            return self._video(data, render=self.path == "/api/render")
        if self.path == "/api/room-video/render":
            # Editor/AI video banakar seedha room screen par lagata hai.
            script = str(data.get("script", ""))[:8000].strip()
            topic = str(data.get("topic", ""))[:500].strip()
            if _SECRET_RE.search(script + " " + topic):
                return self._json(400, {"error": "Isme password/OTP/"
                                        "secret jaisi cheez hai, video "
                                        "nahi banega."})
            if not script:
                script = script_from_message(
                    topic or "Editor, video banao",
                    str(data.get("title", ""))[:120])
            try:
                meta, plan = render_room_video(
                    script, title=str(data.get("title", ""))[:200]
                    or topic[:120],
                    agent=str(data.get("agent", "editor"))[:60],
                    platform=str(data.get("platform", "youtube"))[:30],
                    channel=str(data.get("channel", ""))[:80])
            except (ValueError, RuntimeError) as e:
                return self._json(501, {"error": "Video render fail: "
                                        + str(e)[:200],
                                        "video": room_video_meta()})
            return self._json(200, {
                "video": meta, "scenes": plan["scenes"],
                "reply": "Sir, video banakar room ki screen par laga "
                         "diya hai — bina link daale wahi chalega. "
                         "Ye caption-card draft hai, final anime/clip "
                         "nahi, upload bhi nahi hua."})
        if self.path == "/api/room-thumbnail/render":
            # Thumbnail agent cover banakar seedha room screen par lagata hai.
            title = str(data.get("title", ""))[:120].strip()
            topic = str(data.get("topic", ""))[:500].strip()
            message = str(data.get("message", ""))[:1000].strip()
            if _SECRET_RE.search(title + " " + topic + " " + message):
                return self._json(400, {"error": "Isme password/OTP/"
                                        "secret jaisi cheez hai, cover "
                                        "nahi banega."})
            if not title:
                title = thumbnail_title_from_message(
                    message or topic or "Thumbnail, cover banao")
            meta = make_room_thumbnail(
                title, agent=str(data.get("agent", "thumbnail"))[:60])
            return self._json(200, {
                "thumbnail": meta,
                "reply": "Sir, 3 cover options banakar room ki screen "
                         "par laga diye hain — bina link daale wahi "
                         "dikhenge. Ye design cover hain, photo wala "
                         "final thumbnail nahi, upload bhi nahi hua."})
        if self.path == "/api/search":
            query = str(data.get("query", "")).strip()
            if not query:
                return self._json(400, {"error": "Pehle search wala sawal likho."})
            return self._json(200, {"query": query,
                                    "results": search_duckduckgo(query)})
        if self.path == "/api/think":
            topic = str(data.get("topic", "")).strip()[:200] or None
            return self._json(200, {"item": adam_think(topic)})
        if self.path == "/api/inbox":
            return self._json(200, {"items": list(reversed(_inbox))})
        if self.path in ("/api/agent-data", "/api/agents-data"):
            # Phone ki copy sync karke Maki ko agent-wise data do.
            merge_memory(data.get("memory") or [])
            merge_conversation(data.get("conversation") or [])
            if self.path == "/api/agents-data":
                return self._json(200, all_agents_data())
            return self._json(200, agent_data(data.get("agent", "general")))
        if self.path == "/api/memory":
            merge_memory(data.get("memory") or [])
            merge_conversation(data.get("conversation") or [])
            text = str(data.get("text", "")).strip()
            saved = remember(text, str(data.get("kind", "note"))[:20],
                             agent=str(data.get("agent", ""))[:60]) if text else None
            if text and saved is None:
                return self._json(400, {"error": "Ye baat memory me save nahi hogi, "
                                        "kyunki isme password/OTP/secret jaisi cheez hai.",
                                        "memory": list(_memory),
                                        "conversation": list(_conversation[-50:])})
            return self._json(200, {"memory": list(_memory), "saved": saved,
                                    "conversation": list(_conversation[-50:])})
        if self.path == "/api/create-agent":
            merge_created_agents(data.get("custom_agents") or [])
            made = maybe_create_agent_from_message(
                str(data.get("message", ""))[:1000]) or create_agent(
                data.get("name", ""), data.get("role", ""),
                emoji=str(data.get("emoji", "⭐"))[:4])
            if not made:
                return self._json(400, {"error": "Agent nahi bana. Naam/kaam saaf likho, secret mat likho."})
            return self._json(200, {"created_agent": made,
                                    "custom_agents": list(_created_agents.values())})
        if self.path == "/api/maki-queue":
            # Room se sawaal queue karo / phone ki copy sync karke jawab lo.
            merge_memory(data.get("memory") or [])
            merge_conversation(data.get("conversation") or [])
            merge_maki_queue(data.get("queue") or [])
            # Phone ke custom agents server par bachein (restart ke baad bhi
            # phone sync se wapas), aur jawab me server ke saare custom
            # agents jaayein taaki bahar se bana agent tile me dikhe.
            merge_created_agents(data.get("custom_agents") or [])
            question = str(data.get("question", "")).strip()
            queued = queue_maki_question(question) if question else None
            if question and queued is None:
                return self._json(400, {"error": "Ye sawaal Maki ko nahi "
                                        "jayega, kyunki isme password/OTP/"
                                        "secret jaisi cheez hai.",
                                        **maki_queue_data()})
            payload = maki_queue_data()
            payload["queued"] = queued
            return self._json(200, payload)
        if self.path == "/api/maki-reply":
            # Asli Maki ka jawab; room polling me uthakar awaaz me bolega.
            merge_maki_queue(data.get("queue") or [])
            item = answer_maki_question(
                str(data.get("reply", "")).strip(),
                qid=str(data.get("id", "")).strip()[:64])
            if item is None:
                return self._json(400, {"error": "Jawab khaali hai ya usme "
                                        "secret value hai, save nahi hua.",
                                        **maki_queue_data()})
            payload = maki_queue_data()
            payload["answered"] = item
            return self._json(200, payload)
        if self.path == "/api/discussion":
            # Team Discussion: ek topic, paanch agents, sirf ek Gemini call.
            merge_memory(data.get("memory") or [])
            merge_conversation(data.get("conversation") or [])
            result = team_discussion(str(data.get("topic", ""))[:200])
            if result is None:
                return self._json(400, {"error": "Is topic par discussion "
                                        "nahi hogi, kyunki isme password/"
                                        "OTP/secret jaisi cheez hai."})
            return self._json(200, result)
        if self.path == "/api/daily-update":
            merge_memory(data.get("memory") or [])
            merge_conversation(data.get("conversation") or [])
            return self._json(200, daily_update())
        message = str(data.get("message", "")).strip()
        if not message:
            return self._json(400, {"error": "Pehle kuch likho."})
        if len(message) > MAX_MESSAGE_CHARS:
            return self._json(400, {"error": "Message bahut lamba hai."})
        agent = str(data.get("agent", "general")).strip()[:60] or "general"
        merge_memory(data.get("memory") or [])
        merge_conversation(data.get("conversation") or [])
        merge_created_agents(data.get("custom_agents") or [])
        # Naam pehchano: Visal ne jiska naam liya, wohi pehle jawab dega.
        # Update-all jaise fixed-order kaam me client route_by_name band
        # bhejta hai, taaki kram na toote.
        routed_agent = None
        if data.get("route_by_name", True):
            named = detect_named_agent(message)
            if named and named != agent:
                routed_agent, agent = named, named
        if agent == "maki":
            # Maki tile = asli Maki ko sawaal, Gemini tile wala nakli jawab nahi.
            queued = queue_maki_question(message)
            if queued is None:
                return self._json(400, {"error": "Ye sawaal Maki ko nahi "
                                        "jayega, kyunki isme password/OTP/"
                                        "secret jaisi cheez hai.",
                                        "memory": list(_memory),
                                        "conversation": list(_conversation[-50:]),
                                        "maki_queue": list(_maki_queue)})
            return self._json(200, {"reply":
                "Visal, tumhara sawaal asli Maki ko bhej diya hai. Sach ye "
                "hai ki main room me live voice me nahi hoon, isliye thodi "
                "der lagegi — Maki ka jawab aate hi yahi, meri awaaz me, "
                "sunai dega. Tab tak Adam aur team se kaam chalao.",
                "demo": False, "queued": queued,
                "routed_agent": routed_agent or "maki",
                "agent_label": "Maki",
                "memory": list(_memory),
                "conversation": list(_conversation[-50:]),
                "maki_queue": list(_maki_queue),
                "custom_agents": list(_created_agents.values())})
        maybe_remember_from_message(message, agent=agent)
        # Har baat save: pehle Visal ki baat, jawab aate hi wahi turn poora.
        turn = record_conversation(agent, message)

        def finish(code, payload):
            turn["reply"] = _clean_turn_text(
                payload.get("reply") or payload.get("error") or "",
                strict=False)
            # Room screen: sirf AI ki render hui video chalti hai.
            # Isi jawab me video bana ho to payload me pehle se hai;
            # warna screen par lagi latest video bhej do, taaki room
            # use dikha sake. Link wala rasta hata diya gaya hai.
            payload.setdefault("video", room_video_meta())
            payload.setdefault("thumbnail", room_thumbnail_meta())
            payload["memory"] = list(_memory)
            payload["conversation"] = list(_conversation[-50:])
            payload["custom_agents"] = list(_created_agents.values())
            payload["routed_agent"] = routed_agent
            payload["agent"] = agent
            payload["agent_label"] = AGENT_LABELS.get(
                agent, agent.removeprefix("custom:"))
            return self._json(code, payload)

        if wants_thumbnail(message):
            # 'Thumbnail, cover banao' = asal cover, sirf baat nahi.
            # Bane hue 3 options screen par khud dikhenge.
            meta, reply = make_thumbnail_from_message(message, agent)
            return finish(200, {"reply": reply, "demo": False,
                                "thumbnail": meta,
                                "created_thumbnail": meta})
        if wants_ai_video(message):
            # 'Editor, video banao/dikhao' = asal render, sirf baat nahi.
            # Bani video screen par khud chalegi, link daalna nahi padega.
            meta, reply = make_ai_video_from_message(message, agent)
            return finish(200 if meta else 501,
                          {"reply": reply, "demo": False, "video": meta})
        made = maybe_create_agent_from_message(
            message, created_by=AGENT_LABELS.get(agent, "Adam"))
        if made:
            return finish(200, {"reply":
                f"Sir, ho gaya! Maine khud naya agent bana diya hai: "
                f"{made['emoji']} {made['name']}. Tile team me jud gaya hai, "
                f"awaaz bhi alag hai (pitch {made['voice']['pitch']}, "
                f"speed {made['voice']['rate']}). Kaam: {made['role'][:180]} "
                f"Ab uske tile par tap karke seedha usse baat karo.",
                "demo": False, "created_agent": made})
        if not daily_count_ok():
            return finish(429, {"error": "Aaj ki free limit khatam. Kal phir try karo, bill nahi banega."})
        if agent == "jobs_scout":
            # Jobs Scout bina search ke job nahi banayega — hamesha asal
            # search results ke saath jawab dega.
            search_results = search_duckduckgo(jobs_search_query(message))
        elif needs_search(message):
            search_results = search_duckduckgo(message)
        else:
            search_results = []
        _state["count"] += 1
        if not GEMINI_API_KEY:
            if search_results:
                return finish(200, {"reply": "Internet search mila:\n"
                                    + format_search(search_results),
                                    "demo": True, "sources": search_results})
            return finish(200, {"reply":
                "DEMO mode: tumne likha — " + message +
                "\n\nAbhi Gemini API key nahi lagi hai, isliye asli AI jawab nahi aaya. "
                "Key server ki secret setting me lagte hi main sach me jawab dunga.",
                "demo": True})
        try:
            reply = call_gemini(message, data.get("history") or [], agent,
                                str(data.get("agent_prompt", ""))[:500],
                                extra_context=format_search(search_results), memory=list(_memory))
        except urllib.error.HTTPError as e:
            return finish(502, {"error": f"Gemini ne mana kiya (code {e.code}). Key ya free limit check karo."})
        except Exception:
            return finish(502, {"error": "Gemini se jawab nahi aaya. Thodi der baad try karo."})
        finish(200, {"reply": reply or "Jawab khaali aaya, dobara try karo.",
                     "demo": False, "sources": search_results})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if os.environ.get("ADAM_AUTONOMOUS", "1") == "1":
        threading.Thread(target=_adam_loop, daemon=True).start()
    print(f"Cloud AI chal raha hai port {PORT} par "
          f"({'DEMO' if not GEMINI_API_KEY else 'Gemini live'} mode)")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
