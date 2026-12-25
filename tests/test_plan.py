"""A film directed from a plan (spliced/plan.py): `spliced plan start|write|read`, and the MCP tools that are those commands."""
import concurrent.futures, copy, json, os, subprocess, sys, unittest

import support

SCENES = [{"id": "open", "type": "title", "dur": 3, "title": "Checkout, *done*", "kicker": "Acme"},
          {"id": "fast", "type": "stat", "dur": 2.5, "value": 42, "suffix": "%", "label": "faster"},
          {"id": "look", "type": "media", "dur": 3, "src": "uploads/f1x7u0"},
          {"id": "end", "type": "endcard", "dur": 3, "cta": "Start free", "url": "acme.example"}]


class Plan(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}

    def ask(self, tool, call, **env):
        raw = call if isinstance(call, bytes) else json.dumps(call).encode()
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "plan", tool], input=raw, capture_output=True,
                           env={**self.env, **env}, timeout=60)
        self.assertEqual(r.stdout.count(b"\n"), 1, r.stdout + r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(r.returncode, 0 if got["ok"] else 1)
        self.assertTrue(got["say"])
        self.assertNotIn(self.root, r.stdout.decode(), "no path in an answer")
        self.said = r.stderr.decode()
        return got

    def start(self, **more):
        env = more.pop("env", {})
        got = self.ask("start", {"title": "Acme launch", "scenes": SCENES, **more}, **env)
        self.assertTrue(got["ok"], (got, self.said))
        return got

    def no(self, got, code, *problems):
        self.assertEqual((got["ok"], got.get("code")), (False, code), (got, self.said))
        if problems:
            self.assertEqual([(p["code"], p.get("scene"), p.get("field")) for p in got["problems"]], list(problems))

    def file(self, *names):
        return os.path.join(self.root, "videos", *names)

    def text(self, *names):
        with open(self.file(*names), encoding="utf-8") as f:
            return f.read()

    def put(self, text, *names):
        with open(self.file(*names), "w", encoding="utf-8") as f:
            f.write(text)

    # ---- start, read, write
    def test_a_film_is_started_read_back_and_changed(self):
        got = self.start()
        self.assertEqual((got["film"], got["scenes"], got["seconds"], got["format"], got["missing"]), ("acme-launch", 4, 11.5, "1920x1080", []))
        self.assertIn("Checkout,", self.text("acme-launch", "index.html"), "the app has a page to play")
        self.assertTrue(os.path.isfile(self.file("acme-launch", "assets", "library", "f1x7u0.png")), "the library's picture is the film's own now")
        back = self.ask("read", {"film": "acme-launch"})
        self.assertEqual((back["version"], back["yours"], back["plan"]["scenes"]), (got["version"], True, SCENES), "media reads back by its library name")
        new = self.ask("write", {"film": "acme-launch", "version": got["version"], "edits": [
            {"op": "set", "scene": "open", "set": {"title": "Globex", "kicker": None}}, {"op": "retime", "scene": "fast", "dur": 4},
            {"op": "add", "scene": {"id": "why", "type": "list", "dur": 3, "items": ["One", "Two"]}, "after": "open"}, {"op": "move", "scene": "look", "to": 1},
            {"op": "film", "set": {"theme": {"accent": "#FF0000"}}}]})
        self.assertTrue(new["ok"], (new, self.said))
        self.assertEqual((new["seconds"], len(new["changed"])), (16, 5))
        self.assertNotEqual(new["version"], got["version"])
        back = self.ask("read", {"film": "acme-launch"})
        self.assertEqual([s["id"] for s in back["plan"]["scenes"]], ["look", "open", "why", "fast", "end"])
        self.assertEqual(back["version"], new["version"])

    def test_a_taken_name_makes_the_next_free_one(self):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            names = sorted(got["film"] for got in pool.map(lambda _: self.ask("start", {"title": "Acme launch", "scenes": SCENES[:2]}), range(4)))
        self.assertEqual(names, ["acme-launch", "acme-launch-2", "acme-launch-3", "acme-launch-4"])
        self.assertEqual(self.ask("start", {"title": "../../日本", "scenes": SCENES[:1]})["film"], "film")

    def test_a_refused_start_leaves_nothing(self):
        self.no(self.ask("start", {"title": "Bad", "scenes": [{"id": "a", "type": "html", "dur": 2, "src": "compositions/a.html"}]}), "problems", ("scene_type", "a", "type"))
        self.assertFalse(os.path.exists(self.file("bad")))

    # ---- the list
    def test_what_isnt_on_the_list_is_refused(self):
        title = {"id": "a", "type": "title", "dur": 2, "title": "Hi"}
        for change, *want in (
                ({"extra": 1}, "unknown_field", "a", "extra"), ({"type": "model"}, "scene_type", "a", "type"), ({"type": "illustration"}, "scene_type", "a", "type"),
                ({"title": "See https://acme.example"}, "address", "a", "title"), ({"title": "<b>Hi</b>"}, "markup", "a", "title"), ({"title": "{{x}}"}, "variable", "a", "title"),
                ({"title": "a\u0000b"}, "characters", "a", "title"), ({"title": "a\ud800"}, "characters", "a", "title"), ({"title": "x" * 61}, "too_long", "a", "title"),
                ({"title": ["Hi"]}, "not_text", "a", "title"), ({"title": ""}, "needed", "a", "title"), ({"dur": 0}, "number", "a", "dur"), ({"dur": True}, "number", "a", "dur"),
                ({"dur": 10 ** 400}, "number", "a", "dur"), ({"dur": float("nan")}, "number", "a", "dur"), ({"id": "a\n"}, "id", None, "scenes.1.id"), ({"in": "spin"}, "choice", "a", "in"),
                ({"in": ["rise"]}, "choice", "a", "in"), ({"fg": "red"}, "colour", "a", "fg"), ({"fg": "#112233\n"}, "colour", "a", "fg"), ({"bg": "assets/x.png"}, "media", "a", "bg"),
                ({"bg": "../x.png"}, "media", "a", "bg"), ({"bg": "uploads/none"}, "media", "a", "bg")):
            with self.subTest(change=change):
                self.no(self.ask("start", {"title": "T", "scenes": [{**title, **change}]}), "problems", tuple(want))
        for more, *want in (({"scripts": []}, "unknown_field", None, "scripts"), ({"variables": []}, "unknown_field", None, "variables"), ({"slug": "x"}, "unknown_field", None, "slug"), ({"owner": "x"}, "unknown_field", None, "owner")):
            self.no(self.ask("start", {"title": "T", "scenes": [title], **more}), "bad_call", tuple(want))
        for more, *want in (({"format": "9x9"}, "choice", None, "format"), ({"profile": "../acme"}, "profile", None, "profile"), ({"theme": {"css": "x"}}, "unknown_field", None, "theme.css"),
                            ({"theme": {"font": "x'}"}}, "typeface", None, "theme.font"), ({"motion": {"base": "none-such"}}, "choice", None, "motion.base")):
            self.no(self.ask("start", {"title": "T", "scenes": [title], **more}), "problems", tuple(want))
        for raw in (b"", b"[]", b"{", b"[" * 100000, b"\xff"):
            self.no(self.ask("start", raw), "bad_call")
        self.no(self.ask("start", b'{"title": "' + b"x" * 300000 + b'"}'), "bad_call", ("too_long", None, None))
        self.assertFalse(os.path.exists(self.file("t")))

    def test_the_list_is_written_out(self):
        import plan
        got = {t: sorted(f.rstrip("*") for f in plan.hf.SCENES[t]["fields"]) for t in plan.SCENES}   # (a field added to a scene is added here on purpose)
        self.assertEqual(got, {"title": ["kicker", "subtitle", "title"], "text": ["body", "heading"], "stat": ["decimals", "label", "prefix", "suffix", "value"], "list": ["heading", "items"],
                               "quote": ["by", "quote"], "media": ["caption", "fit", "src"], "split": ["body", "heading", "side", "src"], "device": ["caption", "frame", "heading", "src", "ui", "url"],
                               "logo": ["name", "src", "tagline"], "compare": ["heading", "left", "left_title", "right", "right_title"], "chart": ["bars", "heading", "suffix"], "endcard": ["cta", "logo", "title", "url"]})

    def test_limits_are_settings(self):
        self.no(self.ask("start", {"title": "T", "scenes": SCENES}, SPLICED_FILM_MAX_SCENES="2"), "problems", ("too_many", None, "scenes"))
        self.no(self.ask("start", {"title": "T", "scenes": SCENES}, SPLICED_FILM_MAX_SECONDS="5"), "problems", ("too_long", None, "scenes"))
        self.no(self.ask("start", {"title": "T", "scenes": SCENES}, SPLICED_FILM_MAX_SECONDS="lots"), "not_set_up")

    # ---- the version
    def test_an_old_version_never_overwrites_a_newer_one(self):
        old = self.start()["version"]
        edit = lambda n: self.ask("write", {"film": "acme-launch", "version": old, "edits": [{"op": "retime", "scene": "open", "dur": n}]})
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            got = list(pool.map(edit, (4, 5, 6, 7, 8, 9)))
        won = [g for g in got if g["ok"]]
        self.assertEqual(len(won), 1, got)
        self.assertEqual({(g["code"], g["version"]) for g in got if not g["ok"]}, {("moved_on", won[0]["version"])})

    def test_every_change_moves_the_version(self):
        v = self.start()["version"]
        subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "edit", "acme-launch", "retime", "open", "5"], env=self.env, check=True, capture_output=True)
        by_hand = subprocess.run([sys.executable, "-c", "import sys, hand; hand.change('acme-launch', {'scene': 'open', 'field': 'title', 'was': 'Checkout, *done*', 'to': 'By hand'})"],
                                 env={**self.env, "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS}, capture_output=True, text=True)
        self.assertEqual(by_hand.returncode, 0, by_hand.stderr)
        write = {"film": "acme-launch", "version": v, "edits": [{"op": "set", "scene": "open", "set": {"title": "Mine"}}]}
        got = self.ask("write", write)
        self.no(got, "moved_on")
        self.assertIn("By hand", self.text("acme-launch", "film.json"))
        got = self.ask("write", {**write, "version": got["version"]})
        self.assertEqual((got["ok"], got["replaced_by_hand"]), (True, 1), got)

    def test_all_the_edits_or_none(self):
        v, was = self.start()["version"], self.text("acme-launch", "film.json")
        ok = {"op": "retime", "scene": "open", "dur": 9}
        for e, code in (({"op": "retime", "scene": "gone", "dur": 2}, "no_scene"), ({"op": "set", "scene": "open", "set": {"type": "html"}}, "scene_type"), ({"op": "run"}, "edit"), ("x", "edit"),
                        ({"op": "remove", "scene": "open", "unlock": True}, "unknown_field"), ({"op": "film", "set": {"scenes": []}}, "unknown_field"), ({"op": "move", "scene": "open"}, "needed"), ({"op": "move", "scene": "open", "to": "x"}, "number"), ({"op": "move", "scene": "open", "to": 1.5}, "number"),
                        ({"op": "move", "scene": "open", "to": 0}, "number"),
                        ({"op": "set", "scene": "open", "set": {"id": None}}, "id"), ({"op": "add", "scene": SCENES[0]}, "id_taken"), ({"op": "set", "scene": "look", "set": {"src": "own/0123456789"}}, "media")):
            with self.subTest(edit=e):
                got = self.ask("write", {"film": "acme-launch", "version": v, "edits": [ok, e]})
                self.no(got, "problems")
                self.assertEqual(got["problems"][0]["code"], code)
        self.assertEqual(self.text("acme-launch", "film.json"), was)

    # ---- whose it is, and what the person locked
    def test_a_film_has_an_owner_when_one_is_set(self):
        a, b = {"SPLICED_FILM_OWNER": "user-a"}, {"SPLICED_FILM_OWNER": "user-b"}
        v = self.start(env=a)["version"]
        write = {"film": "acme-launch", "version": v, "edits": [{"op": "retime", "scene": "open", "dur": 4}]}
        self.no(self.ask("write", write, **b), "not_yours")
        self.assertFalse(self.ask("read", {"film": "acme-launch"}, **b)["yours"])
        self.assertTrue(self.ask("read", {"film": "acme-launch"}, **a)["yours"])
        self.assertTrue(self.ask("write", write, **a)["ok"])
        v = self.start()["version"]
        self.no(self.ask("write", {**write, "film": "acme-launch-2", "version": v}, **a), "not_yours")   # started with nobody named
        for env in ({"SPLICED_FILM_OWNER": ""}, {"SPLICED_FILM_OWNER": "a b"}, {"SPLICED_HOSTED": "1"}):
            self.no(self.ask("write", write, **env), "not_set_up")
        got = self.ask("read", {"film": "acme-launch"})
        self.assertTrue(got["yours"], "on a person's own computer every film is theirs")
        self.assertNotIn("user-a", json.dumps(got))

    def test_a_locked_scene_is_left_alone(self):
        v = self.start()["version"]
        self.put(json.dumps({"beats": {"fast": {"status": "approved"}}}), "acme-launch", "review.json")
        go = lambda *edits: self.ask("write", {"film": "acme-launch", "version": v, "edits": list(edits)})
        for e in ({"op": "retime", "scene": "fast", "dur": 4}, {"op": "remove", "scene": "fast"}, {"op": "film", "set": {"theme": {"bg": "#000000"}}}):
            got = go(e)
            self.no(got, "locked")
            self.assertEqual(got["scenes"], ["fast"])
        self.assertEqual(self.ask("read", {"film": "acme-launch"})["locked"], ["fast"])
        got = go({"op": "retime", "scene": "open", "dur": 4})
        self.assertTrue(got["ok"], got)
        v = got["version"]
        self.put("{", "acme-launch", "review.json")
        self.no(go({"op": "retime", "scene": "open", "dur": 5}), "unreadable")

    # ---- the plan already saved is held to the same list
    def test_a_saved_plan_outside_the_list_isnt_touched(self):
        v = self.start()["version"]
        was = json.loads(self.text("acme-launch", "film.json"))
        outside = os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png")
        os.symlink(outside, self.file("acme-launch", "assets", "out.png"))
        for change in ({"type": "html", "src": "compositions/x.html"}, {"type": "media", "src": "../../spliced.json"}, {"type": "media", "src": "assets/out.png"}, {"type": "media", "src": "film.json"}):
            plan = copy.deepcopy(was)
            plan["scenes"][2] = {"id": "look", "dur": 2, **change}
            self.put(json.dumps(plan), "acme-launch", "film.json")
            with self.subTest(change=change):
                self.no(self.ask("read", {"film": "acme-launch"}), "outside_rules")
                self.no(self.ask("write", {"film": "acme-launch", "version": v, "edits": [{"op": "remove", "scene": "look"}]}), "outside_rules")
        self.put(json.dumps(was), "acme-launch", "film.json")
        self.put("<html>mine</html>", "acme-launch", "index.html")
        self.no(self.ask("write", {"film": "acme-launch", "version": self.ask("read", {"film": "acme-launch"})["version"], "edits": [{"op": "retime", "scene": "open", "dur": 4}]}), "outside_rules")
        for name in ("none", "../acme-launch", "a/b", "", 7, "demo"):
            self.no(self.ask("read", {"film": name}), "no_film")

    def test_a_file_the_film_had_keeps_a_name_of_its_own(self):
        self.start()
        plan = json.loads(self.text("acme-launch", "film.json"))
        os.rename(self.file("acme-launch", "assets", "library", "f1x7u0.png"), self.file("acme-launch", "assets", "mine.png"))
        plan["scenes"][2]["src"] = "assets/mine.png"
        self.put(json.dumps(plan), "acme-launch", "film.json")
        got = self.ask("read", {"film": "acme-launch"})
        name = got["plan"]["scenes"][2]["src"]
        self.assertRegex(name, r"^own/[0-9a-f]{10}$")
        got = self.ask("write", {"film": "acme-launch", "version": got["version"], "edits": [{"op": "add", "scene": {"id": "again", "type": "split", "dur": 2, "heading": "Same", "src": name}}]})
        self.assertTrue(got["ok"], got)
        self.assertEqual(json.loads(self.text("acme-launch", "film.json"))["scenes"][-1]["src"], "assets/mine.png")

    def test_a_library_file_isnt_brought_over_a_link(self):
        v = self.ask("start", {"title": "Acme launch", "scenes": SCENES[:2]})["version"]
        os.makedirs(self.file("acme-launch", "assets", "library"))
        os.symlink(os.path.join(self.root, "spliced.json"), self.file("acme-launch", "assets", "library", "f1x7u0.png"))
        was = self.text("acme-launch", "film.json")
        self.no(self.ask("write", {"film": "acme-launch", "version": v, "edits": [{"op": "add", "scene": SCENES[2]}]}), "outside_rules")
        self.assertEqual(self.text("acme-launch", "film.json"), was)

    def test_a_picture_that_isnt_here_is_missing_not_refused(self):
        os.remove(os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png"))
        self.assertEqual(self.start()["missing"], ["uploads/f1x7u0"])
        self.assertEqual(self.ask("read", {"film": "acme-launch"})["missing"], ["uploads/f1x7u0"])

    # ---- over MCP
    def test_the_tools_answer_with_data(self):
        lines = [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}} for i, (n, a) in enumerate((
            ("film_start", {"title": "Acme launch", "scenes": SCENES}), ("film_plan", {"film": "acme-launch"}), ("film_plan", {}), ("film_write", {"film": "acme-launch", "version": "0", "edits": [{}]})))]
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "mcp"], input="\n".join(map(json.dumps, lines)) + "\n", capture_output=True, text=True, env=self.env, timeout=120)
        got = [json.loads(x)["result"] for x in r.stdout.splitlines()]
        self.assertEqual([g["isError"] for g in got], [False, False, False, True], r.stdout + r.stderr)
        for g in got:
            self.assertEqual(json.loads(g["content"][0]["text"]), g["structuredContent"])
        self.assertEqual(got[3]["structuredContent"]["code"], "moved_on")
        self.assertIn("endcard", got[2]["structuredContent"]["scene_types"])


if __name__ == "__main__":
    unittest.main()
