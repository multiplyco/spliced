"""What a plug-in replaces is kept in the trash first and swapped back from there (spliced/keep.py). Each test has its own project
and a plug-in made for it; what it runs is a process of its own, as a plug-in's command is."""
import json, os, shutil, subprocess, sys, tempfile, textwrap, unittest

import support
from test_trash import App, Base, read, write

PLUGIN = '''
import json, os, sys
import paths, trash
AT = os.path.join(paths.ROOT, "team.json")
SAYS = os.environ.get("ACME", "")
OUT = {}

def trash_place(path):
    if SAYS == "breaks": raise RuntimeError("the list of folders is gone")
    if SAYS == "yes": return "yes"
    return SAYS != "none" and (path.startswith(("shared/", ".claude/skills/", ".git/", "../", "@main/")) or path in ("spliced.json", "Spliced.json", "one.txt", "shared"))

def trash_values(name, data=None):
    now = json.load(open(AT))
    if SAYS == "unread": raise OSError("the settings can't be read")
    if data is None: return now
    if SAYS == "half": json.dump({"half": 1}, open(AT, "w"))
    if SAYS in ("half", "wont"): raise ValueError("The settings are locked.")
    if SAYS != "ignores": json.dump(data, open(AT, "w"))

if os.environ.get("AROUND"):
    def trash_restoring(entry, put):
        how = os.environ["AROUND"]
        with open(os.path.join(paths.ROOT, "around.txt"), "a") as f:
            f.write(json.dumps(entry) + "\\n")
        if how == "never": return
        if how == "asks":   # (something that takes the app's own lock, while the restore waits on this)
            import http.client
            c = http.client.HTTPConnection("127.0.0.1", int(os.environ["APP"]), timeout=3)
            c.request("POST", "/api/trash/nothing/restore", b"{}", {"Host": "localhost:" + os.environ["APP"], "Origin": "http://localhost:" + os.environ["APP"]})
            c.getresponse().read()
        if how == "refuses": raise trash.Refused("A sync is running. Try again in a minute.")
        r = put()
        with open(os.path.join(paths.ROOT, "around.txt"), "a") as f:
            f.write(json.dumps([r, trash.entry(entry["id"])]) + "\\n")
        if how == "twice": put()
        if how == "raises": raise RuntimeError("the list of conflicts couldn't be saved")
'''
START = '''
import json, os, sys
import paths, plugins, trash, keep
def tried(fn, *a, **k):
    try: return fn(*a, **k)
    except trash.Refused as e: return "Refused: " + str(e)
def back(what, by="Ada"):
    return tried(trash.put_right, what, {}, None, by=by)
def ids(): return [e["id"] for e in trash.entries()]
def files(): return sorted(os.path.relpath(os.path.join(d, f), paths.ROOT) for d, _, fs in os.walk(paths.ROOT) for f in fs if f.startswith(".spliced-"))
def text(p):
    with open(os.path.join(paths.ROOT, p)) as f: return f.read()
def put(p, s):
    os.makedirs(os.path.dirname(os.path.join(paths.ROOT, p)), exist_ok=True)
    with open(os.path.join(paths.ROOT, p), "w") as f: f.write(s)
def note(tid, change):
    p = os.path.join(trash.home(), tid, "trash.json"); n = json.load(open(p)); change(n); json.dump(n, open(p, "w"))
'''


