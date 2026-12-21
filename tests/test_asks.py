"""An AI only asks to delete (spliced/asks.py): whatever it runs, nothing goes before the person's own click or their yes at
their own keyboard, and only what they were shown goes then (spliced/person.py says who is who)."""
import json, os, shutil, stat, subprocess, sys, time, unittest

import support
import test_trash
from test_delete import read, write
from test_trash import tree

UPLOAD = "f1x7u0"
COMMANDS = (("film", "delete", "demo"), ("board", "delete", "Looks"), ("reference", "remove", "demo-two", "--yes"), ("uploads", "rm", UPLOAD),
            ("profile", "remove", "calm"), ("delete", "collection:Keep"), ("delete", "skill:mine"), ("delete", "all", "--yes"))


class Asking:
    """What both need: a project with one thing of every kind, and a stand-in for an AI program."""
    def fill(self):
        self.cli("profile", "new", "Calm")
        write(self.at(".claude", "skills", "mine", "SKILL.md"), "---\nname: mine\ndescription: Mine.\n---\nDo it.\n")

    def claude(self):
        """A program called claude that runs what it is given, as the real one runs a shell."""
        p = os.path.join(os.path.dirname(self.root), "claude")
        write(p, '#!/bin/sh\n"$@"\nexit $?\n')
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        return p

    def waiting(self):
        """What the questions filed ask about: [{(kind, name)}], one set for each."""
        d = self.at(".cache", "asks")
        return [{(x["kind"], x["name"]) for x in json.loads(read(os.path.join(d, n)))["things"]} for n in sorted(os.listdir(d)) if n != "decided.json"] if os.path.isdir(d) else []


