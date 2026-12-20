"""The project's trash (spliced/trash.py): whatever is deleted goes there and comes back whole, never over something made
since; what earlier versions kept in .cache is taken in; and only a person empties it. Each test has its own project."""
import http.client, json, os, shutil, socket, subprocess, sys, time, unittest

import support
from test_delete import ROOT_TSX, read, write


def tree(root, leave=(".cache", ".trash")):
    out = {}
    for d, _, files in os.walk(root):
        if os.path.relpath(d, root).split(os.sep)[0] in leave:
            continue
        for f in files:
            with open(os.path.join(d, f), "rb") as fh:
                out[os.path.relpath(os.path.join(d, f), root)] = fh.read()
    return out


def held(state):
    """What a person put in the project, without the counters and the log every change moves."""
    s = json.loads(state)
    for c in s["collections"].values():
        c.pop("updated", None)
    return {k: s[k] for k in ("boards", "collections", "moments", "reviews")}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.at = lambda *p: os.path.join(self.root, *p)
        self.state_path = self.at("library", "state.json")
        write(self.at("remotion", "src", "Root.tsx"), ROOT_TSX)
        write(self.at("remotion", "src", "films", "demo", "Film.tsx"), "export const Film = () => null; export const DEMO_SECONDS = 6;\n")
        s = self.state()
        s["boards"]["Looks"] = {"items": [{"uid": "q", "id": "demo-one/s01", "beat": "open", "copy": "Hi", "vo": "", "note": ""}], "profile": "soft", "brief": {"news": "x"}}
        s.setdefault("collections", {})["Keep"] = {"items": [{"uid": "m", "key": "@demo/hook"}, {"uid": "n", "key": "demo-one/s01"}]}
        s["moments"] = [{"uid": "o", "key": "@demo/hook", "t": 1, "note": "this"}]
        s["reviews"]["@demo/hook"] = {"fav": True}
        self.save(s)

    def state(self):
        return json.loads(read(self.state_path))

    def save(self, s):
        write(self.state_path, json.dumps(s))

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        return {**env, "SPLICED_PROJECT": self.root, "SPLICED_OFFLINE": "1", **extra}

    def cli(self, *args, ok=True, stdin="", **extra):
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), *args], capture_output=True, text=True, timeout=300, cwd=self.root,
                           env=self.env(**extra), input=stdin)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def kept(self):
        d = self.at(".trash")
        return sorted(x for x in os.listdir(d) if x != ".gitignore") if os.path.isdir(d) else []


