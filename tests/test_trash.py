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
        self.assertIn(r.returncode == 0, (True, False) if ok is None else (ok,), r.stdout + r.stderr)
        return r.stdout + r.stderr

    def typed(self, *args, ok=True):
        """The same typed by a person in a terminal."""
        import pty
        ours, theirs = pty.openpty()
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), *args], stdin=theirs, capture_output=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           timeout=300, cwd=self.root, env=self.env())
        os.close(ours)
        os.close(theirs)
        self.assertNotIn("Traceback", r.stdout)
        self.assertIn(r.returncode == 0, (True, False) if ok is None else (ok,), r.stdout)
        return r.stdout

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


@unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "folder permissions")
class Stopped(Base):
    """A delete or a restore that can't be finished: every file is in one of the two places, and what is said is true."""
    def film(self):
        for n in ("index.html", "a.png", "deep/b.png"):
            write(self.at("videos", "launch", n), f"<p>{n}</p>")
        write(self.at("videos", "launch", "BRIEF.md"), "---\ntitle: Launch\n---\n")

    def lock(self, path):
        os.chmod(path, 0o555)
        self.addCleanup(lambda: os.path.isdir(path) and os.chmod(path, 0o755))

    def py(self, code):
        """Run in a process of its own, with the trash's modules: for a disk that fails in the middle."""
        r = subprocess.run([sys.executable, "-c", f"import sys, os, errno, json; sys.path.insert(0, {support.TOOLS!r}); import trash, film, board, toolbox_state as ts\n{code}"],
                           capture_output=True, text=True, env=self.env(), cwd=self.root, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    OTHER_DISK = ("real = os.rename\n"
                  "def rename(a, b, **k):\n"
                  "    if ('/.trash/' in str(a)) != ('/.trash/' in str(b)): raise OSError(errno.EXDEV, 'Cross-device link')\n"
                  "    return real(a, b, **k)\n"
                  "os.rename = rename\n")

    def test_a_locked_folder_of_films_loses_nothing(self):
        self.film()
        before = tree(self.root)
        self.lock(self.at("videos"))
        self.assertIn("is where it was", self.cli("film", "delete", "launch", ok=False))
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.kept(), [])

    def test_a_locked_folder_of_profiles_loses_nothing(self):
        self.cli("profile", "new", "Calm")
        before = tree(self.root)
        self.lock(self.at("profiles"))
        self.assertIn("is where it was", self.cli("profile", "remove", "calm", ok=False))
        self.assertEqual(tree(self.root), before)

    def test_a_second_folder_that_is_locked_brings_the_first_back(self):
        write(self.at("remotion", "out", "demo-v1.mp4"), "x" * 300)
        before = tree(self.root)
        self.lock(self.at("remotion", "out"))
        self.assertIn("is where it was", self.cli("film", "delete", "demo", ok=False))
        self.assertEqual(tree(self.root), before)
        self.assertEqual(self.kept(), [])

    def test_the_trash_on_another_disk(self):
        self.film()
        before = tree(self.root)
        # its folder is locked: the copy goes, the original was never touched
        self.lock(self.at("videos"))
        self.py(self.OTHER_DISK + "try: film.delete_film('launch', ts.load()); print('deleted')\nexcept trash.Refused as e: assert 'is where it was' in str(e), e")
        self.assertEqual((tree(self.root), self.kept()), (before, []))
        os.chmod(self.at("videos"), 0o755)
        # a copy that isn't whole is never the one that is kept
        self.py(self.OTHER_DISK + "import shutil\nwhole = shutil.copytree\n"
                "def short(a, b, *r, **k):\n    whole(a, b, *r, **k)\n    if os.path.exists(os.path.join(b, 'a.png')): os.remove(os.path.join(b, 'a.png'))\nshutil.copytree = short\n"
                "try: film.delete_film('launch', ts.load()); raise SystemExit('deleted')\nexcept trash.Refused as e: assert 'is where it was' in str(e), e")
        self.assertEqual((tree(self.root), self.kept()), (before, []))
        # one of its files can't be removed: what was is filled in again from the copy
        self.py(self.OTHER_DISK + "clear = trash._clear\n"
                "def stuck(p):\n"
                "    if '/.trash/' in p: return clear(p)\n"
                "    os.remove(os.path.join(p, 'a.png')); os.remove(os.path.join(p, 'deep', 'b.png')); os.rmdir(os.path.join(p, 'deep')); return False\n"
                "trash._clear = stuck\n"
                "try: film.delete_film('launch', ts.load()); raise SystemExit('deleted')\nexcept trash.Refused as e: assert 'is where it was' in str(e), e")
        self.assertEqual((tree(self.root), self.kept()), (before, []))
        # and with nothing in the way it goes, and comes back
        os.chmod(self.at("videos", "launch", "a.png"), 0o444)
        os.chmod(self.at("videos", "launch", "deep"), 0o555)
        self.py(self.OTHER_DISK + "film.delete_film('launch', ts.load())")
        self.assertFalse(os.path.exists(self.at("videos", "launch")))
        self.py(self.OTHER_DISK + "trash.put_right('launch', ts.load(), print)")
        os.chmod(self.at("videos", "launch", "deep"), 0o755)
        self.assertEqual((tree(self.root), self.kept()), (before, []))
        self.assertEqual(sorted(os.listdir(self.at("videos"))), ["launch"], "nothing is left lying beside it")

    def test_what_couldnt_be_moved_back_is_kept_and_said(self):
        write(self.at("remotion", "out", "demo-v1.mp4"), "x" * 300)
        before = tree(self.root)
        out = self.py("move, n = trash._move, []\n"
                      "def failing(a, b):\n"
                      "    n.append(a)\n"
                      "    if len(n) > 1 and len(n) < 4: raise OSError(errno.EIO, 'Input/output error')\n"   # the second file won't go, and the first won't come back
                      "    return move(a, b)\n"
                      "trash._move = failing\n"
                      "try: film.delete_film('demo', ts.load())\nexcept trash.Refused as e: print(e)")
        self.assertIn("Nothing is lost", out)
        self.assertEqual(len(self.kept()), 1, "what went there is never thrown away")
        self.cli("trash", "restore", "demo")
        now = tree(self.root)
        self.assertEqual({k for k in before if now.get(k) != before[k]} - {os.path.join("library", "state.json")}, set())
        self.assertEqual(self.kept(), [])

    def test_a_restore_into_a_locked_folder_stays_whole_in_the_trash(self):
        self.film()
        before = tree(self.root)
        self.cli("film", "delete", "launch")
        self.lock(self.at("videos"))
        out = self.cli("trash", "restore", "launch", ok=False)
        self.assertIn("is still in the trash", out)
        self.assertEqual(os.listdir(self.at("videos")), [])
        os.chmod(self.at("videos"), 0o755)
        self.cli("trash", "restore", "launch")
        self.assertEqual({k: v for k, v in tree(self.root).items() if k.startswith("videos")}, {k: v for k, v in before.items() if k.startswith("videos")})

    def test_a_restore_out_of_a_locked_folder_stays_whole_in_the_trash(self):
        """Copied into the project and then not removable from the trash: it was left in both, in pieces."""
        self.film()
        before = tree(self.root)
        self.cli("film", "delete", "launch")
        kept = self.at(".trash", self.kept()[0], "files")
        whole = tree(kept)
        for d in (os.path.join(kept, "videos"), os.path.join(kept, "videos", "launch", "deep")):
            self.lock(d)
        self.assertIn("is still in the trash", self.cli("trash", "restore", "launch", ok=False))
        self.assertEqual(os.listdir(self.at("videos")), [], "nothing of it in the project")
        self.assertEqual(tree(kept), whole, "and all of it in the trash")
        for d in (os.path.join(kept, "videos"), os.path.join(kept, "videos", "launch", "deep")):
            os.chmod(d, 0o755)
        self.cli("trash", "restore", "launch")
        self.assertEqual({k: v for k, v in tree(self.root).items() if k.startswith("videos")}, {k: v for k, v in before.items() if k.startswith("videos")})

    def test_a_restore_that_stopped_is_carried_on(self):
        sb = json.loads(read(self.at("remotion", "src", "films", "demo", "storyboard.json")))
        write(self.at("remotion", "src", "films", "demo", "storyboard.json"), json.dumps({**sb, "board": "Looks"}))
        up = json.loads(read(self.at("library", "uploads", "uploads.json")))["items"][0]
        was = held(read(self.state_path))
        self.cli("film", "delete", "demo")
        self.lock(self.at("library"))   # the project's state can't be saved
        out = self.cli("trash", "restore", "demo", ok=False)
        self.assertIn("carries on from there", out)
        self.assertTrue(os.path.isfile(self.at("remotion", "src", "films", "demo", "storyboard.json")))
        self.assertEqual(len(self.kept()), 1, "the storyboard is still kept")
        os.chmod(self.at("library"), 0o755)
        self.assertIn("is back", self.cli("trash", "restore", "demo"))
        now = held(read(self.state_path))
        self.assertEqual(now["boards"]["Looks"]["items"], was["boards"]["Looks"]["items"])
        self.assertEqual(len(now["boards"]), len(was["boards"]), "and not twice")
        self.assertEqual((len(now["collections"]["Keep"]["items"]), len(now["moments"])), (2, 1))
        self.assertEqual(self.kept(), [])
        # an upload and a reference film, whose lists couldn't be written
        for kind, name, args, folder in (("upload", up["id"], ("uploads", "rm", up["id"]), ("library", "uploads")), ("reference", "demo-two", ("reference", "remove", "demo-two", "--yes"), ("library",))):
            some = lambda: {k: v.strip() for k, v in tree(self.root).items() if "/uploads/" in k or "/references" in k or k.startswith("reference/")}
            whole = some()
            self.cli(*args)
            mod = {"upload": "uploads.save", "reference": "remove_reference._write_tsv"}[kind]
            self.py(f"import uploads, remove_reference\ndef no(*a): raise OSError(errno.ENOSPC, 'No space left on device')\n{mod} = no\n"
                    f"try: trash.put_right({name!r}, ts.load(), print); raise SystemExit('restored')\nexcept trash.Refused as e: assert 'carries on from there' in str(e) and 'No space left' in str(e), e")
            self.cli("trash", "restore", name)
            now_ = some()
            self.assertEqual([k for k in {**whole, **now_} if whole.get(k) != now_.get(k)], [], kind)
            self.assertEqual(self.kept(), [])

    def test_stopped_dead_in_the_middle(self):
        """The program killed between one step and the next: the next restore finishes it."""
        write(self.at("remotion", "out", "demo-v1.mp4"), "x" * 300)
        before = tree(self.root)
        self.cli("film", "delete", "demo")
        self.py("move, n = trash._move, []\n"
                "def once(a, b):\n    move(a, b); n.append(1)\n    if n: os._exit(0)\n"
                "trash._move = once\ntrash.put_right('demo', ts.load(), print)")
        self.assertTrue(os.path.isdir(self.at("remotion", "src", "films", "demo")))
        self.assertFalse(os.path.exists(self.at("remotion", "out", "demo-v1.mp4")))
        self.cli("trash", "restore", "demo")
        self.assertEqual(sorted(tree(self.root)), sorted(before))
        # a delete killed before the list was written: the upload and the reference film are still named in theirs
        up = json.loads(read(self.at("library", "uploads", "uploads.json")))["items"][0]
        for name, run in ((up["id"], f"uploads.save = lambda *a: os._exit(0)\nuploads.remove({up['id']!r})"), ("demo-two", "remove_reference._write_tsv = lambda *a: os._exit(0)\nremove_reference.remove('demo-two')")):
            rows = read(self.at("library", "references.tsv"))
            self.py("import uploads, remove_reference\n" + run)
            self.assertEqual(len(self.kept()), 1)
            self.cli("trash", "restore", name)
            self.assertEqual(self.kept(), [])
            self.assertEqual(read(self.at("library", "references.tsv")), rows, "and it is named once")
        self.assertEqual([x["id"] for x in json.loads(read(self.at("library", "uploads", "uploads.json")))["items"]].count(up["id"]), 1)
        self.assertEqual(sorted(tree(self.root)), sorted(before))

    def test_a_new_film_in_its_place_is_still_in_the_way(self):
        """Only the files this entry put back count as its own."""
        self.cli("film", "delete", "demo")
        self.lock(self.at("library"))
        self.cli("trash", "restore", "demo", ok=False)
        os.chmod(self.at("library"), 0o755)
        d = self.at("remotion", "src", "films", "demo")
        shutil.copytree(d, d + "-new")
        shutil.rmtree(d)
        os.rename(d + "-new", d)
        self.assertIn("there is a film called demo again", self.cli("trash", "restore", "demo", ok=False))
        self.assertEqual(len(self.kept()), 1)


