"""A film directed from a plan (spliced/film_plan.py): `spliced plan start|write|read`, and the MCP tools that are those commands."""
import concurrent.futures, copy, json, os, shutil, subprocess, sys, time, unittest

import support

SCENES = [{"id": "open", "type": "title", "dur": 3, "title": "Checkout, *done*", "kicker": "Acme"},
          {"id": "fast", "type": "stat", "dur": 2.5, "value": 42, "suffix": "%", "label": "faster"},
          {"id": "look", "type": "media", "dur": 3, "src": "uploads/f1x7u0"},
          {"id": "end", "type": "endcard", "dur": 3, "cta": "Start free", "url": "acme.example"}]


class Asking(unittest.TestCase):
    """A project, and how a tool is asked in it."""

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

    def python(self, code, *args, **env):
        """Python that has Spliced's modules and this project: what a program that hosts Spliced runs, or a tool with something in it broken."""
        r = subprocess.run([sys.executable, "-c", "import errno, json, os, sys\nimport film, hf, paths, film_plan as plan\n" + code, *args], capture_output=True, text=True, timeout=60,
                           env={**self.env, "SPLICED_PROJECT": self.root, "PYTHONPATH": support.TOOLS, **env})
        self.said = r.stderr
        return r

    def broken(self, how, tool, call):
        """A call's answer with one thing in the engine broken (`how`)."""
        r = self.python(how + "\nprint(json.dumps(plan.answer(sys.argv[1], sys.argv[2].encode())))", tool, json.dumps(call))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(self.root, r.stdout)
        return json.loads(r.stdout)


class Plan(Asking):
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
        import film_plan as plan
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
        got = self.ask("read", {"film": "acme-launch"}, **b)
        self.assertEqual((got["yours"], got["owner"]), (False, "other"))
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