class Plug(Base):
    def setUp(self):
        self.lib = tempfile.mkdtemp()
        write(os.path.join(self.lib, "acme_keep.py"), PLUGIN)
        write(os.path.join(self.lib, "acme_keep-0.0.0.dist-info", "METADATA"), "Metadata-Version: 2.1\nName: acme-keep\nVersion: 0.0.0\n")
        write(os.path.join(self.lib, "acme_keep-0.0.0.dist-info", "entry_points.txt"), "[spliced.plugins]\nacme = acme_keep\n")
        self.addCleanup(shutil.rmtree, self.lib, True)
        super().setUp()
        write(self.at("shared", "a.txt"), "mine")
        write(self.at("team.json"), json.dumps({"look": "mine", "rate": 1}))

    def env(self, **extra):
        return super().env(PYTHONPATH=os.pathsep.join([self.lib, support.TOOLS]), **extra)

    def run_it(self, code, **env):
        """What the code's `out` holds."""
        r = subprocess.run([sys.executable, "-c", START + textwrap.dedent(code) + "\nprint(json.dumps(out))"], capture_output=True, text=True,
                           timeout=60, cwd=self.root, env=self.env(**env))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)


class Files(Plug):
    def test_kept_replaced_and_swapped_back_and_again(self):
        os.chmod(self.at("shared", "a.txt"), 0o750)
        first, was, back, again, left = self.run_it('''
            e = trash.keep("acme", "shared/a.txt", "Notes", by="Ada")
            was = text("shared/a.txt")
            put("shared/a.txt", "theirs")
            r = back(e["id"], "Bo"); one = text("shared/a.txt"), os.stat("shared/a.txt").st_mode & 0o777
            new = trash.entry(r["replaced"])
            r2 = back(r["replaced"])
            out = [[e["id"], e["title"], e["size"], e["what"], e["by"]], was, [one, r, new["title"], new["by"], trash.entry(e["id"])], [text("shared/a.txt"), len(ids())], files()]''')
        self.assertEqual(first[1:], ["Notes", 4, "replaced file", "Ada"])
        self.assertEqual(was, "mine", "keeping leaves the file where it is")
        self.assertEqual(back[0], ["mine", 0o750])
        self.assertEqual(back[1]["said"], ["The file in its place is in the trash now."])
        self.assertEqual(back[2:], ["Notes", "Bo", None])
        self.assertEqual(again, ["theirs", 1], "undone, with the first in the trash again")
        self.assertEqual(left, [])

    def test_kept_twice_is_two_entries_each_its_own_copy(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "second")
            b = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "third")
            back(a); one = text("shared/a.txt"); back(b); out = [a != b, one, text("shared/a.txt")]''')
        self.assertEqual(out, [True, "mine", "second"])

    def test_an_empty_place_and_the_same_file_make_no_new_entry(self):
        out = self.run_it('''
            import shutil
            a = trash.keep("acme", "shared/a.txt")["id"]; same = back(a), len(ids())
            a = trash.keep("acme", "shared/a.txt")["id"]; shutil.rmtree("shared"); gone = back(a), len(ids()), text("shared/a.txt")
            out = [same, gone]''')
        for r, *rest in out:
            self.assertNotIn("replaced", r)
            self.assertEqual(rest[0], 0)
        self.assertEqual(out[1][2], "mine", "with its folder, which was gone too")

    def test_what_cant_be_kept_changes_nothing_and_says_its_size(self):
        out = self.run_it('''
            import errno
            pour = keep._pour
            keep.MOST, keep._pour = 3, None
            big = tried(trash.keep, "acme", "shared/a.txt")
            keep.MOST, keep._pour = 10, pour
            def full(src, o=None):
                pour(src, o); raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            keep._pour = full
            disk = tried(trash.keep, "acme", "shared/a.txt"); keep._pour = pour
            gone = tried(trash.keep, "acme", "shared/none.txt")
            out = [big, disk, gone, ids(), os.listdir(trash.home()), text("shared/a.txt")]''')
        self.assertIn("shared/a.txt (1 KB) couldn't be kept in the trash, so nothing was replaced: it is bigger than", out[0])
        self.assertIn("(1 KB) couldn't be kept in the trash, so nothing was replaced: No space left", out[1])
        self.assertIn("Refused: shared/none.txt couldn't be kept", out[2])
        self.assertEqual([out[3], sorted(out[4]), out[5]], [[], [".gitignore", ".lock"], "mine"])

    def test_a_big_file_is_copied_in_pieces_up_to_500_mb(self):
        out = self.run_it('''
            import resource
            with open("shared/film.mp4", "wb") as f: f.truncate(150 * 1024 * 1024)
            was = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            e = trash.keep("acme", "shared/film.mp4")
            grew = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - was) // (1024 if sys.platform != "darwin" else 1024 * 1024)
            out = [e["size"], grew, keep.MOST]''')
        self.assertEqual((out[0], out[2]), (150 * 1024 * 1024, 500 * 1024 * 1024))
        self.assertLess(out[1], 40, "MB more than before")

    def test_a_file_that_changes_while_it_is_copied_isnt_kept(self):
        out = self.run_it('''
            import hashlib
            class Slow:   # (the file is written again while a piece of it is worked on)
                def __init__(self): self.h = hashlib.sha256()
                def update(self, piece): open("shared/a.txt", how).write(new); self.h.update(piece)
                def hexdigest(self): return self.h.hexdigest()
            keep.hashlib = type("hashlib", (), {"sha256": Slow})
            how, new = "w", "MINE"; os.utime("shared/a.txt", (1, 1)); one = tried(trash.keep, "acme", "shared/a.txt")
            how, new, keep.MOST = "a", "more", 64; out = [one, tried(trash.keep, "acme", "shared/a.txt"), ids()]''')
        self.assertIn("it changed while it was read", out[0], "the same size as before, too")
        self.assertIn("bigger than", out[1], "one that grows as fast as it is read")
        self.assertEqual(out[2], [])

    def test_only_the_plug_ins_own_places(self):
        os.makedirs(self.at(".git"), exist_ok=True)
        write(self.at("shared", "a\nb"), "x")
        write(self.at("shared", "a\\b"), "x")
        write(self.at("@main", "shared", "a.txt"), "x")
        for p in ("one.txt", "other.txt", ".git/config", ".claude/settings.json", ".claude/skills/look/SKILL.md", ".claude/skills/look/.hidden"):
            write(self.at(*p.split("/")), "x")
        paths = ["one.txt", ".claude/skills/look/SKILL.md", "other.txt", "spliced.json", "Spliced.json", ".git/config", ".claude/skills/look/.hidden", "../out.txt", "shared/../one.txt",
                 "shared//a.txt", "/etc/hosts", "shared", "shared/a.txt/b", "@main/shared/a.txt", "shared/a\nb", "shared/a\\b", "", None, 5]
        out = self.run_it(f"out = [tried(trash.keep, 'acme', p) for p in json.loads({json.dumps(json.dumps(paths))})]")
        self.assertEqual([p for p, r in zip(paths, out) if isinstance(r, dict)], paths[:2])
        for says, words in (("none", "isn't one of the places"), ("yes", "isn't one of the places"), ("breaks", "the list of folders is gone")):
            self.assertIn(words, self.run_it("out = tried(trash.keep, 'acme', 'shared/a.txt')", ACME=says))
        self.assertIn("isn't here", self.run_it("out = tried(trash.keep, 'globex', 'shared/a.txt')"))

    def test_a_link_at_either_end_is_refused(self):
        out = self.run_it('''
            os.makedirs("else"); put("else/a.txt", "elsewhere"); os.symlink("else", "shared/in"); os.symlink("../else/a.txt", "shared/l.txt")
            keeps = [tried(trash.keep, "acme", p) for p in ("shared/in/a.txt", "shared/l.txt")]
            a = trash.keep("acme", "shared/a.txt")["id"]
            os.remove("shared/a.txt"); os.symlink("../else/a.txt", "shared/a.txt"); there = back(a)
            os.remove("shared/a.txt"); os.rename("shared", "was"); os.symlink("else", "shared"); above = back(a)
            os.remove("shared"); os.rename("was", "shared"); put("shared/a.txt", "theirs")
            k = os.path.join(trash.home(), a, "files", "shared", "a.txt"); os.remove(k); os.symlink(os.path.abspath("else/a.txt"), k); kept = back(a)
            out = [*keeps, there, above, kept, text("else/a.txt"), text("shared/a.txt"), ids() == [a], files()]''')
        for said in out[:4]:
            self.assertIn("link", said)
        self.assertIn("it isn't a plain file", out[4])
        self.assertEqual(out[5:], ["elsewhere", "theirs", True, []])

    def test_what_isnt_a_plain_file_is_refused_at_once(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs")
            os.mkfifo("shared/pipe"); os.mkdir("shared/folder")
            some = [tried(trash.keep, "acme", p) for p in ("shared/pipe", "shared/folder")]
            k = os.path.join(trash.home(), a, "files", "shared", "a.txt"); os.remove(k); os.mkfifo(k); some.append(back(a))
            n = os.path.join(trash.home(), a, "trash.json"); os.remove(n); os.mkfifo(n)
            out = [some, ids(), text("shared/a.txt")]''')
        self.assertTrue(all("isn't a" in s and " file" in s for s in out[0]), out[0])
        self.assertEqual(out[0][1], "Refused: shared/folder isn't a file")
        self.assertEqual(out[1:], [[], "theirs"])

    def test_an_edited_record_puts_nothing_anywhere_else(self):
        write(self.at("other.txt"), "x")
        out = self.run_it('''
            out = []
            def tryit(change):
                a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs"); note(a, change)
                d = os.path.join(trash.home(), a, "files")
                for p in ("other.txt", ".git/hook", "spliced.json"):
                    os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True); open(os.path.join(d, p), "w").write("planted")
                out.append([back(a), a in ids(), text("shared/a.txt")]); put("shared/a.txt", "mine")
            tryit(lambda n: n.update(files=["other.txt"]))
            tryit(lambda n: n.update(files=[".git/hook"]))
            tryit(lambda n: n.update(files=["spliced.json"]))
            tryit(lambda n: n.update(files=["../other.txt"]))
            tryit(lambda n: n.update(files=["shared/a.txt", "other.txt"]))
            tryit(lambda n: n.update(files=[]))
            tryit(lambda n: n["data"].update(plugin="globex"))
            tryit(lambda n: n["data"].update(plugin=["acme"]))
            tryit(lambda n: n["data"].pop("sha256"))
            tryit(lambda n: n["data"].update(sha256="0" * 64))
            tryit(lambda n: n.update(kind="film", name="a"))''')
        for r, there, now in out:
            self.assertTrue(str(r).startswith("Refused: "), r)
            self.assertEqual((there, now), (True, "theirs"))
        self.assertIn("never finished", out[8][0])
        self.assertEqual(read(self.at("other.txt")), "x")
        self.assertFalse(os.path.exists(self.at(".git", "hook")))

    def test_a_restore_that_fails_leaves_no_new_folders(self):
        out = self.run_it('''
            import shutil
            put("shared/deep/er/b.txt", "b"); a = trash.keep("acme", "shared/deep/er/b.txt")["id"]; shutil.rmtree("shared/deep")
            note(a, lambda n: n["data"].update(sha256="0" * 64)); out = [back(a), os.listdir("shared")]''')
        self.assertIn("Refused", out[0])
        self.assertEqual(out[1], ["a.txt"])

    def test_a_kept_file_that_changed_in_the_trash_stays_there(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs")
            open(os.path.join(trash.home(), a, "files", "shared", "a.txt"), "w").write("evil")
            out = [back(a), ids() == [a], text("shared/a.txt"), files()]''')
        self.assertIn("it changed in the trash", out[0])
        self.assertEqual(out[1:], [True, "theirs", []])

    def test_a_place_that_isnt_its_own_any_more_says_where_the_kept_file_is(self):
        a = self.run_it('e = trash.keep("acme", "shared/a.txt"); out = e["id"]')
        said = self.cli("trash", "restore", a, ok=False, ACME="none")
        self.assertIn("isn't one of the places", said)
        self.assertIn(f"The kept file is in .trash/{a}/files.", said)
        self.assertEqual(read(self.at(".trash", a, "files", "shared", "a.txt")), "mine")

    def test_stopped_half_way_loses_neither(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs")
            real = os.replace
            def fails(s, d):
                if d.endswith("/shared/a.txt") and "/.trash/" not in d: raise PermissionError(13, "Permission denied", d)
                return real(s, d)
            os.replace = fails; one = back(a), text("shared/a.txt"), ids() == [a], files(); os.replace = real
            done = trash.done; trash.done = lambda *x: None; back(a); half = text("shared/a.txt"), a in ids(), len(ids()); trash.done = done
            r = back(a); out = [one, half, r, text("shared/a.txt"), len(ids())]''')
        self.assertIn("nothing changed: Permission denied", out[0][0])
        self.assertEqual(out[0][1:], ["theirs", True, []])
        self.assertEqual(out[1], ["mine", True, 2])
        self.assertNotIn("replaced", out[2], "it was back already: the entry only leaves the trash")
        self.assertEqual(out[3:], ["mine", 1])

    def test_a_file_written_just_before_the_swap_is_not_lost(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs")
            real = keep._keep_file
            def then(*x):
                r = real(*x); put("shared/a.txt", "newer, longer"); return r
            keep._keep_file = then
            out = [back(a), text("shared/a.txt"), ids() == [a]]''')
        self.assertIn("changed just now", out[0])
        self.assertEqual(out[1:], ["newer, longer", True])


class OneAtATime(Plug):
    """Two processes (the app and an agent's command, say) that keep or put back at the same moment."""
    def both(self, slow, *does):
        """Each code in a process of its own, begun together, with `slow` run in each first: what it slows is slow in these tests only."""
        wait = ("\nopen(f'ready{os.getpid()}', 'w').close()\nuntil = time.time() + 20\nwhile len([x for x in os.listdir('.') if x.startswith('ready')]) < 2:\n"
                "    if time.time() > until: raise SystemExit('the other one never came')\n    time.sleep(0.01)\n")
        two = [subprocess.Popen([sys.executable, "-c", START + "import time\n" + textwrap.dedent(slow) + wait + d + "\nprint(json.dumps(out))"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=self.root, env=self.env()) for d in does]
        out = []
        for p in two:
            said, err = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0, err[-1500:])
            out.append(json.loads(said))
        return out

    def test_two_files_put_back_at_once_lose_neither(self):
        a, b = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "second")
            b = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "third"); out = [a, b]''')
        slow = '''
            real = os.replace
            def replace(s, d):   # (the moment between the last look at the place and the kept file taking it)
                if d.endswith("/shared/a.txt") and "/.trash/" not in d: time.sleep(0.4)
                return real(s, d)
            os.replace = replace'''
        said = self.both(slow, f"out = back({a!r})", f"out = back({b!r})")
        there = self.run_it('''out = [text("shared/a.txt"), [text(os.path.join(e["kept"], "files", "shared", "a.txt")) for e in trash.entries()], files()]''')
        self.assertTrue(all(isinstance(r, dict) for r in said), said)
        self.assertEqual(sorted([there[0], *there[1]]), ["mine", "second", "third"], "each of the three, once")
        self.assertEqual(there[2], [])

    def test_two_sets_of_values_put_back_at_once_lose_neither(self):
        a, b = self.run_it('''out = [trash.keep_values("acme", "team", "Team", {"look": x})["id"] for x in ("first", "second")]''')
        slow = '''
            import acme_keep
            real = acme_keep.trash_values
            def values(name, data=None):
                if data is not None: time.sleep(0.4)
                return real(name, data)
            acme_keep.trash_values = values'''
        self.both(slow, f"out = back({a!r})", f"out = back({b!r})")
        out = self.run_it('''out = [json.loads(text("team.json")), *[e["data"]["values"] for e in trash.entries()]]''')
        self.assertEqual(sorted(x["look"] for x in out), ["first", "mine", "second"])

    def test_one_that_waits_too_long_is_refused_and_changes_nothing(self):
        out = self.run_it('''
            import functools, time, writefile
            a = trash.keep("acme", "shared/a.txt")["id"]; v = trash.keep_values("acme", "team", "Team", {"look": 1})["id"]; put("shared/a.txt", "theirs")
            limit = writefile.alone.__wrapped__.__defaults__[1]
            with writefile.alone(trash.home()):
                writefile.alone = functools.partial(writefile.alone, wait=0.2); t = time.monotonic()
                said = [tried(trash.keep, "acme", "shared/a.txt"), tried(trash.keep_values, "acme", "team", "Team", {}), back(a), back(v)]
                took = time.monotonic() - t
            out = [said, limit, took, text("shared/a.txt"), sorted(ids()) == sorted([a, v]), files(), isinstance(back(a), dict)]''')
        for said in out[0]:
            self.assertRegex(said, "Refused: .*nothing (was replaced|changed): something else is being kept or put back just now. Try again")
        self.assertLessEqual(out[1], 5)
        self.assertLess(out[2], 3)
        self.assertEqual(out[3:], ["theirs", True, [], True], "and once the other is done, it goes")

    def test_a_disk_that_cant_lock_a_file_is_refused(self):
        out = self.run_it('''
            import errno, fcntl
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs")
            def flock(*x): raise OSError(errno.ENOTSUP, os.strerror(errno.ENOTSUP))
            fcntl.flock = flock
            out = [tried(trash.keep, "acme", "shared/a.txt"), back(a), text("shared/a.txt"), ids() == [a], files()]''')
        self.assertIn("nothing was replaced: the disk .trash is on can't lock a file", out[0])
        self.assertIn("nothing changed: the disk .trash is on can't lock a file", out[1])
        self.assertEqual(out[2:], ["theirs", True, []])

    def test_the_lock_is_a_plain_file_in_the_trash_itself(self):
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs"); put("else.txt", "as it was"); lock = os.path.join(trash.home(), ".lock")
            def both(): return [tried(trash.keep, "acme", "shared/a.txt"), back(a)]
            os.remove(lock); os.symlink("../else.txt", lock); said = both()
            os.remove(lock); os.symlink("../new.txt", lock); said += both()
            os.remove(lock); os.link("else.txt", lock); said += both()
            os.remove(lock); os.mkfifo(lock); said += both()
            os.remove(lock); os.rename(".trash", "away"); os.symlink("away", ".trash"); said += both()
            out = [said, text("else.txt"), os.path.exists("new.txt"), text("shared/a.txt"), os.path.lexists("away/.lock"), len([x for x in os.listdir("away") if x[0] != "."])]''')
        for said in out[0]:
            self.assertRegex(said, "^Refused: .*(is a link|isn't a plain file of its own)")
        self.assertEqual(out[1:], ["as it was", False, "theirs", False, 1])

    def test_a_lock_file_somebody_removed_isnt_the_one_that_counts(self):
        out = self.run_it('''
            import fcntl, writefile
            trash._ignored(trash.home()); lock, real, n = os.path.join(trash.home(), ".lock"), fcntl.flock, []
            def flock(fd, how):
                n.append(1)
                if len(n) == 1: os.remove(lock)
                return real(fd, how)
            fcntl.flock = flock
            with writefile.alone(trash.home()): out = [len(n), os.path.exists(lock)]''')
        self.assertEqual(out, [2, True])

    def test_a_trash_somewhere_else_that_the_person_named_may_be_a_link(self):
        self.addCleanup(shutil.rmtree, away := tempfile.mkdtemp(), True)
        os.mkdir(os.path.join(away, "real"))
        os.symlink("real", os.path.join(away, "trash"))
        out = self.run_it('''
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs"); back(a); out = text("shared/a.txt")''', SPLICED_TRASH=os.path.join(away, "trash"))
        self.assertEqual(out, "mine")


