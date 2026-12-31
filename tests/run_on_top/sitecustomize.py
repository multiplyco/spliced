"""On the PYTHONPATH of every command a test starts (support.py sees to it). TESTS_ACCOUNT=<folder> is this account's home in place of the
real one (limits.account), and what Spliced keeps in the real one (OURS) is closed: a test that reaches for it is stopped, leaves a line in
REAL, and its run fails (support.py).

With TESTS_RUN too (support.on_top): what runs the tests doesn't count as being above them, for every command a test starts and what
those start. The tests may be run by an AI, and Spliced then rightly takes them for one (person.py). An AI program the test itself puts between
(a stand-in called claude) is still found. asperson.py does the same for one script.
A file of the tests, never of the package."""
import os, runpy, sys, tempfile

REAL = os.path.join(tempfile.gettempdir(), "spliced-tests-opened-the-real-settings")


OURS = (".config/spliced", ".cache/spliced", "Library/Application Support/Spliced", "Library/Caches/Spliced")
TOUCHES = {"open", "sqlite3.connect", *(f"os.{x}" for x in ("listdir", "scandir", "mkdir", "remove", "rmdir", "rename", "link", "symlink", "truncate", "chmod", "chown", "utime",
                                                           "chflags", "lchflags", "chdir", "getxattr", "setxattr", "removexattr"))}
WHOLE = {"os.rename", "shutil.rmtree", "shutil.move"}   # (these take what is in a folder with it, so one above counts too)


def _under(fd):
    """The folder an open file number stands for, "" when that can't be told."""
    try:
        if os.path.isdir("/proc/self/fd"):
            return os.readlink(f"/proc/self/fd/{fd}")
        import fcntl
        return os.fsdecode(fcntl.fcntl(fd, 50, bytes(1024)).split(b"\0", 1)[0])   # (F_GETPATH)
    except (OSError, ImportError):
        return ""


def _names(args):
    """Every way the paths in an event can be spelled: as the disk is asked for them, and with links followed."""
    at = [d for d in (_under(x) for x in args[1:] if type(x) is int and x > 2) if d]
    for a in args:
        try:
            a = os.fsdecode(a)
        except TypeError:   # (a number, or none)
            continue
        for p in {os.path.abspath(a), *(os.path.abspath(os.path.join(d, a)) for d in at)}:
            yield p.lower()
            yield os.path.realpath(p).lower()


def watch(places, seen, stop):
    """Write down in `seen` whatever this process does to a file in these folders, and with `stop` keep it from happening. A look at whether
    something is there (stat) isn't told to Python, nor is what another program does."""
    busy, places = [], {q.lower() + os.sep for p in places for q in (os.path.abspath(p), os.path.realpath(p))}

    def hook(event, args):
        if (event not in TOUCHES and event not in WHOLE) or busy:
            return
        busy.append(1)
        try:
            hit = next((n for n in _names(args) for p in places if (n + os.sep).startswith(p) or event in WHOLE and p.startswith(n.rstrip(os.sep) + os.sep)), None)
            if hit:
                with open(seen, "a") as f:
                    f.write(f"{event} {hit}\n")
        finally:
            busy.clear()
        if hit and stop:
            raise RuntimeError("a test reached for the real settings")
    sys.addaudithook(hook)


def home():
    """The real home of whoever runs the tests, or ""."""
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_dir
    except (ImportError, KeyError):
        return ""


def keep_out():
    """What Spliced keeps for whoever runs the tests is closed to this process."""
    if home():
        watch([os.path.join(home(), x) for x in OURS], REAL, True)


def account(at):
    """This account's home is `at`, for this process. Its real one is not asked for again."""
    try:
        import pwd
    except ImportError:
        return
    from types import SimpleNamespace
    pwd.getpwuid = lambda uid: SimpleNamespace(pw_dir=at)


def on_top():
    sys.path.append(os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spliced")))
    import person
    run, listed = int(os.environ["TESTS_RUN"]), person.processes

    def seen():
        all_ = listed()
        return {**all_, run: [1, "tests", ""]} if all_ else all_   # (the test run is the top. A list that can't be read stays so)
    person.processes = seen


if os.environ.get("TESTS_ACCOUNT") and not hasattr(sys, "tests_account"):   # (once in a process: asperson.py runs this too)
    sys.tests_account = True
    keep_out()
    account(os.environ["TESTS_ACCOUNT"])
    for p in sys.path:   # (only the first one found is loaded: the Python's own, such as Homebrew's, still has its turn)
        p = os.path.join(p, "sitecustomize.py")
        if os.path.isfile(p) and os.path.basename(os.path.dirname(p)) not in ("run_on_top", "blender_locked"):
            runpy.run_path(p)
            break
if os.environ.get("TESTS_RUN") and not hasattr(sys, "tests_on_top"):
    sys.tests_on_top = True
    on_top()
