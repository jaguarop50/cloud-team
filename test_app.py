import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import app
import video_pipeline


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps({"candidates": [{"content": {"parts": [
            {"text": "Namaste "}, {"text": "Visal!"}]}}]}).encode()


class TestGeminiCall(unittest.TestCase):
    def test_payload_and_reply(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            captured["payload"] = json.loads(req.data.decode())
            return FakeResponse()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            reply = app.call_gemini(
                "hello", [{"role": "user", "text": "pehle wala"}], "story")
        self.assertEqual(reply, "Namaste Visal!")
        self.assertIn(":generateContent", captured["url"])
        self.assertEqual(captured["headers"].get("X-goog-api-key"),
                         "test-key-not-real")
        roles = [c["role"] for c in captured["payload"]["contents"]]
        self.assertEqual(roles, ["user", "user"])
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("Story Agent", system)
        self.assertIn("OTP", system)
        self.assertIn("Sir", system)               # meeting style update
        self.assertIn("confirm nahi", system)      # jhootha number nahi

    def test_agents_present(self):
        for name in ("general", "maki", "instagram", "youtube",
                     "thumbnail", "story", "clipping", "freelance",
                     "trading", "audience", "upload", "trend",
                     "scene", "editor", "upload_manager", "jobs_scout"):
            self.assertIn(name, app.AGENTS)
        self.assertEqual(len(app.AGENTS), 16)

    def test_room_is_team_update_meeting(self):
        page = app.ROOM_PAGE
        self.assertIn("Team Update Meeting", page)
        for tile in ("Visal", "Maki", "Adam", "Instagram Agent",
                     "YouTube Agent", "Thumbnail Agent", "Editor Agent"):
            self.assertIn(tile, page)
        self.assertIn("data-agent", page)          # tile click = agent select
        self.assertIn("tile-status", page)         # har tile par status
        self.assertNotIn('id="pw"', page)          # room me password nahi

    def test_daily_cap(self):
        app._state["count"] = app.DAILY_CAP
        self.assertFalse(app.daily_count_ok())
        app._state["count"] = 0
        self.assertTrue(app.daily_count_ok())


class TestSearchAndAdam(unittest.TestCase):
    def test_duckduckgo_parse(self):
        page = ('<a class="result__a" href="//duckduckgo.com/l/?uddg='
                'https%3A%2F%2Fexample.com%2Ftrend">Trend Title</a>'
                '<a class="result__snippet">Snippet text hai</a>')

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return page.encode()

        with patch("urllib.request.urlopen", lambda req, timeout=0: Resp()):
            results = app.search_duckduckgo("trending shorts")
        self.assertEqual(results[0]["title"], "Trend Title")
        self.assertEqual(results[0]["url"], "https://example.com/trend")
        self.assertIn("Snippet", results[0]["snippet"])

    def test_needs_search(self):
        self.assertTrue(app.needs_search("latest trending kya hai, search karo"))
        self.assertFalse(app.needs_search("ek kahani sunao"))

    def test_adam_think_is_suggestion_only(self):
        with patch.object(app, "GEMINI_API_KEY", ""), \
                patch.object(app, "search_duckduckgo",
                             lambda q, n=5: [{"title": "T", "snippet": "S",
                                               "url": "https://example.com"}]):
            item = app.adam_think("test topic")
        self.assertIn("approval pending", item["status"])
        self.assertIn("koi upload/post nahi", item["status"])


SCRIPT = ("Sabne suna success ki kahani\n"
          "Ladki chhod kar chali gayi\n"
          "Phir bhi bana tsunami, mehnat rukegi nahi")


class TestVideoPipeline(unittest.TestCase):
    def test_script_to_matching_scenes(self):
        scenes = video_pipeline.split_script(SCRIPT)
        self.assertEqual(len(scenes), 3)
        self.assertIn("taali", scenes[0]["visual"])       # success -> bheed
        self.assertIn("door ja", scenes[1]["visual"])     # ladki -> door
        self.assertIn("bhaag", scenes[2]["visual"])       # tsunami -> bhaag
        self.assertEqual(scenes[0]["duration_seconds"], 2)  # hook chhota
        self.assertEqual(scenes[0]["clip_file"], "scene01.mp4")

    def test_empty_script_rejected(self):
        with self.assertRaises(ValueError):
            video_pipeline.make_video_plan("   ")

    def test_ffmpeg_command_is_argv_not_shell(self):
        scenes = video_pipeline.split_script("Hook; rm -rf / #bad\nDoosri line")
        cmd = video_pipeline.build_ffmpeg_command(scenes, "out.mp4")
        self.assertIsInstance(cmd, list)
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertNotIn("rm -rf", " ".join(cmd))  # script command me nahi ghusta
        self.assertIn("720x1280", " ".join(cmd))

    def test_upload_plan_has_approval_gate(self):
        plan = video_pipeline.make_video_plan(SCRIPT, channel="Kahani Fitness")
        self.assertEqual(plan["agents_used"], ["scene", "editor", "upload_manager"])
        self.assertIn("8:00", plan["upload"]["schedule"])
        self.assertIn("approval", plan["upload"]["approval_gate"])
        self.assertTrue(any("approval" in c for c in plan["upload"]["checklist"]))
        self.assertIn("ffmpeg", plan["editing"]["ffmpeg_command_example"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg nahi hai")
    def test_real_ffmpeg_render(self):
        scenes = video_pipeline.split_script(SCRIPT)
        for s in scenes:
            s["duration_seconds"] = 1
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "draft.mp4")
            video_pipeline.render_video(scenes, out)
            self.assertGreater(os.path.getsize(out), 10000)
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "stream=width,height,codec_type", "-of", "json", out],
                capture_output=True, text=True, check=True)
            streams = json.loads(probe.stdout)["streams"]
            video = [s for s in streams if s["codec_type"] == "video"][0]
            self.assertEqual((video["width"], video["height"]), (720, 1280))


if __name__ == "__main__":
    unittest.main()


class TestMemoryAndDailyUpdate(unittest.TestCase):
    def setUp(self):
        app._memory.clear()
        app._inbox.clear()

    def tearDown(self):
        app._memory.clear()
        app._inbox.clear()

    def test_memory_saves_and_dedupes(self):
        app.remember("Visal ko subah workout pasand hai")
        app.remember("Visal ko subah workout pasand hai")
        self.assertEqual(len(app._memory), 1)

    def test_secret_never_saved(self):
        self.assertIsNone(app.remember("mera password ye hai"))
        self.assertIsNone(app.remember("OTP 123456 yaad rakho"))
        self.assertEqual(app._memory, [])
        merged = app.merge_memory([{"text": "api key abc"}, {"text": "Day 2 reel banana hai"}])
        self.assertEqual([m["text"] for m in merged], ["Day 2 reel banana hai"])

    def test_yaad_rakho_auto_saves_task(self):
        item = app.maybe_remember_from_message("Yaad rakho, kal karna hai Day 2 reel")
        self.assertIsNotNone(item)
        self.assertEqual(item["kind"], "task")
        self.assertIsNone(app.maybe_remember_from_message("ek kahani sunao"))

    def test_memory_injected_into_gemini_system(self):
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["payload"] = json.loads(req.data.decode())
            return FakeResponse()

        mem = [{"text": "Visal ka target 10 million views hai", "kind": "note"}]
        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            app.call_gemini("mera target kya hai", [], "general", memory=mem)
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("10 million views", system)
        self.assertIn("handoff", system)          # team playbook
        self.assertIn("Adam", system)

    def test_daily_update_free_and_honest(self):
        app.remember("kal karna hai Day 2 reel", "task")
        before = app._state["count"]
        update = app.daily_update()
        self.assertEqual(app._state["count"], before)   # AI call kharch nahi
        self.assertIn("Kahani Fitness", update["text"])
        self.assertIn("VICE CITY X.", update["text"])
        self.assertIn("Day 2 reel", update["text"])
        self.assertIn("confirm nahi", update["text"])   # jhootha number nahi
        self.assertIn("koi upload/post nahi", update["status"])

    def test_agent_roles_are_sharp(self):
        self.assertIn("3 cover options", app.AGENTS["thumbnail"])
        self.assertIn("expert", app.AGENTS["freelance"])
        self.assertIn("basic kabhi nahi", app.AGENTS["freelance"])
        self.assertIn("paper", app.AGENTS["trading"])
        self.assertIn("WAIT", app.AGENTS["trading"])
        self.assertIn("team ko kaam baantna", app.AGENTS["general"])
        self.assertIn("handoff", app.TEAM_PLAYBOOK.lower())
        self.assertIn("rules check", app.AGENTS["clipping"])
        self.assertIn("next-part hook", app.AGENTS["story"])
        for role in app.AGENTS.values():
            self.assertGreater(len(role), 80)

    def test_pages_have_memory_and_daily_ui(self):
        self.assertIn("Aaj Ka Team Update", app.PAGE)
        self.assertIn("Adam Memory", app.PAGE)
        self.assertIn("adamMemory", app.PAGE)
        self.assertIn("adamMemory", app.ROOM_PAGE)
        self.assertIn("/api/daily-update", app.ROOM_PAGE)

