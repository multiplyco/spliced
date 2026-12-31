"""Looking at a film from a plan before a render (spliced/look.py, planpage.py): the page built fresh, what it may load, and the answer.
A stand-in plays HyperFrames: it writes down what it was given and finds what a file says. With HYPERFRAMES_CLI set, the real one runs too."""
import base64, hashlib, json, os, re, shutil, signal, subprocess, sys, time, unittest

import support
import test_plan

STAND_IN = r"""#!/usr/bin/env python3
import json, os, struct, subprocess, sys, time, zlib
here, args = os.path.dirname(os.path.abspath(__file__)), sys.argv[1:]
page = open("index.html").read()
with open(os.path.join(here, "asked.jsonl"), "a") as f:
    f.write(json.dumps({"args": args, "page": page, "files": sorted(os.path.relpath(os.path.join(d, n)) for d, _, ns in os.walk(".") for n in ns), "cwd": os.getcwd(),
                        "node": os.environ.get("NODE_OPTIONS", ""), "hosts": os.environ.get("SPLICED_PAGE_HOSTS"), "alone": os.environ.get("HYPERFRAMES_NO_WARM_CHECK"), "for": os.getppid()}) + "\n")
if os.path.exists(os.path.join(here, "child")):
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", here], stdout=subprocess.DEVNULL)
if os.path.exists(os.path.join(here, "slow")):
    time.sleep(60)
if os.path.exists(os.path.join(here, "broken")):
    print("Error: /secret/place/index.html"); sys.exit(1)
if args[0] == "check":
    print(open(os.path.join(here, "report.json")).read())
else:
    out = args[args.index("--out") + 1]
    os.makedirs(out)
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    w, h, dots = (768, 432, os.urandom) if os.path.exists(os.path.join(here, "noisy")) else (64, 36, lambda n: b"\x20" * n)
    for n, t in enumerate(args[args.index("--at") + 1].split(",")):
        with open(os.path.join(out, f"frame-{n:02}-at-{t}s.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + dots(3 * w) for _ in range(h)))) + chunk(b"IEND", b""))
"""
FOUND = {"ok": False, "layout": {"findings": [
    {"code": "container_overflow", "severity": "warning", "time": 1.0, "selector": "#scene-open > div:nth-of-type(1) > i:nth-of-type(1)", "overflow": {"left": 300}},
    {"code": "text_box_overflow", "severity": "error", "time": 1.2, "selector": "#scene-open > div > h1", "text": "Checkout, done", "overflow": {"right": 41.2, "left": 0}, "message": "see /secret/place"}]},
    "contrast": {"findings": [{"code": "contrast_aa_failure", "severity": "error", "time": 4, "selector": "div > p", "text": "faster", "ratio": 1.19, "requiredRatio": 3}]},
    "lint": {"findings": [{"code": "nested_structure_needs_subcomposition", "severity": "warning", "time": 0}, {"code": "/secret/place", "severity": "error"}, {"code": "audio_none", "severity": "info", "time": 0, "selector": "[data-composition-id]"}]}}


