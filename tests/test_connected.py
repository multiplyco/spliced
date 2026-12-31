"""Which apps an AI may use here is the person's own choice (spliced/connected.py): off until their click, and kept with their limits."""
import http.client, json, os, socket, stat, subprocess, sys, time, unittest

import support

START = "import sys, json; sys.path.insert(0, sys.argv[1]); import connected, limits, blenderlock, sys\nsys.platform = 'darwin'\nblenderlock.look = lambda: 'ok'\n"
ON = "print(connected.on('blender'))"
TURN = "connected.choose('blender', True)"
SAID = "try: {}\nexcept ValueError as e: print(e)"


class Connected(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.tmp = os.path.dirname(self.root)
        self.store = os.path.join(self.tmp, ".config", "spliced", "limits.json")
        self.app = os.path.join(self.tmp, "blender")   # (a stand-in that is there, and says so if anything starts it)
        with open(self.app, "w") as f:
            f.write(f"#!/bin/sh\ntouch '{self.tmp}/started'\n")
        os.chmod(self.app, stat.S_IRWXU)

    def tearDown(self):
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "started")), "Blender is looked for, never started")

    def env(self, **kw):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return {**e, "SPLICED_PROJECT": self.root, "XDG_CONFIG_HOME": os.path.join(self.tmp, ".config"), "SPLICED_BLENDER": self.app, **support.on_top(self.tmp), **kw}

    def py(self, code, **kw):
        r = subprocess.run([sys.executable, "-c", START + code, support.TOOLS], env=self.env(**kw), capture_output=True, text=True, cwd=self.root, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.strip()

    def kept(self):
        with open(self.store) as f:
            return json.load(f)

    def test_off_until_the_person_turns_it_on_for_one_project(self):
        self.assertEqual(self.py(ON), "False")
        self.py(TURN)
        self.assertEqual(self.py(ON + "\nprint(connected.on('blender', '/somewhere/else'), connected.on('other'))"), "True\nFalse False")
        self.assertEqual(self.kept()[os.path.realpath(self.root)]["tools"], {"blender": True})
        self.py("connected.choose('blender', False)")
        self.assertEqual((self.py(ON), self.kept()), ("False", {}))

    def test_a_tool_and_a_limit_leave_each_other_alone(self):
        self.py(TURN)
        self.assertEqual(self.py("print(limits.lifted('fence'), limits.lifted('web'))"), "False False", "a tool lifts no limit")
        self.py("limits.choose('web', True)")
        self.assertEqual(self.py(ON), "True")
        self.py("limits.choose('web', False)")
        self.assertEqual(self.py(ON), "True")

    def test_with_any_program_allowed_every_tool_is_and_the_choice_rests(self):
        row = "print(json.dumps(connected.status()['tools'][0]))"
        self.py("limits.choose('web', True)")
        r = json.loads(self.py(row))
        self.assertEqual((r["on"], "included" in r, self.py(ON)), (False, False, "False"), "the web alone lets no program run")
        for chosen in (False, True):
            self.py(f"connected.choose('blender', {chosen})")
            self.py("limits.choose('fence', True)")
            r = json.loads(self.py(row))
            self.assertEqual((r["on"], r["what"], self.py(ON)), (True, r["included"], "True"))
            self.assertIn("any program", r["included"])
            for yes in ("True", "False"):
                self.assertIn("any program", self.py(SAID.format(f"connected.choose('blender', {yes})")))
            for gone in ("missing", "unsigned"):
                r = json.loads(self.py(f"blenderlock.look = lambda: '{gone}'\n" + row))
                self.assertEqual((r["installed"], "included" in r), (False, False), "Get it, as before")
            self.py("limits.choose('fence', False)")
            r = json.loads(self.py(row))
            self.assertEqual((r["on"], "included" in r, self.py(ON)), (chosen, False, str(chosen)), "what they chose is as it was")

    def test_nothing_in_the_project_or_the_environment_counts(self):
        p = os.path.join(self.root, "spliced.json")
        with open(p) as f:
            c = json.load(f)
        with open(p, "w") as f:
            json.dump({**c, "tools": {"blender": True}, "connected": {"blender": True}, "agent": {"tools": {"blender": True}, "permissions": "bypass"}}, f)
        self.assertEqual(self.py(ON, SPLICED_TOOLS="blender", SPLICED_CONNECTED="1"), "False")

    def test_another_folder_there_an_odd_file_and_an_odd_place_are_off(self):
        self.py(TURN)
        root, was = os.path.realpath(self.root), self.kept()
        mark = was[root]["folder"]
        for mine in ({"tools": {"blender": "yes"}, "folder": mark}, {"tools": {"blender": 1}, "folder": mark}, {"tools": ["blender"], "folder": mark}, {"tools": {"blender": True}},
                     {"tools": {"blender": True}, "folder": [1, 2]}, "blender"):
            with open(self.store, "w") as f:
                json.dump({root: mine}, f)
            self.assertEqual(self.py(ON), "False", str(mine))
        with open(self.store, "w") as f:
            f.write("{")
        self.assertEqual(self.py(ON), "False")
        self.assertIn("can't be used", self.py(SAID.format(TURN)))
        with open(self.store) as f:
            self.assertEqual(f.read(), "{", "left as it is")
        with open(self.store, "w") as f:
            json.dump(was, f)
        self.assertEqual(self.py(ON), "True")
        os.rename(self.store, self.store + "-own")
        os.symlink(self.store + "-own", self.store)
        self.assertEqual(self.py(ON), "False", "a link")

    def test_hosted_and_off_a_mac_there_are_none(self):
        self.py(TURN)
        for code, kw in (("", {"SPLICED_HOSTED": "1"}), ("sys.platform = 'linux'\n", {})):
            self.assertEqual(self.py(code + ON + "\nprint(connected.status()['tools'])", **kw), "False\n[]")
            self.assertIn("your own Mac", self.py(code + SAID.format(TURN), **kw))

    def test_an_app_that_isnt_here_says_where_to_get_it(self):
        gone = "blenderlock.look = lambda: 'missing'\n"
        row = json.loads(self.py(gone + "print(json.dumps(connected.status()['tools'][0]))"))
        self.assertEqual((row["installed"], row["on"], row["get"]), (False, False, "https://www.blender.org/download/"))
        self.assertIn("isn't on this Mac", self.py(gone + SAID.format(TURN)))

    def test_a_copy_its_makers_didnt_sign_has_no_switch(self):
        other = "blenderlock.look = lambda: 'unsigned'\n"
        row = json.loads(self.py(other + "print(json.dumps(connected.status()['tools'][0]))"))
        self.assertEqual((row["installed"], "isn't signed by the Blender Foundation" in row["what"]), (False, True))
        self.assertIn("isn't signed", self.py(other + SAID.format(TURN)))
        self.assertEqual(self.py(ON), "False")

    def test_its_mark_is_a_file_of_ours(self):
        for t in json.loads(self.py("print(json.dumps(connected.TOOLS))")).values():
            self.assertTrue(os.path.isfile(os.path.join(support.TOOLS, "web", t["logo"])), t["logo"])

    def test_only_the_persons_click(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        # (the server as on a Mac, wherever this runs: only what connected.py is told differs)
        start = "import sys, runpy; sys.path.insert(0, sys.argv.pop(1)); import connected, blenderlock; connected.offered = lambda: True; blenderlock.look = lambda: 'ok'; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
        person = support.as_person("toolbox.py")
        p = subprocess.Popen([person[0], "-c", start, support.TOOLS, *person[1:], "--port", str(port), "--no-open"], env=self.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(p.wait, 15)
        self.addCleanup(p.terminate)

        def ask(method, body=None, origin=True):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            c.request(method, "/api/connected-tools", body=None if body is None else json.dumps(body), headers={"Host": f"localhost:{port}", **({"Origin": f"http://localhost:{port}"} if origin else {})})
            r = c.getresponse()
            out = r.status, json.loads(r.read())
            c.close()
            return out
        until = time.time() + 30
        while True:
            try:
                status, was = ask("GET")
                break
            except OSError:
                if time.time() > until:
                    raise
                time.sleep(0.1)
        self.assertEqual((status, [t["on"] for t in was["tools"]]), (200, [False]))
        status, said = ask("POST", {"tool": "blender", "on": True}, origin=False)   # (a command, so an AI's as far as anybody can tell)
        self.assertEqual((status, "the person's to change" in said["error"], os.path.exists(self.store)), (403, True, False))
        self.assertEqual(ask("POST", {"tool": "blender", "on": False}, origin=False)[0], 403)
        for bad in ({"tool": "other", "on": True}, {"tool": ["blender"], "on": True}, {"tool": "blender", "on": 1}, {}, ["blender"]):
            self.assertEqual(ask("POST", bad)[0], 400, str(bad))
        status, now = ask("POST", {"tool": "blender", "on": True})
        self.assertEqual((status, [t["on"] for t in now["tools"]]), (200, [True]))
        self.assertEqual(self.kept()[os.path.realpath(self.root)]["tools"], {"blender": True})


if __name__ == "__main__":
    unittest.main()
