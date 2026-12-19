"""allows("keys") off (plugins.py, apikeys.own): a copy of Spliced where nobody adds or uses a service key of their own.

Nothing offers, takes or reads one, what .env holds stays in the file, and `spliced make` says one sentence. With no
plug-in, or one that allows them, everything is as it was. No provider is ever called: every service's address is a
closed port on this machine."""
import json, os, re, subprocess, sys, unittest

import support

PLUGIN = os.path.join(support.HERE, "plugin_standin")
CLOSED = "http://127.0.0.1:9"
SAYS = "Making voice, music, sound effects and pictures is coming. It isn't available yet."
SAVED = {"ELEVENLABS_API_KEY": "made-up-elevenlabs-key-0001", "AI_GATEWAY_API_KEY": "made-up-gateway-key-0002", "PEXELS_API_KEY": "made-up-pexels-key-0003"}
KEY = re.compile(r"\bkeys?\b|_API_KEY|_ACCESS_KEY|\$\d", re.I)   # a key, or a price


class OwnKeys(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.dotenv = os.path.join(self.root, ".env")
        with open(self.dotenv, "w") as f:
            f.write("".join(f"{k}={v}\n" for k, v in SAVED.items()))

    def run_it(self, *args, off=True, says=SAYS, project=True, **extra):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "STANDIN_", "ELEVENLABS", "AI_GATEWAY", "PEXELS_", "PIXABAY_", "UNSPLASH_"))}
        env.update({"SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_OFFLINE": "1", "PYTHONPATH": PLUGIN, **({"STANDIN_DENY": "keys"} if off else {}),
                    **({"STANDIN_MAKE_SAYS": says} if says else {}), **extra})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), *(["--project", self.root] if project else []), *args],
                           env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        left_out = re.compile(r"^The Spliced plug-in .* was left out:.*\n?", re.M)   # (what the stand-in gets wrong on purpose)
        return r.returncode, left_out.sub("", r.stdout + r.stderr)

    def ask(self, code, off=True, **extra):
        """What an engine module says, run as a tool in the project is."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_", "STANDIN_")) and k not in SAVED}
        env.update({"SPLICED_PROJECT": self.root, "PYTHONPATH": PLUGIN, **({"STANDIN_DENY": "keys"} if off else {}), **extra})
        r = subprocess.run([sys.executable, "-c", f"import sys, json; sys.path.insert(0, {support.TOOLS!r})\n" + code], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_saved_key_is_not_read_and_stays_in_the_file(self):
        with open(self.dotenv) as f:
            before = f.read()
        code = "import apikeys, stock, doctor\nprint(json.dumps([[apikeys.value(k) for k in %r], apikeys.status(), [s['id'] for s in stock.sources()], sorted(doctor._env_keys())]))" % list(SAVED)
        self.assertEqual(self.ask(code), [["", "", ""], [], ["nasa", "openverse"], []])
        got = self.ask(code, off=False)
        self.assertEqual(got[0], list(SAVED.values()), "with own keys on, as ever")
        self.assertEqual([k["id"] for k in got[1] if k["set"]], ["elevenlabs", "ai-gateway", "pexels"])
        self.assertIn("pexels", got[2])
        self.assertEqual(self.ask(code, **SAVED), [["", "", ""], [], ["nasa", "openverse"], []], "nor one in the person's own environment")
        with open(self.dotenv) as f:
            self.assertEqual(f.read(), before)

    def test_hosted_the_hosts_keys_still_work(self):
        code = "import apikeys, stock, make\nprint(json.dumps([apikeys.value('ELEVENLABS_API_KEY'), apikeys.value('AI_GATEWAY_API_KEY'), apikeys.status(), [c['id'] for c in make.choices('music')], make.not_yet('music'), bool(make.not_yet('image'))]))"
        self.assertEqual(self.ask(code, SPLICED_HOSTED="1", ELEVENLABS_API_KEY="the-hosts-placeholder"),
                         ["the-hosts-placeholder", "", [], ["elevenlabs-music", "connector", "file"], None, True], "the environment's, never the project's .env")

    def test_make_says_one_sentence(self):
        for args in (["music", "a calm bed"], ["music", "a calm bed", "--dry-run"], ["music", "x", "--provider", "elevenlabs-music"], ["voice", "Hello"],
                     ["effect", "a click"], ["image", "a kite"], ["image", "a kite", "--go-ahead"]):
            code, out = self.run_it("make", *args, SPLICED_MAKE_HOST_ELEVENLABS=CLOSED, SPLICED_MAKE_HOST_AI_GATEWAY=CLOSED)
            self.assertEqual(code, 3, out)
            self.assertEqual(out.splitlines()[0], SAYS)
            self.assertIn(f"make {args[0]} --file <the file>", out.splitlines()[1])
            self.assertEqual(len(out.splitlines()), 2, out)
            self.assertNotRegex(out, KEY)
        code, out = self.run_it("make", "music", "a calm bed", says=None)
        self.assertIn("Nothing here makes voice, music, sound effects or pictures yet.", out, "Spliced's own words, with no plug-in's")
        code, out = self.run_it("make", "music", "a calm bed", "--json")
        self.assertEqual((json.loads(out)["made"], json.loads(out)["said"][0]), (False, SAYS))

    def test_make_list_and_every_help_name_no_key_and_no_price(self):
        code, out = self.run_it("make")
        self.assertEqual((code, out.splitlines()[0], out.count(SAYS)), (0, SAYS, 1))
        self.assertIn("3d (3D model):", out)
        for args in (["make"], ["make", "list", "voice"], ["make", "--help"], ["stock"], ["stock", "sources"], []):
            _, out = self.run_it(*args)
            self.assertNotRegex(re.sub(r"keyboard|\.key\b", "", out), KEY, args)
        self.assertNotIn("Pexels", self.run_it("stock")[1])
        _, on = self.run_it(off=False)
        self.assertRegex(on, r"\n  keys +Service keys")
        self.assertIn("PEXELS_API_KEY", self.run_it("stock", off=False)[1])
        self.assertIn("a service Spliced calls with a key", self.run_it("make", "--help", off=False)[1])

    def test_a_plugins_own_service_ends_not_yet(self):
        """A service a plug-in adds with no key of the person's (it signs its own calls) is offered, and nothing says "not yet" for its kind."""
        code = ("import make, plugins\nr = {'id': 'house-music', 'kind': 'music', 'tier': 'service', 'name': 'House music', 'host': 'https://house.example',"
                " 'estimate': lambda q: (0, ''), 'make': lambda q, send: {'data': b''}}\nplugins.make_providers = lambda: [('house', r)]\n"
                "print(json.dumps([make.not_yet('music'), [c['id'] for c in make.choices('music') if c['ready']], bool(make.not_yet('image'))]))")
        self.assertEqual(self.ask(code), [None, ["house-music", "connector", "file"], True])

    def test_a_file_the_person_has_is_still_filed(self):
        p = os.path.join(self.root, "bed.mp3")
        with open(p, "wb") as f:
            f.write(b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 400)
        code, out = self.run_it("make", "music", "--file", p)
        self.assertEqual(code, 0, out)
        self.assertIn("assets/made/music/bed.mp3", out)

    def test_the_keys_command_is_gone_but_can_take_one_out(self):
        for args in ([], ["list"], ["set", "elevenlabs"], ["--help"]):
            code, out = self.run_it("keys", *args)
            self.assertEqual((code, out.strip()), (1, "Your own service keys aren't used in this copy of Spliced."))
        self.assertEqual(self.run_it("keys", "remove", "pexels")[0], 0)
        with open(self.dotenv) as f:
            self.assertEqual(f.read().count("\n"), 2)

    def test_the_app_takes_none(self):
        code = ("import apikeys\nout = []\nfor s in ('elevenlabs', 'ai-gateway', 'pexels'):\n    try:\n        apikeys.set_key(s, 'k' * 30); out.append('saved')\n"
                "    except ValueError as e: out.append(str(e))\nprint(json.dumps(out))")
        self.assertEqual(self.ask(code), ["Your own service keys aren't used in this copy of Spliced."] * 3)

    def test_setup_offers_no_key(self):
        code = "import doctor\nprint(json.dumps([i for i in doctor.check()['items'] if i['id'] in ('stock', 'voice')]))"
        for i in self.ask(code):
            self.assertNotIn("key", i)
            self.assertNotRegex(json.dumps(i), KEY)
        os.remove(self.dotenv)
        self.assertIn("keys set elevenlabs", json.dumps(self.ask(code, off=False)), "own keys on: Setup says where to add one")

    def test_agents_md_asks_for_no_key_and_an_older_one_is_put_right(self):
        p = os.path.join(self.root, "AGENTS.md")
        self.assertEqual(self.run_it("agents", "install", off=False)[0], 0)
        with open(p) as f:
            on = f.read()
        self.assertIn("they add them in Spliced's Settings, Service keys", on)
        with open(p, "w") as f:
            f.write("# Ours\n\n- Service keys (ours) are the person's: keep this line\n\n" + on)
        fix = "import cli\nprint(json.dumps(cli.keys_md(%r)))" % self.root
        self.assertIs(self.ask(fix, off=False), False, "own keys on: left as it is")
        self.assertIs(self.ask(fix), True)
        with open(p) as f:
            now = f.read()
        self.assertIn("keep this line", now, "outside Spliced's section, the project's own")
        self.assertNotIn("Settings, Service keys", now)
        self.assertNotIn("keys set", now)
        self.assertEqual(now.replace("# Ours\n\n- Service keys (ours) are the person's: keep this line\n\n", "").splitlines()[:5], on.splitlines()[:5])
        self.assertIn("The stand-in plug-in is here", now, "the lines around it stay")
        self.assertIn("<!-- spliced:end -->", now)
        self.assertIs(self.ask(fix), False, "once")
        self.run_it("agents", "install")
        with open(p) as f:
            self.assertNotIn("Settings, Service keys", f.read())

    def test_the_skills_never_send_anyone_for_a_key(self):
        for d in ("skills", os.path.join("kit", "managed", "docs")):
            for at, _, files in os.walk(os.path.join(support.TOOLS, d)):
                for f in files:
                    if f.endswith(".md"):
                        with open(os.path.join(at, f), encoding="utf-8") as fh:
                            self.assertNotRegex(fh.read(), r"(?i)elevenlabs\s+key|api.?key|service keys|keys set|\(a key", f)


if __name__ == "__main__":
    unittest.main()