class Standing(test_plan.Asking):
    """A project where a stand-in plays HyperFrames."""

    def setUp(self):
        super().setUp()
        self.bin = os.path.dirname(self.root)
        self.cli = os.path.join(self.bin, "hyperframes")
        for name, text in ((self.cli, STAND_IN), (os.path.join(self.bin, "report.json"), json.dumps(FOUND))):
            with open(name, "w") as f:
                f.write(text)
        os.chmod(self.cli, 0o755)
        self.env.update(HYPERFRAMES_CLI=self.cli, HOME=self.bin, XDG_CACHE_HOME=os.path.join(self.bin, "cache"))
        self.addCleanup(self.stop)

    def stop(self):
        with open(os.path.join(self.bin, "over"), "w"):
            pass
        for p in subprocess.run(["pgrep", "-f", self.bin], capture_output=True, text=True).stdout.split():
            try:
                os.kill(int(p), signal.SIGKILL)
            except OSError:
                pass

    def flag(self, name, on=True):
        p = os.path.join(self.bin, name)
        open(p, "w").close() if on else os.remove(p)

    def asked(self):
        p = os.path.join(self.bin, "asked.jsonl")
        with open(p) as f:
            return [json.loads(x) for x in f]

    def kill_the_one_for(self, words):
        """Kill the engine's process that runs HyperFrames for the film with these words. (Not found by its look's id: the same film in
        another copy of these tests, running beside this one, has the same.)"""
        until = time.monotonic() + 30
        while True:
            mine = [r["for"] for r in (self.asked() if os.path.exists(os.path.join(self.bin, "asked.jsonl")) else []) if words in r["page"]]
            if mine:
                return os.kill(mine[0], signal.SIGKILL)
            self.assertLess(time.monotonic(), until, "it never started")
            time.sleep(0.05)

    def none_left(self):
        """Nothing a stand-in started still runs. (One that was just killed may be listed for a moment more; left alone it runs a minute.)"""
        until = time.monotonic() + 10
        while subprocess.run(["pgrep", "-f", "time.sleep.60.*" + self.bin], capture_output=True, text=True).stdout:
            self.assertLess(time.monotonic(), until, "it goes on")
            time.sleep(0.1)


