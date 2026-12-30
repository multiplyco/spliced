"""Put on a test's PYTHONPATH (support.on_top): what runs the tests doesn't count as being above them, for every command a test starts and what
those start. The tests may be run by an AI, and Spliced then rightly takes them for one (person.py). An AI program the test itself puts between
(a stand-in called claude) is still found. asperson.py does the same for one script.

TESTS_ACCOUNT=<folder> is this account's home in place of the real one (limits.account), and what is opened or listed under it is written
down in <folder>.seen. The real one's settings are never opened by a test: that stops it, and leaves a line in REAL.
A file of the tests, never of the package."""
import os, sys, tempfile

REAL = os.path.join(tempfile.gettempdir(), "spliced-tests-opened-the-real-settings")


def watch(at, seen, stop):
    busy = []

    def hook(event, args):
        if event in ("open", "os.listdir", "os.scandir") and args and not busy and (str(args[0]) + os.sep).startswith(at + os.sep):
            busy.append(1)
            try:
                with open(seen, "a") as f:
                    f.write(f"{event} {args[0]}\n")
            finally:
                busy.clear()
            if stop:
                raise RuntimeError("a test reached for the real settings")
    sys.addaudithook(hook)


def keep_out():
    """The real settings of whoever runs the tests are closed to this process."""
    try:
        import pwd
        watch(os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".config", "spliced"), REAL, True)
    except (ImportError, KeyError):
        pass


def on_top():
    sys.path.append(os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "spliced")))
    import person
    run, listed = int(os.environ["TESTS_RUN"]), person.processes

    def seen():
        all_ = listed()
        return {**all_, run: [1, "tests", ""]} if all_ else all_   # (the test run is the top. A list that can't be read stays so)
    person.processes = seen
    at = os.environ.get("TESTS_ACCOUNT")
    if at:
        import pwd
        from types import SimpleNamespace
        pwd.getpwuid = lambda uid: SimpleNamespace(pw_dir=at)
        watch(at, at + ".seen", False)


if os.environ.get("TESTS_RUN") and not hasattr(sys, "tests_on_top"):   # (once in a process: asperson.py runs this too)
    sys.tests_on_top = True
    keep_out()
    on_top()