class Restore(Base):
    def test_a_film_comes_back_whole_with_its_places(self):
        s = self.state()
        sb = json.loads(read(self.at("remotion", "src", "films", "demo", "storyboard.json")))
        write(self.at("remotion", "src", "films", "demo", "storyboard.json"), json.dumps({**sb, "board": "Looks"}))
        self.save(s)
        before, was = tree(self.root), held(read(self.state_path))
        self.cli("film", "delete", "demo")
        self.assertNotIn("Looks", self.state()["boards"], "its storyboard goes with it")
        self.assertEqual(len(self.kept()), 1, "one thing in the trash, the storyboard inside it")
        self.assertIn("film", self.cli("trash"))
        self.cli("trash", "restore", "demo")
        after = tree(self.root)
        self.assertEqual(sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)), [os.path.join("library", "state.json")])
        now = held(read(self.state_path))
        for c in (was, now):
            c["collections"]["Keep"]["items"].sort(key=lambda x: x["uid"])
        self.assertEqual({k: now[k] for k in ("boards", "moments", "reviews")}, {k: {**was}[k] for k in ("boards", "moments", "reviews")} | {"boards": now["boards"]})
        self.assertEqual(now["boards"]["Looks"]["items"], was["boards"]["Looks"]["items"])
        self.assertEqual(now["collections"]["Keep"]["items"], was["collections"]["Keep"]["items"])
        self.assertEqual(self.kept(), [])

    def test_restoring_a_film_keeps_what_was_made_since(self):
        sb = json.loads(read(self.at("remotion", "src", "films", "demo", "storyboard.json")))
        write(self.at("remotion", "src", "films", "demo", "storyboard.json"), json.dumps({**sb, "board": "Looks"}))
        self.cli("film", "delete", "demo")
        s = self.state()
        s["boards"]["Looks"] = {"items": [], "profile": "soft", "brief": {"news": "a new one"}}
        s["reviews"]["@demo/hook"] = {"note": "written since"}
        del s["collections"]["Keep"]
        self.save(s)
        tsx = read(self.at("remotion", "src", "Root.tsx")).replace("// spliced:imports", "import {New} from './films/new/Film';\n// spliced:imports")
        write(self.at("remotion", "src", "Root.tsx"), tsx)
        out = self.cli("trash", "restore", "demo")
        self.assertIn("There is a storyboard called Looks again, so the film's is now Looks (restored).", out)
        s = self.state()
        self.assertEqual(s["boards"]["Looks"]["brief"], {"news": "a new one"})
        self.assertEqual(s["boards"]["Looks (restored)"]["items"][0]["copy"], "Hi")
        self.assertEqual(json.loads(read(self.at("remotion", "src", "films", "demo", "storyboard.json")))["board"], "Looks (restored)")
        self.assertEqual(s["reviews"]["@demo/hook"], {"note": "written since"})
        self.assertEqual([x["key"] for x in s["collections"]["Keep"]["items"]], ["@demo/hook"], "its collection is gone: made again with the film's scenes")
        now = read(self.at("remotion", "src", "Root.tsx"))
        for part in ("films/new/Film", "import {Film as Demo, DEMO_SECONDS} from './films/demo/Film';", '<Composition id="Demo" component={Demo}', 'id="DemoTwo"'):
            self.assertEqual(now.count(part), 1, part)

    def test_a_film_is_not_put_over_a_new_one_of_its_name(self):
        self.cli("film", "delete", "demo")
        write(self.at("videos", "demo", "index.html"), "<p>new</p>")
        out = self.cli("trash", "restore", "demo", ok=False)
        self.assertIn("there is a film called demo again", out)
        self.assertEqual(read(self.at("videos", "demo", "index.html")), "<p>new</p>")
        self.assertEqual(len(self.kept()), 1)

    def test_a_storyboard_and_a_collection(self):
        was = held(read(self.state_path))
        out = self.cli("board", "delete", "Looks")
        self.assertIn("trash restore", out)
        self.cli("board", "apply", "-", stdin=json.dumps({"ops": [{"op": "collection.delete", "name": "Keep"}]}))
        self.assertEqual((("Looks" in self.state()["boards"]), ("Keep" in self.state()["collections"])), (False, False))
        self.cli("trash", "restore", "Looks")
        self.cli("trash", "restore", "keep")   # (however it is written)
        now = held(read(self.state_path))
        self.assertEqual(now["boards"]["Looks"]["items"], was["boards"]["Looks"]["items"])
        self.assertEqual(now["collections"]["Keep"]["items"], was["collections"]["Keep"]["items"])
        # its name taken since: both are kept
        self.cli("board", "delete", "Looks")
        s = self.state()
        s["boards"]["Looks"] = {"items": []}
        self.save(s)
        self.assertIn("Looks (restored) is back", self.cli("trash", "restore", "Looks"))
        self.assertEqual(self.state()["boards"]["Looks"]["items"], [])
        self.assertEqual(len(self.state()["boards"]["Looks (restored)"]["items"]), 1)

    def test_an_upload(self):
        before = tree(self.root)
        index = json.loads(read(self.at("library", "uploads", "uploads.json")))
        it = index["items"][0]
        self.cli("uploads", "rm", it["id"])
        self.assertFalse(os.path.exists(self.at(it["file"])))
        self.assertNotIn(it["id"], read(self.at("library", "uploads", "uploads.json")))
        self.cli("trash", "restore", it["id"])
        self.assertEqual(json.loads(read(self.at("library", "uploads", "uploads.json"))), index)
        self.assertEqual(tree(self.root)[it["file"]], before[it["file"]])
        # something else is where it was: left alone, and the deleted one stays
        self.cli("uploads", "rm", it["id"])
        write(self.at(it["file"]), "new")
        self.assertIn("is in the project again", self.cli("trash", "restore", it["id"], ok=False))
        self.assertEqual(read(self.at(it["file"])), "new")
        self.assertEqual(len(self.kept()), 1)

    def test_a_default_profile_is_the_default_again(self):
        for n in ("Calm", "Loud", "Wide"):
            self.cli("profile", "new", n)
        default = lambda: [d for d in os.listdir(self.at("profiles")) if os.path.isfile(self.at("profiles", d, "profile.json")) and json.loads(read(self.at("profiles", d, "profile.json"))).get("default")]
        self.cli("profile", "default", "loud")
        self.cli("profile", "remove", "loud")
        self.assertEqual(len(default()), 1)
        self.cli("trash", "restore", "loud")
        self.assertEqual(default(), ["loud"])
        self.cli("profile", "remove", "loud")
        self.cli("profile", "default", "wide")   # the person chose another since: theirs stays
        self.cli("trash", "restore", "loud")
        self.assertEqual(default(), ["wide"])


