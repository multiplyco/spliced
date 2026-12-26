"""Looking at a film made from a plan before it is rendered: what is wrong with it, and a frame of each scene (`spliced plan look`, the MCP
tool film_look). film_plan.py takes the call; this starts the look and says how it is going.

`begin` holds the saved plan to film_plan.py's list again, builds its page fresh to know what would be looked at, and starts the look as a
process of its own: `film_look` answers at once, with an id. The id is taken from the page and its media, so asking again about a film that
hasn't changed gives the same look. The process holds a lock on the look's folder (.cache/looks/<id>/) for as long as it lives: a look whose
state says running and whose folder nobody holds was killed.

What HyperFrames finds is turned into codes, scenes, fields and numbers: none of its sentences, selectors or paths are passed on."""
import base64, contextlib, hashlib, json, math, os, re, shutil, signal, subprocess, sys, time

import hf
import hfcli
import paths
import planpage
import readfile

LOOKS = os.path.join(paths.CACHE, "looks")
ID = re.compile(r"[0-9a-f]{16}")
MOST_FRAMES = 12
MOST_PROBLEMS = 40
AT_ONCE = 2          # looks running in one project
KEPT = 30            # looks kept, newest first
LONGEST = 660        # seconds, for the check and the frames together
SIDE = 768           # the long side of a frame, in pixels
MOST_PICTURE = 150_000
WAIT = 20            # how long asking about a look that is running waits for it to end
CODE = re.compile(r"[a-z][a-z0-9_]{0,59}")
SEVERITY = ("error", "warning", "info")
NUMBERS = {"ratio": "ratio", "requiredRatio": "needed", "words": "words", "seconds": "seconds", "floorSeconds": "needed_seconds"}
ENDED = {"look_failed": "The look didn't work: its page couldn't be opened or checked. Try again; if it fails again, the person can run the doctor.",
         "look_timed_out": "The look took too long and was stopped. A shorter film, or fewer scenes, takes less.",
         "look_lost": "The look stopped before it was finished. Start it again.",
         "moved_on": "The film changed while the look was starting. Read it again, then look at the new version."}


def moment(start, dur):
    """When a scene is all there: near its end, before a usual exit."""
    return round(start + max(dur - 0.45, dur * 0.8), 3)


def _files(d, spec):
    """{path in the film: the real file} for the media a plan names. (plan.opened has held each to the film's own folder.)"""
    import film_plan as plan
    out = {}
    for at, k in plan._slots(spec):
        p = plan._inside(d, at[k])
        if p:
            out[at[k]] = p
    return out


