#!/usr/bin/env python3
"""Script -> scenes -> ffmpeg editing -> upload plan.

Honest scope:
- Scene planner script ki har line ko ek visual scene se match karta hai
  (keyword based; Gemini live ho to chat agent isse aur behtar bana sakta hai).
- ffmpeg render abhi har scene ko rang-biranga caption card banata hai.
  Asli anime/clip file milte hi wahi scene order me clip lag jayegi —
  placeholder ko asli video mat samjho.
- Upload plan sirf plan hai. Asli upload Visal ki approval aur login ke
  bina kabhi nahi hota.
"""
import os
import re
import shlex
import shutil
import subprocess
import tempfile

MAX_SCENES = 12
MAX_TOTAL_SECONDS = 45
WIDTH, HEIGHT, FPS = 720, 1280, 30

# Line ke shabd -> kaisa visual dikhega. Pehla match jeet-ta hai.
VISUAL_RULES = [
    (("success", "safal", "jeet", "cheer", "taali", "bheed", "crowd"),
     "Bheed side me khadi taali baja rahi hai, hero beech me khush khada hai",
     "Slow zoom-in, hero center me"),
    (("ladki", "pyaar", "love", "dhokha", "chhod", "betrayal", "dil toot"),
     "Ladki peeche mud kar door ja rahi hai, hero akela khada dekhta hai",
     "Static wide shot, hero chhota frame me"),
    (("tsunami", "bhaag", "run", "mehnat", "rukna nahi", "speed"),
     "Hero tez bhaag raha hai, peeche badi lehar (tsunami) uth rahi hai",
     "Tracking shot, speed ramp"),
    (("maa", "mother", "mummy"),
     "Maa darwaze par khadi hai, hero diary me likh raha hai",
     "Soft light, slow push-in"),
    (("jeb", "paisa", "gareeb", "middle class", "khali"),
     "Hero khali jeb ulta karke dikhata hai, sheeshe ke saamne udaas hai",
     "Close-up jeb par, phir chehra"),
    (("push-up", "pushup", "push up", "exercise", "workout", "handstand"),
     "Hero exercise kar raha hai, rep count screen par badh raha hai",
     "Side angle, poora shareer frame me"),
    (("gir", "utha", "haar", "thak"),
     "Hero gira, phir uth kar khada ho gaya",
     "Low angle, uthne par slow-motion"),
    (("has", "mazak", "ignore", "akela"),
     "Log has kar nikal jate hain, hero chup-chaap kaam me laga hai",
     "Hero sharp focus, log blur"),
]
DEFAULT_VISUAL = ("Anime ladka apne kamre me mehnat kar raha hai, subah ki roshni",
                  "Medium shot, halka zoom")
SCENE_COLORS = ["0x1a2a6c", "0x3a1c5c", "0x0f4c3a", "0x6c1a1a",
                "0x14425c", "0x4c3a0f", "0x2a5c1a", "0x5c1442"]


def split_script(script):
    """Script ko scenes me todo. Har line/sentence = ek scene."""
    text = str(script or "").strip()
    if not text:
        return []
    lines = [ln.strip(" -•\t") for ln in text.splitlines() if ln.strip()]
    if len(lines) == 1:
        lines = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", lines[0]) if s.strip()]
    scenes = []
    for i, line in enumerate(lines[:MAX_SCENES]):
        low = line.lower()
        visual, camera = DEFAULT_VISUAL
        for keywords, vis, cam in VISUAL_RULES:
            if any(k in low for k in keywords):
                visual, camera = vis, cam
                break
        words = len(line.split())
        # Pehla scene hook hai: chhota aur tez. Baaki bolne ki speed se.
        duration = 2 if i == 0 else max(2, min(5, round(words / 2.2)))
        scenes.append({
            "scene": i + 1,
            "narration": line[:300],
            "visual": visual,
            "camera": camera,
            "on_screen_text": " ".join(line.split()[:6]).upper(),
            "duration_seconds": duration,
            "clip_file": f"scene{i + 1:02d}.mp4",
        })
    return scenes


def _font_file():
    for path in (os.environ.get("FONT_FILE", ""),
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
                 "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"):
        if path and os.path.exists(path):
            return path
    return ""