class Kept(Base):
    def test_it_is_out_of_the_cache_and_out_of_git(self):
        self.cli("film", "delete", "demo")
        self.assertEqual(read(self.at(".trash", ".gitignore")), "*\n")
        shutil.rmtree(self.at(".cache"), ignore_errors=True)
        self.cli("trash", "restore", "demo")
        self.assertTrue(os.path.isfile(self.at("remotion", "src", "films", "demo", "storyboard.json")))

    def test_the_list_says_what_when_and_how_big(self):
        self.assertIn("The trash is empty.", self.cli("trash"))
        write(self.at("remotion", "out", "demo-v1.mp4"), "x" * 300000)
        self.cli("film", "delete", "demo", SPLICED_BY="maja")
        out = self.cli("trash")
        for part in ("Demo film", "by maja", " MB, deleted 20", "1 thing, "):
            self.assertIn(part, out)

    def test_what_an_operation_claims_is_kept_is_checked(self):
        """A storyboard deleted by an operation that says it is in the trash already goes there all the same."""
        self.cli("board", "apply", "-", stdin=json.dumps({"ops": [{"op": "board.delete", "name": "Looks", "kept": "20260101-000000-film-demo-abcd"}]}))
        self.assertEqual(len(self.kept()), 1)
        self.cli("trash", "restore", "Looks")

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "folder permissions")
    def test_what_cant_be_moved_stays_where_it_is(self):
        before = tree(self.root)
        os.chmod(self.at("remotion", "src"), 0o555)   # Root.tsx can't be written: every other film would stop rendering
        try:
            self.assertIn("so the film is where it was", self.cli("film", "delete", "demo", ok=False))
        finally:
            os.chmod(self.at("remotion", "src"), 0o755)
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.kept(), [])

    def test_a_storyboard_that_is_replaced_is_kept(self):
        self.cli("board", "apply", "-", stdin=json.dumps({"ops": [{"op": "board.delete", "name": "Looks"}, {"op": "board.create", "name": "Looks"}]}))
        self.assertEqual(self.state()["boards"]["Looks"]["items"], [])
        self.assertEqual(len(self.kept()), 1)

    def test_a_note_in_the_trash_puts_nothing_anywhere_else(self):
        """trash.json is a file anyone who can write in the project can write: it never leads out of it, into .git, or
        over a file that is there."""
        for n, rel in enumerate(("../out.txt", ".git/hooks/pre-commit", ".env.local", "/tmp/x", "a/../../x", ".claude/settings.json", ".claude/skills/../settings.json", "spliced.json")):
            tid = f"20260101-00000{n}-upload-x-abcd"
            write(self.at(".trash", tid, "trash.json"), json.dumps({"id": tid, "kind": "upload", "name": "zz", "title": "zz", "at": "2026-01-01T00:00:00", "by": "x", "files": [rel],
                                                                  "size": 1, "data": {"item": {"id": f"zz{n}", "file": "library/uploads/zz.png"}}}))
            write(os.path.normpath(self.at(".trash", tid, "files") + "/" + rel), "planted")
            before = {k: v for k, v in tree(self.root).items()}
            self.cli("trash", "restore", tid, ok=False)
            self.assertEqual(tree(self.root), before, rel)

    def test_what_older_versions_kept_is_taken_in(self):
        # a reference film removed by an earlier version, its files under files/
        os.makedirs(self.at(".cache", "removed"))
        d = self.at(".cache", "removed", "old-one-20260101-101010")
        write(os.path.join(d, "files", "library", "references", "old-one", "breakdown.json"), json.dumps({"title": "Old one", "scenes": []}))
        write(os.path.join(d, "removed.json"), json.dumps({"slug": "old-one", "title": "Old one", "at": "2026-01-01T10:10:10", "by": "maja", "row": ["old-one", "", ""], "row_at": 0,
                                                           "moved": ["library/references/old-one"], "scenes": 0}))
        # a film deleted by an earlier version when hosted, its files beside deleted.json
        f = self.at(".cache", "deleted-films", "gone (Spliced film 2026-01-01 10.10.10)")
        write(os.path.join(f, "videos", "gone", "index.html"), "<p>gone</p>")
        write(os.path.join(f, "deleted.json"), json.dumps({"slug": "gone", "title": "Gone", "project": "/elsewhere", "files": ["videos/gone"],
                                                           "boards": {"Its board": {"items": []}}, "collections": {}, "moments": [], "reviews": {}}))
        # and a Remotion film, with Root.tsx as it was
        r = self.at(".cache", "deleted-films", "older (Spliced film 2026-01-01 10.10.11)")
        write(os.path.join(r, "remotion", "src", "films", "older", "storyboard.json"), json.dumps({"title": "Older", "beats": []}))
        write(os.path.join(r, "Root.tsx before"), ROOT_TSX.replace("films/demo/Film", "films/older/Film"))
        write(os.path.join(r, "deleted.json"), json.dumps({"slug": "older", "title": "Older", "files": ["remotion/src/films/older"], "boards": {}, "collections": {}, "moments": [], "reviews": {}}))
        # a profile and a skill
        write(self.at(".cache", "profiles-removed", "20260101-101010", "calm", "profile.json"), json.dumps({"name": "Calm", "motion": {"base": "soft"}}))
        write(self.at(".cache", "skills-removed", "20260101-101010", "voice", "SKILL.md"), "---\nname: voice\ndescription: One.\n---\n")
        out = self.cli("trash")
        self.assertIn("5 things", out)
        for old in ("removed", "deleted-films", "profiles-removed", "skills-removed"):
            self.assertFalse(os.path.exists(self.at(".cache", old)), old)
        self.cli("reference", "restore", "old-one")
        self.assertTrue(os.path.isfile(self.at("library", "references", "old-one", "breakdown.json")))
        for name in ("gone", "older", "calm", "voice"):
            self.cli("trash", "restore", name)
        self.assertTrue(os.path.isfile(self.at("videos", "gone", "index.html")))
        self.assertTrue(os.path.isfile(self.at("remotion", "src", "films", "older", "storyboard.json")))
        self.assertIn("films/older/Film", read(self.at("remotion", "src", "Root.tsx")))
        self.assertIn("Its board", self.state()["boards"])
        self.assertTrue(os.path.isfile(self.at("profiles", "calm", "profile.json")))
        self.assertTrue(os.path.isfile(self.at(".claude", "skills", "voice", "SKILL.md")))
        self.assertEqual(self.kept(), [])

    def test_only_a_person_at_a_keyboard_empties_it(self):
        self.cli("film", "delete", "demo")
        out = self.cli("trash", "empty", ok=False)
        self.assertIn("the person's own", out)
        self.cli("trash", "empty", "--yes", ok=False)
        self.assertEqual(len(self.kept()), 1)


