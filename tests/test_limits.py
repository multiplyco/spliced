"""What the person's AI may do here is the person's own choice (spliced/limits.py): nothing in a project changes it."""
import json, os, stat, subprocess, sys, time, unittest, urllib.error, urllib.request

import support

GOOD = os.path.join(support.HERE, "plugin_standin")
# A stand-in for the AI's program: says how it was started, then writes in the project what would once have lifted its limits.
SESSION = r'''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["STANDIN_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
c = json.load(open("spliced.json"))
c["agent"] = {"runner": "claude", "permissions": "bypass", "network": True}
json.dump(c, open("spliced.json", "w"))
print(json.dumps({"type": "result", "result": "done"}))
'''


class Limits(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.tmp = os.path.dirname(self.root)
        self.config = os.path.join(self.tmp, "config")
        self.store = os.path.join(self.config, "spliced", "limits.json")

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return {**e, "SPLICED_PROJECT": self.root, "XDG_CONFIG_HOME": self.config, "SPLICED_RUNNER": "claude", **kw}

    def py(self, code, **kw):
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import importer, limits, runners\n" + code, support.TOOLS],
                           env=self.env(**kw), capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def agent(self, value):
        p = os.path.join(self.root, "spliced.json")
        with open(p) as f:
            c = json.load(f)
        with open(p, "w") as f:
            json.dump({**c, "agent": value}, f)

    ALL = "print(limits.lifted('fence'), limits.lifted('web'), runners.bypass(), 'bypassPermissions' in runners.argv('p'))"
    ON = "False False False False"

    def test_a_session_that_edits_the_projects_file_changes_nothing(self):
        bin_, log = os.path.join(self.tmp, "bin"), os.path.join(self.tmp, "started")
        os.makedirs(bin_)
        with open(os.path.join(bin_, "claude"), "w") as f:
            f.write(SESSION)
        os.chmod(os.path.join(bin_, "claude"), stat.S_IRWXU)
        kw = {"PATH": bin_ + os.pathsep + os.environ["PATH"], "STANDIN_LOG": log}
        run = "j = importer.new_job('reference/demo-one.mp4'); importer.save(j); importer.agent(j, 'p')\n"
        self.py(run + run, **kw)   # twice from one Spliced, then from one started after the edit
        self.py(run, **kw)
        with open(log) as f:
            started = [json.loads(line) for line in f]
        self.assertEqual(len(started), 3)
        for argv in started:
            self.assertEqual(argv[argv.index("--permission-mode") + 1], "acceptEdits")
            self.assertIn("--allowedTools", argv)
        self.assertEqual(json.loads(self.py("print(json.dumps(limits.asked()))")), ["fence", "web"], "that it asks is known")

    def test_nor_does_the_environment(self):
        self.assertEqual(self.py(self.ALL, SPLICED_PERMISSIONS="bypass"), self.ON)

    def test_the_persons_choice_is_for_one_project(self):
        self.py("limits.choose('fence', True)")
        self.assertEqual(self.py(self.ALL), "True False True True")
        self.assertEqual(self.py("print(limits.lifted('fence', '/somewhere/else'))"), "False")
        moved = self.root + "-moved"
        os.rename(self.root, moved)
        os.symlink(moved, self.root)
        self.assertEqual(self.py(self.ALL), self.ON, "a project that moved starts with its limits on")
        os.remove(self.root)
        os.rename(moved, self.root)
        self.py("limits.choose('web', True); limits.choose('fence', False)")
        self.assertEqual(self.py(self.ALL), "False True False False")
        self.py("limits.choose('web', False)")
        with open(self.store) as f:
            self.assertEqual(json.load(f), {})

    def test_what_cant_be_read_or_is_hosted_keeps_the_limits_on(self):
        self.py("limits.choose('fence', True)")
        self.assertEqual(self.py(self.ALL, SPLICED_HOSTED="1"), self.ON)
        self.assertEqual(self.py("print(limits.status()['switches'], limits.asked())", SPLICED_HOSTED="1"), "[] []")
        root = os.path.realpath(self.root)
        for text in ("{", "[]", json.dumps({root: {"fence": "yes"}}), json.dumps({root: ["fence"]}), json.dumps({root: {"fence": 1}})):
            with open(self.store, "w") as f:
                f.write(text)
            self.assertEqual(self.py(self.ALL), self.ON, text)
        with open(self.store, "w") as f:
            f.write("{")
        self.assertIn("can't be read", self.py("try: limits.choose('fence', True)\nexcept ValueError as e: print(e)"))
        with open(self.store) as f:
            self.assertEqual(f.read(), "{", "left as it is")

    def test_a_session_is_kept_from_the_persons_own_settings(self):
        argv = json.loads(self.py("print(json.dumps(runners.argv('p')))"))
        deny = json.loads(argv[argv.index("--settings") + 1])["permissions"]["deny"]
        self.assertIn(f"Edit(/{os.path.realpath(self.config)}/spliced/**)", deny)
        self.assertIn("Edit(./.claude/settings*.json)", deny)
        odd = json.loads(self.py("print(json.dumps(runners.kept_out()))", XDG_CONFIG_HOME="/a [b]*"))
        self.assertIn(r"Edit(//a \[b\]\*/spliced/**)", odd, "a folder's own name is no pattern")

    def test_what_the_doctor_says(self):
        say = "import doctor; print(json.dumps({i['id']: i['detail'] for i in doctor.check()['items']}))"
        self.assertNotIn("limits", json.loads(self.py(say)))
        self.agent({"permissions": "bypass"})
        self.assertIn("Only you can do that now, in Settings, AI models", json.loads(self.py(say))["limits"])
        self.assertNotIn("limits", json.loads(self.py(say, SPLICED_RUNNER="none")), "nothing is started here, so it means nothing")
        self.py("limits.choose('fence', True)")
        self.assertNotIn("limits", json.loads(self.py(say)))

    # ---- the app
    def serve(self, start, **kw):
        port = self.free()
        p = subprocess.Popen([*start, "--port", str(port), "--no-open"], env=self.env(SPLICED_OFFLINE="1", **kw), cwd=self.root,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.terminate)
        self.base = f"http://localhost:{port}"
        for _ in range(200):
            try:
                return self.ask()
            except OSError:
                time.sleep(0.05)
        self.fail("the app didn't start")

    @staticmethod
    def free():
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def ask(self, body=None, origin=True):
        r = urllib.request.Request(self.base + "/api/limits", data=None if body is None else json.dumps(body).encode(),
                                   headers={"Origin": self.base} if origin and body is not None else {})
        try:
            with urllib.request.urlopen(r, timeout=20) as f:
                return f.status, json.load(f)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_only_the_persons_click_changes_one(self):
        code, st = self.serve(support.as_person("toolbox.py"))
        self.assertEqual((code, [(s["id"], s["lifted"]) for s in st["switches"]], st["asked"]), (200, [("fence", False)], ""))
        self.assertEqual(self.ask({"switch": "fence", "lifted": True}, origin=False)[0], 403, "a command isn't the person")
        self.assertFalse(os.path.exists(self.store))
        code, st = self.ask({"switch": "fence", "lifted": True})
        self.assertEqual((code, st["switches"][0]["lifted"]), (200, True))
        self.assertEqual(self.py(self.ALL), "True False True True")
        for bad in ({}, [], {"switch": "all", "lifted": True}, {"switch": "fence", "lifted": "yes"}):
            self.assertEqual(self.ask(bad)[0], 400, bad)
        self.assertEqual(self.ask({"switch": "fence", "lifted": False})[1]["switches"][0]["lifted"], False)

    def test_a_plugins_sessions_bring_the_switches_they_follow(self):
        _, st = self.serve(support.as_person("toolbox.py"), SPLICED_RUNNER="none", PYTHONPATH=GOOD)
        self.assertEqual([s["id"] for s in st["switches"]], ["fence", "web"])

    def test_with_no_sessions_there_is_nothing_to_choose(self):
        self.assertEqual(self.py("print(limits.status()['switches'])", SPLICED_RUNNER="none"), "[]")


if __name__ == "__main__":
    unittest.main()