class VoiceAndConversationTests(unittest.TestCase):
    def setUp(self):
        app._memory.clear()
        app._conversation.clear()

    def tearDown(self):
        app._memory.clear()
        app._conversation.clear()

    def test_every_agent_has_distinct_voice(self):
        self.assertEqual(set(app.AGENT_VOICES), set(app.AGENTS))
        pitches = [v["pitch"] for v in app.AGENT_VOICES.values()]
        rates = [v["rate"] for v in app.AGENT_VOICES.values()]
        self.assertEqual(len(set(pitches)), len(pitches))   # pitch sab alag
        self.assertEqual(len(set(rates)), len(rates))       # speed sab alag
        for page in (app.PAGE, app.ROOM_PAGE):
            self.assertIn("AGENT_VOICES", page)
            self.assertIn("u.pitch=vp.pitch", page)
            self.assertIn("u.rate=vp.rate", page)
            self.assertIn("adamConversation", page)

    def test_every_conversation_saved_per_agent(self):
        app.record_conversation("instagram", "reel ka hook batao", "Hook ye hai")
        app.record_conversation("youtube", "title batao", "Title ye hai")
        app.record_conversation("instagram", "caption bhi do", "Caption ye hai")
        data = app.agent_data("instagram")
        self.assertEqual(len(data["conversation"]), 2)
        self.assertEqual(data["label"], "Instagram Agent")
        self.assertEqual(data["voice"], app.AGENT_VOICES["instagram"])
        self.assertEqual(app.all_agents_data()["conversation_count"], 3)
        # Maki Adam se poochhe to prompt me pichli baatein jaati hain
        ctx = app.conversation_context()
        self.assertIn("reel ka hook batao", ctx)
        self.assertIn("Instagram Agent", ctx)

    def test_secret_conversation_not_saved(self):
        turn = app.record_conversation("general", "mera password ye hai", "ok")
        self.assertNotIn("password ye", turn["user"])
        self.assertIn("save nahi hui", turn["user"])

    def test_agent_reply_advice_not_redacted_but_value_is(self):
        turn = app.record_conversation(
            "general", "namaste", "Password/OTP kabhi mat bolna, API key bhi nahi")
        self.assertIn("kabhi mat bolna", turn["reply"])
        bad = app.record_conversation("general", "namaste", "api key: abc123xyz")
        self.assertIn("save nahi hui", bad["reply"])

    def test_conversation_merge_dedupes(self):
        app.record_conversation("general", "namaste", "namaste Sir")
        merged = app.merge_conversation(list(app._conversation))
        self.assertEqual(len(merged), 1)

    def test_memory_keeps_agent(self):
        app.remember("reel shaam ko daalna hai", "task", agent="instagram")
        app.remember("sabke liye note")
        data = app.agent_data("instagram")
        self.assertEqual(len(data["memory"]), 1)
        self.assertEqual(len(data["shared_memory"]), 1)

    def test_agent_data_endpoints_over_http(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        app.record_conversation("youtube", "Part 4 kab jayega", "Raat 8 baje")
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            with urllib.request.urlopen(
                    base + "/api/agent-data?agent=youtube", timeout=5) as r:
                data = json.loads(r.read())
            self.assertEqual(data["agent"], "youtube")
            self.assertEqual(data["conversation"][0]["user"],
                             "Part 4 kab jayega")
            with urllib.request.urlopen(base + "/api/agents-data",
                                        timeout=5) as r:
                all_data = json.loads(r.read())
            self.assertIn("instagram", all_data["agents"])
            self.assertEqual(all_data["conversation_count"], 1)
            # Chat ki har baat endpoint se wapas milti hai (demo mode)
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({"message": "thumbnail kaisa ho",
                                 "agent": "thumbnail"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""), \
                    urllib.request.urlopen(req, timeout=5) as r:
                chat = json.loads(r.read())
            self.assertEqual(chat["conversation"][-1]["agent"], "thumbnail")
            self.assertEqual(chat["conversation"][-1]["user"],
                             "thumbnail kaisa ho")
            self.assertTrue(chat["conversation"][-1]["reply"])
        finally:
            server.shutdown()


class IntroPageTests(unittest.TestCase):
    def test_galaxy_intro_calibration_honest(self):
        page = app.INTRO_PAGE
        self.assertIn("Galaxy Voice Intro", page)
        self.assertIn("Adam, suno", page)
        self.assertIn("getUserMedia", page)          # asli mic level
        self.assertIn("SpeechRecognition", page)     # wake line
        self.assertIn("adamVoice", page)             # pitch/speed save
        self.assertIn("control nahi karta", page)    # PC control ka jhooth nahi
        self.assertIn("/room", page)
        self.assertIn("/intro", app.PAGE)


class AutoCreateAgentTests(unittest.TestCase):
    def setUp(self):
        app._created_agents.clear()
        app._conversation.clear()
        app._memory.clear()

    def tearDown(self):
        app._created_agents.clear()
        app._conversation.clear()
        app._memory.clear()

    def test_adam_creates_trend_agent_on_command(self):
        made = app.maybe_create_agent_from_message(
            "Adam tum apne hisab se ek trend agent banao jo trend ko "
            "dhundh ke layega")
        self.assertEqual(made["name"], "Trend Scout Agent")
        self.assertEqual(made["emoji"], "📈")
        self.assertIn("internet search", made["role"])
        self.assertIn("dhundh ke layega", made["role"])
        # Awaaz baaki sab agents se alag
        pitches = {v["pitch"] for v in app.AGENT_VOICES.values()}
        rates = {v["rate"] for v in app.AGENT_VOICES.values()}
        self.assertNotIn(made["voice"]["pitch"], pitches)
        self.assertNotIn(made["voice"]["rate"], rates)
        # Dobara wahi command = wahi agent, duplicate nahi
        again = app.maybe_create_agent_from_message(
            "ek trend agent banao")
        self.assertEqual(again["name"], "Trend Scout Agent")
        self.assertEqual(len(app._created_agents), 1)
        # Normal baat par agent nahi banta
        self.assertIsNone(app.maybe_create_agent_from_message(
            "trend kya chal raha hai batao"))

    def test_created_agent_in_data_and_prompt(self):
        app.maybe_create_agent_from_message("ek caption agent banao")
        data = app.agent_data("custom:Caption Agent")
        self.assertEqual(data["label"], "Caption Agent")
        self.assertIsNotNone(data["voice"])
        self.assertIn("Caption Agent", data["role"])
        all_data = app.all_agents_data()
        self.assertIn("custom:Caption Agent", all_data["agents"])
        self.assertEqual(len(all_data["created_agents"]), 1)
        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["payload"] = json.loads(req.data.decode())
            return FakeResponse()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            app.call_gemini("caption do", [], "custom:Caption Agent")
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("Caption Agent", system)
        self.assertIn("Adam ne tumhe khud banaya", system)

    def test_chat_command_creates_agent_over_http(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({
                    "message": "Adam, apne hisab se ek trend agent banao "
                               "jo trend dhundh ke layega",
                    "agent": "general"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""), \
                    urllib.request.urlopen(req, timeout=5) as r:
                chat = json.loads(r.read())
            self.assertEqual(chat["created_agent"]["name"],
                             "Trend Scout Agent")
            self.assertIn("khud naya agent bana diya", chat["reply"])
            self.assertEqual(len(chat["custom_agents"]), 1)
            # Pages me tile/voice auto-jodne wala code hai
            for page in (app.PAGE, app.ROOM_PAGE):
                self.assertIn("applyCreatedAgents", page)
                self.assertIn("cloudAgentMeta", page)
                self.assertIn("created_agent", page)
            self.assertIn("Adam ne banaya", app.ROOM_PAGE)
        finally:
            server.shutdown()


class AdamKhudKaamTests(unittest.TestCase):
    """Visal ki shikayat: Adam order par 'Maki sambhal legi' bolkar taal
    deta tha. Ab Adam khud sochta/plan/karta hai, sirf bade kaam par
    permission maangta hai."""

    def test_adam_prompt_khud_sochta_plan_karta(self):
        role = app.AGENTS["general"]
        self.assertIn("KHUD sochna", role)
        self.assertIn("KHUD plan", role)
        self.assertIn("karke dikhana", role)
        self.assertIn("'Maki sambhal legi'", role)      # mana hai, saaf likha
        self.assertIn("KABHI mat bolo", role)
        self.assertIn("Sirf teen bade step", role)
        self.assertIn("permission kabhi mat maango", role)
        for big in ("upload/post", "paisa", "login"):
            self.assertIn(big, role)
        # Playbook har agent par lagta hai: taalna mana, permission sirf bade par
        self.assertIn("kaam taalna nahi", app.TEAM_PLAYBOOK)
        self.assertIn("khud karke dikhao", app.TEAM_PLAYBOOK)
        self.assertIn("Sirf upload/post", app.TEAM_PLAYBOOK)
        self.assertIn("khud kya socha", app.MEETING_STYLE)

    def test_deflection_reply_clean_hoti_hai(self):
        cases = [
            "Sir, Maki boss sab sambhal rahi hai, aap batao agla kaam kya hai?",
            "Maki boss iska schedule dekh legi. Main caption ready karta hoon.",
            "Sir, agent banane ka kaam Maki boss ko bol deta hoon.",
            "Maki boss iska script draft karwa deti hain. Title main deta hoon.",
            "Maki hi sambhalegi, tension mat lo Sir, plan main deta hoon.",
            "Sir, ye Maki ka kaam hai, main script likh deta hoon.",
            "माकी संभाल लेगी, आप चिंता मत करो, स्क्रिप्ट मैं तैयार करता हूँ।",
        ]
        for raw in cases:
            cleaned = app.clean_deflection(raw)
            self.assertNotIn("sambhal rahi", cleaned, raw)
            self.assertNotIn("dekh legi", cleaned, raw)
            self.assertNotIn("bol deta hoon", cleaned, raw)
            self.assertNotIn("karwa deti", cleaned, raw)
            self.assertNotIn("sambhalegi", cleaned, raw)
            self.assertNotIn("Maki ka kaam", cleaned, raw)
            self.assertNotIn("संभाल लेगी", cleaned, raw)
            self.assertIn("khud", cleaned, raw)

    def test_sach_baat_aur_permission_waali_baat_rehti_hai(self):
        # Hierarchy ki sach baat nahi hat ti
        ok = "Maki meri boss hai. Main khud plan banata hoon, script ready hai."
        self.assertEqual(app.clean_deflection(ok), ok)
        # Bade kaam par permission maangna sahi hai, woh nahi hat ta
        perm = ("Sir, video main ready kar deta hoon. Upload se pehle "
                "aapki permission chahiye.")
        self.assertEqual(app.clean_deflection(perm), perm)

    def test_poora_jawab_taalna_ho_to_khud_plan(self):
        cleaned = app.clean_deflection("Maki sambhal legi.")
        self.assertIn("main khud sambhalta hoon", cleaned)
        self.assertIn("Mera plan", cleaned)
        self.assertIn("permission", cleaned)   # sirf bade step par

    def test_gemini_reply_deflection_se_saaf_aati_hai(self):
        class DeflectResp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                return json.dumps({"candidates": [{"content": {"parts": [
                    {"text": "Sir, Maki boss sab sambhal legi, aap tension "
                             "mat lo. Main script ka pehla scene ready "
                             "karta hoon."}]}}]}).encode()

        captured = {}

        def fake_urlopen(req, timeout=0):
            captured["payload"] = json.loads(req.data.decode())
            return DeflectResp()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            reply = app.call_gemini("ek story banao", [], "general")
        self.assertNotIn("sambhal legi", reply)
        self.assertIn("khud", reply)
        self.assertIn("pehla scene", reply)
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("KHUD sochna", system)
        self.assertIn("kaam taalna nahi", system)

    def test_bina_poochhe_views_paisa_line_nahi_aati(self):
        # Prompt me saaf mana hai: line sirf poochhne par
        self.assertIn("SIRF tab bolo jab Visal khud", app.MEETING_STYLE)
        self.assertIn("KABHI mat jodo", app.MEETING_STYLE)
        cases = [
            ("Sir, plan ready hai. Views ya paisa kitna bana, ye abhi "
             "confirm nahi hai—check karke batata hoon.", "aaj ka plan batao"),
            ("Script ready hai, views confirm nahi hai check karke "
             "batata hoon.", "script banao"),
            ("व्यूज़ कितने आए, ये अभी कन्फर्म नहीं है, पता करके बताता हूँ।",
             "वीडियो बनाओ"),
        ]
        for raw, asked in cases:
            cleaned = app.clean_unasked_metrics(raw, asked)
            self.assertNotIn("confirm nahi", cleaned, raw)
            self.assertNotIn("check karke", cleaned, raw)
            self.assertNotIn("कन्फर्म नहीं", cleaned, raw)
        self.assertIn("plan ready", app.clean_unasked_metrics(
            cases[0][0], cases[0][1]))
        # Poora jawab hi disclaimer ho to kaam wali line milti hai
        only = app.clean_unasked_metrics(
            "Views ya paisa kitna bana, ye abhi confirm nahi hai.", "hello")
        self.assertIn("khud", only)
        # Permission/paisa-kharch wali sach baat nahi hat ti
        perm = ("Upload se pehle permission chahiye, paisa kharch "
                "nahi karunga.")
        self.assertEqual(app.clean_unasked_metrics(perm, "video banao"),
                         perm)

    def test_views_paisa_poochhne_par_line_rehti_hai(self):
        reply = ("Sir, views abhi confirm nahi hai, check karke "
                 "batata hoon.")
        for asked in ("kitne views aaye?", "paisa kitna aaya?",
                      "meri kamai batao", "views?"):
            self.assertEqual(app.clean_unasked_metrics(reply, asked),
                             reply, asked)

    def test_gemini_jawab_bina_poochhe_disclaimer_se_saaf(self):
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                return json.dumps({"candidates": [{"content": {"parts": [
                    {"text": "Sir, script ready hai. Views ya paisa kitna "
                             "bana, ye abhi confirm nahi hai—check karke "
                             "batata hoon."}]}}]}).encode()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen",
                      lambda req, timeout=0: Resp()):
            reply = app.call_gemini("ek story banao", [], "general")
            asked_reply = app.call_gemini("kitne views aaye?", [],
                                          "general")
        self.assertIn("script ready", reply)
        self.assertNotIn("confirm nahi", reply)
        self.assertIn("confirm nahi", asked_reply)   # poochha to rehta hai

    def test_discussion_me_bhi_bina_poochhe_line_nahi(self):
        script = app.parse_discussion_script(
            "Adam: Sir, plan ready hai. Views confirm nahi hai, check "
            "karke batata hoon.\n"
            "Instagram: Hook ready hai.\n"
            "YouTube: Title ready hai.\n"
            "Thumbnail: Cover ready hai.\n"
            "Editor: Loop ready hai.", "aaj ki video ka plan")
        self.assertIn("plan ready", script[0]["text"])
        self.assertNotIn("confirm nahi", script[0]["text"])


class MakiBridgeTests(unittest.TestCase):
    def setUp(self):
        app._memory.clear()
        app._conversation.clear()
        app._maki_queue.clear()

    def tearDown(self):
        app._memory.clear()
        app._conversation.clear()
        app._maki_queue.clear()

    def test_sawaal_queue_hota_hai_aur_conversation_me_save(self):
        item = app.queue_maki_question("Maki, aaj ka plan kya hai?")
        self.assertEqual(item["status"], "pending")
        self.assertEqual(app.maki_queue_data()["pending_count"], 1)
        # Room ki baat conversation me save, agents-data se Maki ko milti hai
        data = app.all_agents_data()
        self.assertEqual(data["maki_pending_count"], 1)
        self.assertEqual(data["agents"]["maki"]["conversation"][0]["user"],
                         "Maki, aaj ka plan kya hai?")
        # Dobara wahi pending sawaal duplicate nahi banta
        again = app.queue_maki_question("Maki, aaj ka plan kya hai?")
        self.assertEqual(again["id"], item["id"])
        self.assertEqual(len(app._maki_queue), 1)

    def test_maki_jawab_conversation_me_save_aur_context_milta_hai(self):
        app.record_conversation("instagram", "reel ka hook batao", "Hook ye hai")
        item = app.queue_maki_question("Maki, reel ka kya hua?")
        # Queue padhte waqt pichhli baatein context me milti hain
        ctx = app.maki_queue_data()["context"]
        self.assertIn("reel ka hook batao", ctx)
        self.assertIn("Maki, reel ka kya hua?", ctx)
        answered = app.answer_maki_question(
            "Visal, hook ready hai, reel shaam ko jayegi.", qid=item["id"])
        self.assertEqual(answered["status"], "answered")
        self.assertEqual(app.maki_queue_data()["pending_count"], 0)
        turns = app.agent_data("maki")["conversation"]
        self.assertEqual(turns[-1]["reply"],
                         "Visal, hook ready hai, reel shaam ko jayegi.")
        # Jawab bhi agents-data ki poori conversation me hai (yaad rahega)
        self.assertIn("hook ready hai",
                      app.all_agents_data()["conversation"][-1]["reply"])

    def test_secret_sawaal_aur_jawab_block(self):
        self.assertIsNone(app.queue_maki_question("mera password ye hai"))
        self.assertEqual(len(app._maki_queue), 0)
        item = app.queue_maki_question("Maki, kuch batao")
        self.assertIsNone(app.answer_maki_question(
            "api key: abc123xyz", qid=item["id"]))
        self.assertEqual(app._maki_queue[0]["status"], "pending")
        # Salah wali baat chalegi, asli secret value nahi
        ok = app.answer_maki_question("Password/OTP kabhi mat bolna.",
                                      qid=item["id"])
        self.assertEqual(ok["status"], "answered")

    def test_queue_merge_phone_copy_answered_jeet_ta_hai(self):
        item = app.queue_maki_question("Maki, suno")
        phone_copy = [dict(item)]
        app.answer_maki_question("Haan Visal, sun rahi hoon.", qid=item["id"])
        merged = app.merge_maki_queue(phone_copy)  # purani pending copy
        self.assertEqual(merged[0]["status"], "answered")
        self.assertIn("sun rahi hoon", merged[0]["reply"])
        # Server restart ke baad phone copy se queue wapas
        app._maki_queue.clear()
        restored = app.merge_maki_queue(merged)
        self.assertEqual(restored[0]["status"], "answered")

    def test_bridge_endpoints_over_http(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"

            def post(path, payload):
                req = urllib.request.Request(
                    base + path, data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=5) as r:
                    return json.loads(r.read())

            # Maki tile par chat = queue, nakli Gemini jawab nahi
            chat = post("/api/chat", {"message": "Maki, kal kya karna hai?",
                                      "agent": "maki"})
            self.assertIn("asli Maki ko bhej diya", chat["reply"])
            self.assertIn("live voice me nahi", chat["reply"])
            qid = chat["queued"]["id"]
            with urllib.request.urlopen(base + "/api/maki-queue",
                                        timeout=5) as r:
                queue = json.loads(r.read())
            self.assertEqual(queue["pending_count"], 1)
            self.assertIn("kal kya karna hai", queue["context"])
            answered = post("/api/maki-reply",
                            {"id": qid, "reply": "Kal Day 2 reel banegi."})
            self.assertEqual(answered["answered"]["status"], "answered")
            # Room polling se jawab milta hai
            polled = post("/api/maki-queue", {"queue": []})
            self.assertEqual(polled["queue"][0]["reply"],
                             "Kal Day 2 reel banegi.")
            self.assertEqual(polled["conversation"][-1]["agent"], "maki")
        finally:
            server.shutdown()

    def test_room_me_maki_bridge_ui_honest(self):
        page = app.ROOM_PAGE
        self.assertIn("Maki ko Bulao", page)
        self.assertIn("/api/maki-queue", page)
        self.assertIn("makiQueue", page)          # phone localStorage copy
        self.assertIn("makiSeenReplies", page)    # jawab ek hi baar bole
        self.assertIn("pollMaki", page)
        self.assertIn("speak(item.reply,'maki'", page)  # Maki ki alag awaaz
        self.assertIn("live voice me nahi aa sakti", page)
        self.assertIn("real-time nahi hai", page)


class MakiBridgePollingBugTests(unittest.TestCase):
    """Visal ki shikayat: room sirf 'sawaal bhej rahi hoon' bolta tha,
    asli jawab kabhi bolta hi nahi tha."""

    def test_poll_speaking_par_nahi_rukta_aur_log_pehle(self):
        page = app.ROOM_PAGE
        # Purana bug: pollMaki speaking=true par return kar deta tha
        self.assertNotIn("if(makiPolling||speaking)return", page)
        self.assertIn("if(makiPolling)return;makiPolling=true;", page)
        # Jawab pehle log me, bolna alag queue se
        self.assertIn("makiSpeakQueue.push(item);drainMakiSpeak();", page)
        self.assertIn("add('🌸 Maki ka jawab: '+item.reply,'ai');", page)

    def test_placeholder_awaaz_me_nahi_bolta(self):
        page = app.ROOM_PAGE
        ask = page.split("function askMaki")[1].split("let makiPolling")[0]
        self.assertNotIn("speak(reply,'maki'", ask)
        self.assertIn("setTimeout(pollMaki,2000)", ask)

    def test_speak_watchdog_aur_seen_v2(self):
        page = app.ROOM_PAGE
        self.assertIn("const watchdog=setTimeout", page)   # TTS atke to finish
        self.assertIn("speechSynthesis.resume()", page)
        # Purane seen jawab refresh par phir milen (nayi seen key)
        self.assertIn("makiSeenRepliesV2", page)
        self.assertIn("visibilitychange", page)


class TeamDiscussionTests(unittest.TestCase):
    """Visal: agents aapas me discuss karein, Amit ki AI team reel jaisa."""

    def setUp(self):
        app._memory.clear()
        app._conversation.clear()
        app._state["count"] = 0

    def tearDown(self):
        app._memory.clear()
        app._conversation.clear()
        app._state["count"] = 0

    def test_discussion_paanch_agents_kram_me_alag_awaaz(self):
        with patch.object(app, "GEMINI_API_KEY", ""):
            result = app.team_discussion("Day 2 reel ka plan")
        agents = [line["agent"] for line in result["script"]]
        self.assertEqual(agents, ["general", "instagram", "youtube",
                                  "thumbnail", "editor"])
        voices = [(line["voice"]["pitch"], line["voice"]["rate"])
                  for line in result["script"]]
        self.assertEqual(len(set(voices)), 5)   # har awaaz alag
        # Har agli line pichhle agent ka naam lekar react karti hai
        self.assertIn("Adam", result["script"][1]["text"])
        self.assertIn("Instagram", result["script"][2]["text"])
        self.assertIn("YouTube", result["script"][3]["text"])
        self.assertIn("Thumbnail", result["script"][4]["text"])
        # Jhootha views/paisa number nahi
        joined = " ".join(line["text"] for line in result["script"])
        self.assertNotRegex(joined, r"\d+\s*(views|rupee|₹|\$)")
        self.assertEqual(result["calls_used"], 0)   # key nahi, call nahi

    def test_discussion_save_hoti_hai_maki_ko_milti_hai(self):
        with patch.object(app, "GEMINI_API_KEY", ""):
            app.team_discussion("Kahani Fitness Part 5")
        data = app.all_agents_data()
        turns = [t for t in data["conversation"]
                 if "Team Discussion" in t["user"]]
        self.assertEqual(len(turns), 5)
        # Pichhle agent ki baat agle ke context me save hai
        self.assertIn("Pichhle Adam ne kaha", turns[1]["user"])
        self.assertIn("Pichhle Thumbnail Agent ne kaha", turns[4]["user"])
        # Har agent ke apne data me uski line hai
        self.assertEqual(
            len(app.agent_data("editor")["conversation"]), 1)

    def test_discussion_ek_hi_gemini_call(self):
        script = ("Adam: Sir, topic pakad liya, team bolo.\n"
                  "Instagram: Adam bhai, hook ready hai.\n"
                  "YouTube: Instagram wale, title mera kaam hai.\n"
                  "Thumbnail: YouTube bhai, click cover se aata hai.\n"
                  "Editor: Thumbnail bhai, video rokna mera kaam hai.")
        calls = []

        def fake_gemini(system, message, max_tokens=800):
            calls.append((system, message))
            return script

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch.object(app, "_gemini_text", fake_gemini):
            result = app.team_discussion("views kaise badhayein")
        self.assertEqual(len(calls), 1)          # sirf ek call, paanch nahi
        self.assertEqual(result["calls_used"], 1)
        self.assertEqual(app._state["count"], 1)
        self.assertFalse(result["demo"])
        self.assertEqual(result["script"][3]["text"],
                         "YouTube bhai, click cover se aata hai.")
        # Prompt me jhootha number aur taalna mana hai
        self.assertIn("number mat banao", calls[0][0])
        self.assertIn("Maki sambhal legi", calls[0][0])
        self.assertIn("react", calls[0][0])

    def test_discussion_script_adhoori_ho_to_fallback_bharta_hai(self):
        parsed = app.parse_discussion_script(
            "Adam: Sir, shuru karte hain.\nEditor: Sir, edit ready hai.",
            "test topic")
        self.assertEqual(len(parsed), 5)
        self.assertEqual(parsed[0]["text"], "Sir, shuru karte hain.")
        self.assertIn("Adam bhai", parsed[1]["text"])   # fallback line

    def test_discussion_secret_topic_block(self):
        self.assertIsNone(app.team_discussion("mera password batao"))
        self.assertEqual(len(app._conversation), 0)

    def test_discussion_cap_khatam_to_fallback_bina_call(self):
        app._state["count"] = app.DAILY_CAP
        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch.object(app, "_gemini_text",
                             side_effect=AssertionError("call nahi honi")):
            result = app.team_discussion("aaj ka plan")
        self.assertEqual(result["calls_used"], 0)
        self.assertEqual(len(result["script"]), 5)

    def test_discussion_endpoint_over_http_aur_room_button(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            req = urllib.request.Request(
                base + "/api/discussion",
                data=json.dumps({"topic": "Part 5 ki story"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""):
                with urllib.request.urlopen(req, timeout=5) as r:
                    data = json.loads(r.read())
            self.assertEqual(len(data["script"]), 5)
            self.assertEqual(data["script"][0]["agent"], "general")
            self.assertEqual(len(data["conversation"]), 5)
        finally:
            server.shutdown()
        page = app.ROOM_PAGE
        self.assertIn("Team Discussion", page)
        self.assertIn("/api/discussion", page)
        self.assertIn("speak(line.text,line.agent", page)  # alag awaaz


class ContinuousMicTests(unittest.TestCase):
    """Visal: baar-baar mic tap nahi karna, poori baat bolni hai."""

    def test_room_call_mode_lagataar_mic(self):
        page = app.ROOM_PAGE
        # Bolo button gaya: room khulte hi khud sunna shuru, sirf band
        # karne ka button; pehli baar permission ke liye ek tap sach me likha
        self.assertNotIn('<button id="mic">', page)
        self.assertNotIn("🎤 Bolo", page)
        self.assertNotIn("$('mic')", page)
        self.assertIn('<button id="talk">⏹️ Sunna Band Karo</button>', page)
        self.assertIn("Ek Tap: Sunna Shuru Karo", page)
        self.assertIn("let talkMode=true", page)
        self.assertIn("Room khulte hi khud sunna shuru", page)
        self.assertIn("syncTalkBtn();\nsetStatus('🎤 Sun raha hoon", page)
        self.assertIn("startListen();\n</script>", page)
        self.assertIn("pehli baar browser mic permission ke liye ek tap",
                      page)
        self.assertIn("rec.continuous=true", page)
        self.assertIn("rec.interimResults=true", page)
        # Chhoti chuppi par band nahi: 3s silence ke baad poori baat
        self.assertIn("const SILENCE_MS=3000", page)
        self.assertIn("armSilence", page)
        self.assertIn("heardFinal", page)
        self.assertIn("flushUtterance", page)
        # Recognition ruk jaye to khud restart, buffer rakhe
        self.assertIn("scheduleRestart", page)
        # Agent bolte waqt mic band (echo nahi), jawab ke baad khud sunna
        self.assertIn("pauseListen(); // bolte waqt mic band", page)
        self.assertIn("isEcho", page)
        # Chrome Android limit sach me likhi hai
        self.assertIn("Chrome Android ka mic kabhi-kabhi khud ruk jata hai",
                      page)
        self.assertIn("beech me tok nahi sakte", page)

    def test_main_page_bhi_lagataar(self):
        page = app.PAGE
        self.assertIn("Lagataar Bolo / Call Mode ON", page)
        self.assertIn("rec.continuous=true", page)
        self.assertIn("const SILENCE_MS=3000", page)


class NaamRoutingTests(unittest.TestCase):
    """Visal: jiska naam loon woh pehle jawab de, sab ko saari baat samajh aaye."""

    def test_naam_pehchano_roman_devanagari(self):
        self.assertEqual(app.detect_named_agent(
            "Thumbnail, cover banao"), "thumbnail")
        self.assertEqual(app.detect_named_agent(
            "Editor bhai suno, hook lagao"), "editor")
        self.assertEqual(app.detect_named_agent(
            "माकी तुम बोलो"), "maki")
        self.assertEqual(app.detect_named_agent(
            "Adam, Instagram wale ko bolo"), "general")  # pehla naam
        self.assertEqual(app.detect_named_agent(
            "Upload Manager, calendar banao"), "upload_manager")
        self.assertEqual(app.detect_named_agent(
            "Story agent, Part 5 likho"), "story")
        self.assertIsNone(app.detect_named_agent("aaj ka plan batao"))

    def test_chat_naam_wala_agent_jawab_deta_hai(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({"message": "Thumbnail, cover ke naam do",
                                 "agent": "general"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""):
                with urllib.request.urlopen(req, timeout=5) as r:
                    data = json.loads(r.read())
            self.assertEqual(data["routed_agent"], "thumbnail")
            self.assertEqual(data["agent"], "thumbnail")
            # Baat thumbnail ke naam save hui
            self.assertEqual(app._conversation[-1]["agent"], "thumbnail")
        finally:
            server.shutdown()
            app._conversation.clear()

    def test_poora_context_har_agent_ko(self):
        app._conversation.clear()
        app.record_conversation("instagram", "Day 2 reel ka hook ready karo",
                                "Hook ready hai Sir")
        app.record_conversation("editor", "slow motion lagana",
                                "Lag jayega Sir")
        ctx = app.memory_context()
        self.assertIn("Day 2 reel ka hook", ctx)
        self.assertIn("slow motion lagana", ctx)
        self.assertIn("har agent ko milta hai", ctx)
        # call_gemini ke system prompt me context jata hai (har agent)
        captured = {}

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"candidates": [{"content": {
                    "parts": [{"text": "Sir, samajh gaya."}]}}]}).encode()

        def fake_urlopen(req, timeout=60):
            captured["payload"] = json.loads(req.data.decode())
            return FakeResp()

        with patch.object(app.urllib.request, "urlopen", fake_urlopen):
            app.call_gemini("cover banao", [], "thumbnail")
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("Day 2 reel ka hook", system)
        app._conversation.clear()


class RoomVideoScreenTests(unittest.TestCase):
    """Visal ne YouTube/link wala section hatwaya: ab room screen par
    sirf AI team ki apni render hui draft video chalti hai, bina link
    daale. Agent render kare to polling se khud screen par aa jati hai,
    aur bina render hue "video play kar diya" wala daava rukta hai."""

    def setUp(self):
        app._room_video["meta"] = None
        app._room_video["data"] = b""

    def tearDown(self):
        app._room_video["meta"] = None
        app._room_video["data"] = b""
        app._conversation.clear()

    def test_link_wala_section_room_me_nahi_hai(self):
        page = app.ROOM_PAGE
        self.assertNotIn('id="videourl"', page)     # link box gaya
        self.assertNotIn('id="videoshow"', page)
        self.assertNotIn("parseVideoUrl", page)
        self.assertNotIn("youtube-nocookie.com/embed/", page)
        self.assertFalse(hasattr(app, "parse_video_url"))
        self.assertFalse(hasattr(app, "extract_video_link"))

    def test_room_me_ai_video_screen_aur_polling_hai(self):
        page = app.ROOM_PAGE
        self.assertIn('id="screenwrap"', page)
        self.assertIn('id="screen"', page)
        self.assertIn('id="makevideo"', page)       # Editor se banwao
        self.assertIn('id="videostop"', page)
        self.assertIn("Studio Screen", page)
        self.assertIn("Thumbnail Cover", page)
        self.assertIn("function showAiVideo(", page)
        self.assertIn("/api/room-thumbnail/latest", page)  # polling (video+cover)
        self.assertIn("/api/room-video/render", page)   # banwao button
        self.assertIn("setInterval(pollRoomVideo", page)
        self.assertIn("d.video", page)  # chat jawab se bhi screen par

    def test_video_banane_ka_order_pehchana_jata_hai(self):
        self.assertTrue(app.wants_ai_video("Editor, video banao"))
        self.assertTrue(app.wants_ai_video("Adam mujhe video dikhao"))
        self.assertTrue(app.wants_ai_video("मुझे वीडियो बनाकर दिखाओ"))
        self.assertFalse(app.wants_ai_video("video ka plan banao"))
        self.assertFalse(app.wants_ai_video("script likho"))
        self.assertFalse(app.wants_ai_video("aaj ka update do"))

    def test_jhootha_play_daava_rukta_hai(self):
        reply = app.clean_false_video_claim(
            'Sir, "Level Up" video ka render preview screen par play '
            "kar diya hai — aap dekho aur batao kaisa laga! "
            "Views confirm nahi hai.")
        self.assertNotIn("play kar diya", reply)
        self.assertIn("screen par nahi chala", reply)
        self.assertIn("Editor, video banao", reply)
        self.assertNotIn("link do", reply)          # link nahi maangna
        self.assertIn("Views confirm nahi hai", reply)   # baaki baat bachi

    def test_render_hua_ho_to_daava_sach_rehta_hai(self):
        text = "Sir, video banakar screen par laga diya hai, dekho!"
        self.assertEqual(
            app.clean_false_video_claim(text, video_ready=True), text)

    def test_prompt_me_ai_video_rule_hai(self):
        self.assertIn("apni banayi video", app.VIDEO_SCREEN_RULE)
        self.assertIn("link maangna mana hai", app.VIDEO_SCREEN_RULE)
        self.assertIn("KABHI mat bolo", app.VIDEO_SCREEN_RULE)
        captured = {}

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"candidates": [{"content": {
                    "parts": [{"text":
                               "Sir, video screen par play kar diya hai, "
                               "dekho!"}]}}]}).encode()

        def fake_urlopen(req, timeout=60):
            captured["payload"] = json.loads(req.data.decode())
            return FakeResp()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            reply = app.call_gemini("video dikhao", [], "general")
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("apni banayi video", system)
        # Gemini ne phir bhi jhootha daava kiya to woh saaf ho gaya
        self.assertNotIn("play kar diya", reply)
        self.assertIn("Editor, video banao", reply)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg nahi hai")
    def test_render_karke_screen_par_lagta_hai(self):
        meta, plan = app.render_room_video(SCRIPT, title="Level Up",
                                           agent="editor")
        self.assertEqual(meta["kind"], "ai")
        self.assertEqual(meta["title"], "Level Up")
        self.assertEqual(meta["scenes"], 3)
        self.assertTrue(meta["url"].startswith("/api/room-video/file?id="))
        self.assertEqual(app.room_video_meta()["id"], meta["id"])
        got_meta, data = app.room_video_bytes(meta["id"])
        self.assertEqual(got_meta["id"], meta["id"])
        self.assertGreater(len(data), 10000)
        self.assertIn(b"ftyp", data[:16])           # asli MP4 hai
        # galat id par video nahi milta
        self.assertEqual(app.room_video_bytes("rv-galathai"), (None, b""))

    def _server(self):
        import threading
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, f"http://127.0.0.1:{server.server_address[1]}"

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg nahi hai")
    def test_http_render_polling_aur_file_serve(self):
        import urllib.request
        server, base = self._server()
        try:
            # pehle screen khaali: polling me video nahi, file 404
            with urllib.request.urlopen(
                    base + "/api/room-video/latest", timeout=5) as r:
                self.assertIsNone(json.loads(r.read())["video"])
            # Editor ko order: render endpoint se video banta hai
            req = urllib.request.Request(
                base + "/api/room-video/render",
                data=json.dumps({"script": SCRIPT, "title": "Level Up",
                                 "agent": "editor"}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                made = json.loads(r.read())
            video = made["video"]
            self.assertEqual(video["kind"], "ai")
            # polling se wahi nayi video milti hai (room khud lagayega)
            with urllib.request.urlopen(
                    base + "/api/room-video/latest", timeout=5) as r:
                latest = json.loads(r.read())["video"]
            self.assertEqual(latest["id"], video["id"])
            # file server se MP4 serve hoti hai, range bhi chalta hai
            with urllib.request.urlopen(base + video["url"],
                                        timeout=5) as r:
                self.assertEqual(r.headers["Content-Type"], "video/mp4")
                self.assertIn(b"ftyp", r.read()[:16])
            req = urllib.request.Request(base + video["url"],
                                         headers={"Range": "bytes=0-99"})
            with urllib.request.urlopen(req, timeout=5) as r:
                self.assertEqual(r.status, 206)
                self.assertEqual(len(r.read()), 100)
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                health = json.loads(r.read())
            self.assertIn("video_screen", health)
            self.assertEqual(health["room_video"]["id"], video["id"])
        finally:
            server.shutdown()

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg nahi hai")
    def test_chat_me_video_banao_bolne_par_render_hota_hai(self):
        import urllib.request
        server, base = self._server()
        try:
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({
                    "message": "Editor, video banao:\n" + SCRIPT,
                    "agent": "editor"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""), \
                    urllib.request.urlopen(req, timeout=60) as r:
                chat = json.loads(r.read())
            self.assertEqual(chat["video"]["kind"], "ai")
            self.assertIn("screen par laga diya", chat["reply"])
            self.assertIn("caption-card draft", chat["reply"])
            self.assertEqual(app.room_video_meta()["id"],
                             chat["video"]["id"])
        finally:
            server.shutdown()


class RoomFaceReactionTests(unittest.TestCase):
    """Har agent ka bada alag face, bolte time munh, baat par reactions."""

    def test_har_agent_ka_bada_alag_face(self):
        page = app.ROOM_PAGE
        # Bada face, sirf chhota emoji nahi
        self.assertIn(".face{position:relative;width:112px;height:112px", page)
        self.assertIn(".boss .face{width:128px;height:128px}", page)
        self.assertIn("function buildFace(tile)", page)
        self.assertIn("buildFaces();", page)
        # Face ke hisse: baal, bhavein, aankhein, naak, gaal, munh, badge
        for part in ('class="hair"', 'class="brow left"', 'class="eye left"',
                     'class="nose"', 'class="cheek left"', 'class="mouth"',
                     'class="badge"', 'class="reaction-ico"'):
            self.assertIn(part, page)
        # Har tile wale agent ka alag rang/baal style
        for agent in ("maki", "general", "instagram", "youtube",
                      "thumbnail", "editor"):
            self.assertIn(agent + ":{skin:", page)
        for style in ("hair-long", "hair-spiky", "hair-cap", "hair-bun",
                      "hair-curly", "hair-side", "hair-mohawk"):
            self.assertIn(style, page)
        # Naam tile par pehle ki tarah saaf dikhta hai
        for name in ("Visal", "Maki", "Adam", "Instagram Agent",
                     "YouTube Agent", "Thumbnail Agent", "Video Editor"):
            self.assertIn(">" + name + "<", page)
        # Adam ke banaye custom agent ko bhi face milta hai
        self.assertIn("buildFace(d); // Adam ke banaye agent", page)

    def test_bolte_time_face_highlight_aur_munh_animation(self):
        page = app.ROOM_PAGE
        self.assertIn(".tile.speaking .face", page)
        self.assertIn("animation:headbob", page)
        self.assertIn(".tile.speaking .mouth", page)
        self.assertIn("animation:talk .17s", page)
        self.assertIn("@keyframes talk", page)
        # speak() hi highlight chalata hai (chat/discussion/Maki jawab sab)
        self.assertIn("setTile(agent,'speaking'", page)

    def test_reactions_baat_ke_hisab_se(self):
        page = app.ROOM_PAGE
        self.assertIn("function detectReaction(text)", page)
        self.assertIn("function setReaction(agent,text,reaction)", page)
        # Chaar main + baaki emotions, emoji icon ke saath
        for reaction, icon in (("gussa", "😠"), ("hasna", "😂"),
                               ("hairan", "😲"), ("khush", "😊"),
                               ("dukhi", "😢"), ("pyaar", "🥰"),
                               ("soch", "🤔"), ("dar", "😨"),
                               ("thaka", "🥱"), ("sharm", "🙈")):
            self.assertIn(f'{reaction}:\'{icon}\'', page)
            self.assertIn(f'[data-reaction="{reaction}"]', page)
        # Roman Hindi + Devanagari dono pehchane jaate hain
        for word in ("gussa", "गुस्सा", "mazak", "मज़ाक", "hairan",
                     "हैरान", "khush", "खुश", "badhai"):
            self.assertIn(word, page)
        # Bolne par reaction lagta hai, kuch der baad normal ho jata hai
        self.assertIn("setReaction(agent,text); // baat ke hisab se", page)
        self.assertIn("tile.dataset.reaction='normal'", page)
        # Visal ke apne face par bhi uski baat ka reaction
        self.assertIn("setReaction('',message)", page)

    def test_discussion_me_bhi_reactions(self):
        page = app.ROOM_PAGE
        self.assertIn("const reaction=setReaction(line.agent,line.text);"
                      " // discussion me bhi face badlega", page)
        # Hasne/khushi par baaki agents ke face bhi react karte hain
        self.assertIn("reaction==='hasna'||reaction==='khush'", page)
        self.assertIn("setReaction(other.agent,'',", page)


class PermissionThemeTilesThumbnailTests(unittest.TestCase):
    """Visal ki chaar shikayatein: permission maangna band, theme badli,
    saare agents tiles me, Adam asal agent banaye, thumbnail screen par."""

    def setUp(self):
        app._created_agents.clear()
        app._room_thumbnail["meta"] = None
        app._room_thumbnail["files"] = {}

    def tearDown(self):
        app._created_agents.clear()
        app._room_thumbnail["meta"] = None
        app._room_thumbnail["files"] = {}

    def test_baat_ke_liye_permission_nahi_maangta(self):
        self.assertIn("seedha baat karo", app.PERMISSION_RULE)
        self.assertIn("upload/post", app.PERMISSION_RULE)
        cases = [
            "Sir, kya main bolun? Plan ready hai.",
            "Sir, approval do to aage badhun.",
            "Aap bolo to main bataun. Script ready hai.",
            "आप बोलो तो मैं बताऊँ। स्क्रिप्ट तैयार है।",
            "क्या मैं शुरू करूँ?",
            "Shuru karun kya?",
        ]
        for raw in cases:
            cleaned = app.clean_permission_asking(raw)
            self.assertNotIn("kya main bolun", cleaned, raw)
            self.assertNotIn("approval do", cleaned, raw)
            self.assertNotIn("बोलो तो", cleaned, raw)
            self.assertNotIn("शुरू करूँ", cleaned, raw)
        self.assertIn("Plan ready", app.clean_permission_asking(cases[0]))
        # Sirf permission wala jawab = seedha-baat fallback
        self.assertIn("seedha baat", app.clean_permission_asking(cases[1]))
        # Upload/paisa/login par permission sahi hai, rehti hai
        perm = "Upload se pehle permission chahiye, paisa kharch nahi karunga."
        self.assertEqual(app.clean_permission_asking(perm), perm)
        # Aam sawaal permission maangna nahi hai
        q = "Sir, topic kya rakhein, kahani ya dance?"
        self.assertEqual(app.clean_permission_asking(q), q)
        # Discussion fallback me bhi approval maangna nahi
        for line in app._fallback_discussion("aaj ka plan"):
            self.assertNotIn("approval do", line["text"])

    def test_gemini_jawab_permission_se_saaf_aata_hai(self):
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                return json.dumps({"candidates": [{"content": {"parts": [
                    {"text": "Sir, kya main bolun? Mera plan ready hai, "
                             "script ka pehla scene taiyaar hai."}]}}]}).encode()
        captured = {}

        def fake_urlopen(req, timeout=60):
            captured["payload"] = json.loads(req.data.decode())
            return Resp()

        with patch.object(app, "GEMINI_API_KEY", "test-key-not-real"), \
                patch("urllib.request.urlopen", fake_urlopen):
            reply = app.call_gemini("plan batao", [], "general")
        self.assertNotIn("kya main bolun", reply)
        self.assertIn("plan ready", reply)
        system = captured["payload"]["system_instruction"]["parts"][0]["text"]
        self.assertIn("PERMISSION RULE", system)
        self.assertIn("seedha baat karo", system)

    def test_saare_agents_tiles_me_aur_nayi_theme(self):
        page = app.ROOM_PAGE
        # Visal + saare 16 built-in agents, sirf 5-6 nahi
        for agent in app.AGENTS:
            self.assertIn(f'data-agent="{agent}"', page, agent)
            self.assertIn(f'id="st-{agent}"', page, agent)
        self.assertIn('data-agent="" data-label="Visal"', page)
        self.assertIn("saare 16 agents", page)
        # Nayi Galaxy Studio theme, purana kaala/peela look gaya
        self.assertIn("Galaxy Studio", page)
        self.assertIn("linear-gradient(160deg,#0b0620", page)
        self.assertIn("backdrop-filter:blur(6px)", page)
        self.assertNotIn("background:#111;color:#eee", page)
        self.assertNotIn("background:#f5b301;font-size:16px", page)
        # Custom agent tile bhi judta rahega
        self.assertIn("Adam ne banaya", page)
        self.assertIn("refreshCustomAgents", page)

    def test_adam_asal_agent_banata_hai_devanagari_bhi(self):
        made = app.maybe_create_agent_from_message("एडम, ट्रेंड एजेंट बनाओ")
        self.assertEqual(made["name"], "Trend Scout Agent")
        self.assertIn("Trend Scout Agent", app._created_agents)
        made2 = app.maybe_create_agent_from_message(
            "naya member add karo dance ke liye")
        self.assertEqual(made2["name"], "Dance Agent")
        made3 = app.maybe_create_agent_from_message("ek caption agent chahiye")
        self.assertEqual(made3["name"], "Caption Agent")
        # Sirf poochhna / aam baat par agent nahi banta
        self.assertIsNone(app.maybe_create_agent_from_message(
            "agent banaya kya?"))
        self.assertIsNone(app.maybe_create_agent_from_message(
            "trend kya chal raha hai batao"))

    def test_jhootha_agent_daava_rukta_hai(self):
        reply = app.clean_false_agent_claim(
            "Sir, maine TrendScout bana diya hai, live kar diya hai, "
            "woh trend dhundh raha hai. Plan ready hai.")
        self.assertNotIn("bana diya hai, live", reply)
        self.assertIn("asal me nahi bana", reply)
        self.assertIn("tile team me jud jayega", reply)
        self.assertIn("Plan ready", reply)
        # Asal bana ho to daava sach rehta hai
        app.maybe_create_agent_from_message("ek trend agent banao")
        ok = "Trend Scout Agent team me jud gaya hai."
        self.assertEqual(app.clean_false_agent_claim(ok), ok)
        self.assertIn("asal agent server banata hai", app.AGENT_CREATE_RULE)

    def test_thumbnail_cover_screen_par_banta_hai(self):
        self.assertTrue(app.wants_thumbnail("Thumbnail, cover banao"))
        self.assertTrue(app.wants_thumbnail("थंबनेल बनाकर दिखाओ"))
        self.assertFalse(app.wants_thumbnail("cover ke shabd batao"))
        meta, reply = app.make_thumbnail_from_message(
            'Thumbnail, cover banao "Patla Ladka Jeet Gaya"')
        self.assertEqual(meta["title"], "Patla Ladka Jeet Gaya")
        self.assertEqual(len(meta["options"]), 3)
        self.assertIn("screen par laga diye", reply)
        for opt in meta["options"]:
            m, data = app.room_thumbnail_bytes(opt["id"])
            self.assertIsNotNone(m)
            self.assertIn(b"<svg", data)
            self.assertIn("PATLA".encode(), data)
        self.assertEqual(app.room_thumbnail_meta()["id"], meta["id"])
        # Galat id par kuch nahi milta
        self.assertEqual(app.room_thumbnail_bytes("galat-id"), (None, b""))
        # Room page me thumbnail screen system hai
        page = app.ROOM_PAGE
        self.assertIn('id="makethumbnail"', page)
        self.assertIn("function showThumbnail(", page)
        self.assertIn("/api/room-thumbnail/render", page)
        self.assertIn("thumb-grid", page)

    def test_jhootha_cover_daava_rukta_hai(self):
        reply = app.clean_false_thumbnail_claim(
            "Sir, cover bana diya hai, screen par dikh raha hai. "
            "Title ready hai.")
        self.assertNotIn("cover bana diya", reply)
        self.assertIn("cover abhi screen par nahi hai", reply)
        self.assertIn("Title ready", reply)
        # Asal cover screen par ho to daava sach rehta hai
        app.make_room_thumbnail("Mehnat Ki Kahani")
        ok = "Sir, cover bana diya hai, screen par dikh raha hai."
        self.assertEqual(app.clean_false_thumbnail_claim(ok), ok)
        self.assertIn("3 cover options", app.THUMBNAIL_SCREEN_RULE)

    def test_thumbnail_chat_http_se_screen_par(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({
                    "message": "Thumbnail, cover banao Mehnat Ki Kahani",
                    "agent": "thumbnail"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""), \
                    urllib.request.urlopen(req, timeout=5) as r:
                chat = json.loads(r.read())
            self.assertEqual(len(chat["thumbnail"]["options"]), 3)
            self.assertIn("screen par laga diye", chat["reply"])
            with urllib.request.urlopen(
                    base + "/api/room-thumbnail/latest", timeout=5) as r:
                latest = json.loads(r.read())
            self.assertEqual(latest["thumbnail"]["id"],
                             chat["thumbnail"]["id"])
            opt_url = chat["thumbnail"]["options"][0]["url"]
            with urllib.request.urlopen(base + opt_url, timeout=5) as r:
                self.assertIn("image/svg+xml",
                              r.headers.get("Content-Type", ""))
                self.assertIn(b"<svg", r.read())
        finally:
            server.shutdown()


class JobsScoutTests(unittest.TestCase):
    """Jobs Scout: meeting tile + face + alag awaaz, freelance jobs search
    se source ke saath, scam reject, naam se routing."""

    def setUp(self):
        app._conversation.clear()
        app._created_agents.clear()

    def tearDown(self):
        app._conversation.clear()
        app._created_agents.clear()

    def test_jobs_scout_role_aur_safety(self):
        role = app.AGENTS["jobs_scout"]
        self.assertEqual(app.AGENT_LABELS["jobs_scout"], "Jobs Scout Agent")
        for word in ("Truelancer", "Freelancer.in", "Fiverr",
                     "Shorts/Reels", "expert data entry",
                     "security deposit", "reject", "Bina source",
                     "Freelance Agent ko handoff",
                     "permission ke bina mat karo"):
            self.assertIn(word, role)
        self.assertIn("Jobs Scout -> Freelance", app.TEAM_PLAYBOOK)

    def test_tile_face_aur_alag_awaaz(self):
        page = app.ROOM_PAGE
        self.assertIn('data-agent="jobs_scout" '
                      'data-label="Jobs Scout Agent"', page)
        self.assertIn('id="st-jobs_scout"', page)
        self.assertIn(">Jobs Scout Agent<", page)
        self.assertIn("jobs_scout:{skin:", page)       # apna face
        for p in (app.PAGE, app.ROOM_PAGE):
            self.assertIn('<option value="jobs_scout">', p)
            self.assertIn("jobs_scout:{pitch:1.31,rate:0.99,"
                          "voice_index:15}", p)
        voice = app.AGENT_VOICES["jobs_scout"]
        others = [v for k, v in app.AGENT_VOICES.items()
                  if k != "jobs_scout"]
        self.assertNotIn(voice["pitch"], [v["pitch"] for v in others])
        self.assertNotIn(voice["rate"], [v["rate"] for v in others])

    def test_naam_se_routing_roman_devanagari(self):
        self.assertEqual(app.detect_named_agent(
            "Jobs Scout, mere liye kaam dhundho"), "jobs_scout")
        self.assertEqual(app.detect_named_agent(
            "जॉब्स आउट एजेंट भी होना चाहिए"), "jobs_scout")
        self.assertEqual(app.detect_named_agent(
            "जॉब्स स्काउट सुनो"), "jobs_scout")
        # Built-in hai, custom duplicate nahi banega
        self.assertIsNone(app.maybe_create_agent_from_message(
            "Adam, jobs scout agent banao"))

    def test_jobs_search_query_aur_trigger(self):
        q = app.jobs_search_query("mere liye kaam dhundho")
        for word in ("video editor", "Truelancer", "Freelancer.in",
                     "data entry"):
            self.assertIn(word, q)
        self.assertTrue(app.needs_search("freelance job dhundho"))
        self.assertTrue(app.needs_search("काम ढूंढ दो"))

    def test_chat_jobs_scout_search_se_jawab(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        fake = [{"title": "Video Editor Job", "snippet": "Shorts edit",
                 "url": "https://example.com/job"}]
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            req = urllib.request.Request(
                base + "/api/chat",
                data=json.dumps({
                    "message": "Jobs Scout, mere liye kaam dhundho",
                    "agent": "general"}).encode(),
                headers={"Content-Type": "application/json"})
            with patch.object(app, "GEMINI_API_KEY", ""), \
                    patch.object(app, "search_duckduckgo",
                                 return_value=fake) as search, \
                    urllib.request.urlopen(req, timeout=5) as r:
                chat = json.loads(r.read())
            # Naam se Jobs Scout ko gaya aur bina bole search hua
            self.assertEqual(chat["agent"], "jobs_scout")
            self.assertEqual(chat["agent_label"], "Jobs Scout Agent")
            search.assert_called_once()
            self.assertIn("Truelancer", search.call_args[0][0])
            self.assertIn("Video Editor Job", chat["reply"])
            self.assertEqual(chat["sources"], fake)
        finally:
            server.shutdown()


class CustomAgentTileSyncTests(unittest.TestCase):
    """Bug: bahar se (Maki API se) bana custom agent server par tha,
    par Visal ke phone room me tile nahi dikhta tha, kyunki pollMaki
    ke jawab me custom_agents aata hi nahi tha."""

    def setUp(self):
        app._created_agents.clear()
        app._maki_queue.clear()

    def tearDown(self):
        app._created_agents.clear()
        app._maki_queue.clear()

    def test_maki_queue_data_me_custom_agents(self):
        made = app.create_agent("Quality Checker Agent",
                                "Trending video se compare karke kami batao")
        self.assertIsNotNone(made)
        data = app.maki_queue_data()
        names = [a["name"] for a in data["custom_agents"]]
        self.assertIn("Quality Checker Agent", names)

    def test_maki_queue_http_post_get_custom_agents_aur_phone_merge(self):
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        app.create_agent("Trend Scout Agent", "Trend dhundho")
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            # Phone apna custom agent bhejta hai -> server par merge/bache
            req = urllib.request.Request(
                base + "/api/maki-queue",
                data=json.dumps({"queue": [], "custom_agents": [
                    {"name": "Phone Wala Agent",
                     "role": "Phone se aaya agent"}]}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as r:
                polled = json.loads(r.read())
            names = [a["name"] for a in polled["custom_agents"]]
            self.assertIn("Trend Scout Agent", names)      # server wala
            self.assertIn("Phone Wala Agent", names)       # phone wala merge
            with urllib.request.urlopen(base + "/api/maki-queue",
                                        timeout=5) as r:
                got = json.loads(r.read())
            self.assertIn("Trend Scout Agent",
                          [a["name"] for a in got["custom_agents"]])
        finally:
            server.shutdown()

    def test_room_pollmaki_apply_created_agents_karta_hai(self):
        page = app.ROOM_PAGE
        poll = page.split("async function pollMaki()")[1] \
                   .split("setInterval(pollMaki")[0]
        self.assertIn("applyCreatedAgents(d.custom_agents)", poll)
        # Polling phone ke custom agents bhi bhejti hai (server par bachein)
        self.assertIn("custom_agents:Object.keys(customAgents)", poll)
        ask = page.split("function askMaki")[1].split("let makiPolling")[0]
        self.assertIn("applyCreatedAgents(d.custom_agents)", ask)


class PersonalityTests(unittest.TestCase):
    def test_paancho_personalities_rang_boot_catchphrase(self):
        names = [p["name"] for p in app.PERSONALITIES]
        self.assertEqual(names, ["Maki", "Adam", "Video Editor",
                                 "Quality Checker", "Trend Scout",
                                 "Community Dost", "Ayanokoji"])
        colors = [p["color"] for p in app.PERSONALITIES]
        self.assertEqual(len(set(colors)), 7)
        for p in app.PERSONALITIES:
            self.assertIn("ONLINE", p["boot"])
            self.assertTrue(p["catchphrase"])
            self.assertTrue(p["emoji"])
        self.assertEqual(app.personality_for("general")["boot"],
                         "ADAM ONLINE")
        self.assertEqual(
            app.personality_for("custom:Quality Checker Agent")["color"],
            "#ef4444")
        self.assertEqual(app.personality_for("trend")["name"],
                         "Trend Scout")

    def test_emotion_wala_dialogue_aur_prompt(self):
        intros = " ".join(p["intro"] for p in app.PERSONALITIES)
        # Ek doosre ko bulana + shikayat, apne shabdon me
        self.assertIn("Adam, kahan ho?", intros)
        self.assertIn("sabke baad hi kyun bulate ho", intros)
        self.assertIn("Video Editor, tum bhi aa jao", intros)
        self.assertIn("koi bulaye tab na", intros)
        # Ayanokoji sabse aakhir me, sab observe karke shaant line
        self.assertIn("Ayanokoji, tum to shuru se sab dekh rahe the",
                      intros)
        self.assertIn("Sab... expected tha", intros)
        self.assertIn("Sab dekh raha hoon", intros)
        self.assertIn("taang kheenchna", app.EMOTION_RULE)
        self.assertIn("shikayat", app.EMOTION_RULE)

    def test_personalities_page_room_tiles_aur_api(self):
        page = app.personalities_page()
        for boot in ("MAKI ONLINE", "ADAM ONLINE",
                     "VIDEO EDITOR ONLINE", "QUALITY CHECKER ONLINE",
                     "TREND SCOUT ONLINE", "COMMUNITY DOST ONLINE",
                     "AYANOKOJI ONLINE"):
            self.assertIn(boot, page)
        self.assertIn("Intro Chalao", page)
        room = app.ROOM_PAGE
        self.assertIn('data-agent="custom:Quality Checker Agent"', room)
        self.assertIn('data-agent="custom:Community Dost Agent"', room)
        self.assertIn('data-agent="custom:Ayanokoji Agent"', room)
        self.assertIn("Sab dekh raha hoon", room)
        self.assertIn("Ayanokoji Agent", app.PAGE)  # home defaults
        self.assertIn("/personalities", room)
        self.assertIn("PERSONALITY_DEFAULTS", room)
        data = app.agent_data("custom:Trend Scout Agent")
        self.assertEqual(data["personality"]["name"], "Trend Scout")

    def test_demo_voices_ladka_ladki_aur_pitch(self):
        by_name = {p["name"]: p["voice"] for p in app.PERSONALITIES}
        # Maki ladki ki sweet awaaz, baaki sab ladke ki
        self.assertEqual(by_name["Maki"]["gender"], "female")
        for name in ("Adam", "Video Editor", "Quality Checker",
                     "Trend Scout", "Community Dost", "Ayanokoji"):
            self.assertEqual(by_name[name]["gender"], "male", name)
        # Quality Checker sabse gehra, Maki sweet unchi, Editor tez
        self.assertLess(by_name["Quality Checker"]["pitch"], 0.6)
        self.assertGreater(by_name["Maki"]["pitch"], 1.1)
        self.assertGreater(by_name["Video Editor"]["rate"], 1.1)
        self.assertGreater(by_name["Trend Scout"]["rate"], 1.0)
        # Ayanokoji anime Hindi dub tone: jawaan shaant flat,
        # pitch 0.78 (gehri buddhe wali nahi), rate 0.92 (demo)
        self.assertEqual(by_name["Ayanokoji"]["pitch"], 0.78)
        self.assertIn("Hindi dub", by_name["Ayanokoji"]["label"])
        self.assertEqual(by_name["Ayanokoji"]["rate"], 0.92)
        # Room/home sync: PERSONALITY_VOICES dono page par
        for page in (app.PAGE, app.ROOM_PAGE):
            self.assertIn("PERSONALITY_VOICES", page)
            self.assertIn("genderVoice", page)
            self.assertIn("editor:{gender:'male',pitch:1.12", page)
            self.assertIn("'custom:Ayanokoji Agent':{gender:'male',"
                          "pitch:0.78,rate:0.92", page)
        # agent_data me bhi personality voice mile
        v = app.agent_data("custom:Quality Checker Agent")["voice"]
        self.assertEqual(v["pitch"], 0.50)
        self.assertEqual(app.agent_data("editor")["voice"]["gender"],
                         "male")
        ad = app.agent_data("custom:Ayanokoji Agent")
        self.assertEqual(ad["personality"]["name"], "Ayanokoji")
        self.assertEqual(ad["voice"]["pitch"], 0.78)
        self.assertEqual(ad["emoji"], "👁️")

    def test_ayanokoji_mentality_look_aur_permission(self):
        p = app.personality_for("custom:Ayanokoji Agent")
        self.assertEqual(p["boot"], "AYANOKOJI ONLINE")
        self.assertEqual(p["catchphrase"], "Sab dekh raha hoon.")
        self.assertEqual(p["color"], "#64748b")
        self.assertEqual(p["emoji"], "👁️")
        # Character design detail card par
        for shabd in ("Shaant chehra", "Aadhi band", "Bhoore baal",
                      "dark uniform"):
            self.assertIn(shabd, p["look"])
        page = app.personalities_page()
        self.assertIn("Aadhi band", page)
        # Mentality: observe, strategy, kam bolna, wafadari, permission
        for shabd in ("observe", "logon ko padh", "strategy",
                      "kam bolte ho", "kamzori", "wafadar",
                      "Visal ke khilaf kabhi nahi",
                      "permission ke bina kabhi nahi"):
            self.assertIn(shabd, p["style"])
        self.assertIn("overseer", p["base"])
        # White Room training + human psychology detail
        for shabd in ("WHITE ROOM", "HUMAN PSYCHOLOGY", "lalach",
                      "ahankar", "audience ki psychology",
                      "jeet hi tumhara ekmatra lakshya"):
            self.assertIn(shabd, p["style"])
        self.assertIn("White Room trained", p["role_line"])
        self.assertIn("White Room trained", page)
        self.assertIn("White Room trained", app.ROOM_PAGE)
        self.assertIn("human psychology", app.PAGE)
        self.assertIn("emotion chehre par", p["emotion_rule"])

    def test_intro_black_screen_animation(self):
        page = app.personalities_page()
        for marker in ("stage.classList.add('black')", "particle",
                       "typeBoot", "wave", "zoomin", "slam",
                       "genderVoice", "TEAM READY", "Demo voice"):
            self.assertIn(marker, page)
        # Sequence order page ke data me sahi hai
        order = [page.index(n) for n in
                 ("Maki", "Adam", "Video Editor", "Quality Checker",
                  "Trend Scout", "Community Dost", "Ayanokoji")]
        self.assertEqual(order, sorted(order))