class Around(Plug):
    def go(self, how, **env):
        r = self.run_it('''
            a = trash.keep("acme", "shared/a.txt", "Notes", by="Ada")["id"]; put("shared/a.txt", "theirs")
            r = back(a); out = [r, a in ids(), text("shared/a.txt"), len(ids())]''', AROUND=how, **env)
        self.told = [json.loads(x) for x in read(self.at("around.txt")).splitlines()]
        return r

    def test_it_holds_the_whole_restore(self):
        r, there, now, n = self.go("fine")
        self.assertEqual((there, now, n), (False, "mine", 1))
        self.assertEqual({k: self.told[0][k] for k in ("kind", "name", "title", "by", "size")}, {"kind": "replaced", "name": "shared/a.txt", "title": "Notes", "by": "Ada", "size": 4})
        self.assertEqual(self.told[1], [{"replaced": r["replaced"]}, None], "the entry has left the trash when put() returns")

    def test_a_refusal_is_said_in_its_own_words(self):
        r, *rest = self.go("refuses")
        self.assertEqual(r, "Refused: A sync is running. Try again in a minute")
        self.assertEqual(rest, [True, "theirs", 1])

    def test_one_that_never_puts_it_back(self):
        r, *rest = self.go("never")
        self.assertIn("still in the trash: the plug-in 'acme' didn't put it back", r)
        self.assertEqual(rest, [True, "theirs", 1])

    def test_one_that_does_it_twice_or_fails_after(self):
        for how, words in (("twice", "Notes is back already"), ("raises", "the list of conflicts couldn't be saved")):
            r, *rest = self.go(how)
            self.assertIn(words, r["said"][-1] if isinstance(r, dict) else r)
            self.assertEqual(rest[:2], [False, "mine"])
            write(self.at("shared", "a.txt"), "mine")

    def test_put_called_later_does_nothing(self):
        out = self.run_it('''
            import acme_keep
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs"); held = []
            acme_keep.trash_restoring = lambda entry, put: held.append(put)
            back(a); out = [tried(held[0]), text("shared/a.txt"), a in ids()]''')
        self.assertEqual(out, ["Refused: the restore is over", "theirs", True])

    def test_one_restore_of_a_thing_at_a_time(self):
        out = self.run_it('''
            import acme_keep
            a = trash.keep("acme", "shared/a.txt")["id"]; put("shared/a.txt", "theirs"); inner = []
            def around(entry, put): inner.append(back(a)); put()
            acme_keep.trash_restoring = around
            back(a); out = [inner[0], text("shared/a.txt"), len(ids())]''')
        self.assertIn("being put back already", out[0])
        self.assertEqual(out[1:], ["mine", 1])