def build_ffmpeg_command(scenes, output_path, caption_files=None):
    """Caption-card render ka ffmpeg argv (shell string nahi — injection safe)."""
    scenes = list(scenes)[:MAX_SCENES]
    if not scenes:
        raise ValueError("Koi scene nahi hai.")
    total = sum(float(s["duration_seconds"]) for s in scenes)
    if total > MAX_TOTAL_SECONDS:
        raise ValueError(f"Video {MAX_TOTAL_SECONDS} second se lamba hai.")
    cmd = ["ffmpeg", "-y"]
    for i, s in enumerate(scenes):
        cmd += ["-f", "lavfi", "-i",
                f"color=c={SCENE_COLORS[i % len(SCENE_COLORS)]}"
                f":s={WIDTH}x{HEIGHT}:r={FPS}:d={float(s['duration_seconds'])}"]
    cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    font = _font_file()
    filters = []
    for i in range(len(scenes)):
        draw = ""
        if caption_files and i < len(caption_files):
            opts = [f"textfile='{caption_files[i]}'", "fontsize=44",
                    "fontcolor=white", "borderw=3", "bordercolor=black",
                    "x=(w-text_w)/2", "y=h-260", "line_spacing=10"]
            if font:
                opts.insert(0, f"fontfile='{font}'")
            draw = ",drawtext=" + ":".join(opts)
        filters.append(f"[{i}:v]format=yuv420p{draw}[v{i}]")
    concat_in = "".join(f"[v{i}]" for i in range(len(scenes)))
    filters.append(f"{concat_in}concat=n={len(scenes)}:v=1:a=0[vout]")
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", f"{len(scenes)}:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            str(output_path)]
    return cmd


def render_video(scenes, output_path):
    """Asli ffmpeg se vertical MP4 banao. ffmpeg na ho to saaf error."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("Is server par ffmpeg nahi hai, render nahi ho sakta.")
    with tempfile.TemporaryDirectory() as tmp:
        caption_files = []
        for i, s in enumerate(scenes):
            path = os.path.join(tmp, f"cap{i}.txt")
            # Caption ko 2 line me todo taaki screen se bahar na jaye.
            words = s.get("on_screen_text", "").split()
            half = (len(words) + 1) // 2
            text = " ".join(words[:half]) + ("\n" + " ".join(words[half:]) if words[half:] else "")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            caption_files.append(path)
        cmd = build_ffmpeg_command(scenes, output_path, caption_files)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError("ffmpeg render fail: " + proc.stderr[-400:])
    return output_path


def editing_plan(scenes):
    total = sum(s["duration_seconds"] for s in scenes)
    return {
        "format": f"{WIDTH}x{HEIGHT} vertical (9:16), {FPS}fps, kul ~{total} second",
        "steps": [
            "Pehle 2 second me payoff/hook dikhao, intro bilkul nahi.",
            "Har scene ki line usi scene ke visual par bolo — line aur scene match hona chahiye, generic cut nahi.",
            "Asli clip mile to scene01.mp4, scene02.mp4... naam se rakho, wahi order me judenge.",
            "Caption bade safed aksharon me neeche, original awaaz/song kabhi mat hatao.",
            "Aakhri scene pehle scene se jodo (loop) taaki video dobara chale.",
            "Upload se pehle Visal ko video dikhao, approval ke bina upload nahi.",
        ],
        "ffmpeg_command_example": shlex.join(
            build_ffmpeg_command(scenes, "output.mp4")) if scenes else "",
        "note": "Abhi render caption-card wala hai. Asli anime/clip lagne par hi final video banega.",
    }


def upload_plan(title, scenes, platform="youtube", channel=""):
    title = (str(title or "").strip() or
             (scenes[0]["on_screen_text"].title() if scenes else "Nayi Kahani"))
    hook = scenes[0]["narration"] if scenes else ""
    platform = str(platform or "youtube").lower()
    if "kahani" in channel.lower():
        when = "Aaj raat 8:00 baje IST (Kahani Fitness ka time)"
    elif "vice" in channel.lower():
        when = "Aaj raat 9:00 baje IST (VICE CITY X. ka time)"
    elif platform == "instagram":
        when = "Shaam 7:00 baje IST reel"
    else:
        when = "Raat 8:00 baje IST"
    tags = ["#shorts", "#motivation", "#middleclass", "#fitness", "#kahani"]
    if platform == "instagram":
        tags = ["#reels", "#motivation", "#fitness", "#gharparbody"]
    return {
        "platform": platform,
        "channel": channel or "(channel chuna nahi)",
        "title": title[:95],
        "description": (hook + "\n\nPoori kahani ke liye follow karo. "
                        "Tum bhi bina gym shuru kar sakte ho?\n" + " ".join(tags)),
        "hashtags": tags,
        "schedule": when,
        "checklist": [
            "Video Visal ko dikhaya aur approval mila",
            "Copyright check clear (song/awaaz apni ya permission wali)",
            "Not made for kids, bhasha Hindi set ki",
            "Title me hook pehle, hashtags har din naye",
            "Upload ke baad link Visal ko bheja",
        ],
        "approval_gate": "Ye sirf plan hai — asli upload approval aur login ke bina nahi hoga.",
    }


def make_video_plan(script, title="", platform="youtube", channel=""):
    scenes = split_script(script)
    if not scenes:
        raise ValueError("Pehle script likho, phir plan banega.")
    return {
        "scenes": scenes,
        "editing": editing_plan(scenes),
        "upload": upload_plan(title, scenes, platform, channel),
        "agents_used": ["scene", "editor", "upload_manager"],
    }