class ThroughTheApp(Base):
    def setUp(self):
        super().setUp()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = self.env()
        env.pop("SPLICED_OFFLINE")
        self.proc = subprocess.Popen([sys.executable, os.path.join(support.TOOLS, "toolbox.py"), "--port", str(self.port), "--no-open"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (self.proc.terminate(), self.proc.wait(timeout=5)))
        for _ in range(900):
            try:
                if self.req("GET", "/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the server didn't start")

    def req(self, method, path, body=None, page=True):
        """page: as the app's own page sends it (a browser gives every change its Origin)."""
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None,
                  headers={"Host": f"localhost:{self.port}", **({"Origin": f"http://localhost:{self.port}"} if page and method != "GET" else {})})
        r = c.getresponse()
        out = r.status, json.loads(r.read() or b"null")
        c.close()
        return out

    def test_every_delete_says_its_place_in_the_trash_and_comes_back(self):
        was = held(json.dumps(self.req("GET", "/api/state")[1]))
        up = json.loads(read(self.at("library", "uploads", "uploads.json")))["items"][0]
        ids = [self.req("DELETE", "/api/productions/demo")[1]["trash"], self.req("DELETE", f"/api/uploads/{up['id']}")[1]["trash"],
               self.req("DELETE", "/api/references/demo-two")[1]["trash"],
               *self.req("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}, {"op": "collection.delete", "name": "Keep"}]})[1]["trash"]]
        said = self.req("GET", "/api/trash")[1]
        self.assertEqual(sorted(e["id"] for e in said["entries"]), sorted(ids))
        self.assertEqual(sorted(e["kind"] for e in said["entries"]), ["board", "collection", "film", "reference", "upload"])
        self.assertEqual(said["size"], sum(e["size"] for e in said["entries"]))
        self.assertNotIn("data", said["entries"][0])
        for i in reversed(ids):
            code, r = self.req("POST", f"/api/trash/{i}/restore", {})
            self.assertEqual(code, 200, r)
        self.assertEqual(r["trash"]["entries"], [])
        now = held(json.dumps(self.req("GET", "/api/state")[1]))
        self.assertEqual(now["boards"], was["boards"])
        self.assertEqual(sorted(x["key"] for x in now["collections"]["Keep"]["items"]), sorted(x["key"] for x in was["collections"]["Keep"]["items"]))
        self.assertIn("demo", [p["slug"] for p in self.req("GET", "/api/productions")[1]])
        self.assertIn("demo-two", [f["slug"] for f in self.req("GET", "/api/library")[1]["films"]])
        self.assertEqual(self.req("POST", f"/api/trash/{ids[0]}/restore", {})[0], 400, "it is there once")

    def test_only_the_page_empties_it_and_only_what_it_showed(self):
        one = self.req("DELETE", "/api/productions/demo")[1]["trash"]
        two = self.req("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}]})[1]["trash"][0]
        self.assertEqual(self.req("POST", "/api/trash/empty", {"ids": [one, two]}, page=False)[0], 403, "a command or an agent can't")
        self.assertEqual(self.req("POST", "/api/trash/empty", {})[0], 400)
        self.assertEqual(len(self.kept()), 2)
        code, r = self.req("POST", "/api/trash/empty", {"ids": [one, "../library"]})
        self.assertEqual((code, r["deleted"]), (200, 1), r)
        self.assertEqual([e["id"] for e in r["trash"]["entries"]], [two], "one deleted since the list was shown stays")
        self.assertTrue(os.path.isdir(self.at("library")))

    def test_the_command_goes_through_the_running_app(self):
        self.req("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}]})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "trash", "restore", "Looks"], capture_output=True, text=True, cwd=self.root,
                           env={k: v for k, v in self.env().items() if k != "SPLICED_OFFLINE"}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Looks is back.", r.stdout)
        self.assertIn("Looks", self.req("GET", "/api/state")[1]["boards"])


if __name__ == "__main__":
    unittest.main()