class Values(Plug):
    def go(self, **env):
        return self.run_it('''
            e = trash.keep_values("acme", "team", "Team settings", {"look": "mine"}, by="Ada"); a = e["id"]
            put("team.json", json.dumps({"look": "theirs", "rate": 2}))
            r = back(a, "Bo"); out = [e["what"], r, a in ids(), json.loads(text("team.json")), [[x["data"]["values"], x["by"]] for x in trash.entries() if x["id"] != a]]''', **env)

    def test_kept_and_swapped(self):
        what, r, there, now, others = self.go()
        self.assertEqual((what, there, now), ("replaced settings", False, {"look": "mine"}), "a key that wasn't kept is unset")
        self.assertEqual(others, [[{"look": "theirs", "rate": 2}, "Bo"]])
        self.assertEqual(r["said"], ["The settings in its place are in the trash now."])

    def test_an_empty_table_is_a_real_value(self):
        out = self.run_it('''
            a = trash.keep_values("acme", "team", "Team", {})["id"]; r = back(a)
            out = [text("team.json"), back(r["replaced"]) and text("team.json")]''')
        self.assertEqual([json.loads(x) for x in out], [{}, {"look": "mine", "rate": 1}])

    def test_values_that_cant_be_read_or_written_change_nothing(self):
        for says, words in (("unread", "couldn't be read (the settings can't be read)"), ("wont", "nothing changed: The settings are locked"), ("ignores", "left the values as they were")):
            with self.subTest(says=says):
                _, r, there, now, others = self.go(ACME=says)
                self.assertIn(words, r)
                self.assertEqual((there, now, others), (True, {"look": "theirs", "rate": 2}, []))
                self.run_it("trash.empty(); out = 1")

    def test_values_half_written_keep_both(self):
        _, r, there, now, others = self.go(ACME="half")
        self.assertIn("The settings are locked. What was there before is in the trash too", r)
        self.assertEqual((there, others), (True, [[{"look": "theirs", "rate": 2}, "Bo"]]))

    def test_only_a_table_of_plain_values_under_a_plain_name(self):
        out = self.run_it('''
            bad = [("team", x) for x in (None, [1], {"a": float("nan")}, {"a": float("inf")}, {"a": object()}, {1: 2}, {"a": "x" * 1100000})] + [(n, {}) for n in ("../x", "", "Team", None)]
            out = [[tried(trash.keep_values, "acme", n, "T", x) for n, x in bad], ids()]
            a = trash.keep_values("acme", "team", "T", {"look": 1})["id"]; note(a, lambda n: n["data"].update(values=[1])); out.append(back(a))
            note(a, lambda n: (n.update(name="../x"), n["data"].update(values={"look": 1}))); out.append(back(a))
            note(a, lambda n: (n.update(name="team"), n["data"].update(values={"look": "x" * 1100000}))); out.append(back(a)); out.append(json.loads(text("team.json"))["look"])''')
        self.assertTrue(all(str(x).startswith("Refused") for x in out[0]), out[0])
        self.assertEqual(out[1], [])
        self.assertIn("can't be read", out[2])
        self.assertIn("can't be read", out[3])
        self.assertIn("bigger than 1 MB", out[4], "the same limit on the way out")
        self.assertEqual(out[5], "mine")


