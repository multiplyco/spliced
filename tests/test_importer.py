"""Import jobs and who does their reading (spliced/importer.py, tools/runners.py), on a throwaway copy of the fixture.
No network and no real agent: the film is already downloaded and analysed, and `claude` is a stand-in script."""
import json, os, shlex, shutil, stat, subprocess, sys, time, unittest

import support

FAKE_CLAUDE = r'''#!/usr/bin/env python3
"""A stand-in for the Claude CLI: records how it was called, does the 'work' (puts the breakdown in place), and
speaks Claude Code's stream-json."""
import json, os, shutil, sys
with open(os.environ["FAKE_CLAUDE_LOG"], "w") as f:
    json.dump(sys.argv[1:], f)
shutil.copy(os.environ["FAKE_BREAKDOWN"], os.path.join(os.getcwd(), "library", "references", "demo-one", "breakdown.json"))
for ev in ({"type": "assistant", "message": {"content": [{"type": "text", "text": "Reading the sheets."}]}},
           {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": "/x/sheets/overview.jpg"}}]}},
           {"type": "result", "result": "Two scenes, one move.\nSLUG: demo-one", "total_cost_usd": 0.42}):
    print(json.dumps(ev), flush=True)
'''


@unittest.skipUnless(shutil.which("uv"), "needs uv")
class Jobs(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.tmp = os.path.dirname(self.root)
        # a film that is downloaded and analysed but not broken down: the breakdown is set aside as "the agent's work"
        self.bd = os.path.join(self.root, "library", "references", "demo-one", "breakdown.json")
        self.work = os.path.join(self.tmp, "breakdown.json")
        os.rename(self.bd, self.work)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "claude")
        with open(fake, "w") as f:
            f.write(FAKE_CLAUDE)
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
        self.log = os.path.join(self.tmp, "claude-argv.json")

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        e.update(SPLICED_PROJECT=self.root, PATH=self.bin + os.pathsep + e["PATH"], FAKE_CLAUDE_LOG=self.log, FAKE_BREAKDOWN=self.work)
        e.update(kw)
        return e

    def py(self, code, **kw):
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import importer, runners\n" + code, support.TOOLS],
                           env=self.env(**kw), capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def cli(self, *args, **kw):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "importer.py"), *args], env=self.env(**kw), capture_output=True, text=True, cwd=self.root)
        return r.returncode, (r.stdout + r.stderr).strip()

    SEED = ("j = importer.new_job('reference/demo-one.mp4')\n"
            "j.update(film='demo-one', title='Demo one'); j['steps']['download']['status'] = 'done'; j['steps']['analyse']['status'] = 'done'; importer.save(j)\n")

    def job(self, jid):
        with open(os.path.join(self.root, ".cache", "imports", f"{jid}.json")) as f:
            return json.load(f)

    # ---- who is asked
    def test_no_runner_unless_the_project_or_the_person_says_so(self):
        self.assertEqual(self.py("print(runners.name(), runners.argv('p'))"), "none None")
        self.assertEqual(self.py("print(runners.name())", SPLICED_RUNNER="claude"), "claude")
        self.assertEqual(self.py("print(runners.name())", SPLICED_RUNNER="some-other-agent"), "none", "an unknown runner starts nothing")
        with open(os.path.join(self.root, "spliced.json")) as f:
            cfg = json.load(f)
        cfg["agent"] = {"runner": "claude"}
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(cfg, f)
        self.assertEqual(self.py("print(runners.name(), runners.bypass())"), "claude False")
        self.assertEqual(self.py("print(runners.name())", SPLICED_RUNNER="none"), "none", "the environment wins over the project")
        # what the app calls the person's AI follows from the same settings
        self.assertEqual(self.py("print(repr(runners.called()))"), "'Claude'")
        self.assertEqual(self.py("print(repr(runners.called()))", SPLICED_RUNNER="none"), "''")
        cfg["agent"] = {"name": "Codex"}
        with open(os.path.join(self.root, "spliced.json"), "w") as f:
            json.dump(cfg, f)
        self.assertEqual(self.py("print(repr(runners.called()))"), "'Codex'", "the project's own name for it wins")
        for given, called in (("<b><img src=x>Codex", "'bimg src=xCodex'"), ("Co\ndex\t two\x00\x1b\u202e\ud800", "'Co dex two'"), ("x" * 5000, repr("x" * 40)),
                              ("<\n>", "''"), ({"a": 1}, "''"), (["Codex"], "''"), (7, "''"), (None, "''")):
            cfg["agent"] = {"name": given}
            with open(os.path.join(self.root, "spliced.json"), "w") as f:
                json.dump(cfg, f)
            self.assertEqual(self.py("print(repr(runners.called()))"), called, f"one short line, with no markup in it: {given!r}"[:90])

    def test_a_headless_session_is_fenced_in(self):
        fenced = json.loads(self.py("print(json.dumps(runners.argv('the prompt')))", SPLICED_RUNNER="claude"))
        self.assertEqual(fenced[:3], ["claude", "-p", "the prompt"])
        self.assertNotIn("bypassPermissions", fenced)
        self.assertEqual(fenced[fenced.index("--permission-mode") + 1], "acceptEdits")
        allowed = fenced[fenced.index("--allowedTools") + 1].split(",")
        self.assertIn("Bash(spliced library:*)", allowed)
        self.assertIn("Bash(spliced uploads:*)", allowed)
        self.assertFalse([a for a in allowed if a in ("Bash", "Bash(*)", "WebFetch")], "no open-ended shell")
        free = json.loads(self.py("import limits; limits.lifted = lambda *a: True; print(json.dumps(runners.argv('p')))", SPLICED_RUNNER="claude"))
        self.assertEqual(free[free.index("--permission-mode") + 1], "bypassPermissions", "the person's own choice (test_limits.py)")
        self.assertNotIn("--allowedTools", free)

    def test_a_session_is_told_a_command_that_is_spliceds_own(self):
        """Through npx or from a checkout: this copy, by its path, in what is allowed, the prompt, the note and what the commands print."""
        code = "print(json.dumps([runners.argv(f'run {paths.CLI} library now'), runners.environment().get('SPLICED_VIA'), runners.command(), paths.CLI]))"
        for more in ({"SPLICED_VIA": "npx -y spliced-app"}, {"PATH": "/usr/bin:/bin"}):
            with self.subTest(more=more):
                cmd, via, mine, cli = json.loads(self.py("import paths\n" + code, SPLICED_RUNNER="claude", **more))
                self.assertEqual(mine, shlex.join([sys.executable, os.path.join(support.TOOLS, "cli.py")]))
                self.assertEqual((cmd[2], via), (f"run {mine} library now", mine))
                allowed = cmd[cmd.index("--allowedTools") + 1].split(",")
                self.assertIn(f"Bash({mine} library:*)", allowed)
                self.assertEqual([a for a in allowed if cli in a], [])
                self.assertIn(f"`{mine} <command>`", cmd[cmd.index("--append-system-prompt") + 1])
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write(f"#!/bin/sh\necho \"$SPLICED_VIA\" > '{self.log}'\n")
        self.py(self.SEED + "importer.agent(j, 'p')", SPLICED_RUNNER="claude", SPLICED_VIA="npx -y spliced-app")
        with open(self.log) as f:
            self.assertEqual(f.read().strip(), shlex.join([sys.executable, os.path.join(support.TOOLS, "cli.py")]))
        own = os.path.join(self.bin, "spliced")   # one that is installed: by its name, as ever
        with open(own, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(own, 0o755)
        cmd, via, mine, cli = json.loads(self.py("import paths\n" + code, SPLICED_RUNNER="claude"))
        self.assertEqual((cmd[2], via, mine, cli), ("run spliced library now", None, "spliced", "spliced"))
        self.assertNotIn("<command>", cmd[cmd.index("--append-system-prompt") + 1])

    # ---- no runner: the job waits for the person's own AI
    def test_without_a_runner_the_job_waits_and_your_own_ai_finishes_it(self):
        jid = self.py(self.SEED + "importer.work(j); print(j['id'])")
        j = self.job(jid)
        self.assertEqual((j["status"], j["steps"]["breakdown"]["status"], j["activity"]), ("waiting", "waiting", "Waiting for your AI"))
        self.assertIn("add-reference/SKILL.md", j["prompt"])
        self.assertIn("SLUG:", j["prompt"])
        self.assertFalse(os.path.exists(self.log), "nothing was started")

        code, out = self.cli("next")
        self.assertEqual(code, 0, out)
        self.assertIn(f"Import {jid} is waiting for you: Demo one", out)
        self.assertIn(f"done {jid}", out)
        self.assertIn("demo-one", out)

        code, out = self.cli("done", jid)
        self.assertNotEqual(code, 0, "not done until the breakdown is there")
        self.assertIn("no breakdown yet at library/references/demo-one/breakdown.json", out)
        self.assertEqual(self.job(jid)["status"], "waiting")

        shutil.copy(self.work, self.bd)  # the person's agent writes the breakdown
        code, out = self.cli("done", jid)
        self.assertEqual(code, 0, out)
        for _ in range(240):  # the worker it starts builds the library and closes the job
            if self.job(jid)["status"] in ("done", "failed"):
                break
            time.sleep(0.25)
        j = self.job(jid)
        self.assertEqual((j["status"], j["steps"]["library"]["status"], j.get("scenes")), ("done", "done", 2), j.get("error"))
        with open(os.path.join(self.root, ".cache", "library.json")) as f:
            self.assertIn("demo-one", [x["slug"] for x in json.load(f)["films"]])
        code, out = self.cli("next")
        self.assertIn("Nothing is waiting", out)

    def test_the_same_link_is_not_queued_twice_while_it_waits_and_a_wait_can_be_cancelled(self):
        jid = self.py(self.SEED + "importer.work(j); print(j['id'])")
        self.assertEqual(self.py("print(importer.new_job('reference/demo-one.mp4')['id'])"), jid)
        code, out = self.cli("cancel", jid)
        self.assertEqual((code, out), (0, "cancelled"))
        self.assertEqual(self.job(jid)["steps"]["breakdown"]["status"], "cancelled")
        code, out = self.cli("done", jid)
        self.assertNotEqual(code, 0)
        self.assertIn("isn't waiting", out)

    # ---- a runner: the same job, done in the background
    def test_with_a_runner_the_job_runs_through(self):
        jid = self.py(self.SEED + "importer.work(j); print(j['id'])", SPLICED_RUNNER="claude")
        j = self.job(jid)
        self.assertEqual((j["status"], j["film"], j.get("scenes"), j.get("cost")), ("done", "demo-one", 2, 0.42), j.get("error"))
        self.assertEqual(j["summary"], "Two scenes, one move.")
        self.assertTrue(any("Looking at overview.jpg" in l or "Read:" in l for l in j["log"]), j["log"])
        with open(self.log) as f:
            argv = json.load(f)
        self.assertEqual(argv[0], "-p")
        self.assertNotIn("bypassPermissions", argv, "bypass is never the default")

    def test_a_runner_that_fails_fails_the_job_with_its_last_words(self):
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write("#!/bin/sh\necho '{\"type\":\"assistant\",\"message\":{\"content\":[{\"type\":\"text\",\"text\":\"I could not read the sheets.\"}]}}'\nexit 3\n")
        jid = self.py(self.SEED + "importer.work(j); print(j['id'])", SPLICED_RUNNER="claude")
        j = self.job(jid)
        self.assertEqual((j["status"], j["steps"]["breakdown"]["status"]), ("failed", "failed"))
        self.assertIn("exit 3", j["error"])
        self.assertIn("I could not read the sheets.", j["error"])

    # ---- a cancel: said first, then the process is stopped
    RUNNING = SEED + ("j['status'] = j['steps']['breakdown']['status'] = 'running'; j.update(pid=4321, began='then'); importer.save(j)\n"
                      "seen = []; importer.alive = lambda pid: True; importer.began = lambda pid: 'then'; importer.worker_pid = lambda: 1\n"
                      "def kill(pid, sig):\n  if seen or not sig: raise ProcessLookupError()\n  seen.append(pid)\nimporter.os.killpg = kill\n"
                      "def settled(): [t.join() for t in importer.threading.enumerate() if t is not importer.threading.current_thread()]; return seen\n")

    def test_a_job_says_cancelled_by_the_time_its_process_is_stopped(self):
        out = self.py(self.RUNNING + "def kill(pid, sig): d = importer.load(j['id']); seen.append([pid, d['status'], d['steps']['breakdown']['status']]); raise ProcessLookupError()\n"
                      "importer.os.killpg = kill; importer.cancel(j['id']); print(json.dumps(settled()))")
        self.assertEqual(json.loads(out), [[4321, "cancelled", "cancelled"]], "or whoever sees it end takes the cancel for a failure")

    def test_a_cancel_holds_when_the_process_had_ended(self):
        gone = "def kill(pid, sig):\n  if sig: seen.append(pid)\n  raise ProcessLookupError()\nimporter.os.killpg = kill\n"
        out = self.py(self.RUNNING + gone + "print(importer.cancel(j['id'])['status'], importer.load(j['id'])['status'], settled())")
        self.assertEqual(out, "cancelled cancelled [4321]", "it ended just before")
        out = self.py(self.RUNNING + gone + "importer.alive = lambda pid: False\nprint(importer.cancel(j['id'])['status'], importer.load(j['id'])['status'], settled())")
        self.assertEqual(out, "cancelled cancelled []", "it had long ended")

    def test_a_cancel_that_cant_be_written_still_stops_the_process(self):
        out = self.py(self.RUNNING + "def full(j): raise OSError('No space left')\nimporter.written = full\n"
                      "try: importer.cancel(j['id'])\nexcept OSError as e: print(e, settled())")
        self.assertEqual(out, "No space left [4321]")

    def test_a_cancel_in_the_middle_of_a_save_isnt_lost(self):
        """The save has read "running" and is about to write, with the pid for the first time or later on, when the cancel comes."""
        for first in (True, False):
            with self.subTest(first=first):
                out = self.py(self.RUNNING + ("importer.written({**j, 'pid': None})\n" if first else "") +
                              "real = importer.paths.writing; came = []\n"
                              "def writing(*a, **k):\n  if not came:\n    came.append(importer.threading.Thread(target=importer.cancel, args=(j['id'],))); came[0].start(); came[0].join(1)\n"
                              "  return real(*a, **k)\nimporter.paths.writing = writing\n"
                              "importer.save(j); came[0].join(); d = importer.load(j['id']); print(d['status'], d['steps']['breakdown']['status'], settled())")
                self.assertEqual(out, "cancelled cancelled [4321]")

    def test_a_number_that_is_another_process_by_now_is_never_signalled(self):
        for change, became in (("importer.began = lambda pid: 'later'", "gone"), ("importer.began = lambda pid: ''", "left")):
            with self.subTest(change):
                out = self.py(self.RUNNING + f"{change}\nj = importer.cancel(j['id']); print(j['status'], j['process'], settled())")
                self.assertEqual(out, f"cancelled {became} []")

    def test_one_with_no_start_time_is_told_by_its_session_and_when_its_step_began(self):
        """As a Spliced before this one wrote it down: ended only when nothing else could fit."""
        for leads, at, over, became in ((True, 1, None, "asked"), (False, 1, None, "gone"), (True, -60, None, "gone"), (True, 60, None, "left"),
                                        (True, 60, 30, "gone"), (True, None, None, "left")):
            with self.subTest(leads=leads, at=at, over=over):
                out = self.py(self.RUNNING + "import time, datetime\niso = lambda t: datetime.datetime.fromtimestamp(t).isoformat(timespec='seconds')\n"
                              f"t = int(time.time()) - 100; del j['began']; j.update(step='breakdown'); j['steps']['breakdown']['started'] = iso(t)\n"
                              f"if {over}: j.update(status='cancelled', ended=iso(t + {over}))\nimporter.save(j)\n"
                              f"importer.os.getsid = lambda pid: pid if {leads} else 1\nimporter.clock = lambda pid: {at} and t + {at}\n"
                              "print(importer.cancel(j['id'])['process'], settled())")
                self.assertEqual(out, f"{became} {[4321] if became == 'asked' else []}")

    def test_what_a_session_started_and_left_behind_is_said_to_be_left(self):
        out = self.py(self.RUNNING + "importer.alive = lambda pid: False\ndef kill(pid, sig):\n  if sig: seen.append(pid)\nimporter.os.killpg = kill\n"
                      "print(importer.cancel(j['id'])['process'], settled())")
        self.assertEqual(out, "left []", "its number has no start time to be told by any more")

    # /proc of a Linux machine, as it reads there; the name of a program may hold spaces and brackets
    STAT = "4321 (a ) b (c) S 1 4321 4321 0 -1 4194304 1043 0 0 0 3 1 0 0 20 0 1 0 8154321 8564736 1024 18446744073709551615 1 1 0 0 0 0 0 4096 0 0 0 0 17 2 0 0 0 0 0\n"

    def test_on_linux_the_start_time_is_read_without_ps(self):
        proc = os.path.join(self.tmp, "proc")
        for name, text in (("4321/stat", self.STAT), ("stat", "cpu  1 2 3 4\nintr 5\nbtime 1766600000\nprocesses 9\n"),
                           ("sys/kernel/random/boot_id", "5f0c1c0e-6f3a-4b7e-9d55-0a4c0f2f7b11\n")):
            os.makedirs(os.path.dirname(os.path.join(proc, name)), exist_ok=True)
            with open(os.path.join(proc, name), "w") as f:
                f.write(text)
        out = self.py(f"importer.PROC = {proc!r}; importer.sys.platform = 'linux'; importer.os.sysconf = lambda name: 100\ndef no(*a, **k): raise FileNotFoundError('ps')\n"
                      "importer.subprocess.run = no\nprint(importer.began(4321)); print(importer.clock(4321)); print(repr(importer.began(4322)), importer.clock(4322))")
        self.assertEqual(out.splitlines(), ["5f0c1c0e-6f3a-4b7e-9d55-0a4c0f2f7b11 8154321", "1766681543.21", "'' None"])

    def test_the_start_time_of_a_real_process(self):
        """On this machine, whichever it is (GitHub's is a Linux), and there without a ps."""
        bare = {"PATH": self.bin} if sys.platform.startswith("linux") else {}
        out = self.py("import time\np = importer.subprocess.Popen([sys.executable, '-c', 'input()'], stdin=importer.subprocess.PIPE, start_new_session=True)\n"
                      "a = importer.began(p.pid); time.sleep(1.1); print(bool(a), a == importer.began(p.pid), abs(importer.clock(p.pid) - time.time()) < 5)\n"
                      "p.communicate(b'\\n'); print(repr(importer.began(p.pid)), importer.clock(p.pid))", **bare)
        self.assertEqual(out.splitlines(), ["True True True", "'' None"])

    # a session that won't end when it is asked to, nor will what it started; "up" once that is so
    # (it goes by itself in the end, so a session that is never ended fails the test and doesn't hang it)
    STUBBORN = "#!/bin/sh\ntrap '' TERM\nsh -c 'for i in $(seq 50); do sleep 0.2; done' &\necho up\nfor i in $(seq 25); do sleep 0.2; done\n"
    # is all of it gone? (what has ended is still in the system's list for a moment, until it is collected)
    GONE = ("def gone(pid):\n  for _ in range(100):\n    try: importer.os.killpg(pid, 0)\n    except ProcessLookupError: return True\n    except PermissionError: pass\n"
            "    importer.time.sleep(0.05)\n  return False\n")

    def stubborn(self):
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write(self.STUBBORN)

    def test_a_session_that_wont_end_is_ended_for_good_with_what_it_started(self):
        self.stubborn()
        heard = ("j['status'] = 'running'; importer.save(j); importer.GRACE = 0.5; ran = []; real = importer.subprocess.Popen\n"
                 "def start(*a, **k):\n  p = real(*a, **k)\n  if k.get('start_new_session'): ran.append(p)\n  return p\nimporter.subprocess.Popen = start\n"
                 "note = importer.note\ndef hear(j, *a): note(j, *a); importer.cancel(j['id'])\nimporter.note = hear\n")
        for call, says in (("importer.agent(j, 'p')", "InterruptedError"), ("importer.starts.uv = lambda *a, **k: {'args': ['claude']}; importer.run(j, ['tool'], 'download')", "RuntimeError")):
            with self.subTest(call):
                out = self.py(self.SEED + heard + self.GONE + f"try: {call}\nexcept Exception as e: print(type(e).__name__, ran[0].returncode, gone(ran[0].pid), importer.load(j['id'])['status'])",
                              SPLICED_RUNNER="claude")
                self.assertEqual(out, f"{says} -9 True cancelled")

    def test_with_its_worker_gone_a_session_is_still_ended_and_the_cancel_doesnt_wait_for_it(self):
        self.stubborn()
        out = self.py(self.SEED + self.GONE + "importer.GRACE = 1\n"
                      "p = importer.subprocess.Popen(['claude'], stdout=importer.subprocess.PIPE, start_new_session=True); p.stdout.readline()\n"
                      "j.update(status='running', pid=p.pid, began=importer.began(p.pid)); importer.save(j)\n"
                      "print(importer.worker_pid(), importer.cancel(j['id'])['status'], p.poll())\n"
                      "[t.join() for t in importer.threading.enumerate() if t is not importer.threading.current_thread()]\nprint(p.wait(), gone(p.pid))")
        self.assertEqual(out.splitlines(), ["None cancelled None", "-9 True"])

    def test_what_a_cancel_left_running_is_ended_when_spliced_starts(self):
        """The one who cancelled was ended before it could see to it: by the worker's start and the app's, with or without a start time."""
        self.stubborn()
        for old in (False, True):
            with self.subTest(old=old):
                out = self.py(self.SEED + self.GONE + "importer.GRACE = 0.5\np = importer.subprocess.Popen(['claude'], stdout=importer.subprocess.PIPE, start_new_session=True); p.stdout.readline()\n"
                              "j.update(status='cancelled', ended=importer.now(), step='breakdown', pid=p.pid, began=importer.began(p.pid)); j['steps']['breakdown'] = {'status': 'cancelled', 'started': importer.now()}\n"
                              + ("del j['began']\n" if old else "") + "importer.save(j)\n"
                              "importer.worker()\nprint(p.wait(), gone(p.pid), importer.load(j['id'])['status'])")
                self.assertEqual(out, "-9 True cancelled")
        with open(os.path.join(support.TOOLS, "toolbox.py")) as f:
            self.assertIn("threading.Thread(target=importer.sweep, daemon=True).start()", f.read())

    def test_a_cancel_the_worker_takes_on_keeps_the_process_until_it_has_ended(self):
        out = self.py(self.RUNNING + "importer.written({**j, 'status': 'cancelled'}); importer.save(j); print(importer.load(j['id'])['pid'])")
        self.assertEqual(out, "4321", "or nobody could find it if the worker were ended now")

    def test_a_job_that_breaks_off_leaves_nothing_running(self):
        self.stubborn()
        for at in ("note", "save"):   # (a line of it, or that it has started)
            with self.subTest(at):
                out = self.py(self.SEED + self.GONE + f"importer.GRACE = 0.5; pid = []\ndef full(j, *a): pid.append(j['pid']); raise OSError('No space left')\nimporter.{at} = full\n"
                              "try: importer.agent(j, 'p')\nexcept OSError as e: print(e, gone(pid[0]))", SPLICED_RUNNER="claude")
                self.assertEqual(out, "No space left True")

    def test_every_session_without_the_limit_is_stopped_though_one_cant_be_written_down(self):
        two = ("for j in importer.jobs(): importer.os.remove(importer.path(j['id']))\nids = []\nfor n in (1, 2, 3):\n  j = importer.new_job(f'reference/{n}.mp4'); j.update(status='running', free=n < 3, pid=n, began='then'); importer.save(j); ids.append(j['id'])\n"
               "seen = []; importer.alive = lambda pid: True; importer.began = lambda pid: 'then'; importer.worker_pid = lambda: 1\n"
               "def kill(pid, sig):\n  if not sig or pid in seen: raise ProcessLookupError()\n  seen.append(pid)\nimporter.os.killpg = kill\n"
               "def settled(): [t.join() for t in importer.threading.enumerate() if t is not importer.threading.current_thread()]; return sorted(seen)\n")
        out = self.py(two + "print(repr(importer.stop_free()), settled())")
        self.assertEqual(out, "'' [1, 2]", "the third has its limit")
        out = self.py(two + "real = importer.written\ndef full(j):\n  if j['pid'] in bad: raise OSError(28, 'No space left on device')\n  real(j)\nimporter.written = full\n"
                      "for bad in ((1,), (2,)):\n  seen.clear(); print(importer.stop_free(), settled(), [importer.load(i)['status'] for i in ids])\n"
                      "  for i in ids: j = importer.load(i); j['status'] = 'running'; real({**j, 'status': 'queued'}); importer.os.remove(importer.path(i)); real(j)")
        for line, states in zip(out.splitlines(), (["running", "cancelled", "running"], ["cancelled", "running", "running"]), strict=True):
            self.assertEqual(line, "The limit is on again, and Spliced is stopping what ran without it. 1 of 2 imports couldn't be marked as cancelled: "
                             f"No space left on device [1, 2] {states}")

    def test_a_limit_turned_on_again_says_what_couldnt_be_stopped(self):
        free = ("for n in (1, 2):\n  j = importer.new_job(f'reference/{n}.mp4'); j.update(status='running', free=True, pid=n); importer.save(j)\n"
                "def said(*hows, full=()):\n  importer.whose = lambda j: how[j['pid']]; how = dict(zip((1, 2), hows)); importer.end = lambda pid: None\n"
                "  real = importer.written\n  def w(j):\n    if j['pid'] in full: raise OSError(28, 'No space left on device')\n  importer.written = w\n"
                "  print(importer.stop_free()); importer.written = real\n")
        out = self.py(free + "said('ours', 'ours'); said('ours', 'left'); said('left', 'left'); said('left', 'gone', full=(1,))")
        stopping = "The limit is on again, and Spliced is stopping what ran without it."
        self.assertEqual(out.splitlines(), [
            f"{stopping} 1 of 2 imports couldn't be stopped and may still be running: restart your computer to end it.",
            "The limit is on again. 2 of 2 imports couldn't be stopped and may still be running: restart your computer to end them.",
            "The limit is on again. 1 of 2 imports couldn't be stopped and may still be running: restart your computer to end it. "
            "1 of 2 imports couldn't be marked as cancelled: No space left on device"])   # (the first says nothing: all is well)

    def test_a_limit_turned_on_again_ends_one_cancelled_before_that_still_runs(self):
        out = self.py(self.RUNNING + "j.update(status='cancelled', free=True); importer.save(j); print(repr(importer.stop_free()), settled())")
        self.assertEqual(out, "'' [4321]")

    def test_a_cancel_as_the_process_starts_stops_it_too(self):
        """The cancel comes after the process has started and before the job says its pid, so cancel() has none to stop."""
        for name in ("claude", "uv"):   # (a stand-in for uv too: the real one ends by itself, with 2, when what it is to run isn't a script)
            with open(os.path.join(self.bin, name), "w") as f:
                f.write("#!/bin/sh\nexec sleep 5\n")   # (never stopped, it ends with 0 and not -15)
            os.chmod(os.path.join(self.bin, name), 0o755)
        early = (self.SEED + "j['status'] = 'running'; importer.save(j)\nreal = importer.subprocess.Popen; ran = []\n"
                 "def start(*a, **k):\n  p = real(*a, **k)\n  if k.get('start_new_session'): ran.append(p); importer.cancel(j['id'])\n  return p\nimporter.subprocess.Popen = start\n")
        for call, says in (("importer.agent(j, 'p')", "InterruptedError"), ("importer.run(j, ['tool.py'], 'download')", "RuntimeError")):
            with self.subTest(call):
                out = self.py(early + f"try: {call}\nexcept Exception as e: print(type(e).__name__, ran[0].returncode, importer.load(j['id'])['status'])", SPLICED_RUNNER="claude")
                self.assertEqual(out, f"{says} -15 cancelled")

    def test_a_link_on_a_mac_without_ytdlp_fails_in_one_sentence(self):
        """A fresh Mac: no yt-dlp anywhere. What the sheet shows is the sentence and the command, not a traceback."""
        for name, real in (("uv", shutil.which("uv")), ("python3", sys.executable)):
            os.symlink(real, os.path.join(self.bin, name))
        path = self.bin   # (only uv and Python: a machine running the tests may have yt-dlp or ffmpeg in its system folders)
        jid = self.py("j = importer.new_job('https://x.com/someone/status/1234567890123456789/video/1'); importer.work(j); print(j['id'])", PATH=path)
        j = self.job(jid)
        self.assertEqual((j["status"], j["steps"]["download"]["status"]), ("failed", "failed"))
        self.assertNotIn("Traceback", j["error"])
        self.assertNotIn("Errno", j["error"])
        self.assertTrue(j["error"].startswith("Adding a film from a link needs yt-dlp, which isn't on this"), j["error"])
        self.assertIn("uv tool install yt-dlp", j["error"])
        self.assertTrue(j["error"].endswith("then Retry."), j["error"])

    def test_an_imported_link_starts_ytdlp_outside_the_project(self):
        """The stand-in only writes down where it is and what it was asked, and fails."""
        log = os.path.join(self.tmp, "ytdlp.log")
        for name in ("yt-dlp", "ffmpeg", "ffprobe"):
            with open(os.path.join(self.bin, name), "w") as f:
                f.write("#!/bin/sh\n" + (f"pwd -P >> '{log}'\necho \"$@\" >> '{log}'\necho 'ERROR: no' >&2\n" if name == "yt-dlp" else "") + "exit 1\n")
            os.chmod(os.path.join(self.bin, name), 0o755)
        jid = self.py("j = importer.new_job('https://example.com/film'); importer.work(j); print(j['id'])")
        self.assertEqual(self.job(jid)["steps"]["download"]["status"], "failed")
        with open(log) as f:
            at, asked = f.read().splitlines()
        self.assertEqual(asked, "-j --no-playlist https://example.com/film")
        self.assertFalse((at + os.sep).startswith(os.path.realpath(self.root) + os.sep), at)

    def test_without_uv_what_was_added_fails_in_one_sentence_and_can_be_retried(self):
        """No uv on the PATH, or only one inside the project, which Spliced doesn't start: nothing is left "Waiting to start"."""
        inside = os.path.join(self.root, "bin")
        os.makedirs(inside)
        for d in (self.bin, inside):
            os.symlink(sys.executable, os.path.join(d, "python3"))
        with open(os.path.join(inside, "uv"), "w") as f:
            f.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(inside, "uv"), 0o755)
        for path in (self.bin, inside + os.pathsep + self.bin):
            with self.subTest(path=path):
                got = json.loads(self.py("a = importer.add(['https://example.com/film'])[0]; b = importer.add_folder('/nowhere/refs'); importer.remove(a['id'])\n"
                                         "again = importer.add([a['src']])[0]; print(json.dumps([a, importer.load(b['id']), again])); [importer.remove(x['id']) for x in importer.jobs()]", PATH=path))
                for j, doing in zip(got, ("Adding a film", "Bringing a folder in", "Adding a film")):
                    self.assertEqual((j["status"], j["activity"]), ("failed", "Failed"))
                    self.assertTrue(j["error"].startswith(f"{doing} needs uv, which isn't on this"), j["error"])
                    self.assertIn("https://docs.astral.sh/uv/", j["error"])
                    self.assertTrue(j["error"].endswith("then Retry."), j["error"])


if __name__ == "__main__":
    unittest.main()
