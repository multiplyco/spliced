"""Writing a file of the project (writefile.py): whole or not at all, through a new file of its own, and never through one that leads out of the project."""
import ast, errno, json, os, shutil, stat, subprocess, sys, tempfile, unittest
from unittest import mock

from support import FIXTURE, TOOLS, fake_npm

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
            self.assertFalse(os.path.exists(new))
        self.assertEqual((text(self.p), self.left()), ("picture", []))

    def test_only_a_plain_file_made_there_is_brought_in(self):
        def link(new): os.symlink(self.theirs, new)
        def same(new): os.link(self.theirs, new)
        def swapped(new):   # the folder itself, for a link to another one
            d = os.path.dirname(new)
            os.rmdir(d)
            os.symlink(os.path.dirname(self.theirs), d)
            put(new, "film")
        for how in (link, same, swapped):
            with writefile.beside(self.p, ".mp4") as new:
                how(new)
                self.assertFalse(writefile.settle(new, self.p), how.__name__)
            self.assertFalse(os.path.lexists(os.path.dirname(new)), f"{how.__name__}: the link goes too")
            self.assertFalse(os.path.lexists(self.p))
        self.assertEqual(text(self.theirs), "mine")

    def test_a_project_on_another_disk(self):
        was, far = os.replace, []
        def replace(a, b):
            if not far:
                far.append(a)
                raise OSError(writefile.errno.EXDEV, "another disk")
            was(a, b)
        with writefile.beside(self.p, ".jpg") as new:
            put(new, "picture")
            os.replace = replace
            try:
                self.assertTrue(writefile.settle(new, self.p))
            finally:
                os.replace = was
        self.assertEqual((text(self.p), self.left(), len(far)), ("picture", [], 1))

    def test_what_a_killed_run_left_goes_after_a_day(self):
        name = lambda k, end="": f".spliced-{k * 16}{end}"
        old = [put(os.path.join(self.root, "videos", "a", name("a", ".part.mp4"))), os.path.dirname(put(os.path.join(self.root, "videos", name("b"), "x.mp4")))]
        link = os.path.join(self.root, name("c"))
        os.symlink(os.path.dirname(self.theirs), link)
        kept = [put(os.path.join(self.root, *p)) for p in ((".spliced.json",), (".spliced-notes.md",), ("node_modules", name("d", ".tmp")), ("a.mp4",))]
        long = put(os.path.join(self.root, name("e"), "still-rendering.mp4"))
        put(os.path.join(self.root, name("f", ".tmp")))
        rooms, was = os.path.join(self.tmp, "t"), writefile.tempfile.tempdir
        os.mkdir(rooms, 0o700)
        ended = subprocess.Popen([sys.executable, "-c", ""])
        ended.wait()
        room = os.path.dirname(put(os.path.join(rooms, f"{writefile.ROOM}{ended.pid}-x", "v.mp4")))
        cached = os.path.dirname(put(os.path.join(writefile._rooms(), f"{ended.pid}-x", "v.mp4")))
        alive = os.path.dirname(put(os.path.join(writefile.rooms(), f"{os.getpid()}-x", "v.mp4")))   # (a render that takes days)
        self.addCleanup(shutil.rmtree, alive)
        made = [os.path.join(x, "v.mp4") for x in (room, cached, alive)]
        for p in (old[0], os.path.join(old[1], "x.mp4"), old[1], link, *kept, os.path.dirname(long), *made, room, cached, alive):
            os.utime(p, (1e9, 1e9), follow_symlinks=False)
        writefile.tempfile.tempdir = rooms
        try:
            self.assertEqual(writefile.sweep(self.root), 5)
        finally:
            writefile.tempfile.tempdir = was
        self.assertEqual([p for p in (*old, link, room, cached) if os.path.lexists(p)], [])
        self.assertTrue(all(map(os.path.exists, (*kept, long, made[2], os.path.join(self.root, name("f", ".tmp")), self.theirs))))

    def test_a_room_is_new_and_gone_after(self):
        with self.assertRaises(ZeroDivisionError):
            with writefile.room(self.p) as d:
                self.assertEqual((d.startswith(self.root), os.listdir(d), stat.S_IMODE(os.stat(d).st_mode)), (False, [], 0o700))
                put(os.path.join(d, "a.mp4"))
                1 / 0
        self.assertFalse(os.path.exists(d))
        self.assertEqual(os.listdir(self.root), ["spliced.json"])
        os.symlink(self.theirs, self.p)
        with self.assertRaises(writefile.LeadsOut):
            writefile.room(self.p).__enter__()

    def home(self):
        """A home of this test's own, and where rooms are in it."""
        h, was = os.path.join(self.tmp, "home"), os.environ["HOME"]
        os.mkdir(h, 0o700)
        os.environ["HOME"] = h
        self.addCleanup(os.environ.__setitem__, "HOME", was)
        return h, writefile.rooms()

    def test_rooms_are_in_the_persons_own_cache(self):
        import pwd
        real = os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
        self.assertNotIn(os.path.realpath(writefile.rooms()), [os.path.join(real, *p, "rooms") for p in (("Library", "Caches", "Spliced"), (".cache", "spliced"))],
                         "a test never makes one in the real cache")
        h, _ = self.home()
        was, base = sys.platform, os.environ.get("XDG_CACHE_HOME")
        try:
            for on, cache, at in (("darwin", None, "Library/Caches/Spliced/rooms"), ("darwin", "/elsewhere", "Library/Caches/Spliced/rooms"), ("linux", None, ".cache/spliced/rooms"),
                                  ("linux", "not/whole", ".cache/spliced/rooms"), ("linux", os.path.join(h, "c"), "c/spliced/rooms")):
                sys.platform = on
                os.environ.pop("XDG_CACHE_HOME", None)
                if cache:
                    os.environ["XDG_CACHE_HOME"] = cache
                self.assertEqual(writefile.rooms(), os.path.join(h, at))
        finally:
            sys.platform = was
            os.environ.pop("XDG_CACHE_HOME", None)
            if base:
                os.environ["XDG_CACHE_HOME"] = base
        with writefile.room(self.p) as d:
            self.assertEqual(os.path.dirname(d), writefile.rooms())
            self.assertTrue(os.path.basename(d).startswith(f"{os.getpid()}-"))
            for x in (d, writefile.rooms(), os.path.dirname(writefile.rooms())):
                self.assertEqual(stat.S_IMODE(os.stat(x).st_mode), 0o700, x)

    def test_a_cache_others_could_change_is_refused(self):
        h, rooms = self.home()
        top = os.path.dirname(rooms)
        def opened(p):
            os.makedirs(p, exist_ok=True)
            os.chmod(p, 0o777)
        def linked(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.symlink(os.path.dirname(self.theirs), p)
        for how, p in ((opened, h), (opened, os.path.dirname(top)), (opened, top), (opened, rooms), (linked, top), (linked, rooms)):
            how(p)
            with self.assertRaises(writefile.Unsafe, msg=f"{how.__name__} {p}") as e:
                writefile.room(self.p).__enter__()
            self.assertIn("a folder only you can write in", str(e.exception))
            os.chmod(h, 0o700)
            for x in os.listdir(h):
                shutil.rmtree(os.path.join(h, x))
        self.assertEqual(os.listdir(os.path.dirname(self.theirs)), ["notes.txt"])

    def refused(self, code=None):
        """No room is had, it is said in a sentence, and none is made in the temporary folder. `code`: what making one is answered with."""
        made, was = [], tempfile.mkdtemp

        def mkdtemp(prefix=None, dir=None):
            if dir and code:
                raise OSError(code, os.strerror(code))
            made.append(was(prefix=prefix, dir=dir or self.tmp))
            return made[-1]
        with mock.patch.object(writefile.tempfile, "mkdtemp", mkdtemp), self.assertRaises((writefile.Unsafe, writefile.Full)) as e:
            writefile.room(self.p).__enter__()
        self.assertEqual(made, [])
        return str(e.exception)

    def test_inside_an_agents_fence_it_is_the_temporary_folder(self):
        self.home()
        was, no = tempfile.mkdtemp, writefile.errno

        def fenced(code):
            def mkdtemp(prefix=None, dir=None):
                if dir:
                    raise OSError(code, "no")
                return was(prefix=prefix, dir=self.tmp)
            return mock.patch.object(writefile.tempfile, "mkdtemp", mkdtemp)
        os.makedirs(writefile.rooms(), 0o700)
        for on, its in (("darwin", (no.EPERM,)), ("linux", (no.EROFS, no.EACCES))):
            if on == "darwin" and sys.platform != on:   # (its folders have flags, which only a Mac's do)
                continue
            with mock.patch.object(sys, "platform", on), mock.patch.object(writefile, "_confined", lambda: True):
                rooms = writefile._rooms()
                for code in its:
                    with self.subTest(f"{on} {no.errorcode[code]}"), fenced(code), writefile.room(self.p) as d:
                        self.assertTrue(os.path.basename(d).startswith(f"{writefile.ROOM}{os.getpid()}-"))
                for code in {no.EPERM, no.EROFS, no.EACCES, no.EMFILE, no.ENOSPC, no.EDQUOT, no.EIO} - set(its):   # (not what a fence says there)
                    with self.subTest(f"{on} {no.errorcode[code]}"):
                        self.refused(code)
                os.chmod(rooms, 0o500)   # (its own permissions say no: that is no fence)
                with self.subTest(f"{on}, its own permissions"), mock.patch.object(writefile, "_rooms", lambda: rooms):
                    self.refused(no.EACCES)
                os.chmod(rooms, 0o700)

    def test_outside_a_fence_it_is_never_the_temporary_folder(self):
        self.home()
        self.assertFalse(writefile._confined())
        no = writefile.errno
        for code in (no.EPERM, no.EROFS, no.EACCES):
            with self.subTest(no.errorcode[code]):
                self.assertIn("isn't locked and is yours to write in", self.refused(code))

    def test_a_hosted_one_never_uses_the_temporary_folder(self):
        self.home()
        no = writefile.errno
        with mock.patch.object(writefile, "_confined", lambda: True), mock.patch.dict(os.environ, {"SPLICED_HOSTED": "1"}):
            for on, code in (("linux", no.EROFS), ("linux", no.EACCES), (sys.platform, no.EPERM)):
                with self.subTest(f"{on} {no.errorcode[code]}"), mock.patch.object(sys, "platform", on):
                    self.assertEqual(self.refused(code), writefile.NOWHERE)

    @unittest.skipUnless(sys.platform == "darwin", "a Mac's own locks and rules")
    def test_a_folder_the_person_locked_is_said(self):
        _, rooms = self.home()
        os.makedirs(rooms, 0o700)
        os.chmod(os.path.dirname(rooms), 0o700)
        rule = "everyone deny add_file,add_subdirectory"
        for name, on, off in (("locked", ["chflags", "uchg"], ["chflags", "nouchg"]), ("a rule", ["chmod", "+a", rule], ["chmod", "-N"])):
            for there in (True, False):   # (the folder itself, and the one over it before there are any rooms)
                if there:
                    os.makedirs(rooms, 0o700, exist_ok=True)
                else:
                    os.rmdir(rooms)
                p = rooms if there else os.path.dirname(rooms)
                subprocess.run([*on, p], check=True)
                try:
                    for inside in (False, True):   # (a fence that isn't what said no changes nothing)
                        with self.subTest(f"{name}, {os.path.basename(p)}, {inside}"), mock.patch.object(writefile, "_confined", lambda: inside):
                            self.assertIn(rooms, self.refused())
                finally:
                    subprocess.run([*off, p], check=True)

    @unittest.skipUnless(sys.platform == "linux", "how Linux says it")
    def test_a_process_that_gave_up_new_privileges(self):
        code = "import ctypes, writefile as w\na = w._confined()\nctypes.CDLL(None).prctl(38, 1, 0, 0, 0)\nprint(a, w._confined())"
        r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": TOOLS}, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout.strip(), "False True", r.stderr[-800:])

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("sandbox-exec"), "a Mac's own fence")
    def test_in_a_real_fence(self):
        _, rooms = self.home()
        open_to = [self.root, os.path.join(self.tmp, "t")]   # the project and the temporary folder, as an agent's fence has it
        os.mkdir(open_to[1])
        opened = "(allow file-write* (subpath \"/dev\") " + " ".join(f'(subpath "{p}")' for p in open_to) + ")"
        fence = "(version 1)(allow default)(deny file-write*)" + opened
        closed = "(version 1)(deny default)(allow process*)(allow file-read*)(allow sysctl-read)" + opened   # (all that isn't named is refused)
        code = ("import os, sys, writefile as w\nwith w.beside(sys.argv[1], '.mp4') as n:\n    open(n, 'w').write('film')\n"
                "    print(os.path.dirname(os.path.dirname(n)), w.settle(n, sys.argv[1]))")
        for start, at in (([], rooms), (["sandbox-exec", "-p", fence], open_to[1]), (["sandbox-exec", "-p", closed], open_to[1])):
            r = subprocess.run([*start, sys.executable, "-c", code, self.p], env={**os.environ, "PYTHONPATH": TOOLS, "TMPDIR": open_to[1], "PYTHONDONTWRITEBYTECODE": "1"},
                               capture_output=True, text=True, timeout=30)
            self.assertEqual((r.stdout.strip(), text(self.p)), (f"{at} True", "film"), r.stderr[-800:])
            os.remove(self.p)
        with writefile.room(self.p) as d:   # the app's own: what is in the fence can put nothing in it
            r = subprocess.run(["sandbox-exec", "-p", fence, "/bin/ln", "-s", self.theirs, os.path.join(d, "v.mp4")], capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(os.listdir(d), [])

    def test_hosted_no_folder_and_no_reason_is_said(self):
        rooms = writefile.rooms()
        with mock.patch.dict(os.environ, {"SPLICED_HOSTED": "1"}):
            for code in (errno.EACCES, errno.EPERM, errno.EROFS, errno.ENOSPC):
                said = self.refused(code)
                self.assertRegex(said, "whoever runs", code)
                for no in (rooms, os.path.expanduser("~"), os.strerror(code).lower(), "/", "your"):
                    self.assertNotIn(no, said, code)
            os.makedirs(rooms, exist_ok=True)
            os.chmod(rooms, 0o777)
            self.assertEqual(self.refused(), writefile.NOWHERE)
            os.chmod(rooms, 0o700)
        self.assertIn(rooms, self.refused(errno.EACCES), "on a person's own computer the folder is named")

    def test_which_disk_is_full(self):
        usage, was = writefile.shutil.disk_usage, os.replace
        left = {}
        writefile.shutil.disk_usage = lambda p: shutil._ntuple_diskusage(0, 0, left[p])
        try:
            left.update(mac=5 << 20, disk=9 << 30)
            self.assertRegex(writefile.full("mac", "disk"), "^this computer's own disk, .* is nearly full \\(5 MB left\\)")
            left.update(mac=9 << 30, disk=0)
            self.assertRegex(writefile.full("mac", "disk"), "^the project's disk is full \\(0 MB left\\)")
            left.update(disk=9 << 30)
            self.assertEqual(writefile.full("mac", "disk"), "")
            put(self.p, "old")
            left[self.root] = 0
            with writefile.beside(self.p, ".mp4") as new:
                put(new, "film")
                calls = []
                def replace(a, b):
                    calls.append(a)
                    raise OSError(writefile.errno.EXDEV if len(calls) == 1 else writefile.errno.ENOSPC, "no")
                os.replace = replace
                with self.assertRaises(writefile.Full) as e:
                    writefile.settle(new, self.p)
            self.assertIn("the project's disk is full", str(e.exception))
        finally:
            writefile.shutil.disk_usage, os.replace = usage, was
        self.assertEqual((text(self.p), self.left()), ("old", []))

    def test_a_folder_copied_into_one_that_is_there(self):
        src, dst = os.path.join(self.root, "from"), os.path.join(self.root, "to")
        put(os.path.join(src, "a", "one.txt"), "1")
        put(os.path.join(src, "two.txt"), "2")
        put(os.path.join(dst, "a", "mine.txt"))
        writefile.tree(src, dst)
        self.assertEqual([text(os.path.join(dst, *p)) for p in (("a", "one.txt"), ("two.txt",), ("a", "mine.txt"))], ["1", "2", "mine"])
        os.remove(os.path.join(dst, "two.txt"))
        os.symlink(self.theirs, os.path.join(dst, "two.txt"))
        with self.assertRaises(writefile.LeadsOut):
            writefile.tree(src, dst)
        self.assertEqual(text(self.theirs), "mine")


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

    def program(self, name, code):
        """A stand-in for a program, first on the PATH."""
        p = put(os.path.join(self.tmp, "bin", name), f"#!{sys.executable}\nimport os, sys\n{code}\n")
        os.chmod(p, 0o755)
        return os.path.dirname(p)

    def test_what_other_programs_make_comes_in_as_a_file_of_its_own(self):
        shutil.copytree(FIXTURE, self.root)
        self.program("ffmpeg", 'open(sys.argv[-1], "w").write("sheet")')
        self.program("ffprobe", "print(4)")
        self.program("uv", '[open(os.path.join(sys.argv[-1], s + ".wav"), "w").write(s) for s in ("vocals", "drums", "bass", "other")]')
        b = self.program("npx", 'print("Rendering"); open(sys.argv[5], "w").write("film")')
        os.makedirs(os.path.join(self.root, "remotion", "node_modules", "remotion"))
        fake_npm(b)
        r = self.run_in(f'''
import json, os, sys, types
os.environ["PATH"] = {b!r} + os.pathsep + os.environ["PATH"]
sys.modules["numpy"] = types.ModuleType("numpy")   # (sound.py's; the stems need none of it)
import digest, film, paths, sound
theirs, say = os.environ["THEIRS"], {{}}
def t(at, go):
    os.makedirs(os.path.dirname(at), exist_ok=True)
    for planted in (False, True):
        if planted:
            os.path.lexists(at) and os.remove(at)
            os.symlink(theirs, at)
        try: go(); how = "done"
        except paths.LeadsOut: how = "refused"
        except SystemExit as e: how = str(e)
        with open(theirs) as f: kept = f.read() == "mine"
        with open(at) as f: made = f.read()
        say.setdefault(os.path.basename(at), []).append([how, kept, made])
D = os.path.join(paths.ROOT, "profiles", "acme", "digest")
t(os.path.join(D, "sheets", "film.jpg"), lambda: digest.video("film.mp4", "film.mp4", D, {{"documents": []}}))
S = os.path.join(paths.CACHE, "stems")
def stems():
    for s in ("vocals", "bass", "other"):
        p = os.path.join(S, s + ".wav")
        os.path.exists(p) and os.remove(p)
    sound.separate("a.wav", S)
t(os.path.join(S, "drums.wav"), stems)
R = os.path.join(paths.REMOTION, "out", "demo-v9.mp4")
film._render_file = lambda *a: "demo-v9"
film._after_render = lambda *a: None
import argparse
a = argparse.Namespace(slug="demo", beat=None, pad=0, scale=1, note="", fixes=None, done=None)
t(R, lambda: film._render_now(a))
say["left"] = [f for d, ds, fs in os.walk(paths.ROOT) for f in ds + fs if f.startswith(".spliced-")]
print(json.dumps(say))
''')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        said = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual(said.pop("left"), [])
        self.assertEqual(said, {"film.jpg": [["done", True, "sheet"], ["done", True, "mine"]], "drums.wav": [["done", True, "drums"], ["refused", True, "mine"]],
                                "demo-v9.mp4": [["done", True, "film"], ["refused", True, "mine"]]})

    def test_a_command_the_disk_wont_take_says_so(self):
        shutil.copytree(FIXTURE, self.root)
        folder = os.path.join(self.root, "library")
        os.chmod(folder, 0o555)
        try:
            r = self.run_in("", os.path.join(TOOLS, "board.py"), "new", "Another one")
        finally:
            os.chmod(folder, 0o755)
        if os.geteuid():
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("library/state.json couldn't be saved (permission denied), so nothing was changed", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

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


class Writes(ast.NodeVisitor):
    """Every place in a source that writes a file, but for one that goes by a name from writefile.py (check, beside, room) or from a
    folder made for it (TemporaryDirectory, mkdtemp). Names are followed inside a function, and from it into the ones it holds. What it
    can't see: a path handed to another function to write; code kept in a string, a script given to `sh -c` among it; a program whose
    output isn't last or after -o (ffmpeg's second of two, say), or whose name is in a variable (but for ffmpeg, told by its flags); a program that writes in the
    folder it is run in; a writer reached under another name (`w = open`, getattr). os.replace, rename and link are left out on
    purpose: they put a name in place and never write through the one that was there."""
    SAFE = {"check", "beside", "room", "near", "writing", "adding", "TemporaryDirectory", "NamedTemporaryFile", "TemporaryFile", "mkdtemp", "mkstemp", "BytesIO", "StringIO"}
    READERS = {"Image", "fitz", "webbrowser", "z", "opener", "_OPENER", "webget"}   # (an .open() of theirs takes no mode, and opens to read)
    VIDEO, ALONE = {"-i", "-y", "-frames:v", "-c:v", "-movflags", "-crf"}, {"-y", "-n", "-an", "-vn", "-sn", "-shortest", "--"}   # (ALONE: no value after it)

    def __init__(self, source):
        self.lines, self.found, self.safe, self.lists = source.splitlines(), [], [set()], {}
        tree = ast.parse(source)
        self.modules = {(a.asname or a.name).split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        self.visit(tree)

    def ok(self, e):
        """Is this a name from the writer, or a path that starts with one?"""
        if isinstance(e, ast.Name):
            return any(e.id in s for s in self.safe)
        if isinstance(e, ast.Call):
            f = self.name(e.func)
            if f in self.SAFE:
                return True
            if f in ("items", "values", "replace") and isinstance(e.func, ast.Attribute):
                return self.ok(e.func.value)
            return f in ("join", "realpath", "abspath", "normpath", "relpath", "str", "Path") and bool(e.args) and self.ok(e.args[0])
        if isinstance(e, ast.JoinedStr):
            return bool(e.values) and self.ok(e.values[0])
        if isinstance(e, ast.IfExp):
            return self.ok(e.body) and self.ok(e.orelse)
        inner = {ast.BinOp: "left", ast.Subscript: "value", ast.Attribute: "value", ast.FormattedValue: "value", ast.DictComp: "value", ast.ListComp: "elt"}.get(type(e))
        return bool(inner) and self.ok(getattr(e, inner))

    @staticmethod
    def name(f):
        return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")

    def wrote(self, node, target):
        if target is None or not self.ok(target):
            self.found.append((node.lineno, self.lines[node.lineno - 1].strip()))

    def visit_FunctionDef(self, n):
        self.safe.append(set())
        self.generic_visit(n)
        self.safe.pop()

    def named(self, target, value):
        names = {x.id for x in ast.walk(target) if isinstance(x, ast.Name)}
        (self.safe[-1].update if self.ok(value) else self.safe[-1].difference_update)(names)
        if isinstance(value, ast.List):
            self.lists.update(dict.fromkeys(names, value))

    def visit_Assign(self, n):
        self.generic_visit(n)
        for t in n.targets:
            if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) and len(t.elts) == len(n.value.elts):
                for a, b in zip(t.elts, n.value.elts):
                    self.named(a, b)
            elif isinstance(t, (ast.Name, ast.Tuple)):
                self.named(t, n.value)

    def visit_For(self, n):
        self.named(n.target, n.iter)
        self.generic_visit(n)

    def visit_With(self, n):
        for i in n.items:
            self.visit(i.context_expr)
            if i.optional_vars is not None:
                self.named(i.optional_vars, i.context_expr)
        for x in n.body:
            self.visit(x)

    @staticmethod
    def writing(mode):
        return not isinstance(mode, ast.Constant) or bool(set("wax+") & set(str(mode.value)))

    def visit_Call(self, n):
        f, args, kw = self.name(n.func), n.args, {k.arg: k.value for k in n.keywords}
        on = n.func.value if isinstance(n.func, ast.Attribute) else None
        of = getattr(on, "id", "")
        arg = lambda i, *names: args[i] if len(args) > i else next((kw[x] for x in names if x in kw), None)
        if f == "open" and of == "os":
            flags = {x.attr for x in ast.walk(arg(1, "flags")) if isinstance(x, ast.Attribute)} if arg(1, "flags") is not None else set()
            if "O_EXCL" not in flags and (not flags or flags & {"O_WRONLY", "O_RDWR", "O_CREAT", "O_APPEND", "O_TRUNC"}):
                self.wrote(n, arg(0, "path"))
        elif f in ("open", "ZipFile") and (on is None or of in ("io", "gzip", "zipfile", "bz2", "lzma", "codecs", "tarfile")):
            if arg(1, "mode") is not None and self.writing(arg(1, "mode")):
                self.wrote(n, arg(0, "file", "filename", "name"))
        elif f == "open" and of not in self.READERS and arg(0, "mode") is not None and self.writing(arg(0, "mode")):
            self.wrote(n, on)
        elif f in ("write_text", "write_bytes"):
            self.wrote(n, on)
        elif of == "shutil" and f in ("copy", "copy2", "copyfile", "copytree", "move"):
            self.wrote(n, arg(1, "dst"))
        elif (f == "save" and on is not None and (of in ("np", "numpy") or of not in self.modules)) or (f == "write" and of in ("sf", "soundfile")) \
                or f in ("savez", "savefig", "tofile", "imwrite", "extractall"):
            self.wrote(n, arg(0, "fp", "file", "path"))
        elif f == "urlretrieve":
            self.wrote(n, arg(1, "filename"))
        elif (of, f) in (("os", "truncate"), ("sqlite3", "connect"), ("shutil", "make_archive")):
            self.wrote(n, arg(0, "path", "database", "base_name"))
        elif f == "touch" and on is not None:
            self.wrote(n, on)
        elif (of, f) in (("os", "mkfifo"), ("os", "symlink")):   # (what is made, not written: but a name in a project all the same)
            self.wrote(n, arg(0, "path") if f == "mkfifo" else arg(1, "dst"))
        elif (of, f) == ("shutil", "unpack_archive"):
            self.wrote(n, arg(1, "extract_dir"))
        elif (of, f) in (("os", "system"), ("os", "popen")) or getattr(kw.get("shell"), "value", False):   # (what a shell is told can't be read here)
            self.wrote(n, None)
        self.program(n, args)
        self.generic_visit(n)

    def visit_List(self, n):
        self.program(n, n.elts)
        said = [getattr(e, "value", None) for e in n.elts]
        if said[:3] == ["npx", "remotion", "render"]:
            self.wrote(n, n.elts[5] if len(said) > 5 else None)
        last = n.elts[-1] if n.elts else None
        if isinstance(last, ast.Starred) and getattr(last.value, "id", "") in self.lists:
            last = self.lists[last.value.id].elts[-1]
        first, before = str(said[0] or "-") if said else "", str(said[-2] or "") if len(said) > 1 else ""
        value = before.startswith("-") and before not in self.ALONE   # (what a flag is given, such as -i <file>: read, not written)
        if self.VIDEO & {s for s in said if isinstance(s, str)} and first in ("ffmpeg", "-") + tuple(self.VIDEO) and not value and not isinstance(last, ast.Constant):
            self.wrote(n, None if isinstance(last, ast.Call) and self.name(last.func) == "check" else last)   # (checked, then written by name: too late)
        if first in ("cp", "mv", "ditto", "rsync", "install", "tee") and len(said) > 1:
            self.wrote(n, last)
        self.generic_visit(n)

    def program(self, n, args):   # what a program is told to write: -o <file>
        for a, b in zip(args, args[1:]):
            if getattr(a, "value", None) == "-o" and not isinstance(b, ast.Constant):
                self.wrote(n, b)

    def visit_BinOp(self, n):
        if isinstance(n.op, ast.Add) and getattr(n.right, "value", None) in (".tmp", ".part", ".end"):   # a name beside the file, always the same
            self.wrote(n, None)
        self.generic_visit(n)


class Guard(unittest.TestCase):
    # what writes a file in a way of its own, and why that is right
    OWN = {("paths.py", "os.symlink(real[n], p)"): "a link of Spliced's own to a program, beside the person's settings, whatever was there removed first",
           ("film.py", 'hfcli.argv(*args, "-o", to, at=d)'): "a room of its own",
           ("askperson.py", 'os.open(os.path.join(limits.folder(), "asking")'): "a lock in the person's own settings folder, never a project's, and never through a link",
           ("stems.py", "sf.write("): "sound.separate's temporary folder: it copies them in",
           ("digest.py", 'shutil.copytree(os.path.join(final, "fetched")'): "a folder it made", ("skillstore.py", "open(os.path.join(stage"): "a staging folder it made",
           ("skillstore.py", "z.open(info) as src, open(dst"): "a staging folder it made, each name checked to be in it",
           ("skillstore.py", "shutil.move("): "a staging folder it made", ("skillstore.py", "shutil.copy2(os.path.join(real"): "a staging folder it made",
           ("skillstore.py", "shutil.copytree(folder, dst"): "a folder that isn't there yet (copytree makes it, or stops)",
           ("profiles.py", "shutil.copytree(src, dest"): "a folder that isn't there yet", ("profiles.py", "shutil.copytree(os.path.join(LOCAL, slug), home)"): "a folder that isn't there yet",
           ("npmkit.py", '_npm(["install", "--package-lock-only"]'): "a room of its own", ("npmkit.py", 'shutil.copytree(os.path.join(paths.REMOTION, "src")'): "a room of its own",
           ("hfshapes.py", "shutil.copyfile(src, dst)"): "a room of its own", ("hfshapes.py", "shutil.copytree(film_dir, to"): "a room of its own",
           ("trash.py", "shutil.copytree(src, copy"): "a new name in the trash, links kept as links", ("trash.py", "shutil.copy2("): "a new name in the trash, links kept as links"}

    def test_every_file_is_written_through_the_one_writer(self):
        found, used = [], set()
        for d, _, fs in os.walk(TOOLS):
            if any(x in os.path.relpath(d, TOOLS).split(os.sep) for x in ("kit", "templates", "__pycache__", "web", "skills")):
                continue
            for f in fs:
                if f.endswith(".py") and f != "writefile.py":
                    for n, line in Writes(text(os.path.join(d, f))).found:
                        own = [k for k in self.OWN if k[0] == f and k[1] in line]
                        used.update(own)
                        if not own:
                            found.append(f"{f}:{n}: {line[:110]}")
        self.assertEqual(found, [], "write a project's file with paths.writing, adding, copy, tree, beside or room (writefile.py)")
        self.assertEqual(set(self.OWN) - used, set(), "nothing is written there any more: take it off the list")

    def test_each_way_of_writing_is_seen(self):
        for code in ('open(p, "w")', 'open(p, mode="a")', "open(p, how)", 'open(\n    p,\n    "wb")', 'io.open(p, "x")', 'Path(p).open("w")', 'p.open(mode="r+")',
                     "p.open(how)", "os.open(p, os.O_WRONLY | os.O_CREAT)", "os.open(p, flags)", "Path(p).write_text(s)", "p.write_bytes(s)", "im.save(p)",
                     'im.convert("RGB").save(p, quality=80)', "np.save(p, a)", "shutil.move(a, p)", "shutil.copy(a, p)", "shutil.copy2(a, dst=p)", "shutil.copyfile(a, p)",
                     "shutil.copytree(a, p, dirs_exist_ok=True)", 'sf.write(p, a, 44100)', "z.extractall(p)", 'zipfile.ZipFile(p, "w")', "urllib.request.urlretrieve(u, p)",
                     'subprocess.run(["ffmpeg", "-y", "-i", a, p])', 'run([exe, "-i", a, "-frames:v", "1", os.path.join(d, "a.jpg")])',
                     'rest = ["-crf", "18", p]\nrun(["ffmpeg", "-i", a, *rest])', 'tool("-f", x, "-o", p)', 'run(["hyperframes", "render", "-o", p])',
                     'run(["npx", "remotion", "render", "src/index.ts", comp, p])', 'tmp = p + ".tmp"',
                     'def f():\n    with paths.beside(p, ".jpg") as q:\n        pass\ndef g(q):\n    open(q, "w")', 'q = paths.check(p)\nq = p\nopen(q, "w")',
                     'with paths.beside(p, ".jpg") as q:\n    open(os.path.join(d, os.path.basename(q)), "w")',
                     'open(file=p, mode="w")', 'os.open(path=p, flags=os.O_WRONLY)', "os.truncate(p, 0)", "sqlite3.connect(p)", 'shutil.make_archive(p, "zip", a)',
                     "shutil.unpack_archive(a, p)", "shutil.unpack_archive(a, extract_dir=p)", 'run(["cp", a, p])', 'run(["rsync", "-a", a, p])',
                     "Path(p).touch()", "os.symlink(a, p)", "os.mkfifo(p)", 'run(["ffmpeg", "-i", a, "--", p])',
                     "os.system(s)", "run(s, shell=True)", 'run(["ffmpeg", "-y", "-i", a, paths.check(p)])'):
            self.assertTrue(Writes("import subprocess, shutil, os, numpy as np\n" + code).found, code)

    def test_what_goes_through_the_writer_or_only_reads_is_not(self):
        for code in ("open(p)", 'open(p, "rb")', 'open(p, encoding="utf-8")', "Image.open(p)", "os.open(p, os.O_RDONLY | os.O_NONBLOCK)", "os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL)",
                     "boards.save(new)", "im.save(paths.check(p))", 'with paths.writing(p) as f:\n    f.write("a")', 'run(["ffmpeg", "-i", a, "-f", "null", "-"])',
                     'with paths.beside(p, ".mp4") as tmp:\n    run(["ffmpeg", "-y", "-i", a, tmp])\n    paths.settle(tmp, p)',
                     'with paths.room(p) as d:\n    made = os.path.join(d, "a.mp4")\n    run(["hyperframes", "-o", made])',
                     'with tempfile.TemporaryDirectory() as td:\n    open(os.path.join(td, "a"), "w")', "b = io.BytesIO()\nim.save(b)"):
            self.assertEqual(Writes("import boards\n" + code).found, [], code)


if __name__ == "__main__":
    unittest.main()
