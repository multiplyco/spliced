"""Finishing a film made from a plan: the whole of it rendered into its renders/, and how that is going as data (`spliced plan finish`, the
MCP tool film_finish). film_plan.py takes the call; this starts the render and says how it is going.

It works as look.py does, on a page built fresh in the same way (planpage.py): the id is taken from the page and its media, so asking
again for a version that hasn't changed gives the render there is, running or done, and never a second one. The render is a process of
its own that holds a lock on its folder (.cache/finishes/<id>/) for as long as it lives. One runs at a time in a project.

The video goes where `film render` puts one, with the same number, the same file beside it and the same call to the plug-ins, so the app
shows it as any other render. What HyperFrames prints is read for how far it has come, and never passed on."""
import contextlib, datetime, json, os, re, select, shutil, signal, subprocess, sys, time

import hf
import hfcli
import look
import paths
import planpage
import readfile

FINISHES = os.path.join(paths.CACHE, "finishes")
QUALITY = "looks"    # (what `film render` uses when nobody says)
KEPT = 100           # renders remembered, newest first
LONGEST = 2 * 3600   # seconds, with a wait for another project's render in it
WAIT = 20            # how long asking about a render that is running waits for it to end
DONE_OF = re.compile(rb'@hf-progress \{[^{}\n]{0,200}"pct":(\d{1,3})\b')
ENDED = {"render_failed": "The render didn't work. Look at the film for what is wrong, then try again; if it fails again, the person can run the doctor.",
         "render_timed_out": "The render took too long and was stopped. A shorter film takes less.",
         "render_lost": "The render stopped before it was finished. Start it again.",
         "render_gone": "The render was finished, but its file isn't there any more. Start it again.",
         "moved_on": "The film changed while the render was starting. Read it again, then finish the new version.",
         "no_room": "The disk here is full, so the render couldn't be made. It needs room before it is started again."}


def _folder(rid):
    return os.path.join(FINISHES, rid)


def _state(rid):
    try:
        s = readfile.read_json(os.path.join(_folder(rid), "finish.json"))
        return s if isinstance(s, dict) and s.get("state") in ("running", "done", "failed") else None
    except (OSError, ValueError):
        return None


def _write(rid, s):
    with paths.writing(os.path.join(_folder(rid), "finish.json")) as f:
        json.dump(s, f)


def _tidy():
    """Forget the oldest. (The videos stay: only what is known of how they were made goes.)"""
    found = sorted((_folder(n) for n in os.listdir(FINISHES) if look.ID.fullmatch(n) and os.path.isdir(_folder(n)) and not os.path.islink(_folder(n))), key=os.path.getmtime, reverse=True)
    for p in found[KEPT:]:
        fd = look._hold(p)
        if fd is not None:
            shutil.rmtree(p, ignore_errors=True)
            os.close(fd)


def _renders(d):
    return os.path.join(paths.render_home(), os.path.relpath(d, paths.ROOT), "renders")


def _video(s):
    """The finished file of a render that is done, or None when it is gone."""
    import film
    d = film.hf_dirs().get(s["film"])
    p = d and os.path.join(_renders(d), s["file"])
    return p if p and os.path.isfile(p) else None


def begin(slug, d, spec, version):
    """Start a film's render, or find the one there is of this version: its id. Raises planpage.Cannot, or look.Busy."""
    import film
    try:
        import fcntl  # noqa: F401
    except ImportError:
        raise planpage.Cannot("not_ready") from None
    if not hfcli.available() or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise planpage.Cannot("not_ready")
    planpage.environment()   # (what is wrong with the settings is said now, not by a render that fails)
    with paths.room(os.path.join(_renders(d), "new.mp4")) as room:
        rid, _ = look._page(d, spec, ["finish", QUALITY], room)
    folder = _folder(rid)
    os.makedirs(folder, exist_ok=True)
    with hf.one_writer(FINISHES):   # (two calls at the same moment: one starts it, the other finds it)
        for _ in range(40):   # (somebody asking about it holds it for a moment; its own process, for as long as it runs)
            fd = look._hold(folder)
            if fd is not None or (_state(rid) or {}).get("state") == "running":
                break
            time.sleep(0.05)
        if fd is None:
            return rid
        try:
            s = _state(rid)
            if s and s["state"] == "done" and _video(s):
                return rid
            if film.rendering(slug) or any(look._alive(_folder(n)) for n in os.listdir(FINISHES) if look.ID.fullmatch(n) and n != rid):
                raise look.Busy()
            _write(rid, {"state": "running", "film": slug, "version": version, "progress": 0, "started": time.time()})
            subprocess.Popen([sys.executable, os.path.abspath(__file__), rid], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, cwd=paths.ROOT, pass_fds=(fd,), env={**os.environ, "SPLICED_PROJECT": paths.ROOT})
        finally:
            os.close(fd)   # (the render's own process has it now)
        _tidy()
    return rid


def ask(rid, wait=0):
    """How a render is going, or None when there is none by that id."""
    if not isinstance(rid, str) or not look.ID.fullmatch(rid) or not os.path.isdir(_folder(rid)):
        return None
    until = time.monotonic() + wait
    while True:
        gone = not look._alive(_folder(rid))   # (asked before its state is read: it writes how it ended, then goes)
        s = _state(rid)
        if s is None:
            return None
        if s["state"] != "running":
            break
        if gone:
            return {**s, "state": "failed", "code": "render_lost"}
        if time.monotonic() >= until:
            return s
        time.sleep(0.25)
    if s["state"] == "done":
        p = _video(s)
        return {**s, "bytes": os.path.getsize(p)} if p else {**s, "state": "failed", "code": "render_gone"}
    return s