class Look(Standing):
    def look(self, call, **env):
        got = self.ask("look", call, **env)
        until = time.monotonic() + 60
        while got.get("state") == "running" and time.monotonic() < until:
            got = self.ask("look", {"look": got["look"]}, **env)
        return got

    # ---- the answer
    def test_a_look_says_what_is_wrong_and_shows_each_scene(self):
        v = self.start()["version"]
        first = self.ask("look", {"film": "acme-launch", "version": v})
        self.assertEqual((first["ok"], first["film"], first["version"], first["current"]), (True, "acme-launch", v, True), (first, self.said))
        got = self.look({"look": first["look"]})
        self.assertEqual(got["state"], "done", got)
        self.assertEqual(got["problems"], [{"code": "text_box_overflow", "severity": "error", "scene": "open", "field": "title", "at": 1.2, "over_px": {"right": 42}},
                                           {"code": "contrast_aa_failure", "severity": "error", "scene": "fast", "field": "label", "at": 4, "ratio": 1.19, "needed": 3},
                                           {"code": "audio_none", "severity": "info", "at": 0}])
        self.assertEqual([(f["scene"], f["at"], f["width"], f["height"]) for f in got["frames"]], [("open", 2.55, 768, 432), ("fast", 5.05, 768, 432), ("look", 8.05, 768, 432), ("end", 11.05, 768, 432)])
        for f in got["frames"]:
            self.assertEqual(base64.b64decode(f["jpeg"])[:3], b"\xff\xd8\xff")
        self.assertNotIn("secret", json.dumps(got))
        ran = len(self.asked())
        self.assertEqual(self.ask("look", {"film": "acme-launch", "version": v})["look"], got["look"], "the same version is the same look")
        self.assertEqual(len(self.asked()), ran, "and nothing ran again")
        new = self.ask("write", {"film": "acme-launch", "version": v, "edits": [{"op": "retime", "scene": "open", "dur": 4}]})["version"]
        self.assertFalse(self.ask("look", {"look": got["look"]})["current"])
        self.no(self.ask("look", {"film": "acme-launch", "version": v}), "moved_on")
        self.assertNotEqual(self.ask("look", {"film": "acme-launch", "version": new})["look"], got["look"])

    def test_the_scenes_to_show_can_be_named(self):
        v = self.start()["version"]
        self.assertEqual([f["scene"] for f in self.look({"film": "acme-launch", "version": v, "scenes": ["end", "open"]})["frames"]], ["open", "end"])
        self.no(self.ask("look", {"film": "acme-launch", "version": v, "scenes": ["gone"]}), "problems")
        for bad in ("open", [], ["open"] * 13):
            self.no(self.ask("look", {"film": "acme-launch", "version": v, "scenes": bad}), "bad_call")
        many = self.ask("start", {"title": "Long", "scenes": [{"id": f"s{n}", "type": "title", "dur": 1, "title": "Hi"} for n in range(30)]})
        self.assertEqual(len(self.look({"film": "long", "version": many["version"]})["frames"]), 12)

    def test_what_is_refused(self):
        v = self.start()["version"]
        for call in ({}, {"film": "acme-launch"}, {"look": "0" * 16, "film": "acme-launch"}, {"film": "acme-launch", "version": v, "page": "x"}):
            self.no(self.ask("look", call), "bad_call")
        for lid in ("0" * 16, "../../x", "", 7, ["a"], "0" * 16 + "\n"):
            self.no(self.ask("look", {"look": lid}), "no_look")
        self.no(self.ask("look", {"film": "none", "version": v}), "no_film")
        os.remove(self.file("acme-launch", "assets", "library", "f1x7u0.png"))
        got = self.ask("look", {"film": "acme-launch", "version": v})
        self.no(got, "missing_media")
        self.assertEqual(got["missing"], ["uploads/f1x7u0"])

    # ---- the page
    def test_the_page_is_made_from_the_plan_alone(self):
        v = self.start()["version"]
        os.makedirs(self.file("acme-launch", "compositions"))
        os.makedirs(self.file("acme-launch", "kit"))
        for name in (("index.html",), ("compositions", "open.html"), ("kit", "motion.js")):
            self.put("<html><head></head><script>mine()</script></html>", "acme-launch", *name)
        self.assertEqual(self.look({"film": "acme-launch", "version": v})["state"], "done")
        for run in self.asked():
            self.assertEqual([f for f in run["files"] if f != "film.json"], ["assets/library/f1x7u0.png", "index.html"])
            self.assertNotIn("mine()", run["page"])
            self.assertFalse(run["cwd"].startswith(self.root), "outside the project")
            self.assertFalse(os.path.exists(run["cwd"]), "and gone afterwards")
            self.assertRegex(run["page"], r'<head[^>]*>\n<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; ')
        self.assertEqual(self.text("acme-launch", "index.html"), "<html><head></head><script>mine()</script></html>")

    def test_the_saved_plan_is_held_to_the_list(self):
        v = self.start()["version"]
        plan = json.loads(self.text("acme-launch", "film.json"))
        plan["scenes"][0] = {"id": "open", "type": "html", "dur": 2, "src": "compositions/open.html"}
        self.put(json.dumps(plan), "acme-launch", "film.json")
        self.no(self.ask("look", {"film": "acme-launch", "version": v}), "outside_rules")

    def test_what_a_page_may_load_is_a_setting(self):
        font = {"theme": {"font": "Inter", "font_source": "google"}}
        v = self.start(**font)["version"]
        call = {"film": "acme-launch", "version": v}
        self.assertEqual(self.look(call)["state"], "done")
        usual = self.asked()[-1]
        self.assertIn("https://fonts.googleapis.com/css2", usual["page"])
        self.assertEqual((usual["node"], usual["hosts"]), (support.NODES, None))
        self.assertEqual(usual["alone"], "1", "nothing of HyperFrames goes on running after a look")
        got = self.look(call, SPLICED_PAGE_ADDRESSES="https://cdn.jsdelivr.net/npm/gsap@3.14.2/")
        self.assertEqual(got["problems"][0], {"code": "typeface_not_here", "severity": "warning", "typeface": "Inter"})
        run = self.asked()[-1]
        self.assertNotIn("googleapis", run["page"])
        self.assertIn("pagenet.cjs", run["node"])
        self.assertEqual(run["hosts"], "cdn.jsdelivr.net")
        self.no(self.ask("look", call, SPLICED_PAGE_ADDRESSES=""), "not_ready")
        for bad in ("http://acme.example/", "https://acme.example/; script-src *", "https://*/", "*", "https://acme.example"):
            self.no(self.ask("look", call, SPLICED_PAGE_ADDRESSES=bad), "not_set_up")

    def test_copies_are_used_in_place_of_addresses_and_checked(self):
        import hf
        copies = os.path.join(self.bin, "copies")
        os.makedirs(copies)
        files = {"gsap.min.js": b"/* gsap */", "inter.css": b"@font-face{font-family:Inter;src:url(inter.woff2)}", "inter.woff2": b"wOF2"}
        for n, b in files.items():
            with open(os.path.join(copies, n), "wb") as f:
                f.write(b)
        doc = {"addresses": {hf.GSAP: "gsap.min.js", "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap": "inter.css"},
               "files": {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}}

        def listed(d):
            with open(os.path.join(copies, "files.json"), "w") as f:
                json.dump(d, f)
        listed(doc)
        v = self.start(theme={"font": "Inter", "font_source": "google"})["version"]
        call, env = {"film": "acme-launch", "version": v}, {"SPLICED_PAGE_ADDRESSES": "", "SPLICED_PAGE_FILES": copies}
        self.assertEqual(self.look(call, **env)["state"], "done")
        run = self.asked()[-1]
        self.assertEqual([f for f in run["files"] if f.startswith("page-files/")], ["page-files/gsap.min.js", "page-files/inter.css", "page-files/inter.woff2"])
        self.assertEqual([a for a in re.findall(r"https?://[^\s\"'<>)]+", run["page"]) if "w3.org" not in a], [])
        for change in ({"files": {**doc["files"], "inter.woff2": "0" * 64}}, {"files": {k: h for k, h in doc["files"].items() if k != "inter.woff2"}},
                       {"addresses": {hf.GSAP: "../gsap.min.js"}}, {"files": 7}):
            listed({**doc, **change})
            self.no(self.ask("look", call, **env), "not_set_up")

    def test_addresses_are_found_however_they_are_written(self):
        import planpage
        for text, want in (('<img src="//a.example/x">', ["//a.example/x"]), ("url( '//a.example/y')", ["//a.example/y"]), ("@import '//a.example/z'", ["//a.example/z"]), ("WSS://a.example", ["WSS://a.example"]), ("a // b", [])):
            self.assertEqual(planpage.addresses(text), want)
        for text in ("a" * 10 ** 6, "a." * 10 ** 6, "src=" + " " * 10 ** 6, "src=" * 10 ** 6, "url(" + " " * 10 ** 6, "//" * 10 ** 6):   # (one pass, however big the page)
            t = time.process_time()
            planpage.addresses(text)
            self.assertLess(time.process_time() - t, 3, text[:6])
        may = ("https://a.example/lib/",)
        self.assertEqual([planpage._on(a, may) for a in ("https://a.example/lib/x.js", "https://a.example/lib/../x.js", "https://a.example/lib/%2e%2e/x", "https://a.example/libx", "https://a.example.evil/lib/")],
                         [True, False, False, False, False])

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_hyperframes_own_process_reaches_only_the_list(self):
        code = """const net=require("net"),s=net.createServer(c=>c.end()).listen(0,"127.0.0.1",async()=>{const p=s.address().port,out=[];
          for(const a of [[p],[p,"127.0.0.1"],[{port:p,host:"localhost"}],[9,"other.invalid"],["9","other.invalid"],[{port:9,host:"192.0.2.1"}],[{port:9,host:"listed.invalid"}]])
            out.push(await new Promise(y=>{const c=net.connect(...a);c.on("connect",()=>{y("open");c.destroy()});c.on("error",e=>y(e.code))}));
          out.push(await fetch("http://other.invalid/").then(()=>"open",e=>e.cause.code));console.log(JSON.stringify(out));s.close()})"""
        r = subprocess.run(["node", "--require", os.path.join(support.TOOLS, "pagenet.cjs"), "-e", code], capture_output=True, text=True, timeout=60, env={**self.env, "SPLICED_PAGE_HOSTS": "listed.invalid"})
        got = json.loads(r.stdout or r.stderr)
        self.assertEqual(got[:6] + got[7:], ["open", "open", "open", "ECONNREFUSED", "ECONNREFUSED", "ECONNREFUSED", "ECONNREFUSED"])
        self.assertNotEqual(got[6], "ECONNREFUSED", "one on the list is looked up")

    # ---- a look that goes wrong
    def test_a_look_that_fails_says_so_and_can_be_started_again(self):
        v = self.start()["version"]
        call = {"film": "acme-launch", "version": v}
        self.flag("broken")
        got = self.look(call)
        self.assertEqual((got["ok"], got["state"], got["code"]), (True, "failed", "look_failed"))
        self.assertNotIn("secret", json.dumps(got))
        self.flag("broken", False)
        self.assertEqual(self.look(call)["state"], "done")

    def test_a_look_that_was_killed_is_lost_and_two_run_at_once(self):
        self.flag("slow")
        looks = []
        for n in range(3):
            v = self.ask("start", {"title": f"Film {n}", "scenes": [{"id": "open", "type": "title", "dur": 3, "title": f"Words{n}"}]})["version"]
            looks.append(self.ask("look", {"film": f"film-{n}", "version": v}))
        self.assertEqual([x.get("state") for x in looks[:2]], ["running", "running"], looks)
        self.no(looks[2], "busy")
        self.kill_the_one_for("Words0")
        got = self.ask("look", {"look": looks[0]["look"]})
        self.assertEqual((got["state"], got["code"]), ("failed", "look_lost"))

    def test_everything_a_look_started_ends_with_it(self):
        v = self.start()["version"]
        self.flag("child")
        self.assertEqual(self.look({"film": "acme-launch", "version": v})["state"], "done")
        self.none_left()

    def test_an_address_in_the_page_that_isnt_on_the_list_stops_it(self):
        v = self.start()["version"]
        got = self.broken("""was = hf.compile_film
def more(d, *a, **k):
    r = was(d, *a, **k)
    p = os.path.join(d, "index.html")
    t = open(p).read()
    open(p, "w").write(t.replace("</body>", "<img src='https://other.example/x.png'></body>"))
    return r
hf.compile_film = more""", "look", {"film": "acme-launch", "version": v})
        self.no(got, "failed")
        self.assertFalse(os.path.exists(os.path.join(self.bin, "asked.jsonl")), "and nothing ran")

    def test_with_the_addresses_set_hyperframes_has_to_be_here(self):
        v = self.start()["version"]
        how = "import hfcli; hfcli.available = lambda: True; hfcli.argv = lambda *a, **k: ['npx', '--yes', 'hyperframes', *a]; os.environ['SPLICED_PAGE_ADDRESSES'] = 'https://cdn.jsdelivr.net/npm/gsap@3.14.2/'"
        self.no(self.broken(how, "look", {"film": "acme-launch", "version": v}), "not_ready")

    def test_the_newest_looks_are_kept(self):
        v = self.start()["version"]
        there = os.path.join(self.root, ".cache", "looks")
        for n in range(35):
            os.makedirs(os.path.join(there, f"{n:016x}"))
            os.utime(os.path.join(there, f"{n:016x}"), (1000 + n, 1000 + n))
        got = self.look({"film": "acme-launch", "version": v})
        self.assertEqual(got["state"], "done")
        self.assertEqual(sorted(os.listdir(there)), sorted([f"{n:016x}" for n in range(6, 35)] + [got["look"]]))

    def test_a_frame_is_made_small_enough_to_send(self):
        self.flag("noisy")
        v = self.start()["version"]
        got = self.look({"film": "acme-launch", "version": v, "scenes": ["open"]})
        self.assertEqual(got["state"], "done", got)
        self.assertLessEqual(len(base64.b64decode(got["frames"][0]["jpeg"])), 150_000)

    def test_over_mcp_the_frames_are_pictures(self):
        v = self.start()["version"]
        lid = self.look({"film": "acme-launch", "version": v})["look"]
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "film_look", "arguments": {"look": lid}}})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"], input=line + "\n", capture_output=True, text=True, env=self.env, timeout=60)
        got = json.loads(r.stdout)["result"]
        self.assertEqual([c["type"] for c in got["content"]], ["text"] + ["image"] * 4)
        self.assertEqual([(f["picture"], "jpeg" in f) for f in got["structuredContent"]["frames"]], [(n, False) for n in range(4)])
        self.assertEqual(json.loads(got["content"][0]["text"]), got["structuredContent"])


if __name__ == "__main__":
    unittest.main()
