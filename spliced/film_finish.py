"""Finishing a film made from a plan: the whole of it rendered into its renders/, and how that is going as data (`spliced plan finish`, the
MCP tool film_finish). film_plan.py takes the call; this starts the render and says how it is going.

It works as look.py does, on a page built fresh in the same way (planpage.py): the id is taken from the page and its media, so asking
again for a version that hasn't changed gives the render there is, running or done, and never a second one. The render is a process of
its own that holds a lock on its folder (.cache/finishes/<id>/) for as long as it lives. One runs at a time in a project.

The video goes where `film render` puts one, with the same number, the same file beside it and the same call to the plug-ins, so the app
shows it as any other render. The file beside it names this render, so one whose process was killed just after
its video came in is still found, and whoever asks about it next has the rest done: the plug-ins hear of it, once, and the app sees when
the film is newer. What HyperFrames prints is read for how far it has come, and never passed on.

HyperFrames may outlive a process of ours that was killed. Which process it is, when that one started and in which project is written
down before it may begin; the next finish in the project ends it first, then starts clean: nobody would bring in what it makes, so there is
nothing to wait for. Only what that note proves to be ours is ended, or waited for: a copy of a project has the note, and not the process."""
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


def _came(rid, slug):
    """The video this very render made, by the file beside it: (its path, what that file says), or None."""
    import film
    d = film.hf_dirs().get(slug)
    out = _renders(d) if d else ""
    for n in sorted(os.listdir(out)) if os.path.isdir(out) else []:
        p = os.path.join(out, n[:-5] + ".mp4")
        if n.endswith(".json") and os.path.isfile(p):
            try:
                about = readfile.read_json(os.path.join(out, n))
                if about["finish"]["id"] == rid:
                    return p, about
            except (OSError, ValueError, KeyError, TypeError):
                pass
    return None


def _known(rid):
    """How a render stands once its process is gone, with its video looked for: one that was done and whose file went is failed, and one
    that was stopped after its video came in (or that couldn't write down that it did) is done."""
    import film
    s = _state(rid)
    if not s or s["state"] == "failed":
        return s
    if s["state"] == "done":
        d = film.hf_dirs().get(s["film"])
        out = _renders(d) if d else ""
        p = os.path.join(out, s["file"])
        return {**s, "bytes": os.path.getsize(p)} if d and os.path.isfile(p) else {**s, "state": "failed", "code": "render_gone"}
    came = _came(rid, s["film"])
    if came:
        with contextlib.suppress(OSError, KeyError, TypeError):
            return {**s, "state": "done", "progress": 1, "file": os.path.basename(came[0]), "bytes": os.path.getsize(came[0]), **{k: came[1]["finish"][k] for k in ("seconds", "width", "height")}}
    return {**s, "state": "failed", "code": "render_lost"}


def _project():
    """Which folder this project is, whatever it is called: renamed it is the same one, and a copy is another."""
    st = os.stat(paths.ROOT)
    return [st.st_dev, st.st_ino]


def _end_left(rid):
    """End the HyperFrames that a killed render of this project left running. False only while it can't be told whether that is what runs."""
    import film
    import importer
    import writefile
    s, p = _state(rid) or {}, os.path.join(_folder(rid), "runs.json")
    with contextlib.suppress(OSError, ValueError, KeyError):   # (its word that it renders goes with it: that number may be another's by now)
        mark = film._rendering_marker(s["film"])
        if s["state"] == "running" and int(paths.read_text(mark)) == s["pid"]:
            os.remove(mark)
    try:
        ran = readfile.read_json(p)
        pid, at = ran["pid"], ran["began"]
        ours = isinstance(pid, int) and pid > 1 and bool(at) and ran["project"] == _project()
    except FileNotFoundError:
        return True
    except (OSError, ValueError, KeyError, TypeError):
        ours = False
    if ours:
        now = importer.began(pid)
        if not now and importer.alive(pid):   # (something of this person's has that number, and the system doesn't say since when)
            return False
        until = time.monotonic() + 5
        while now == at and importer.signalled(pid, signal.SIGKILL) and time.monotonic() < until:
            time.sleep(0.05)
        room = ran.get("room")   # (and the folder it worked in, by the name `paths.room` gave it)
        if isinstance(room, str) and os.path.dirname(room) == os.path.realpath(writefile.rooms()) and os.path.basename(room).startswith(f"{s.get('pid')}-"):
            writefile._clear(room)
    os.remove(p)
    return True