class Films(Asking):
    """What keeps a film whole: its files, its version, its owner, and an answer that is true when something goes wrong."""

    def edit(self, version, *edits, film="acme-launch"):
        return {"film": film, "version": version, "edits": list(edits) or [{"op": "set", "scene": "open", "set": {"title": "Globex"}}]}

    def test_a_hundred_edits_and_no_more(self):
        v = self.start()["version"]
        e = {"op": "retime", "scene": "open", "dur": 4}
        self.no(self.ask("write", self.edit(v, *[e] * 101)), "bad_call", ("too_many", None, "edits"))
        self.assertTrue(self.ask("write", self.edit(v, *[e] * 100))["ok"])

    def test_a_library_file_that_leads_out_isnt_copied(self):
        out = os.path.join(os.path.dirname(self.root), "private.png")
        up = os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png")
        os.rename(up, out)
        os.symlink(out, up)
        self.assertEqual(self.start()["missing"], ["uploads/f1x7u0"])
        self.assertFalse(os.path.lexists(self.file("acme-launch", "assets", "library", "f1x7u0.png")))

    def test_only_what_is_in_the_uploads_folder_is_copied(self):
        up, own = (os.path.join(self.root, "library", *n) for n in (("uploads", "uploads.json"), ("private.png",)))
        shutil.copy(os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png"), own)
        with open(up) as f:
            was = json.load(f)
        for file in ("library/private.png", "library/uploads/../private.png"):
            with open(up, "w") as f:
                json.dump({**was, "items": [{**was["items"][0], "file": file}]}, f)
            got = self.start()
            self.assertEqual(got["missing"], ["uploads/f1x7u0"], file)
            self.assertFalse(os.path.lexists(self.file(got["film"], "assets", "library", "f1x7u0.png")))

    def test_a_film_that_leads_out_of_the_project_is_left_alone(self):
        v = self.start()["version"]
        out = os.path.join(os.path.dirname(self.root), "elsewhere")
        os.rename(self.file("acme-launch"), out)
        os.symlink(out, self.file("acme-launch"))
        self.no(self.ask("read", {"film": "acme-launch"}), "outside_rules", ("leads_out", None, None))
        self.no(self.ask("write", self.edit(v)), "outside_rules", ("leads_out", None, None))

    def test_a_folder_in_the_film_that_leads_out_is_said(self):
        v = self.ask("start", {"title": "Acme launch", "scenes": SCENES[:2]})["version"]
        out = os.path.join(os.path.dirname(self.root), "elsewhere")
        os.mkdir(out)
        os.symlink(out, self.file("acme-launch", "assets"))
        self.no(self.ask("write", self.edit(v, {"op": "add", "scene": SCENES[2]})), "outside_rules", ("leads_out", None, None))
        self.assertEqual(os.listdir(out), [])

    def test_a_folder_is_claimed_in_one_step(self):
        os.makedirs(self.file("acme-launch"))   # another call's, made after this one looked
        self.put("theirs", "acme-launch", "note.txt")
        got = self.broken("real = os.path.lexists\nos.path.lexists = lambda p: False if str(p).endswith('acme-launch') else real(p)", "start", {"title": "Acme launch", "scenes": SCENES[:1]})
        self.assertEqual(got.get("film"), "acme-launch-2", got)
        self.assertEqual(os.listdir(self.file("acme-launch")), ["note.txt"])

    def test_a_locked_scenes_name_stays_the_persons(self):
        v = self.start()["version"]
        self.put(json.dumps({"beats": {"gone": {"status": "approved"}}}), "acme-launch", "review.json")
        self.no(self.ask("write", self.edit(v, {"op": "add", "scene": {"id": "gone", "type": "title", "dur": 2, "title": "Hi"}})), "locked")
        self.no(self.ask("write", self.edit(v, {"op": "set", "scene": "open", "set": {"id": "gone"}})), "problems", ("id_taken", None, "set"))

    # ---- when something goes wrong
    BREAK = "def _compile(*a): raise RuntimeError('/private/place and what a program said')\nplan._compile = _compile"

    def test_a_start_that_fails_leaves_nothing_and_says_nothing_private(self):
        got = self.broken(self.BREAK, "start", {"title": "Acme launch", "scenes": SCENES})
        self.assertEqual(got, {"ok": False, "code": "failed", "say": "Something went wrong here, and nothing was changed."})
        self.assertIn("/private/place", self.said, "whoever runs it is told")
        self.assertFalse(os.path.lexists(self.file("acme-launch")))

    def test_a_write_that_fails_puts_back_every_byte(self):
        self.start()
        self.put(json.dumps(json.loads(self.text("acme-launch", "film.json")), indent=7), "acme-launch", "film.json")   # (as a person's editor saved it)
        was, page, v = self.text("acme-launch", "film.json"), self.text("acme-launch", "index.html"), self.ask("read", {"film": "acme-launch"})["version"]
        self.no(self.broken(self.BREAK, "write", self.edit(v)), "failed")
        self.assertEqual((self.text("acme-launch", "film.json"), self.text("acme-launch", "index.html")), (was, page))
        self.assertEqual(self.ask("read", {"film": "acme-launch"})["version"], v)

    def test_a_write_that_cant_be_put_back_says_what_changed(self):
        v = self.start()["version"]
        got = self.broken(self.BREAK + "\nreal = paths.writing\ndef writing(p, *a, **k):\n    if a == ('wb',): raise OSError(errno.ENOSPC, 'full')\n    return real(p, *a, **k)\npaths.writing = writing", "write", self.edit(v))
        self.no(got, "page_behind")
        self.assertEqual(self.ask("read", {"film": "acme-launch"})["version"], got["version"])
        self.assertNotIn("Globex", self.text("acme-launch", "index.html"))
        self.assertTrue(self.ask("write", self.edit(got["version"]))["ok"])
        self.assertIn("Globex", self.text("acme-launch", "index.html"))

    def test_a_page_older_than_its_plan_is_made_again(self):
        v = self.start()["version"]
        r = self.python("plan._compile = lambda *a: os._exit(9)\nplan.answer('write', sys.argv[1].encode())", json.dumps(self.edit(v)))
        self.assertEqual(r.returncode, 9, r.stderr)   # (stopped between the plan and its page)
        self.assertNotIn("Globex", self.text("acme-launch", "index.html"))
        got = self.ask("write", self.edit(self.ask("read", {"film": "acme-launch"})["version"]))
        self.assertTrue(got["ok"], got)
        self.assertIn("Globex", self.text("acme-launch", "index.html"))

    def test_a_full_disk_is_said(self):
        for how in ("OSError(errno.ENOSPC, 'x')", "sys.modules['writefile'].Full('x')"):
            got = self.broken(f"def copy(*a): raise {how}\npaths.copy = copy", "start", {"title": "Acme launch", "scenes": SCENES})
            self.no(got, "no_room")
            self.assertFalse(os.path.lexists(self.file("acme-launch")))

    # ---- the limits a program that runs Spliced may set
    def test_how_many_films_there_may_be(self):
        most = len(json.loads(self.python("print(json.dumps(film.slugs()))").stdout)) + 2
        slow = "import time\nreal = film.slugs\ndef slugs():\n    got = real()\n    time.sleep(0.4)\n    return got\nfilm.slugs = slugs"   # (each has counted before the next is there)
        ask = lambda _: self.broken(f"os.environ['SPLICED_FILM_MAX_FILMS'] = '{most}'\n{slow}", "start", {"title": "Acme launch", "scenes": SCENES[:1]})
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            got = list(pool.map(ask, range(4)))
        self.assertEqual(sorted(g.get("code", "started") for g in got), ["started", "started", "too_many_films", "too_many_films"])
        self.assertEqual(len(os.listdir(self.file())), 2)

    def test_how_big_a_file_copied_in_may_be(self):
        with open(os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png"), "ab") as f:
            f.truncate(2 << 20)
        got = self.ask("start", {"title": "Acme launch", "scenes": SCENES}, SPLICED_FILM_MAX_FILE_MB="1")
        self.no(got, "problems")
        self.assertEqual(got["problems"], [{"code": "too_big", "media": "uploads/f1x7u0", "most": 1}])
        self.assertFalse(os.path.lexists(self.file("acme-launch")))
        self.assertTrue(self.ask("start", {"title": "Acme launch", "scenes": SCENES}, SPLICED_FILM_MAX_FILE_MB="2")["ok"])

    # ---- a film from another one
    def full(self):
        """A film with everything in it: a picture from the library, one of its own, sound, and what a person left beside it."""
        self.start(env={"SPLICED_FILM_OWNER": "user-a"})
        with open(self.file("acme-launch", "assets", "mine.png"), "wb") as f:
            f.write(b"mine")
        with open(self.file("acme-launch", "music.mp3"), "wb") as f:
            f.write(b"music")
        plan = json.loads(self.text("acme-launch", "film.json"))
        plan["scenes"].append({"id": "own", "type": "media", "dur": 2, "src": "assets/mine.png"})
        plan["audio"] = [{"id": "music", "src": "music.mp3", "volume": 0.5}]
        self.put(json.dumps(plan), "acme-launch", "film.json")
        self.put(json.dumps({"beats": {"fast": {"status": "approved"}}}), "acme-launch", "review.json")
        for name in ("hand.json", "notes.txt", "assets/not-named.png", "compositions/x.html", "renders/acme-launch-v1.mp4", "assets/library/other.png"):
            os.makedirs(os.path.dirname(self.file("acme-launch", name)), exist_ok=True)
            self.put("private", "acme-launch", name)
        return self.ask("read", {"film": "acme-launch"})

    def files(self, slug):
        return {os.path.relpath(os.path.join(d, f), self.file(slug)) for d, _, fs in os.walk(self.file(slug)) for f in fs}

    def test_a_film_from_another_is_whole_and_its_own(self):
        was, before = self.full(), self.files("acme-launch")
        bytes_before = self.text("acme-launch", "film.json")
        os.remove(os.path.join(self.root, "library", "uploads", "fixture-look-f1x7u0.png"))   # (the film's own copy is what it shows)
        got = self.ask("start", {"from": "acme-launch", "title": "Globex launch"}, SPLICED_FILM_OWNER="user-b")
        self.assertTrue(got["ok"], (got, self.said))
        self.assertEqual((got["film"], got["from"], got["missing"], got["scenes"]), ("globex-launch", "acme-launch", [], 5))
        back = self.ask("read", {"film": "globex-launch"}, SPLICED_FILM_OWNER="user-b")
        self.assertEqual((back["owner"], back["locked"], back["version"]), ("you", [], got["version"]))
        self.assertEqual(back["plan"], {**was["plan"], "title": "Globex launch"}, "every name in the plan holds in the copy")
        self.assertEqual(self.files("globex-launch"), {"film.json", "index.html", "owner.json", "music.mp3", "assets/mine.png", "assets/library/f1x7u0.png"})
        self.assertIn("music.mp3", self.text("globex-launch", "index.html"))
        self.assertTrue(self.ask("write", {"film": "globex-launch", "version": got["version"], "edits": [{"op": "retime", "scene": "fast", "dur": 4}]}, SPLICED_FILM_OWNER="user-b")["ok"])
        self.assertEqual((self.files("acme-launch"), self.text("acme-launch", "film.json")), (before, bytes_before), "the first film is as it was")
        self.assertEqual(self.ask("start", {"from": "acme-launch"})["film"], "acme-launch-2")

    def test_a_film_that_isnt_a_plan_isnt_copied(self):
        self.full()
        out = os.path.join(os.path.dirname(self.root), "private.png")
        with open(out, "w") as f:
            f.write("private")
        plan = json.loads(self.text("acme-launch", "film.json"))
        os.remove(self.file("acme-launch", "assets", "mine.png"))
        os.symlink(out, self.file("acme-launch", "assets", "mine.png"))
        self.no(self.ask("start", {"from": "acme-launch"}), "outside_rules")
        plan["scenes"][-1] = {"id": "own", "type": "html", "dur": 2, "src": "compositions/x.html"}
        self.put(json.dumps(plan), "acme-launch", "film.json")
        self.no(self.ask("start", {"from": "acme-launch"}), "outside_rules", ("scene_type", "own", "type"))
        self.put("{", "acme-launch", "film.json")
        self.no(self.ask("start", {"from": "acme-launch"}), "unreadable")
        for name in ("none", "../acme-launch", "", 7, ["acme-launch"]):
            self.no(self.ask("start", {"from": name}), "no_film")
        for k, v in (("scenes", SCENES), ("format", "1080x1920"), ("audio", []), ("owner", "user-a")):
            self.no(self.ask("start", {"from": "acme-launch", k: v}), "bad_call", ("unknown_field", None, k))
        self.assertEqual(os.listdir(self.file()), ["acme-launch"])

    def test_a_copy_is_held_to_the_same_limits(self):
        self.full()
        with open(self.file("acme-launch", "music.mp3"), "ab") as f:
            f.truncate(2 << 20)
        got = self.ask("start", {"from": "acme-launch"}, SPLICED_FILM_MAX_FILE_MB="1")
        self.no(got, "problems")
        self.assertEqual([(p["code"], p["most"]) for p in got["problems"]], [("too_big", 1)])
        self.assertRegex(got["problems"][0]["media"], r"^own/[0-9a-f]{10}$")
        self.no(self.ask("start", {"from": "acme-launch"}, SPLICED_FILM_MAX_FILMS="1"), "too_many_films")
        self.no(self.ask("start", {"from": "acme-launch"}, SPLICED_FILM_MAX_SCENES="2"), "outside_rules")
        self.no(self.ask("start", {"from": "acme-launch", "title": "x" * 101}), "problems", ("too_long", None, "title"))
        self.assertEqual(os.listdir(self.file()), ["acme-launch"])
        self.no(self.broken("real = paths.copy\ndef copy(src, dst):\n    if dst.endswith('mp3'): raise OSError(errno.ENOSPC, 'full')\n    real(src, dst)\npaths.copy = copy", "start", {"from": "acme-launch"}), "no_room")
        self.assertEqual(os.listdir(self.file()), ["acme-launch"], "nothing is left of a copy that stopped")

    # ---- the saved plan, after the older tools
    def test_a_plan_film_edit_changed_is_looked_at_again(self):
        self.start()
        self.put("<template></template>", "acme-launch", "mine.html")
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "film", "edit", "acme-launch",
                            json.dumps({"op": "add", "scene": {"id": "mine", "type": "html", "dur": 2, "src": "mine.html"}})], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = self.ask("read", {"film": "acme-launch"})
        self.no(got, "outside_rules", ("scene_type", "mine", "type"))
        was = self.text("acme-launch", "film.json")
        self.no(self.ask("write", self.edit(got["version"])), "outside_rules")
        self.no(self.ask("write", self.edit(got["version"], {"op": "remove", "scene": "mine"})), "outside_rules")
        self.assertEqual(self.text("acme-launch", "film.json"), was)

    # ---- an owner for a film that has none
    def test_a_host_gives_a_film_its_owner(self):
        a, b = {"SPLICED_FILM_OWNER": "user-a"}, {"SPLICED_FILM_OWNER": "user-b"}
        v = self.start()["version"]
        for env in (a, b):
            got = self.ask("read", {"film": "acme-launch"}, **env)
            self.assertEqual((got["yours"], got["owner"]), (False, "none"))
            got = self.ask("write", self.edit(v), **env)
            self.no(got, "not_yours")
            self.assertEqual(got["owner"], "none")
        self.assertEqual(self.python("plan.give('acme-launch', 'user-a')").returncode, 0, self.said)
        self.assertEqual(self.ask("read", {"film": "acme-launch"}, **a)["owner"], "you")
        got = self.ask("write", self.edit(v), **b)
        self.no(got, "not_yours")
        self.assertEqual(got["owner"], "other")
        self.assertNotIn("user-a", json.dumps(got))
        self.assertTrue(self.ask("write", self.edit(v), **a)["ok"])
        self.put("{", "acme-launch", "owner.json")
        self.assertEqual(self.ask("read", {"film": "acme-launch"}, **a)["owner"], "other", "one that can't be read is nobody's to take")
        for film, who in (("acme-launch", ""), ("acme-launch", "a b"), ("acme-launch", None), ("none", "user-a"), ("../x", "user-a")):
            self.assertIn("ValueError", self.python("plan.give(*json.loads(sys.argv[1]))", json.dumps([film, who])).stderr)

    def test_no_call_gives_a_film_an_owner(self):
        import film_plan as plan
        v = self.start()["version"]
        a = {"SPLICED_FILM_OWNER": "user-a"}
        for k in ("owner", "give", "who", "SPLICED_FILM_OWNER"):
            self.no(self.ask("start", {"title": "T", "scenes": SCENES[:1], k: "user-a"}, **a), "bad_call", ("unknown_field", None, k))
            self.no(self.ask("read", {"film": "acme-launch", k: "user-a"}, **a), "bad_call", ("unknown_field", None, k))
            self.no(self.ask("write", {**self.edit(v), k: "user-a"}, **a), "bad_call", ("unknown_field", None, k))
            self.no(self.ask("write", self.edit(v, {"op": "film", "set": {k: "user-a"}})), "problems", ("unknown_field", None, k))
            self.no(self.ask("write", self.edit(v, {"op": "set", "scene": "open", "set": {k: "user-a"}})), "problems", ("unknown_field", "open", k))
        for args in (["give", "acme-launch", "user-a"], ["give"], ["read", "--owner", "user-a"]):
            r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "--project", self.root, "plan", *args], input=b"{}", env=self.env, capture_output=True)
            self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.lexists(self.file("acme-launch", "owner.json")))
        self.assertNotIn("give", plan.TOOLS)
        self.assertNotIn("owner", json.dumps({t: s["properties"] for t, s in plan.schemas().items()}))
        for name in os.listdir(support.TOOLS):   # nothing of Spliced's own calls it: it is there for a program that hosts Spliced
            if name.endswith(".py"):
                with open(os.path.join(support.TOOLS, name), encoding="utf-8") as f:
                    self.assertNotIn("film_plan.give", f.read(), name)


