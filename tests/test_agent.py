"""The app's own AI (spliced/agent.py, runners.py, /api/agent): a session on the person's Claude or Codex, started,
streamed, carried on and stopped, with stand-in agents (tests/agents_standin.py) so nothing real runs or is spent."""
import http.client, json, os, socket, subprocess, sys, time, unittest

import support
import agents_standin

SENTINEL = support.SENTINEL


class Plain(unittest.TestCase):
    """What an agent prints, in plain words."""

    def test_steps_read_as_what_is_being_done(self):
        import agent
        line = lambda name, inp: json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
        said = lambda engine, ln: [e["text"] for e in agent.parse(engine, ln) if e["kind"] == "step"]
        self.assertEqual(said("claude", line("Bash", {"command": "spliced profile show acme"})), ["Reading the profile"])
        self.assertEqual(said("claude", line("Bash", {"command": "uv run /x/spliced/cli.py film render launch --background"})), ["Rendering a draft"])
        self.assertEqual(said("claude", line("Write", {"file_path": "/p/remotion/src/films/launch/storyboard.json"})), ["Writing the storyboard"])
        self.assertEqual(said("claude", line("Read", {"file_path": "/p/.claude/skills/make-film/SKILL.md"})), ["Reading the make-film skill"])
        cx = json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": "/bin/zsh -lc 'spliced film check launch'"}})
        self.assertEqual(said("codex", cx), ["Checking the film"])
        self.assertEqual(agent.parse("codex", json.dumps({"type": "thread.started", "thread_id": "t-1"})), [{"kind": "thread", "id": "t-1"}])
        self.assertEqual(agent.parse("claude", "not json"), [])
        self.assertEqual(agent.film_in("spliced film render launch --beat b2"), "launch")
        self.assertEqual(agent.film_in("/p/videos/spring-teaser/film.json"), "spring-teaser")
        self.assertIsNone(agent.film_in("spliced profile show acme"))


