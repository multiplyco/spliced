"""A film made as a cut: its scenes in order, each playing the chosen take of it from its in point to its out point.

A take is a rendered clip (a video file) or a frame folder (numbered pictures: what Blender writes). A scene's take
can come from anywhere: Blender, footage, a generated clip, a HyperFrames or Remotion render. The film is never
rendered again to change the cut: choosing a take, trimming, reordering or dropping a scene is an edit of cut.json,
and the app plays the new cut at once. `film render` puts the film together from the chosen takes, straight from
their frames, and renders first any Blender scene whose source changed (the queue).

videos/<slug>/cut.json, the film and its plan:
  {"title", "format": "1920x1080", "fps": 24, "profile",
   "scenes": [{"id", "title", "take": "t2", "in": 0, "out": 5.5, "refs": ["film/s03"], "note",
               "source": {"engine": "blender", "file": "assets/arcade.blend", "frames": [1, 168]},
               "prompt": "the arcade, between the street and the waiting room", "len": 7}]}
  in and out are seconds into the take (out: none for the take's end). A scene with no take is a gap: it lasts
  `len` seconds and says its prompt.

takes.json beside it (the sound's takes are under "tracks"), each scene's takes under "scenes":
  {"scenes": {"arcade": {"takes": [{"id": "t1", "n": 1, "name", "file", "kind": "frames" | "clip", "fps", "first",
     "count", "dur", "size", "at", "brief", "by": {"model", "via"}, "tokens", "seconds", "note", "source_hash",
     "spf", "proxy"}]}}}
  A frame folder's proxy is a clip of it the browser can play (takes/<scene>/<take>.mp4); the film's own render
  never uses it.

Standard library only; ffmpeg and Blender are run as programs.
"""
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

import blenderlock
import paths

ROOT = paths.ROOT
CUT = "cut.json"
TAKES = "takes.json"
IMAGE_EXT = ("png", "jpg", "jpeg", "exr", "tif", "tiff")
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}\Z")
TAKE_RE = re.compile(r"^t[1-9][0-9]{0,8}\Z")   # (add_take and render_scene number them)
GAP_LEN = 3.0
CUT_NOTE = ("The film as a cut: scenes in order, each playing its chosen take (takes.json, \"scenes\") from `in` to `out`, "
            "seconds into the take (out: null for its end). A scene with no take is a gap: `len` seconds and a `prompt` for "
            "what should go there. `source` is how a scene is made (Blender: the .blend and its frame range), which "
            "`spliced film render` renders when it changed. Change it with `spliced film cut`, `film take`, `film take-use`.")
TAKES_SCENES_NOTE = ("Each scene's takes: every render or clip of it, kept with the brief, the model and the tokens that "
                     "made it. The chosen one is cut.json's scene `take`.")


class CutError(Exception):
    """Something a person or agent asked for that can't be done, said in a sentence."""


# ---------- files ----------
def rel(p):
    return os.path.relpath(p, ROOT)


def _load(p, default=None):
    try:
        return paths.read_json(p)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    with paths.writing(p) as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _render_cache(slug, what):
    """A film's own file in the renders cache: <slug>-<what>, held inside it whatever the slug holds."""
    base = os.path.realpath(os.path.join(paths.CACHE, "renders"))
    p = os.path.realpath(os.path.join(base, f"{slug}-{what}"))
    if not p.startswith(base + os.sep) or os.sep in p[len(base) + 1:]:   # a slug is a plain name, never a path
        raise CutError(f"{slug!r} is not a film name")
    return p


def is_cut(d):
    return bool(d) and os.path.isfile(os.path.join(d, CUT))


def load(d):
    doc = _load(os.path.join(d, CUT))
    if not isinstance(doc, dict):
        raise CutError(f"{rel(os.path.join(d, CUT))} is not a JSON object")
    doc.setdefault("scenes", [])
    return doc


def save(d, doc):
    doc = {"_note": CUT_NOTE, **{k: v for k, v in doc.items() if k != "_note"}}
    _write(os.path.join(d, CUT), doc)


def takes_doc(d):
    return _load(os.path.join(d, TAKES), {}) or {}


def scene_takes(d, sid, doc=None):
    doc = doc if doc is not None else takes_doc(d)
    return ((doc.get("scenes") or {}).get(sid) or {}).get("takes") or []


def take_trouble(d, t):
    """Why a take written in takes.json (a file anyone may have changed) can't be read, or None. Where a test's frames are is asked too."""
    if not isinstance(t, dict):
        return "it isn't an object"
    if not TAKE_RE.match(str(t.get("id"))):
        return "its id isn't one of Spliced's (t1, t2)"
    number = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not number(t.get("n")):
        return "it has no number (n)"
    if not (t.get("fps") is None or number(t["fps"]) and t["fps"] > 0):
        return "its fps isn't a number"
    if not (t.get("deps") is None or isinstance(t["deps"], list) and all(isinstance(x, str) for x in t["deps"])):
        return "its deps aren't a list of files"
    if t.get("test") and not t.get("partial"):
        try:
            _take_path(d, t)
        except CutError as e:
            return str(e)
    return None


def left_out(d, sid):
    """The takes of a scene that can't be read, each in a sentence."""
    return [f"Left out: take {(t.get('id') if isinstance(t, dict) else None) or i + 1} of {sid} in {TAKES} can't be read: {why}. Correct it there, or remove it."
            for i, t in enumerate(scene_takes(d, sid)) for why in [take_trouble(d, t)] if why]


def test_take(d, sid):
    """The newest test of a Blender scene (`film render --test`) whose frames are here: (take, its folder, the numbers of its
    frames), or None. A test that was stopped doesn't count, nor one that can't be read (left_out says it)."""
    for t in reversed(scene_takes(d, sid)):
        if not take_trouble(d, t) and t.get("test") and not t.get("partial") and t.get("kind") == "frames":
            folder = _take_path(d, t)
            seq = frames_in(folder)
            nums = [k for k in range(seq["first"], seq["last"] + 1) if k not in seq["missing"]] if seq else []
            if nums:
                return t, folder, nums
    return None


