"""Writing a file of the project (writefile.py): whole or not at all, through a new file of its own, and only in the project."""
import json, os, re, shutil, stat, subprocess, sys, tempfile, unittest

from support import FIXTURE, TOOLS

sys.path.insert(0, TOOLS)
import writefile  # noqa: E402


def text(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def put(p, s="mine"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "p")
        self.theirs = put(os.path.join(self.tmp, "elsewhere", "notes.txt"))   # (a file that isn't the project's)

    def write(self, p, s="new", **how):
        with writefile.writing(p, **how) as f:
            f.write(s)

    def left(self):
        return [f for _, _, fs in os.walk(self.tmp) for f in fs if f.startswith(".spliced-")]


class Writing(Base):
    def setUp(self):
        super().setUp()
        put(os.path.join(self.root, "spliced.json"), "{}")
        self.p = os.path.join(self.root, "a.json")

    def test_the_temporary_file_is_new_each_time_and_gone_after(self):
        names = []
        for _ in range(3):
            with writefile.writing(self.p) as f:
                f.write("new")
                names += [x for x in os.listdir(self.root) if x.startswith(".spliced-")]
                self.assertFalse(os.path.exists(self.p) and not names[:-1], "nothing is in place before it is whole")
        self.assertEqual((len(set(names)), self.left(), text(self.p)), (3, [], "new"))

    def test_a_name_that_is_taken_is_never_used(self):
        taken = os.path.join(self.root, ".spliced-one.tmp")
        os.symlink(self.theirs, taken)
        names, was = iter(["one", "two"]), writefile.secrets.token_hex
        writefile.secrets.token_hex = lambda n: next(names)
        try:
            self.write(self.p)
        finally:
            writefile.secrets.token_hex = was
        self.assertEqual((text(self.theirs), text(self.p), os.path.islink(taken)), ("mine", "new", True))

    def test_one_that_fails_leaves_the_file_as_it_was(self):
        put(self.p, "old")
        with self.assertRaises(ZeroDivisionError):
            with writefile.writing(self.p) as f:
                f.write("half")
                1 / 0
        self.assertEqual((text(self.p), self.left()), ("old", []))

    def test_permissions(self):
        mode = lambda p: stat.S_IMODE(os.stat(p).st_mode)
        usual = mode(put(os.path.join(self.root, "usual")))
        self.write(self.p)
        self.assertEqual(mode(self.p), usual)
        os.chmod(self.p, 0o640)
        self.write(self.p, keep=True)
        self.assertEqual(mode(self.p), 0o640, "a file written in place keeps its own")
        self.write(self.p, private=True)
        self.assertEqual(mode(self.p), 0o600)
        os.chmod(self.p, 0o444)
        if os.geteuid():
            with self.assertRaises(PermissionError):
                self.write(self.p, keep=True)

    def test_a_file_that_leads_out_of_the_project_is_refused(self):
        os.symlink(self.theirs, self.p)
        for go in (lambda: self.write(self.p), lambda: self.write(self.p, keep=True), lambda: writefile.copy(os.path.join(self.root, "spliced.json"), self.p),
                   lambda: writefile.adding(self.p), lambda: writefile.beside(self.p, ".jpg").__enter__(), lambda: writefile.check(self.p)):
            with self.assertRaises(writefile.LeadsOut) as e:
                go()
            self.assertTrue(isinstance(e.exception, ValueError) and isinstance(e.exception, OSError))
            self.assertTrue(str(e.exception).startswith("a.json leads outside this project"), e.exception)
        self.assertEqual((text(self.theirs), os.path.islink(self.p), self.left()), ("mine", True, []))

    def test_one_that_leads_to_nothing_outside_is_refused_too(self):
        gone = os.path.join(self.tmp, "elsewhere", "none")
        os.symlink(gone, self.p)
        for keep in (False, True):
            with self.assertRaises(writefile.LeadsOut):
                self.write(self.p, keep=keep)
        self.assertFalse(os.path.exists(gone))

    def test_links_inside_the_project_and_linked_folders_still_work(self):
        real = put(os.path.join(self.root, "sub", "real.json"), "old")
        os.symlink(real, self.p)
        self.write(self.p, keep=True)
        self.assertEqual((os.path.islink(self.p), text(real)), (True, "new"))
        other = os.path.join(self.tmp, "disk")   # (films kept on another disk: docs/trash.md)
        os.makedirs(other)
        os.symlink(other, os.path.join(self.root, "videos"))
        self.write(os.path.join(self.root, "videos", "b.json"))
        self.assertEqual(text(os.path.join(other, "b.json")), "new")

    def test_a_persons_own_settings_outside_any_project(self):
        p = os.path.join(self.tmp, "config", "settings.json")
        os.makedirs(os.path.dirname(p))
        os.symlink(self.theirs, p)
        self.write(p)
        self.assertEqual((text(p), text(self.theirs), os.path.islink(p)), ("new", "mine", False))

    def test_adding(self):
        for s in "ab":
            with writefile.adding(self.p) as f:
                f.write(s)
        self.assertEqual(text(self.p), "ab")
        same = os.path.join(self.root, "same.log")
        os.link(self.theirs, same)
        with self.assertRaises(writefile.LeadsOut):
            writefile.adding(same)
        if hasattr(os, "mkfifo"):
            pipe = os.path.join(self.root, "pipe")
            os.mkfifo(pipe)
            with self.assertRaises(OSError):   # (at once: it never waits for a reader)
                writefile.adding(pipe)
        self.assertEqual(text(self.theirs), "mine")

    def test_a_log_begun_again_is_a_new_file(self):
        os.symlink(self.theirs, self.p)
        with writefile.anew(self.p) as f:
            f.write("log")
        self.assertEqual((text(self.p), os.path.islink(self.p), text(self.theirs)), ("log", False, "mine"))

    def test_what_a_program_writes_is_settled_or_gone(self):
        with writefile.beside(self.p, ".jpg") as new:
            self.assertFalse(writefile.settle(new, self.p), "nothing was written")
        self.assertFalse(os.path.lexists(self.p))
        with writefile.beside(self.p, ".jpg") as new:
            put(new, "picture")
            self.assertTrue(writefile.settle(new, self.p))
        self.assertEqual((text(self.p), self.left()), ("picture", []))


class Callers(Base):
    """The engine's writers, in a project of their own: what isn't the project's is never written, and nothing is said in a traceback."""

    def run_in(self, code, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
        env.update(SPLICED_PROJECT=self.root, PYTHONPATH=TOOLS, THEIRS=self.theirs, XDG_CONFIG_HOME=os.path.join(self.tmp, "config"), SPLICED_NO_UPDATE_CHECK="1")
        return subprocess.run([sys.executable, *(["-c", code] if code else []), *args], env=env, capture_output=True, text=True, timeout=60)

    def test_every_kind_of_writer(self):
        shutil.copytree(FIXTURE, self.root)
        r = self.run_in('''
import json, os
import paths, film, hf, cut, folder, folders, toolbox_state, uploads, apikeys, trash, asks, importer, profiles, updates, remove_reference, kit
theirs = os.environ["THEIRS"]
F = os.path.join(paths.VIDEOS, "teaser"); os.makedirs(F, exist_ok=True)
j = lambda *p: os.path.join(F, *p)
c = lambda *p: os.path.join(paths.CACHE, *p)
say = {}
def t(at, go, leftover=".tmp"):
    for p in (at + leftover, at):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        was = None
        if os.path.isfile(p) and not os.path.islink(p):
            with open(p, "rb") as f: was = f.read()
            os.remove(p)
        with open(theirs, "w") as f: f.write('{"mine": 1}')
        os.symlink(theirs, p)
        try: go(); how = "done"
        except paths.LeadsOut: how = "refused"
        except Exception as e: how = f"{type(e).__name__}: {e}"
        with open(theirs) as f: kept = f.read() == '{"mine": 1}'
        say[f"{os.path.relpath(p, paths.ROOT)}"] = [how, kept, os.path.islink(p)]
        if os.path.lexists(p): os.remove(p)
        if was is not None:
            with open(p, "wb") as f: f.write(was)
st, up = toolbox_state.load(), uploads.load()
t(j("review.json"), lambda: film.write_json(j("review.json"), {}))
t(j("notes.txt"), lambda: film._write_text(j("notes.txt"), "x"))
t(j("theme.json"), lambda: hf._write(j("theme.json"), "{}"))
t(j("cut.json"), lambda: cut._write(j("cut.json"), {}))
t(j("film.json"), lambda: hf.write_specimen(F))
t(paths.STATE, lambda: toolbox_state.save(st))
t(uploads.INDEX, lambda: uploads.save(up))
t(paths.ENV, lambda: apikeys._write(["A=1"]))
t(c("asks", "a.json"), lambda: asks._write(c("asks", "a.json"), {}))
t(c("e.json"), lambda: trash._write(c("e.json"), {}))
t(j("p.json"), lambda: profiles._write(j("p.json"), "{}"))
t(paths.REFS_TSV, lambda: remove_reference._write_tsv(["slug"], []))
t(os.path.join(paths.UPLOADS, "x.png"), lambda: folder.copy(__import__("sys").executable, os.path.join(paths.UPLOADS, "x.png")))
t(kit.MANIFEST, lambda: kit._write_manifest({}))
print(json.dumps(say))
''')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        said = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual(len(said), 28)
        for p, (how, kept, link) in said.items():
            self.assertTrue(kept, f"{p}: {how}")
            self.assertTrue(link, f"{p}: what is there is left as it is")
            self.assertEqual(how, "done" if p.endswith(".tmp") else "refused", p)

    def test_a_command_says_it_in_a_sentence(self):
        shutil.copytree(FIXTURE, self.root)
        state = os.path.join(self.root, "library", "state.json")
        shutil.move(state, self.theirs)
        os.symlink(self.theirs, state)
        was = text(self.theirs)
        r = self.run_in("", os.path.join(TOOLS, "board.py"), "new", "Another one")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("library/state.json leads outside this project", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(text(self.theirs), was)


class Guard(unittest.TestCase):
    # what writes a file in a way of its own, and why that is right
    OWN = {("cut.py", "os.fdopen(fd"): "a lock it made new", ("make.py", "os.fdopen("): "a file it made new",
           ("makers.py", "open(txt"): "a private folder it made", ("skillstore.py", "open(dst"): "a staging folder it made",
           ("skillstore.py", "open(os.path.join(stage"): "a staging folder it made", ("skillstore.py", "shutil.copy2(os.path.join(real"): "a staging folder it made",
           ("trash.py", "shutil.copy2("): "a new name in the trash, links kept as links", ("writefile.py", ""): "the writer"}
    WRITES = re.compile(r'''\b(?:os\.fdopen|open)\(.*?,\s*(?:mode=)?["'][wax]b?\+?["']|shutil\.copy(?:file|2)?\(|\.write_(?:text|bytes)\(|\+ ["']\.(?:tmp|part|end)["']''')

    def test_every_file_is_written_through_the_one_writer(self):
        found = []
        for d, _, fs in os.walk(TOOLS):
            if any(x in os.path.relpath(d, TOOLS).split(os.sep) for x in ("kit", "templates", "__pycache__", "web", "skills")):
                continue
            for f in fs:
                if f.endswith(".py"):
                    for n, line in enumerate(text(os.path.join(d, f)).splitlines(), 1):
                        if self.WRITES.search(line) and not any(f == a and b in line for a, b in self.OWN):
                            found.append(f"{f}:{n}: {line.strip()[:110]}")
        self.assertEqual(found, [], "write a project's file with paths.writing, adding, copy or beside (writefile.py)")


if __name__ == "__main__":
    unittest.main()