def _page(d, spec, scenes, room):
    """Build the page in `room`: (the look's id, the typefaces that aren't here)."""
    files = _files(d, spec)
    made = planpage.build(d, spec, files, room)
    h = hashlib.sha256(json.dumps([hfcli.VERSION, os.path.basename(d), scenes, made["typefaces"], [(k, os.path.getsize(p), os.stat(p).st_mtime_ns) for k, p in sorted(files.items())]]).encode())
    with open(os.path.join(room, "index.html"), "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16], made["typefaces"]


def _hold(folder, only_ask=False):
    """The lock on a look's folder, or None when its process is alive. Two that only ask are never in each other's way."""
    import fcntl
    fd = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(fd, (fcntl.LOCK_SH if only_ask else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)
        return None


def _alive(folder):
    fd = _hold(folder, only_ask=True)
    if fd is not None:
        os.close(fd)
    return fd is None


def _state(lid):
    try:
        s = readfile.read_json(os.path.join(LOOKS, lid, "look.json"))
        return s if isinstance(s, dict) and s.get("state") in ("running", "done", "failed") else None
    except (OSError, ValueError):
        return None


def _write(lid, s):
    with paths.writing(os.path.join(LOOKS, lid, "look.json")) as f:
        json.dump(s, f)


def _tidy():
    """Keep the newest looks."""
    found = sorted((p for p in (os.path.join(LOOKS, n) for n in os.listdir(LOOKS) if ID.fullmatch(n)) if os.path.isdir(p) and not os.path.islink(p)), key=os.path.getmtime, reverse=True)
    for p in found[KEPT:]:
        fd = _hold(p)
        if fd is not None:
            shutil.rmtree(p, ignore_errors=True)
            os.close(fd)


def begin(slug, d, spec, version, scenes):
    """Start a look, or find the one there is: its id. Raises planpage.Cannot, or Busy."""
    try:
        import fcntl  # noqa: F401
    except ImportError:
        raise planpage.Cannot("not_ready") from None
    if not hfcli.available() or not shutil.which("ffmpeg"):
        raise planpage.Cannot("not_ready")
    planpage.environment()   # (what is wrong with the settings is said now, not by a look that fails)
    with paths.room(os.path.join(d, "index.html")) as room:
        lid, typefaces = _page(d, spec, scenes, room)
    folder = os.path.join(LOOKS, lid)
    os.makedirs(folder, exist_ok=True)
    for _ in range(40):   # (somebody asking about it holds it for a moment; its own process, for as long as it runs)
        fd = _hold(folder)
        if fd is not None or (_state(lid) or {}).get("state") == "running":
            break
        time.sleep(0.05)
    if fd is None:
        return lid
    try:
        if (_state(lid) or {}).get("state") == "done":
            return lid
        if sum(_alive(os.path.join(LOOKS, n)) for n in os.listdir(LOOKS) if ID.fullmatch(n) and n != lid) >= AT_ONCE:
            raise Busy()
        _write(lid, {"state": "running", "film": slug, "version": version, "scenes": scenes, "typefaces": typefaces, "started": time.time()})
        subprocess.Popen([sys.executable, os.path.abspath(__file__), lid], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, cwd=paths.ROOT, pass_fds=(fd,), env={**os.environ, "SPLICED_PROJECT": paths.ROOT})
    finally:
        os.close(fd)   # (the look's own process has it now)
    _tidy()
    return lid


class Busy(Exception):
    pass


def ask(lid, wait=0):
    """How a look is going: its state with everything it found, or None when there is none by that id."""
    if not isinstance(lid, str) or not ID.fullmatch(lid) or not os.path.isdir(os.path.join(LOOKS, lid)):
        return None
    until = time.monotonic() + wait
    while True:
        gone = not _alive(os.path.join(LOOKS, lid))   # (asked before its state is read: it writes how it ended, then goes)
        s = _state(lid)
        if s is None:
            return None
        if s["state"] != "running":
            break
        if gone:
            s = {**s, "state": "failed", "code": "look_lost"}
            break
        if time.monotonic() >= until:
            break
        time.sleep(0.25)
    if s["state"] == "done":
        for f in s["frames"]:
            try:
                f["jpeg"] = base64.b64encode(readfile.read_bytes(os.path.join(LOOKS, lid, f.pop("file")), MOST_PICTURE)).decode()
            except (OSError, ValueError, KeyError):
                return None
    return s


# ---------- the look itself, in its own process ----------
def _run(args, cwd, env, until):
    """A program's output, and everything it started ended with it when time is up."""
    p = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=max(1, until - time.monotonic()))
        return p.returncode, out
    finally:
        with contextlib.suppress(OSError):
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()


def problems(report, spec):
    """HyperFrames' report as [{code, severity, scene?, field?, at, ...numbers}], errors first, and how many there are."""
    import film_plan as plan
    starts = {s["id"]: (s, start) for s, start in hf.timeline(spec)}
    out = []
    for section in report.values():
        for f in (section.get("findings") or []) if isinstance(section, dict) else []:
            code, sel, at = f.get("code"), str(f.get("selector") or ""), f.get("time")
            if not isinstance(code, str) or not CODE.fullmatch(code) or code in hf.EXPECTED or f.get("severity") not in SEVERITY:
                continue
            if code == "container_overflow" and re.fullmatch(r"#scene-[a-z0-9-]+ > div:nth-of-type\(1\) > i(:nth-of-type\(\d+\))?", sel):
                continue   # (a backdrop's own shapes, larger than the frame on purpose)
            at = at if plan._finite(at) else 0
            m = re.match(r"#scene-([a-z][a-z0-9-]*)", sel)
            scene = m[1] if m and m[1] in starts else "" if sel == "[data-composition-id]" else hf._scene_at(spec, at)
            p = {"code": code, "severity": f["severity"]}
            if scene:
                p["scene"] = scene
                field = _field(starts[scene][0], f.get("text"))
                if field:
                    p["field"] = field
            p["at"] = round(at, 3)
            for k, name in NUMBERS.items():
                if plan._finite(f.get(k)):
                    p[name] = round(f[k], 2)
            if isinstance(f.get("overflow"), dict):
                p["over_px"] = {k: math.ceil(v) for k, v in f["overflow"].items() if k in ("left", "right", "top", "bottom") and plan._finite(v) and v > 0}
            out.append(p)
    out.sort(key=lambda p: (SEVERITY.index(p["severity"]), p["at"]))
    return out[:MOST_PROBLEMS], len(out)


def _field(scene, text):
    """The one field of a scene that holds these words, or None."""
    words = " ".join(str(text or "").split()).lower()
    if not words:
        return None
    said = lambda v: said(list(v.values())) if isinstance(v, dict) else " ".join(map(said, v)) if isinstance(v, list) else hf.plain(v) if isinstance(v, str) else ""
    found = [k for k, v in scene.items() if k not in ("id", "type", "src", "bg", "fg", "accent", "note") and words in " ".join(said(v).split()).lower()]
    return found[0] if len(found) == 1 else None


def _look(lid, s):
    import film
    import film_plan as plan
    until = time.monotonic() + LONGEST
    d = film.hf_dirs()[s["film"]]
    with paths.room(os.path.join(d, "index.html")) as room:
        page, shots = os.path.join(room, "film"), os.path.join(room, "shots")
        os.makedirs(page)
        spec, _, _, version = plan.opened(d, plan.limits())   # held to the list again: it may have changed since the call
        if version != s["version"] or _page(d, spec, s["scenes"], page)[0] != lid:
            return {"state": "failed", "code": "moved_on"}
        env = planpage.environment()
        _, out = _run(hfcli.argv("check", "--json", "--budget", "8m", at=page), hfcli.start(page), env, until)
        report = json.loads(out)
        if not isinstance(report, dict) or report.get("browserSkipped") or not isinstance(report.get("layout"), dict):
            raise ValueError("no report")
        found, many = problems(report, spec)
        found = [{"code": "typeface_not_here", "severity": "warning", "typeface": t} for t in s["typefaces"]] + found
        at = [(x["id"], moment(start, float(x["dur"]))) for x, start in hf.timeline(spec) if x["id"] in s["scenes"]]
        _run(hfcli.argv("snapshot", "--at", ",".join(f"{t:g}" for _, t in at), "--no-end", "--out", shots, at=page), hfcli.start(page), env, until)
        made = sorted(n for n in os.listdir(shots) if re.match(r"frame-\d+", n))
        if len(made) != len(at):
            raise ValueError("frames are missing")
        w, h = map(int, (spec.get("format") or plan.FORMATS[0]).split("x"))
        w, h = (round(x * SIDE / max(w, h) / 2) * 2 for x in (w, h))
        frames = []
        for n, ((scene, t), shot) in enumerate(zip(at, made), 1):
            for q in (4, 8, 14, 24):   # (smaller until it is small enough to send)
                small = os.path.join(room, f"{n:02}.jpg")
                _run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(shots, shot), "-vf", f"scale={w}:{h}", "-frames:v", "1", "-q:v", str(q), small], room, None, until)
                if os.path.getsize(small) <= MOST_PICTURE:
                    break
            paths.copy(small, os.path.join(LOOKS, lid, f"{n:02}.jpg"))
            frames.append({"scene": scene, "at": t, "width": w, "height": h, "file": f"{n:02}.jpg"})
        return {"state": "done", "problems": found, "more_problems": many - min(many, MOST_PROBLEMS), "frames": frames}


def main(lid):
    s = _state(lid)
    try:
        end = _look(lid, s)
    except subprocess.TimeoutExpired:
        end = {"state": "failed", "code": "look_timed_out"}
    except (Exception, SystemExit) as e:  # noqa: BLE001  (what went wrong is kept here for whoever runs this, and never in an answer)
        import film_plan as plan
        moved = isinstance(e, plan.No)   # (the plan left the list, or went, since the call)
        end = {"state": "failed", "code": "moved_on" if moved else "look_failed", "why": f"{type(e).__name__}: {e}"[:500]}
    _write(lid, {**s, **end})


if __name__ == "__main__":
    main(sys.argv[1])