class TooMany(Exception):
    pass


def _go(rid, fd):
    """The render's own process, which has the lock on its folder from here on."""
    subprocess.Popen([sys.executable, os.path.abspath(__file__), rid], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True, cwd=paths.ROOT, pass_fds=(fd,), env={**os.environ, "SPLICED_PROJECT": paths.ROOT})


def begin(slug, d, spec, version, most):
    """Start a film's render, or find the one there is of this version: its id. Raises planpage.Cannot, look.Busy, or TooMany."""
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
            if (_known(rid) or {}).get("state") == "done":
                return rid
            every = [n for n in os.listdir(FINISHES) if look.ID.fullmatch(n)]
            if any(look._alive(_folder(n)) for n in every if n != rid) or not all([_end_left(n) for n in every]) or film.rendering(slug):
                raise look.Busy()
            there = os.listdir(_renders(d)) if os.path.isdir(_renders(d)) else []
            if "versions" in most and sum(bool(re.fullmatch(re.escape(slug) + r"-v\d+\.mp4", n)) for n in there) >= most["versions"]:
                raise TooMany()
            _write(rid, {"state": "running", "film": slug, "version": version, "progress": 0, "started": time.time()})
            _go(rid, fd)
        finally:
            os.close(fd)   # (the render's own process has it now)
        _tidy()
    return rid


def _go_on(rid):
    """Have the rest done of a render that was stopped after its video came in."""
    with hf.one_writer(FINISHES):
        fd = look._hold(_folder(rid))
        if fd is not None:
            try:
                s = _state(rid)
                if s and s["state"] == "running" and _came(rid, s["film"]):
                    _go(rid, fd)
            finally:
                os.close(fd)


def ask(rid, wait=0):
    """How a render is going, or None when there is none by that id."""
    if not isinstance(rid, str) or not look.ID.fullmatch(rid) or not os.path.isdir(_folder(rid)):
        return None
    until, went_on = time.monotonic() + wait, False
    while True:
        gone = not look._alive(_folder(rid))   # (asked before its state is read: it writes how it ended, then goes)
        s = _state(rid)
        if s is None:
            return None
        if s["state"] != "running":
            break
        if gone:
            if went_on or not _came(rid, s["film"]):
                break
            went_on = True
            _go_on(rid)
            continue
        if time.monotonic() >= until:
            return s
        time.sleep(0.25)
    return _known(rid)


# ---------- the render itself, in its own process ----------
# Waits for the word to begin, then becomes the program it is given. The word never comes when who started it is gone.
GATE = "import os, sys\nif os.read(0, 1) != b'1': sys.exit(1)\nos.dup2(os.open(os.devnull, os.O_RDONLY), 0)\nos.execvp(sys.argv[1], sys.argv[1:])"