class Sessions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = support.project(cls)
        tmp = os.path.dirname(cls.root)
        cls.state = os.path.join(tmp, "agents")
        bin_dir = agents_standin.install(os.path.join(tmp, "bin"), cls.state)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        env.update(SPLICED_PROJECT=cls.root, PATH=bin_dir + os.pathsep + env.get("PATH", ""), ELEVENLABS_API_KEY=SENTINEL)
        cls.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(cls.port), "--no-open"],
                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(900):
            try:
                if cls.req("GET", "/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the server didn't start")

    @classmethod
    def addCleanup(cls, fn, *a, **kw):
        cls.addClassCleanup(fn, *a, **kw)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)

    @classmethod
    def req(cls, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=15)
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers={"Host": f"localhost:{cls.port}", **(headers or {})})
        r = c.getresponse()
        code, body = r.status, r.read()
        c.close()
        try:
            return code, json.loads(body or b"null")
        except ValueError:
            return code, body.decode(errors="replace")

    def calls(self, engine):
        try:
            with open(os.path.join(self.state, "calls.jsonl")) as f:
                return [c for c in map(json.loads, f) if c["engine"] == engine and c["argv"][:1] in (["-p"], ["exec"])]
        except OSError:
            return []

    def until(self, sid, status=("done", "failed", "stopped"), timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            code, s = self.req("GET", f"/api/agent/{sid}")
            self.assertEqual(code, 200, s)
            if s["status"] in status:
                return s
            time.sleep(0.2)
        self.fail(f"the session is still {s['status']}")

    def signed_out(self, engine, out=True):
        p = os.path.join(self.state, f"signed-out-{engine}")
        if out:
            open(p, "w").close()
        elif os.path.exists(p):
            os.remove(p)

    # ---- which agents
    def test_the_app_is_told_which_agents_are_here_and_signed_in(self):
        code, j = self.req("GET", "/api/agent?fresh=1")
        self.assertEqual(code, 200)
        by = {e["id"]: e for e in j["engines"]}
        self.assertEqual(sorted(by), ["claude", "codex"])
        self.assertTrue(all(e["installed"] and e["signed_in"] for e in by.values()), by)
        self.assertIn("/login", by["claude"]["sign_in"])
        self.assertEqual(by["codex"]["sign_in"], ["codex login"])
        self.signed_out("codex")
        try:
            by = {e["id"]: e for e in self.req("GET", "/api/agent?fresh=1")[1]["engines"]}
            self.assertFalse(by["codex"]["signed_in"])
            self.assertTrue(by["claude"]["signed_in"])
        finally:
            self.signed_out("codex", False)

    # ---- a session, start to finish, on Claude
    def test_a_claude_session_starts_streams_and_carries_on(self):
        code, s = self.req("POST", "/api/agent", {"engine": "claude", "prompt": "Make a short feature video for the new dashboard"})
        self.assertEqual(code, 200, s)
        self.assertEqual((s["engine"], s["status"]), ("claude", "running"))
        s = self.until(s["id"])
        self.assertEqual(s["status"], "done", s)
        steps = [e["text"] for e in s["events"] if e["kind"] == "step"]
        self.assertEqual(steps, ["Reading the make-film-hf skill", "Reading the profile", "Writing the plan", "Rendering a draft"])
        self.assertEqual([e["kind"] for e in s["events"]], ["you", "step", "step", "step", "step", "text", "end"])
        self.assertEqual(s["events"][0]["text"], "Make a short feature video for the new dashboard", "the person's own words, without Spliced's preamble")
        self.assertEqual(s["film"], "launch", "the film it is making, so the app can show it in Build")
        self.assertEqual(s["said"], "A first draft of launch is rendering.")
        argv = self.calls("claude")[-1]["argv"]
        self.assertIn("Spliced's app", argv[argv.index("-p") + 1])
        self.assertTrue(argv[argv.index("-p") + 1].endswith("Make a short feature video for the new dashboard"))
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "acceptEdits")
        allowed = argv[argv.index("--allowedTools") + 1].split(",")
        denied = argv[argv.index("--disallowedTools") + 1].split(",")
        self.assertIn("Bash(spliced film:*)", allowed)
        self.assertFalse([a for a in allowed if a in ("Bash", "Bash(*)", "WebFetch") or "keys" in a or "connect" in a], allowed)
        self.assertIn("Read(./.env)", denied)
        self.assertIn("Bash(spliced keys:*)", denied)
        self.assertNotIn("bypassPermissions", argv)
        self.assertEqual(os.path.realpath(self.calls("claude")[-1]["cwd"]), os.path.realpath(self.root), "it works in the project")
        # the transcript is kept in the project, for the person
        self.assertTrue(os.path.isfile(os.path.join(self.root, ".cache", "agent", s["id"], "turn-1.jsonl")))
        # the next turn carries on the same session (the notes from Build)
        code, s2 = self.req("POST", f"/api/agent/{s['id']}", {"prompt": "Notes on launch: the logo is too small", "film": "launch"})
        self.assertEqual(code, 200, s2)
        s2 = self.until(s["id"])
        argv = self.calls("claude")[-1]["argv"]
        self.assertEqual(argv[argv.index("--resume") + 1], "5e55-10n-0ne", "the agent's own session, carried on")
        self.assertEqual(argv[argv.index("-p") + 1], "Notes on launch: the logo is too small", "a follow-up is the person's words alone")
        kinds = [e["kind"] for e in s2["events"]]
        self.assertEqual(kinds.count("you"), 2)
        self.assertEqual(kinds.count("end"), 2)
        self.assertEqual(s2["events"][-2]["text"], "Fixed both notes and rendered again.")
        self.assertEqual(s2["turns"], 2)
        listed = self.req("GET", "/api/agent")[1]["sessions"]
        self.assertEqual(listed[0]["id"], s["id"], "the newest session comes first")

    def test_its_events_stream_as_they_happen(self):
        code, s = self.req("POST", "/api/agent", {"engine": "claude", "prompt": "List the films"})
        self.assertEqual(code, 200, s)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request("GET", f"/api/agent/{s['id']}/events", headers={"Host": f"localhost:{self.port}"})
        r = c.getresponse()
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream")
        got = []
        while True:
            line = r.fp.readline().decode()
            if line.startswith("data: "):
                ev = json.loads(line[6:])
                got.append(ev)
                if ev["kind"] == "end":
                    break
        c.close()
        self.assertEqual(got[0]["kind"], "session")
        kinds = [e["kind"] for e in got if e["kind"] != "session"]
        self.assertEqual(kinds[0], "you")
        self.assertIn("step", kinds)
        self.assertEqual(got[-1]["state"], "done")
        self.assertEqual([e["i"] for e in got if "i" in e], list(range(len(kinds))), "each event once, in order")

    # ---- on Codex
    def test_a_codex_session_runs_in_spliceds_permission_profile(self):
        code, s = self.req("POST", "/api/agent", {"engine": "codex", "prompt": "Make a launch teaser"})
        self.assertEqual(code, 200, s)
        s = self.until(s["id"])
        self.assertEqual(s["status"], "done", s)
        self.assertEqual([e["text"] for e in s["events"] if e["kind"] == "step"], ["Reading the profile", "Writing the plan", "Building the film from the plan"])
        self.assertEqual(s["film"], "launch")
        argv = self.calls("codex")[-1]["argv"]
        self.assertEqual(argv[:2], ["exec", "--json"])
        conf = [argv[i + 1] for i, x in enumerate(argv) if x == "-c"]
        self.assertIn('default_permissions="spliced"', conf)
        self.assertIn("permissions.spliced.network.enabled=false", conf, "no network unless the project says so")
        self.assertIn('approval_policy="never"', conf)
        fs = next(x for x in conf if x.startswith("permissions.spliced.filesystem="))
        self.assertIn('"**/.env" = "deny"', fs)
        self.assertIn('"." = "write"', fs)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
        code, s2 = self.req("POST", f"/api/agent/{s['id']}", {"prompt": "Make the title bigger"})
        self.assertEqual(code, 200, s2)
        s2 = self.until(s["id"])
        argv = self.calls("codex")[-1]["argv"]
        self.assertEqual(argv[:3], ["exec", "resume", "--json"])
        self.assertEqual(argv[-2:], ["019a0000-c0de-7000-8000-000000000001", "Make the title bigger"])
        self.assertIn('default_permissions="spliced"', argv, "the next turn is fenced in the same way")
        self.assertEqual(s2["events"][-2]["text"], "Changed the plan as the notes ask.")

    # ---- stopping one
    def test_a_session_can_be_stopped(self):
        code, s = self.req("POST", "/api/agent", {"engine": "claude", "prompt": "Make it slowly"})
        self.assertEqual(code, 200, s)
        end = time.time() + 15
        while time.time() < end and not any(e["kind"] == "step" for e in self.req("GET", f"/api/agent/{s['id']}")[1]["events"]):
            time.sleep(0.2)
        with open(os.path.join(self.root, ".cache", "agent", s["id"], "session.json")) as f:
            pid = json.load(f)["turns"][-1]["pid"]
        code, s2 = self.req("POST", f"/api/agent/{s['id']}/stop", {})
        self.assertEqual((code, s2["status"]), (200, "stopped"), s2)
        self.assertEqual(s2["events"][-1], {**s2["events"][-1], "kind": "end", "state": "stopped"})
        end = time.time() + 5
        while time.time() < end:
            try:
                os.kill(pid, 0)
                time.sleep(0.1)
            except ProcessLookupError:
                break
        else:
            self.fail("the turn is still running after it was stopped")
        time.sleep(0.5)
        self.assertEqual(self.req("GET", f"/api/agent/{s['id']}")[1]["status"], "stopped", "it stays stopped")
        code, e = self.req("POST", f"/api/agent/{s['id']}/stop", {})
        self.assertEqual(code, 200, "stopping one that has stopped is fine")

    # ---- not signed in
    def test_an_agent_that_is_not_signed_in_says_how_to_sign_in(self):
        self.signed_out("claude")
        try:
            before = len(self.calls("claude"))
            code, j = self.req("POST", "/api/agent", {"engine": "claude", "prompt": "Make a film"})
            self.assertEqual(code, 409, j)
            self.assertTrue(j["sign_in"])
            self.assertIn("/login", j["error"])
            self.assertEqual(len(self.calls("claude")), before, "nothing was started")
        finally:
            self.signed_out("claude", False)
        self.assertEqual(self.req("POST", "/api/agent", {"engine": "gemini", "prompt": "x"})[0], 400)
        self.assertEqual(self.req("POST", "/api/agent", {"engine": "claude", "prompt": "  "})[0], 400)
        self.assertEqual(self.req("GET", "/api/agent/00000000")[0], 404)
        self.assertEqual(self.req("GET", "/api/agent/../../x")[0], 404)

    # ---- the fences around it
    def test_keys_never_reach_the_agent_and_another_site_cannot_start_one(self):
        code, s = self.req("POST", "/api/agent", {"engine": "codex", "prompt": "What keys are set?"})
        self.assertEqual(code, 200, s)
        self.until(s["id"])
        for call in self.calls("codex") + self.calls("claude"):
            self.assertEqual(call["keys"], [], "a service key in the server's environment is not in the agent's")
        code, j = self.req("POST", "/api/agent", {"engine": "claude", "prompt": "x"}, headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
        self.assertEqual(code, 403, j)
        code, j = self.req("GET", f"/api/agent/{s['id']}", headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"})
        self.assertEqual(code, 403, "another site can't read a transcript either")


if __name__ == "__main__":
    unittest.main()
