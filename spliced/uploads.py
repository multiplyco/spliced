# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Uploaded references: images, GIFs and short clips you like, next to the scenes broken down from films.

They live in library/uploads/ (the files, plus uploads.json with each one's title, note, tags and source) and show
in Spliced's Library view as `uploads/<id>`, so they can be favourited, noted and put on boards like any
scene. Upload by dropping files anywhere in the app, pasting an image, or "Upload" in Library.

usage:
  spliced uploads list
  spliced uploads add <file-or-image-url>... [--title "..."] [--note "..."] [--tags "a, b"]
  spliced uploads edit <id> [--title ..] [--note ..] [--tags ..]
  spliced uploads rm <id>                  # to the project's trash, once the person says yes: spliced trash restore <id> puts it back
  spliced uploads pending                  # uploads not analysed yet, with the image to look at for each
  spliced uploads set <id> '<json>'        # store an analysis (tags checked against TAXONOMY.md)

Analysis: each upload is read like a film scene (role, world, subject, camera, motion, type_treatment, pace, energy,
production from TAXONOMY.md, plus on_screen, how_it_moves, recreate, steal and a title), so it filters and briefs
like one. New uploads queue it on their own (importer.py, a headless Claude session); the palette is measured.
"""
import datetime as dt, json, os, re, secrets, shutil, subprocess, sys

import paths
import plugins
import reads
import trash
import webget

ROOT = paths.ROOT
DIR = paths.UPLOADS
INDEX = paths.UPLOADS_INDEX
IMAGE = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".svg")
VIDEO = (".mp4", ".mov", ".webm", ".m4v")
MAX = 95e6  # GitHub refuses files over 100 MB


def load(show=False):
    """uploads.json, to change it and save it again: one that can't be understood is refused (paths.to_change). show: only to
    show, so then there are none."""
    new = {"_note": "Uploaded references (uploads.py). Files sit next to this; ids are Spliced's uploads/<id>.", "items": []}
    if not show:
        return paths.to_change(INDEX, lambda d: isinstance(d.get("items"), list)) or new
    try:
        d = paths.read_json(INDEX, **paths.READ)
        if isinstance(d, dict) and isinstance(d.get("items"), list):
            return d
        paths.odd("library/uploads/uploads.json", "it isn't a list of uploads, so none of it shows")
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        paths.odd("library/uploads/uploads.json", f"it can't be read ({type(e).__name__}), so none of it shows")
    return new


def _entry(d, uid):
    return next((x for x in d["items"] if isinstance(x, dict) and paths.as_id(x.get("id")) == uid), None)


def save(d):
    os.makedirs(DIR, exist_ok=True)
    trash.notice("uploads", INDEX, saving=d)   # (uploads an edit of the list took out since: kept, to put back)
    raw = json.dumps(d, indent=1, ensure_ascii=False)
    with paths.writing(INDEX) as f:
        f.write(raw)
    trash.seen("uploads", raw.encode())


TEXTS, LISTS = ("title", "note", "source", "kind", "file", "added"), ("subject", "camera", "motion", "type_treatment", "production", "palette")


def items():
    """The uploads as the app and the commands read them. uploads.json may be anybody's (a teammate's, an AI's), so each is held
    to its shape: one whose id isn't an id is left out, and what is of the wrong kind is empty. The file stays as it is."""
    text = lambda d, ks: {k: d[k] for k in ks if isinstance(d.get(k), str)}
    num = lambda d, ks: {k: d[k] if paths.is_number(d[k]) and d[k] >= 0 else None for k in ks if k in d}
    many = lambda d, ks: {k: [v for v in d[k] if isinstance(v, str)] if isinstance(d[k], list) else [] for k in ks if k in d}
    out = []
    for x in load(show=True)["items"]:
        if not isinstance(x, dict) or not paths.is_id(paths.as_id(x.get("id")), "library/uploads/uploads.json"):
            continue
        a = x.get("analysis")
        a = {**{k: v for k, v in a.items() if k not in ONE + TEXT}, **text(a, ONE + TEXT), **({"steal": 2} if "steal" in a and a["steal"] not in (1, 2, 3) else {}), **many(a, LISTS)} if isinstance(a, dict) else None
        out.append({**x, "id": paths.as_id(x["id"]), **{k: "" for k in TEXTS}, **text(x, TEXTS), **num(x, ("width", "height", "duration")), **many(x, ("tags", "palette")), "analysis": a})
    return out


def keys():
    return {f"uploads/{x['id']}" for x in items()}


def kind_of(name):
    n = name.lower()
    return "gif" if n.endswith(".gif") else "video" if n.endswith(VIDEO) else "image" if n.endswith(IMAGE) else None


def probe(path):
    """Width, height and (for clips and GIFs) duration, with ffprobe; best effort."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                              "stream=width,height,duration,nb_read_packets,r_frame_rate:format=duration", "-of", "json", *reads.only(path, reads.FILM, reads.PICTURE), path],
                             capture_output=True, text=True, timeout=30).stdout
        j = json.loads(out or "{}")
        st = (j.get("streams") or [{}])[0]
        dur = float(st.get("duration") or (j.get("format") or {}).get("duration") or 0) or None
        return st.get("width"), st.get("height"), round(dur, 2) if dur else None
    except Exception:  # noqa: BLE001
        return None, None, None


def slug(s, n=32):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n].strip("-")


def looks_like(head):
    """What a file's first bytes say it is: "image", "gif", "video", or None. An SVG is text that begins as one."""
    if head.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")) or head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head[4:8] == b"ftyp":
        return "image" if head[8:12] in (b"avif", b"avis", b"mif1", b"msf1") else "video"
    if head.startswith(b"\x1aE\xdf\xa3") or head[4:8] in (b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot", b"uuid"):   # (WebM, and a QuickTime film of the older kind)
        return "video"
    text = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    return "image" if text.startswith(b"<") and re.search(rb"<svg[\s>]", text) else None


def _store(data, filename, title="", note="", tags=None, source="", by="person"):
    """Write an upload's file and return its entry, not yet in the index."""
    load()   # (refused before its file is written)
    kind = kind_of(filename)
    if not kind:
        raise ValueError("upload an image (png, jpg, webp, avif, svg), a GIF or a clip (mp4, mov, webm)")
    if len(data) > MAX:
        raise ValueError(f"{len(data) / 1e6:.0f} MB is too big for the repo (under 95 MB, please)")
    it_is = looks_like(data[:65536])
    if it_is != kind and {it_is, kind} != {"image", "gif"}:   # (a moving picture under a still one's name, and the other way round, is a picture all the same)
        raise ValueError(f"{os.path.basename(filename)} doesn't hold {'a clip' if kind == 'video' else 'a picture'}")
    os.makedirs(DIR, exist_ok=True)
    uid = secrets.token_hex(3)
    base = os.path.splitext(os.path.basename(filename))[0]
    ext = os.path.splitext(filename)[1].lower().replace(".jpeg", ".jpg")
    fname = f"{slug(base) or kind}-{uid}{ext}"
    path = paths.inside(DIR, fname)
    still = ext in (".svg", ".avif")   # (ffmpeg reads no SVG, and not every one of them an AVIF)
    with paths.beside(path, ext) as tmp:
        with open(tmp, "wb") as f:
            f.write(data)
        w, h, dur = probe(tmp) if ext != ".svg" else (None, None, None)
        if not w and not still and shutil.which("ffprobe"):
            raise ValueError(f"{os.path.basename(filename)} can't be opened as {'a clip' if kind == 'video' else 'a picture'}")
        if not paths.settle(tmp, path):
            raise ValueError(f"{os.path.basename(filename)} couldn't be brought into the project")
    it = {"id": uid, "file": os.path.relpath(path, ROOT), "kind": kind, "title": title.strip() or re.sub(r"[-_]+", " ", base).strip().capitalize(),
          "note": note.strip(), "tags": [t.strip() for t in (tags or []) if t.strip()], "source": source, "width": w, "height": h,
          "duration": dur if kind != "image" else None, "added": dt.datetime.now().isoformat(timespec="seconds"), "by": by}
    return it


def add_bytes(data, filename, **kw):
    it = _store(data, filename, **kw)
    d = load()
    d["items"].append(it)
    save(d)
    return it


def add_paths(files, by="person"):
    """Several files at once, with one write of the index: [(path, source)] -> (the new entries, [(path, why not)])."""
    made, left = [], []
    for path, source in files:
        try:
            with open(path, "rb") as f:
                made.append(_store(f.read(), os.path.basename(path), source=source, by=by))
        except (OSError, ValueError) as e:
            left.append((path, str(e)))
    if made:
        d = load()
        d["items"].extend(made)
        save(d)
    return made, left


def add_path(path, **kw):
    import person
    path = os.path.expanduser(path)
    if reads.renamed(path) and not person.at_keyboard():
        raise ValueError(f"{os.path.basename(path)} is a link to a file of another name and kind, so it wasn't added. Give the file itself, or ask the person to add it")
    return add_bytes(open(path, "rb").read(), os.path.basename(path), **kw)


def add_url(url, **kw):
    if not re.match(r"https?://", url, re.I):  # a web link only: never file:// or another scheme the server could be made to read
        raise ValueError("that isn't a web link (it should start with http:// or https://)")
    with webget.open(url, {"User-Agent": "Spliced/1.0"}, timeout=60) as r:
        data = r.read(int(MAX) + 1)
        ctype = (r.headers.get("Content-Type") or "").split(";")[0]
    name = os.path.basename(url.split("?")[0]) or "image"
    if not kind_of(name):
        ext = {"image/gif": ".gif", "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/avif": ".avif", "video/mp4": ".mp4", "video/webm": ".webm"}.get(ctype)
        if not ext:
            raise ValueError(f"that link isn't an image, GIF or clip ({ctype or 'unknown type'}). For a film on YouTube or Vimeo use Add reference.")
        name = (slug(name) or "upload") + ext
    return add_bytes(data, name, source=kw.pop("source", "") or url, **kw)


def update(uid, patch):
    d = load()
    it = _entry(d, uid)
    if not it:
        raise KeyError(f"no upload {uid}")
    for k, v in patch.items():
        if k in ("title", "note", "source"):
            it[k] = str(v).strip()
        elif k == "tags":
            it["tags"] = [t.strip() for t in (v if isinstance(v, list) else str(v).split(",")) if t.strip()]
        else:
            raise ValueError(f"uploads have title, note, tags and source, not {k!r}")
    save(d)
    return it


def remove(uid, by="someone"):
    """Take an upload out of the library, to the project's trash (trash.py). Its entry, with `trash`: the id to restore it by."""
    import trash
    d = load()
    it = _entry(d, uid)
    if not it:
        raise KeyError(f"no upload {uid}")
    at = d["items"].index(it)
    f = os.path.join(ROOT, str(it.get("file") or ""))
    e = trash.put("upload", uid, it.get("title") or uid, [f] if it.get("file") and os.path.lexists(f) else [], {"item": it, "at": at}, by=by)
    d["items"].remove(it)
    save(d)
    return {**it, "trash": e["id"]}


def untrash(e, state):
    """A deleted upload put back (trash.restore): its file and its place in the list. Or the uploads an edit took out of the
    list (trash.notice), whose files never moved."""
    if e["kind"] == "uploads":
        return _relist(e)
    d, it = load(), e["data"].get("item")
    if not isinstance(it, dict) or not re.fullmatch(r"\w+", str(it.get("id") or "")):
        raise trash.Refused(f"what was kept of {e['title']} can't be read")
    here = any(x["id"] == it["id"] for x in d["items"])
    if here and not (trash.carrying_on(e) or (trash.never_finished(e) and it in d["items"])):
        raise trash.Refused(f"{e['title']} is in the library already")
    trash.put_back(e)
    if here:
        return {"name": it["id"]}
    at = e["data"].get("at")
    d["items"].insert(at if isinstance(at, int) and 0 <= at <= len(d["items"]) else len(d["items"]), it)
    save(d)
    return {"name": it["id"]}


def _relist(e):
    d = load()
    have, lost = {x["id"] for x in d["items"]}, [x for x in e["data"].get("items") or [] if isinstance(x, dict) and re.fullmatch(r"\w+", str(x.get("id") or ""))]
    back = [x for x in lost if x["id"] not in have and os.path.lexists(os.path.join(ROOT, str(x.get("file") or "")))]
    if not back:
        raise trash.Refused("those uploads are in the library already" if any(x["id"] in have for x in lost) else "the files of those uploads aren't in the project any more")
    d["items"] += back
    save(d)
    missing = len([x for x in lost if x["id"] not in have]) - len(back)
    return {"said": [f"{missing} of them couldn't be: the file isn't in the project any more."] if missing else []}


# ---------- analysis: the same reading as a film scene (tags from TAXONOMY.md, on screen, how it moves, recreate) ----------
ONE = ["role", "world", "pace", "energy"]
MANY = ["subject", "camera", "motion", "type_treatment", "production"]
TEXT = ["title", "on_screen", "how_it_moves", "recreate"]
CACHE = paths.UPLOADS_CACHE


def taxonomy():
    text = open(paths.TAXONOMY).read()
    out = {}
    for m in re.finditer(r"^### `([a-z_]+)`(.*?)(?=^#{2,3} |\Z)", text, re.S | re.M):
        out[m.group(1)] = {t for t in re.findall(r"`([a-z0-9][a-z0-9-]*)`", m.group(2)) if t != m.group(1)}
    return out


def sheet(it):
    """What to look at: the image itself, or a 3x2 contact sheet of a clip's or GIF's frames (.cache/uploads/)."""
    path = os.path.join(ROOT, it["file"])
    if it["kind"] == "image":
        if path.lower().endswith((".svg", ".avif")):
            os.makedirs(CACHE, exist_ok=True)
            out = os.path.join(CACHE, f"{it['id']}.png")
            with paths.beside(out, ".png") as tmp:
                subprocess.run(["ffmpeg", "-v", "error", "-y", *reads.only(path, reads.FILM, reads.PICTURE), "-i", path, "-frames:v", "1", tmp], capture_output=True)
                paths.settle(tmp, out)
            return out if os.path.exists(out) else path
        return path
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, f"{it['id']}-sheet.jpg")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        dur = it.get("duration") or probe(path)[2] or 2
        fps = 6 / max(0.5, dur)
        with paths.beside(out, ".jpg") as tmp:
            subprocess.run(["ffmpeg", "-v", "error", "-y", *reads.only(path, reads.FILM, reads.PICTURE), "-i", path, "-vf", f"fps={fps:.4f},scale=640:-2,tile=3x2:padding=6:color=black",
                            "-frames:v", "1", "-q:v", "4", tmp], capture_output=True)
            paths.settle(tmp, out)
    return out if os.path.exists(out) else path


def palette(it, n=6):
    """The dominant colours, as hex: k-means-free, by quantising a small frame (ffmpeg's palettegen)."""
    path = os.path.join(ROOT, it["file"])
    try:
        out = subprocess.run(["ffmpeg", "-v", "error", *reads.only(path, reads.FILM, reads.PICTURE), "-i", path, "-frames:v", "1", "-vf",
                              f"scale=96:-1,palettegen=max_colors={n}:reserve_transparent=0:stats_mode=full", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, timeout=30).stdout
        cols = [out[i:i + 3] for i in range(0, len(out) - 2, 3)]
        seen = []
        for c in cols:
            hx = "#%02X%02X%02X" % tuple(c)
            if hx not in seen and hx != "#000000" or (hx == "#000000" and hx not in seen and len(seen) < n):
                seen.append(hx)
        return seen[:n]
    except Exception:  # noqa: BLE001
        return []


def set_analysis(uid, a):
    """Validate an analysis against TAXONOMY.md and store it on the upload. Raises ValueError listing bad tags."""
    tax, errs, out = taxonomy(), [], {}
    for f in ONE:
        v = a.get(f)
        if v in (None, "", "none") and f in ("role", "pace", "energy"):
            continue
        if v not in tax.get(f, set()):
            errs.append(f"{f} '{v}' is not in TAXONOMY.md ({', '.join(sorted(tax.get(f, [])))})")
        out[f] = v
    for f in MANY:
        vs = a.get(f) or []
        vs = [vs] if isinstance(vs, str) else vs
        bad = [v for v in vs if v not in tax.get(f, set())]
        if bad:
            errs.append(f"{f} {bad} not in TAXONOMY.md ({', '.join(sorted(tax.get(f, [])))})")
        out[f] = vs
    for f in TEXT:
        if a.get(f):
            out[f] = str(a[f]).strip()
    st = a.get("steal")
    out["steal"] = int(st) if str(st) in ("1", "2", "3") else 2
    if not out.get("on_screen") or not out.get("recreate"):
        errs.append("on_screen and recreate are required")
    if errs:
        raise ValueError("; ".join(errs))
    d = load()
    it = _entry(d, uid)
    if not it:
        raise KeyError(f"no upload {uid}")
    if not it.get("palette"):
        it["palette"] = palette(it)
    title = out.pop("title", "")
    if title and (not it.get("title") or re.fullmatch(r"(?i)(\d+ )?(pin|video|img|image|pasted|dropped|screenshot|upload)\b.*", it["title"])):
        it["title"] = title  # replace a file-name title (e.g. "29 pin 2746…"); keep one the person wrote
    it["analysis"] = out
    it["analysed"] = dt.datetime.now().isoformat(timespec="seconds")
    save(d)
    return it


def clear_analysis(uid):
    d = load()
    it = _entry(d, uid)
    if not it:
        raise KeyError(f"no upload {uid}")
    it.pop("analysis", None); it.pop("analysed", None)
    save(d)


def pending():
    return [x for x in items() if not x.get("analysis")]


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    if a[0] == "list":
        for x in items():
            print(f"uploads/{x['id']}  {x['kind']:<5} {x['title'][:50]:<50} {x['file']}")
    elif a[0] == "add":
        srcs = [x for i, x in enumerate(a[1:], 1) if not x.startswith("--") and not a[i - 1].startswith("--")]
        kw = {"title": opt("--title") or "", "note": opt("--note") or "", "tags": (opt("--tags") or "").split(","), "by": "claude"}
        for s in srcs:
            try:
                it = add_url(s, **kw) if re.match(r"https?://", s) else add_path(s, **kw)
            except (OSError, ValueError) as e:
                sys.exit(f"not added: {e}")
            print(f"uploads/{it['id']}  {it['file']}")
    elif a[0] == "edit":
        print(update(a[1], {k: opt(f"--{k}") for k in ("title", "note", "tags") if opt(f"--{k}") is not None}))
    elif a[0] == "pending":
        for x in pending():
            print(f"{x['id']}  {x['kind']:<5} look at: {os.path.relpath(sheet(x), ROOT)}   ({x['title']}{', note: ' + x['note'] if x.get('note') else ''})")
    elif a[0] == "set":
        try:
            it = set_analysis(a[1], json.loads(a[2]))
        except (ValueError, KeyError) as e:
            sys.exit(f"not saved: {e}")
        print(f"uploads/{it['id']} analysed: {it['title']}  palette {' '.join(it.get('palette', []))}")
    elif a[0] == "rm":
        import asks
        if len(a) < 2:
            sys.exit(__doc__)
        uid = a[1].rpartition("/")[2]
        if not asks.agreed([("upload", uid)]):   # (an AI's: a question for the person, in the app)
            return
        try:
            it = remove(uid, by=paths.env("BY", "claude"))
        except (KeyError, ValueError) as e:
            sys.exit(str(e).strip("'\""))
        print(f"{it['title']} is in the trash. Put it back with: {paths.CLI} trash restore {it['id']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