def _run(args, cwd, env, until, came, rid):
    """Run HyperFrames, telling `came` each percentage it says: how it ended, and the last it said. Everything it started ends with it."""
    import importer
    ran = os.path.join(_folder(rid), "runs.json")
    p = subprocess.Popen([sys.executable, "-I", "-c", GATE, *args], cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        with paths.writing(ran) as f:   # (with no start time where the system won't say it, as in an agent's fence on a Mac: then it is never ended by another)
            json.dump({"pid": p.pid, "began": importer.began(p.pid), "project": _project(), "room": os.path.dirname(cwd)}, f)
        os.write(p.stdin.fileno(), b"1")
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
        p.stdin.close()
        p.stdout.close()
        with contextlib.suppress(OSError):
            os.remove(ran)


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


def _after(rid, s, d, out, about):
    """What follows a video that came in: the plug-ins hear of it, and it is marked when the film is newer. Again after a stop, but for the
    plug-ins: one may have written the video again, so a call that began is never made twice."""
    import film
    import film_plan as plan
    got = tuple(about["finish"][k] for k in ("seconds", "width", "height"))
    if not s.get("told"):
        _write(rid, {**s, "told": True})
        with contextlib.suppress(Exception, SystemExit):   # (the video is made: nothing after it may undo that)
            film._rendered(out, s["film"], "hyperframes", v=about["version"], label=None, span=about["span"], sidecar=out[:-4] + ".json")
    with contextlib.suppress(Exception):   # (a plug-in may have added to it)
        got = _measured(out) or got
    with contextlib.suppress(plan.No, OSError):   # (after the plug-ins: one may write the video again)
        if plan._saved(d)[1] != s["version"]:   # (changed while it rendered: the app sees that the film is newer than this video)
            before = os.path.getmtime(os.path.join(d, "film.json")) - 2   # (it asks for more than a second between them)
            os.utime(out, (before, before))
    return {"state": "done", "progress": 1, "file": os.path.basename(out), "seconds": got[0], "width": got[1], "height": got[2]}


def _finish(rid, s):
    import film
    import film_plan as plan
    import reshape
    until, slug = time.monotonic() + LONGEST, s["film"]
    d = plan._find(slug)
    out_dir = _renders(d)
    came = _came(rid, slug)
    if came:   # (one before this was stopped after its video came in)
        return _after(rid, s, d, *came)
    with _shown(slug), paths.room(os.path.join(out_dir, "new.mp4")) as room:
        page, made = os.path.join(room, "film"), os.path.join(room, "film.mp4")
        os.makedirs(page)
        spec, _, _, version = plan.opened(d, plan.limits())   # held to the list again: it may have changed since the call
        if version != s["version"] or look._page(d, spec, ["finish", QUALITY], page)[0] != rid:
            return {"state": "failed", "code": "moved_on"}
        far = [0, 0.0]

        def far_as(pct):
            if min(pct, 99) > far[0] and time.monotonic() - far[1] >= 0.5:
                far[:] = min(pct, 99), time.monotonic()
                _write(rid, {**s, "progress": far[0] / 100})
        args = hfcli.argv("render", ".", "--quality", QUALITY, "--no-best-effort", "--refuse-outside-files", "-o", made, at=page)
        for _ in range(2):   # (most often a request that dropped, which the next run doesn't meet: `film render` tries twice too)
            ended, said = _run(args, hfcli.start(page), planpage.environment(), until, far_as, rid)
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
        starts, there = [start for _, start in times], False
        try:   # (the video last, and only with what is known of it beside it: a render that failed leaves neither)
            about = {
                "slug": slug, "version": n, "file": film.rel(out), "created": datetime.datetime.now().isoformat(timespec="seconds"),
                "engine": "hyperframes", "quality": QUALITY, "beat": None, "span": [0.0, whole], "fps": p["fps"], "git": film.git_rev(), "note": "",
                "beats": {x["id"]: [start, end] for (x, start), end in zip(times, starts[1:] + [whole])},
                "finish": {"id": rid, "seconds": got[0], "width": got[1], "height": got[2]}}
            film.write_json(beside, about)
            there = paths.settle(made, out)
        finally:
            if not there:
                with contextlib.suppress(OSError):
                    os.remove(beside)
        if not there:
            return {"state": "failed", "code": "no_room" if paths.full(room, out_dir) else "render_failed", "why": "the video couldn't be brought into the film"}
    return _after(rid, s, d, out, about)


def main(rid):
    import errno
    import writefile
    s = {**_state(rid), "pid": os.getpid()}
    _write(rid, s)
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