class Listed(unittest.TestCase):
    """The list itself (film_plan.problems_in), asked directly: every field, and every kind of text in it."""
    MOST = {"scenes": 60, "seconds": 600}

    def setUp(self):
        import film_plan as plan
        self.plan = plan

    def problems(self, view, audio=False):
        kinds = {"uploads/p": "picture", "uploads/v": "video", "own/s": "sound"}
        return self.plan.problems_in({"title": "T", "scenes": [{"id": "a", "type": "title", "dur": 2, "title": "Hi"}], **view}, kinds.get, self.MOST, audio)

    def texts(self):
        """(the scene, field and most letters of a text, the plan with `v` there), for every place in a plan that takes words."""
        S = self.plan.hf.SCENES
        yield None, "title", self.plan.MOST_TITLE, lambda v: {"title": v}
        yield None, "message", self.plan.MOST_NOTE, lambda v: {"message": v}
        yield "a", "note", self.plan.MOST_NOTE, lambda v: {"scenes": [{"id": "a", "type": "title", "dur": 2, "title": "Hi", "note": v}]}
        full = {"text": "x", "para": "x", "number": 1, "media": "uploads/p", "list": ["x"], "bars": [{"label": "x", "value": 1}], "ui": {"title": "x"}}
        for t in self.plan.SCENES:
            fields = {f.rstrip("*"): (k, lim) for f, (k, lim) in S[t]["fields"].items()}
            whole = {"id": "a", "type": t, "dur": 2, **{f: full[k] if k != "choice" else lim[0] for f, (k, lim) in fields.items()}}
            self.assertEqual(self.problems({"scenes": [whole]}), [])
            for f, (k, lim) in fields.items():
                at = lambda put, whole=whole, f=f: lambda v: {"scenes": [{**whole, f: put(v)}]}
                if k in ("text", "para"):
                    yield "a", f, lim, at(lambda v: v)
                elif k == "list":
                    yield "a", f, 60, at(lambda v: ["x", v])
                elif k == "bars":
                    yield "a", f + ".label", 24, at(lambda v: [{"label": v, "value": 1}])
                elif k == "ui":
                    for x in ("title", "button", "note"):
                        yield "a", "ui." + x, 40, at(lambda v, x=x: {x: v})
                    yield "a", "ui.rows", 40, at(lambda v: {"rows": [["x", v]]})
                    yield "a", "ui.total", 40, at(lambda v: {"total": [v, "x"]})

    def test_every_text_is_held_to_the_list(self):
        places = list(self.texts())
        self.assertGreater(len(places), 30)
        for scene, field, most, view in places:
            for text, code in (("https://x", "address"), ("a <b>b", "markup"), ("{{x}}", "variable"), ("a\u0007b", "characters"), ("a\u200bb", "characters"), ("a\u202eb", "characters")):
                with self.subTest(field=field, text=text):
                    got = [p for p in self.problems(view(text)) if p["code"] != "too_long"]   # (some places take six letters)
                    self.assertEqual(got, [{"code": code, **({"scene": scene} if scene else {}), "field": field}])
            for text in ("x" * (most + 1), "https://" * most):   # past three times its length nothing but the length is looked at
                self.assertEqual([p["code"] for p in self.problems(view(text)) if (p.get("scene"), p["field"]) == (scene, field)], ["too_long"], (field, text[:9]))

    def test_no_text_takes_long(self):
        n = self.plan.MOST_CALL
        texts = [(p * n)[:n] for p in ("a", "a.", "a:", "/", "//", " /", "*", "*a", "[", "[a", "{{", "{{a", "<", "&", "&a", "data", "https", "\u200b", "\ufdfa", "\n", "\\")]
        slowest = 0
        for scene, field, most, view in self.texts():
            for v in texts:
                t = time.process_time()
                self.assertTrue(self.problems(view(v)))
                slowest = max(slowest, time.process_time() - t)
        self.assertLess(slowest, 0.5, "a whole call's worth of text in one field")
        for v in texts:   # and the look for an address is one pass by itself, whatever is asked before it
            t = time.process_time()
            self.plan.address(v)
            self.assertLess(time.process_time() - t, 5, ascii(v[:4]))

    def test_a_whole_call_of_joined_text_takes_no_time(self):
        for note in ("\u0628\u200c" * 749 + "\u0628", "\u0628\u200c" * 749, "\u0628" + "\u0651" * 747 + "\u200c" + "\u0651" * 748, "\u0628\u200c\u0628 " * 374):
            call = {"title": "Joined", "scenes": [{"id": f"s{n}", "type": "title", "dur": 1, "title": "Hi", "note": note} for n in range(60)]}
            self.assertLess(len(json.dumps(call, ensure_ascii=False).encode()), self.plan.MOST_CALL)
            t = time.process_time()
            self.problems(call)
            self.assertLess(time.process_time() - t, 1.5, ascii(note[:4]))

    def test_an_address_however_it_is_written(self):
        for v in ("https://x", "HTTP://X", "x://y", "//host", "(//host", "see//host", "\\\\host", "\\/host", "https:/x", "https:\\x", "data:,hi", "DATA:text/html,hi", "javascript:x", "java\nscript:x", "mailto:a@b.example",
                  "blob:x", "ht\u200btps:x", "/\u200d/host", "h\u00adttps://x", "\uff48ttps\uff1a\uff0f\uff0fx", "https&colon;x", "&#47;&#47;host", "&#x2f;/host", "\u2215\u2215host", "file:///x", "C:\\x"):
            self.assertTrue(self.plan.address(v), ascii(v))
        for v in ("acme.example", "www.acme.example/pricing", "acme.example:8080", "16:9", "9:30", "24/7", "and/or", "km/h", "Design // Build", "Note: this", "Big data: sales", "re:Invent", "Q4:2026", "AT&T", "50%", "// 01", "\u00bd", "\u4ef7\u683c\uff1a\u4f4e"):
            self.assertFalse(self.plan.address(v), ascii(v))

    def test_characters_nobody_sees(self):
        for c in "\u0000\u0009\u001b\u007f\u0085\u00ad\u034f\u061c\u115f\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u202a\u202e\u2060\u2066\u2069\u3164\ufeff\ufff9\U000e0041":
            for view in (lambda v: {"title": v}, lambda v: {"message": v}):
                self.assertEqual([p["code"] for p in self.problems(view(f"a{c}b"))], ["characters"], ascii(c))
        self.assertEqual([p["code"] for p in self.problems({"title": "a\nb"})], ["characters"])
        self.assertEqual(self.problems({"message": "a\nb", "title": "\u00c5r 1 \u2764\ufe0f \u65e5\u672c \u0645\u0631\u062d\u0628\u0627"}), [])

    def test_joined_emoji_and_scripts_that_join_letters(self):
        family, health, runner, heart = "\U0001f468\u200d\U0001f469\u200d\U0001f467", "\U0001f469\U0001f3fd\u200d\u2695\ufe0f", "\U0001f3c3\U0001f3fb\u200d\u2640\ufe0f", "\u2764\ufe0f\u200d\U0001f525"
        persian, hindi, bengali = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645", "\u0915\u094d\u200d\u0937", "\u09b0\u200d\u09cd\u09af"
        for v in (family, health, runner, heart, persian, hindi, bengali, f"Acme {family} 2026", f"{persian}. {persian}!", f"\u00ab{persian}.\u00bb", f"{persian}...", f"acme.example {persian}", f"See: {health}"):
            self.assertEqual(self.problems({"title": v}), [], ascii(v))
        for v in ("ht\u200dtps", "ac\u200cme.example", "a\u200d\U0001f469", "\U0001f469\u200da", "\u0645\u200cx", "x\u200c\u0645", "\u0645\u200c", "\u200c\u0645", "\U0001f469\u200d", "\u0645\u200c\u200c\u0645", "\u0645\u200c \u0645",
                  "\uff48\u200d\uff54", "\u24d0\u200d\u24d1", "\u00aa\u200d\u00ba", "a\u0301\u200d\u0645", "\u01c0\u200d\u01c0", "\u0430\u200d\u0441", "/\u200d/", "\U0001f469\u200c\U0001f469", "\u3164\u200d\u3164", "\u0645\u200b\u0645",
                  f"{persian}.example", f"{persian}\u3002\u0645", f"{persian}\uff0eexample", f"x@{persian}", f"x:{persian}", f"//{persian}", f"www.acme.example/{persian}", f"{family}.example"):
            self.assertIn("characters", [p["code"] for p in self.problems({"title": v})], ascii(v))
        for v in ("https\u200d://x", "/\u200d/host", "java\u200cscript:x", "data\u200d:,hi", f"https://{persian}"):   # (and the look for an address takes every joiner out)
            self.assertTrue(self.plan.address(v), ascii(v))
        for v in ("\u0645\u200c" * 750, family * 300, "\U0001f469\u200d" * 750):
            t = time.process_time()
            self.problems({"message": v})
            self.assertLess(time.process_time() - t, 1)

    def test_a_file_of_the_wrong_kind(self):
        for scene, field, code in (({"type": "logo", "src": "uploads/v"}, "src", "media_kind"), ({"type": "endcard", "title": "x", "logo": "uploads/v"}, "logo", "media_kind"), ({"type": "media", "src": "own/s"}, "src", "media_kind"),
                                   ({"type": "title", "title": "x", "bg": "uploads/v"}, "bg", "media_kind"), ({"type": "media", "src": "uploads/x"}, "src", "media")):
            got = self.problems({"scenes": [{"id": "a", "dur": 2, **scene}]})
            self.assertEqual([(p["code"], p["field"]) for p in got], [(code, field)])
        self.assertEqual([(p["code"], p["field"]) for p in self.problems({"audio": [{"id": "m", "src": "uploads/p"}]}, audio=True)], [("media_kind", "audio.src")])

    def test_unknown_fields_further_in(self):
        for scene, field in (({"type": "device", "ui": {"title": "x", "html": "x"}}, "ui.html"), ({"type": "chart", "bars": [{"label": "x", "value": 1, "href": "x"}]}, "bars.href")):
            self.assertEqual(self.problems({"scenes": [{"id": "a", "dur": 2, **scene}]}), [{"code": "unknown_field", "scene": "a", "field": field}])


if __name__ == "__main__":
    unittest.main()
