"""A reference film taken out of the library with all its scenes, and put back (spliced/remove_reference.py): what the
command says first, what it takes and what it leaves, the indexes rebuilt without it, the copy kept to restore, and the
same through the app's server. Each test works on its own copy of the fixture."""
import filecmp, http.client, json, os, socket, subprocess, sys, time, unittest

import support

SLUG = "demo-two"
VIDEO = os.path.join("reference", "Demo two [abc123].mp4")


def tree(root):
    """Every file under root, relative, with its bytes: to tell a restore put back exactly what was there."""
    out = {}
    for d, _, files in os.walk(root):
        if os.path.relpath(d, root).split(os.sep)[0] in (".cache", ".trash"):
            continue
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


class Remove(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        # the app's index as the server leaves it: films, and the rest (tags, styles) the removal must keep
        os.makedirs(os.path.join(self.root, ".cache"))
        with open(os.path.join(self.root, ".cache", "library.json"), "w") as f:
            json.dump({"films": [{"slug": "demo-one"}, {"slug": SLUG}], "tags": {"role": {"hook": "the opening"}}, "styles": {"sections": []}}, f)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        self.env.update(SPLICED_PROJECT=self.root, XDG_CONFIG_HOME=os.environ["XDG_CONFIG_HOME"])

    def run_tool(self, *args, stdin=subprocess.DEVNULL, agent=False):
        if "--yes" in args and not agent:   # (typed by a person)
            return support.at_keyboard(self.root, "reference", *args)
        return subprocess.run([sys.executable, os.path.join(support.TOOLS, "cli.py"), "reference", *args], env=self.env,
                              capture_output=True, text=True, cwd=self.root, stdin=stdin)

    def at(self, *p):
        return os.path.join(self.root, *p)

    def read(self, *p):
        with open(self.at(*p), encoding="utf-8") as f:
            return f.read()

    def index(self):
        with open(self.at(".cache", "library.json")) as f:
            return json.load(f)

    def kept(self):
        return sorted(x for x in os.listdir(self.at(".trash")) if x != ".gitignore")

    def said(self, r):
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        return r.stdout + r.stderr

    # ---- before anything goes

    def test_a_film_is_never_called_unused_while_the_boards_cannot_be_read(self):
        """Nor while a film's plan can't be: refused, and nothing is changed."""
        boards, plan = self.at("library", "state.json"), self.at("remotion", "src", "films", "demo", "storyboard.json")
        with open(boards, "rb") as f:
            whole = f.read()
        cut = whole.index(b"\n") + 1
        for what, raw in {"a stray byte": whole[:cut] + b"\xe9" + whole[cut:], "a merge's marks": whole[:cut] + b"<<<<<<< ours\n" + whole[cut:]}.items():
            with self.subTest(what):
                with open(boards, "wb") as f:
                    f.write(raw)
                before = tree(self.root)
                for how in (["--dry-run"], ["--yes"]):
                    r = self.run_tool("remove", SLUG, *how)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("library/state.json can't be understood", self.said(r))
                self.assertEqual(tree(self.root), before)
        with open(boards, "wb") as f:
            f.write(whole)
        with open(plan, "ab") as f:   # a plan with a stray byte still says what it borrows
            f.write(b"\xe9")
        self.assertIn('film "demo": demo-two/s02', self.said(self.run_tool("remove", SLUG, "--dry-run")))
        os.makedirs(self.at("videos", "acme", "film.json"))   # (not a plain file, as a pipe isn't)
        with open(self.at("videos", "acme", "index.html"), "w") as f:
            f.write("<p>a film</p>")
        r = self.run_tool("remove", SLUG, "--dry-run")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("videos/acme/film.json can't be understood", self.said(r))

    def test_a_dry_run_says_what_goes_and_where_it_is_used_and_changes_nothing(self):
        before = tree(self.root)
        r = self.run_tool("remove", SLUG, "--dry-run")
        out = self.said(r)
        self.assertEqual(r.returncode, 0, out)
        for part in (VIDEO, "3 scenes", "their 3 stills", "library/references/demo-two/", "library/references.tsv",
                     "library/INDEX.md and the app's index",
                     'board "Fixture board": beat 2 (demo-two/s02)', 'film "Demo film": beat demo (demo-two/s02)',
                     "1 moment: demo-two/s02 @ 0:01.50", "library/STYLES.md: names it 4 times", "Nothing was removed (--dry-run)"):
            self.assertIn(part, out)
        self.assertNotIn("demo-one/s01", out, "only this film's scenes are where it is used")
        self.assertEqual(tree(self.root), before)
        self.assertFalse(os.path.exists(self.at(".trash")))

    def test_it_asks_and_an_agent_without_the_persons_yes_removes_nothing(self):
        before = tree(self.root)
        for args in ((), ("--yes",)):
            r = self.run_tool("remove", SLUG, *args, agent=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("Nothing is deleted yet. Spliced asks the person first", self.said(r))
        self.assertEqual(tree(self.root), before)

    def test_an_unknown_film_is_a_sentence(self):
        r = self.run_tool("remove", "no-such-film", "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no film called no-such-film in the library (films: demo-one, demo-two)", self.said(r))
        r = self.run_tool("remove", "../reference", "--yes")
        self.assertIn("isn't a film's name", self.said(r))

    def test_a_film_still_being_imported_is_not_removed(self):
        os.makedirs(self.at(".cache", "imports"))
        with open(self.at(".cache", "imports", "abc123.json"), "w") as f:
            json.dump({"id": "abc123", "src": "https://example.com/v", "slug": None, "film": SLUG, "status": "running", "created": "2026-01-01T00:00:00",
                       "steps": {}, "log": []}, f)
        r = self.run_tool("remove", SLUG, "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("still being imported", self.said(r))
        self.assertTrue(os.path.isdir(self.at("library", "references", SLUG)))

    # ---- what goes, what stays

    def test_removal_takes_the_film_and_its_scenes_and_leaves_what_uses_them(self):
        os.makedirs(self.at(".cache", "imports"))
        with open(self.at(".cache", "imports", "def456.json"), "w") as f:   # the finished import that brought it in
            json.dump({"id": "def456", "src": "https://example.com/v", "slug": None, "film": SLUG, "status": "done", "created": "2026-01-01T00:00:00",
                       "steps": {}, "log": []}, f)
        state, storyboard, styles = self.read("library", "state.json"), self.read("remotion", "src", "films", "demo", "storyboard.json"), self.read("library", "STYLES.md")
        r = self.run_tool("remove", SLUG, "--yes")
        out = self.said(r)
        self.assertEqual(r.returncode, 0, out)
        self.assertIn("Removed demo-two: its 3 scenes are out of the library", out)
        self.assertIn("reference restore demo-two", out)
        # gone: the breakdown, the film's file, its row, its import
        self.assertFalse(os.path.exists(self.at("library", "references", SLUG)))
        self.assertFalse(os.path.exists(self.at(VIDEO)))
        self.assertNotIn(SLUG, self.read("library", "references.tsv"))
        self.assertFalse(os.path.exists(self.at(".cache", "imports", "def456.json")))
        # the other film is untouched
        self.assertTrue(os.path.exists(self.at("reference", "demo-one.mp4")))
        self.assertIn("demo-one\treference/demo-one.mp4", self.read("library", "references.tsv"))
        # the indexes are rebuilt without it: INDEX.md, and the app's films (the rest of its index kept as it was)
        self.assertNotIn(SLUG, self.read("library", "INDEX.md"))
        self.assertIn("demo-one", self.read("library", "INDEX.md"))
        lib = self.index()
        self.assertEqual([f["slug"] for f in lib["films"]], ["demo-one"])
        self.assertEqual(len(lib["films"][0]["scenes"]), 2, "the film that stays is written in full, from its breakdown")
        self.assertEqual(lib["tags"], {"role": {"hook": "the opening"}})
        # what uses it is left as it was: boards, moments and reviews, the film's storyboard, the hand-written pages
        self.assertEqual(self.read("library", "state.json"), state)
        self.assertEqual(self.read("remotion", "src", "films", "demo", "storyboard.json"), storyboard)
        self.assertEqual(self.read("library", "STYLES.md"), styles)
        # and everything removed is kept, written down
        kept = self.kept()
        self.assertEqual(len(kept), 1)
        self.assertIn("-reference-demo-two-", kept[0])
        with open(self.at(".trash", kept[0], "trash.json")) as f:
            note = json.load(f)
        self.assertEqual(note["data"]["row"][0], SLUG)
        self.assertEqual(sorted(note["files"]), sorted(["library/references/demo-two", "reference/Demo two [abc123].mp4", ".cache/imports/def456.json"]))
        self.assertTrue(os.path.isfile(self.at(".trash", kept[0], "files", VIDEO)))

    def test_a_file_kept_outside_reference_stays_where_it_is(self):
        os.makedirs(self.at("clips"))
        os.rename(self.at(VIDEO), self.at("clips", "two.mp4"))
        tsv = self.read("library", "references.tsv").replace(VIDEO, "clips/two.mp4")
        with open(self.at("library", "references.tsv"), "w") as f:
            f.write(tsv)
        out = self.said(self.run_tool("remove", SLUG, "--yes"))
        self.assertIn("clips/two.mp4 isn't in reference/, so it stays where it is", out)
        self.assertTrue(os.path.isfile(self.at("clips", "two.mp4")))
        self.assertFalse(os.path.exists(self.at("library", "references", SLUG)))

    # ---- and back

    def test_restore_puts_back_exactly_what_was_there(self):
        before = tree(self.root)
        self.assertEqual(self.run_tool("remove", "demo-one", "--yes").returncode, 0)   # (the first line of the list: it goes back there)
        self.assertEqual(self.run_tool("restore", "demo-one").returncode, 0)
        self.assertEqual(self.run_tool("remove", SLUG, "--yes").returncode, 0)
        r = self.run_tool("restore", SLUG)
        out = self.said(r)
        self.assertEqual(r.returncode, 0, out)
        self.assertIn("Put back Demo two (demo-two): its 3 scenes are in the library again", out)
        after = tree(self.root)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        self.assertEqual(changed, [os.path.join("library", "INDEX.md")], "only the generated index is written again")
        self.assertIn(SLUG, after[os.path.join("library", "INDEX.md")].decode())
        self.assertEqual([f["slug"] for f in self.index()["films"]], ["demo-one", SLUG])
        self.assertEqual(self.kept(), [], "the kept copy went back")
        self.assertIn("nothing removed called demo-two", self.said(self.run_tool("restore", SLUG)))

    def test_restore_is_refused_when_the_name_is_taken_again(self):
        self.assertEqual(self.run_tool("remove", SLUG, "--yes").returncode, 0)
        os.makedirs(self.at("library", "references", SLUG))
        r = self.run_tool("restore", SLUG)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the library has a film called demo-two again", self.said(r))
        self.assertEqual(len(self.kept()), 1, "the kept copy is still there")


class ThroughTheApp(unittest.TestCase):
    """The Films view's Remove: the server says what would go, removes it, tells open tabs which film left, and puts
    it back. Behind the same guard as everything else."""

    def setUp(self):
        self.root = support.project(self)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        self.proc = subprocess.Popen([*support.as_person("toolbox.py"), "--port", str(self.port), "--no-open"],
                                     env={**env, "SPLICED_PROJECT": self.root}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop)
        for _ in range(900):
            try:
                if self.req("GET", "/api/info")[0] == 200:
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("the server didn't start")

    def stop(self):
        self.proc.terminate()
        self.proc.wait(timeout=5)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers={"Host": f"localhost:{self.port}", **({} if method == "GET" else {"Origin": f"http://localhost:{self.port}"}), **(headers or {})})
        r = c.getresponse()
        out = (r.status, r.read())
        c.close()
        return out

    def films(self):
        return [f["slug"] for f in json.loads(self.req("GET", "/api/library")[1])["films"]]

    def test_the_app_removes_a_film_and_its_scenes_leave_the_library(self):
        code, body = self.req("GET", f"/api/references/{SLUG}")
        self.assertEqual(code, 200)
        plan = json.loads(body)
        self.assertEqual((plan["scenes"], plan["file"], plan["busy"]), (3, VIDEO.replace(os.sep, "/"), []))
        self.assertIn("Fixture board", [u["name"] for u in plan["used"] if u["kind"] == "board"])
        self.assertEqual(self.req("GET", "/api/references/no-such-film")[0], 404)
        # another site's page can't remove anything
        self.assertEqual(self.req("DELETE", f"/api/references/{SLUG}", headers={"Origin": "https://example.com", "Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "library", "references", SLUG)))
        # an open tab hears which film left, so it can drop its scenes where they stand
        events = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        events.request("GET", "/api/events", headers={"Host": f"localhost:{self.port}"})
        stream = events.getresponse()
        self.assertIn(b'"hello"', stream.fp.readline())
        code, body = self.req("DELETE", f"/api/references/{SLUG}")
        self.assertEqual(code, 200, body)
        self.assertTrue(json.loads(body)["kept"].startswith(".trash/"))
        heard = None
        for _ in range(40):
            line = stream.fp.readline()
            if line.startswith(b"data: ") and b'"library"' in line:
                heard = json.loads(line[6:])
                break
        events.close()
        self.assertEqual(heard and heard.get("removed"), [SLUG], heard)
        self.assertEqual(self.films(), ["demo-one"])
        self.assertEqual(self.req("GET", f"/project/library/references/{SLUG}/scenes/s01.jpg")[0], 404)
        # and back
        code, body = self.req("POST", f"/api/references/{SLUG}/restore", body={})
        self.assertEqual(code, 200, body)
        self.assertEqual(self.films(), ["demo-one", SLUG])


if __name__ == "__main__":
    unittest.main()
