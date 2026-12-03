"""A media file the project names that isn't on this machine: what the app says about it, and a plug-in bringing it.

The app asks when a video won't play (`GET /api/media?file=<path>`): is the file here, and if not, why and what
to do. Without a plug-in the answer is that the file isn't on this machine and where it belongs. A plug-in that
knows the file (plugins.missing_media: a team's copy of a reference film, say) adds who it came from and whether
it can bring it; `POST /api/media {file}` starts that, in a thread of its own per file, and the same GET says how far
it has come until the file is here. Nothing is brought unless the app asks for that one file. Standard library only.
"""
import os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import plugins  # noqa: E402

LOCK = threading.Lock()
JOBS = {}   # path: {plugin, from, done, total, problem, started, thread}


def _default_said(path):
    return f"It belongs at {path}. Put the file there and open it again."


def status(path):
    """{file, here} and, when it isn't here: said (what to do), can_bring, size, from, and bringing {done, total}
    while it comes, or problem (a sentence) when the last try failed. None for a path that isn't a media file of the
    project (paths.media's rule)."""
    path = str(path or "").replace("\\", "/").strip("/")
    if not paths.media(path, here=False):
        return None
    if paths.media(path):
        with LOCK:
            job = JOBS.get(path)
            if job and not (job["thread"] and job["thread"].is_alive()):
                JOBS.pop(path, None)
        return {"file": path, "here": True}
    with LOCK:
        job = dict(JOBS.get(path) or {})
    out = {"file": path, "here": False}
    if job and job["thread"] and job["thread"].is_alive():
        return {**out, "said": "", "can_bring": True, "from": job["from"], "size": job["total"],
                "bringing": {"done": job["done"], "total": job["total"], "since": job["started"]}}
    known = plugins.missing_media(path)
    if known:
        out.update(said=known["said"] or _default_said(path), can_bring=known["can_bring"], size=known["size"], **{"from": known["from"]})
    else:
        out.update(said=_default_said(path), can_bring=False, size=None, **{"from": ""})
    if job.get("problem"):
        out["problem"] = job["problem"]
    return out


def start(path):
    """Bring a missing file, when a plug-in can: (status, started). Never two at once for one file."""
    now = status(path)
    if not now or now["here"] or now.get("bringing") or not now.get("can_bring"):
        return now, False
    path = now["file"]
    known = plugins.missing_media(path)
    if not known or not known["can_bring"]:
        return now, False
    job = {"plugin": known["plugin"], "from": known["from"], "done": 0, "total": known["size"], "problem": "", "started": time.time(), "thread": None}

    def progress(done, total=None):
        with LOCK:
            job["done"] = max(0, int(done or 0))
            if total:
                job["total"] = int(total)

    def run():
        try:
            plugins.bring_media(known["plugin"], path, progress)
            if not paths.media(path):
                raise ValueError("The file didn't arrive")
        except ValueError as e:
            with LOCK:
                job["problem"] = str(e).rstrip(".") + "."

    with LOCK:
        was = JOBS.get(path)
        started = not (was and was["thread"] and was["thread"].is_alive())
        if started:
            job["thread"] = threading.Thread(target=run, name=f"bring {path}", daemon=True)
            JOBS[path] = job
            job["thread"].start()
    return status(path), started