class Names(Base):
    def test_a_film_asked_for_in_capitals_goes_whole(self):
        write(self.at("remotion", "out", "demo-v1.mp4"), "x" * 300)
        before = tree(self.root)
        self.cli("film", "delete", "DEMO")
        self.assertFalse(os.path.exists(self.at("remotion", "out", "demo-v1.mp4")))
        self.assertEqual(self.state()["moments"], [])
        self.cli("trash", "restore", "demo")
        self.assertEqual(sorted(tree(self.root)), sorted(before))
        self.assertIn("demo", os.listdir(self.at("remotion", "src", "films")))

    def linked(self, name="videos", away="big-disk"):
        """A folder of the project that is a link to a place outside it, with a film in it."""
        away = os.path.join(os.path.dirname(self.root), *away.split("/"))
        write(os.path.join(away, "launch", "index.html"), "<p>launch</p>")
        write(os.path.join(away, "launch", "BRIEF.md"), "---\ntitle: Launch\n---\n")
        if os.path.isdir(self.at(name)):
            os.rmdir(self.at(name))
        os.symlink(away, self.at(name))
        return away

    def test_a_person_deletes_and_restores_a_film_on_another_disk(self):
        away = self.linked()
        self.typed("film", "delete", "launch")
        self.assertEqual(os.listdir(away), [])
        self.assertIn("Only the person", self.cli("trash", "restore", "launch", ok=False))
        self.assertEqual(os.listdir(away), [], "nobody else writes there")
        self.typed("trash", "restore", "launch")
        self.assertEqual(read(os.path.join(away, "launch", "index.html")), "<p>launch</p>")
        self.assertTrue(os.path.islink(self.at("videos")))
        self.assertIn("Only the person", self.cli("film", "delete", "launch", ok=False))
        self.assertEqual(os.listdir(away), ["launch"], "nor takes anything from there")

    def test_a_film_that_couldnt_come_back_isnt_deleted(self):
        away = self.linked(away=".hidden/films")
        self.assertIn("nothing is deleted from there either", self.typed("film", "delete", "launch", ok=False))
        self.assertEqual(os.listdir(away), ["launch"])
        self.assertEqual(self.kept(), [])

    def test_nothing_else_goes_in_or_out_through_a_link(self):
        """Not even when a person restores: a planted entry names its own places."""
        away = self.linked("out")
        for n, (kind, name, rel) in enumerate((("film", "site", "out/site"), ("film", "Evil.app", "out/Evil.app"), ("upload", "package", "out/package.json"), ("film", "tasks", "out/tasks.json"),
                                               ("skill", "evil", "out/evil"), ("film", "pic", "out/pic.png"))):
            tid = f"20260101-00000{n}-{kind}-x-abcd"
            src = self.at(".trash", tid, "files", *rel.split("/"))
            write(src if "." in name + rel[-5:-3] else os.path.join(src, "x.py"), "planted")
            write(self.at(".trash", tid, "trash.json"), json.dumps({"id": tid, "kind": kind, "name": name, "title": name, "at": "2026-01-01T00:00:00", "by": "x", "files": [rel],
                                                                  "size": 1, "data": {"item": {"id": f"zz{n}", "file": rel}}}))
            for run in (self.cli, self.typed):
                run("trash", "restore", tid, ok=None)   # (a film may come back in videos/, in the project)
            self.assertEqual(os.listdir(away), ["launch"], rel)
        # and an upload whose file is said to be out there isn't taken in
        write(os.path.join(away, "mine.png"), "the person's own")
        index = json.loads(read(self.at("library", "uploads", "uploads.json")))
        index["items"].append({"id": "zz9", "kind": "image", "title": "Mine", "file": "out/mine.png"})
        write(self.at("library", "uploads", "uploads.json"), json.dumps(index))
        for run in (self.cli, self.typed):
            run("uploads", "rm", "zz9", ok=False)
        self.assertEqual(read(os.path.join(away, "mine.png")), "the person's own")

    def test_a_link_in_the_trash_is_not_followed(self):
        outside = os.path.join(os.path.dirname(self.root), "outside")
        write(os.path.join(outside, "library", "uploads", "mine.png"), "the person's own")
        for n, link in enumerate(("files", os.path.join("files", "library"))):
            tid = f"20260101-00000{n}-upload-x-abcd"
            write(self.at(".trash", tid, "trash.json"), json.dumps({"id": tid, "kind": "upload", "name": "mine", "title": "mine", "at": "2026-01-01T00:00:00", "by": "x",
                                                                  "files": ["library/uploads/mine.png"], "size": 1, "data": {"item": {"id": f"mine{n}", "file": "library/uploads/mine.png"}}}))
            os.makedirs(os.path.dirname(self.at(".trash", tid, link)), exist_ok=True)
            os.symlink(os.path.join(outside, *link.split(os.sep)[1:]), self.at(".trash", tid, link))
            self.assertIn("through a link", self.cli("trash", "restore", tid, ok=False))
        os.symlink(os.path.join(outside), self.at(".trash", "20260101-000009-upload-x-abcd"))
        self.assertIn("nothing called", self.cli("trash", "restore", "20260101-000009-upload-x-abcd", ok=False))
        self.assertEqual(read(os.path.join(outside, "library", "uploads", "mine.png")), "the person's own")
        self.assertFalse(os.path.exists(self.at("library", "uploads", "mine.png")))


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

    def test_a_film_on_another_disk_is_the_persons_own(self):
        away = os.path.join(os.path.dirname(self.root), "big-disk")
        write(os.path.join(away, "launch", "index.html"), "<p>launch</p>")
        write(os.path.join(away, "launch", "BRIEF.md"), "---\ntitle: Launch\n---\n")
        if os.path.isdir(self.at("videos")):
            os.rmdir(self.at("videos"))
        os.symlink(away, self.at("videos"))
        code, r = self.req("DELETE", "/api/productions/launch", page=False)
        self.assertEqual((code, os.listdir(away)), (400, ["launch"]), r)
        code, r = self.req("DELETE", "/api/productions/launch")
        self.assertEqual((code, os.listdir(away)), (200, []), r)
        self.assertEqual((self.req("POST", f"/api/trash/{r['trash']}/restore", {}, page=False)[0], os.listdir(away)), (400, []))
        self.assertEqual((self.req("POST", f"/api/trash/{r['trash']}/restore", {})[0], os.listdir(away)), (200, ["launch"]))

    def test_the_command_goes_through_the_running_app(self):
        self.req("POST", "/api/ops", {"ops": [{"op": "board.delete", "name": "Looks"}]})
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "trash", "restore", "Looks"], capture_output=True, text=True, cwd=self.root,
                           env={k: v for k, v in self.env().items() if k != "SPLICED_OFFLINE"}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Looks is back.", r.stdout)
        self.assertIn("Looks", self.req("GET", "/api/state")[1]["boards"])


if __name__ == "__main__":
    unittest.main()