class Commands(Asking, test_trash.Base):
    def setUp(self):
        super().setUp()
        self.fill()

    def test_whatever_an_ai_runs_only_asks(self):
        before = tree(self.root)
        for args in COMMANDS:
            self.assertIn("Nothing is deleted yet. Spliced asks the person first", self.cli(*args), args)
            self.assertIn("Nothing is deleted yet", self.cli(*args, stdin="y\n"), "an answer it pipes in isn't the person's")
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.kept(), [])

    def test_a_folder_that_is_no_film_yet_doesnt_stop_the_rest(self):
        write(self.at("videos", "half", "film.json"), "{oops")
        out = self.cli("delete", "all")
        self.assertIn("Looks", out)
        self.assertNotIn("half", out)

    def test_everything_is_one_question(self):
        out = self.cli("delete", "all")
        self.assertEqual(len(self.waiting()), 1)
        self.assertEqual({k for k, _ in self.waiting()[0]}, {"film", "board", "collection", "reference", "upload", "profile", "skill"})
        for x in ("Looks", "Keep", "Calm", "demo-two", "mine"):
            self.assertIn(x, out)
        self.assertIn("Waiting for the person's yes", self.cli("delete"))

    def test_a_terminal_an_ai_opened_is_not_the_persons(self):
        before = tree(self.root)
        for extra in ({"under": (self.claude(),)}, {"under": (sys.executable, "-c", "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))", self.claude())}, {"CLAUDECODE": "1"}, {"CODEX_SANDBOX": "seatbelt"}):
            for args in COMMANDS:
                r = support.at_keyboard(self.root, *args, SPLICED_OFFLINE="1", **extra)
                self.assertIn("Nothing is deleted yet", r.stdout, (args, extra))
        self.assertEqual(tree(self.root), before)
        # nor does anything it can set say it is the person
        for extra in ({"SPLICED_BY": "person"}, {"SPLICED_PERSON": "1"}, {"SPLICED_YES": "1"}, {"SPLICED_HOSTED": "1"}):
            self.cli("film", "delete", "demo", ok=None, **extra)
            self.assertEqual(tree(self.root), before, extra)

    def test_a_person_at_their_keyboard_is_asked(self):
        before = tree(self.root)
        for answer in ("n", "", "q"):
            r = support.at_keyboard(self.root, "film", "delete", "demo", answer=answer, SPLICED_OFFLINE="1")
            self.assertIn("Left as it is", r.stdout)
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.waiting(), [], "they were asked here")
        self.delete("delete", "film:demo", "board:Looks", "upload:" + UPLOAD)
        self.assertEqual(len(self.kept()), 3)
        for x in ("demo", "Looks", UPLOAD):
            self.cli("trash", "restore", x)
        now = tree(self.root)
        self.assertEqual({k: v for k, v in now.items() if not k.endswith((".json", ".tsx"))}, {k: v for k, v in before.items() if not k.endswith((".json", ".tsx"))})
        self.assertIn("Looks", self.state()["boards"])

    def test_emptying_is_asked_too(self):
        self.delete("film", "delete", "demo")
        self.assertIn("Nothing is deleted yet", self.cli("trash", "empty", stdin="y\n"))
        self.assertIn("Nothing is deleted yet", support.at_keyboard(self.root, "trash", "empty", under=(self.claude(),), SPLICED_OFFLINE="1").stdout)
        self.assertEqual(len(self.kept()), 1)
        self.assertEqual({k for k, _ in self.waiting()[0]}, {"trash"})
        self.assertIn("isn't a thing to delete", self.cli("delete", "trash:" + self.kept()[0], ok=False))

    def test_a_delete_among_other_changes_is_refused_whole(self):
        ops = self.at("ops.json")
        write(ops, json.dumps([{"op": "board.delete", "name": "Looks"}, {"op": "board.create", "name": "New"}]))
        before = self.state()
        self.assertIn("Ask for the delete first", self.cli("board", "apply", ops, ok=False))
        self.assertEqual(self.state(), before)
        self.assertEqual(self.waiting(), [])

    def shift(self, seconds):
        """Make every open question that much older."""
        d = self.at(".cache", "asks")
        for n in os.listdir(d):
            if n != "decided.json":
                q = json.loads(read(os.path.join(d, n)))
                write(os.path.join(d, n), json.dumps({**q, "at": q["at"] - seconds}))

    def test_a_question_waits_an_hour_and_says_when_it_was_asked(self):
        self.cli("delete", "board:Looks")
        self.shift(50 * 60)
        self.assertRegex(self.cli("delete"), r"Looks.*asked 50 min ago")
        self.cli("delete", "upload:" + UPLOAD)
        self.assertRegex(self.cli("delete"), r"asked just now")
        self.shift(11 * 60)
        said = self.cli("delete")
        self.assertNotIn("Looks", said)
        self.assertIn("asked 11 min ago", said)

    def test_a_script_is_told_that_nothing_was_deleted(self):
        self.assertIn("If a script or a scheduled job ran this: it deleted nothing", self.cli("film", "delete", "demo"))

    def test_a_planted_entry_puts_nothing_where_a_program_reads_it(self):
        for n, (kind, name, rel) in enumerate((("upload", "x", "CLAUDE.md"), ("film", "CLAUDE.md", "CLAUDE.md"), ("upload", "x", "remotion/remotion.config.ts"), ("film", "src", "remotion/src"),
                                               ("reference", "x", "AGENTS.md"), ("skill", "mine2", ".claude/skills/other"), ("profile", "x", "package.json"), ("film", "remotion.config.ts", "remotion/remotion.config.ts"))):
            tid = f"20260101-00000{n}-{kind}-x-abcd"
            write(self.at(".trash", tid, "files", *rel.split("/")), "planted")
            write(self.at(".trash", tid, "trash.json"), json.dumps({"id": tid, "kind": kind, "name": name, "title": name, "at": "2026-01-01T00:00:00", "by": "x", "files": [rel], "folders": {rel: os.path.dirname(rel) or "."},
                                                                  "size": 1, "data": {"item": {"id": f"zz{n}", "file": rel}}}))
            for run in (self.cli, self.delete):
                run("trash", "restore", tid, ok=None if kind == "film" else False)   # (a film of no folder comes back in videos/)
            self.assertFalse(os.path.isfile(self.at(*rel.split("/"))), rel)