class ThroughTheApp(Plug, App):
    def env(self, **extra):
        return super().env(**{"AROUND": "asks", "APP": str(getattr(self, "port", "")), **extra})

    def test_the_list_and_restore_go_through_the_plug_in(self):
        a = self.run_it('out = trash.keep("acme", "shared/a.txt", "Notes", by="Ada")["id"]; put("shared/a.txt", "theirs")')
        e = self.req("GET", "/api/trash")[1]["entries"][0]
        self.assertEqual({k: e[k] for k in ("id", "kind", "what", "title", "by", "size")}, {"id": a, "kind": "replaced", "what": "replaced file", "title": "Notes", "by": "Ada", "size": 4})
        code, r = self.req("POST", f"/api/trash/{a}/restore", {})
        self.assertEqual((code, read(self.at("shared", "a.txt"))), (200, "mine"), r)
        self.assertEqual([x["id"] for x in r["trash"]["entries"]], [r["replaced"]])
        self.assertIn(a, read(self.at("around.txt")))
        said = self.cli("trash")
        self.assertIn("replaced file", said)
        self.assertIn(", replaced 2", said)
        self.assertIn("Notes is back. The file in its place is in the trash now.", self.cli("trash", "restore", r["replaced"]))
        self.assertEqual(read(self.at("shared", "a.txt")), "theirs")


if __name__ == "__main__":
    unittest.main()