# ---------- the render itself, in its own process ----------
def _run(args, cwd, env, until, came):
    """Run HyperFrames, telling `came` each percentage it says: how it ended, and the last it said. Everything it started ends with it."""
    p = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        said = b""
        while True:
            left = until - time.monotonic()
            if left <= 0:
                raise subprocess.TimeoutExpired("hyperframes", LONGEST)
            if not select.select([p.stdout], [], [], min(left, 5))[0]:
                if p.poll() is not None:   # (it is gone, and something it started still holds the pipe)
                    break
                continue
            more = os.read(p.stdout.fileno(), 65536)
            if not more:
                break
            said = (said + more)[-8192:]
            pct = DONE_OF.findall(said)
            if pct:
                came(int(pct[-1]))
        return p.wait(timeout=max(1, until - time.monotonic())), said
    finally:
        with contextlib.suppress(OSError):
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        p.stdout.close()


def _measured(path):
    """(seconds, width, height) of a video, or None when it isn't one."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", path], capture_output=True, text=True, timeout=60)
    try:
        doc = json.loads(r.stdout)
        return round(float(doc["format"]["duration"]), 3), int(doc["streams"][0]["width"]), int(doc["streams"][0]["height"])
    except (ValueError, KeyError, IndexError, TypeError):
        return None


@contextlib.contextmanager
def _shown(slug):
    """While it runs, the app says that a render of this film is running (film.rendering)."""
    import film
    mark = film._rendering_marker(slug)
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with paths.writing(mark) as f:
        f.write(str(os.getpid()))
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(mark)


def _finish(rid, s):
    import film
    import film_plan as plan
    import reshape
    until, slug = time.monotonic() + LONGEST, s["film"]
    d = plan._find(slug)
    out_dir = _renders(d)
    with _shown(slug), paths.room(os.path.join(out_dir, "new.mp4")) as room:
        page, made = os.path.join(room, "film"), os.path.join(room, "film.mp4")
        os.makedirs(page)
        spec, _, _, version = plan.opened(d, plan.limits())   # held to the list again: it may have changed since the call
        if version != s["version"] or look._page(d, spec, ["finish", QUALITY], page)[0] != rid:
            return {"state": "failed", "code": "moved_on"}
        far = [0, 0.0]

        def came(pct):
            if min(pct, 99) > far[0] and time.monotonic() - far[1] >= 0.5:
                far[:] = min(pct, 99), time.monotonic()
                _write(rid, {**s, "progress": far[0] / 100})
        args = hfcli.argv("render", ".", "--quality", QUALITY, "--no-best-effort", "--refuse-outside-files", "-o", made)
        for _ in range(2):   # (most often a request that dropped, which the next run doesn't meet: `film render` tries twice too)
            ended, said = _run(args, page, planpage.environment(), until, came)
            if not ended:
                break
        times = hf.timeline(spec)
        whole = max(start + float(x["dur"]) for x, start in times)
        size = tuple(map(int, (spec.get("format") or plan.FORMATS[0]).split("x")))
        got = _measured(made) if not ended and os.path.isfile(made) else None
        if not got or got[1:] != size or got[0] < whole - 1:
            return {"state": "failed", "code": "no_room" if paths.full(room, out_dir) else "render_failed", "why": said[-1500:].decode("utf-8", "replace")}
        os.makedirs(out_dir, exist_ok=True)
        p = film.hf_film(slug)
        n = reshape.version(p, own=True)
        while os.path.lexists(os.path.join(out_dir, film._render_file(slug, n, None, None) + ".mp4")):   # (another render took it meanwhile)
            n += 1
        name = film._render_file(slug, n, None, None)
        out, beside = (os.path.join(out_dir, name + x) for x in (".mp4", ".json"))
        if not paths.settle(made, out):
            return {"state": "failed", "code": "no_room" if paths.full(room, out_dir) else "render_failed", "why": "the video couldn't be brought into the film"}
    starts = [start for _, start in times]
    film.write_json(beside, {
        "slug": slug, "version": n, "file": film.rel(out), "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "engine": "hyperframes", "quality": QUALITY, "beat": None, "span": [0.0, whole], "fps": p["fps"], "git": film.git_rev(), "note": "",
        "beats": {x["id"]: [start, end] for (x, start), end in zip(times, starts[1:] + [whole])}})
    with contextlib.suppress(plan.No):
        if plan._saved(d)[1] != version:   # (changed while it rendered: the app sees that the film is newer than this video)
            before = os.path.getmtime(os.path.join(d, "film.json")) - 2   # (it asks for more than a second between them)
            os.utime(out, (before, before))
    with contextlib.suppress(Exception, SystemExit):   # (the video is made: nothing after it may undo that)
        film._rendered(out, slug, "hyperframes", v=n, label=None, span=[0.0, whole], sidecar=beside)
    seconds, width, height = _measured(out) or got   # (a plug-in may have added to it)
    return {"state": "done", "progress": 1, "file": os.path.basename(out), "seconds": seconds, "width": width, "height": height}


def main(rid):
    import errno
    import writefile
    s = _state(rid)
    try:
        end = _finish(rid, s)
    except subprocess.TimeoutExpired:
        end = {"state": "failed", "code": "render_timed_out"}
    except (Exception, SystemExit) as e:  # noqa: BLE001  (what went wrong is kept here for whoever runs this, and never in an answer)
        import film_plan as plan
        full = isinstance(e, writefile.Full) or (isinstance(e, OSError) and e.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)))
        end = {"state": "failed", "code": "moved_on" if isinstance(e, plan.No) else "no_room" if full else "render_failed", "why": f"{type(e).__name__}: {e}"[:500]}
    _write(rid, {**s, **end})


if __name__ == "__main__":
    main(sys.argv[1])
