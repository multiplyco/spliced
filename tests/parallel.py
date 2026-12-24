"""The unit tests a few classes at a time: the same tests as `python3 -m unittest discover tests`, in less time.

  python3 tests/parallel.py          # as many classes at a time as there are processors, at most 4
  python3 tests/parallel.py -j 2     # two
  python3 tests/parallel.py -v       # with every class's own output, not only a failing one's

Each test class runs in a Python of its own, started fresh, so nothing one class leaves behind in memory reaches another. A class
is never split, and the few that measure time run alone at the end (ALONE). It fails when a test fails, when one that was
expected to fail passes, when a file doesn't load, when a class takes longer than ten minutes, when a class ran fewer tests than
it holds, and when there are none or not as many as `unittest discover tests` finds. Run one class by hand, as here:
  python3 -W error -m unittest discover tests -p test_x.py -k SomeClass
"""
import argparse, concurrent.futures, glob, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LIMIT = 600   # seconds for one class
# Classes with a test that measures time: run after the others, one by one, so a busy processor isn't taken for slow code
ALONE = {"test_digest_safety.ASourceCantReachOut", "test_feedback.Feedback", "test_handcode.Code", "test_opening.MacApp", "test_stacks.FrameSequences"}


def held():
    """{"module.Class": how many tests it holds}, from the files here, the files that don't load, and how many tests `unittest discover` finds
    (more than here: some are where this doesn't look, a folder of its own say)."""
    found, broken = {}, []
    for f in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        name = os.path.basename(f)[:-3]
        try:
            todo = [unittest.defaultTestLoader.loadTestsFromName(name)]
        except Exception as e:  # noqa: BLE001 (whatever a file does wrong as it loads)
            broken.append(f"{name}: {type(e).__name__}: {e}")
            continue
        while todo:
            t = todo.pop()
            if isinstance(t, unittest.TestSuite):
                todo += list(t)
            else:
                k = f"{name}.{type(t).__name__}"
                found[k] = found.get(k, 0) + 1
    return found, broken, unittest.defaultTestLoader.discover(HERE).countTestCases()


def one(name, out):
    """In a process of its own: one class (or, with no name, the list of them), and what came of it as JSON in `out`."""
    if name:
        tests = unittest.defaultTestLoader.loadTestsFromName(name)
        holds = tests.countTestCases()
        r = unittest.TextTestRunner(verbosity=2).run(tests)
        said = {"run": r.testsRun, "failures": len(r.failures), "errors": len(r.errors), "skipped": len(r.skipped), "unexpected": len(r.unexpectedSuccesses)}
        if not r.testsRun and any(not isinstance(t, unittest.TestCase) for t, _ in r.skipped):   # (setUpClass or setUpModule skipped them all)
            said["run"] = said["skipped"] = holds
    else:
        said = held()
    with open(out, "w") as f:
        json.dump(said, f)


def start(name, logs):
    """Runs one(): (what it said, or None; its output; seconds)."""
    at, out = time.monotonic(), os.path.join(logs, (name or "list") + ".json")
    with open(os.path.join(logs, (name or "list") + ".log"), "w+", errors="replace") as log:
        p = subprocess.Popen([sys.executable, "-W", "error", os.path.abspath(__file__), "--one", name, out], stdout=log, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            p.wait(LIMIT)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            log.write(f"\n{name} took longer than {LIMIT} seconds and was ended\n")
        log.seek(0)
        text = log.read()
    try:
        with open(out) as f:
            said = json.load(f)
    except (OSError, ValueError):   # (it ended before it could say)
        said = None
    return said, text, time.monotonic() - at


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-j", type=int, default=min(4, os.cpu_count() or 2))
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    began, logs = time.monotonic(), tempfile.mkdtemp(prefix="spliced-tests-")
    total, bad, took = dict.fromkeys(("run", "failures", "errors", "skipped", "unexpected"), 0), [], {}
    try:
        listed, text, _ = start("", logs)
        if not listed:
            print(text + "\nFAILED: the tests couldn't be listed")
            return 1
        classes, broken, finds = listed
        if not classes:
            broken.append("there are no tests here")
        elif not broken and finds != sum(classes.values()):
            broken.append(f"`unittest discover` finds {finds} tests, and the files here hold {sum(classes.values())}")
        for b in broken:
            print(f"FAIL {b}")
        size = {k: os.path.getsize(os.path.join(HERE, k.split(".")[0] + ".py")) for k in classes}   # (the big files are the slow ones)
        order = sorted(classes, key=lambda k: (-size[k], k))

        def results():
            with concurrent.futures.ThreadPoolExecutor(max(1, a.j)) as pool:
                jobs = {pool.submit(start, k, logs): k for k in order if k not in ALONE}
                for job in concurrent.futures.as_completed(jobs):
                    yield jobs[job], job.result()
            for k in order:
                if k in ALONE:
                    yield k, start(k, logs)

        for k, (said, text, took[k]) in results():
            wrong = said is None or said["failures"] or said["errors"] or said["unexpected"] or said["run"] != classes[k]
            for n in total:
                total[n] += (said or {}).get(n, 0)
            if wrong:
                bad.append(k)
            if wrong or a.v:
                print(f"{'FAIL' if wrong else 'ok  '} {k} (ran {(said or {}).get('run', 0)} of {classes[k]}, {took[k]:.0f}s)\n{text}", flush=True)
    finally:
        shutil.rmtree(logs, ignore_errors=True)
    print("Slowest: " + ", ".join(f"{k} {s:.0f}s" for k, s in sorted(took.items(), key=lambda x: -x[1])[:6]))
    print(f"\nRan {total['run']} of {sum(classes.values())} tests in {time.monotonic() - began:.0f}s, {a.j} classes at a time")
    count = ", ".join(f"{n}={total[n]}" for n in ("failures", "errors", "skipped", "unexpected"))
    if bad or broken:
        print(f"FAILED ({count}): {', '.join(sorted(bad) + broken)}")
        return 1
    print(f"OK ({count})")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--one"]:
        sys.exit(one(*sys.argv[2:]))
    sys.exit(main())