class OnTheCard(Asking, test_trash.App):
    def setUp(self):
        super().setUp()
        self.fill()

    def live(self):
        """The environment of a command that reaches the running app."""
        return {"SPLICED_OFFLINE": ""}

    def things(self):
        return self.req("GET", "/api/asks")[1]["things"]

    def decide(self, yes, things, **k):
        return self.req("POST", "/api/asks/decide", {"yes": yes, "things": [{"kind": x["kind"], "name": x["name"]} for x in things]}, **k)

    def test_nothing_goes_before_the_click_and_only_what_the_card_shows(self):
        before = tree(self.root)
        for method, path, body in (("DELETE", "/api/productions/demo", None), ("DELETE", "/api/references/demo-two", None), ("DELETE", f"/api/uploads/{UPLOAD}", None), ("DELETE", "/api/skill/mine", None),
                                   ("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}]}), ("POST", "/api/profiles", {"op": "remove", "profile": "calm"})):
            code, r = self.req(method, path, body, page=False)
            self.assertEqual((code, len(r["asked"])), (202, 1), (path, r))
        self.assertEqual(tree(self.root), before)
        shown = self.things()
        self.assertEqual({x["kind"] for x in shown}, {"film", "reference", "upload", "skill", "board", "profile"})
        self.assertIn("Nothing is deleted yet", self.cli("delete", "collection:Keep", **self.live()))   # (asked after the card was drawn)
        code, r = self.decide(True, shown)
        self.assertEqual((code, [x for x in r["done"] if x.get("error")]), (200, []), r)
        self.assertEqual([(x["kind"], x["name"]) for x in r["asks"]], [("collection", "Keep")], "what they weren't shown still waits")
        self.assertIn("Keep", self.req("GET", "/api/state")[1]["collections"])
        self.assertEqual(len(self.kept()), 6)
        said = self.cli("delete", **self.live())
        self.assertIn("The person said yes. Deleted:", said)
        for t in self.kept():
            self.assertEqual(self.req("POST", f"/api/trash/{t}/restore", {})[0], 200)
        self.assertEqual(sorted(tree(self.root)), sorted(before))

    def test_an_old_question_is_not_about_a_thing_made_again_since(self):
        film, ref = self.at("remotion", "src", "films", "demo"), self.at("library", "references", "demo-two")
        skill, calm = self.at(".claude", "skills", "mine"), self.at("profiles", "calm")
        self.cli("delete", "film:demo", "reference:demo-two", "skill:mine", "profile:calm", "board:Looks", "collection:Keep", "upload:" + UPLOAD, **self.live())
        shown = self.things()
        self.assertEqual(len(shown), 7)
        self.assertTrue(all(time.time() - x["at"] < 60 for x in shown), "the card says when each was asked")
        # still the same things after an edit to each
        write(os.path.join(film, "notes.md"), "Slower.\n")
        self.req("POST", "/api/ops", {"ops": [{"op": "item.add", "board": "Looks", "id": "demo-one/s01"}]})
        self.assertEqual(len(self.things()), 7)
        # each made again under its name, past the trash
        time.sleep(0.05)
        for d in (film, ref, skill, calm):
            shutil.copytree(d, d + ".new")
            shutil.rmtree(d)
            os.rename(d + ".new", d)
        s = self.req("GET", "/api/state")[1]
        for k, n in (("boards", "Looks"), ("collections", "Keep")):
            for i, x in enumerate(s[k][n]["items"]):
                x["uid"] = f"new{i}"
        self.save(s)
        self.until(lambda: len(self.things()) == 1)
        self.assertEqual([x["kind"] for x in self.things()], ["upload"])
        before = tree(self.root)
        code, r = self.decide(True, [x for x in shown if x["kind"] != "upload"])
        self.assertEqual((code, r["done"], self.kept()), (200, [], []), "a yes to the card from before takes none of the new ones")
        self.assertEqual(sorted(tree(self.root)), sorted(before))
        # asked again, it is about the new one
        self.cli("film", "delete", "demo", **self.live())
        self.assertIn("demo", [x["name"] for x in self.things()])

    def test_a_question_only_looks_at_folders_of_its_own_kind(self):
        code = (f"import sys; sys.path.insert(0, {support.TOOLS!r}); import asks, paths; "
                "print([asks._folder(k, n) for k in ('reference', 'skill') for n in ('..', '../..', '/etc', 'a/../../..', '')], bool(asks._folder('reference', 'demo-two')))")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "SPLICED_PROJECT": self.root})
        self.assertEqual(r.stdout.strip(), str([""] * 10) + " True", r.stderr)

    def test_a_question_does_not_come_back_with_what_is_put_back(self):
        self.cli("delete", "film:demo", "board:Looks", **self.live())
        tid = self.req("DELETE", "/api/productions/demo")[1]["trash"]   # (the person deletes it by themselves)
        self.assertEqual(self.req("POST", f"/api/trash/{tid}/restore", {})[0], 200)
        self.assertEqual([x["name"] for x in self.things()], ["Looks"])

    def test_no_keeps_everything(self):
        before = tree(self.root)
        self.cli("delete", "all", **self.live())
        self.assertEqual(self.decide(False, self.things())[0], 200)
        self.assertEqual((self.things(), tree(self.root), self.kept()), ([], before, []))
        self.assertIn("The person said no", self.cli("delete", **self.live()))

    def test_the_click_cant_be_given_by_an_ai(self):
        self.cli("film", "delete", "demo", **self.live())
        shown = self.things()
        self.assertEqual(self.decide(True, shown, page=False)[0], 403, "a command")
        # a request made up to look like the page's, by a program an AI runs
        code = ("import http.client, sys\nc = http.client.HTTPConnection('127.0.0.1', int(sys.argv[1]), timeout=20)\n"
                "c.request(sys.argv[2], sys.argv[3], body=sys.argv[4].encode(), headers={'Host': 'localhost:' + sys.argv[1], 'Origin': 'http://localhost:' + sys.argv[1]})\n"
                "r = c.getresponse(); print(r.status, r.read().decode())")
        tid = self.req("DELETE", f"/api/uploads/{UPLOAD}")[1]["trash"]
        for method, path, body in (("POST", "/api/asks/decide", {"yes": True, "things": [{"kind": "film", "name": "demo"}]}), ("DELETE", "/api/productions/demo", {}), ("DELETE", "/api/references/demo-two", {}),
                                   ("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}]}), ("POST", "/api/trash/empty", {"ids": [tid]})):
            r = subprocess.run([self.claude(), sys.executable, "-c", code, str(self.port), method, path, json.dumps(body)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.stdout[:3], "403", (path, r.stdout + r.stderr))
        self.assertTrue(os.path.isdir(self.at("remotion", "src", "films", "demo")))
        self.assertTrue(os.path.isdir(self.at("library", "references", "demo-two")))
        self.assertEqual(self.kept(), [tid])
        self.assertEqual([x["name"] for x in self.things()], ["demo"], "and the question still waits")

    def test_a_click_on_what_is_gone_already_is_told_so(self):
        """404, and nothing else is: the page then says it in its own words and takes the thing off the screen."""
        for path in (f"/api/uploads/{UPLOAD}", "/api/references/demo-two"):
            self.assertEqual([self.req("DELETE", path)[0], self.req("DELETE", path)[0]], [200, 404], path)
        self.assertEqual(self.req("GET", "/api/references/demo-two")[0], 404)
        self.assertEqual(self.req("DELETE", "/api/references/not--a-name")[0], 400)

    def test_an_operation_that_says_it_is_kept_must_be(self):
        for ops in ([{"op": "board.delete", "name": "Looks", "kept": "20260101-000000-film-x-abcd"}], [{"op": "board.delete", "name": "Looks", "kept": True}]):
            self.assertIn(self.req("POST", "/api/ops", {"ops": ops}, page=False)[0], (202, 400))
            self.assertIn("Looks", self.req("GET", "/api/state")[1]["boards"])
        code, r = self.req("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}, {"op": "board.create", "name": "New"}]}, page=False)
        self.assertEqual(code, 403, r)
        self.assertNotIn("New", self.req("GET", "/api/state")[1]["boards"])

    def test_emptying_on_the_card(self):
        tid = self.req("DELETE", "/api/productions/demo")[1]["trash"]
        self.assertIn("Nothing is deleted yet", self.cli("trash", "empty", **self.live()))
        later = self.req("DELETE", f"/api/uploads/{UPLOAD}")[1]["trash"]
        self.assertEqual(self.decide(True, self.things())[0], 200)
        self.assertEqual(self.kept(), [later], f"{tid} is gone for good; one deleted since stays")

    def until(self, what):
        for _ in range(100):
            if what():
                return
            time.sleep(0.1)
        self.fail("it didn't happen")

    def test_a_boards_file_an_edit_emptied_comes_back(self):
        self.req("POST", "/api/ops", {"ops": [{"op": "board.create", "name": "New"}]})   # (Spliced has seen the file)
        was = self.req("GET", "/api/state")[1]
        write(self.state_path, "{}")
        self.until(self.kept)
        self.until(lambda: not self.req("GET", "/api/state")[1]["boards"])
        e = self.req("GET", "/api/trash")[1]["entries"][0]
        self.assertEqual((e["kind"], e["title"]), ("boards", "3 storyboards and 2 collections, as before an edit"))
        self.assertEqual(self.req("POST", f"/api/trash/{e['id']}/restore", {})[0], 200)
        now = self.req("GET", "/api/state")[1]
        self.assertEqual(now["boards"], was["boards"])
        self.assertEqual({k: v["items"] for k, v in now["collections"].items()}, {k: v["items"] for k, v in was["collections"].items()})
        self.assertEqual(self.kept(), [])

    def test_one_board_taken_out_by_an_edit_is_kept_and_a_new_name_is_not_a_loss(self):
        self.req("POST", "/api/ops", {"ops": [{"op": "board.create", "name": "New"}]})
        s = self.state()
        s["boards"]["Better looks"] = s["boards"].pop("Looks")
        del s["collections"]["Keep"]
        self.save(s)
        self.until(self.kept)
        self.assertEqual([e["title"] for e in self.req("GET", "/api/trash")[1]["entries"]], ["1 collection, as before an edit"])

    def test_a_half_written_file_changes_nothing(self):
        self.req("POST", "/api/ops", {"ops": [{"op": "board.create", "name": "New"}]})
        whole = read(self.state_path)
        write(self.state_path, whole[:len(whole) // 2])
        time.sleep(4)
        self.assertIn("Looks", self.req("GET", "/api/state")[1]["boards"])
        self.assertEqual(self.kept(), [])
        write(self.state_path, whole)

    def test_the_uploads_list_an_edit_emptied_comes_back(self):
        index = self.at("library", "uploads", "uploads.json")
        was = json.loads(read(index))
        write(index, '{"items": []}')
        self.until(self.kept)
        e = self.req("GET", "/api/trash")[1]["entries"][0]
        self.assertEqual((e["kind"], e["title"]), ("uploads", "1 upload, as before an edit"))
        self.assertEqual(self.req("POST", f"/api/trash/{e['id']}/restore", {})[0], 200)
        self.assertEqual(json.loads(read(index))["items"], was["items"])


if __name__ == "__main__":
    unittest.main()