def save_takes(d, doc):
    paths.to_change(os.path.join(d, TAKES))   # (one that can't be read was taken for empty: refused, never written over)
    doc["_scenes_note"] = TAKES_SCENES_NOTE
    _write(os.path.join(d, TAKES), doc)


def new(d, title="", fmt="1920x1080", fps=24, profile=""):
    if os.path.exists(os.path.join(d, CUT)):
        raise CutError(f"{rel(d)} already has a cut.json")
    os.makedirs(d, exist_ok=True)
    save(d, {"title": title or os.path.basename(d).replace("-", " ").capitalize(), "format": fmt, "fps": fps,
             **({"profile": profile} if profile else {}), "scenes": []})


# ---------- what a take is ----------
SEQ_RE = re.compile(r"^(.*?)(\d+)\.(" + "|".join(IMAGE_EXT) + r")\Z", re.I)


def frames_in(folder):
    """The numbered pictures in a folder: {prefix, digits, ext, first, last, count, missing, empty, pattern}, or None.
    The longest run of one name wins (prefix, digit count and extension), so a stray file doesn't count. A file of
    no bytes (a frame being written, or a placeholder) counts as missing."""
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    groups = {}
    for n in names:
        m = SEQ_RE.match(n)
        if m:
            groups.setdefault((m.group(1), len(m.group(2)), m.group(3)), []).append((int(m.group(2)), n))
    if not groups:
        return None
    (prefix, digits, ext), items = max(groups.items(), key=lambda kv: len(kv[1]))
    items.sort()
    nums, empty = [], []
    for k, n in items:
        try:
            (nums if os.path.getsize(os.path.join(folder, n)) > 0 else empty).append(k)
        except OSError:
            pass
    if not nums:
        return None
    have = set(nums)
    first, last = nums[0], nums[-1]
    return {"prefix": prefix, "digits": digits, "ext": ext, "first": first, "last": last, "count": len(nums),
            "missing": [k for k in range(first, last + 1) if k not in have], "empty": empty,
            "pattern": f"{prefix}%0{digits}d.{ext}"}


def frame_path(folder, seq, k):
    return os.path.join(folder, f"{seq['prefix']}{k:0{seq['digits']}d}.{seq['ext']}")


def png_size(path):
    """A PNG's width and height from its header, or None."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return None
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def png_whole(path):
    """Does this PNG end (an IEND chunk at its end)? A frame cut off when a render was stopped doesn't."""
    try:
        with open(path, "rb") as f:
            f.seek(-12, os.SEEK_END)
            return f.read(12)[4:8] == b"IEND"
    except OSError:
        return False


def ffprobe(path):
    """A clip's length, frame rate and size: {dur, fps, size}, or {} when ffprobe can't read it."""
    exe = shutil.which("ffprobe")
    if not exe:
        return {}
    try:
        r = subprocess.run([exe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,r_frame_rate:format=duration", "-of", "json", path],
                           capture_output=True, text=True, timeout=30)
        j = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    st = (j.get("streams") or [{}])[0]
    out = {}
    try:
        out["dur"] = round(float((j.get("format") or {}).get("duration")), 3)
    except (TypeError, ValueError):
        pass
    try:
        a, b = (st.get("r_frame_rate") or "0/1").split("/")
        if float(b):
            out["fps"] = round(float(a) / float(b), 3)
    except ValueError:
        pass
    if st.get("width") and st.get("height"):
        out["size"] = f"{st['width']}x{st['height']}"
    return out


def describe(path, fps=None):
    """What a file or folder is as a take: {kind, dur, fps, size, first, count}. Raises CutError when it is neither."""
    if os.path.isdir(path):
        seq = frames_in(path)
        if not seq:
            raise CutError(f"{rel(path)} has no numbered pictures (0001.png, 0002.png, ...)")
        fps = float(fps or 24)
        wh = png_size(frame_path(path, seq, seq["first"]))
        return {"kind": "frames", "fps": fps, "first": seq["first"], "count": seq["last"] - seq["first"] + 1,
                "dur": round((seq["last"] - seq["first"] + 1) / fps, 3), **({"size": f"{wh[0]}x{wh[1]}"} if wh else {})}
    if os.path.isfile(path) and path.lower().endswith(VIDEO_EXT):
        info = ffprobe(path)
        if not info.get("dur"):
            raise CutError(f"{rel(path)} can't be read as a video")
        return {"kind": "clip", **info}
    raise CutError(f"{rel(path) if path.startswith(ROOT) else path} is neither a video nor a folder of frames")


# ---------- the cut in film time ----------
def _f(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def scene_span(s, take):
    """(in, out) of a scene, seconds into its take: (0, len) for a gap."""
    if not take:
        return 0.0, max(0.1, _f(s.get("len"), GAP_LEN))
    dur = _f(take.get("dur"), 0.0)
    a = min(max(0.0, _f(s.get("in"), 0.0)), dur)
    b = _f(s.get("out"))
    b = dur if b is None else min(max(a, b), dur)
    return a, b


def timeline(d, doc=None, tdoc=None):
    """The cut in film time: [{id, n, title, start, end, in, out, take (the chosen take, or None), gap, prompt}]."""
    doc = doc or load(d)
    tdoc = tdoc if tdoc is not None else takes_doc(d)
    out, t = [], 0.0
    for i, s in enumerate(doc["scenes"]):
        takes = scene_takes(d, s["id"], tdoc)
        tk = next((x for x in takes if x["id"] == s.get("take")), None)
        a, b = scene_span(s, tk)
        out.append({"id": s["id"], "n": i + 1, "title": s.get("title") or s["id"].replace("-", " "), "start": round(t, 3),
                    "end": round(t + (b - a), 3), "in": round(a, 3), "out": round(b, 3), "take": tk, "takes": len(takes),
                    "gap": tk is None, "prompt": s.get("prompt", ""), "source": s.get("source"), "refs": s.get("refs", []),
                    "note": s.get("note", "")})
        t += b - a
    return out


def fmt_t(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def text(d, slug):
    """The cut as an agent reads it: one line a scene, with its take, its in and out, and where it sits in the film."""
    doc = load(d)
    tl = timeline(d, doc)
    total = tl[-1]["end"] if tl else 0
    lines = [f"{slug}: {doc.get('title', slug)}, {len(tl)} scene{'s' if len(tl) != 1 else ''}, {fmt_t(total)}, "
             f"{doc.get('format', '1920x1080')} at {doc.get('fps', 24)} fps ({rel(os.path.join(d, CUT))})"]
    for s in tl:
        where = f"{fmt_t(s['start'])}-{fmt_t(s['end'])}"
        if s["gap"]:
            lines.append(f"  {s['n']}. {s['id']}  {where}  GAP ({s['end'] - s['start']:g} s)" + (f": {s['prompt']}" if s["prompt"] else ""))
            continue
        tk = s["take"]
        trim = "" if s["in"] == 0 and abs(s["out"] - tk["dur"]) < 0.01 else f", {s['in']:g}-{s['out']:g} s of {tk['dur']:g}"
        lines.append(f"  {s['n']}. {s['id']}  {where}  take {tk['id']} \"{tk.get('name', tk['id'])}\" of {s['takes']}"
                     f" ({tk['kind']}{trim}) {tk['file']}")
        if s["source"]:
            lines.append(f"       made with {s['source'].get('engine', '?')}: {s['source'].get('file', '')}")
    return "\n".join(lines)


# ---------- changing the cut ----------
def _scene(doc, sid):
    s = next((x for x in doc["scenes"] if x["id"] == sid), None)
    if s is None:
        raise CutError(f"no scene {sid} in the cut: {', '.join(x['id'] for x in doc['scenes']) or 'none yet'}")
    return s


def _place(path):
    """A path someone gave (from the project, or absolute inside it) as a real one, held inside the project."""
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    real = os.path.realpath(p)
    if not (real == os.path.realpath(ROOT) or real.startswith(os.path.realpath(ROOT) + os.sep)):
        raise CutError(f"{path} is outside the project: bring it in first (a take is kept with the film)")
    return real


def _blend(file):
    """A scene's .blend as a real one, held inside the project. Asked when it is set, and again each time it is used: cut.json is a
    file, and may have been changed since."""
    if not isinstance(file, str) or not file or "\0" in file:
        raise CutError("a Blender scene in cut.json names no .blend file: set it with --blend")
    real = _place(file)
    if not real.lower().endswith(".blend") or not os.path.isfile(real):
        raise CutError(f"{file} is not a .blend file in the project")
    return real


def _in_film(d, file):
    """A path as named, when it is in the film's folder, else None. A folder the person linked in is followed; where links may not lead
    out (paths.links_held) it has to be in there really."""
    p = os.path.normpath(os.path.join(ROOT, file))
    if not p.startswith(os.path.join(os.path.abspath(d), "")):
        return None
    if paths.links_held() and not os.path.realpath(p).startswith(os.path.join(os.path.realpath(d), "")):
        return None
    return p


def _render_folder(d, file):
    """The folder a scene's frames are rendered into, held to the film's own: takes.json is a file too."""
    folder = _in_film(d, str(file).replace("\0", ""))
    if not folder:
        raise CutError(f"{file!r} is outside the film's folder, so nothing is rendered there: correct it in {TAKES}, or remove that take from it")
    return folder


def _take_path(d, t):
    """Where a take's clip or frames are, asked each time they are read: in the film's folder, or somewhere in the project."""
    file = t.get("file")
    if not isinstance(file, str) or not file or "\0" in file:
        raise CutError(f"take {t.get('id')} in {TAKES} names no file")
    p = _in_film(d, file) or _place(file)
    if os.path.isdir(p):
        try:
            paths.keep_in(p)   # (ffmpeg opens the pictures by itself: where links are held, none of them may lead out)
        except paths.LeadsOut as e:
            raise CutError(str(e))
    return p


def parse_frames(x):
    m = re.match(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*\Z", str(x or ""))
    if not m or int(m.group(2)) < int(m.group(1)):
        raise CutError(f"frames are a range like 1-168, not {x!r}")
    return [int(m.group(1)), int(m.group(2))]


def set_scene(d, sid, title=None, after=None, first=False, start=None, end=None, length=None, prompt=None,
              blend=None, frames=None, note=None, refs=None, drop=False, sound_tracks=()):
    """Add a scene to the cut, or change one: its title, place, in and out, gap length and prompt, Blender source.
    Returns what was done, in a sentence."""
    if not ID_RE.match(sid or ""):
        raise CutError(f"{sid!r} is not a scene id: lowercase letters, digits and dashes")
    if sid in sound_tracks:
        raise CutError(f"{sid} is the name of one of the film's sound tracks: give the scene another")
    doc = load(d)
    have = next((x for x in doc["scenes"] if x["id"] == sid), None)
    if drop:
        if have is None:
            raise CutError(f"no scene {sid} in the cut")
        doc["scenes"].remove(have)
        save(d, doc)
        return f"dropped {sid} from the cut (its takes are kept in takes.json)"
    s = have or {"id": sid}
    if have is None:
        if after:
            _scene(doc, after)
            i = next(i for i, x in enumerate(doc["scenes"]) if x["id"] == after) + 1
        else:
            i = 0 if first else len(doc["scenes"])
        doc["scenes"].insert(i, s)
    elif after or first:
        doc["scenes"].remove(s)
        if after:
            _scene(doc, after)
            i = next(i for i, x in enumerate(doc["scenes"]) if x["id"] == after) + 1
        else:
            i = 0
        doc["scenes"].insert(i, s)
    if title is not None:
        s["title"] = title
    if note is not None:
        s["note"] = note
    if refs is not None:
        s["refs"] = list(refs)
    if prompt is not None:
        s["prompt"] = prompt
    if length is not None:
        s["len"] = round(max(0.1, float(length)), 3)
    elif have is None and not s.get("take"):
        s.setdefault("len", GAP_LEN)
    if start is not None:
        s["in"] = round(max(0.0, float(start)), 3)
    if end is not None:
        s["out"] = None if end == "" else round(float(end), 3)
        if s["out"] is not None and s["out"] <= _f(s.get("in"), 0.0):
            raise CutError(f"{sid}: the out point ({s['out']:g} s) has to come after the in point ({_f(s.get('in'), 0.0):g} s)")
    if blend is not None:
        src = _blend(blend)
        s["source"] = {"engine": "blender", "file": rel(src), **({"frames": parse_frames(frames)} if frames else {})}
    elif frames is not None and s.get("source"):
        s["source"]["frames"] = parse_frames(frames)
    save(d, doc)
    return f"{'changed' if have else 'added'} {sid}" + ("" if have else f" (scene {doc['scenes'].index(s) + 1} of {len(doc['scenes'])})")


def add_take(d, sid, file, fps=None, name="", note="", brief="", model="", via="", tokens=None, seconds=None,
             use=False, source_hash="", spf=None, deps=None, make_proxy=True):
    """Add a clip or a frame folder to a scene as a take. The scene's first take is the one it plays; `use` makes this
    one the one it plays. Returns the take."""
    doc = load(d)
    s = _scene(doc, sid)
    real = _place(file)
    fps = fps or (doc.get("fps") if os.path.isdir(real) else None)
    info = describe(real, fps)
    tdoc = takes_doc(d)
    entry = tdoc.setdefault("scenes", {}).setdefault(sid, {"takes": []})
    if any(t["file"] == rel(real) for t in entry["takes"]) and not source_hash:
        raise CutError(f"{rel(real)} is already a take of {sid}")
    n = max([t.get("n", 0) for t in entry["takes"]], default=0) + 1
    t = {"id": f"t{n}", "n": n, "name": name or f"Take {n}", "file": rel(real), **info,
         "at": dt.datetime.now().isoformat(timespec="seconds")}
    for k, v in (("note", note), ("brief", brief), ("source_hash", source_hash)):
        if v:
            t[k] = v
    if model or via:
        t["by"] = {k: v for k, v in (("model", model), ("via", via)) if v}
    for k, v in (("tokens", tokens), ("seconds", seconds), ("spf", spf)):
        if v is not None:
            t[k] = round(float(v), 3) if k != "tokens" else int(v)
    if deps:
        t["deps"] = deps
    if t["kind"] == "frames":
        proxy_path(d, sid, t["id"])   # (refused before anything is written down)
    entry["takes"].append(t)
    save_takes(d, tdoc)
    if use or not s.get("take"):
        s["take"] = t["id"]
        s.pop("len", None)
        save(d, doc)
    if make_proxy and t["kind"] == "frames":
        proxy(d, sid, t["id"])
    return t


def use_take(d, sid, tid):
    doc = load(d)
    s = _scene(doc, sid)
    takes = scene_takes(d, sid)
    t = next((x for x in takes if x["id"] == tid), None)
    if t is None:
        raise CutError(f"{sid} has no take {tid}: {', '.join(x['id'] for x in takes) or 'none yet'}")
    s["take"] = tid
    s.pop("len", None)
    save(d, doc)
    return t


# ---------- a frame folder the browser can play ----------
def _stamp(folder):
    seq = frames_in(folder) or {}
    newest = 0.0
    try:
        newest = max((e.stat().st_mtime for e in os.scandir(folder) if e.is_file()), default=0.0)
    except OSError:
        pass
    return f"{seq.get('first')}-{seq.get('last')}-{seq.get('count')}-{int(newest)}"


def proxy_path(d, sid, tid):
    """Where that clip goes. The ids come from cut.json and takes.json, so they are looked at here, before they are part of a path."""
    if not isinstance(sid, str) or not ID_RE.match(sid):
        raise CutError(f"{sid!r} is not a scene id: lowercase letters, digits and dashes. Correct it in {CUT} and {TAKES}")
    if not isinstance(tid, str) or not TAKE_RE.match(tid):
        raise CutError(f"{tid!r} is not a take id (they are t1, t2, ...): correct it in {TAKES}, and in {CUT} where the scene plays it")
    p = os.path.join(d, "takes", sid, f"{tid}.mp4")
    if not _in_film(d, p):
        raise CutError(f"{rel(p)} is outside the film's folder, so no clip is made there: put a real folder in its place")
    return p


def proxy(d, sid, tid, force=False):
    """Make (or bring up to date) the clip a frame-folder take plays as in the app. Returns its path from the project,
    or "" when ffmpeg isn't here. A clip take plays as itself."""
    tdoc = takes_doc(d)
    t = next((x for x in scene_takes(d, sid, tdoc) if x["id"] == tid), None)
    if t is None or t["kind"] != "frames":
        return t["file"] if t else ""
    out = proxy_path(d, sid, tid)
    folder = _take_path(d, t)
    seq = frames_in(folder)
    stamp = _stamp(folder)
    if not force and t.get("proxy_stamp") == stamp and os.path.isfile(out):
        return rel(out)
    exe = shutil.which("ffmpeg")
    if not exe or not seq:
        return ""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = [exe, "-v", "error", "-y", "-framerate", f"{t.get('fps', 24):g}", "-start_number", str(seq["first"]),
           "-i", os.path.join(folder, seq["pattern"]), "-vf", "scale='min(1920,iw)':-2:flags=bicubic,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", "12", "-movflags", "+faststart"]
    with paths.beside(out, ".part.mp4") as tmp:
        r = subprocess.run([*cmd, tmp], capture_output=True, text=True)
        if r.returncode or not paths.settle(tmp, out):
            return ""
    t["proxy"], t["proxy_stamp"] = rel(out), stamp
    if seq["last"] - seq["first"] + 1 != t.get("count"):   # a folder that grew (a render under way) is as long as it is now
        t["count"] = seq["last"] - seq["first"] + 1
        t["dur"] = round(t["count"] / float(t.get("fps") or 24), 3)
    save_takes(d, tdoc)
    return rel(out)


def playable(t):
    """The file the app plays a take from: the clip itself, or a frame folder's proxy ("" until there is one)."""
    if not t:
        return ""
    return t["file"] if t["kind"] == "clip" else t.get("proxy", "")


# ---------- the check ----------
def check(d):
    """What would stop the cut from being put together, and what would look wrong: [(level, scene, sentence)]."""
    doc = load(d)
    out = []
    W, H = (int(x) for x in re.match(r"^(\d+)x(\d+)\Z", doc.get("format") or "1920x1080").groups())
    fps = float(doc.get("fps") or 24)
    tdoc = takes_doc(d)
    if not doc["scenes"]:
        out.append(("error", "", f"the cut has no scenes yet: {paths.CLI} film cut <film> <scene> --title ..."))
    seen = set()
    for s in doc["scenes"]:
        sid = s.get("id", "")
        if sid in seen:
            out.append(("error", sid, f"two scenes are called {sid}"))
        seen.add(sid)
        takes = scene_takes(d, sid, tdoc)
        tk = next((x for x in takes if x["id"] == s.get("take")), None)
        if s.get("take") and tk is None:
            out.append(("error", sid, f"plays take {s['take']}, which isn't in takes.json"))
            continue
        if tk is None:
            out.append(("error", sid, "a gap: no take yet" + (f" ({s['prompt']})" if s.get("prompt") else "")))
            continue
        try:
            path = _take_path(d, tk)
        except CutError as e:
            out.append(("error", sid, str(e)))
            continue
        if tk["kind"] == "frames":
            try:
                proxy_path(d, sid, tk["id"])
            except CutError as e:
                out.append(("warning", sid, f"the app has no clip of this take to play: {e}"))
            seq = frames_in(path)
            if not seq:
                out.append(("error", sid, f"take {tk['id']}: no frames in {tk['file']}"))
                continue
            if seq["missing"]:
                m = seq["missing"]
                out.append(("error", sid, f"take {tk['id']}: {len(m)} frame{'s' if len(m) > 1 else ''} missing in {tk['file']} "
                                          f"(first {m[0]}): a render that stopped, finish it with {paths.CLI} film render"))
            if tk.get("count") and seq["last"] - seq["first"] + 1 < tk["count"]:
                out.append(("error", sid, f"take {tk['id']}: {seq['last'] - seq['first'] + 1} of {tk['count']} frames are there"))
            last = frame_path(path, seq, seq["last"])
            if last.lower().endswith(".png") and not png_whole(last):
                out.append(("error", sid, f"take {tk['id']}: the last frame ({os.path.basename(last)}) is cut off"))
        elif not os.path.isfile(path):
            out.append(("error", sid, f"take {tk['id']}: {tk['file']} is missing"))
            continue
        a, b = scene_span(s, tk)
        o = _f(s.get("out"))
        if o is not None and o > tk["dur"] + 0.01:
            out.append(("warning", sid, f"the out point ({o:g} s) is past the end of take {tk['id']} ({tk['dur']:g} s): it ends there"))
        if b - a < 0.2:
            out.append(("warning", sid, f"plays only {b - a:.2f} s"))
        if tk.get("fps") and abs(float(tk["fps"]) - fps) > 0.01:
            out.append(("warning", sid, f"take {tk['id']} is {tk['fps']:g} fps and the film {fps:g}: frames are dropped or repeated"))
        if tk.get("size") and tk["size"] != f"{W}x{H}":
            w, h = (int(x) for x in tk["size"].split("x"))
            same = abs(w / h - W / H) < 0.01
            out.append(("warning" if not same or w < W else "info", sid,
                        f"take {tk['id']} is {tk['size']}, the film {W}x{H}: " + ("scaled" if same else "scaled and cropped to fill")))
    return out


# ---------- putting the film together ----------
def assemble(d, out_path, progress=print):
    """The film from its chosen takes in one encode: frames straight from the folders, clips from their in to out,
    each scaled to the film's size and frame rate. Raises CutError when something is missing."""
    errors = [x for x in check(d) if x[0] == "error"]
    if errors:
        raise CutError("the cut can't be put together yet:\n" + "\n".join(f"  {s}: {m}" if s else f"  {m}" for _, s, m in errors))
    exe = shutil.which("ffmpeg")
    if not exe:
        raise CutError(paths.missing("ffmpeg", "Putting the film together"))
    doc = load(d)
    W, H = (int(x) for x in re.match(r"^(\d+)x(\d+)\Z", doc.get("format") or "1920x1080").groups())
    fps = float(doc.get("fps") or 24)
    args, chains, n = [exe, "-v", "error", "-stats" if sys.stdout.isatty() else "-nostats", "-y"], [], 0
    for s in timeline(d, doc):
        tk = s["take"]
        path = _take_path(d, tk)
        if tk["kind"] == "frames":
            seq = frames_in(path)
            tf = float(tk.get("fps") or fps)
            k0 = seq["first"] + round(s["in"] * tf)
            k1 = seq["first"] + round(s["out"] * tf) - 1
            args += ["-framerate", f"{tf:g}", "-start_number", str(k0), "-i", os.path.join(path, seq["pattern"])]
            trim = f"trim=end_frame={k1 - k0 + 1},"
        else:
            args += ["-ss", f"{s['in']:.3f}", "-t", f"{s['out'] - s['in']:.3f}", "-i", path]
            trim = ""
        chains.append(f"[{n}:v]{trim}setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
                      f"crop={W}:{H},setsar=1,fps={fps:g},format=yuv420p[v{n}]")
        n += 1
    graph = ";".join(chains) + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[out]"
    args += ["-filter_complex", graph, "-map", "[out]", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    progress(f"$ (ffmpeg) putting {n} scene{'s' if n != 1 else ''} together")
    with paths.beside(out_path, ".part.mp4") as tmp:
        if subprocess.run([*args, tmp]).returncode or not paths.settle(tmp, out_path):
            why = paths.full(os.path.expanduser("~"), os.path.dirname(out_path))
            raise CutError("ffmpeg couldn't put the film together (its message is above)" + (f": {why}" if why else ""))
    return timeline(d, doc)


# ---------- Blender: the queue ----------
BLENDER_SCRIPT = os.path.join(paths.TOOLS, "blender", "render.py")


def blender():
    """Blender's program here: SPLICED_BLENDER, `blender` on the PATH, or the Mac app. None when there is none."""
    for c in (os.environ.get("SPLICED_BLENDER"), shutil.which("blender"), "/Applications/Blender.app/Contents/MacOS/Blender"):
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _file_sig(p):
    try:
        st = os.stat(p)
        return f"{st.st_size}:{int(st.st_mtime)}"
    except OSError:
        return "gone"


def source_hash(src, deps=()):
    """What a scene is rendered from, as one hash: the .blend's bytes, the size and time of each file it links (its
    caches, textures, motion) as the last render listed them, and the frame range. The same hash: nothing to render."""
    h = hashlib.sha1()
    with open(_blend(src.get("file")), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    h.update(json.dumps(src.get("frames") or []).encode())
    for p in sorted(deps or []):
        h.update(f"{p}={_file_sig(p if os.path.isabs(p) else os.path.join(ROOT, p))}".encode())
    return h.hexdigest()[:16]


def _state_file(slug):
    return _render_cache(slug, "queue.json")


def queue_state(slug):
    """The film's render queue as it was last written: {state, started, scenes: {id: {...}}, pid}, or None."""
    return _load(_state_file(slug))


def _hold_queue(slug):
    """One render of a film's Blender scenes at a time: a lock file with this process's id, taken atomically. A lock
    whose process is gone is taken over. Raises CutError while another render of the film is alive."""
    lock = _render_cache(slug, "queue.lock")
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    for _ in range(3):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                with open(lock) as f:
                    pid = int(f.read().strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if pid and pid != os.getpid():
                try:
                    os.kill(pid, 0)
                    raise CutError(f"{slug} is already rendering (process {pid}): {paths.CLI} film render-status {slug}")
                except ProcessLookupError:
                    pass
                except PermissionError:
                    raise CutError(f"{slug} is already rendering (process {pid}): {paths.CLI} film render-status {slug}")
            try:
                os.remove(lock)
            except OSError:
                pass
            continue
        with os.fdopen(fd, "w") as f:
            f.write(str(os.getpid()))
        return lock
    raise CutError(f"{slug}: couldn't start its render (another one keeps starting): {paths.CLI} film render-status {slug}")


def _let_go(lock):
    try:
        with open(lock) as f:
            mine = f.read().strip() == str(os.getpid())
        if mine:
            os.remove(lock)
    except OSError:
        pass


def _save_state(slug, st):
    os.makedirs(os.path.dirname(_state_file(slug)), exist_ok=True)
    _write(_state_file(slug), st)


def _clean_tail(folder):
    """A render that was stopped can leave its last frame cut off, or empty: take those away so it is made again."""
    seq = frames_in(folder)
    gone = []
    for n in os.listdir(folder) if os.path.isdir(folder) else []:
        p = os.path.join(folder, n)
        if SEQ_RE.match(n) and os.path.isfile(p) and (os.path.getsize(p) == 0 or (n.lower().endswith(".png") and not png_whole(p))):
            os.remove(p)
            gone.append(n)
    return gone, seq


def plan(d):
    """What the queue would do for each Blender scene: [(scene, state, take or None, hash)]. state: "unchanged" (a
    take made from this source is whole), "resume" (one was stopped partway), "render" (no take from this source)."""
    doc, tdoc = load(d), takes_doc(d)
    out = []
    for s in doc["scenes"]:
        src = s.get("source") or {}
        if src.get("engine") != "blender":
            continue
        takes = [t for t in scene_takes(d, s["id"], tdoc) if t.get("source_hash") and not t.get("test")]
        hashes = {}   # each take is compared on the files it linked when it was made
        for t in takes:
            key = json.dumps(sorted(t.get("deps") or []))
            if key not in hashes:
                hashes[key] = source_hash(src, t.get("deps"))
        mine = [t for t in takes if hashes[json.dumps(sorted(t.get("deps") or []))] == t["source_hash"]]
        hsh = mine[-1]["source_hash"] if mine else source_hash(src, (takes[-1] if takes else {}).get("deps"))
        whole = next((t for t in reversed(mine) if not t.get("partial")), None)
        if whole:
            out.append((s, "unchanged", whole, hsh))
        elif mine:
            out.append((s, "resume", mine[-1], hsh))
        else:
            out.append((s, "render", None, hsh))
    return out


def _watch(p, d, folder, sid, slug, take, state, progress):
    """Follow a render by the frames in its folder until it ends, into the queue's state. How many frames there are to be, or None.
    Whatever stops the watching ends the render too."""
    total = None
    first_count = (frames_in(folder) or {}).get("count", 0)
    marks, said = [], False
    while p.poll() is None:
        time.sleep(2)
        info = _load(os.path.join(folder, ".deps.json"), {}) or {}
        total = total or info.get("total")
        if info.get("device") and not said:
            said = True
            progress(f"{sid}: rendering on {info['device']}")
            if str(info["device"]).startswith("CPU"):
                progress(f"{sid}: Blender found no GPU, so this is slow. A render started inside an agent's sandbox gets none: "
                         f"start it from the app (Export), or with the app open ({paths.CLI} film render {slug} --background hands it over)")
        seq = frames_in(folder) or {}
        have = seq.get("count", 0)
        if not marks or marks[-1][1] != have:
            marks.append((time.time(), have))
        spf = _spf(marks, first_count)
        if state is not None:
            row = state["scenes"].setdefault(sid, {})
            row.update({"state": "rendering", "take": take["id"], "done": have, "total": total, "spf": spf,
                        "eta": round(spf * max(0, (total or have) - have)) if spf else None})
            _save_state(slug, state)
    return total


def render_scene(d, slug, s, hsh, take=None, test=False, progress=print, state=None, person=False):
    """Render one Blender scene into a take's folder (a new one, or the one a stopped render left), watching the folder
    for progress. Frames already there are kept. Returns the take. `person`: they asked for it themselves (blenderlock.py)."""
    no, locked = blenderlock.may(person), blenderlock.here()
    if no:
        raise CutError(no)
    exe = None if locked else blender()
    if not exe and not locked:
        raise CutError("this scene is made in Blender, which isn't on this machine: get it from blender.org (or set SPLICED_BLENDER to its program)")
    src = s["source"]
    sid = s["id"]
    blend = _blend(src.get("file"))
    tdoc = takes_doc(d)
    entry = tdoc.setdefault("scenes", {}).setdefault(sid, {"takes": []})
    new_one = take is None
    if new_one:
        n = max([t.get("n", 0) for t in entry["takes"]], default=0) + 1
        take = {"id": f"t{n}", "n": n, "name": ("Test frames" if test else f"Render {n}"), "kind": "frames",
                "file": rel(os.path.join(d, "takes", sid, f"t{n}")), "fps": float(load(d).get("fps") or 24),
                "source_hash": hsh, "partial": True, "at": dt.datetime.now().isoformat(timespec="seconds"),
                "by": {"via": "blender"}, **({"test": True} if test else {})}
    proxy_path(d, sid, take.get("id"))   # (the clip made of it afterwards: refused before Blender starts, and before anything is written down)
    folder = _render_folder(d, take.get("file"))
    if locked and not person and not blenderlock._in(os.path.realpath(folder), os.path.realpath(ROOT)):   # (as blenderlock.places has it, before a folder is made there)
        raise CutError(blenderlock.PLACE)
    try:
        os.makedirs(folder, exist_ok=True)
    except (FileExistsError, NotADirectoryError):
        raise CutError(f"{rel(folder)} is where {sid}'s frames go, and there is a file in the way: move it, or correct the take in {TAKES}")
    if new_one:
        entry["takes"].append(take)
        save_takes(d, tdoc)
    gone, _ = _clean_tail(folder)
    if gone:
        progress(f"{sid}: {len(gone)} frame{'s' if len(gone) > 1 else ''} cut off by the last stop, made again")
    a, b = (src.get("frames") or [None, None])[:2]
    # (Blender takes its arguments in order: no script saved in the .blend runs by itself, said before the file is opened)
    # Its working folder is the .blend's own: a file the .blend names without "//" is looked for from there
    args = ["-b", "--factory-startup", "--disable-autoexec", blend, "--python-exit-code", "1",
            "--python", BLENDER_SCRIPT, "--", "--out", folder, "--deps", os.path.join(folder, ".deps.json"), "--tools", paths.TOOLS,
            "--project", ROOT, *(["--closed"] if locked else [])]
    if a is not None:
        args += ["--first", str(a), "--last", str(b)]
    if test:
        args += ["--test"]
    started = time.time()
    progress(f"$ (blender) {sid}: {os.path.basename(blend)}" + (f", frames {a}-{b}" if a is not None else ""))
    notes = os.path.join(folder, ".deps.json")
    if (_load(notes, {}) or {}).get("refused"):
        os.remove(notes)   # (what was said last time: this time it is looked at again)
    with paths.adding(os.path.join(folder, ".render.log")) as log, (paths.room(notes) if locked else contextlib.nullcontext()) as room:
        try:
            cmd, env = blenderlock.held(["-noaudio", *args], ROOT, folder, room, person) if locked else ([exe, *args], None)
        except blenderlock.No as e:
            raise CutError(str(e))
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL if locked else None, stdout=log, stderr=subprocess.STDOUT, cwd=os.path.dirname(blend), env=env)
        total = _watch(p, d, folder, sid, slug, take, state, progress)
    info = _load(notes, {}) or {}
    refused = " ".join(str(info.get("refused") or "").split())[:600]   # (render.py's sentence: the .blend saves files somewhere else)
    seq = frames_in(folder) or {}
    tdoc = takes_doc(d)
    entry = tdoc["scenes"][sid]
    take = next(t for t in entry["takes"] if t["id"] == take["id"])
    take["deps"] = [rel(x) if x.startswith(ROOT + os.sep) else x for x in info.get("deps", []) if isinstance(x, str)]
    take["source_hash"] = source_hash(src, take["deps"])   # on the files it links, now that they are known
    if info.get("spf"):
        take["spf"] = info["spf"]
    take["seconds"] = round(float(take.get("seconds") or 0) + (time.time() - started), 1)
    if seq:
        take["first"] = seq["first"]
        take["count"] = seq["last"] - seq["first"] + 1
        take["dur"] = round(take["count"] / float(take["fps"]), 3)
        wh = png_size(frame_path(folder, seq, seq["first"]))
        if wh:
            take["size"] = f"{wh[0]}x{wh[1]}"
    ok = p.returncode == 0 and not refused and seq and (test or (not seq["missing"] and (not total or seq["count"] >= total)))
    if ok:
        take.pop("partial", None)
    save_takes(d, tdoc)
    if refused:
        raise CutError(f"{sid} wasn't rendered: {refused}")
    if not ok:
        raise CutError(f"{sid}: Blender stopped (exit {p.returncode}) with {seq.get('count', 0)} of {total or '?'} frames: "
                       f"see {rel(os.path.join(folder, '.render.log'))}. Run {paths.CLI} film render {slug} again to go on from there")
    return take


def _spf(marks, start_count):
    """Seconds a frame, measured: over the frames this run made (the last few minutes count most)."""
    if len(marks) < 2:
        return None
    t0, c0 = marks[max(0, len(marks) - 30)]
    t1, c1 = marks[-1]
    return round((t1 - t0) / (c1 - c0), 2) if c1 > c0 else None


def keep_awake():
    """On a Mac, keep it from sleeping while this process runs (caffeinate, until this process ends)."""
    if sys.platform == "darwin" and shutil.which("caffeinate") and not os.environ.get("SPLICED_NO_CAFFEINATE"):
        try:
            subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    return False


def run_queue(d, slug, only=None, test=False, progress=print, person=False):
    """Render, in the cut's order, every Blender scene whose source changed since its take (or only those named),
    each into a take of its own that the scene then plays. An unchanged scene is never rendered again; a stopped one
    goes on from its last whole frame. `person`: they asked for it themselves. With test: the first, middle and last frame of each, to time it.
    Returns [(scene id, what happened)]."""
    todo = [x for x in plan(d) if not only or x[0]["id"] in only]
    if only and not todo:
        raise CutError(f"no Blender scene called {', '.join(only)} in the cut (a scene renders from Blender once it has "
                       f"a source: {paths.CLI} film cut {slug} <scene> --blend <file.blend> --frames 1-168)")
    no = blenderlock.may(person) if any(test or what != "unchanged" for _, what, _, _ in todo) else None
    if no:
        raise CutError(no)
    lock = _hold_queue(slug)
    keep_awake()
    st = {"state": "running", "started": dt.datetime.now().isoformat(timespec="seconds"), "pid": os.getpid(), "test": test,
          "scenes": {s["id"]: {"state": "unchanged" if what == "unchanged" and not test else "queued", "take": t["id"] if t else None,
                               "total": ((s.get("source") or {}).get("frames") or [0, -1])[1] - ((s.get("source") or {}).get("frames") or [0, -1])[0] + 1 or None}
                     for s, what, t, _ in todo}}
    _save_state(slug, st)
    done = []
    try:
        for s, what, t, hsh in todo:
            sid = s["id"]
            if what == "unchanged" and not test:
                progress(f"{sid}: unchanged since take {t['id']}, not rendered again")
                done.append((sid, "unchanged"))
                continue
            if what == "resume" and not test:
                progress(f"{sid}: going on with take {t['id']} from where it stopped")
            take = render_scene(d, slug, s, hsh, take=t if what == "resume" and not test else None, test=test, progress=progress, state=st, person=person)
            row = st["scenes"][sid]
            row.update({"state": "done", "take": take["id"], "done": take.get("count"), "eta": 0, "spf": take.get("spf")})
            _save_state(slug, st)
            if test:
                doc = load(d)
                sc = _scene(doc, sid)
                n = ((sc["source"].get("frames") or [1, 1])[1] - (sc["source"].get("frames") or [1, 1])[0] + 1)
                if take.get("spf"):
                    sc["source"]["spf"] = take["spf"]
                    save(d, doc)
                progress(f"{sid}: {take.get('spf', '?')} s a frame on the test frames: about {round((take.get('spf') or 0) * n / 60)} min for {n} frames")
                progress(f"{sid}: look at them before you go on: {paths.CLI} film sheet {slug} --beat {sid}")
                done.append((sid, "tested"))
                continue
            use_take(d, sid, take["id"])
            proxy(d, sid, take["id"])
            progress(f"{sid}: take {take['id']}, {take.get('count')} frames in {round(take.get('seconds', 0) / 60, 1)} min, now in the cut")
            done.append((sid, "rendered"))
        st["state"] = "done"
    except BaseException as e:
        st["state"] = "stopped"
        st["error"] = str(e) if isinstance(e, CutError) else ("stopped" if isinstance(e, KeyboardInterrupt) else repr(e))
        raise
    finally:
        st["ended"] = dt.datetime.now().isoformat(timespec="seconds")
        _save_state(slug, st)
        _let_go(lock)
    return done


def stale_proxies(d, refused=None):
    """[(scene, take)] of the frame-folder takes whose playable clip is missing or older than their frames. A take no clip may be made of
    is left out, and why goes into `refused` (the check says it too)."""
    doc, tdoc = load(d), takes_doc(d)
    out = []
    for s in doc["scenes"]:
        for t in scene_takes(d, s["id"], tdoc):
            if t.get("kind") == "frames" and not t.get("test"):
                try:
                    clip, folder = proxy_path(d, s["id"], t.get("id")), _take_path(d, t)
                except CutError as e:
                    if refused is not None:
                        refused.append(str(e))
                    continue
                if not os.path.isfile(clip) or t.get("proxy_stamp") != _stamp(folder):
                    out.append((s["id"], t["id"]))
    return out


def _lock(slug):
    return _render_cache(slug, "proxies.pid")


def proxies_in_background(d, slug, film_py):
    """Bring the film's frame-folder clips up to date in a process of its own (one at a time per film), so the app
    can play a take whose frames are still being rendered. Returns whether one was started."""
    if not stale_proxies(d):
        return False
    lock = _lock(slug)
    try:
        with open(lock) as f:
            pid = int(f.read().strip() or 0)
        os.kill(pid, 0)
        return False   # one is at it
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    p = subprocess.Popen([sys.executable, film_py, "proxies", slug], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, cwd=ROOT)
    with paths.writing(lock) as f:
        f.write(str(p.pid))
    return True


def make_proxies(d, slug):
    refused = []
    for sid, tid in stale_proxies(d, refused):
        proxy(d, sid, tid)
    for why in refused:
        print(f"{slug}: {why}", file=sys.stderr)
    try:
        os.remove(_lock(slug))
    except OSError:
        pass
