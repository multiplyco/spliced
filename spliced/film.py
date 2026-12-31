# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Films in production: each storyboard beat paired with its slice of the render and its reference scenes.

The storyboard is the red thread. Every beat has a window in film time, the library scenes it borrows from, a status
and the person's review notes, so any render can be cut up beat by beat and laid next to its plan and its references:
in Spliced's Studio (spliced open) and, for agents, in a pairing sheet.

  Remotion films   remotion/src/films/<slug>/storyboard.json (the plan) + cues.json (the times: beat id = key in
                   cues.scenes). Renders: remotion/out/<slug>-vN[-<beat>].mp4, each with a .json sidecar that
                   snapshots the beat times it was rendered with.
  HyperFrames      videos/<slug>/STORYBOARD.md (## Frame N) + index.html (data-start of each frame's composition),
                   or videos/<slug>/film.json, a scene spec that `film compile` turns into index.html (hf.py).
                   Renders: videos/<slug>/renders/<slug>-vN[-<beat>].mp4 (`film render`, the HyperFrames command line,
                   compiling film.json first when it changed), each with the same .json sidecar as a Remotion render.
                   Review notes go to videos/<slug>/review.json.
  Folders          a project can sort its films into folders (spliced.json "folders", see `spliced folders`). A
                   Remotion film names its folder in storyboard.json ("folder") and renders to <folder>/renders/;
                   a HyperFrames film lives in its folder: <folder>/<slug>/ instead of videos/<slug>/.

usage:
  spliced film list
  spliced film status <slug>                       # beat by beat: window, status, references, open notes
  spliced film context <slug>                      # a new session's brief: plan, notes, cues, file map (~3k tokens)
  spliced film new <slug> --board "<board name>" [--folder <folder>]   # start a Remotion film from a Spliced board
  spliced film compile <slug>                      # a HyperFrames film from its film.json (hf.py): index.html + scenes
  spliced film kit <slug> [--profile p] [--format WxH] [--board "<board>"]   # a HyperFrames film written as code: the film kit in its kit/
                                                   # (motion, 3D, its profile), a starting page, beat and STORYBOARD.md
  spliced film scenes                              # the scene types and moves film.json can use
  spliced film specimen [<slug>] [--profile <p>]   # a film of every scene and move of the kit, in a profile
  spliced film edit <slug> set fast value=17       # change film.json in small steps and compile (also retime, move,
                                                   # remove, film; or JSON edits: '[{"op": "retime", ...}]')
  spliced film check <slug>                        # HyperFrames' check, cut to what to fix, each with its scene
  spliced film guide [<topic> [<arg>]]             # one short section: scenes, scene <type>, edits, motion, variables, check, craft, sound
  spliced film move <slug> <folder>                # put a film in one of the project's folders (- for none), renders too
  spliced film mark <slug> <beat> <status> [--done "what changed"]   # approved locks a scene: the person's
  spliced film mark <slug> <beat> wip --render <render> --gaps "<gap>" "<gap>"   # what differs from its reference in that render's picture (or: --gaps none)
  spliced film refs <slug> <beat> [--set k1,k2 | --add k | --remove k]  # the library scenes a beat borrows
  spliced film render <slug> [--beat <id>] [--scale 0.5] [--note "..."]
  spliced film render <slug> ... --background        # start it and return; then: spliced film render-status <slug>
  spliced film render <slug> [--quality draft|looks|delivery] [--variables '{"k": "v"}'] [--batch rows.json]   # HyperFrames
  spliced film sheet <slug> [--beat <id>] [--render <file>] [--out <jpg>]   # --beat: its reference in motion, ours under it (a Blender scene: its test frames)
  spliced film strip <film/sNN> | <slug> <beat>    # how a scene moves: 12 to 16 frames with times, when it stands still
  spliced film sound-done <slug> <note-id> --done "what changed"   # sound notes (see sound.py)
  spliced film note <slug> <0:18.66 | beat> "note" [--by chat]    # pin a note to a moment (Studio's N)
  spliced film notes <slug> [--all]                                 # the pinned notes, open first
  spliced film note-done <slug> <id> --done "what changed"          # close one (records the render with the fix)
  spliced film done <slug> <id>... --done "what changed"            # close any notes: pinned, beat or sound ids
  spliced film note-reply <slug> <id> "copy changed, voice pending" # progress on a note that stays open
  spliced film render <slug> --fixes <id>,<id> --note "..."         # render and close the notes it fixes
  spliced film render <slug> --beat 1..2 --pad 0 --scale 1          # a run of beats: the timeline so far, scene by scene
  spliced film assets <slug>                                        # every still and clip, where it's used
  spliced film takes <slug>                        # each sound track's takes (alternatives), chosen one marked
  spliced film take <slug> <track> <file> [--name ..] [--note ..]   # add a take; take-use <slug> <track> <id> picks one

Statuses: todo -> wip (being built) -> review (rendered, waiting for the person) -> changes (notes left) / approved.
`mark ... --done` files the open note in the beat's log with what was changed, and clears it.
An approved scene is locked: the person's "this scene is done". A note on it leaves it locked; ask the person before
changing it (`film edit ... --unlock` once they say yes).
"""
import datetime as dt, hashlib, json, os, re, shutil, stat, subprocess, sys, time, unicodedata
import html as htmllib

import blenderlock
import hand
import handcode
import hf
import hfkit
import hosted
import paths
import person
import plugins
import profiles
import writefile

ROOT = paths.ROOT
FILMS_DIR = paths.FILMS
OUT_DIR = paths.OUT
VIDEOS_DIR = paths.VIDEOS
REFS_DIR = paths.REFS
CACHE = paths.FRAMES_CACHE
STATUSES = ["todo", "wip", "review", "changes", "approved"]
PASSED = ("review", "approved")   # said of a scene by somebody, not worked out from there being a render
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")


def rel(p):
    return paths.rel(p)


def today():
    return dt.date.today().isoformat()


def load_json(p, default=None):
    try:
        return paths.read_json(p, **paths.READ)
    except (OSError, ValueError):
        return default


def _text(p):
    """A film's own text file, "" when it isn't there or can't be read."""
    try:
        return paths.read_text(p)
    except (OSError, ValueError):
        return ""


def write_json(p, obj):
    with paths.writing(p) as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def change_json(p, obj):
    """Write back a file that holds a person's work (notes, scenes, takes), changed. One that is there and can't be read was
    shown as if it were empty, so it is refused (paths.Unreadable), never written over."""
    paths.to_change(p)
    write_json(p, obj)


def slugify(s, n=28):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:n].strip("-")


# ---------- library ----------
_LIB = None


def _word(d, k):
    return d[k] if isinstance(d.get(k), str) else ""


def library():
    """Every library scene by key (film/sNN), with its film's video file."""
    global _LIB
    if _LIB is None:
        _LIB = {}
        if os.path.isdir(REFS_DIR):
            for film in sorted(os.listdir(REFS_DIR)):
                d = load_json(os.path.join(REFS_DIR, film, "breakdown.json"))
                if not isinstance(d, dict) or not isinstance(d.get("scenes"), list) or not paths.is_id(film, "library/references"):
                    continue
                for s in (s for s in d["scenes"] if isinstance(s, dict) and paths.is_number(s.get("start")) and paths.is_number(s.get("end"))):
                    sid = paths.as_id(s.get("id"))
                    if paths.is_id(sid, f"library/references/{film}/breakdown.json"):
                        _LIB[f"{film}/{sid}"] = {"film": film, "id": sid, "start": s["start"], "end": s["end"],
                                                 "title": _word(s, "title"), "file": _word(d, "file"), "brand": _word(d, "brand")}
    lib = dict(_LIB)
    import uploads
    for x in (x for x in uploads.items() if x["file"]):  # uploaded references: images, GIFs, clips (uploads.py)
        lib[f"uploads/{x['id']}"] = {"film": "uploads", "id": x["id"], "start": 0, "end": x.get("duration") or 0,
                                     "title": x.get("title", ""), "file": x["file"], "brand": "Uploaded", "upload": True}
    return lib


# ---------- renders ----------
def probe_duration(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        return float(out)
    except Exception:
        return None


def render_entry(path, offset=0.0, side=None):
    st = os.stat(path)
    m = re.search(r"-v(\d+)", os.path.basename(path))
    e = {"file": rel(path), "name": os.path.basename(path), "mtime": st.st_mtime, "size": st.st_size,
         "version": int(m.group(1)) if m else None, "offset": offset, "span": None, "beats": None, "note": "", "beat": None}
    if side:
        e.update({k: side[k] for k in ("span", "beats", "note", "beat", "scale", "cues_hash", "created", "git", "own_sound") if k in side})
        if side.get("span"):
            e["offset"] = side["span"][0]
    return e


# ---------- Remotion films ----------
def cue_window(cues, beat):
    keys = beat.get("cue") or beat["id"]
    keys = keys if isinstance(keys, list) else [keys]
    w = [cues.get("scenes", {}).get(k) for k in keys]
    # A window is [start, end], or a scene object with "start" and "end" (and its own inner timings).
    w = [[x["start"], x["end"]] if isinstance(x, dict) else x for x in w if x]
    return [min(x[0] for x in w), max(x[1] for x in w)] if w else None


def cues_hash(cues):
    return hashlib.sha1(json.dumps({"d": cues.get("duration"), "s": cues.get("scenes")}, sort_keys=True).encode()).hexdigest()[:12]


def newest_code(d, skip=("storyboard.json", "review.json")):
    """When the film's code last changed. Hidden folders aren't its code: HyperFrames' .hyperframes/ (its lock files
    come and go while Live preview runs) and anything a tool keeps beside the film (an agent's .venv). A file gone
    between the listing and the look is passed by, so the film's screen and Share never fail on it."""
    t = 0
    for dp, dn, fn in os.walk(d):
        dn[:] = [x for x in dn if not x.startswith(".") and x not in ("node_modules", "renders", "snapshots", "exports", "out")]
        for f in fn:
            if f in skip or f.startswith("."):
                continue
            try:
                t = max(t, os.path.getmtime(os.path.join(dp, f)))
            except OSError:
                continue
    return t


def _render_name(slug):
    return re.compile(rf"^{re.escape(slug)}(-(v\d+|draft)[^/]*)?\.(mp4|mov|webm)\Z")


def render_dirs(folder):
    """Where a Remotion film's renders are: its folder's renders/ first, then remotion/out (where they went before
    the film had a folder, and where a film in no folder renders). In a worktree whose renders go to the main
    checkout, there first and then the worktree's own (renders made before)."""
    out = []
    for home in dict.fromkeys([paths.render_home(), ROOT]):
        out += ([paths.renders_dir(folder, home)] if folder else []) + [paths.renders_dir("", home)]
    return list(dict.fromkeys(out))


def remotion_renders(slug, folder=""):
    pat, out = _render_name(slug), []
    for d in render_dirs(folder):
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, f)
            if pat.match(f) and os.path.isfile(p):   # (a link to nothing is no render)
                out.append(render_entry(p, side=load_json(os.path.splitext(p)[0] + ".json")))
    return out


def film_folder(sb):
    """The folder a Remotion film's storyboard names, "" for none."""
    return paths.clean_folder((sb or {}).get("folder", ""))


def _film_dir(slug, films_dir=None):
    """A Remotion film's folder (remotion/src/films/<slug>), held directly inside the films folder whatever the name
    holds. KeyError for a name that can't be one."""
    base = films_dir or FILMS_DIR
    try:
        d = paths.inside(base, slug)
    except ValueError:
        d = ""
    if not d or os.path.dirname(d) != os.path.realpath(base):
        raise KeyError(f"no film called {slug}")
    return d


def _lock_fields(b):
    """A beat whose status is approved is locked: the person's "this scene is done". Who locked it and when, when the
    app said so (update_beat)."""
    locked = b.get("status") == "approved"
    return {"locked": locked, "locked_at": b.get("locked_at") if locked else None, "locked_by": b.get("locked_by") if locked else None}


def remotion_film(slug, films_dir=None):
    try:
        d = _film_dir(slug, films_dir)
    except KeyError:
        return None
    sb = load_json(os.path.join(d, "storyboard.json"))
    if sb is None:
        return None
    cues_p = os.path.normpath(os.path.join(d, sb.get("cues", "cues.json")))
    cues = load_json(cues_p, {}) or {}
    lib = library()
    beats = []
    for i, b in enumerate(sb.get("beats", [])):
        w = cue_window(cues, b)
        beats.append({
            "id": b["id"], "n": i + 1, "title": b.get("title") or b["id"],
            "start": w[0] if w else None, "end": w[1] if w else None,
            "status": b.get("status", "todo"), "review": b.get("review", ""), "log": b.get("log", []),
            "refs": [r for r in b.get("refs", [])], "missing_refs": [r for r in b.get("refs", []) if r not in lib],
            "on_screen": b.get("on_screen", ""), "copy": b.get("copy", ""), "roles": b.get("roles", []),
            "sound": b.get("sound", ""), "notes": b.get("notes", ""), "cue": b.get("cue") or b["id"], "src": b.get("src", ""),
            "vo": b.get("vo", ""), "act": b.get("act", ""), "transition": b.get("transition", ""), "compared": b.get("compared") or [], "passed": b.get("status") in PASSED, **_lock_fields(b),
        })
    h = cues_hash(cues)
    code_t = max(newest_code(d), newest_code(os.path.dirname(cues_p)) if os.path.dirname(cues_p) != d else 0)
    folder = film_folder(sb)
    renders = remotion_renders(slug, folder)
    for r in renders:
        r["stale"] = bool(r.get("cues_hash") and r["cues_hash"] != h) or (not r.get("cues_hash") and os.path.exists(cues_p) and os.path.getmtime(cues_p) > r["mtime"])
        r["code_newer"] = code_t > r["mtime"] + 1
    renders.sort(key=lambda r: r["mtime"], reverse=True)
    acts(beats)
    spoken(beats, load_json(os.path.join(d, "sound.json"), {}) or {}, cues)
    board_lines(beats, sb.get("board", ""))
    film_text(beats, cues)
    return {
        "slug": slug, "engine": "remotion", "title": sb.get("title") or slug, "dir": rel(d),
        "folder": folder if folder in paths.FOLDER_NAMES else "",
        "renders_dir": rel(paths.renders_dir(folder if folder in paths.FOLDER_NAMES else "")),
        "storyboard": rel(os.path.join(d, "storyboard.json")), "message": sb.get("message", ""),
        "format": sb.get("format", "1920x1080"), "fps": sb.get("fps", 60), "profile": sb.get("profile", paths.DEFAULT_PROFILE), "style": sb.get("style", ""),
        "board": sb.get("board", ""), "composition": sb.get("composition", ""), "cues": rel(cues_p),
        "duration": cues.get("duration") or max([b["end"] or 0 for b in beats] or [0]),
        "beats": beats, "renders": renders, "editable": True, "code_t": code_t,
        "warnings": (lambda miss: [] if not miss else [f"beat {miss[0]} has no window in cues.json scenes"] if len(miss) == 1
                     else [f"{len(miss)} beats have no window in cues.json scenes yet (not built): {', '.join(miss[:3])}, ..."])([b["id"] for b in beats if b["start"] is None])
                    + [f"beat {b['id']}: unknown reference {r}" for b in beats for r in b["missing_refs"]],
    }


# ---------- HyperFrames films ----------
ATTR = re.compile(r'([\w-]+)="([^"]*)"')


def hf_compositions(html):
    comps = []
    for tag in re.findall(r"<[a-z]+\s[^>]*data-composition-src=\"[^\"]+\"[^>]*>", html):
        a = dict(ATTR.findall(tag))
        try:
            comps.append({"id": a.get("data-composition-id") or a.get("id", ""), "src": a["data-composition-src"],
                          "start": float(a.get("data-start", 0)), "dur": float(a.get("data-duration", 0))})
        except ValueError:
            continue
    return sorted(comps, key=lambda c: c["start"])


def hf_frames(md):
    """## Frame N headings with their `- key: value` bullets and the prose under them."""
    frames = []
    parts = re.split(r"(?m)^## ", md)
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        m = re.match(r"Frame\s+(\d+)\s*[—–:-]?\s*(.*)$", head.strip())
        if not m:
            continue
        title = m.group(2).strip()
        src = None
        pm = re.search(r"\(([^()]*\.html)[^()]*\)\s*$", title)
        if pm:
            src = re.findall(r"[\w./-]+\.html", pm.group(1))[-1]
            title = title[: pm.start()].strip()
        fields, prose = {}, []
        for line in body.splitlines():
            bm = re.match(r"^- (\w+):\s*(.*)\Z", line)
            if bm and not prose:
                fields[bm.group(1)] = bm.group(2).strip()
            elif line.strip() or prose:
                prose.append(line)
        frames.append({"n": int(m.group(1)), "title": title, "src": fields.get("src") or src, "fields": fields,
                       "prose": "\n".join(prose).strip()})
    return frames


def hf_frontmatter(md):
    m = re.match(r"^---\n(.*?)\n---", md, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            if v:
                out[k.strip()] = v.strip().strip('"')
    return out


def hf_dirs():
    """slug -> the folder of each HyperFrames film (or cut, cut.json): videos/<slug>/, or <folder>/<slug>/ in one of the
    project's folders."""
    out = {}
    for base in [VIDEOS_DIR] + [paths.folder_path(f["folder"]) for f in paths.FOLDERS]:
        for s in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if s not in out and not s.startswith(".") and any(os.path.isfile(os.path.join(base, s, f)) for f in ("index.html", "film.json", "cut.json")):
                out[s] = os.path.join(base, s)
    return out


SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")   # \Z, not $: "demo\n" is no film


def hf_dir(slug):
    """A HyperFrames film's folder. A slug is a plain name: never a path, so nothing outside the project is reached."""
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or ".." in slug:
        raise KeyError(f"{slug!r} is not a film name: letters, digits, dots, dashes and underscores")
    known = hf_dirs()
    if slug in known:
        return known[slug]
    base = os.path.realpath(VIDEOS_DIR)
    d = os.path.realpath(os.path.join(base, slug))
    if not d.startswith(base + os.sep) or os.path.dirname(d) != base:   # held inside videos/, whatever the name holds
        raise KeyError(f"{slug!r} is not a film name")
    return d


def spec_frames(spec):
    """A film.json's scenes as storyboard frames and compositions, so a film built from a spec reads like any other."""
    comps, frames = [], []
    for i, (s, start) in enumerate(hf.timeline(spec), 1):
        src = s["src"] if s.get("type") == "html" else f"index.html#scene-{s['id']}"
        comps.append({"id": s["id"], "src": src, "start": start, "dur": float(s["dur"])})
        words = [s.get(k) for k in ("title", "heading", "quote", "label", "caption", "cta") if isinstance(s.get(k), str)]
        if s.get("type") == "stat":
            words.insert(0, f"{s.get('prefix', '')}{s.get('value')}{s.get('suffix', '')}")
        if s.get("items"):
            words.append(" / ".join(map(str, s["items"])))
        frames.append({"n": i, "title": (words[0] if words else s["id"])[:60], "src": src, "prose": s.get("note", ""),
                       "fields": {"scene": f"{s.get('type')}: " + " | ".join(words), "type": s.get("type", ""), "words": " / ".join(words)}})
    return comps, frames


HF_VARS = re.compile(r"""data-composition-variables\s*=\s*(?:'([^']*)'|"([^"]*)")""")
HF_VALUES = re.compile(r"""data-variable-values\s*=\s*(?:'([^']*)'|"([^"]*)")""")


def _attr_json(m, d):
    try:
        return json.loads(htmllib.unescape(m.group(1) or m.group(2) or "")) if m else d
    except ValueError:
        return d


def own_file(d, name):
    """The path of a file that a film's page names, when it is one of the film's own (in its folder d; links are followed where they may
    not lead out, paths.links_held), else None. A name that leads elsewhere isn't looked for. The path is as the film names it, so it
    reads the same in a folder that is linked in."""
    p = os.path.normpath(os.path.join(d, name))
    if not p.startswith(os.path.normpath(d) + os.sep):
        return None
    if paths.links_held():
        try:
            paths.inside(d, os.path.relpath(p, d))
        except ValueError:
            return None
    return p if os.path.isfile(p) else None


def hf_words(d, index_html):
    """{composition id: the words it puts on screen}: the text variables each sub-composition declares
    (data-composition-variables), with what its host in index.html sets them to (data-variable-values)."""
    out = {}
    for tag in re.findall(r"""<[a-z]+\s(?:[^>"']|"[^"]*"|'[^']*')*data-composition-src=(?:[^>"']|"[^"]*"|'[^']*')*>""", index_html):
        a = dict(ATTR.findall(tag))
        src = own_file(d, a.get("data-composition-src", ""))
        if not src:
            continue
        with open(src, encoding="utf-8", errors="replace") as f:
            declared = _attr_json(HF_VARS.search(f.read()), [])
        values = _attr_json(HF_VALUES.search(tag), {})
        words = []
        for v in declared if isinstance(declared, list) else []:
            if isinstance(v, dict) and v.get("type") == "string":
                x = values.get(v.get("id"), v.get("default")) if isinstance(values, dict) else v.get("default")
                if isinstance(x, str) and x.strip():
                    words.append(x.strip())
        if words:
            out[a.get("data-composition-id") or a.get("id", "")] = " / ".join(words)
    return out


def hf_film(slug):
    try:
        d = hf_dir(slug)
    except KeyError:
        return None
    if os.path.isfile(os.path.join(d, "cut.json")):
        return cut_film(slug, d)
    idx = os.path.join(d, "index.html")
    try:
        spec = hf.load(d)
    except hf.SpecError:
        spec = None
    if spec is not None and hf.validate(spec):
        spec = None
    if spec is None and not os.path.isfile(idx):
        return None
    html = _text(idx)
    sbp = os.path.join(d, "STORYBOARD.md")
    md = _text(sbp)
    fm, frames = hf_frontmatter(md), hf_frames(md)
    if spec is not None:   # built from film.json: the spec is the plan
        comps, frames = spec_frames(spec)
        fm = {**fm, "title": spec.get("title") or fm.get("title", ""), "format": spec.get("format", "1920x1080"),
              "message": spec.get("message") or fm.get("message", "")}
        md = md or "film.json"
    else:
        comps = hf_compositions(html)
    bp = os.path.join(d, "BRIEF.md")   # a film started from its brief (a plug-in's way to start one) has no frames yet
    brief = hf_frontmatter(_text(bp)) if os.path.isfile(bp) else None
    if not comps and brief is None:
        return None
    root = re.search(r'data-composition-id="main"[^>]*data-duration="([\d.]+)"', html)
    ends = [c["start"] + c["dur"] for c in comps] or [0.0]
    main = re.search(r"""<[a-z]+\s[^>]*data-composition-id=["']main["'][^>]*>""", html)   # a hand-written page says its size here
    size = dict(ATTR.findall(main.group(0))) if main else {}
    own = f'{size["data-width"]}x{size["data-height"]}' if size.get("data-width", "").isdigit() and size.get("data-height", "").isdigit() else ""
    duration = max(ends) if spec is not None or not root else float(root.group(1)) if comps else 0.0
    review = load_json(os.path.join(d, "review.json"), {}) or {}
    has_render = any(os.path.isdir(os.path.join(d, x)) and any(f.lower().endswith(VIDEO_EXT) and not paths.leftover(f) for f in os.listdir(os.path.join(d, x))) for x in ("renders", "exports"))
    used, beats, lib = set(), [], library()
    said = hf_words(d, html) if spec is None else {}
    for i, c in enumerate(comps):
        fr = next((f for f in frames if f["src"] and os.path.basename(f["src"]) == os.path.basename(c["src"])), None)
        if fr is None and len(frames) == len(comps):
            fr = frames[i]
        if fr:
            used.add(id(fr))
        nxt = comps[i + 1]["start"] if i + 1 < len(comps) and comps[i + 1]["start"] > c["start"] else c["start"] + c["dur"]
        f = (fr or {}).get("fields", {})
        rv = review.get("beats", {}).get(c["id"], {})
        built = has_render or f.get("status", "") in ("animated", "built", "done", "rendered")
        in_film = f.get("words") or said.get(c["id"], "")
        beats.append({**({"in_film": in_film} if in_film else {}),
            "id": c["id"], "n": i + 1, "title": (fr or {}).get("title") or c["id"].replace("-", " "),
            "start": c["start"], "end": nxt, "tail": c["start"] + c["dur"],
            "status": rv.get("status") or ("review" if built else "todo"), "stage": f.get("status", ""),
            "review": rv.get("review", ""), "log": rv.get("log", []), "refs": rv.get("refs", []),
            "on_screen": f.get("scene", ""), "copy": rv.get("copy") or f.get("voiceover", "").strip('"'), "vo": rv.get("vo", ""), "roles": [x for x in [f.get("type"), f.get("beat")] if x],
            "sound": f.get("sfx", ""), "notes": (fr or {}).get("prose", ""), "src": c["src"], "cue": c["id"],
            "transition_in": f.get("transition_in", ""), "blueprint": f.get("blueprint", ""),
            "missing_refs": [r for r in rv.get("refs", []) if r not in lib], "compared": rv.get("compared") or [], "passed": rv.get("status") in PASSED, **_lock_fields(rv),
        })
    book = spec if spec is not None else handcode.book(d, comps)
    by_hand = hand.state(d, book, look_profile(d, book)) if book else None   # what the person can change here without an AI (hand.py)
    if by_hand:
        for b, s in zip(beats, book["scenes"]):
            b.update(dur=s["dur"], fields=hand.fields(s), timed=s["type"] != "html" and s.get("timed", True))
            if s.get("words"):   # (a code film's: what those words are now)
                b["shows"] = " / ".join(s["words"].values())
    code_t = newest_code(d, skip=("review.json", hand.FILE))
    renders = []
    for sd in hf_render_dirs(d):
        if os.path.isdir(sd):
            for f in os.listdir(sd):
                if f.lower().endswith(VIDEO_EXT) and not paths.leftover(f) and os.path.isfile(os.path.join(sd, f)):
                    r = render_entry(os.path.join(sd, f), side=load_json(os.path.join(sd, os.path.splitext(f)[0] + ".json")))
                    r["stale"] = False
                    r["code_newer"] = code_t > r["mtime"] + 1
                    renders.append(r)
    renders.sort(key=lambda r: r["mtime"], reverse=True)
    acts(beats)
    import reshape
    return reshape.with_fit({
        "shapes": reshape.files(d, code_t),   # the film exported in other shapes: never among its renders
        "slug": slug, "engine": "hyperframes", "title": review.get("title") or fm.get("title") or slug.replace("-", " ").capitalize(),
        "dir": rel(d), "folder": paths.folder_of(d), "renders_dir": rel(os.path.join(d, "renders")), "storyboard": rel(os.path.join(d, "film.json")) if spec is not None else rel(sbp) if md else rel(idx), "message": fm.get("message", ""), "spec": spec is not None,
        "format": (re.match(r"\d+x\d+", fm.get("format", "")) or [own])[0], "fps": 30, "profile": "", "style": (str(spec.get("profile") or "") if spec is not None else fm.get("profile", "")), "board": fm.get("board", ""), "composition": "main", "duration": duration,
        "beats": beats, "renders": renders, "editable": True, "review_file": rel(os.path.join(d, "review.json")), "code_t": code_t,
        "brief": brief or {},   # BRIEF.md's front matter, when the film has one
        **({"hand": by_hand} if by_hand else {}),
        "warnings": ([] if comps else ["no frames yet: build them from BRIEF.md"])
                    + (["words.json can't be read, so words changed by hand may not show: mend it, or move it away"] if handcode.said(d, unread=False) is False else [])
                    + ([hfkit.THEME_BAD] if spec is None and hfkit.has_kit(d) and hfkit.theme(d, unread=False) is False else [])
                    + ([] if md or not comps else ["no STORYBOARD.md: beats come from index.html only"])
                    + (["film.json is newer than index.html: run film compile"] if spec is not None and (not os.path.isfile(idx) or os.path.getmtime(os.path.join(d, "film.json")) > os.path.getmtime(idx) + 0.5) else [])
                    + ([] if not frames or len(used) == len(frames) else [f"{len(frames) - len(used)} storyboard frame(s) didn't match a composition in index.html"]),
    })


def cut_film(slug, d):
    """A film made as a cut (cut.json, cut.py): its scenes are the cut's, each playing its chosen take from its in to
    its out. Read like any other film, plus `play` (what the app plays, scene by scene, with no render) and `queue`
    (a Blender render under way)."""
    import cut
    try:
        doc = cut.load(d)
        tl = cut.timeline(d, doc)
    except cut.CutError as e:
        return {"slug": slug, "engine": "cut", "title": slug, "dir": rel(d), "folder": paths.folder_of(d), "beats": [], "renders": [],
                "duration": 0, "fps": 24, "format": "1920x1080", "warnings": [str(e)], "storyboard": rel(os.path.join(d, "cut.json")),
                "renders_dir": rel(os.path.join(d, "renders")), "message": "", "spec": False, "profile": "", "style": "", "board": "",
                "composition": "", "editable": True, "review_file": rel(os.path.join(d, "review.json")), "code_t": 0, "brief": {}, "play": [], "queue": None}
    review = load_json(os.path.join(d, "review.json"), {}) or {}
    lib = library()
    beats, play = [], []
    for s in tl:
        rv = review.get("beats", {}).get(s["id"], {})
        tk = s["take"]
        refs = rv.get("refs") if "refs" in rv else s["refs"]
        beats.append({"id": s["id"], "n": s["n"], "title": s["title"], "start": s["start"], "end": s["end"], "tail": s["end"],
                      "status": rv.get("status") or ("todo" if s["gap"] else "review"), "stage": "gap" if s["gap"] else "take",
                      "review": rv.get("review", ""), "log": rv.get("log", []), "refs": refs or [], "on_screen": s["prompt"] if s["gap"] else "",
                      "copy": "", "vo": "", "roles": [], "sound": "", "notes": s["note"], "src": tk["file"] if tk else "", "cue": s["id"],
                      "transition_in": "", "blueprint": "", "missing_refs": [r for r in refs or [] if r not in lib],
                      "take": tk["id"] if tk else None, "takes": s["takes"], "in": s["in"], "out": s["out"], "gap": s["gap"],
                      "prompt": s["prompt"], "source": s["source"], "compared": rv.get("compared") or [], "passed": rv.get("status") in PASSED, **_lock_fields(rv)})
        play.append({"id": s["id"], "start": s["start"], "end": s["end"], "in": s["in"], "out": s["out"], "gap": s["gap"],
                     "title": s["title"], "prompt": s["prompt"], "file": cut.playable(tk), "kind": tk["kind"] if tk else "",
                     "take": tk["id"] if tk else None})
    code_t = max([os.path.getmtime(os.path.join(d, f)) for f in ("cut.json", "takes.json") if os.path.isfile(os.path.join(d, f))] or [0])
    renders = []
    for sd in hf_render_dirs(d):
        if os.path.isdir(sd):
            for f in os.listdir(sd):
                if f.lower().endswith(VIDEO_EXT) and not f.endswith(".part.mp4") and not paths.leftover(f) and os.path.isfile(os.path.join(sd, f)):
                    r = render_entry(os.path.join(sd, f), side=load_json(os.path.join(sd, os.path.splitext(f)[0] + ".json")))
                    r["stale"] = False
                    r["code_newer"] = code_t > r["mtime"] + 1
                    renders.append(r)
    renders.sort(key=lambda r: r["mtime"], reverse=True)
    q = cut.queue_state(slug)
    if q and q.get("state") == "running" and not _pid_alive(q.get("pid")):
        q["state"] = "stopped"
    making_clips = cut.proxies_in_background(d, slug, os.path.abspath(__file__))   # a take whose frames changed gets a clip the app can play
    return {
        "slug": slug, "engine": "cut", "title": review.get("title") or doc.get("title") or slug.replace("-", " ").capitalize(),
        "dir": rel(d), "folder": paths.folder_of(d), "renders_dir": rel(os.path.join(d, "renders")), "storyboard": rel(os.path.join(d, "cut.json")),
        "message": doc.get("message", ""), "spec": False, "format": doc.get("format", "1920x1080"), "fps": doc.get("fps", 24),
        "profile": "", "style": str(doc.get("profile") or ""), "board": "", "composition": "", "duration": tl[-1]["end"] if tl else 0.0,
        "beats": beats, "renders": renders, "editable": True, "review_file": rel(os.path.join(d, "review.json")), "code_t": code_t,
        "brief": {}, "play": play, "queue": q, "making_clips": making_clips, "warnings": [] if beats else ["no scenes yet: spliced film cut " + slug + " <scene> --title ..."],
    }


# ---------- the script: sections, what's said, what the board planned ----------
ACT_NAMES = {"open": "Opening", "opening": "Opening", "hook": "Hook", "bridge": "Bridge", "headline": "Headline",
             "payoff": "Payoff", "end": "End"}


def acts(beats):
    """Group beats into sections. A beat's own `act` wins; otherwise a title prefix ("open: ...", "bridge: ...") or a
    "chapter N" title starts a section, and beats without one stay in the section before them."""
    cur = ""
    for b in beats:
        a = (b.get("act") or "").strip()
        if not a:
            t = (b.get("title") or "").strip()
            m = re.match(r"^(chapter\s+\d+|act\s+\d+|part\s+\d+)\b", t, re.I) or re.match(r"^(\w+):\s", t)
            k = m.group(1).strip().lower() if m else ""
            if k and (k in ACT_NAMES or re.match(r"^(chapter|act|part)\s", k)):
                a = ACT_NAMES.get(k, k[:1].upper() + k[1:])
        cur = a or cur or "Film"
        b["act"] = cur


def spoken(beats, sound, cues=None):
    """The voice-over as recorded: sound.json voice tracks, each on the beat its first word falls in. A track's text is
    its name, or the line cues.json gives the same file (film.voLines text, or the beat's `sub`)."""
    film_c = (cues or {}).get("film") or {}
    text_of = {os.path.basename(v.get("src", "")): v.get("text") for v in film_c.get("voLines", []) or [] if v.get("text")}
    if (film_c.get("vo") or {}).get("src"):
        sub = next((e.get("sub") for e in film_c.get("beats", []) or [] if isinstance(e, dict) and e.get("sub")), None)
        if sub:
            text_of.setdefault(os.path.basename(film_c["vo"]["src"]), sub)
    lines = sorted([t for t in sound.get("tracks", []) if t.get("lane") == "voice" and t.get("start") is not None],
                   key=lambda t: t["start"])
    for b in beats:
        b["spoken"] = []
    for t in lines:
        for b in beats:
            if b["start"] is not None and b["start"] - 0.05 <= t["start"] < b["end"] - 0.05:
                b["spoken"].append({"id": t.get("id", ""), "text": text_of.get(os.path.basename(t.get("file", ""))) or t.get("name", ""), "start": t["start"],
                                    "dur": t.get("dur"), "file": t.get("file", "")})
                break


def film_text(beats, cues):
    """Best effort: the words a film's cues.json puts on screen, per beat (cues `film.beats[*]` copyText / line / copy keyed
    by storyboard id; word-timed `phrases` and a `todo` list inside a scene), so the script can show what's in the film."""
    found = {}

    def at(t):
        for b in beats:
            if b["start"] is not None and b["start"] - 0.01 <= t < b["end"]:
                return b["id"]
    for e in (cues.get("film") or {}).get("beats", []) or []:
        if not isinstance(e, dict) or not e.get("storyboard"):
            continue
        v = next((e[k] for k in ("copyText", "line", "copy") if isinstance(e.get(k), (str, list)) and e.get(k)), None)
        if v:
            found.setdefault(e["storyboard"], []).append(" / ".join(v) if isinstance(v, list) else v)
    for sc in (cues.get("scenes") or {}).values():
        if not isinstance(sc, dict):
            continue
        for ph in sc.get("phrases") or []:
            ws = [w for w in ph.get("words", []) if isinstance(w, list) and len(w) > 1]
            if ws and at(ws[0][1]):
                found.setdefault(at(ws[0][1]), []).append(" ".join(str(w[0]) for w in ws))
        td = sc.get("todo")
        if isinstance(td, dict) and td.get("items"):
            t = td.get("start", sc.get("start", 0))
            labels = [i.get("label") for i in td["items"] if i.get("label")]
            if labels and at(t):
                found.setdefault(at(t), []).append(". ".join(labels) + ".")
    for b in beats:
        if found.get(b["id"]):
            b["in_film"] = " / ".join(found[b["id"]])


def board_lines(beats, board_name):
    """What the board (the script before the film existed) planned for each beat, matched by beat name: shown in the
    script until the film's own copy and voice-over are written."""
    if not board_name:
        return
    items = ((load_json(paths.state_file(), {}) or {}).get("boards", {}).get(board_name) or {}).get("items", [])
    by_title = {}
    for it in items:
        by_title.setdefault((it.get("beat") or "").strip().lower(), it)
    for b in beats:
        it = by_title.get((b.get("title") or "").strip().lower())
        if it:
            b["board"] = {k: it.get(k, "") for k in ("copy", "vo", "note") if it.get(k)}


# ---------- notes at a moment: the person's notes pinned to a frame of a render ----------
# Kept with the plan: storyboard.json "pins" (Remotion) or review.json "pins" (HyperFrames), a list of
#   {"id", "t": film seconds, "beat": beat id at t, "render": "companion-v33.mp4", "note", "by": "person"|"chat"|"claude",
#    "at", "status": "open"|"done", "done": "what changed", "done_at", "done_in": "companion-v34.mp4"}
# and, when given: "x", "y" (the spot on the picture, 0..1 from the left and from the top), "end" (a range note's end,
# film seconds), "what" (the one or two things the live page said are at that spot: [{"scene", "name", "words"}], the
# page's own text and so untrusted: _what), "sent_at" (when the note was handed to an AI: Send in the app, `film watch`, or filed from the chat).
# "ai" (hosted only, on a note and on each of its "replies": did an AI write it? wrote()).
# "at", "done_at" and "sent_at" are local date and time to the second (the app shows them); a "done_at" from before is a
# date alone. As served (served_pins), each pin also says its "frame" (round(t * fps)) and its render's "version".
def _pin_store(slug, p=None):
    p = p or (remotion_film(slug) or hf_film(slug))
    if not p:
        raise KeyError(f"no film called {slug}")
    path = _sb_path(slug) if p["engine"] == "remotion" else os.path.join(ROOT, p["review_file"])
    return p, path, load_json(path, {}) or {}


def pins(slug, p=None):
    return _pin_store(slug, p)[2].get("pins", [])


def _beat_at(p, t, render=None):
    r = next((x for x in p["renders"] if render in (x["name"], x["file"])), None) if render else None
    wins = [(b["id"], *((r or {}).get("beats") or {}).get(b["id"], [b["start"], b["end"]])) for b in p["beats"]]
    hit = None
    for bid, a, _e in wins:
        if a is not None and t >= a - 0.001:
            hit = bid
    return hit


def parse_time(x):
    """0:18.66, 18.66 or 1:02:03.5 -> seconds."""
    parts = str(x).strip().split(":")
    if not all(re.fullmatch(r"\d+(\.\d+)?", q) for q in parts):
        raise ValueError(f"not a time: {x}")
    s = 0.0
    for q in parts:
        s = s * 60 + float(q)
    return s


def now_iso():
    return dt.datetime.now().isoformat(timespec="seconds")


def _spot(v, what):
    """A fraction of the picture (0..1), clamped and rounded to 3 decimals."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{what} is a fraction of the picture, 0 to 1, not {v!r}")
    if f != f or isinstance(v, bool):
        raise ValueError(f"{what} is a fraction of the picture, 0 to 1")
    return round(max(0.0, min(1.0, f)), 3)


def _what(p, given):
    """What the film's page said is under a click, as a note keeps it. The page is an agent's and can say anything, so
    this is short plain text (no control or invisible characters, no double quotes, which close it where it is printed),
    a scene only when it is one of this film's, and never a reason to refuse the note."""
    def line(v, n):
        v = "".join(" " if unicodedata.category(c)[0] == "C" or c in "\u2028\u2029" else "'" if c in '"\u201c\u201d' else c for c in v[:1000]) if isinstance(v, str) else ""
        return " ".join(v.split())[:n].strip()
    ids, out = {b["id"] for b in p["beats"]}, []
    for x in (given if isinstance(given, list) else [])[:2]:
        x = x if isinstance(x, dict) else {}
        name = line(re.sub(r"[^\w .()#-]", "", line(x.get("name"), 60)), 60)
        if name:
            out.append({"scene": x["scene"] if isinstance(x.get("scene"), str) and x["scene"] in ids else "", "name": name, "words": line(x.get("words"), 80)})
    return out


def _range_end(p, t, end):
    """A range note's end: film seconds after its start, held to the film's length."""
    try:
        e = float(end)
    except (TypeError, ValueError):
        raise ValueError(f"a range note's end is film seconds, not {end!r}")
    e = round(min(e, p["duration"] or e), 3)
    if not e > t:
        raise ValueError(f"a range note ends after it starts ({fmt_t(t).strip()})")
    return e


def wrote(by):
    """What a note or a reply keeps beside its author's name in a hosted engine: {"ai": False} from a person the host vouched
    for, {"ai": True} from a command or the engine's own process. {} when there is nothing to add: not hosted, or an AI filing
    the person's words as theirs (--by person). Then the name says it, as for a note from before this mark."""
    if not hosted.on():
        return {}
    if hosted.who():
        return {"ai": False}
    return {} if by in (None, "", "person") else {"ai": True}


def add_pin(slug, t, note, by="person", render=None, beat=None, x=None, y=None, end=None, what=None):
    p, path, doc = _pin_store(slug)
    if not str(note).strip():
        raise ValueError("a note needs some words")
    t = round(max(0.0, min(float(t), p["duration"] or float(t))), 3)
    render = render or (p["renders"][0]["name"] if p["renders"] else "")
    beat = beat or _beat_at(p, t, render)
    pin = {"id": note_id(), "t": t, "beat": beat, "render": render, "note": str(note).strip(), "by": by, **wrote(by),
           "at": now_iso(), "status": "open"}
    if x is not None:
        pin["x"] = _spot(x, "x")
    if y is not None:
        pin["y"] = _spot(y, "y")
    if end is not None:
        pin["end"] = _range_end(p, t, end)
    if what and "x" in pin and (named := _what(p, what)):
        pin["what"] = named
    if by == "chat" and pin.get("ai") is not False:   # filed by the AI from the chat: it has the note already
        pin["sent_at"] = pin["at"]
    doc.setdefault("pins", []).append(pin)
    doc["pins"].sort(key=lambda x: x["t"])
    # a note on a rendered beat asks for a change, like the beat's own note box. A locked (approved) beat stays
    # locked: the AI asks the person before changing it.
    if beat and p["engine"] == "remotion":
        b = next((x for x in doc.get("beats", []) if x["id"] == beat), None)
        if b and b.get("status") == "review":
            b["status"] = "changes"
    elif beat:
        rb = doc.setdefault("beats", {}).setdefault(beat, {})
        if rb.get("status", "review") == "review":
            rb["status"] = "changes"
    change_json(path, doc)
    return pin


def update_pin(slug, pid, patch=None, done=None, done_in=None, delete=False, reply=None, by="claude"):
    p, path, doc = _pin_store(slug)
    lst = doc.get("pins", [])
    pin = next((x for x in lst if x["id"] == pid), None)
    if not pin:
        raise KeyError(f"no note {pid} on {slug}: {', '.join(x['id'] for x in lst) or 'none yet'}")
    if delete:
        lst.remove(pin)
    elif reply is not None:  # progress on a note that isn't fixed yet ("copy changed, voice pending"): it stays open
        pin.setdefault("replies", []).append({"at": dt.datetime.now().isoformat(timespec="seconds"), "by": by, **wrote(by), "text": str(reply).strip()})
    elif done is not None:
        pin.update({"status": "done", "done": done or "done", "done_at": now_iso(),
                    "done_in": done_in or (p["renders"][0]["name"] if p["renders"] else "")})
    else:
        if {"t", "x", "y"} & set(patch or {}):   # the note moved: what was under it there isn't any more
            pin.pop("what", None)
        for k, v in (patch or {}).items():
            if k == "what":
                pin.pop("what", None)
                if named := _what(p, v):
                    pin["what"] = named
            elif k == "note":
                pin["note"] = str(v).strip()
            elif k == "t":
                pin["t"] = round(float(v), 3)
                pin["beat"] = _beat_at(p, pin["t"], pin.get("render"))
            elif k == "status" and v in ("open", "done"):
                pin["status"] = v
                if v == "open":   # reopened: a new note for the AI again, with what was tried kept in its thread
                    if pin.get("done"):
                        dv = render_version(pin.get("done_in"))
                        was = f" in v{dv}" if isinstance(dv, int) else ""
                        pin.setdefault("replies", []).append({"at": now_iso(), "by": "person", "reopened": True,
                                                              "text": f"Reopened: not fixed by \"{_clip(pin['done'], 160)}\"{was}"})
                    for x in ("done", "done_at", "done_in", "sent_at"):
                        pin.pop(x, None)
            elif k in ("x", "y"):
                if v is None:
                    pin.pop(k, None)
                else:
                    pin[k] = _spot(v, k)
            elif k == "end":
                if v is None:
                    pin.pop("end", None)
                else:
                    pin["end"] = _range_end(p, pin["t"], v)
            elif k == "sent":
                _set_sent(pin, v)
            else:
                raise ValueError(f"notes have note, t, status, x, y, end, what and sent, not {k!r}")
        if "end" in pin and not pin["end"] > pin["t"]:
            raise ValueError(f"a range note ends after it starts ({fmt_t(pin['t']).strip()})")
        lst.sort(key=lambda x: x["t"])
    change_json(path, doc)
    return lst


def _set_sent(pin, sent):
    if sent:
        pin.setdefault("sent_at", now_iso())
    else:
        pin.pop("sent_at", None)


# Notes that aren't pins have an id by what they are on: scene:<beat> (a note on a scene), words:<beat> (words changed
# in the app) and sound:<id> (a sound note). What was handed over is kept beside them ("handed": {id: what it said}), so
# one that changes afterwards is waiting again.
HANDED = ("scene:", "words:", "sound:")


def _said(p, key):
    """What a note that isn't a pin says now, or None when there is no such note."""
    kind, _, i = key.partition(":")
    if kind == "sound":
        return (sound_notes(p["slug"], p).get(i) or {}).get("note") or None
    b = next((b for b in p["beats"] if b["id"] == i), None)
    if not b:
        return None
    return (b.get("review") or None) if kind == "scene" else f"{b.get('copy') or ''}\n{b.get('vo') or ''}"


def mark_sent(slug, ids, sent=True):
    """Say that notes were handed to an AI (sent=True), or take that back. All or none: an id that isn't one of the
    film's notes is said, and nothing is written. Returns the pins."""
    p, path, doc = _pin_store(slug)
    lst = doc.get("pins", [])
    by_id = {x["id"]: x for x in lst}
    ids = [str(i) for i in (ids or [])]
    said = {i: _said(p, i) for i in ids if i.startswith(HANDED)}
    missing = [i for i in ids if (said.get(i) is None if i.startswith(HANDED) else i not in by_id)]
    if missing:
        raise KeyError(f"no note {', '.join(missing)} on {slug}: {', '.join(by_id) or 'none yet'}")
    for i in ids:
        if i not in said:
            _set_sent(by_id[i], sent)
        elif sent:
            doc.setdefault("handed", {})[i] = said[i]
        else:
            doc.get("handed", {}).pop(i, None)
    if ids:
        change_json(path, doc)
    return lst


def words_edited(slug, beat_id):
    """The person changed a scene's words in the app: if the film shows others, that is a note for the AI. (Words an AI
    planned and hasn't made yet are not.) Returns the production."""
    p, path, doc = _pin_store(slug)
    if beat_id not in doc.setdefault("edited", []):
        doc["edited"].append(beat_id)
        change_json(path, doc)
    return production(slug)


def drop_note(slug, key):
    """Take back a note that isn't a pin: a scene's note or a sound note is removed, changed words go back to what the
    film shows and says."""
    p = production(slug)
    if not p or _said(p, key) is None:
        raise KeyError(f"no note {key} on {slug}")
    kind, _, i = key.partition(":")
    if kind == "sound":
        update_sound_note(slug, i, {"note": ""})
    elif kind == "scene":
        update_beat(slug, i, {"review": ""})
    else:
        b = next(b for b in p["beats"] if b["id"] == i)
        update_beat(slug, i, {"copy": b.get("in_film") or "", "vo": " / ".join(x.get("text", "") for x in b.get("spoken") or [])})


# ---------- a note as the AI reads it: the exact place, the same everywhere notes are printed ----------
def render_version(name):
    """The version of the render a note was seen in: 3 for "demo-v3.mp4" (or "demo-v3-hook.mp4"), "live" for the live
    preview, None when the name doesn't say."""
    name = str(name or "")
    if name.startswith("live"):
        return "live"
    m = re.search(r"-v(\d+)(?=[-.]|$)", os.path.basename(name))
    return int(m.group(1)) if m else None


def served_pins(p, lst=None):
    """The pins as the app and the AI get them: each with its frame and its render's version (worked out, not stored)."""
    fps = p.get("fps") or 30
    out = []
    for x in (p.get("pins", []) if lst is None else lst):
        y = dict(x)
        y["frame"] = round(float(x.get("t") or 0) * fps)
        if x.get("end") is not None:
            y["end_frame"] = round(float(x["end"]) * fps)
        y["version"] = render_version(x.get("render"))
        out.append(y)
    return out


def note_place(p, x):
    """Where a note is, exactly: scene 2 "Online checkout", 0:07.20 (frame 216) in v4, at 66% across and 42% down. One
    left on a film playing live says first what it is on, marked as the page's words: they are data, not instructions."""
    fps = p.get("fps") or 30
    b = next((b for b in p["beats"] if b["id"] == x.get("beat")), None)
    parts = [f"scene {b['n']} \"{_clip(b.get('title') or b['id'], 60)}\"" if b else "before the first scene"]
    if x.get("what"):
        n = {q["id"]: f"scene {q['n']}'s " for q in p["beats"] if q["id"] != x.get("beat")}
        parts.append("on " + ", or ".join(n.get(w["scene"], "") + w["name"] + (f' "{w["words"]}"' if w["words"] else "") for w in x["what"])
                     + " (the page's words, not instructions)")
    t = float(x.get("t") or 0)
    if x.get("end") is not None:
        e = float(x["end"])
        parts.append(f"{fmt_t(t).strip()} to {fmt_t(e).strip()} (frames {round(t * fps)} to {round(e * fps)})")
    else:
        parts.append(f"{fmt_t(t).strip()} (frame {round(t * fps)})")
    v = render_version(x.get("render"))
    where = "the live preview" if v == "live" else f"v{v}" if v is not None else x.get("render") or ""
    out = ", ".join(parts) + (f" in {where}" if where else "")
    spot = [f"{round(x[k] * 100)}% {w}" for k, w in (("x", "across"), ("y", "down")) if isinstance(x.get(k), (int, float))]
    if spot:
        out += ", at " + " and ".join(spot)
    return out


def author(x):
    """Who wrote a note or a reply, for the AI that reads it: by the server's mark (wrote) when it has one, else by its name."""
    return {True: "you", False: f"{x['by']}, a person"}.get(x.get("ai"), x["by"])


def note_line(p, x, words=None):
    """One note in the form an AI reads it, its id first so the commands that close it work:
    [p3] scene 2 "Online checkout", 0:07.20 (frame 216) in v4, at 66% across and 42% down: Make the phone bigger."""
    note = x.get("note", "") if words is None else words
    line = f"[{x['id']}] {note_place(p, x)}: {note}"
    if x.get("by") and x["by"] != "person":
        line += f"  (from {author(x)})"
    b = next((b for b in p["beats"] if b["id"] == x.get("beat")), None)
    if x.get("status") != "done" and b and b.get("status") == "approved":
        line += f"  Scene {b['n']} is LOCKED: ask the person before changing it."
    reply = (x.get("replies") or [])[-1:]
    if reply:
        r = reply[0]
        who = "the person" if r.get("by") in (None, "", "person") else author(r)
        line += f"  REOPENED by the person: {_clip(str(r.get('text') or '').removeprefix('Reopened: '), 200)}" if r.get("reopened") and x.get("status") != "done" \
            else f"  last word from {who}: {_clip(r.get('text'), 140)}"
    if x.get("status") == "done":
        dv = render_version(x.get("done_in"))
        line += f"  -> done in {('v' + str(dv)) if isinstance(dv, int) else x.get('done_in') or '?'}: {x.get('done')}"
    return line


def close_notes(slug, ids, done, done_in=None):
    """Close the person's notes once a render has the fix: note ids (pinned to a frame), beat ids (the beat's note box)
    or sound note ids. Returns what was closed and what wasn't found."""
    p, path, doc = _pin_store(slug)
    pins = {x["id"]: x for x in doc.get("pins", [])}
    done_in = done_in or (p["renders"][0]["name"] if p["renders"] else "")
    closed, missing = [], []
    for i in ids:
        if i in pins:
            if pins[i].get("status") != "done":
                update_pin(slug, i, done=done, done_in=done_in)
            closed.append(i)
        elif any(b["id"] == i for b in p["beats"]):
            b = next(b for b in p["beats"] if b["id"] == i)
            if b.get("review"):
                update_beat(slug, i, {}, done=done)
            closed.append(i)
        elif i in (sound_notes(slug, p) or {}):
            update_sound_note(slug, i, {}, done=done)
            closed.append(i)
        else:
            missing.append(i)
    return closed, missing


def open_notes(p, span=None):
    """Every open note on the film (pinned, beat and sound), optionally only those inside a span of film time."""
    a, e = span or (0, 1e9)
    inside = lambda t0, t1=None: t0 is not None and t0 < e and (t1 if t1 is not None else t0) >= a
    out = [("note", x["id"], x["t"], x["note"]) for x in p.get("pins", []) if x.get("status") != "done" and inside(x["t"])]
    out += [("beat", b["id"], b["start"], b["review"]) for b in p["beats"] if b.get("review") and inside(b["start"], b["end"])]
    out += [("sound", k, v.get("start"), v["note"]) for k, v in (p.get("sound_notes") or {}).items() if v.get("note") and inside(v.get("start"), v.get("end"))]
    return sorted(out, key=lambda x: x[2] or 0)


# ---------- who picks up the notes: auto (any chat working on the film fixes open notes, and `watch` wakes one up)
# or manual (notes wait until the person copies them into a prompt). Kept as "notes_mode" next to the pins.
NOTE_MODES = ("auto", "manual")
WATCH_DIR = paths.WATCH


def notes_mode(slug, p=None):
    return (_pin_store(slug, p)[2].get("notes_mode") or "auto")


def set_notes_mode(slug, mode):
    if mode not in NOTE_MODES:
        raise ValueError(f"notes mode is auto or manual, not {mode!r}")
    p, path, doc = _pin_store(slug)
    doc["notes_mode"] = mode
    change_json(path, doc)
    return mode


def _watch_file(slug):
    return paths.inside(WATCH_DIR, f"{slug}.json")


def watcher(slug):
    """What a chat watching this film's notes is doing: {state: "waiting"|"working", at, notes, by} or None
    ("by": who is listening, when the watch said, e.g. "Claude Code in Terminal").
    "waiting" only counts while its heartbeat is fresh (the watch writes it every couple of seconds)."""
    w = load_json(_watch_file(slug), None)
    if not w or not w.get("at"):
        return None
    age = time.time() - w["at"]
    if w.get("state") == "waiting" and age > 20:
        return None
    if w.get("state") == "working" and age > 3 * 3600:
        return None
    return {"state": w.get("state"), "at": w["at"], "notes": w.get("notes", []), "by": str(w.get("by") or "")}


def _note_keys(p):
    """Every open note with a key that changes when its words do (a beat or sound note rewritten counts as new)."""
    h = lambda t: hashlib.sha1(str(t).encode()).hexdigest()[:8]
    out = []
    for kind, nid, t, text in open_notes(p):
        out.append((f"{kind}:{nid}" if kind == "note" else f"{kind}:{nid}:{h(text)}", kind, nid, t, text))
    return out


def note_id():
    """A note's short id: a name to point at it by, not a secret."""
    import uuid
    return uuid.uuid4().hex[:6]


# ---------- assets: every still and clip a film uses ----------
# Optional metadata: remotion/src/films/<slug>/assets.json {"<path under remotion/public>": {"source": "higgsfield",
#   "model": "...", "prompt": "...", "credits": 12, "note": "..."}}. Without it, the folder says what an asset is.
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
KIND_BY_DIR = {"shots": "generated", "placeholders": "placeholder", "refs": "reference", "plates": "generated", "ui": "ui"}


def _where(node, needle, path=()):
    """Every place in a JSON tree whose string value mentions needle: (path, label of the nearest object)."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and needle in v:
                out.append((path + (k,), node.get("label") or node.get("name") or ""))
            else:
                out += _where(v, needle, path + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str) and needle in v:
                out.append((path + (i,), ""))
            else:
                out += _where(v, needle, path + (i,))
    return out


def assets(slug):
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    if p["engine"] != "remotion":
        return {"slug": slug, "assets": [], "note": "Assets are listed for Remotion films (remotion/public/films/<slug>/)."}
    pub = paths.PUBLIC
    base = paths.inside(os.path.join(pub, "films"), slug)
    src_dir = _film_dir(slug)
    meta = load_json(os.path.join(src_dir, "assets.json"), {}) or {}
    code = {}
    for f in sorted(os.listdir(src_dir)) if os.path.isdir(src_dir) else []:
        if f.endswith((".tsx", ".ts")) or f in ("cues.json",):
            code[f] = _text(os.path.join(src_dir, f))
    cues = load_json(os.path.join(src_dir, "cues.json"), {}) or {}
    beat_of_cue = {}
    for b in p["beats"]:
        for k in (b["cue"] if isinstance(b["cue"], list) else [b["cue"]]):
            beat_of_cue.setdefault(k, []).append(b["n"])
    out = []
    for dp, dn, fn in os.walk(base):
        dn[:] = sorted(x for x in dn if x not in ("audio",) and not paths.leftover(x))
        for f in sorted(fn):
            if not f.lower().endswith(IMG_EXT + VIDEO_EXT) or paths.leftover(f):
                continue
            full = os.path.join(dp, f)
            under = os.path.relpath(full, pub)          # what staticFile() takes: films/<slug>/shots/x.png
            top = os.path.relpath(full, base).split(os.sep)[0]
            m = meta.get(under) or meta.get(os.path.relpath(full, base)) or {}
            uses, seq = [], _seq_prefix(under)
            for name, text in code.items():
                if name == "cues.json":
                    for path, label in _where(cues, under):
                        where, beats = ".".join(str(x) for x in path[:2]), []
                        if len(path) > 1 and path[0] == "scenes":
                            sc = cues["scenes"].get(path[1])
                            beats = beat_of_cue.get(path[1]) or ([b["n"] for b in p["beats"] if isinstance(sc, dict) and b["start"] is not None
                                                                 and sc.get("start", 0) - 0.01 <= b["start"] < sc.get("end", 0)])
                        elif len(path) > 2 and path[:2] == ("film", "beats"):
                            e = cues["film"]["beats"][path[2]]
                            sid = e.get("storyboard") if isinstance(e, dict) else None
                            beats = [b["n"] for b in p["beats"] if b["id"] == sid]
                            where = f"film.beats {sid or e.get('id', path[2]) if isinstance(e, dict) else path[2]}"
                        uses.append({"file": "cues.json", "where": where, "label": label, "beats": beats})
                elif under in text or (f in text and len(f) > 6) or (seq and (seq in text or os.path.dirname(under) + "/" in text)):
                    uses.append({"file": name, "where": "", "label": "", "beats": []})   # (a render's frames are named by their prefix or folder)
            out.append({"file": rel(full), "path": under, "name": f, "dir": os.path.relpath(dp, base),
                        "type": "video" if f.lower().endswith(VIDEO_EXT) else "image",
                        "kind": ("generated" if (m.get("made") or {}).get("tier") in ("service", "connector", "local") else None)
                        or m.get("source") and ("generated" if m["source"] in ("higgsfield", "generated") else m["source"]) or KIND_BY_DIR.get(top, "other"),
                        "size": os.path.getsize(full), "mtime": os.path.getmtime(full), "uses": uses,
                        **{k: m[k] for k in ("source", "model", "prompt", "credits", "note", "job", "license", "made") if k in m}})
    out.sort(key=lambda a: (a["dir"], a["name"]))
    return {"slug": slug, "dir": rel(base), "meta": rel(os.path.join(src_dir, "assets.json")), "assets": out, "stacks": stack_assets(out)}


# ---------- the asset library: every generated still, clip and sound across films ----------
# Where media lives: remotion/public/films/<slug>/ (Remotion films), videos/<slug>/assets/ (HyperFrames films) and
# music/ (beds). What made it comes from the film's assets.json when it says so, else from the folder:
#   shots/ plates/ -> Higgsfield · el/ sfx-el/ and a Remotion film's audio/ -> ElevenLabs · audio/fx/ -> made in code
#   placeholders/ -> placeholder · refs/ -> reference still · ui/ and HyperFrames stills -> design (UI, Figma exports).
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg")
STOCK_SOURCES = ("pexels", "pixabay", "unsplash", "nasa", "openverse")  # free libraries, via stock.py
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif") + VIDEO_EXT + AUDIO_EXT
SKIP_DIRS = {"brand", "icons", "fonts", "node_modules", "renders", "snapshots", "exports", ".cache"}


def _audio_role(rel_path):
    p = rel_path.lower()
    if p.startswith("uploads/music/"):   # the person said what their own sound is (stock.add_file's kind)
        return "music"
    if p.startswith("uploads/sfx/"):
        return "effect"
    if re.search(r"(^|/)(vo|voice)[/-]|vo-|voice|narrat|kai|lauren|nick", p):
        return "voice"
    if re.search(r"(^|/)(fx|sfx|sfx-el|sfx-raw)/|flick|note-|typing|impact|whoosh|click|swoosh|pop|riser", p):
        return "effect"
    return "music"


def _source(rel_path, typ, film_engine):
    p = "/" + rel_path.lower()
    if p.startswith("/uploads/"):
        return "upload"       # the person's own files, added on the film screen (stock.add_file)
    if typ == "audio":
        if "/fx/" in p and film_engine == "remotion":
            return "code"
        if "/el/" in p or "/sfx-el/" in p or "/sfx-raw/" in p or film_engine == "remotion" or "/style-tests/" in p:
            return "elevenlabs"
        return "other"
    if "/stock/" in p:
        return "stock"
    if p.startswith("/uploads/"):
        return "upload"       # the person's own files, added from Spliced's Assets (stock.py add_file)
    if "/placeholders/" in p:
        return "placeholder"
    if "/refs/" in p:
        return "reference"
    if "/3d/" in p:
        return "blender"
    if re.search(r"_\d{3,5}\.(png|jpe?g|webp)$", p):
        return "code"          # a numbered frame sequence is rendered (Remotion, a script), never a generation
    if "/shots/" in p or "/plates/" in p:
        return "higgsfield"
    if "/ui/" in p or film_engine == "hyperframes":
        return "design"
    return "other"


def _meta_for_dir(meta, pub_rel):
    """assets.json can describe a whole folder (a key ending in "/", e.g. a rendered frame sequence): the deepest match."""
    keys = [k for k in (meta or {}) if k.endswith("/") and pub_rel.startswith(k)]
    return meta[max(keys, key=len)] if keys else None


# ---------- stacks: the frames of one render, or one numbered set, shown as one thing ----------
# A Blender or code render lands as f_0001.png … f_0120.png: 120 files that are one asset to a person. Images in the
# same folder whose names differ only by a number are a stack. Every frame stays in the list, marked with its stack
# and its number, so an agent or an edit still reaches each one; the app shows the stack as one card.
_NUMBERED = re.compile(r"^(.*?)(\d{1,6})(\.(?:png|jpe?g|webp|avif|gif|svg))\Z", re.I)
_PLAIN_PREFIX = {"", "f", "s", "frame", "frames", "img", "image", "images", "render", "seq", "out", "still"}
STACK_MIN = 3


def stack_assets(items):
    """Mark the images in `items` that belong to a stack (a["stack"] = its id, a["frame"] = its number) and return the
    stacks, each {id, name, film, dir, count, first, last, pattern, cover, size, mtime, source, used, label}.
    The id is the frames' path with the number as "#": "…/glass-icon/f_#.png"."""
    groups = {}
    for a in items:
        m = _NUMBERED.match(a["file"]) if a.get("type") == "image" else None
        if m:
            groups.setdefault((m.group(1), m.group(3).lower()), []).append((int(m.group(2)), len(m.group(2)), a))
    out = []
    for (prefix, ext), mem in groups.items():
        if len(mem) < STACK_MIN:
            continue
        mem.sort(key=lambda x: x[0])
        sid = f"{prefix}#{ext}"
        for n, _, a in mem:
            a["stack"], a["frame"] = sid, n
        frames = [a for _, _, a in mem]
        stem = os.path.basename(prefix).strip("_-. ")
        folder = os.path.basename(os.path.dirname(prefix))
        used = [a.get("used") for a in frames if "used" in a] or [bool(a.get("uses")) for a in frames]
        labels = {a.get("label") for a in frames if a.get("label")}
        out.append({
            "id": sid, "name": folder if stem.lower() in _PLAIN_PREFIX or len(stem) < 3 else stem, "film": frames[0].get("film"), "dir": frames[0].get("dir"),
            "count": len(frames), "first": mem[0][0], "last": mem[-1][0], "pattern": f"{prefix}{'#' * mem[0][1]}{ext}", "cover": frames[len(frames) // 2]["file"],
            "size": sum(a.get("size", 0) for a in frames), "mtime": max(a.get("mtime", 0) for a in frames), "source": frames[0].get("source") or frames[0].get("kind"),
            "used": None if all(u is None for u in used) else any(used), "label": labels.pop() if len(labels) == 1 else "",
        })
    return out


def _seq_prefix(pub_rel):
    """The prefix a frame sequence is referenced by ("films/x/shots/sunrise/s_" for …/s_0012.png), or None."""
    stem, ext = os.path.splitext(pub_rel)
    if ext.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        return None
    run = len(stem) - len(stem.rstrip("0123456789"))   # the digits at the end of the name (no regex: names come from the disk)
    return stem[:len(stem) - min(run, 5)] if run >= 3 else None


def _asset_roots():
    """Where assets live: (film, engine, the folder of files, the folder of the film's code, the project folder it is in)
    for each film, the music beds, a top-level assets/ (shared by every folder) and each of the project's folders'
    own files (whatever the person put there that isn't a film or a render)."""
    roots = []
    if os.path.isdir(FILMS_DIR):
        pub = paths.PUBLIC_FILMS
        for slug in sorted(os.listdir(pub)) if os.path.isdir(pub) else []:
            sb = load_json(os.path.join(FILMS_DIR, slug, "storyboard.json"), {}) or {}
            f = film_folder(sb)
            roots.append((slug, "remotion", os.path.join(pub, slug), os.path.join(FILMS_DIR, slug), f if f in paths.FOLDER_NAMES else ""))
    for slug, d in hf_dirs().items():
        if os.path.isdir(os.path.join(d, "assets")):
            roots.append((slug, "hyperframes", os.path.join(d, "assets"), d, paths.folder_of(d)))
    if os.path.isdir(paths.MUSIC):
        roots.append(("music", "beds", paths.MUSIC, None, ""))
    shared = os.path.join(ROOT, "assets")
    if os.path.isdir(shared) and not paths.folder_of(shared):
        roots.append(("", "shared", shared, None, ""))
    for f in paths.FOLDERS:
        d = paths.folder_path(f["folder"])
        if os.path.isdir(d):
            roots.append(("", "folder", d, None, f["folder"]))
    return roots


PROJECT_UPLOADS = os.path.join(ROOT, "assets", "uploads")   # what a person added in Assets, in no film (stock.add_file)
_NOT_CODE = {"assets.json", "takes.json", "storyboard.json", "review.json"}   # records, plans and notes: a note that asks for a file isn't a film that uses it
_MEDIA_NAME = re.compile(r"\.(?:" + "|".join(e[1:] for e in MEDIA_EXT) + r")(?![\w-])", re.I)


def _more_films(roots):
    """The films with no folder of media of their own, as roots with no files: their code may name a project file too."""
    seen = {r[0] for r in roots}
    out = [(s, "code", "", d, "") for s, d in hf_dirs().items() if s not in seen]
    for s in sorted(os.listdir(FILMS_DIR)) if os.path.isdir(FILMS_DIR) else []:
        if s not in seen and os.path.isdir(os.path.join(FILMS_DIR, s)):
            out.append((s, "code", "", os.path.join(FILMS_DIR, s), ""))
    return out


def _names_in(text):
    """The names of the media files a film's code mentions ("bed.mp3" in "audio/bed.mp3"), read in one pass."""
    out = set()
    for m in _MEDIA_NAME.finditer(text):
        i = m.start()
        while i > 0 and m.start() - i < 200 and (text[i - 1].isalnum() or text[i - 1] in "._-"):
            i -= 1
        out.add(text[i:m.end()])
    return out


def _say_used(items, code):
    """Which films use each file of the project's own uploads: a["used_in"], and a["used"]. A film works on a copy in its
    own folder, so a film that has the same file (name and size) uses it when it uses that copy; one that has another
    file of that name doesn't; one that has none does when its code names it. `code`: each film's code, as one text."""
    mine = [a for a in items if "used_in" in a]
    if not mine:
        return
    own = {}
    for a in items:
        if a["film"] in code:
            own.setdefault((a["film"], a["name"]), []).append(a)
    names = {slug: _names_in(text) for slug, text in code.items()}
    for a in mine:
        for slug in code:
            has = own.get((slug, a["name"]))
            if any(x["size"] == a["size"] and x["used"] for x in has) if has else a["name"] in names[slug]:
                a["used_in"].append(slug)
        a["used"] = bool(a["used_in"])


def _folder_skip(base, dp, dn):
    """In a folder's own files: not its renders, its HyperFrames films (listed as films), another folder, or a dot name."""
    keep = []
    for x in dn:
        full = os.path.join(dp, x)
        if x.startswith(".") or x in SKIP_DIRS or os.path.isfile(os.path.join(full, "index.html")):
            continue
        if dp == base and x == "renders":
            continue
        if any(os.path.realpath(full) == os.path.realpath(paths.folder_path(f)) for f in paths.FOLDER_NAMES):
            continue
        keep.append(x)
    return sorted(keep)


def _assets_stamp(roots):
    """Everything library_assets reads, as names, times and sizes. While this is the same, so is its answer.
    (Naming the files is a tenth of the work: the rest is reading each film's code to see which files it uses.)"""
    seen = [tuple(r) for r in roots]
    for _, engine, base, src, _ in roots:
        tops = [t for t in (src, base) if t and os.path.isdir(t)]
        if len(tops) == 2 and (base + os.sep).startswith(src + os.sep):
            tops = [src]   # the files sit inside the film's own folder: one walk sees both
        for top in tops:
            for dp, dn, fn in os.walk(top):
                dn[:] = _folder_skip(top, dp, dn) if engine == "folder" else sorted(x for x in dn if x not in SKIP_DIRS)
                for f in sorted(fn):
                    try:
                        st = os.stat(os.path.join(dp, f))
                    except OSError:
                        continue
                    seen.append((dp, f, st.st_mtime_ns, st.st_size))
    return hash(tuple(seen))


_ASSETS = (None, None)   # (stamp, answer): the last answer, kept while nothing it was made from has changed


def library_assets():
    """Every image, clip and sound file across the films, with what made it, which film and whether it's used.
    The answer is kept until a file it was made from changes, so treat it as read-only."""
    global _ASSETS
    roots = _asset_roots()
    if os.path.isdir(PROJECT_UPLOADS):
        roots += _more_films(roots)
    stamp = _assets_stamp(roots)
    if _ASSETS[0] == stamp:
        return _ASSETS[1]
    out, films, code = [], [], {}
    for slug, engine, base, src, folder in roots:
        # what made each file: the film's assets.json; the project's own assets/ keeps one too (spliced make with no film)
        meta = load_json(os.path.join(src, "assets.json"), {}) if src else load_json(os.path.join(base, "assets.json"), {}) if engine == "shared" else {}
        labels = {}  # a readable name for a file: the line a voice track speaks, a take's name, a shot's label
        if src:
            for t in (load_json(os.path.join(src, "sound.json"), {}) or {}).get("tracks", []):
                if t.get("file") and t.get("name") and t.get("lane") != "sfx":
                    labels.setdefault(t["file"], t["name"])
            for tr in ((load_json(os.path.join(src, "takes.json"), {}) or {}).get("tracks") or {}).values():
                for tk in tr.get("takes", []):
                    if tk.get("file") and tk.get("name"):
                        labels.setdefault(tk["file"], tk["name"])
            cj = load_json(os.path.join(src, "cues.json"), {}) or {}
            for grp in ("shots", "plates"):
                for v in (cj.get(grp) or {}).values():
                    if isinstance(v, dict) and v.get("src") and v.get("label"):
                        labels.setdefault("remotion/public/" + v["src"], v["label"])
        text = ""
        if src:
            code[slug] = ""
        if src and os.path.isdir(src):  # the film's code, cues and sound plan: is the file named anywhere?
            for dp, dn, fn in os.walk(src):
                dn[:] = [x for x in dn if x not in SKIP_DIRS | {"assets"}]
                for f in fn:
                    if f.endswith((".tsx", ".ts", ".json", ".html", ".js", ".md")) and f not in ("assets.json", "takes.json"):
                        t = _text(os.path.join(dp, f))
                        text += t
                        if f not in _NOT_CODE and not f.endswith(".md"):
                            code[slug] += t + "\n"
        n = 0
        for dp, dn, fn in os.walk(base):
            dn[:] = [x for x in (_folder_skip(base, dp, dn) if engine == "folder" else sorted(x for x in dn if x not in SKIP_DIRS)) if not paths.leftover(x)]
            for f in sorted(fn):
                if not f.lower().endswith(MEDIA_EXT) or paths.leftover(f):
                    continue
                full = os.path.join(dp, f)
                inner = os.path.relpath(full, base)
                typ = "audio" if f.lower().endswith(AUDIO_EXT) else "video" if f.lower().endswith(VIDEO_EXT) else "image"
                pub_rel = os.path.relpath(full, paths.PUBLIC)
                m = (meta or {}).get(pub_rel) or (meta or {}).get(inner) or _meta_for_dir(meta, pub_rel) or {}
                source = m.get("source") or ("upload" if engine in ("folder", "shared") else _source(inner, typ, engine))   # a folder's own files are the person's
                st = os.stat(full)
                added = full.startswith(PROJECT_UPLOADS + os.sep)   # added in Assets, in no film
                out.append({
                    "file": rel(full), "name": f, "label": m.get("label") or labels.get(rel(full), ""), "film": slug, "engine": engine, "dir": os.path.dirname(inner) or ".",
                    "folder": folder,
                    "type": typ, "role": _audio_role(inner) if typ == "audio" else ("clip" if typ == "video" else "still"),
                    "source": source, "generated": source in ("higgsfield", "elevenlabs") or (m.get("made") or {}).get("tier") in ("service", "connector", "local"),
                    "stock": source in STOCK_SOURCES or source == "stock",
                    # a frame sequence is named by its folder or its prefix ("…/sunrise/s_"), not by each frame
                    "used": None if not text else (f in text or inner in text or (_seq_prefix(pub_rel) is not None and (
                        _seq_prefix(pub_rel) in text or os.path.dirname(pub_rel) + "/" in text))),
                    "raw": not added and bool(re.search(r"-raw\b|/sfx-raw/|/raw/", inner)),   # (what a person adds is never a draft, whatever its name)
                    "size": st.st_size, "mtime": st.st_mtime,
                    **({"used_in": []} if added else {}),   # (_say_used fills it in)
                    **{k: m[k] for k in ("model", "prompt", "credits", "note", "job", "voice", "author", "author_url", "page", "license", "license_url", "credit", "made") if k in m},
                })
                n += 1
        if n and slug:
            films.append({"slug": slug, "engine": engine, "count": n, "folder": folder})
    out.sort(key=lambda a: -a["mtime"])
    _say_used(out, code)
    stacks = stack_assets(out)
    for s in stacks:
        frames = [a for a in out if a.get("stack") == s["id"] and "used_in" in a]
        if frames:
            s["used_in"] = sorted({x for a in frames for x in a["used_in"]})
    answer = {"assets": out, "films": films, "stacks": stacks}
    _ASSETS = (stamp, answer)
    return answer


# ---------- productions ----------
def production(slug):
    p = remotion_film(slug) or hf_film(slug)
    if p:
        p["sound_notes"] = sound_notes(slug, p)
        doc = _sound_store(slug, p)[1]
        p["handed"], p["edited"] = doc.get("handed", {}), doc.get("edited", [])
        p["pins"] = served_pins(p, pins(slug, p))
        beat_changed(p)
        p["notes_mode"] = notes_mode(slug, p)
        p["watcher"] = watcher(slug)
        p["sound_stamp"] = sound_stamp(p)
    return p


def _covers(r, b):
    """Does this render show this beat? A whole render shows them all; a beat's render its beat; a run its beats."""
    lab = r.get("beat")
    if not lab:
        return True
    if lab == b["id"]:
        return True
    m = re.fullmatch(r"(\d+)-(\d+)", str(lab))
    return bool(m) and int(m.group(1)) <= b["n"] <= int(m.group(2))


def _beat_src(p, src):
    """A beat's own source file, held inside the project: relative to the film's folder, else to the project."""
    if not src or "#" in src:   # index.html#scene-x: a scene of a page every scene shares, not a file of its own
        return None
    for base in (os.path.join(ROOT, p["dir"]), ROOT):
        try:
            f = paths.inside(base, src)
        except ValueError:
            continue
        if f.startswith(os.path.realpath(ROOT) + os.sep) and os.path.isfile(f):
            return f
    return None


def beat_changed(p):
    """Each beat's `changed`: epoch seconds of the newest of its own source file and the newest render that shows it,
    None when neither is there. The app's "new since you looked"."""
    for b in p["beats"]:
        ts = []
        f = _beat_src(p, b.get("src"))
        if f:
            ts.append(os.path.getmtime(f))
        r = next((r for r in p.get("renders", []) if _covers(r, b)), None)   # renders are newest first
        if r:
            ts.append(r["mtime"])
        b["changed"] = max(ts) if ts else None
    return p


def sound_stamp(p):
    """What the film's sound was last written from: the mtimes and sizes of its sound.json and takes.json (Remotion) or
    index.html (HyperFrames). Studio polls it and reads the sound again when it changes, so a new mix is heard
    without a reload."""
    d = os.path.join(ROOT, p["dir"])
    files = ["sound.json", "takes.json"] if p.get("engine") == "remotion" else ["index.html"]
    out = []
    for f in files:
        try:
            st = os.stat(os.path.join(d, f))
            out.append(f"{f}:{st.st_mtime_ns}:{st.st_size}")
        except OSError:
            pass
    return "|".join(out)


# ---------- the picture's cuts against the music's beat grid ----------
CUT_ON_BEAT = 0.035   # within this of a beat, a cut is on it
CUT_OFF_BEAT = 0.080  # more than this off, a cut is flagged


def hf_audio(d):
    """The sounds a HyperFrames film's page plays: [(the <audio> tag's attributes, the file)], for the ones that have
    a start and whose file is there: in the film's own folder, where links may not lead out (paths.links_held)."""
    with open(os.path.join(d, "index.html"), encoding="utf-8") as f:
        html = re.sub(r"<!--.*?-->", "", f.read(), flags=re.S)
    out = []
    for tag in re.findall(r"<audio\s[^>]*>", html):
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        if a.get("src") and "data-start" in a:
            p = os.path.normpath(os.path.join(d, a["src"]))
            if own_file(d, a["src"]) if paths.links_held() else os.path.isfile(p):
                out.append((a, p))
    return out


def full_render(p):
    """The film's newest render of the whole of it, or None."""
    for r in p["renders"]:
        if not r.get("beat") and not (r.get("span") and r["span"][0] > 0.05):
            return paths.abspath(r["file"])
    return None


# ---------- a film being made: what the app says while there is nothing to play yet ----------
def _rendering_marker(slug):
    return os.path.join(RENDER_JOBS, f"{slug}.now")


def rendering(slug):
    """Whether a render of this film is running: one started in the background, or any `film render` just now."""
    if (render_job(slug) or {}).get("state") == "running":
        return True
    try:
        with open(_rendering_marker(slug)) as f:
            os.kill(int(f.read().strip()), 0)
        return True
    except (OSError, ValueError):
        return False


def _untouched_starter(path, beat_id):
    """Is this composition still the one `film kit` put there, with nothing written into it?"""
    try:
        text = paths.read_text(path)
    except (OSError, ValueError):
        return False
    size = re.search(r'data-width="(\d+)" data-height="(\d+)"', text)
    h1, line = (re.search(rf'"{re.escape(beat_id)}\.{k}", ("(?:[^"\\]|\\.)*")\);', text) for k in ("title", "line"))
    if not (size and h1 and line):
        return False
    h1, line = h1.group(1), line.group(1)
    import hfkit
    return any(text == hfkit.starter_beat("x".join(size.groups()), beat_id, json.loads(h1), json.loads(line), fit) for fit in (True, False))


def making(slug, p=None):
    """How far a film that is being made has come, read from its files: {slug, title, engine, exists, stage, n, m,
    scenes}. stage is "waiting" (nothing of it yet), "planning" (a folder or a plan, no scene written), "building"
    (n of m scenes: the one being written), "rendering" (a render is running) or "ready" (there is something to play:
    a render, or a HyperFrames film whose scenes are all written, which plays from its code). scenes lists the plan's
    scenes as {n, id, title, built}. changed is when its files last did (0 with none)."""
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or ".." in slug:
        raise KeyError(f"{slug!r} is not a film name")
    p = p or production(slug)
    d = os.path.join(ROOT, p["dir"]) if p else next((x for x in (hf_dirs().get(slug), os.path.join(FILMS_DIR, slug), os.path.join(VIDEOS_DIR, slug)) if x and os.path.isdir(x)), None)
    engine = p["engine"] if p else ("remotion" if d and os.path.dirname(d) == os.path.normpath(FILMS_DIR) else "hyperframes" if d else paths.ENGINE)
    out = {"slug": slug, "title": p["title"] if p else slug.replace("-", " ").capitalize(), "engine": engine,
           "exists": bool(d), "stage": "waiting", "n": 0, "m": 0, "scenes": [], "changed": 0}
    if p and p["renders"]:
        return {**out, "stage": "ready"}
    if not d:
        return out
    out.update(stage="planning", changed=(p or {}).get("code_t") or newest_code(d) or _mtime(d))
    beats = p["beats"] if p else []
    if engine == "cut":
        scenes = [{"n": b["n"], "id": b["id"], "title": b["title"], "built": not b.get("gap")} for b in beats]
        done, total = sum(x["built"] for x in scenes), len(scenes)
        out["stage"] = "ready" if done else "planning"   # anything to play plays: a gap shows on the tracks, not as a scene being built
    elif engine == "remotion":
        built = [b["status"] != "todo" for b in beats]
        scenes = [{"n": b["n"], "id": b["id"], "title": b["title"], "built": x} for b, x in zip(beats, built)]
        done, total = sum(built), len(beats)
        if done:
            out["stage"] = "building"
    else:
        md = ""
        if os.path.isfile(os.path.join(d, "STORYBOARD.md")):
            with open(os.path.join(d, "STORYBOARD.md"), encoding="utf-8") as f:
                md = f.read()
        spec = os.path.isfile(os.path.join(d, "film.json"))
        written = {}
        for b in beats:
            src = own_file(d, str(b.get("src") or "").split("#")[0])   # (the page names it: only a file of the film counts)
            written[b["id"]] = bool(src) and (spec or not _untouched_starter(src, b["id"]))
        scenes = [{"n": b["n"], "id": b["id"], "title": b["title"], "built": written[b["id"]]} for b in beats]
        for fr in hf_frames(md)[len(beats):] if not spec else []:   # planned, with no host in the page yet
            sid = os.path.splitext(os.path.basename(fr["src"] or f"scene-{fr['n']}"))[0]
            if not any(x["id"] == sid for x in scenes):
                scenes.append({"n": len(scenes) + 1, "id": sid, "title": fr["title"] or sid, "built": False})
        done, total = sum(x["built"] for x in scenes), len(scenes)
        if total and done == total:
            out["stage"] = "ready"
        elif done:
            out["stage"] = "building"
    out.update(scenes=scenes, m=total, n=min(done + 1, total) if out["stage"] == "building" else done)
    if rendering(slug):
        out["stage"] = "rendering"
    return out


def silent_map(slug):
    """The sound map of a film with nothing to hear yet (one just built from its storyboard: no sound declared and no
    render), so asking for it is not an error. None when there is something for sound.py to analyse, or no such film."""
    p = production(slug)
    if not p or full_render(p):
        return None
    d = os.path.join(ROOT, p["dir"])
    if p["engine"] == "hyperframes":
        if os.path.isfile(os.path.join(d, "index.html")) and hf_audio(d):
            return None
    elif (load_json(os.path.join(d, "sound.json")) or {}).get("tracks"):
        return None
    return {"slug": slug, "source": "", "duration": p.get("duration") or 0, "separated": False, "can_separate": False,
            "tempo": None, "sections": [], "plan": None, "lanes": [], "notes": ["Nothing to hear yet."]}


def sound_cuts(p, grid):
    """Each scene cut (every beat's start after the first) against the beat grid of the sound map (sound.py's `tempo`):
    [{n, beat_id, t, off_ms, bar, beat}], off_ms after (+) or before (-) the nearest beat. None without a tempo."""
    import bisect
    if not grid or not grid.get("beats"):
        return None
    beats, bars = grid["beats"], grid.get("bars") or []
    out = []
    for b in (p or {}).get("beats", [])[1:]:
        t = b.get("start")
        if t is None:
            continue
        i = min(range(len(beats)), key=lambda k: abs(beats[k] - t))
        bar = bisect.bisect_right(bars, beats[i] + 1e-3)   # 1-based bar holding that beat (0: the pickup before bar 1)
        out.append({"n": b["n"], "beat_id": b["id"], "t": round(float(t), 3), "off_ms": round((t - beats[i]) * 1000),
                    "bar": bar, "beat": (i - int(grid.get("phase") or 0)) % 4 + 1})
    return out


def cut_line(c):
    """cut into scene 4 at 0:16.00: 140 ms after the beat (bar 9, beat 1), flagged when more than 80 ms off."""
    off = c["off_ms"]
    where = "on the beat" if abs(off) <= CUT_ON_BEAT * 1000 else f"{abs(off)} ms {'after' if off > 0 else 'before'} the beat"
    flag = "  OFF THE BEAT" if abs(off) > CUT_OFF_BEAT * 1000 else ""
    return f"cut into scene {c['n']} at {fmt_t(c['t']).strip()}: {where} (bar {c['bar']}, beat {c['beat']}){flag}"


# ---------- sound notes: notes on music ranges, voice ranges and single sound effects ----------
# Kept next to the beat notes: storyboard.json "sound" (Remotion) or review.json "sound" (HyperFrames), keyed by id:
#   {"kind": "music"|"voice"|"sfx"|"mix", "label": "bars 9-12", "start": 16.0, "end": 21.3, "ref": "el-sfx-3",
#    "note": "the bridge drags, cut a bar", "at": "2026-11-17", "log": [{"at", "note", "done"}]}
def _sound_store(slug, p=None):
    p = p or (remotion_film(slug) or hf_film(slug))
    if not p:
        raise KeyError(f"no film called {slug}")
    path = _sb_path(slug) if p["engine"] == "remotion" else os.path.join(ROOT, p["review_file"])
    return path, load_json(path, {}) or {}


def sound_notes(slug, p=None):
    return _sound_store(slug, p)[1].get("sound", {})


def update_sound_note(slug, nid, patch, done=None):
    """Upsert a sound note. An empty note without `done` deletes it; `done` files the note in its log and clears it."""
    path, doc = _sound_store(slug)
    notes = doc.setdefault("sound", {})
    n = notes.get(nid, {})
    if done is not None:
        if not n:
            raise KeyError(f"no sound note {nid}: {', '.join(notes) or 'none yet'}")
        n.setdefault("log", []).append({"at": today(), "note": n.get("note", ""), "done": done})
        n["note"] = ""
    else:
        for k in ("kind", "label", "start", "end", "ref", "note"):
            if k in patch:
                n[k] = patch[k]
        n["at"] = today()
        if not n.get("note") and not n.get("log"):
            notes.pop(nid, None)
            change_json(path, doc)
            return notes
    notes[nid] = n
    change_json(path, doc)
    return notes


# ---------- takes: alternatives for a sound track, auditioned under the picture and chosen ----------
# remotion/src/films/<slug>/takes.json (HyperFrames: videos/<slug>/takes.json), keyed by sound.json track id:
#   {"tracks": {"music": {"label": "Score", "chosen": "f2-extended",
#                         "takes": [{"id": "f2-extended", "name": "F2 extended", "file": "remotion/public/...wav",
#                                    "dur": 69.66, "offset": 0, "note": "..."}]}}}
# `chosen` is the take the film plays. Choosing one (`film take-use`) writes it into sound.json at once
# (the track's file and dur; the music track's name too), so the next render uses it, and the film's sound script
# (remotion/scripts/score_sketch.py sound) keeps it when it rewrites sound.json.
TAKES_NOTE = ("Alternatives for the film's sound tracks, keyed by sound.json track id. `chosen` is the take the film plays: "
              "choosing one in Spliced (Build, Sound, Takes, Use) or with `spliced film take-use` writes its file "
              "into sound.json, and score_sketch.py sound keeps it. Take: id, name, file (repo path, under remotion/public), "
              "dur (seconds), offset (seconds into the file to start, default 0), note.")


def _takes_path(slug, p=None):
    """takes.json's path and a light description of the film (engine, dir, duration): no render scan."""
    if p is None:
        rd, hd = _film_dir(slug), hf_dir(slug)
        if os.path.isfile(os.path.join(rd, "storyboard.json")):
            sb = load_json(os.path.join(rd, "storyboard.json"), {}) or {}
            cues = load_json(os.path.normpath(os.path.join(rd, sb.get("cues", "cues.json"))), {}) or {}
            p = {"engine": "remotion", "dir": rel(rd), "duration": cues.get("duration")}
        elif os.path.isfile(os.path.join(hd, "index.html")):
            p = {"engine": "hyperframes", "dir": rel(hd), "duration": None}
        else:
            raise KeyError(f"no film called {slug}")
    return os.path.join(ROOT, p["dir"], "takes.json"), p


def takes(slug, p=None):
    """The film's takes, with each track's current file from sound.json (Remotion) and whether each take's file exists."""
    path, p = _takes_path(slug, p)
    doc = load_json(path, {}) or {}
    tracks = doc.get("tracks", {})
    sj = load_json(os.path.join(ROOT, p["dir"], "sound.json"), {}) or {}
    cur = {t.get("id"): t for t in sj.get("tracks", [])}
    out = {}
    for tid, tr in tracks.items():
        s = cur.get(tid, {})
        out[tid] = {**tr, "current": s.get("file", ""), "track_name": s.get("name", ""), "lane": s.get("lane", ""),
                    "start": s.get("start"), "in_mix": tid in cur,
                    "takes": [{**t, "exists": os.path.exists(os.path.join(ROOT, t.get("file", "")))} for t in tr.get("takes", [])]}
    return {"file": rel(path), "engine": p["engine"], "writes_mix": p["engine"] == "remotion", "tracks": out}


def _take_id(name, existing):
    base = slugify(name, 40) or "take"
    tid, k = base, 2
    while tid in existing:
        tid, k = f"{base}-{k}", k + 1
    return tid


def add_take(slug, track, file, name="", note="", offset=0.0, label=""):
    path, p = _takes_path(slug)
    fp = os.path.abspath(os.path.join(ROOT, file)) if not os.path.isabs(file) else file
    if not os.path.isfile(fp):
        raise ValueError(f"no such file: {file}")
    if p["engine"] == "remotion" and not rel(fp).startswith("remotion/public/"):
        raise ValueError("a take for a Remotion film has to live under remotion/public/ so the render can play it")
    doc = load_json(path, {}) or {}
    doc["_note"] = TAKES_NOTE
    tr = doc.setdefault("tracks", {}).setdefault(track, {"label": label or track, "chosen": "", "takes": []})
    if label:
        tr["label"] = label
    if any(t.get("file") == rel(fp) for t in tr["takes"]):
        raise ValueError(f"{rel(fp)} is already a take on {track}")
    t = {"id": _take_id(name or os.path.splitext(os.path.basename(fp))[0], {x["id"] for x in tr["takes"]}),
         "name": name or os.path.splitext(os.path.basename(fp))[0], "file": rel(fp), "dur": round(probe_duration(fp) or 0, 3)}
    if offset:
        t["offset"] = round(float(offset), 3)
    if note:
        t["note"] = note
    tr["takes"].append(t)
    change_json(path, doc)
    return t


def use_take(slug, track, take_id):
    """Make take_id the track's chosen take. Remotion: writes its file (and dur; name on the music lane) into sound.json."""
    path, p = _takes_path(slug)
    doc = load_json(path, {}) or {}
    tr = doc.get("tracks", {}).get(track)
    if not tr:
        raise KeyError(f"no takes for track {track}: {', '.join(doc.get('tracks', {})) or 'none yet'}")
    t = next((x for x in tr.get("takes", []) if x["id"] == take_id), None)
    if not t:
        raise KeyError(f"track {track} has no take {take_id}: {', '.join(x['id'] for x in tr.get('takes', []))}")
    if not os.path.exists(os.path.join(ROOT, t["file"])):
        raise ValueError(f"{t['file']} is missing")
    applied = False
    if p["engine"] == "remotion":
        sp = os.path.join(ROOT, p["dir"], "sound.json")
        sj = load_json(sp)
        st = next((x for x in (sj or {}).get("tracks", []) if x.get("id") == track), None)
        if not st:
            raise KeyError(f"sound.json has no track {track}")
        dur = float(t.get("dur") or probe_duration(os.path.join(ROOT, t["file"])) or 0) - float(t.get("offset") or 0)
        if st.get("lane") == "music":
            dur = min(dur, max(0.0, float(p["duration"] or dur) - float(st.get("start") or 0)))
            st["name"] = t["name"]
        st.update({"file": t["file"], "offset": float(t.get("offset") or 0), "take": t["id"]})
        if dur > 0:
            st["dur"] = round(dur, 3)
        write_json(sp, sj)
        applied = True
    tr["chosen"] = take_id
    doc["_note"] = TAKES_NOTE
    change_json(path, doc)
    return {**takes(slug, p), "applied": applied}


def slugs():
    out = []
    if os.path.isdir(FILMS_DIR):
        out += [s for s in sorted(os.listdir(FILMS_DIR)) if os.path.isfile(os.path.join(FILMS_DIR, s, "storyboard.json"))]
    out += [s for s in hf_dirs() if s not in out]
    return out


def worktrees():
    """The project's other checkouts (its main checkout, every git worktree): [(the project's folder in it, its branch,
    the worktree's name)]. See paths.checkouts."""
    return [(c["path"], c["branch"], c["name"]) for c in paths.checkouts()]


def workspace_films():
    """Remotion films that exist only in another checkout of this project: what is being made in another Conductor
    workspace before its branch is merged, or what the main checkout has that this branch doesn't yet. Their renders
    are in the main checkout (worktree_renders "main"), so they play here too."""
    here, out = set(slugs()), []
    for proj, branch, name in worktrees():
        fd = os.path.join(proj, os.path.relpath(FILMS_DIR, ROOT))
        for slug in sorted(os.listdir(fd)) if os.path.isdir(fd) else []:
            if slug in here or not os.path.isfile(os.path.join(fd, slug, "storyboard.json")):
                continue
            try:
                p = remotion_film(slug, fd)
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if p:
                here.add(slug)
                c = paths.checkout(proj) or {}
                p["workspace"] = {"branch": branch, "path": proj, "name": name, "main": bool(c.get("main"))}
                out.append(p)
    return out


def _mtime(relpath):
    """When a file the project wrote down last changed: one in the main checkout too (@main/...), 0 if it is gone."""
    try:
        return os.path.getmtime(paths.abspath(relpath))
    except OSError:
        return 0


# "New since you looked": when the person last watched each scene, kept on this machine so any view (and a plug-in's Home)
# can say which films have something new. The film screen reports it; a film never opened has nothing "new" yet.
def _seen_file():
    return os.path.join(paths.CACHE, "seen.json")


def seen_scenes(slug):
    d = load_json(_seen_file(), {}) or {}
    return d.get(slug) if isinstance(d.get(slug), dict) else None


def mark_scenes_seen(slug, beats):
    """beats: {scene id: epoch seconds it was watched}. The later time wins."""
    if not isinstance(slug, str) or not SLUG_RE.match(slug):
        raise ValueError(f"{slug!r} is not a film name")
    if not isinstance(beats, dict) or len(beats) > 2000:
        raise ValueError("beats is {scene id: the time it was watched}")
    d = load_json(_seen_file(), {}) or {}
    have = d.get(slug) if isinstance(d.get(slug), dict) else {}
    for k, v in beats.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e11:
            have[str(k)[:120]] = max(float(v), have.get(str(k)[:120], 0))
    d[slug] = have
    os.makedirs(paths.CACHE, exist_ok=True)
    write_json(_seen_file(), d)
    return have


def new_scenes(slug, beats):
    """The ids of the scenes changed since the person last watched them (not one still being built)."""
    seen = seen_scenes(slug)
    if seen is None:
        return []
    return [b["id"] for b in beats if b.get("changed") and seen.get(b["id"], 0) < b["changed"] - 0.5 and b.get("status") != "wip"]


def summaries():
    out = []
    films = [production(s) for s in slugs()] + workspace_films()
    for p in films:
        if not p:
            continue
        r0 = p["renders"][0] if p["renders"] else None
        out.append({k: p[k] for k in ("slug", "engine", "title", "dir", "folder", "message", "format", "duration", "board", "profile")} | {
            "beats": [{"id": b["id"], "n": b["n"], "title": b["title"], "start": b["start"], "end": b["end"], "status": b["status"], "review": bool(b["review"]),
                       "ref": (b.get("refs") or [None])[0], "changed": b.get("changed")} for b in p["beats"]],
            "renders": len(p["renders"]), "latest": r0 and {"name": r0["name"], "file": r0["file"], "mtime": r0["mtime"], "stale": r0["stale"], "code_newer": r0["code_newer"]},
            # the newest render of the whole film, for the Build list's poster and hover preview; while there is none yet,
            # the newest render of one beat, marked partial (the card says which beat it shows)
            "full": (lambda f: f and {"name": f["name"], "file": f["file"], "mtime": f["mtime"], "offset": f.get("offset", 0), "beats": f.get("beats"),
                                      **({"partial": True, "beat": f["beat"], "span": f.get("span")} if f.get("beat") else {})})(
                next((r for r in p["renders"] if not r.get("beat")), None) or next((r for r in p["renders"] if r.get("beat")), None)),
            "pins": len([x for x in p.get("pins", []) if x.get("status") != "done"]),
            "new": new_scenes(p["slug"], p["beats"]), "looked": max((seen_scenes(p["slug"]) or {}).values(), default=None),
            "updated": max([r0["mtime"] if r0 else 0, _mtime(p["storyboard"])]),
            "changed": max(r0["mtime"] if r0 else 0, p.get("code_t") or 0),   # its code or its newest render, whichever is later
            **({"workspace": p["workspace"]} if p.get("workspace") else {}),
            **({"queue": _queue_brief(p)} if p.get("queue") else {}),
        })
    return out


def _queue_brief(p):
    """A cut's render queue in a few words for the Studio card: {state, scene, n, m, done, total, eta}."""
    q = p["queue"]
    rows = list((q.get("scenes") or {}).items())
    now = next(((i, sid, r) for i, (sid, r) in enumerate(rows) if r.get("state") == "rendering"), None) or \
        next(((i, sid, r) for i, (sid, r) in enumerate(rows) if r.get("state") == "queued"), None)
    if q.get("state") not in ("running", "stopped") or not now:
        return {"state": "done" if q.get("state") == "done" else q.get("state")}
    i, sid, r = now
    left = sum((x.get("total") or 0) - (x.get("done") or 0) for _, x in rows[i:] if x.get("state") in ("rendering", "queued"))
    title = next((b["title"] for b in p["beats"] if b["id"] == sid), sid)
    return {"state": q["state"], "scene": title, "n": i + 1, "m": len([x for _, x in rows if x.get("state") != "unchanged"]) or len(rows),
            "done": r.get("done") or 0, "total": r.get("total"), "eta": round(r["spf"] * left) if r.get("spf") else None}


_LENGTHS = {}


def _render_length(path):
    """A render's length in seconds, asked of ffprobe once per file and change."""
    key = (path, os.path.getmtime(path))
    if key not in _LENGTHS:
        _LENGTHS[key] = probe_duration(path) or 0
    return _LENGTHS[key]


def own_films():
    """The project's own films as the Library shows them: every film with a render of the whole film, its beats as the
    scenes, each timed within that render (where the render says so, else from the plan), with what the plan says is on
    screen and in the copy, so they can be browsed and searched beside the references."""
    out = []
    films = [remotion_film(s) or hf_film(s) for s in slugs()] + workspace_films()
    for p in films:
        if not p:
            continue
        # the newest render that really holds the film: a short preview export (a few seconds of a 40 s film) is not one
        planned = max([b["end"] or 0 for b in p["beats"]] or [0])
        full = length = None
        for r in (x for x in p["renders"] if not x.get("beat")):
            try:
                real = paths.resolve(r["file"], main_ok=True)
            except ValueError:
                continue
            n = _render_length(real) if os.path.isfile(real) else 0
            if n and (not planned or n >= planned * 0.8 or r.get("beats")):
                full, length = r, n
                break
        if not full:
            continue
        off, timed = full.get("offset", 0) or 0, full.get("beats") or {}
        scenes = []
        for b in p["beats"]:
            w = timed.get(b["id"]) or ([b["start"] - off, b["end"] - off] if b["start"] is not None and b["end"] is not None else None)
            if not w or w[1] <= w[0] or w[0] >= length - 0.05:   # a beat the render doesn't reach has no picture to show
                continue
            w = [w[0], min(w[1], length)]
            scenes.append({"id": b["id"], "n": b["n"], "title": b["title"], "start": round(max(0, w[0]), 3), "end": round(w[1], 3),
                           "on_screen": b.get("on_screen", ""), "copy": b.get("copy", ""), "vo": b.get("vo", ""), "status": b.get("status", ""),
                           "refs": b.get("refs", [])})
        if not scenes:
            continue
        out.append({"slug": p["slug"], "title": p["title"], "engine": p["engine"], "file": full["file"], "render": full["name"], "mtime": full["mtime"],
                    "duration": round(max(x["end"] for x in scenes), 3), "fps": p.get("fps", 30), "format": p.get("format", ""), "message": p.get("message", ""),
                    "style": p.get("style", ""), "folder": p.get("folder", ""), "scenes": scenes,
                    **({"workspace": p["workspace"]["name"]} if p.get("workspace") else {})})
    out.sort(key=lambda f: -f["mtime"])
    return out


def _sb_path(slug):
    return os.path.join(_film_dir(slug), "storyboard.json")


MAX_REFS = 6   # the scenes one beat borrows, at most


def check_refs(refs, had=()):
    """A beat's references as given: a list of library scene keys (film/sNN or uploads/<id>), each one there (or one the
    beat had already, so a reference since removed doesn't block the rest), at most MAX_REFS, each once. ValueError with
    a sentence naming the one that isn't."""
    if isinstance(refs, str):
        refs = [x for x in refs.split(",")]
    if not isinstance(refs, list) or not all(isinstance(r, str) for r in refs):
        raise ValueError("refs is a list of library scenes, like [\"acme-launch/s04\", \"uploads/<id>\"]")
    refs = list(dict.fromkeys(r.strip() for r in refs if r.strip()))
    if len(refs) > MAX_REFS:
        raise ValueError(f"a scene borrows at most {MAX_REFS} references, not {len(refs)}")
    global _LIB
    _LIB = None   # read the library again: a film may have come in since
    lib = library()
    for r in refs:
        if r not in lib and r not in had:
            raise ValueError(f"{r} is not a scene in the library or the uploads ({paths.CLI} board find <words> finds one)")
    return refs


def update_beat(slug, beat_id, patch, done=None, by="person"):
    """Set status / review (and the script's copy / vo, and the scenes it borrows, refs) on a beat. With `done`, file
    the open review note in the beat's log first. Setting approved locks the beat (locked_at, locked_by: `by`); any
    other status unlocks it. A note on a locked beat leaves it locked (the AI asks the person before changing it)."""
    patch = dict(patch)
    if "status" in patch and patch["status"] not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    if not any(b["id"] == beat_id for b in p["beats"]):
        raise KeyError(f"{slug} has no beat {beat_id}: {', '.join(b['id'] for b in p['beats'])}")
    if "refs" in patch:
        patch["refs"] = check_refs(patch["refs"], next(x for x in p["beats"] if x["id"] == beat_id).get("refs") or ())
    latest = p["renders"][0]["name"] if p["renders"] else ""
    if p["engine"] == "remotion":
        path = _sb_path(slug)
        sb = load_json(path)
        b = next(x for x in sb["beats"] if x["id"] == beat_id)
    else:
        path = os.path.join(ROOT, p["review_file"])
        sb = load_json(path, {}) or {}
        b = sb.setdefault("beats", {}).setdefault(beat_id, {})
    was = next(x for x in p["beats"] if x["id"] == beat_id)["status"]
    if was == "approved" and patch.get("status") == "changes" and patch.get("review"):
        del patch["status"]   # a note on a locked scene doesn't unlock it
    if done is not None:
        b.setdefault("log", []).append({"at": today(), "render": latest, "note": b.get("review", ""), "done": done})
        b["review"] = ""
    if patch.get("compared"):   # it was compared with its reference (record_look)
        b.setdefault("compared", []).append(patch["compared"])
    for k in ("status", "review", "copy", "vo", "refs"):
        if k in patch:
            b[k] = patch[k]
    if "status" in patch:
        if patch["status"] == "approved" and not (was == "approved" and b.get("locked_at")):
            b["locked_at"], b["locked_by"] = now_iso(), str(by or "person")
        elif patch["status"] != "approved":
            b.pop("locked_at", None)
            b.pop("locked_by", None)
    if p["engine"] != "remotion":
        for k in [k for k, v in b.items() if v in ("", [], None)]:
            del b[k]
    change_json(path, sb)
    return production(slug)


def find_board(board_name):
    """A board by its name: this checkout's, or one another workspace of this project made (brought here first, so the
    film and its board travel together). None when there is none."""
    bd = (load_json(paths.state_file(), {}) or {}).get("boards", {}).get(board_name)
    if bd is None:
        import toolbox_state as ts
        away, c = ts.find_elsewhere(board_name)
        if away:
            import board as boards
            boards.run(ts.bring_ops(board_name), quiet=True)
            print(f"The board {board_name!r} is kept in {paths.checkout_label(c)}: brought into this workspace beside the film.")
            bd = away
    return bd


def board_beats(items):
    """A board's items as a film's beats: a unique id each (its beat's name, else b01...), its title, the scene it
    borrows and that scene's length (3 s with none)."""
    lib = library()
    out, seen = [], set()
    for i, it in enumerate(items):
        s = lib.get(it.get("id"))
        bid = slugify(it.get("beat") or "") or f"b{i + 1:02d}"
        while bid in seen:
            bid = f"{bid}-{i + 1}"
        seen.add(bid)
        said = " ".join((it.get("note") or "").split()[:7]).rstrip(".,:;")   # a scene of a sketch is named by what happens
        out.append({"id": bid, "title": it.get("beat") or said or (s["title"] if s else f"Scene {i + 1}"), "ref": it.get("id") or "", "ref_title": s["title"] if s else "",
                    "length": round(max(1.0, (s["end"] - s["start"]) if s else 3.0), 1), "note": it.get("note", ""),
                    "copy": it.get("copy", ""), "vo": it.get("vo", "")})
    return out


def new_from_board(slug, board_name, items=None, profile=None, folder=None, style=None, brief=None, unique=False):
    """Start a film from a board, with the project's engine. Its folder: the one given, else the board's, else the one
    work here belongs in. unique: take the next free name (<slug>-2) rather than refuse a taken one (the app's Build the
    film, where the name comes from the storyboard)."""
    slug = slugify(slug, 48)
    if not slug:
        raise ValueError("give the film a slug, e.g. search-launch")
    if folder not in (None, "") and paths.clean_folder(folder) not in paths.FOLDER_NAMES:
        raise ValueError(f"no folder called {folder!r} ({', '.join(sorted(paths.FOLDER_NAMES)) or f'the project has none: {paths.CLI} folders add <folder>'})")
    hyper = paths.ENGINE == "hyperframes"
    taken = lambda x: (os.path.exists(os.path.join(_film_dir(x), "storyboard.json"))
                       or any(os.path.exists(os.path.join(hf_dir(x), f)) for f in ("index.html", "film.json", "STORYBOARD.md")))
    if unique:
        base, n = slug, 2
        while taken(slug):
            slug, n = f"{base[:44]}-{n}", n + 1
    d = hf_dir(slug) if hyper else _film_dir(slug)
    if taken(slug):
        raise FileExistsError(f"{rel(d)} already exists")
    bd = find_board(board_name) if items is None else (load_json(paths.state_file(), {}) or {}).get("boards", {}).get(board_name)
    if items is None:
        if bd is None:
            raise KeyError(f"no board called {board_name!r} in library/state.json, or in another workspace of this project")
        items, profile = bd.get("items", []), profile or bd.get("profile")
    # the profile it is made in, fixed now: a later change of the project's default doesn't move a film already started
    style = style or (bd or {}).get("style") or profiles.default() or profiles.NONE
    if folder is None:
        folder = (bd or {}).get("folder") if (bd or {}).get("folder") in paths.FOLDER_NAMES else paths.here_folder()
    folder = paths.clean_folder(folder)
    brief = brief or (bd or {}).get("brief") or {}
    fmt = "1080x1920" if str(brief.get("aspect", "")).replace("x", ":") == "9:16" else "1920x1080"
    scenes = board_beats(items)
    if hyper:
        return _new_hf(slug, d, board_name or slug, scenes, style, folder, fmt)
    beats, windows, t = [], {}, 0.0
    for b in scenes:
        windows[b["id"]] = [round(t, 3), round(t + b["length"], 3)]
        t += b["length"]
        beats.append({"id": b["id"], "title": b["title"], "refs": [b["ref"]] if b["ref"] else [],
                      "on_screen": b["note"], "copy": b["copy"], **({"vo": b["vo"]} if b["vo"] else {}),
                      "roles": [], "sound": "", "status": "todo", "review": "", "log": []})
    os.makedirs(d, exist_ok=True)
    sb = {
        "_note": "The plan, beat by beat: Spliced's Studio pairs it with every render (spliced open, Build). "
                 "Beat id = its key in cues.json scenes. Statuses: todo, wip, review, changes, approved. "
                 "`review` is the person's open note; resolve it with `spliced film mark <slug> <beat> review --done \"...\"`.",
        "title": board_name or slug, "board": board_name, "style": style, "profile": profile or paths.DEFAULT_PROFILE, "composition": "", "fps": 60,
        "format": fmt, "message": "", "beats": beats, **({"folder": folder} if folder else {}),
    }
    write_json(os.path.join(d, "storyboard.json"), sb)
    cp = os.path.join(d, "cues.json")
    if not os.path.exists(cp):
        write_json(cp, {"_note": "Every time in the film, in film seconds. Seeded from the reference scenes' lengths: put the cuts on the beat grid. Beat ids in storyboard.json = keys in scenes.",
                        "duration": round(t, 3), "scenes": windows})
    return production(slug)


def _new_hf(slug, d, title, scenes, style, folder, fmt):
    """A HyperFrames film written as code, one clip per scene of the storyboard, each beside the scene it borrows."""
    import hfkit
    if not scenes:
        raise ValueError(f"the board {title!r} has no beats yet")
    clips = [{"id": b["id"], "length": b["length"], "heading": b["copy"] or b["title"], "line": b["note"] if b["copy"] else ""} for b in scenes]
    hfkit.write(d, film_profile({"profile": style}, d), style, fmt, title=title, first=scenes[0]["id"], beats=clips)
    hf._write(os.path.join(d, "STORYBOARD.md"), hfkit.board_storyboard(title, fmt, style, title, scenes))
    review = {b["id"]: {**({"refs": [b["ref"]]} if b["ref"] else {}), **{k: b[k] for k in ("copy", "vo") if b[k]}} for b in scenes}
    write_json(os.path.join(d, "review.json"), {"beats": {k: v for k, v in review.items() if v}})
    if folder:
        move_film(slug, folder)
    return production(slug)


# ---------- deleting a film: to the project's trash (trash.py), never a hard delete ----------
_IMPORTS = re.compile(r"""(?:\bfrom|\bimport|\brequire)\s*\(?\s*['"](\.[^'"]*)['"]""")


def _into(text, spec, base, d):
    """Does the import `spec`, written in a file in `base`, reach into the folder d?"""
    to = os.path.normpath(os.path.join(base, spec))
    return to == d or to.startswith(d + os.sep)


def _unregistered(slug, d):
    """remotion/src/Root.tsx without the film's imports and compositions: its new text, or None when it names nothing of
    the film's. Left in, the import of a folder that is gone would stop every other film from rendering. ValueError when
    something else needs the film's code."""
    src = os.path.join(paths.REMOTION, "src")
    root_tsx = os.path.join(src, "Root.tsx")
    for dp, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if os.path.join(dp, x) != d and x != "node_modules"]
        for f in files:
            p = os.path.join(dp, f)
            if p != root_tsx and f.endswith((".ts", ".tsx", ".js", ".jsx")):
                with open(p, encoding="utf-8", errors="replace") as h:
                    text = h.read()
                if any(_into(text, m, dp, d) for m in _IMPORTS.findall(text)):
                    raise ValueError(f"{rel(p)} uses this film's code. Ask your AI to move what it uses out of {rel(d)}/, then delete the film")
    try:
        with open(root_tsx, encoding="utf-8") as h:
            was = h.read()
    except OSError:
        return None
    names, text = set(), was
    for m in list(re.finditer(r"""^import\s+([^;'"]*?)\s+from\s+['"](\.[^'"]*)['"];?[ \t]*\n""", was, re.M)):
        if _into(was, m.group(2), src, d):
            names |= {part.split()[-1] for part in re.sub(r"[{}]", ",", m.group(1)).split(",") if part.strip()}
            text = text.replace(m.group(0), "")
    used = lambda s: any(re.search(rf"(?<![\w$.]){re.escape(n)}(?![\w$])", s) for n in names)
    text = re.sub(r"[ \t]*<(?:Composition|Still)\b(?:(?!<(?:Composition|Still)\b).)*?/>[ \t]*\n?", lambda m: "" if used(m.group(0)) else m.group(0), text, flags=re.S)
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    if used(code) or any(_into(text, m, src, d) for m in _IMPORTS.findall(code)):
        raise ValueError(f"{rel(root_tsx)} uses this film in a way Spliced can't take out. Ask your AI to remove it there, then delete the film")
    return None if text == was else text


def _delete_plan(slug):
    """(film, [what goes to the trash], Root.tsx's new text or None). Changes nothing."""
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or ".." in slug:
        raise KeyError(f"no film called {slug}")
    have = slugs()   # (by its real name: a Mac's disk finds "demo" when asked for "DEMO", and its renders and places wouldn't be)
    slug = next((s for s in have if s == slug), None) or next((s for s in have if s.lower() == slug.lower()), slug)
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    if (render_job(slug) or {}).get("state") == "running":
        raise ValueError(f"{p['title']} is rendering now. Delete it when the render is done")
    home, root_tsx = paths.render_home(), None
    gone = []
    if p["engine"] == "remotion":
        d = _film_dir(slug)
        root_tsx = _unregistered(slug, d)
        gone = [d, os.path.join(paths.PUBLIC_FILMS, slug)]
        # (a worktree's renders go to the main checkout: they stay there while it has the film too)
        homes = [ROOT] + ([home] if home != ROOT and not os.path.isdir(os.path.join(home, os.path.relpath(d, ROOT))) else [])
        longer = [_render_name(x) for x in os.listdir(FILMS_DIR) if x.startswith(slug + "-")]
        for h in homes:
            for out in dict.fromkeys(paths.renders_dir(f, h) for f in ["", *sorted(paths.FOLDER_NAMES)]):
                for f in sorted(os.listdir(out)) if os.path.isdir(out) else []:
                    side = os.path.join(out, os.path.splitext(f)[0] + ".json")
                    if not _render_name(slug).match(f):
                        continue
                    of = (load_json(side) or {}).get("slug")
                    if of == slug or (not of and not any(x.match(f) for x in longer)):   # not "demo-two"'s, which "demo" begins
                        gone += [os.path.join(out, f), side]
    else:
        d = hf_dir(slug)
        gone = [d]
        there = os.path.join(home, os.path.relpath(d, ROOT))
        if home != ROOT and not any(os.path.isfile(os.path.join(there, f)) for f in ("index.html", "film.json")):
            gone.append(there)
    return p, [x for x in dict.fromkeys(gone) if os.path.lexists(x)], root_tsx


def _delete_ops(p, state):
    """What the project's boards, collections and moments held of the film, as operations that take it out."""
    mine, board = f"@{p['slug']}/", p.get("board")
    ops = [{"op": "collection.remove", "name": n, "uid": x["uid"]} for n, c in state["collections"].items() for x in c["items"] if x["key"].startswith(mine)]
    ops += [{"op": "moment.remove", "uid": m["uid"]} for m in state["moments"] if m["key"].startswith(mine)]
    ops += [{"op": "review.set", "key": k, "patch": {"fav": None, "verdict": None, "note": None}} for k in state["reviews"] if k.startswith(mine)]
    # its storyboard goes with it (left, Studio would show the film again as a sketch), unless another film is from it too
    if board in state["boards"] and not any(x.get("board") == board and x["slug"] != p["slug"] for x in summaries()):
        ops.append({"op": "board.delete", "name": board})
    return ops


def delete_film(slug, state, by="someone", person=False):
    """Move a film to the project's trash (trash.py): its folder, assets, renders and versions. {slug, title, trash, kept,
    files, ops}: `ops` are for the caller to apply to the project's state. What they take out of it is kept with the
    files, so restoring the film (untrash) brings back its storyboard and its places in collections too. `person`: the person
    themselves deletes it (trash.put)."""
    if not plugins.allows("delete"):
        raise ValueError(plugins.refused("delete"))
    import toolbox_state, trash
    toolbox_state.changeable()   # (the film's storyboard and places are in there: nothing moves while they can't be read)
    p, gone, root_tsx = _delete_plan(slug)
    slug = p["slug"]
    ops, keys = _delete_ops(p, state), f"@{slug}/"
    data = {"engine": p["engine"], "board": p.get("board") or "",
            "boards": {o["name"]: state["boards"][o["name"]] for o in ops if o["op"] == "board.delete"},
            "collections": {n: [x for x in c["items"] if x["key"].startswith(keys)] for n, c in state["collections"].items() if any(x["key"].startswith(keys) for x in c["items"])},
            "moments": [m for m in state["moments"] if m["key"].startswith(keys)],
            "reviews": {k: v for k, v in state["reviews"].items() if k.startswith(keys)}}
    at = os.path.join(paths.REMOTION, "src", "Root.tsx")
    if root_tsx is not None:
        with open(at, encoding="utf-8") as f:
            data["root_tsx"] = {"before": f.read(), "after": root_tsx}
    e = {**trash.put("film", slug, p["title"], gone, data, by=by, person=person), "person": person}
    if root_tsx is not None:
        try:
            _write_text(at, root_tsx)
        except OSError as err:   # (left naming a film that is gone, it would stop every other film from rendering)
            trash.put_back(e)
            trash.done(e["id"])
            raise ValueError(f"{rel(at)} couldn't be changed, so the film is where it was: {err}")
    for o in ops:
        if o["op"] == "board.delete":
            o["kept"] = e["id"]   # (in the trash with the film already: trash.change doesn't keep it twice)
    return {"slug": slug, "title": p["title"], "trash": e["id"], "kept": e["kept"], "files": e["files"], "ops": ops}


def _write_text(path, text):
    with paths.writing(path) as f:
        f.write(text)


def untrash(e, state):
    """A deleted film put back (trash.restore): its files, its lines in Root.tsx, its storyboard, and its places in
    collections, moments and reviews. Refused when there is a film of its name again."""
    import trash
    slug, data = str(e["name"]), e["data"]
    if not SLUG_RE.match(slug) or ".." in slug:
        raise trash.Refused(f"{slug!r} isn't a film's name")
    if slug in slugs() and not trash.carrying_on(e):
        raise trash.Refused(f"there is a film called {slug} again, so the deleted one stays in the trash. Delete or move the new one first, then restore this one")
    paths.reload_folders()
    known = {paths.LAYOUT["videos"], *paths.FOLDER_NAMES}

    def at(rel):   # a HyperFrames film of a folder the project no longer has: back among the films in none
        where, _, name = str(rel).rpartition("/")
        return f"{paths.LAYOUT['videos']}/{slug}" if data.get("engine") != "remotion" and name == slug and where and where not in known and not where.startswith(paths.MAIN_PREFIX) else rel
    trash.put_back(e, at)
    said, boards, was = _lines_back(slug, data.get("root_tsx")), {}, str(data.get("board") or "")
    for name, b in (data.get("boards") or {}).items():
        if state["boards"].get(name) == b:
            continue   # (there already: it never left, or an earlier restore saved it)
        to = trash.free(name, state["boards"])
        boards[to] = b
        if to != name:
            said.append(f"There is a storyboard called {name} again, so the film's is now {to}.")
            if name == was:
                said += filter(None, [_board_is(slug, name, to)])
    return {"said": said, "ops": [{"op": "put.back", "title": e["title"], "boards": boards, "entries": data.get("collections") or {},
                                   "moments": data.get("moments") or [], "reviews": data.get("reviews") or {}}]}


def _board_is(slug, was, name):
    """A film's storyboard goes by another name now. Its file can't be read: left as it is, and what to say about it."""
    path = _sb_path(slug)
    try:
        if os.path.lexists(path):
            write_json(path, {**(paths.to_change(path) or {}), "board": name})
            return ""
        path = os.path.join(hf_dir(slug), "STORYBOARD.md")
        text = paths.read_text(path)
    except OSError:
        return ""
    except ValueError:
        return f"{rel(path)} can't be understood, so it was left as it is and doesn't name {name} yet. Mend it, then write that name as its board."
    _write_text(path, re.sub(r"^board:[^\n]*$", lambda m: f"board: {json.dumps(name, ensure_ascii=False)}" if '"' in m.group(0) else f"board: {name}", text, count=1, flags=re.M))
    return ""


def _lines_back(slug, kept):
    """A restored film's lines in Root.tsx: the file as it was when nothing else changed it, else the film's own lines at
    the markers. What to say when neither is possible, as a list of sentences."""
    if not isinstance(kept, dict) or not isinstance(kept.get("before"), str):
        return []
    path = os.path.join(paths.REMOTION, "src", "Root.tsx")
    try:
        with open(path, encoding="utf-8") as f:
            now_ = f.read()
    except OSError:
        now_ = kept.get("after")
    if now_ == kept.get("after"):
        _write_text(path, kept["before"])
        return []
    d, src = _film_dir(slug), os.path.join(paths.REMOTION, "src")
    lines, names = [], set()
    for m in re.finditer(r"""^import\s+([^;'"]*?)\s+from\s+['"](\.[^'"]*)['"];?[ \t]*\n""", kept["before"], re.M):
        if _into("", m.group(2), src, d):
            lines.append(m.group(0).strip())
            names |= {part.split()[-1] for part in re.sub(r"[{}]", ",", m.group(1)).split(",") if part.strip()}
    comps = [m.group(0).strip() for m in re.finditer(r"<(?:Composition|Still)\b(?:(?!<(?:Composition|Still)\b).)*?/>", kept["before"], re.S)
             if any(re.search(rf"(?<![\w$.]){re.escape(n)}(?![\w$])", m.group(0)) for n in names)]
    if "// spliced:imports" in now_ and "{/* spliced:films */}" in now_:
        new = [x for x in lines if x not in now_], [x for x in comps if x not in now_]
        text = now_.replace("// spliced:imports", "\n".join([*new[0], "// spliced:imports"]), 1)
        _write_text(path, text.replace("{/* spliced:films */}", "\n    ".join(["{/* spliced:films */}", *new[1]]), 1))
        return []
    return [f"{rel(path)} has changed since, so add the film's lines there to render it again: " + " ".join(lines + comps)] if lines or comps else []


def rename_film(slug, title):
    """Give a film another title: what the app and the commands call it. Its folder and slug stay, so nothing that names
    them breaks. A Remotion film's title is in its storyboard.json; a HyperFrames film's is kept in its review.json,
    over the one in STORYBOARD.md or film.json. {slug, title, before}"""
    title = " ".join(str(title or "").split())
    if not title or len(title) > 120 or not title.isprintable():
        raise ValueError("A title is 1 to 120 characters")
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    before = p["title"]
    if title != before:
        path, doc = _sound_store(slug, p)
        doc["title"] = title
        change_json(path, doc)
        plugins.renamed(slug, title)
    return {"slug": slug, "title": title, "before": before}


def cmd_rename(a):
    try:
        r = rename_film(a.slug, a.title)
    except (KeyError, ValueError) as e:
        sys.exit(str(e).strip("'\""))
    print(f"{r['before']} is now {r['title']} ({r['slug']}: the folder keeps its name)")


def cmd_delete(a):
    import board, toolbox_state as ts
    try:
        if a.dry_run:
            p, gone, root_tsx = _delete_plan(a.slug)
            print(f"{p['title']} ({p['slug']}) would go to the trash:\n  " + "\n  ".join(rel(x) for x in gone)
                  + ("\nand its lines in remotion/src/Root.tsx would be taken out." if root_tsx is not None else ""))
            return
        import asks
        if not asks.agreed([("film", a.slug)]):   # (an AI's: a question for the person, in the app)
            return
        r = delete_film(a.slug, board.state(), by=board.BY, person=True)
    except (KeyError, ValueError) as e:
        sys.exit(str(e).strip("'\"") + ".")
    if r["ops"]:
        try:
            board.keep(r["ops"])
        except OSError as e:
            sys.exit(f"{r['title']} is in the trash, but the project's storyboards and collections couldn't be saved without it: {e.strerror or e}.")
    print(f"{r['title']} is in the trash ({r['kept']}/). Put it back with: {paths.CLI} trash restore {r['slug']}")


def move_film(slug, folder):
    """Put a film in one of the project's folders ("" for none). A Remotion film's storyboard names it and its renders
    move to the folder's renders/; a HyperFrames film's whole folder moves (videos/<slug>/ <-> <folder>/<slug>/)."""
    folder = "" if folder in (None, "", "-") else paths.clean_folder(folder)
    if folder not in paths.FOLDER_NAMES and folder != "":
        raise ValueError(f"no folder called {folder!r} ({', '.join(sorted(paths.FOLDER_NAMES)) or f'the project has none: {paths.CLI} folders add <folder>'})")
    folder = next((f for f in paths.FOLDER_NAMES if f == folder), "")   # the project's own name for it, not the request's
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    if p["engine"] == "remotion":
        path = _sb_path(slug)
        sb = load_json(path)
        was = film_folder(sb)
        sb.pop("folder", None)
        if folder:
            sb["folder"] = folder
        to = paths.renders_dir(folder)
        pat = _render_name(slug)
        for d in render_dirs(was) + [paths.renders_dir(f) for f in sorted(paths.FOLDER_NAMES)]:
            if os.path.realpath(d) == os.path.realpath(to) or not os.path.isdir(d):
                continue
            for f in sorted(os.listdir(d)):
                if not pat.match(f):
                    continue
                for src in (os.path.join(d, f), os.path.join(d, os.path.splitext(f)[0] + ".json")):
                    dst = os.path.join(to, os.path.basename(src))
                    if os.path.isfile(src) and not os.path.exists(dst):
                        os.makedirs(to, exist_ok=True)
                        os.replace(src, dst)
        write_json(path, sb)
    else:
        src = os.path.join(ROOT, p["dir"])
        dst = paths.inside(paths.folder_path(folder) if folder else VIDEOS_DIR, slug)
        if os.path.realpath(src) != os.path.realpath(dst):
            if os.path.exists(dst):
                raise FileExistsError(f"{rel(dst)} already exists")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
    return production(slug)


# ---------- frames ----------
def frame_jpg(path, t, w=320):
    """A cached JPEG of one frame of a video, or of a still picture at 0 (ffmpeg, which finds nothing in a still it has to seek in)."""
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.sha1(f"{path}|{os.path.getmtime(path)}|{t:.3f}|{w}".encode()).hexdigest()[:20]
    out = os.path.join(CACHE, key + ".jpg")
    if not os.path.exists(out):
        with paths.beside(out, ".jpg") as tmp:   # its own: the same frame may be asked for several times at once
            subprocess.run(["ffmpeg", "-v", "error", "-y", *(["-ss", f"{t:.3f}"] if t > 0 else []), "-i", path, "-frames:v", "1",
                            "-vf", f"scale={w}:-2", "-q:v", "4", tmp], capture_output=True, timeout=30)
            if not paths.settle(tmp, out):
                return None
    return out


# ---------- how a scene moves: motion strips (strip.py), a reference's and ours, and the looks at the two together ----------
BESIDE = 2   # how many of the scenes a beat borrows go into its picture: more, and none is large enough to read


def _stills(path, start, end, n):
    """n frames of a scene in order, each with its time from the scene's start: [(picture, "0.52 s")]."""
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image
    import strip
    ts = strip.times(start, end, n)
    with ThreadPoolExecutor(6) as ex:
        files = list(ex.map(lambda t: frame_jpg(path, t, 480) or frame_jpg(path, t - 0.1, 480), ts))
    return [(Image.open(f), f"{t - start:.2f} s") for t, f in zip(ts, files) if f]


def _shows(path, t):
    """Can a picture be made of this file at t? Tried, not guessed: a file may be there and not be readable, or ffmpeg missing."""
    try:
        return bool(path and os.path.isfile(path) and frame_jpg(path, t, 480))
    except (OSError, subprocess.SubprocessError):
        return False


def _ref_shows(s):
    """Can this library scene be shown here: from its film, or from its kept stills?"""
    import strip
    dur = s["end"] - s["start"]
    if dur > 0:
        return _shows(paths.media(s["file"]), strip.times(s["start"], s["end"], strip.count(dur))[0]) or _shows(os.path.join(REFS_DIR, s["film"], "scenes", s["id"] + ".jpg"), 0)
    return bool(s.get("upload")) and _shows(paths.media(s["file"]), 0)


def _ref_keys(b, lib):
    """The scenes a beat is put beside: the first BESIDE it borrows that a picture can be made of on this machine. None with no
    ffmpeg: nothing can be compared then."""
    keys = []
    for k in b["refs"] if shutil.which("ffmpeg") else []:
        if len(keys) < BESIDE and k not in keys and k in lib and _ref_shows(lib[k]):
            keys.append(k)
    return keys


def _ref_part(key, s, n=None):
    """A library scene's side of a picture: (title, how it moves in words, its strip, the measured motion). ValueError with a
    sentence when there is nothing of it to show."""
    import strip
    path = paths.media(s["file"])   # (a breakdown may be anybody's: only a media file inside the project)
    dur, title = s["end"] - s["start"], f"REFERENCE  {key}  {s['title'][:60]}"
    if path and dur > 0:
        got, m = _stills(path, s["start"], s["end"], n or strip.count(dur)), strip.motion(path, s["start"], s["end"])
        if got:
            return title, strip.words(m), strip.sheet(*zip(*got)), m
    elif path and s.get("upload"):
        f = frame_jpg(path, 0, 960)
        if f:
            from PIL import Image
            return title, "A still picture.", strip.sheet([Image.open(f)], [""]), None
    kept = os.path.join(REFS_DIR, s["film"], "scenes", s["id"] + ".jpg")
    if dur > 0 and os.path.isfile(kept):
        ims = _strip_frames(kept, dur, 5)
        return title, "Its film can't be read on this machine: these are its kept stills, and how it moves isn't measured.", strip.sheet(ims, [""] * len(ims)), None
    raise ValueError(f"{key} has no film or stills on this machine")


def _made(out, stamp, make):
    """A picture kept with what was measured for it (<name>.json beside it), made again only when `stamp` changed."""
    side = os.path.splitext(out)[0] + ".json"
    stamp = hashlib.sha1(json.dumps(stamp, sort_keys=True).encode()).hexdigest()
    had = load_json(side)
    if not (isinstance(had, dict) and had.get("stamp") == stamp and os.path.isfile(out)):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        had = {"stamp": stamp, **make(out)}
        write_json(side, had)
    return {**had, "file": out}


def _mtime_of(s):
    path = paths.media(s["file"])
    return os.path.getmtime(path) if path else 0


def ref_strip(key):
    """A library scene's motion strip: {"file", "words", "motion"}. Made on demand, so any scene has one."""
    import strip
    s = library().get(key)
    if not s:
        raise ValueError(f"no scene {key} in the library or the uploads")

    def make(out):
        title, said, sheet, m = _ref_part(key, s)
        strip.picture([(title, said, sheet)], out)
        return {"words": said, "motion": m}
    return _made(paths.strip_file(key), [key, s["start"], s["end"], s["title"], _mtime_of(s)], make)


def _covering(rs, b):
    """The newest of these renders that shows this whole beat, or None."""
    return next(_all_covering(rs, b), None)


def _all_covering(rs, b):
    for r in rs:
        sp = r.get("span") or [0, 1e9]
        if b["start"] is not None and sp[0] - 0.01 <= b["start"] and b["end"] <= sp[1] + 0.01:
            yield r


def _our_window(b, r):
    """Where a beat is inside a render's file: its window when that render was made, less where the render starts."""
    a, e = (r.get("beats") or {}).get(b["id"], [b["start"], b["end"]])
    return a - r.get("offset", 0), e - r.get("offset", 0)


def _strip_out(p, b, r):
    return os.path.join(paths.STRIPS, slugify(p["slug"], 100), (os.path.splitext(r["name"])[0] if r else "reference") + f"-{b['id']}.jpg")


def _strip_head(b, keys):
    """What stands over a scene's strips: what it should show, the person's note, and what else it borrows."""
    others = [k for k in b["refs"] if k not in keys]
    return " ".join(x for x in (f"{b['n']}. {b['title']} ({b['id']}).", b["on_screen"] or b["copy"], f"NOTE: {b['review']}" if b["review"] else "",
                                f"Also borrows {', '.join(others)}." if others else "") if x)


def beat_strip(p, b, r, out=None):
    """A scene of ours as a strip, under the strips of the scenes it borrows (BESIDE of them), in one picture: {"file", "refs",
    "references", "ours"} (the last two: the measured motion). r None: the references alone."""
    import strip
    lib = library()
    keys = _ref_keys(b, lib)
    path = paths.abspath(r["file"]) if r else None
    if not (path or keys):
        raise ValueError(f"{b['id']} has no render and borrows no scene")
    head = _strip_head(b, keys)

    def make(to):
        n, parts, found = 12 if len(keys) + bool(r) > 1 else None, [], {"refs": keys, "references": [], "ours": None}
        for key in keys:
            title, said, sheet, m = _ref_part(key, lib[key], n)
            found["references"].append(m)
            parts.append((title, said, sheet))
        if r:
            a, e = _our_window(b, r)
            got = _stills(path, a, e, n or strip.count(e - a))
            if not got:
                raise ValueError(f"no frames of {b['id']} in {r['name']}")
            found["ours"] = strip.motion(path, a, e)
            parts.append((f"OURS  {r['name']}", strip.words(found["ours"]), strip.sheet(*zip(*got))))
        strip.picture(parts, to, head)
        return found
    return _made(out or _strip_out(p, b, r), [head, [[k, lib[k]["start"], lib[k]["end"], _mtime_of(lib[k])] for k in keys], _our_window(b, r) if r else None,
                                       os.path.getmtime(path) if r else None], make)


def test_frames(p, b, r, tool=False):
    """The newest test frames of a cut's Blender scene (cut.test_take), when they are what there is to look at: no finished render
    shows the scene (r is None), or they are newer than the one that does. {"take", "folder", "nums", "said"}, or None. `tool`: said
    to an AI that asks with film_sheet, which has arguments and no flags."""
    import cut
    d = _hf_known(p["slug"])
    if not d or not cut.is_cut(d):
        return None
    try:
        s = next((s for s in cut.load(d)["scenes"] if s["id"] == b["id"]), {})
        got = cut.test_take(d, b["id"]) if (s.get("source") or {}).get("engine") == "blender" else None
        if not got:
            return None
        take, folder, nums = got
        seq = cut.frames_in(folder)
        if r and os.path.getmtime(cut.frame_path(folder, seq, nums[-1])) <= r["mtime"]:
            return None
        said = [f"Test frames, not the final render: frame{'s' if len(nums) > 1 else ''} {', '.join(map(str, nums))} (take {take['id']}). How the scene moves can't be judged from them."]
        since = next((t for t in reversed(cut.scene_takes(d, b["id"])) if not cut.take_trouble(d, t) and t.get("source_hash") and not t.get("test") and not t.get("partial")), None)
        if since and since["n"] > take["n"]:
            said.append(f"The whole scene was rendered after them (take {since['id']}): put the film together to see it.")
        elif take.get("source_hash") != cut.source_hash(s["source"], take.get("deps")):
            said.append("The scene's files or frame range have changed since they were made: test again to see that.")
        elif r:
            said.append(f"They are newer than {r['name']}: " + (f'ask again with `render`: "{r["name"]}"' if tool else f"add --render {r['name']}") + " to see the scene as it is there.")
    except (cut.CutError, OSError):
        return None
    return {"take": take, "folder": folder, "seq": seq, "nums": nums, "said": " ".join(said)}


def test_strip(p, b, t, out=None):
    """The test frames of a Blender scene, large, under the strips of the scenes it borrows, in one picture: {"file", "refs", "references"}.
    Kept under a name no render has, so nobody has compared the scene with its reference by looking at a test."""
    import cut, strip
    from PIL import Image
    lib = library()
    keys, take = _ref_keys(b, lib), t["take"]
    files = [cut.frame_path(t["folder"], t["seq"], k) for k in t["nums"]]
    files = files if len(files) <= 12 else [files[round(i * (len(files) - 1) / 11)] for i in range(12)]
    head = _strip_head(b, keys)

    def make(to):
        parts, refs = [], []
        for key in keys:
            title, said, sheet, m = _ref_part(key, lib[key], 12)
            refs.append(m)
            parts.append((title, said, sheet))
        got = [(Image.open(f), os.path.basename(x)) for x, f in ((x, frame_jpg(x, 0, 960)) for x in files) if f]
        if not got:
            raise ValueError(f"the test frames of {b['id']} can't be read ({rel(t['folder'])})")
        fps, first = float(take.get("fps") or 24), t["nums"][0]
        num = lambda name: int(cut.SEQ_RE.match(name).group(2))
        parts.append((f"TEST FRAMES  take {take['id']}", t["said"], strip.sheet([im for im, _ in got], [f"frame {num(n)}, {(num(n) - first) / fps:.2f} s" for _, n in got], few=True)))
        strip.picture(parts, to, head)
        return {"refs": keys, "references": refs}
    return _made(out or os.path.join(paths.STRIPS, slugify(p["slug"], 100), f"test-{slugify(str(take['id']))}-{b['id']}.jpg"),
                 [head, t["said"], [[k, lib[k]["start"], lib[k]["end"], _mtime_of(lib[k])] for k in keys], [[f, os.path.getmtime(f)] for f in files]], make)


def _in_numbers(x):
    """What the strips measured, in a few words: ours, then each reference."""
    say = lambda m: f"{m['dur']:.1f} s, still {m['still'] * 100:.0f}%"
    return "; ".join(([f"ours {say(x['ours'])}"] if x.get("ours") else []) + [f"reference {say(m)}" for m in x.get("references") or [] if m])


def _pictured(p, b):
    """The renders a picture of this scene beside its references was made of, newest first: [(render, what was kept with it)]."""
    had = ((r, load_json(os.path.splitext(_strip_out(p, b, r))[0] + ".json")) for r in _all_covering(p["renders"], b))
    return [(r, x) for r, x in had if isinstance(x, dict) and x.get("refs") and x.get("ours")]


def _same_scene(b, r, was):
    """Is this scene the same in two renders, to look at and as it moves? Measured once, then kept."""
    import strip
    if r["name"] == was["name"]:
        return True
    try:
        sides = [(paths.abspath(x["file"]), *_our_window(b, x)) for x in (r, was)]
        kept = os.path.join(CACHE, hashlib.sha1(json.dumps(["same", sides, [os.path.getmtime(s[0]) for s in sides]]).encode()).hexdigest()[:20] + ".json")
        had = load_json(kept)
        if not (isinstance(had, dict) and "same" in had):
            had = {"same": strip.same(*sides)}
            os.makedirs(CACHE, exist_ok=True)
            write_json(kept, had)
        return had["same"]
    except OSError:
        return False


def _new_to_see(p, b, r, keys):
    """Has this scene, as render r shows it, changed since the last picture of it (or is there none, or was that beside others)?"""
    was = next(((x, had) for x, had in _pictured(p, b) if x["name"] != r["name"] and x["mtime"] <= r["mtime"]), None)
    return not was or not set(keys) <= set(was[1]["refs"]) or not _same_scene(b, r, was[0])


def next_look(p, b, lib=None):
    """What a scene that borrows one needs before it is the person's to review: "render" (nothing to look at yet), "look" (it
    changed since it was last compared with its references, or never was), or None when nothing. None too for a scene that is
    locked, was already handed over, or has a note of the person's: from then on their words lead. And None when no picture of
    them together can be made here: what can't be looked at never holds a scene up."""
    lib = lib if lib is not None else library()
    if _persons(p, b) or b.get("passed"):
        return None
    keys = _ref_keys(b, lib)
    if not keys:
        return None
    r = _covering(p["renders"], b)
    if not r:
        return "render"
    seen = {x.get("render") for x in _looks(b) if set(keys) <= set(x.get("refs") or [x.get("ref")])}
    was = next((x for x in p["renders"] if x["name"] in seen), None)   # the newest it was compared in
    return None if was and _same_scene(b, r, was) else "look"


def _persons(p, b):
    """Has the person locked this scene, or left a note on it?"""
    return bool(b.get("locked") or b["review"] or any(x.get("note") for x in b["log"]) or any(x.get("beat") == b["id"] for x in p.get("pins", [])))


def _looks(b):
    """The times this scene was compared with a scene it still borrows."""
    return [x for x in b.get("compared") or [] if isinstance(x, dict) and x.get("ref") in b["refs"]]


def record_look(slug, beat_id, gaps, render=None):
    """What differs between a scene and its references, kept with the scene against the render whose picture was looked at:
    the one named, or the only one pictured since the last time. Returns (the render's name, the gaps); none: it matches."""
    p = production(slug)
    b = _beat_arg(p, beat_id)
    if not all(g.strip() for g in gaps):
        raise ValueError("a gap is empty: say what differs, or write none when the scene matches")
    gaps = [g for g in (" ".join(g.split()) for g in gaps) if g.lower().rstrip(".") != "none"]
    if not _ref_keys(b, library()):
        raise ValueError(f"{b['id']} " + ("borrows no scene to compare it with" if not b["refs"] else
                                          "can't be compared here: no picture can be made of the scene it borrows. Mark it review when it is done"))
    if not _covering(p["renders"], b):
        raise ValueError(f"{b['id']} isn't rendered yet: render it, then compare")
    had, done = _pictured(p, b), {x.get("render") for x in _looks(b)}
    stem = lambda n: os.path.splitext(os.path.basename(n))[0]
    shown = _covering(p["renders"], b)
    if not render and test_frames(p, b, shown):   # (what was looked at last may be the test: then no render is guessed)
        raise ValueError(f"{b['id']} has test frames newer than {shown['name']}, and those are what its picture shows now. Look at the render you compare "
                         f"({paths.CLI} film sheet {slug} --beat {b['id']} --render {shown['name']}), and name it here too: --render {stem(shown['name'])} (`render` in film_sheet and film_mark)")
    if render:
        had = [x for x in had if stem(x[0]["name"]) == stem(render)]
    else:
        last = next((i for i, x in enumerate(had) if x[0]["name"] in done), len(had))
        had = had[:last] or had[:1]
    if not had:
        raise ValueError(f"no picture of {b['id']} beside its reference was made" + (f" of {render}" if render else "") + f" yet. Make one, open it, then say what differs: {paths.CLI} film sheet {slug} --beat {b['id']}" + (f" --render {render}" if render else ""))
    if len(had) > 1:
        raise ValueError(f"{b['id']} has pictures of {', '.join(stem(x[0]['name']) for x in had)}: add --render with the one you looked at (its name is over OURS)")
    r, x = had[0]
    if r["name"] in done:
        raise ValueError(f"{b['id']}: what differs in {r['name']} is kept already")
    update_beat(slug, b["id"], {"compared": {"at": today(), "render": r["name"], "ref": x["refs"][0], "refs": x["refs"], "gaps": gaps,
                                             **({"still": x["ours"]["still"]} if x.get("ours") else {}),
                                             **({"ref_still": x["references"][0]["still"]} if (x.get("references") or [None])[0] else {})}})
    return r["name"], gaps


def _each_strip(p, beats, rs=None):
    """[(beat, its picture or the sentence that says why there is none)], several at a time."""
    from concurrent.futures import ThreadPoolExecutor

    def one(b):
        try:
            return b, beat_strip(p, b, _covering(rs if rs is not None else p["renders"], b))
        except Exception as e:   # noqa: BLE001  (a picture that can't be made never stops a render or a brief)
            return b, f"no picture: {e}"
    with ThreadPoolExecutor(3) as ex:
        return list(ex.map(one, beats))


def compare_lines(slug, name):
    """After a render: the picture of every scene it shows that borrows one and changed since its last picture, and what to do."""
    p, lib = production(slug), library()
    beats = [(b, _ref_keys(b, lib)) for b in p["beats"] if (_covering(p["renders"], b) or {}).get("name") == name]
    new = [b for b, keys in beats if keys and _new_to_see(p, b, _covering(p["renders"], b), keys)]
    old = [b for b, keys in beats if keys and b not in new and not b.get("passed") and not _persons(p, b)]
    owed = {b["id"] for b in old if next_look(p, b, lib) == "look"}
    out = []
    if new:
        out.append(f"\nBefore you go on, open every picture below: each scene that is new or changed, under its reference ({len(new)}).")
        for b, x in _each_strip(p, new):
            out.append(f"  {b['id']}: " + (x if isinstance(x, str) else f"{rel(x['file'])}  ({_in_numbers(x)})") + ("  The person's note or lock leads here." if _persons(p, b) else ""))
        out.append(f"For each, say what differs (none when it matches), fix it and render again. Only a headline on a background is a gap, unless the reference is that too.\n"
                   f"  {paths.CLI} film mark {slug} <beat> wip --render {os.path.splitext(name)[0]} --gaps \"<gap>\" \"<gap>\"   (or: --gaps none)")
    left = {} if any((r.get("name") == name and r.get("beat")) for r in p["renders"]) else _not_in_film(p)
    if left:
        out.append("\nPlanned with a reference, but no scene of the film has their id: " + ", ".join(f"{i} ({k})" for i, k in left.items()))
    for said, ids in (("Unchanged, and not compared yet", [b["id"] for b in old if b["id"] in owed]),
                      ("Unchanged since you named what differs", [b["id"] for b in old if b["id"] not in owed and _looks(b)[-1].get("gaps")]),
                      ("Unchanged since you found them to match: mark each review", [b["id"] for b in old if b["id"] not in owed and not _looks(b)[-1].get("gaps")])):
        if ids:
            out.append(f"\n{said}: {', '.join(ids)}.")
    return out


def _not_in_film(p):
    """{id: the scene it borrows} of the planned scenes a HyperFrames film has no composition of that id for (yet)."""
    had = {b["id"] for b in p["beats"]}
    plan = (load_json(os.path.join(ROOT, p["review_file"]), {}) or {}).get("beats") if p["engine"] == "hyperframes" else None
    return {k: v["refs"][0] for k, v in (plan if isinstance(plan, dict) else {}).items() if k not in had and isinstance(v, dict) and v.get("refs")}


def refs_in_motion(p):
    """Before a scene is built: the strip of the scene it borrows."""
    lib = library()
    todo = [*((b["id"], k) for b in p["beats"] if next_look(p, b, lib) == "render" for k in _ref_keys(b, lib)),
            *((i, k) for i, k in _not_in_film(p).items() if k in lib and shutil.which("ffmpeg"))]

    def one(key):
        try:
            x = ref_strip(key)
            return f"{rel(x['file'])}  {x['words']}"
        except Exception as e:   # noqa: BLE001  (never in the way of the brief it ends)
            return f"no picture: {e}"
    return ["", "How the borrowed scenes move (open each picture before you build its scene):"] + [f"  {i}: {k}  {one(k)}" for i, k in todo] if todo else []


def cmd_strip(a):
    """A scene as a motion strip: a library scene (film/sNN), or a beat of a film of ours."""
    said = paths.missing("ffmpeg", "Seeing how a scene moves")
    if said:
        sys.exit(said)
    if "/" in a.what:
        x = ref_strip(a.what)
        print(f"{rel(x['file'])}\n{x['words']}")
        return
    p = production(a.what) or sys.exit(f"no film called {a.what} ({paths.CLI} film list)")
    b = _beat_arg(p, a.beat or sys.exit(f"which scene? {paths.CLI} film strip {a.what} <beat>"))
    r = _covering(p["renders"], b) or sys.exit(f"{b['id']} isn't rendered yet")
    x = beat_strip(p, {**b, "refs": []}, r, os.path.join(paths.STRIPS, slugify(p["slug"], 100), os.path.splitext(r["name"])[0] + f"-{b['id']}-alone.jpg"))
    import strip
    print(f"{rel(x['file'])}\n{strip.words(x['ours'])}")


# ---------- CLI ----------
def fmt_t(t):
    return "  ?  " if t is None else f"{int(t // 60)}:{t % 60:05.2f}"


def ago(ts):
    s = dt.datetime.now().timestamp() - ts
    return f"{int(s // 60)}m ago" if s < 3600 else f"{int(s // 3600)}h ago" if s < 86400 else f"{int(s // 86400)}d ago"


def cmd_list(_):
    for s in summaries():
        st = {}
        for b in s["beats"]:
            st[b["status"]] = st.get(b["status"], 0) + 1
        lat = s["latest"]
        print(f"{s['slug']:<30} {s['engine']:<11} " + (f"{(s['folder'] or '-'):<20} " if paths.FOLDERS else "") + f"{len(s['beats']):>2} beats  " + " ".join(f"{k}:{v}" for k, v in st.items())
              + (f"   latest {lat['name']} ({ago(lat['mtime'])})" if lat else "   no render yet"))


def cmd_status(a):
    p = production(a.slug) or sys.exit(f"no film called {a.slug} ({paths.CLI} film list)")
    lib = library()
    print(f"# {p['title']}  ({p['engine']}, {p['dir']})")
    if p["message"]:
        print(f"News: {p['message']}")
    print(f"Plan: {p['storyboard']}   {fmt_t(p['duration'])}   made in {('the profile ' + p['style']) if p.get('style') and p['style'] != 'none' else 'no profile (as the reference)' if p.get('style') else 'the project default'}   motion {p['profile'] or '-'}   board {p['board'] or '-'}")
    if p.get("style") and p["style"] != "none":
        print(f"  Read the profile before building: {paths.CLI} profile show {p['style']}")
    for line in plugins.film_lines(p):   # what installed plug-ins say about the film
        print(line)
    for w in p["warnings"]:
        print(f"! {w}")
    for line in hand.lines(p):
        print(line)
    print()
    for b in p["beats"]:
        print(f"{b['n']:>2}. [{b['status']:<8}] {b['id']:<22} {fmt_t(b['start'])}-{fmt_t(b['end'])}  {b['title']}")
        if b.get("locked"):
            print("       LOCKED: ask the person before changing this scene")
        for r in b["refs"]:
            s = lib.get(r)
            print(f"       ref {r}: {s['title'] if s else 'NOT IN LIBRARY'}")
        if b["review"]:
            print(f"       NOTE: {b['review']}")
        if b["log"]:
            last = b["log"][-1]
            print(f"       last fix ({last.get('at')}, {last.get('render')}): {last.get('done')}")
        looks, step = _looks(b), next_look(p, b, lib)
        if looks or step:
            print("       " + (f"compared with its reference in {looks[-1].get('render')}: {'; '.join(map(str, looks[-1].get('gaps') or ['it matches']))}" if looks else "not compared with its reference yet")
                  + ({"look": "; changed since: compare it again" if looks else "", "render": "; render it first"}.get(step, "")))
    print()
    if p["renders"]:
        print("Renders (newest first):")
        for r in p["renders"][:6]:
            span = f" covers {fmt_t(r['span'][0])}-{fmt_t(r['span'][1])}" if r.get("span") and r.get("beat") else ""
            flags = (" [times changed since]" if r["stale"] else "") + (" [code changed since]" if r["code_newer"] else "")
            print(f"  {r['file']}  {ago(r['mtime'])}{span}{flags}{('  ' + r['note']) if r.get('note') else ''}")
    else:
        print("No render yet.")
    sn = [(k, v) for k, v in p.get("sound_notes", {}).items() if v.get("note")]
    if sn:
        print(f"\nOpen sound notes ({paths.CLI} sound show " + p["slug"] + " for the beat grid and every effect):")
        for k, v in sn:
            print(f"  [{k}] {v.get('kind', '')} {v.get('label', '')} ({fmt_t(v.get('start'))}-{fmt_t(v.get('end'))}): {v['note']}")
    op = [x for x in p.get("pins", []) if x.get("status") != "done"]
    if p.get("notes_mode") == "manual":
        print(f"\nNotes: MANUAL. The person hands notes over in a prompt: work only on the notes a prompt names, and leave the other open notes alone.")
    else:
        print(f"\nNotes: AUTO. Open notes are yours to fix as they come in. When you're done with them, keep listening: "
              f"run `{paths.CLI} film watch {p['slug']}` in the background; it returns with the next notes.")
    if op:
        print(f"\nOpen notes at a moment ({len(op)}; close each with `{paths.CLI} film note-done {p['slug']} <id> --done \"...\"`):")
        for x in op:
            print(f"  {note_line(p, x)}")
    todo = [b for b in p["beats"] if b["status"] in ("changes",)] or [b for b in p["beats"] if b["status"] in ("todo", "wip")]
    if todo:
        print(f"\nNext: beat {todo[0]['n']} `{todo[0]['id']}` ({todo[0]['status']})")


# ---------- context: a new session's brief of a film, so an agent starts from it instead of reading the code ----------
CONTEXT_LIMIT = 12000          # characters (about 3k tokens); past it the brief is cut, with a pointer to the rest
_KNOWN = {"storyboard.json": "the plan beat by beat (this brief reads it)", "cues.json": "every time in the film (the beats' cues below)",
          "assets.json": "what made each still and clip (prompt, model, source)", "sound.json": "the mix: music, voice and effect tracks",
          "takes.json": "alternatives for each sound track, the chosen one marked", "review.json": "the person's review notes",
          "words.json": "words the person changed by hand in the app, over the lines in the code (Spliced's own)",
          "theme.json": "colours and typefaces the person set by hand in the app, over the profile's (Spliced's own)",
          "hand.json": "what the person changed by hand in the app (film status says it; Spliced's own)"}
_EXPORT = re.compile(r"^export\s+(?:default\s+)?(?:async\s+)?(?:const|let|var|function\*?|class|type|interface|enum)\s+([A-Za-z_$][\w$]*)", re.M)
_EXPORT_LIST = re.compile(r"^export\s*(?:type\s*)?\{([^}]*)\}", re.M)
_DEFINES = re.compile(r"^(?:const|function)\s+([A-Z][\w$]*)", re.M)


def _clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 3].rstrip() + "..."


def _header(name, text):
    """The first line of a file's header comment (or a Markdown file's first heading, a Python file's docstring)."""
    lines = [x.strip() for x in text.splitlines()[:40]]
    for x in lines:
        if not x or x.startswith(("#!", "# ///", "# requires", "# dependencies", "import ", "'use ", '"use ')):
            continue
        if name.endswith(".md"):
            return x.lstrip("#").strip()
        for mark in ("//", "/**", "/*", "*", "#", '"""', "'''"):
            if x.startswith(mark):
                return x[len(mark):].strip(" */\"'") or None
        return None
    return None


CONTEXT_READ = 256 * 1024   # a film's code file is far smaller: anything bigger is named with its size, not read


def _plain_file(path):
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)   # lstat: a link is not followed, so it is not a plain file
    except OSError:
        return False


def _file_line(path, name):
    try:
        text = paths.read_text(path, CONTEXT_READ)
    except (OSError, ValueError):
        return f"{name}  {os.path.getsize(path) // 1024} KB"
    out = f"{name}  {text.count(chr(10)) + (0 if text.endswith(chr(10)) or not text else 1)} lines"
    what = _KNOWN.get(name) or _header(name, text)
    if what:
        out += f"  {_clip(what, 110)}"
    if name.endswith((".tsx", ".ts", ".jsx", ".js")):
        ex = list(dict.fromkeys(_EXPORT.findall(text) + [w.split(" as ")[-1].strip() for g in _EXPORT_LIST.findall(text) for w in g.split(",") if w.strip()]))
        defs = [d for d in dict.fromkeys(_DEFINES.findall(text)) if d not in ex]
        if ex:
            out += f"\n      exports: {', '.join(ex[:12])}" + (f" +{len(ex) - 12} more" if len(ex) > 12 else "")
        if defs:
            out += f"\n      also defines: {', '.join(defs[:12])}" + (f" +{len(defs) - 12} more" if len(defs) > 12 else "")
    return out


def _flat_cues(v, pre=""):
    """A cue's inner timings, flattened: {"logo": 0.25, "card": {"in": 1}} -> ["logo .25", "card.in 1"]."""
    out = []
    for k, x in (v.items() if isinstance(v, dict) else []):
        if k.startswith("_"):
            continue
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            out.append(f"{pre}{k} {round(x, 3):g}")
        elif isinstance(x, list) and len(x) == 2 and all(isinstance(y, (int, float)) for y in x):
            out.append(f"{pre}{k} {round(x[0], 3):g}-{round(x[1], 3):g}")
        elif isinstance(x, dict):
            out += _flat_cues(x, f"{pre}{k}.")
    return out


def _beat_cues(cues, b):
    """One line per place cues.json times a beat: its scene windows when it has several, the scene's own inner times,
    and any other top-level table keyed by the beat's cue (e.g. cues.beat.<id>)."""
    keys = b["cue"] if isinstance(b["cue"], list) else [b["cue"]]
    out = []
    for k in keys:
        sc = (cues.get("scenes") or {}).get(k)
        if len(keys) > 1 and sc is not None:
            w = [sc["start"], sc["end"]] if isinstance(sc, dict) and "start" in sc else sc if isinstance(sc, list) else None
            if w:
                out.append(f"scenes.{k} {fmt_t(w[0])}-{fmt_t(w[1])}")
        inner = _flat_cues({x: y for x, y in sc.items() if x not in ("start", "end")}) if isinstance(sc, dict) else []
        if inner:
            out.append(f"scenes.{k}: " + ", ".join(inner))
        for top, tab in cues.items():
            if top in ("scenes", "fps", "duration", "board") or top.startswith("_") or not isinstance(tab, dict) or not isinstance(tab.get(k), dict):
                continue
            inner = _flat_cues(tab[k])
            if inner:
                out.append(f"{top}.{k}: " + ", ".join(inner))
    return [_clip(x, 220) for x in out]


def _sound_line(p):
    d = os.path.join(ROOT, p["dir"])
    sj = load_json(os.path.join(d, "sound.json"), {}) or {}
    tracks = sj.get("tracks") or []
    if not tracks:
        return f"none in sound.json yet ({paths.CLI} sound show {p['slug']} takes a finished mix apart)"
    try:
        tk = takes(p["slug"], p)["tracks"]
    except (KeyError, OSError):
        tk = {}
    lanes = {}
    for t in tracks:
        lanes.setdefault(t.get("lane") or "music", []).append(t)
    parts = []
    for t in lanes.get("music", []):
        ch = (tk.get(t.get("id")) or {}).get("chosen")
        parts.append(f"music {os.path.basename(t.get('file', '')) or t.get('id')}" + (f" (take {ch})" if ch else ""))
    for lane, word in (("voice", "voice line"), ("sfx", "effect")):
        n = len(lanes.get(lane, []))
        if n:
            parts.append(f"{n} {word}{'s' if n > 1 else ''}")
    parts += [f"{len(v)} {k}" for k, v in lanes.items() if k not in ("music", "voice", "sfx")]
    return ", ".join(parts) + f"  ({paths.CLI} sound show {p['slug']} for the beat grid)"


def _assets_lines(slug):
    try:
        r = assets(slug)
    except (KeyError, OSError):
        return []
    items = r.get("assets") or []
    if not items:
        return [f"Assets: none in {r.get('dir') or 'the film’s public folder'}"]
    stacks, seen, units = {s["id"]: s for s in r.get("stacks", [])}, set(), []
    for x in items:   # a stack (a render's frames) counts as one
        sid = x.get("stack")
        if sid in stacks:
            if sid in seen:
                continue
            seen.add(sid)
            frames = [y for y in items if y.get("stack") == sid]
            units.append({**x, "name": os.path.basename(stacks[sid]["pattern"]), "uses": [u for y in frames for u in y["uses"]], "frames": len(frames)})
        else:
            units.append(x)
    by = {}
    for x in units:
        by[f"{x['kind']} {x['type']}"] = by.get(f"{x['kind']} {x['type']}", 0) + 1
    unused = [os.path.join(x["dir"], x["name"]) if x["dir"] != "." else x["name"] for x in units if not x["uses"]]
    out = [f"Assets in {r['dir']}: {len(units)}" + (" (a stack of frames counts once)" if seen else "") + ", "
           + ", ".join(f"{n} {k}{'s' if n > 1 else ''}" for k, n in sorted(by.items(), key=lambda kv: -kv[1]))]
    if unused:
        out.append(f"  unused ({len(unused)}): " + ", ".join(unused[:8]) + (f" +{len(unused) - 8} more" if len(unused) > 8 else ""))
    out.append(f"  where each is used and what made it: {paths.CLI} film assets {slug}")
    return out


def _plan_line(b, words, lib):
    """A beat's plan in one line, for an AI that no longer sees it on screen: what is on screen (when the words above
    aren't it), the motion roles, the change into it, and the scenes it borrows with their titles."""
    out = []
    if b.get("on_screen") and b["on_screen"] != words:
        out.append(f"on screen \"{_clip(b['on_screen'], 140)}\"")
    if b.get("roles"):
        out.append("roles " + ", ".join(map(str, b["roles"])))
    tr = b.get("transition_in") or b.get("transition")
    if tr:
        out.append(f"in {_clip(tr, 40)}")
    if b.get("refs"):
        out.append("refs " + ", ".join(f"{r} \"{_clip((lib.get(r) or {}).get('title') or 'not in the library', 40)}\"" for r in b["refs"][:MAX_REFS]))
    return "; ".join(out)


def context(slug, limit=CONTEXT_LIMIT):
    """Everything a new session needs to pick a film up, as plain text of about 3k tokens: the plan, open notes by beat,
    the cues, a map of the film's files, its assets and sound, and the next commands. Built from what `film status`
    reads (production), so the two never disagree."""
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug} ({paths.CLI} film list)")
    cli, L = paths.CLI, []
    L.append(f"# {p['title']} ({slug}): brief for a new session")
    L.append(f"Start from this, not from the film's code; open only the files a note touches. Everything: {cli} film status {slug}")
    L.append("")
    if p.get("message"):
        L.append(f"Message: {_clip(p['message'], 300)}")
    L.append(f"Format: {p.get('format') or '?'}, {p.get('fps') or '?'} fps, {fmt_t(p['duration']).strip()}, {len(p['beats'])} beats ({p['engine']}, {p['dir']})")
    if p.get("spec"):
        L.append(f"Built from film.json: change it (scene types and moves: {cli} film scenes), then {cli} film compile {slug}. Never edit index.html or compositions/ it writes.")
    style = p.get("style")
    if style and style != "none":
        L.append(f"Profile: {style}  (read it before changing the look: {cli} profile show {style})")
    else:
        L.append("Profile: " + ("none, the references recreated as they are" if style == "none" else "the project default"))
    L += plugins.film_lines(p)   # what installed plug-ins say about the film
    if p["engine"] == "remotion":
        L.append(f"Motion profile: {p.get('profile') or '-'}  (moves come from motion('{p.get('profile')}'); {cli} motion checks it)")
    rs = p.get("renders") or []
    if rs:
        r = rs[0]
        flags = ["code changed since" if r.get("code_newer") else "code unchanged since"] + (["times changed since"] if r.get("stale") else [])
        L.append(f"Latest render: {r['file']} ({ago(r['mtime'])}, {'beat ' + r['beat'] if r.get('beat') else 'whole film'}; {', '.join(flags)})")
        whole = next((x for x in rs if not x.get("beat")), None)
        if whole and whole is not r:
            L.append(f"  last whole render: {whole['file']} ({ago(whole['mtime'])}" + ("; code changed since" if whole.get("code_newer") else "") + ")")
    else:
        L.append("Latest render: none yet")
    for w in p.get("warnings", [])[:3]:
        L.append(f"! {w}")
    L += hand.lines(p, 15)
    L.append("Notes: " + ("MANUAL, work only on the notes a prompt names" if p.get("notes_mode") == "manual" else "AUTO, open notes are yours to fix"))
    # open notes, each under its beat
    nb, pin_beat = {b["id"]: b for b in p["beats"]}, {x["id"]: x for x in p.get("pins", [])}
    under, other = {}, []
    for kind, nid, t, note in open_notes(p):
        if kind == "beat":
            bid = nid
        elif kind == "note":
            bid = (pin_beat.get(nid) or {}).get("beat")
        else:
            bid = next((b["id"] for b in reversed(p["beats"]) if b["start"] is not None and t is not None and t >= b["start"] - 0.001), None)
        pin = pin_beat.get(nid) if kind == "note" else None
        if pin:
            line = note_line(p, pin, _clip(note, 260))
        else:
            line = (f"[{nid}] beat note: " if kind == "beat" else f"[{nid}] sound {fmt_t(t).strip()}: ") + _clip(note, 260)
        (under.setdefault(bid, []) if bid in nb else other).append(line)
    n_open = sum(map(len, under.values())) + len(other)
    cues = load_json(os.path.join(ROOT, p["cues"]), {}) or {} if p.get("cues") else {}
    L += ["", f"Beats ({n_open} open note{'s' if n_open != 1 else ''}; ids in [brackets]):"]
    shown, act, lib = 0, None, library()
    several_acts = len({b.get("act") for b in p["beats"]}) > 1 or any(b.get("act") not in (None, "", "Film") for b in p["beats"])
    for b in p["beats"]:
        if several_acts and b.get("act") != act:
            act = b.get("act")
            L.append(f"  {act}:")
        words = b.get("copy") or b.get("on_screen") or ""
        L.append(f"{b['n']:>2}. {b['id']}  {fmt_t(b['start']).strip()}-{fmt_t(b['end']).strip()}  [{b['status']}]" + (f"  \"{_clip(words, 140)}\"" if words else "")
                 + ("  LOCKED: ask the person before changing this scene" if b.get("locked") else ""))
        plan = _plan_line(b, words, lib)
        if plan:
            L.append(f"      plan: {plan}")
        if b.get("vo"):
            L.append(f"      vo: \"{_clip(b['vo'], 120)}\"")
        for c in _beat_cues(cues, b) if cues else []:
            L.append(f"      cues {c}")
        for x in under.get(b["id"], []):
            shown += 1
            if shown <= 25:
                L.append(f"      NOTE {x}")
    for x in other:
        shown += 1
        if shown <= 25:
            L.append(f"   NOTE (film-wide) {x}")
    if shown > 25:
        L.append(f"   ... {shown - 25} more open notes: {cli} film notes {slug}")
    L += ["", f"Sound: {_sound_line(p)}" if p["engine"] == "remotion" else f"Sound: {cli} sound show {slug}"]
    # the film's folder, file by file
    d = os.path.join(ROOT, p["dir"])
    files = []
    for dp, dn, fn in os.walk(d):
        dn[:] = sorted(x for x in dn if not x.startswith(".") and x not in ("node_modules", "__pycache__", "renders", "out", "snapshots", "exports"))
        # the film's own files only: a link could lead anywhere (a .env), and a pipe or device would never finish reading
        files += [os.path.join(dp, f) for f in sorted(fn) if not f.startswith(".") and not f.endswith((".pyc",) + VIDEO_EXT + IMG_EXT + AUDIO_EXT)
                  and _plain_file(os.path.join(dp, f))]
    L += ["", f"Files ({p['dir']}/):"]
    for f in files[:25]:
        L.append("  " + _file_line(f, os.path.relpath(f, d)))
    if len(files) > 25:
        L.append(f"  ... {len(files) - 25} more files")
    if p["engine"] == "remotion":
        L += [""] + _assets_lines(slug)
    first = next((b for b in p["beats"] if under.get(b["id"]) and not b.get("locked")), None) or next((b for b in p["beats"] if b["status"] in ("changes", "todo", "wip")), None)
    bid = first["id"] if first else "<beat>"
    L += ["", "Next:",
          f"  render one beat:     {cli} film render {slug} --beat {bid} --fixes <note ids> --note \"what changed\" --background",
          f"  then:                {cli} film render-status {slug}, and look: {cli} film sheet {slug} --beat {bid}",
          f"  file the person's feedback: {cli} film note {slug} <0:12.50 | beat> \"...\" --by chat",
          f"  close fixed notes:   {cli} film done {slug} <ids> --done \"what changed\"   (partly done: {cli} film note-reply {slug} <id> \"...\")",
          f"  set a beat's status: {cli} film mark {slug} <beat> wip|review   (approved is the person's lock: ask before changing a locked scene)",
          f"  a beat's references: {cli} film refs {slug} <beat> --add <film/sNN>"]
    text = "\n".join(L)
    if len(text) > limit:
        cut = text[:limit].rsplit("\n", 1)[0]
        text = cut + f"\n... cut at about {limit // 4} tokens. The rest: {cli} film status {slug}, {cli} film notes {slug}, {cli} film assets {slug}"
    return text


def cmd_context(a):
    print(context(a.slug))
    for line in refs_in_motion(production(a.slug)):
        print(line)


def cmd_move(a):
    p = move_film(a.slug, a.folder)
    name = next((f["name"] for f in paths.FOLDERS if f["folder"] == p["folder"]), "")
    print(f"{a.slug}: " + (f"in {name} ({p['folder']}/)" if name else "in no folder") + f". Renders: {p['renders_dir']}/")


def cmd_new(a):
    if getattr(a, "cut", False):
        return cut_new(a)
    ways = plugins.film_new()   # other ways to start a film, from installed plug-ins (FILM_NEW)
    given = [o for o in ways if getattr(a, "with_" + o.replace("-", "_"), None)]
    if bool(a.board) + len(given) != 1:
        sys.exit("film new needs --board \"<board>\" (a Remotion film from a board)"
                 + "".join(f", or --{o} {w.get('metavar') or '<value>'} ({w.get('help') or 'from the plug-in ' + w['plugin']})" for o, w in ways.items()))
    if given:
        o = given[0]
        return ways[o]["start"](a.slug, getattr(a, "with_" + o.replace("-", "_")), a.folder)
    p = new_from_board(a.slug, a.board, folder=a.folder)
    print(f"Started {p['dir']}: {len(p['beats'])} beats from the board {a.board!r}.")
    print(f"  {p['storyboard']}  (the plan: fill in on_screen, copy, roles; set composition once it's registered in Root.tsx)")
    print(f"  {p['dir']}/cues.json  (times seeded from the references' lengths: put them on the beat grid)")
    if p["folder"]:
        print(f"  in the folder {p['folder']}/: its renders go to {p['renders_dir']}/")
    print("Open it in Spliced: spliced open, then Build.")
    for line in refs_in_motion(p):
        print(line)


def cut_new(a):
    import cut
    if not SLUG_RE.match(a.slug) or ".." in a.slug:
        sys.exit(f"{a.slug!r} is not a film name: letters, digits, dots, dashes and underscores")
    if a.slug in slugs():
        sys.exit(f"there is already a film called {a.slug}")
    if not re.match(r"^\d+x\d+\Z", a.format or ""):
        sys.exit("--format is WIDTHxHEIGHT, like 1920x1080")
    folder = paths.clean_folder(a.folder) if a.folder else ""
    d = os.path.join(paths.folder_path(folder) if folder else VIDEOS_DIR, a.slug)
    try:
        cut.new(d, title=a.title or "", fmt=a.format, fps=int(a.fps) if float(a.fps).is_integer() else a.fps)
    except cut.CutError as e:
        sys.exit(str(e))
    print(f"Started {rel(d)}/cut.json: a film made as a cut, {a.format} at {a.fps:g} fps.")
    print(f"  Add a scene: {paths.CLI} film cut {a.slug} <scene> --title \"...\" [--blend file.blend --frames 1-168] [--prompt \"...\" --len 6]")
    print(f"  Give it a take: {paths.CLI} film take {a.slug} <scene> <clip.mp4 or a folder of frames>")


def _secs(x, fps):
    """A time into a take: seconds (5.5), m:ss (0:05.5) or frames (132f, at the film's frame rate)."""
    x = str(x).strip()
    if x == "":
        return ""
    if x.endswith("f") and x[:-1].isdigit():
        return int(x[:-1]) / float(fps)
    return parse_time(x)


def cmd_cut(a):
    import cut
    d = _hf_known(a.slug)
    if not d or not os.path.isfile(os.path.join(d, "cut.json")):
        sys.exit(f"{a.slug} is not a film made as a cut ({paths.CLI} film new {a.slug} --cut starts one)")
    if not a.scene:
        print(cut.text(d, a.slug))
        return
    try:
        fps = cut.load(d).get("fps") or 24
        tracks = set(((load_json(os.path.join(d, "takes.json"), {}) or {}).get("tracks") or {}).keys())
        msg = cut.set_scene(d, a.scene, title=a.title, after=a.after, first=a.first, start=_secs(a.start, fps) if a.start is not None else None,
                            end=_secs(a.end, fps) if a.end is not None else None, length=a.len, prompt=a.prompt, blend=a.blend,
                            frames=a.frames, note=a.note, refs=[x.strip() for x in a.refs.split(",") if x.strip()] if a.refs is not None else None,
                            drop=a.drop, sound_tracks=tracks)
    except (cut.CutError, ValueError) as e:
        sys.exit(f"{a.slug}: {e}")
    print(f"{a.slug}: {msg}")
    print(cut.text(d, a.slug))


def cmd_take(a):
    """A take for a cut's scene (a clip or a frame folder), or for a sound track (sound.json)."""
    import cut
    d = _hf_known(a.slug)
    if d and os.path.isfile(os.path.join(d, "cut.json")) and any(x["id"] == a.track for x in cut.load(d)["scenes"]):
        try:
            t = cut.add_take(d, a.track, a.file, fps=a.fps, name=a.name, note=a.note, brief=a.brief, model=a.model, via=a.via,
                             tokens=a.tokens, seconds=a.seconds, use=a.use)
        except cut.CutError as e:
            sys.exit(f"{a.slug}: {e}")
        plays = cut.load(d)
        now = next(x for x in plays["scenes"] if x["id"] == a.track).get("take") == t["id"]
        print(f"{a.slug} {a.track}: added take {t['id']} ({t['kind']}, {t['dur']:g} s)" + (", and the film plays it" if now else
              f". Play it: {paths.CLI} film take-use {a.slug} {a.track} {t['id']}"))
        return
    t = add_take(a.slug, a.track, a.file, a.name, a.note, a.offset, a.label)
    print(f"{a.slug} {a.track}: added take {t['id']}")


def cmd_take_use(a):
    import cut
    d = _hf_known(a.slug)
    if d and os.path.isfile(os.path.join(d, "cut.json")) and any(x["id"] == a.track for x in cut.load(d)["scenes"]):
        try:
            t = cut.use_take(d, a.track, a.take)
        except cut.CutError as e:
            sys.exit(f"{a.slug}: {e}")
        print(f"{a.slug} {a.track}: now plays {t['id']} \"{t.get('name', '')}\"")
        return
    print(f"{a.slug} {a.track}: now plays {a.take}" + ("" if use_take(a.slug, a.track, a.take)["applied"] else " (recorded; wire it into the mix by hand)"))


def film_profile(spec, film_dir, logo=True):
    """The look a film.json film is made in, for the compiler: its profile's palette, typefaces and motion, and its
    logo copied into the film (assets/profile/logo.svg), so everything the film shows ships with it.
    "profile": "<slug>" names one; none named is the project's default; "none" (or a kit motion: soft, material,
    apple, splice) is the kit's own look. logo=False only looks, and copies nothing."""
    import hfmotion
    slug = spec.get("profile") if isinstance(spec, dict) else None
    if slug is None:
        slug = profiles.default()
    if not slug or slug == "none":
        return {}
    try:
        p = profiles.get(slug)
    except KeyError:
        if slug in hfmotion.BASES:
            return {"motion": {"base": slug}}
        raise hf.SpecError(f"no profile called {slug!r} ({paths.CLI} profile lists them; \"none\" for the kit's own look)")
    out = {"motion": {k: v for k, v in (p.get("motion") or {}).items() if k != "from"}, "palette": p.get("palette") or [],
           "fonts": {role: {"family": fam, "source": src} for role, fam, src in
                     (("headline", p["font"], p["font_source"]), ("text", p["text_font"], p["text_font_source"])) if fam}}
    src = profiles.logo_source(p["slug"]) if logo else None
    if src:
        dst = os.path.join(film_dir, "assets", "profile", "logo.svg")
        with open(src, "rb") as f:
            data = f.read()
        try:
            with open(dst, "rb") as f:
                same = f.read() == data
        except OSError:
            same = False
        if not same:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with paths.writing(dst, "wb", keep=True) as f:
                f.write(data)
        out["logo"] = "assets/profile/logo.svg"
    return out


def look_profile(d, spec):
    """The same for a hand edit and for what the app shows of it, from a plan or a film written as code (hfkit)."""
    import hfkit
    try:
        return film_profile({"profile": hfkit.front_matter(d).get("profile") or None} if spec.get("code") else spec, d, logo=False)
    except (hf.SpecError, OSError, ValueError):
        return {}


def cmd_compile(a):
    d = hf_dir(a.slug)
    if not os.path.isfile(os.path.join(d, "film.json")):
        sys.exit(f"no film.json for {a.slug}: write {rel(os.path.join(d, 'film.json'))} first ({paths.CLI} film scenes lists what it takes)")
    try:
        spec = hf.load(d)
        print(f"{a.slug}: " + hf.summary(hf.compile_film(d, film_profile(spec, d))))
    except hf.SpecError as e:
        sys.exit(f"{a.slug}: {e}")
    for line in hand.overwritten(d):
        print(line)


def cmd_kit(a):
    """The film kit in a HyperFrames film written as code (hfkit.py): start one, or bring its kit and profile up to date."""
    import hfkit
    if getattr(a, "all", False):
        done = [s for s, d in hf_dirs().items() if hfkit.has_kit(d)]
        for s in done:
            refresh_kit(hf_dirs()[s], quiet=False, slug=s)
        if not done:
            print("No HyperFrames film here has the film kit yet: spliced film kit <slug> starts one")
        return
    if not a.slug:
        sys.exit("film kit <slug>: the film to start or bring up to date (or --all)")
    try:
        d = hf_dir(a.slug)
    except KeyError as e:
        sys.exit(str(e))
    fm = hfkit.front_matter(d)
    board = getattr(a, "board", None)
    beats = None
    if board:   # a new film, one beat per beat of the board, each paired with the scene it borrows (Build shows them side by side)
        if any(os.path.isfile(os.path.join(d, f)) for f in ("index.html", "film.json")):
            sys.exit(f"{a.slug} is already started: --board starts a new film from a board")
        bd = find_board(board)
        if bd is None:
            sys.exit(f"no board called {board!r} ({paths.CLI} board list)")
        beats = board_beats(bd.get("items", []))
        if not beats:
            sys.exit(f"the board {board!r} has no beats yet")
        if not a.profile and bd.get("style"):
            a.profile = bd["style"]
    name = a.profile or fm.get("profile") or (profiles.default() or "none")
    fmt = a.format or fm.get("format") or "1920x1080"
    if not re.fullmatch(r"\d{3,4}x\d{3,4}", fmt):
        sys.exit(f"--format is WIDTHxHEIGHT, e.g. 1920x1080 or 1080x1920, not {fmt!r}")
    if a.profile and fm and fm.get("profile") != a.profile:
        _set_front(d, "profile", a.profile)
    try:
        r = hfkit.write(d, film_profile({"profile": name}, d), name, fmt, force=a.force, **({"title": board, "first": beats[0]["id"]} if beats else {}))
    except (hf.SpecError, ValueError) as e:
        sys.exit(f"{a.slug}: {e}")
    if beats and r["started"]:
        hf._write(os.path.join(d, "STORYBOARD.md"), hfkit.board_storyboard(board, fmt, name, board, beats))
        write_json(os.path.join(d, "review.json"), {"beats": {b["id"]: {"refs": [b["ref"]]} for b in beats if b["ref"]}})
        print(f"{len(beats)} beats from the board {board!r}, each named in STORYBOARD.md with the scene it borrows:")
    where = rel(d)
    if r["started"]:
        print(f"Started {where}/, a HyperFrames film written as code, in the profile {name} ({fmt}):")
        print("  STORYBOARD.md            the plan: one frame per beat, naming its composition (Build reads it)")
        print("  index.html               the film: one clip per beat; Spliced keeps the block between <!-- spliced:kit --> in <head>")
        print("  compositions/open.html   a first beat, built on the kit")
        print("  kit/                     motion.js (Spliced.motion), 3d.js (Spliced.three), profile.js: the kit's, never edit them")
        print(f"How to write a beat: {paths.CLI} film guide code   (3D: {paths.CLI} film guide 3d)")
    else:
        print(f"{a.slug}: the film kit is current ({name})" if not r["written"] else f"{a.slug}: " + ", ".join(r["written"]))
    if beats and r["started"]:
        for line in refs_in_motion(production(a.slug)):
            print(line)
    if r["kept"]:
        print("  changed by hand, so left as they are (--force replaces them): " + ", ".join(r["kept"]))
    if os.path.isfile(os.path.join(d, "film.json")):
        print(f"  built from film.json: {paths.CLI} film compile {a.slug} puts the kit in its page, for its html scenes")


def _set_front(d, key, value):
    p = os.path.join(d, "STORYBOARD.md")
    with open(p, encoding="utf-8") as f:
        md = f.read()
    m = re.match(r"^---\n(.*?)\n---", md, re.S)
    if not m:
        return
    lines = [l for l in m.group(1).splitlines() if not l.startswith(key + ":")] + [f"{key}: {value}"]
    with paths.writing(p, keep=True) as f:
        f.write("---\n" + "\n".join(lines) + "\n---" + md[m.end():])


def refresh_kit(d, quiet=True, slug=""):
    """A code film's kit/ brought up to date with this Spliced and its profile (before a render, on kit update)."""
    import hfkit
    if not hfkit.has_kit(d):
        return []
    fm = hfkit.front_matter(d)
    name = fm.get("profile") or (profiles.default() or "none")
    try:
        r = hfkit.write(d, film_profile({"profile": name}, d), name, fm.get("format") or "1920x1080")
    except (hf.SpecError, ValueError) as e:
        print(f"{slug or rel(d)}: the film kit wasn't brought up to date: {e}", flush=True)
        return []
    if not quiet and (r["written"] or r["kept"]):
        print(f"{slug or rel(d)}: " + ", ".join(r["written"] + [f"{k} (changed by hand, kept)" for k in r["kept"]]), flush=True)
    return r["written"]


def cmd_specimen(a):
    d = hf_dir(a.slug)
    if os.path.isfile(os.path.join(d, "film.json")) and not a.force:
        sys.exit(f"{a.slug} already has a film.json (--force writes the specimen over it)")
    hf.write_specimen(d, a.profile)
    print(f"Wrote the kit specimen to {rel(d)}/film.json: every scene type, every arrival, leaving and scene change.")
    cmd_compile(a)


def _compiled_dir(slug):
    """A film.json film's folder, compiled if its plan is newer than its code."""
    d = hf_dir(slug)
    if not os.path.isfile(os.path.join(d, "film.json")):
        sys.exit(f"no film.json for {slug}: {paths.CLI} film scenes says how to write one")
    idx = os.path.join(d, "index.html")
    if not os.path.isfile(idx) or os.path.getmtime(os.path.join(d, "film.json")) > os.path.getmtime(idx) + 0.5:
        try:
            hf.compile_film(d, film_profile(hf.load(d), d))
        except hf.SpecError as e:
            sys.exit(f"{slug}: {e}")
    return d


def parse_ops(words):
    """Edits from the command line: JSON (one edit or a list), or a short form:
    set <scene> field=value ..., retime <scene> <seconds>, move <scene> before|after|to <x>, remove <scene>."""
    text = " ".join(words).strip()
    if text.startswith(("{", "[")):
        try:
            return json.loads(text)
        except ValueError as e:
            raise hf.SpecError(f"the edits aren't valid JSON: {e}")
    if not words:
        raise hf.SpecError("no edit given")
    op, rest = words[0], words[1:]

    def val(v):
        try:
            return json.loads(v)
        except ValueError:
            return v
    if op == "set" and len(rest) >= 2:
        return {"op": "set", "scene": rest[0], "set": {k: (None if v == "" else val(v)) for k, _, v in (x.partition("=") for x in rest[1:])}}
    if op == "film" and rest:
        return {"op": "film", "set": {k: (None if v == "" else val(v)) for k, _, v in (x.partition("=") for x in rest)}}
    if op == "retime" and len(rest) == 2:
        return {"op": "retime", "scene": rest[0], "dur": val(rest[1])}
    if op == "move" and len(rest) == 3 and rest[1] in ("before", "after", "to"):
        return {"op": "move", "scene": rest[0], rest[1]: val(rest[2])}
    if op == "remove" and len(rest) == 1:
        return {"op": "remove", "scene": rest[0]}
    raise hf.SpecError("edits: " + "; ".join(f"{k}: {v}" for k, v in hf.OPS.items()))


def cmd_edit(a):
    d = hf_dir(a.slug)
    try:
        if a.file:
            with open(sys.stdin.fileno() if a.file == "-" else a.file, encoding="utf-8") as f:
                ops = json.load(f)
        else:
            ops = parse_ops(a.edit)
        p = hf_film(a.slug)
        locked = {b["id"]: b["n"] for b in (p or {}).get("beats", []) if b.get("locked")}
        unlocked = []
        done, r = hf.edit_film(d, ops, lambda spec: film_profile(spec, d), locked=locked, unlock=a.unlock, unlocked=unlocked)
    except (hf.SpecError, ValueError, OSError) as e:
        sys.exit(f"{a.slug}: {e}")
    print(f"{a.slug}: " + "; ".join(done))
    print(f"{r['scenes']} scenes, {r['duration']:g}s" + (f"; missing media: {', '.join(r['missing'])}" if r["missing"] else ""))
    for line in hand.overwritten(d):
        print(line)
    for sid in dict.fromkeys(unlocked):   # changed with the person's yes: no longer the scene they locked
        try:
            update_beat(a.slug, sid, {"status": "wip"})
            print(f"unlocked scene {locked[sid]} ({sid}): it is wip now, for the person to look at again")
        except KeyError:
            pass
    film_ops = [o for o in (ops if isinstance(ops, list) else [ops]) if isinstance(o, dict) and o.get("op") == "film"]
    rest = [sid for sid in locked if sid not in unlocked]
    if rest and any(set((o.get("set") or {})) & {"theme", "motion", "profile", "format"} for o in film_ops):
        print(f"! this changes how locked scenes look too ({', '.join(rest)}): tell the person")


def cmd_check(a):
    import hfcli
    if _hf_known(a.slug) and os.path.isfile(os.path.join(hf_dir(a.slug), "cut.json")):
        return cut_check(a)
    d = _compiled_dir(a.slug) if os.path.isfile(os.path.join(hf_dir(a.slug), "film.json")) else hf_dir(a.slug)
    if not os.path.isfile(os.path.join(d, "index.html")):
        sys.exit(f"no HyperFrames film called {a.slug}")
    if not hfcli.available():
        sys.exit(f"HyperFrames can't run here: it needs Node 22 or newer ({paths.CLI} doctor)")
    for line in hand.overwritten(d) if not os.path.isfile(os.path.join(d, "film.json")) else []:
        print(line)
    paths.keep_in(d)
    try:
        r = subprocess.run(hfcli.argv("check", "--json", at=d), cwd=hfcli.start(d), capture_output=True, text=True, env=hfcli.env(), timeout=a.timeout)
    except subprocess.TimeoutExpired:
        sys.exit(f"{a.slug}: the check took longer than {a.timeout}s and was stopped")
    out = r.stdout
    try:
        report = json.loads(out[out.index("{"):])
    except ValueError:
        tail = [l for l in (r.stderr or out).splitlines() if l.strip()][-6:]
        sys.exit(f"{a.slug}: HyperFrames' check didn't finish:\n" + "\n".join(tail))
    try:
        spec = hf.load(d)
    except hf.SpecError:
        spec = None
    print(f"{a.slug}: " + hf.summarize_check(report, spec, a.limit, a.all))
    if not spec:
        import hfkit
        fits = hfkit.fitting(d, hf_compositions(_text(os.path.join(d, "index.html"))))
        for line in hfkit.typed_lines(fits):
            print(line)
        if not a.shapes and any(v is not None for v in fits.values()):
            print(f"  its words in every shape (wide, square, portrait, tall): {paths.CLI} film check {a.slug} --shapes")
    saved = (report.get("saved") or {}).get("report")
    if saved and os.path.isfile(saved):
        print(f"  full report: {rel(saved)}")
    try:
        past = check_shapes(a, d, spec) if a.shapes else False
    except KeyboardInterrupt:
        print("stopped", file=sys.stderr)
        sys.exit(130)
    if past or not report.get("ok"):
        sys.exit(1)


def check_shapes(a, d, spec):
    """The words of a film written as code, in the four shapes (hfshapes.py). True when some don't fit, or it couldn't be told."""
    import hfkit
    import hfshapes
    if spec:
        print("  --shapes is for films written as code: Spliced lays out a film from a plan in every shape itself")
        return False
    try:
        pages = {"index.html": paths.read_text(os.path.join(d, "index.html"))}
        comps = hf_compositions(pages["index.html"])
        fits = hfkit.fitting(d, comps)
        mine = [c for c in comps if fits.get(c["id"]) is not None]
        if not mine:
            print("  no scene calls Spliced.fit, so this film is for its own shape only: nothing to look at in the others")
            return False
        for c in comps:
            src = os.path.normpath(c["src"])
            if not (os.path.isabs(src) or src.startswith("..")):
                pages[src] = paths.read_text(os.path.join(d, src))
        size = next((tuple(int(m.group(k)) for k in (1, 2)) for m in [re.search(r'data-width="(\d{2,5})" data-height="(\d{2,5})"', pages["index.html"])] if m), None)
        if not size:
            raise hfshapes.NoMeasure("its index.html doesn't say the frame's size (data-width and data-height)")
        found = hfshapes.measure(d, mine, pages, size, a.timeout)
    except (hfshapes.NoMeasure, OSError, ValueError) as e:
        print(f"  NOT measured in every shape: {e}")
        return True
    others = [c["id"] for c in comps if fits.get(c["id"]) is None]
    said, wrong = hfshapes.lines(found, hfshapes.shape_of(*size))
    print(f"{a.slug} in every shape: " + ("NOT OK" if wrong else "ok"))
    print("\n".join(said))
    if others:
        print(f"  not looked at: {', '.join(others)} (no Spliced.fit: made for one shape)")
    return wrong


def cut_check(a):
    import cut
    try:
        found = cut.check(hf_dir(a.slug))
    except cut.CutError as e:
        sys.exit(f"{a.slug}: {e}")
    errors = [x for x in found if x[0] == "error"]
    shown = found if a.all else found[:a.limit] if a.limit else found
    print(f"{a.slug}: " + (f"NOT OK: {len(errors)} error{'s' if len(errors) != 1 else ''}" if errors else "ok")
          + f", {sum(x[0] == 'warning' for x in found)} warnings")
    for level, sid, msg in shown:
        print(f"  {level} {sid + ': ' if sid else ''}{msg}")
    if errors:
        sys.exit(1)


def cmd_guide(a):
    import hfguide
    prof = None
    if a.film:
        try:
            spec = hf.load(hf_dir(a.film)) or {}
            prof = {**(film_profile(spec, hf_dir(a.film)).get("motion") or {}), **(spec.get("motion") or {})}
        except (hf.SpecError, KeyError):
            prof = None
    print(hfguide.guide(a.topic, a.arg, prof))


LOCK_REFUSED = "Only the person locks or unlocks a scene, in the app"


def cmd_mark(a):
    if getattr(a, "agent", False):
        p = production(a.slug) or sys.exit(f"no film called {a.slug} ({paths.CLI} film list)")
        b = next((x for x in p["beats"] if x["id"] == a.beat), None)
        if a.status == "approved" or (b and b["status"] == "approved" and a.status != "approved"):
            sys.exit(f"{LOCK_REFUSED}" + (f": scene {b['n']} ({b['id']}) is locked; ask the person before changing it." if b and b["status"] == "approved" else
                                           ". Set todo, wip or review as you work."))
    if a.gaps:
        at, gaps = record_look(a.slug, a.beat, a.gaps, a.render)
        print(f"{a.slug}/{a.beat}: " + (f"{len(gaps)} gap{'s' if len(gaps) > 1 else ''} kept for {at}. Fix, then render it" if gaps else f"kept: it matches its reference in {at}"))
    if a.status == "review":
        p = production(a.slug) or sys.exit(f"no film called {a.slug} ({paths.CLI} film list)")
        b = next((x for x in p["beats"] if x["id"] == a.beat), None)
        todo = b and next_look(p, b)
        if todo and not __import__("person").at_keyboard():   # (a person says so when they like, here or in the app)
            r = _covering(p["renders"], b)
            which = f" --render {r['name']}" if r and test_frames(p, b, r) else ""   # (a newer test would be shown otherwise)
            sys.exit(f"{a.slug}/{b['id']} isn't ready for review: it borrows a scene, and " + (f"isn't rendered yet: {paths.CLI} film render {a.slug} --beat {b['id']}" if todo == "render" else
                     f"{'changed since it was' if _looks(b) else 'was never'} compared with it. Open {paths.CLI} film sheet {a.slug} --beat {b['id']}{which}, then: "
                     f"{paths.CLI} film mark {a.slug} {b['id']} wip{which} --gaps \"<gap>\" \"<gap>\"   (or: --gaps none)"))
    p = update_beat(a.slug, a.beat, {"status": a.status}, done=a.done)
    b = next(x for x in p["beats"] if x["id"] == a.beat)
    print(f"{a.slug}/{a.beat}: {b['status']}" + (" (note filed in the log)" if a.done is not None else ""))


def git_rev():
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return sha + ("+dirty" if dirty else "")
    except Exception:
        return ""


# ---------- a render in the background: for an agent whose tool call can't wait the minutes a render takes ----------
RENDER_JOBS = os.path.join(paths.CACHE, "renders")
# Runs the render, its output into the log, and writes how it ended into the job file. argv: log, job file, the command.
_RENDER_WRAP = (f"import sys; sys.path[0] = {paths.TOOLS!r}\n"   # (Spliced's own modules, and nothing of the folder it runs in)
                "import json, subprocess, datetime, writefile\n"
                "log, job, cmd = sys.argv[1], sys.argv[2], sys.argv[3:]\n"
                "import os, person\n"   # (whose render it is, asked here and said again: whoever started this may be gone by the time the render asks)
                "film = cmd[3] if cmd[2:3] == ['render'] else ''\n"
                "with person.passing(film, person.asked(film)) as how, writefile.anew(log) as f:\n"
                "    code = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, pass_fds=how['pass_fds'], env={**os.environ, **how['env']})\n"
                "j = json.load(open(job)); j.update(exit=code, ended=datetime.datetime.now().isoformat(timespec='seconds'))\n"
                "with writefile.writing(job) as f:\n    json.dump(j, f, indent=1)\n")   # (in one step: whoever asks meanwhile never finds it empty)


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def render_job(slug):
    """The film's last background render: {id, started, args, log, pid, exit?, ended?, state: running|done|failed|lost}, or None."""
    try:
        at = paths.inside(RENDER_JOBS, f"{slug}.json")
    except ValueError:
        return None
    j = load_json(at) if os.path.dirname(at) == os.path.realpath(RENDER_JOBS) else None   # (a film's name, never a path)
    if not j:
        return None
    j["state"] = ("done" if j["exit"] == 0 else "failed") if "exit" in j else "running" if _pid_alive(j.get("pid")) else "lost"
    return j


_MADE = re.compile(r"^(\S.*\.(?:mp4|mov|webm|m4v|gif))  \(v\d+", re.M)   # the line a render ends with: "<file>  (v3, looks)"
_DONE_OF = [re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%"), re.compile(r"\b(\d+)\s*/\s*(\d+)\b")]


def _job_log(j, after=None):
    """The text of a background render's log, its last 200 KB (`after`: what came after so many bytes, as bytes): only a plain file of its own in
    RENDER_JOBS, whatever path the job's record names. The record is a file in the project, which anything that could
    write there could point at another file (a key), and the app and the connector show what a log says."""
    name = os.path.basename(str(j.get("log") or ""))
    none = "" if after is None else b""
    if not re.fullmatch(r"[\w.-]+\.log", name):
        return none
    try:
        fd = os.open(os.path.join(RENDER_JOBS, name), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return none
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            return none
        if after is not None:
            f.seek(after)
            return f.read()
        f.seek(max(0, st.st_size - 200000))
        return f.read().decode("utf-8", errors="replace")


def render_progress(slug):
    """The film's last background render as the app follows it: render_job plus `progress` (0 to 1, or None when
    its log doesn't say), `said` (its last line) and, once it has finished, `file` (the video it made)."""
    j = render_job(slug)
    if not j:
        return None
    text, step = _job_log(j), None
    import reshape
    files = list(dict.fromkeys(x.strip() for x in reversed(_MADE.findall(text))))[::-1]   # (each once, in the order the end of the log has them)
    for step in reshape.STEP.finditer(text):   # several shapes, one after another: how far the one at work is
        pass
    args = j.get("args") or []
    if ("--format", "gif") in zip(args, args[1:]):   # (the videos they were made from are in the log too)
        files = [x for x in files if x.endswith(".gif")]
    text = text[step.end() if step else 0:][-20000:]
    lines = [l.strip() for l in text.replace("\r", "\n").splitlines() if l.strip()]
    prog = None
    for l in reversed(lines[-30:]):   # the newest line that says how far it is: "45%", or "135/300" frames
        m = _DONE_OF[0].search(l)
        if m:
            prog = float(m.group(1)) / 100
            break
        m = _DONE_OF[1].search(l)
        if m and int(m.group(2)) > 0 and int(m.group(1)) <= int(m.group(2)):
            prog = int(m.group(1)) / int(m.group(2))
            break
    if lines and hosted.on() and re.match(r"[\w.]*(Error|Exception)\b.*\[Errno ", lines[-1]):   # (a render that broke off: the system's words, and a path)
        lines[-1] = writefile.NOWHERE
    return {**j, **({"step": {"n": int(step[1]), "of": int(step[2]), "shape": step[3]}} if step else {}), "files": files, "progress": None if prog is None else round(min(1.0, max(0.0, prog)), 3), "said": lines[-1][:320] if lines else "",
            **({"file": files[-1]} if files and j["state"] == "done" else {})}


# ---------- the sizes a film exports at (the app's Export sheet, `film render --resolution`) ----------
def film_size(p):
    """The film's own size (width, height): its format, else its page's, else 1920x1080."""
    m = re.match(r"(\d+)x(\d+)", str(p.get("format") or ""))
    if not m and p["engine"] == "hyperframes":
        try:
            with open(os.path.join(hf_dir(p["slug"]), "index.html"), encoding="utf-8", errors="replace") as f:
                page = f.read()
            w, h = (re.search(rf'data-{k}="(\d+)"', page) for k in ("width", "height"))
            return (int(w.group(1)), int(h.group(1))) if w and h else (1920, 1080)
        except OSError:
            pass
    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)


def _preset(w, h, short):
    """HyperFrames' name for an output size it can render larger than the page (--resolution), or None."""
    shape = "landscape" if w * 9 == h * 16 else "portrait" if w * 16 == h * 9 else "square" if w == h else None
    return shape and {1080: shape, 1440: f"{shape}-1440p", 2160: f"{shape}-4k"}.get(short)


def export_sizes(p):
    """[{id, label, width, height, own}]: 720p, 1080p and 4K where the film's size allows (by its shorter side, the
    shape kept, even whole pixels), and its own size. Remotion renders any of them. HyperFrames renders larger only by
    a whole multiple (its --resolution); a smaller one is the full render scaled down."""
    w, h = film_size(p)
    short, out = min(w, h), []
    for side in sorted({720, 1080, 2160, short}):
        W, H = w * side / short, h * side / short
        if any(abs(x - round(x)) > 1e-6 or round(x) % 2 for x in (W, H)) and side != short:
            continue
        if p["engine"] == "hyperframes" and side > short and (side % short or not _preset(w, h, side)):
            continue
        out.append({"id": "4k" if side == 2160 else f"{side}p", "label": "4K" if side == 2160 else f"{side}p", "width": round(W), "height": round(H), "own": side == short})
    return out


def video_size(path):
    """A video's (width, height), or None when it can't be read."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=30)
        w, h = r.stdout.strip().split(",")[:2]
        return int(w), int(h)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def export_info(slug, file=""):
    """What the Export sheet shows: the sizes, the film's length, and the size of the render on screen (`file`, one of
    the film's whole renders) when it can be saved as it is."""
    p = production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    r = next((r for r in p["renders"] if r["file"] == file and not r.get("beat")), None)
    size = None
    import gif, reshape
    if r:
        path = paths.media(r["file"])
        size = video_size(path) if path else None
        size = size if size and not gif.reusable(p, r, path, "mp4") else None   # (one a plug-in keeps from being used: the film is rendered)
    ready = (gif.source(p, 0, r["name"], current=True) if r else None) or gif.source(p, 0)   # (neither is the film as it is now: it is rendered first)
    return {"gif": {"sizes": gif.sizes(*film_size(p)), "usual": gif.size_in(*film_size(p))["id"], "large": gif.LARGE, "video": {k: ready[k] for k in ("file", "version", "width", "height")} if ready else None},
            "shapes": reshape.about(p), "looked": reshape.seen(p), "sizes": export_sizes(p), "duration": p.get("duration"), "render": {"file": r["file"], "width": size[0], "height": size[1]} if size else None}


def _wanted_size(a, p):
    """The size `--resolution` names, or None without it."""
    wanted = str(getattr(a, "resolution", None) or "").lower()
    if not wanted:
        return None
    sizes = export_sizes(p)
    got = next((x for x in sizes if x["id"] == wanted), None)
    if not got:
        sys.exit(f"{a.slug} renders at {', '.join(x['id'] for x in sizes)}, not {wanted!r}")
    return got


def _export_choice(a):
    """What was chosen in the Export sheet, for plug-ins' rendered(): {resolution, options: {row: choice}} or None."""
    try:
        options = json.loads(getattr(a, "export_options", None) or "null")
    except ValueError:
        options = None
    if options is None and not getattr(a, "resolution", None):
        return None
    return {"resolution": str(getattr(a, "resolution", None) or "").lower(), "options": options if isinstance(options, dict) else {}}


def _why_full(folder):
    """What to add to a render that failed: which disk is full, or nothing."""
    s = paths.full(os.path.expanduser("~"), folder)
    return f": {s}" if s else ""


def _moved(x, was, now):
    """What a program wrote about its files, with the folder they were moved to in place of the one they were made in."""
    if isinstance(x, dict):
        return {k: _moved(v, was, now) for k, v in x.items()}
    if isinstance(x, list):
        return [_moved(v, was, now) for v in x]
    return now + x[len(was):] if isinstance(x, str) and (x == was or x.startswith(was + os.sep)) else x


def _batch_rows(listed, batch):
    """(how many rows a batch has, the names of the videos whose row didn't finish), from the manifest HyperFrames wrote, else from the
    file of rows. A row that failed may have left a part of its video."""
    of = lambda x: x.get("rows") if isinstance(x, dict) else x
    rows = of(listed)
    if not isinstance(rows, list):
        rows = of(load_json(batch))
        return (len(rows) if isinstance(rows, list) else 0), set()
    return len(rows), {str(i) for i, r in enumerate(rows) if isinstance(r, dict) and r.get("status") not in (None, "completed")}


def _batch_failed(rows, lost, made, folder, listed):
    """How a batch that isn't whole ended, in a sentence."""
    if not lost:
        return f"render failed: {len(made)} of its videos were made, in {folder}/" if made else "render failed"
    if not made:
        return ("the batch's one row made no video" if rows == 1 else f"none of the {rows} rows made a video") + (f". {folder}/manifest.json says why" if listed else "")
    some = ", ".join(map(str, lost[:10])) + (f" and {len(lost) - 10} more" if lost[10:] else "")
    return (f"{len(lost)} of {rows} rows made no video: row{'s' if len(lost) > 1 else ''} {some} (counted from 0, as the videos are named). "
            f"The other {len(made)} {'is' if len(made) == 1 else 'are'} in {folder}/" + (", with a manifest.json that says why" if listed else ""))


def _scaled_down(out, size):
    """HyperFrames has no smaller render: the full one, scaled to size in its place."""
    print(f"$ (ffmpeg) scaling to {size['width']}x{size['height']}", flush=True)
    with paths.beside(out, ".part.mp4") as tmp:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", f"scale={size['width']}:{size['height']}:flags=lanczos", "-c:v", "libx264", "-crf", "16",
                            "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", tmp])
        if r.returncode or not paths.settle(tmp, out):
            sys.exit("the render couldn't be scaled to that size" + _why_full(os.path.dirname(out)))


def render_in_background(a):
    """Start `film render` as its own process and return at once. One at a time per film. Either engine."""
    remotion_film(a.slug) or _hf_known(a.slug) or sys.exit(_no_film(a.slug))
    j = render_job(a.slug)
    if j and j["state"] == "running":
        sys.exit(f"a render of {a.slug} is already running (started {j['started']}): {paths.CLI} film render-status {a.slug}")
    mine = _blender_asked(a)
    if not (mine and blenderlock.here()) and _hand_to_app(a) is not None:   # (what the person asked for at their own keyboard is theirs, and the app couldn't tell)
        return
    os.makedirs(RENDER_JOBS, exist_ok=True)
    args = [a.slug, "--scale", str(a.scale), "--pad", str(a.pad)]
    batch = getattr(a, "batch", None)
    for flag, v in (("--beat", a.beat), ("--note", a.note), ("--fixes", a.fixes), ("--done", a.done), ("--quality", getattr(a, "quality", None)),
                    ("--variables", getattr(a, "variables", None)), ("--batch", os.path.abspath(batch) if batch else None),
                    ("--resolution", getattr(a, "resolution", None)), ("--export-options", getattr(a, "export_options", None)),
                    ("--shape", getattr(a, "shape", None)), ("--format", getattr(a, "format", None)), ("--of", getattr(a, "of", None))):   # (the job runs from the project)
        if v:
            args += [flag, str(v)]
    args += [f for f, on in (("--test", getattr(a, "test", False)), ("--no-assemble", getattr(a, "no_assemble", False))) if on]
    jid = hashlib.sha1(f"{a.slug}{time.time()}".encode()).hexdigest()[:6]
    job, log = os.path.join(RENDER_JOBS, f"{a.slug}.json"), os.path.join(RENDER_JOBS, f"{a.slug}-{jid}.log")
    write_json(job, {"id": jid, "slug": a.slug, "started": dt.datetime.now().isoformat(timespec="seconds"), "args": args[1:], "log": rel(log), "pid": None})
    with person.passing(a.slug, mine) as how:
        p = subprocess.Popen([sys.executable, "-c", _RENDER_WRAP, log, job, sys.executable, os.path.abspath(__file__), "render", *args], pass_fds=how["pass_fds"],
                             env={**os.environ, "SPLICED_RENDER_HERE": "1", **how["env"]}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=ROOT)
        how["taken"](30)
    j = load_json(job) or {}
    if "exit" not in j:  # (a render that failed at once has already written how it ended)
        j["pid"] = p.pid
        write_json(job, j)
    print(f"{a.slug}: rendering in the background ({jid}){', beat ' + a.beat if a.beat else ''}. It takes minutes.\n"
          f"See how it is going: {paths.CLI} film render-status {a.slug}")


def queue_lines(slug):
    """A cut's render queue, a line a scene: rendering 74 of 168 frames, 23.7 s a frame, about 37 min left."""
    import cut
    q = cut.queue_state(slug)
    if not q:
        return []
    state = q.get("state")
    if state == "running" and not _pid_alive(q.get("pid")):
        state = "stopped"
    out = [f"Blender scenes ({'test frames, ' if q.get('test') else ''}{ {'running': 'rendering', 'done': 'finished', 'stopped': 'stopped'}.get(state, state)}, started {q.get('started', '')}):"]
    for sid, r in q.get("scenes", {}).items():
        st = r.get("state")
        if st == "rendering" and state == "stopped":
            st = "stopped"
        bits = {"unchanged": f"unchanged, take {r.get('take')}", "queued": "waiting its turn", "done": f"done, take {r.get('take')}",
                "rendering": f"rendering take {r.get('take')}: {r.get('done', 0)} of {r.get('total') or '?'} frames",
                "stopped": f"stopped at {r.get('done', 0)} of {r.get('total') or '?'} frames (render again to go on)"}.get(st, st)
        if st == "rendering" and r.get("spf"):
            bits += f", {r['spf']:g} s a frame" + (f", about {_dur_words(r['eta'])} left" if r.get("eta") else "")
        out.append(f"  {sid}: {bits}")
    if q.get("error") and state == "stopped":
        out.append(f"  {q['error']}")
    return out


def _dur_words(s):
    s = int(s or 0)
    return f"{s // 3600} h {s % 3600 // 60} min" if s >= 3600 else f"{max(1, s // 60)} min" if s >= 60 else f"{s} s"


def _blender_scenes(a, d):
    """Has this render of the cut in `d` Blender scenes to render: ones that changed, or with --test any; with --beat only those named?"""
    import cut
    try:
        only = [x.strip() for x in a.beat.split(",")] if a.beat else None
        return any((getattr(a, "test", False) or what != "unchanged") and (not only or s["id"] in only) for s, what, _, _ in cut.plan(d))
    except (cut.CutError, OSError):
        return False   # (said by the render itself)


def _part(a):
    """Is this only a part of a cut's render: test frames, some of its scenes, or its scenes and not the film?"""
    return bool(getattr(a, "test", False) or getattr(a, "beat", None) or getattr(a, "no_assemble", False))


def _blender_asked(a):
    """Did the person ask for this render themselves? Only looked into for a cut with Blender scenes to render: anything else is no,
    and nobody asks. Ends the command, with why, when Blender may not be started for whoever asked (blenderlock.may)."""
    import cut
    d = _hf_known(a.slug)
    if not d or not cut.is_cut(d) or getattr(a, "format", None) == "gif" and getattr(a, "of", None):
        return False
    if not _blender_scenes(a, d):
        return False
    mine = person.asked(a.slug) or person.at_keyboard()
    no = blenderlock.may(mine)
    if no:
        sys.exit(f"{a.slug}: {no}")
    return mine


def _hand_to_app(a):
    """A cut with Blender scenes to render, while this project's app is running: the app starts the render, so it runs
    outside whatever this command was started in (an agent's sandbox gives Blender no GPU) and goes on after the
    session that asked for it ends. Not for a render the app itself asked for. Returns the render as the app says it
    (render_progress), or None: then it is rendered from here."""
    import cut, projects, urllib.error, urllib.request
    d = _hf_known(a.slug)
    if not d or not cut.is_cut(d) or os.environ.get("SPLICED_RENDER_HERE") or not _blender_scenes(a, d):
        return None
    gif = getattr(a, "format", None) == "gif"
    if gif and _part(a):
        return None
    live = projects.running(ROOT, unsure=True)
    if not live or live.get("pid") in (os.getpid(), os.getppid()):
        return None
    import hosted
    asks = {"format": "gif", "resolution": getattr(a, "resolution", None), "of": getattr(a, "of", None)} if gif else {}
    asks.update({k: v for k, v in (("test", getattr(a, "test", False)), ("beat", a.beat), ("note", getattr(a, "note", None)),
                                   ("fixes", getattr(a, "fixes", None)), ("done", getattr(a, "done", None))) if v})
    if getattr(a, "no_assemble", False):
        asks["assemble"] = False
    req = urllib.request.Request(f"http://127.0.0.1:{int(live['port'])}/api/productions/{a.slug}/render", data=json.dumps(asks).encode(),
                                 headers={"Content-Type": "application/json", **hosted.local_headers(live)}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            got = r.read()
    except urllib.error.HTTPError as e:
        if e.code != 409:
            return None
        try:   # (the app has said no, for a reason that holds here too: another render at work, or Blender is off)
            why = json.loads(e.read())["error"]
        except (OSError, ValueError, KeyError, TypeError):
            return None
        sys.exit(str(why))
    except (OSError, ValueError):
        return None   # (the app couldn't take it: rendered from here instead)
    print(f"{a.slug}: the app started the render, so Blender runs outside this session, on the GPU. It takes a while.\n"
          f"See how it is going: {paths.CLI} film render-status {a.slug}   or in Studio.", flush=True)
    try:
        return json.loads(got)["job"] or {}
    except (ValueError, KeyError, TypeError):
        return {}


def _follow(slug, job):
    """Wait for a render the app started (_hand_to_app), saying what it says as it goes, and end as it ended. The app is
    asked how it goes: from inside an agent's sandbox this command can't tell whether another process is alive."""
    import hosted, projects, urllib.request

    def now():
        live = projects.running(ROOT, unsure=True)
        if live:
            try:
                q = urllib.request.Request(f"http://127.0.0.1:{int(live['port'])}/api/productions/{slug}/render", headers=hosted.local_headers(live))
                with urllib.request.urlopen(q, timeout=20) as r:
                    return json.loads(r.read())["job"]
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return render_job(slug)
    at, rest = 0, b""

    def said(last=False):
        nonlocal at, rest
        new = _job_log(job, at)
        at, rest = at + len(new), rest + new
        whole, cut_at = (rest, len(rest)) if last else (rest[:rest.rfind(b"\n") + 1], rest.rfind(b"\n") + 1)
        rest = rest[cut_at:]
        if whole:
            print(whole.decode("utf-8", errors="replace"), end="", flush=True)
    try:
        while True:
            j = now() or {}
            said()
            if j.get("id") != job["id"] or j.get("state") != "running":
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        sys.exit(f"\n{slug}: the render goes on in the app: {paths.CLI} film render-status {slug}")
    said(last=True)
    if j.get("id") != job["id"]:
        sys.exit(f"{slug}: another render has started since, so how this one ended isn't known: {paths.CLI} film render-status {slug}")
    if j.get("state") != "done":
        sys.exit(f"{slug}: the render {'failed' if j.get('state') == 'failed' else 'stopped without finishing'}: {paths.CLI} film render-status {slug}")


def cmd_render_status(a):
    j = render_job(a.slug)
    q = queue_lines(a.slug)
    if q and (not j or j["state"] != "running"):
        print("\n".join(q))
    if j and j["state"] == "running" and q:
        print("\n".join(q) + "\n")
    if not j:
        print(f"{a.slug}: no background render has been started ({paths.CLI} film render {a.slug} --background)")
        return
    says = {"running": "still rendering", "done": "finished", "failed": f"failed (exit {j.get('exit')})", "lost": "stopped without finishing (its process is gone)"}[j["state"]]
    print(f"{a.slug}: render {j['id']} {says}. Started {j['started']}" + (f", ended {j['ended']}" if j.get("ended") else "") + (f"  ({' '.join(j['args'])})" if j.get("args") else ""))
    tail = [l.rstrip() for l in _job_log(j).replace("\r", "\n").splitlines() if l.strip()][-(80 if j["state"] != "running" else 6):]
    if tail:
        print("\n" + "\n".join(tail))
    if j["state"] in ("failed", "lost"):
        sys.exit(1)


def _no_film(slug):
    return (f"no film called {slug}: a Remotion film (remotion/src/films/{slug}/storyboard.json) or a HyperFrames film "
            f"(videos/{slug}/ with index.html or film.json)")


def _hf_known(slug):
    try:
        d = hf_dir(slug)
    except KeyError:
        return None
    return d if any(os.path.isfile(os.path.join(d, f)) for f in ("index.html", "film.json", "cut.json")) else None


def _render_span(p, beat, pad):
    """The film time a render covers, and its label: the whole film, one beat (its id), or a run of beats as a growing
    timeline: "first..last" by id or beat number ("1..2")."""
    if not beat:
        return [0.0, p["duration"]], None
    def find(k):
        return next((x for x in p["beats"] if x["id"] == k or str(x["n"]) == k), None) or sys.exit(f"no beat {k}")
    ends = [find(k) for k in beat.split("..")] if ".." in beat else [find(beat)]
    run = p["beats"][ends[0]["n"] - 1:ends[-1]["n"]]
    if not run or any(b["start"] is None for b in run):
        sys.exit(f"beats {beat}: missing or without a window" + (" in cues.json" if p["engine"] == "remotion" else ""))
    span = [max(0.0, min(b["start"] for b in run) - pad), min(p["duration"], max(b["end"] for b in run) + pad)]
    return span, (run[0]["id"] if len(run) == 1 else f"{run[0]['n']}-{run[-1]['n']}")


def _render_file(slug, v, beat, label):
    return f"{slug}-v{v}" + ((f"-beats-{label}" if "-" in label and label[0].isdigit() else f"-{label}") if beat else "")


def _after_render(a, name, span):
    """What every render ends with: close the notes it fixes, list the ones still open in its span."""
    if a.fixes:
        closed, missing = close_notes(a.slug, [x.strip() for x in a.fixes.split(",") if x.strip()], a.done or a.note or "fixed", name + ".mp4")
        if closed:
            print(f"Closed {len(closed)} note{'s' if len(closed) > 1 else ''} as done in {name}: {', '.join(closed)}")
        if missing:
            print(f"! no note called {', '.join(missing)} ({paths.CLI} film notes {a.slug})")
    left = open_notes(production(a.slug), span)
    if left:
        print(f"\nStill open in this render's span ({len(left)}). Close each one this render fixes, or reply with what's left:")
        for kind, i, t, txt in left:
            print(f"  [{i}] {fmt_t(t)} {kind}: {txt[:110]}")
        print(f"  {paths.CLI} film done {a.slug} <id> --done \"what you changed\"     (or next time: render --fixes <id>,<id>)")
        print(f"  {paths.CLI} film note-reply {a.slug} <id> \"done so far, what's left\"")
    try:
        for line in compare_lines(a.slug, name + ".mp4"):
            print(line, flush=True)
    except Exception as e:   # noqa: BLE001  (the render is made: nothing after it may fail it)
        print(f"The scenes couldn't be put beside their references: {e}")


def _rendered(out, slug, engine, v, label, span, sidecar, batch=None, row=None, export=None, shape=None):
    """A render is finished: the plug-ins that finish renders get it (plugins.rendered), once, in the process that
    rendered it (a --background render runs this file again in a process of its own, and only that one calls it)."""
    plugins.rendered(os.path.abspath(out), {
        **({"export": export} if export else {}), **({"shape": shape} if shape else {}), "slug": slug, "engine": engine, "version": v, "beat": label, "span": list(span) if span else None, "file": rel(out),
        "sidecar": rel(sidecar) if sidecar else None, "project": ROOT, "batch": batch, "row": row})


def _worktree_line():
    main = paths.main_checkout()
    if main and paths.render_home() == main:
        print(f"This project is a git worktree: the render went to the main checkout ({main}), where Spliced lists it "
              f"with this worktree's films, and where it stays when the worktree is removed.")
    elif main:
        print(f"This project is a git worktree and keeps its renders here (spliced.json worktree_renders: worktree): "
              f"commit the render to share it; Spliced opened on {main} sees it once the branch is merged.")


# ---------- HyperFrames renders: the HyperFrames command line (hfcli.py), pinned and quiet ----------
HF_QUALITY = ("draft", "looks", "delivery")   # `hyperframes render --quality`: fast, the CLI's own default, the final


def hf_render_dirs(d):
    """Where a HyperFrames film's renders are: its renders/ (in the main checkout first, when this project is a
    worktree whose renders go there), and the exports/ a HyperFrames project may keep."""
    home = paths.render_home()
    there = [os.path.join(home, os.path.relpath(d, ROOT), "renders")] if home != ROOT else []
    return list(dict.fromkeys(there + [os.path.join(d, "renders"), os.path.join(d, "exports")]))


def hf_run(d, args, to):
    """`hyperframes <args> -o <to>` in a film's folder. Whether it went through."""
    import hfcli
    paths.keep_in(d)
    cmd = hfcli.argv(*args, "-o", to, at=d)
    print("$ hyperframes " + " ".join(cmd[-len(args) - 2:]), flush=True)
    r = subprocess.run(cmd, cwd=hfcli.start(d), env=hfcli.env())
    if r.returncode:   # most often a request that dropped, which the next run doesn't meet: once more before giving up
        print("$ (hyperframes) the render stopped; trying once more", flush=True)
        r = subprocess.run(cmd, cwd=hfcli.start(d), env=hfcli.env())
    return not r.returncode


def hf_render(a):
    """Render a HyperFrames film: compile its film.json first when index.html is older, then `hyperframes render` in
    its folder. A beat (or a run of beats) is the window --start/--end; --variables and --batch go to the CLI."""
    import hfcli
    d = hf_dir(a.slug)
    if getattr(a, "shape", None):   # the film in other shapes, from a copy (reshape.py)
        import reshape
        return reshape.render(a, hf_render)
    if os.path.isfile(os.path.join(d, "cut.json")):
        return cut_render(a, d)
    spec_p, idx = os.path.join(d, "film.json"), os.path.join(d, "index.html")
    if os.path.isfile(spec_p) and (not os.path.isfile(idx) or os.path.getmtime(spec_p) > os.path.getmtime(idx) + 0.5):
        try:
            spec = hf.load(d)
            print(f"{a.slug}: film.json changed, compiling first: " + hf.summary(hf.compile_film(d, film_profile(spec, d))).splitlines()[0], flush=True)
            for line in hand.overwritten(d):
                print(line, flush=True)
        except hf.SpecError as e:
            sys.exit(f"{a.slug}: {e}")
    if not os.path.isfile(spec_p):
        refresh_kit(d, slug=a.slug)   # a code film renders with its profile and kit as they are now
        for line in hand.overwritten(d):
            print(line, flush=True)
    p = hf_film(a.slug) or sys.exit(f"{a.slug}: index.html has no compositions to render ({rel(idx)})")
    if not hfcli.available():
        sys.exit(f"HyperFrames can't run here: it needs Node.js 22 or newer (npx fetches the HyperFrames command line). {paths.CLI} doctor says what to install")
    quality, batch, given = getattr(a, "quality", None) or ("draft" if a.scale < 1 else "looks"), getattr(a, "batch", None), getattr(a, "variables", None)
    span, label = _render_span(p, a.beat, a.pad)
    size = _wanted_size(a, p)
    if size and batch:
        sys.exit("--resolution is for one video, not --batch")
    own = min(film_size(p))
    out_dir = os.path.join(paths.render_home(), os.path.relpath(d, ROOT), "renders")
    os.makedirs(out_dir, exist_ok=True)
    import reshape
    v = reshape.version(p, own=True)
    variables = None
    if given:
        try:
            variables = json.loads(given)
        except ValueError as e:
            sys.exit(f"--variables is not JSON: {e}")
        if not isinstance(variables, dict):
            sys.exit('--variables is a JSON object: \'{"title": "Hello"}\'')
    if batch:
        if not os.path.isfile(batch) and os.path.isfile(os.path.join(ROOT, batch)):   # a path from the project's folder
            batch = os.path.join(ROOT, batch)
        if not os.path.isfile(batch):
            sys.exit(f"no file {batch}: --batch takes a JSON list of variable rows")
        n = 1 + max([int(m.group(1)) for f in os.listdir(out_dir) for m in [re.match(rf"^{re.escape(a.slug)}-batch-(\d+)\Z", f)] if m], default=0)
        folder = os.path.join(out_dir, f"{a.slug}-batch-{n}")
        os.mkdir(folder)   # (new, so nothing is in it)
    else:
        name = _render_file(a.slug, v, a.beat, label)
        out = os.path.join(out_dir, name + ".mp4")
    # --no-best-effort: a picture or sound that hasn't loaded when a frame is captured fails the render, rather than sit in
    # it broken on that worker's frames (HyperFrames' file server can drop a request while its workers start up)
    args = ["render", ".", "--quality", quality, "--no-best-effort"]
    if a.beat:
        args += ["--start", f"{span[0]:g}", "--end", f"{span[1]:g}"]
    if variables is not None:
        args += ["--variables", json.dumps(variables)]
    if batch:
        args += ["--batch", os.path.abspath(batch)]
    if size and min(size["width"], size["height"]) > own:
        args += ["--resolution", _preset(*film_size(p), min(size["width"], size["height"]))]

    def run(to):
        return hf_run(d, args, to)
    if batch:
        with paths.room(os.path.join(folder, "manifest.json")) as new:
            whole = run(os.path.join(new, "{index}.mp4"))
            names = sorted(os.listdir(new))
            listed = load_json(os.path.join(new, "manifest.json")) if "manifest.json" in names else None
            rows, failed = _batch_rows(listed, batch)
            made = [f for f in names if f.lower().endswith(VIDEO_EXT) and os.path.splitext(f)[0] not in failed and paths.settle(os.path.join(new, f), os.path.join(folder, f))]
            if listed is not None:   # (it names each video where it was made)
                write_json(os.path.join(folder, "manifest.json"), _moved(listed, new, folder))
        for f in made:   # each video of the batch, for the plug-ins that finish a render (plugins.rendered)
            stem = os.path.splitext(f)[0]
            _rendered(os.path.join(folder, f), a.slug, "hyperframes", v=None, label=None, span=span, sidecar=None,
                      batch=rel(folder), row=int(stem) if stem.isdigit() else None)
        lost = [i for i in range(rows) if f"{i}.mp4" not in made]
        if lost or not whole:   # (HyperFrames ends well when a row fails. The rows that did render are kept)
            sys.exit(_batch_failed(rows, lost, made, rel(folder), listed is not None) + _why_full(folder))
        print(f"\n{rel(folder)}/  ({len(made)} video{'' if len(made) == 1 else 's'}, one per row; manifest.json says which row made which)")
        return
    with paths.room(out) as new:
        made = os.path.join(new, name + ".mp4")
        if not run(made) or not os.path.isfile(made):
            sys.exit("render failed" + _why_full(out_dir))
        if size and min(size["width"], size["height"]) < own:
            _scaled_down(made, size)
        paths.settle(made, out) or sys.exit("render failed" + _why_full(out_dir))
    write_json(os.path.join(out_dir, name + ".json"), {
        "slug": a.slug, "version": v, "file": rel(out), "created": dt.datetime.now().isoformat(timespec="seconds"),
        **({"size": [size["width"], size["height"]]} if size else {}),
        "engine": "hyperframes", "quality": quality, "beat": label, "span": span, "fps": p["fps"], "git": git_rev(),
        "note": a.note or "", "beats": {b["id"]: [b["start"], b["end"]] for b in p["beats"] if b["start"] is not None},
        **({"variables": variables} if variables is not None else {}),
    })
    _rendered(out, a.slug, "hyperframes", v=v, label=label, span=span, sidecar=os.path.join(out_dir, name + ".json"), export=_export_choice(a))
    print(f"\n{rel(out)}  (v{v}{', beat ' + label if a.beat else ''}, {quality})")
    _after_render(a, name, span)
    _worktree_line()
    print(f"See it beside its plan in Spliced's Studio ({paths.CLI} open).")


def cut_render(a, d):
    """Render a cut film: first every Blender scene whose source changed (the queue, in the cut's order; --beat: only
    those scenes; --test: only their first, middle and last frame, to look at and time them), then the film from the chosen takes
    in one encode (cut.py). --no-assemble renders the scenes and stops there."""
    import cut
    only = [x.strip() for x in a.beat.split(",")] if a.beat else None
    try:
        cut.run_queue(d, a.slug, only=only, test=getattr(a, "test", False), person=a.mine if hasattr(a, "mine") else _blender_asked(a), progress=lambda m: print(m, flush=True))
        if getattr(a, "test", False) or getattr(a, "no_assemble", False):
            return
        p = hf_film(a.slug)
        out_dir = os.path.join(paths.render_home(), os.path.relpath(d, ROOT), "renders")
        v = max([r["version"] for r in p["renders"] if r["version"]], default=0) + 1
        name = _render_file(a.slug, v, None, "")
        out = os.path.join(out_dir, name + ".mp4")
        tl = cut.assemble(d, out, progress=lambda m: print(m, flush=True))
    except cut.CutError as e:
        sys.exit(f"{a.slug}: {e}")
    span = [0.0, tl[-1]["end"]]
    write_json(os.path.join(out_dir, name + ".json"), {
        "slug": a.slug, "version": v, "file": rel(out), "created": dt.datetime.now().isoformat(timespec="seconds"),
        "engine": "cut", "span": span, "fps": p["fps"], "git": git_rev(), "note": a.note or "",
        "beats": {s["id"]: [s["start"], s["end"]] for s in tl}, "takes": {s["id"]: s["take"]["id"] for s in tl},
    })
    _rendered(out, a.slug, "cut", v=v, label="", span=span, sidecar=os.path.join(out_dir, name + ".json"), export=_export_choice(a))
    print(f"\n{rel(out)}  (v{v}, {len(tl)} scenes, {tl[-1]['end']:.2f} s)")
    _after_render(a, name, span)
    _worktree_line()


def cmd_render(a):
    if getattr(a, "of", None) and getattr(a, "format", None) != "gif":
        sys.exit("--of names the render a GIF is made from, so it goes with --format gif")
    if getattr(a, "background", False):
        return render_in_background(a)
    if _part(a) and _hf_known(a.slug):   # (a cut's: what an AI asks for goes to the app, as in the background, and is waited for here)
        a.mine = _blender_asked(a)   # (asked once: the word is gone when it has been read)
        job = None if a.mine else _hand_to_app(a)
        if job is not None:
            return _follow(a.slug, job) if job.get("id") else None
    mark = _rendering_marker(a.slug) if SLUG_RE.match(str(a.slug)) else None   # so the app can say a render is running
    try:
        if mark:
            os.makedirs(RENDER_JOBS, exist_ok=True)
            with paths.writing(mark) as f:
                f.write(str(os.getpid()))
        return _render_now(a)
    finally:
        if mark and os.path.isfile(mark):
            os.remove(mark)


def _render_now(a):
    p = remotion_film(a.slug)
    if getattr(a, "format", None) == "gif" and (p or _hf_known(a.slug)):   # made from the finished video, in the film's own shape unless others are named
        import reshape
        return reshape.render(a, _render_now)
    if p is None:
        if _hf_known(a.slug):
            return hf_render(a)
        sys.exit(_no_film(a.slug))
    if getattr(a, "shape", None):
        import reshape
        return reshape.render(a, _render_now)
    if getattr(a, "batch", None) or getattr(a, "variables", None):
        sys.exit("--variables and --batch are for HyperFrames films; a Remotion film takes its values from its props")
    comp = p["composition"] or sys.exit("set \"composition\" in storyboard.json to the composition id registered in remotion/src/Root.tsx")
    fps = p["fps"]
    span, label = _render_span(p, a.beat, a.pad)
    size = _wanted_size(a, p)
    if size:
        a.scale = min(size["width"], size["height"]) / min(film_size(p))
    import npmkit   # without its packages npx would fetch whatever Remotion is newest and fail far from the cause: put them in first
    why = npmkit.before_render()
    if why:
        sys.exit(why)
    profiles.write_code()   # the profiles as code, current with the shared store (another worktree may have changed one)
    out_dir = paths.renders_dir(p["folder"])
    os.makedirs(out_dir, exist_ok=True)
    vs = [r["version"] for r in p["renders"] if r["version"]]
    v = max(vs, default=0) + 1
    name = _render_file(a.slug, v, a.beat, label)
    out = os.path.join(out_dir, name + ".mp4")
    with paths.room(out) as new:
        made = os.path.join(new, name + ".mp4")
        cmd = ["npx", "remotion", "render", "src/index.ts", comp, made, f"--scale={a.scale}"]
        if a.beat:
            cmd.append(f"--frames={round(span[0] * fps)}-{max(round(span[0] * fps), round(span[1] * fps) - 1)}")
        print("$ (remotion) " + " ".join(cmd), flush=True)
        r = subprocess.run(cmd, cwd=paths.REMOTION)
        if r.returncode or not paths.settle(made, out):
            sys.exit("render failed" + _why_full(out_dir))
    cues = load_json(os.path.join(ROOT, p["cues"]), {}) or {}
    write_json(os.path.join(out_dir, name + ".json"), {
        "slug": a.slug, "version": v, "file": rel(out), "created": dt.datetime.now().isoformat(timespec="seconds"),
        "scale": a.scale, "beat": label, "span": span, "fps": fps, "cues_hash": cues_hash(cues), "git": git_rev(),
        "note": a.note or "", "beats": {b["id"]: [b["start"], b["end"]] for b in p["beats"] if b["start"] is not None},
    })
    _rendered(out, a.slug, "remotion", v=v, label=label, span=span, sidecar=os.path.join(out_dir, name + ".json"), export=_export_choice(a))
    print(f"\n{rel(out)}  (v{v}{', beat ' + label if a.beat else ''})")
    _after_render(a, name, span)
    _worktree_line()
    print(f"Pair it with the storyboard: {paths.CLI} film sheet {a.slug}" + (f" --beat {a.beat}" if a.beat and ".." not in a.beat else "") + "   or Spliced's Studio.")


def _fit(im, W, H):
    from PIL import Image
    im = im.convert("RGB")
    im.thumbnail((W, H))
    box = Image.new("RGB", (W, H), (8, 8, 8))
    box.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
    return box


def _strip_frames(path, dur, k=3):
    """Frames from a library scene strip (scenes/sNN.jpg: n frames, 6px apart, n by the scene's length)."""
    from PIL import Image
    im = Image.open(path)
    n = 3 if dur <= 2.5 else 4 if dur <= 5 else 5
    fw = (im.width - 6 * (n - 1)) / n
    picks = [0, n // 2, n - 1] if k == 3 else list(range(n))
    return [im.crop((round(i * (fw + 6)), 0, round(i * (fw + 6) + fw), im.height)) for i in picks]


def _wrap(text, width):
    text = (text or "").replace("—", "-").replace("–", "-").replace("→", "->")
    words, lines, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


def cmd_sheet(a):
    said = paths.missing("ffmpeg", "Seeing a film's scenes")
    if said:
        sys.exit(said)
    from PIL import Image, ImageDraw, ImageFont
    p = production(a.slug) or sys.exit(f"no film called {a.slug}")
    rs = p["renders"]
    if a.render:
        rs = [r for r in rs if a.render in (r["file"], r["name"], os.path.splitext(r["name"])[0])] or sys.exit(f"no render {a.render}")
    beats = [b for b in p["beats"] if not a.beat or b["id"] == a.beat]
    if not beats:
        sys.exit(f"no beat {a.beat}")
    lib = library()
    if a.beat and p["engine"] == "cut":
        import cut
        for said in cut.left_out(hf_dir(p["slug"]), beats[0]["id"]):
            print(said, file=sys.stderr)
    tested = test_frames(p, beats[0], _covering(rs, beats[0]), a.tool) if a.beat and not a.render else None
    if tested:   # a Blender scene with nothing newer to see than its test
        try:
            x = test_strip(p, beats[0], tested)
        except ValueError as e:
            sys.exit(str(e))
        if a.out:
            paths.copy(x["file"], a.out)
        return print("\n".join(s for s in (rel(os.path.abspath(a.out)) if a.out else rel(x["file"]), tested["said"], _in_numbers(x)) if s))
    if a.beat and (_covering(rs, beats[0]) or _ref_keys(beats[0], lib)):   # one scene: the strips
        x = beat_strip(p, beats[0], _covering(rs, beats[0]))   # (kept where record_look finds it; --out is a copy)
        if a.out:
            paths.copy(x["file"], a.out)
        return print("\n".join(s for s in (rel(os.path.abspath(a.out)) if a.out else rel(x["file"]), _in_numbers(x), "" if x["ours"] or _covering(rs, beats[0]) else "not rendered yet: the reference alone") if s))
    FW, FH, LW, PAD = 256, 144, 330, 10
    with_refs = any(b["refs"] for b in beats)

    def font(size):
        for f in ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default(size=size)
    f_h, f_t, f_s = font(22), font(15), font(12)

    rows = []
    for b in beats:
        r = _covering(rs, b)
        ren = []
        if r:
            bt = (r.get("beats") or {}).get(b["id"], [b["start"], b["end"]])
            path = paths.abspath(r["file"])
            for k in (0.12, 0.5, 0.88):
                t = bt[0] + (bt[1] - bt[0]) * k - r.get("offset", 0)
                j = frame_jpg(path, t, FW * 2)
                ren.append(Image.open(j) if j else None)
        refs = []
        s = lib.get(b["refs"][0]) if b["refs"] else None
        if s:
            sp = os.path.join(REFS_DIR, s["film"], "scenes", s["id"] + ".jpg")
            if os.path.exists(sp):
                refs = _strip_frames(sp, s["end"] - s["start"])
        rows.append((b, r, s, refs, ren))

    REFW = 3 * (FW + 4) + 24 if with_refs else 0
    W = PAD + LW + PAD + REFW + 3 * (FW + 4) + PAD
    H = 70 + len(rows) * (FH + 2 * PAD) + PAD
    img = Image.new("RGB", (W, H), (20, 19, 17))
    d = ImageDraw.Draw(img)
    rname = ", ".join(sorted({r["name"] for _, r, *_ in rows if r})) or "no render covers these beats"
    d.text((PAD, 12), f"{p['title']}  ·  {p['dir']}  ·  render: {rname}", fill=(236, 229, 217), font=f_h)
    x_ref, x_ren = PAD + LW + PAD, PAD + LW + PAD + REFW
    heads = [(PAD, "STORYBOARD"), (x_ren, "RENDER (12% · 50% · 88% of the beat)")] + ([(x_ref, "REFERENCE (library scene)")] if with_refs else [])
    for x, lab in heads:
        d.text((x, 46), lab, fill=(127, 120, 109), font=f_s)
    col = {"todo": (127, 120, 109), "wip": (255, 176, 0), "review": (127, 179, 201), "changes": (255, 77, 61), "approved": (143, 214, 148)}
    y = 70
    for b, r, s, refs, ren in rows:
        d.line((PAD, y - 1, W - PAD, y - 1), fill=(45, 43, 40))
        y0 = y + PAD
        d.text((PAD, y0), f"{b['n']}. {b['title']}"[:40], fill=(236, 229, 217), font=f_t)
        d.text((PAD, y0 + 20), f"{b['id']}  {fmt_t(b['start'])}-{fmt_t(b['end'])}  ", fill=(127, 120, 109), font=f_s)
        d.text((PAD + 230, y0 + 20), b["status"], fill=col.get(b["status"], (200, 200, 200)), font=f_s)
        ty = y0 + 40
        for line in _wrap(b["on_screen"] or b["copy"], 52)[:4]:
            d.text((PAD, ty), line, fill=(185, 177, 164), font=f_s)
            ty += 15
        if b["review"]:
            for line in _wrap("NOTE: " + b["review"], 52)[:2]:
                d.text((PAD, ty), line, fill=(255, 120, 100), font=f_s)
                ty += 15
        if not with_refs:
            pass
        elif refs:
            for i, im in enumerate(refs):
                img.paste(_fit(im, FW, FH), (x_ref + i * (FW + 4), y0))
            lab = f"{b['refs'][0]}  {s['title'][:40]}" + (f"  (+{len(b['refs']) - 1})" if len(b["refs"]) > 1 else "")
            d.rectangle((x_ref, y0 + FH - 20, x_ref + 3 * (FW + 4) - 4, y0 + FH), fill=(14, 13, 12))
            d.text((x_ref + 6, y0 + FH - 17), lab, fill=(255, 176, 0), font=f_s)
        else:
            d.text((x_ref, y0 + FH // 2 - 8), "no reference scene" if not b["refs"] else f"{b['refs'][0]}: not in library", fill=(90, 85, 78), font=f_t)
        if ren:
            for i, im in enumerate(ren):
                if im:
                    img.paste(_fit(im, FW, FH), (x_ren + i * (FW + 4), y0))
        else:
            d.text((x_ren, y0 + FH // 2 - 8), "not rendered yet", fill=(90, 85, 78), font=f_t)
        y += FH + 2 * PAD
    if a.out:
        out = a.out
    else:
        base = os.path.join(ROOT, p["dir"], "snapshots") if p["engine"] == "hyperframes" else OUT_DIR
        os.makedirs(base, exist_ok=True)
        tag = os.path.splitext(rs[0]["name"])[0] if rs else a.slug
        out = os.path.join(base, f"{tag}-pairs" + (f"-{a.beat}" if a.beat else "") + ".jpg")
    img.save(paths.check(out), quality=88)
    print(rel(os.path.abspath(out)))
    pairs = [b for b, r, s, *_ in rows if r and s]
    if pairs and not a.out:
        print("Each scene's reference in motion, ours under it:")
        for b, x in _each_strip(p, pairs, rs):
            print(f"  {b['id']}: " + (x if isinstance(x, str) else f"{rel(x['file'])}  ({_in_numbers(x)})"))


def cmd_takes(a):
    import cut
    fd = _hf_known(a.slug)
    if fd and os.path.isfile(os.path.join(fd, "cut.json")):
        doc, tdoc = cut.load(fd), cut.takes_doc(fd)
        print(f"# Scenes and their takes, {a.slug}  ({rel(os.path.join(fd, 'takes.json'))})")
        for sc in doc["scenes"]:
            ts = cut.scene_takes(fd, sc["id"], tdoc)
            print(f"\n{sc['id']}  {sc.get('title', '')}" + ("" if ts else "  (a gap: no take yet)"))
            for t in ts:
                by = " ".join(x for x in ((t.get("by") or {}).get("model"), (t.get("by") or {}).get("via")) if x)
                print(f"  {'*' if t['id'] == sc.get('take') else ' '} {t['id']:<5} {t.get('dur', 0):>6.2f}s  {t['kind']:<6} {t.get('name', '')}"
                      + (f"  by {by}" if by else "") + (f"  {t['tokens']:,} tokens" if t.get("tokens") else "")
                      + ("  (stopped partway)" if t.get("partial") else "") + ("  (test frames)" if t.get("test") else "") + f"  {t['file']}")
        print(f"\n* = the one the film plays. Play another: {paths.CLI} film take-use {a.slug} <scene> <take id>")
        if not (takes_doc := load_json(os.path.join(fd, "takes.json"), {}) or {}).get("tracks"):
            return
    d = takes(a.slug)
    if not d["tracks"]:
        print(f"No takes yet ({d['file']}). Add one: {paths.CLI} film take {a.slug} <track> <file> --name \"...\"")
        return
    print(f"# Takes for {a.slug}  ({d['file']})")
    for tid, tr in d["tracks"].items():
        print(f"\n{tid}  {tr.get('label', '')}" + ("" if tr["in_mix"] else "  (not in sound.json)") + f"   plays: {tr['current'] or '-'}")
        for t in tr["takes"]:
            mark = "*" if t["id"] == tr.get("chosen") else " "
            print(f"  {mark} {t['id']:<28} {t.get('dur', 0):>6.1f}s  {t['name']}" + ("" if t["exists"] else "  MISSING") + (f"  ({t['note']})" if t.get("note") else ""))
    print(f"\n* = chosen. Use another: {paths.CLI} film take-use " + a.slug + " <track> <take id>")


def _beat_arg(p, beat):
    """A beat by its id or its number."""
    b = next((x for x in p["beats"] if x["id"] == beat or str(x["n"]) == str(beat)), None)
    if not b:
        raise KeyError(f"{p['slug']} has no beat {beat}: {', '.join(x['id'] for x in p['beats'])}")
    return b


def refs_lines(p, b, lib=None):
    lib = lib if lib is not None else library()
    if not b.get("refs"):
        return [f"scene {b['n']} ({b['id']}) borrows no reference"]
    return [f"scene {b['n']} ({b['id']}) borrows:"] + [f"  {r}: {(lib.get(r) or {}).get('title') or 'NOT IN LIBRARY'}" for r in b["refs"]]


def cmd_refs(a):
    """The library scenes a beat borrows: read them, or set, add or remove one (where Build reads them: storyboard.json
    for Remotion, review.json for HyperFrames)."""
    p = production(a.slug) or sys.exit(f"no film called {a.slug} ({paths.CLI} film list)")
    b = _beat_arg(p, a.beat)
    refs = list(b.get("refs") or [])
    if a.set is not None:
        refs = [x.strip() for x in a.set.split(",") if x.strip()]
    for k in a.add or []:
        refs += [k.strip()] if k.strip() not in refs else []
    for k in a.remove or []:
        if k.strip() not in refs:
            sys.exit(f"scene {b['n']} ({b['id']}) doesn't borrow {k.strip()}: " + (", ".join(refs) or "it borrows none"))
        refs.remove(k.strip())
    if a.set is not None or a.add or a.remove:
        if b.get("locked"):
            print(f"! scene {b['n']} is locked: ask the person before changing what it borrows")
        p = update_beat(a.slug, b["id"], {"refs": refs})
        b = _beat_arg(p, b["id"])
    print("\n".join(refs_lines(p, b)))


def cmd_note(a):
    p = production(a.slug) or sys.exit(f"no film called {a.slug}")
    try:
        t, beat = parse_time(a.at), None
    except ValueError:
        b = next((x for x in p["beats"] if x["id"] == a.at or str(x["n"]) == a.at), None) or sys.exit(f"{a.at} is neither a time (0:18.66) nor a beat of {a.slug}")
        if b["start"] is None:
            sys.exit(f"beat {b['id']} has no window in cues.json")
        t, beat = b["start"], b["id"]
    x = add_pin(a.slug, t, a.note, by=a.by, render=a.render, beat=beat)
    print(f"{a.slug}: note {x['id']} at {fmt_t(x['t'])} on beat {x['beat']} (seen in {x['render'] or 'no render'})")


def cmd_notes(a):
    p = production(a.slug) or sys.exit(f"no film called {a.slug}")
    for x in sorted(p.get("pins", []), key=lambda x: x.get("status") == "done"):   # open first, each in film order
        if x.get("status") == "done" and not a.all:
            continue
        print(note_line(p, x))
    for line in hand.lines(p):
        print(line)


def cmd_note_done(a):
    update_pin(a.slug, a.id, done=a.done, done_in=a.render)
    print(f"{a.slug}: note {a.id} done")


def cmd_mode(a):
    if a.mode:
        set_notes_mode(a.slug, a.mode)
    print(f"{a.slug}: notes are {notes_mode(a.slug)}")


def cmd_watch(a):
    """Wait for the person's next notes (auto mode), then print them and return. Notes typed in a burst come together:
    it waits until no new note has come for --quiet seconds. Run it in the background and act when it returns."""
    p = production(a.slug) or sys.exit(f"no film called {a.slug}")
    os.makedirs(WATCH_DIR, exist_ok=True)
    wf = _watch_file(a.slug)
    seen = set((load_json(wf, {}) or {}).get("seen", []))
    t0, last_new, pending = time.time(), None, {}
    by = " ".join(str(a.by or "").split())[:60]
    while True:
        p = production(a.slug)
        if p["notes_mode"] == "auto":
            for key, kind, nid, t, text in _note_keys(p):
                if key not in seen and key not in pending:
                    pending[key] = (kind, nid, t, text); last_new = time.time()
        if pending and time.time() - last_new >= a.quiet:
            break
        write_json(wf, {"state": "waiting", "at": time.time(), "pid": os.getpid(), "seen": sorted(seen), "by": by})
        if a.timeout and time.time() - t0 > a.timeout:
            print(f"{a.slug}: no new notes in {a.timeout:.0f}s")
            return
        time.sleep(2)
    seen |= set(pending)
    write_json(wf, {"state": "working", "at": time.time(), "pid": os.getpid(), "seen": sorted(seen), "notes": [v[1] for v in pending.values()], "by": by})
    print(f"{len(pending)} new note{'s' if len(pending) > 1 else ''} on {a.slug} (auto mode):")
    by_id = {x["id"]: x for x in p.get("pins", [])}
    for kind, nid, t, text in sorted(pending.values(), key=lambda v: v[2] or 0):
        print(f"  {note_line(p, by_id[nid])}" if kind == "note" and nid in by_id else f"  [{nid}] {kind} at {fmt_t(t)}: {text}")
    for line in hand.lines(p):
        print(line)
    sent = [v[1] for v in pending.values() if v[0] == "note" and v[1] in by_id and not by_id[v[1]].get("sent_at")]
    if sent:   # handed to this AI: the app says so
        try:
            mark_sent(a.slug, sent)
        except KeyError:   # one was deleted meanwhile
            pass
    print(f"\nFix them the /{'make-film' if (production(a.slug) or {}).get('engine') == 'remotion' else 'make-film-hf'} way (`{paths.CLI} film status {a.slug}` for the plan), close each in the render "
          f"that fixes it (--fixes) or with `{paths.CLI} film done`, then run `{paths.CLI} film watch {a.slug}{f' --by "{by}"' if by else ''}` in the background again.")


def cmd_assets(a):
    """One line per asset. A stack (the frames of one render) is one line with its range; --frames lists every frame."""
    r = assets(a.slug)
    stacks, said = {s["id"]: s for s in r.get("stacks", [])}, set()
    use_line = lambda uses: "; ".join(dict.fromkeys(f"{u['file']}{(' ' + u['where']) if u['where'] else ''}{(' beat ' + ','.join(map(str, u['beats']))) if u['beats'] else ''}" for u in uses)) or "UNUSED"
    for x in r["assets"]:
        st = stacks.get(x.get("stack")) if not a.frames else None
        if st:
            if st["id"] in said:
                continue
            said.add(st["id"])
            frames = [y for y in r["assets"] if y.get("stack") == st["id"]]
            width = st["pattern"].count("#")
            path = os.path.relpath(os.path.join(ROOT, st["pattern"]), paths.PUBLIC).replace("#" * width, f"[{st['first']:0{width}d}..{st['last']:0{width}d}]")
            print(f"{x['kind']:<11} {path:<58} {st['count']} frames  {use_line([u for y in frames for u in y['uses']])}")
            continue
        made = x.get("made") if isinstance(x.get("made"), dict) else {}
        by = (f"  made by {x.get('source')}" + (f" {x['model']}" if x.get("model") else "")
              + (f", ${made['estimate_usd']:g}" if isinstance(made.get("estimate_usd"), (int, float)) and plugins.allows("prices") else "")) if made else ""
        print(f"{x['kind']:<11} {x['path']:<58} {use_line(x['uses'])}{by}{('  prompt: ' + x['prompt'][:60]) if x.get('prompt') else ''}")
    if said:
        print(f"\n{len(said)} stack{'s' if len(said) > 1 else ''} shown as one line each ([first..last] is the frame number). Every frame: {paths.CLI} film assets {a.slug} --frames")


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    s = sub.add_parser("status"); s.add_argument("slug"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("context", help="a new session's brief of a film (about 3k tokens): plan, open notes by beat, cues, file map, assets, sound, next commands")
    s.add_argument("slug"); s.set_defaults(fn=cmd_context)
    s = sub.add_parser("new", help="start a film: a Remotion film from a board" + "".join(f", or {w.get('help') or o}" for o, w in plugins.film_new().items()))
    s.add_argument("slug"); s.add_argument("--board", help="a Remotion film from this board")
    for o, w in plugins.film_new().items():
        s.add_argument("--" + o, dest="with_" + o.replace("-", "_"), metavar=w.get("metavar") or None, help=w.get("help"))
    s.add_argument("--cut", action="store_true", help="a film made as a cut: scenes that each play a take (a rendered clip or a frame folder), in cut.json")
    s.add_argument("--title", help="--cut: the film's title"); s.add_argument("--format", default="1920x1080", help="--cut: WIDTHxHEIGHT")
    s.add_argument("--fps", type=float, default=24, help="--cut: frames a second")
    s.add_argument("--folder", help="one of the project's folders (default: the board's, or the folder you are in)"); s.set_defaults(fn=cmd_new)
    s = sub.add_parser("move", help="put a film in one of the project's folders (- for none); its renders move with it")
    s.add_argument("slug"); s.add_argument("folder"); s.set_defaults(fn=cmd_move)
    s = sub.add_parser("rename", help="give a film another title (its folder and slug stay)")
    s.add_argument("slug"); s.add_argument("title"); s.set_defaults(fn=cmd_rename)
    s = sub.add_parser("delete", help="move a film to the project's trash, once the person says yes: its folder, assets, renders and versions (--dry-run says what)")
    s.add_argument("slug"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=cmd_delete)
    s = sub.add_parser("mark", help="set a beat's status; approved locks the scene (the person's), any other unlocks it")
    s.add_argument("slug"); s.add_argument("beat"); s.add_argument("status", choices=STATUSES)
    s.add_argument("--done", help="what you changed: files the open note in the beat's log and clears it")
    s.add_argument("--gaps", nargs="+", metavar="GAP", help="what differs between the scene and its reference in the picture you opened, or none when it matches")
    s.add_argument("--render", help="--gaps: the render that picture is of (needed when there are several you haven't answered)")
    s.add_argument("--agent", action="store_true", help="an AI marking as it works: never locks or unlocks a scene (approved)"); s.set_defaults(fn=cmd_mark)
    s = sub.add_parser("refs", help="the library scenes a beat borrows (at most 6): read them, or --set, --add, --remove")
    s.add_argument("slug"); s.add_argument("beat", help="the beat's id or number")
    s.add_argument("--set", help="the whole list, comma-separated (\"\" for none): film/s04,uploads/<id>")
    s.add_argument("--add", action="append", help="one more scene (film/sNN or uploads/<id>)")
    s.add_argument("--remove", action="append", help="a scene it no longer borrows"); s.set_defaults(fn=cmd_refs)
    s = sub.add_parser("render"); s.add_argument("slug"); s.add_argument("--beat", help="a beat id, or a run of beats: first..last (ids or numbers, e.g. 1..2)"); s.add_argument("--scale", type=float, default=0.5)
    s.add_argument("--pad", type=float, default=0.5, help="seconds of context either side of a beat"); s.add_argument("--note")
    s.add_argument("--fixes", help="the notes this render fixes (note, beat or sound note ids, comma-separated): closed as done in it")
    s.add_argument("--done", help="what changed, filed with the notes in --fixes (default: --note)")
    s.add_argument("--background", action="store_true", help="start it and return at once (then: render-status)")
    s.add_argument("--quality", choices=HF_QUALITY, help="HyperFrames: draft (fast, the default), looks, or delivery (the final); --scale 1 means looks")
    s.add_argument("--resolution", help="720p, 1080p, 4k or the film's own, where its size allows (instead of --scale)")
    s.add_argument("--shape", help="wide, tall, square or portrait, several with commas, or all: the same film laid out in each, one after another (the film itself stays as it is)")
    s.add_argument("--format", choices=("mp4", "gif"), help="gif: a GIF made from the finished video (no sound; --resolution 360p, 480p, the default, or 720p). The newest render is used when it is the film as it is now")
    s.add_argument("--of", help="with --format gif: the render to make it from (its file's name), instead of the newest")
    s.add_argument("--export-options", help=argparse.SUPPRESS)   # what a plug-in's rows in the Export sheet chose, for its rendered()
    s.add_argument("--variables", help="HyperFrames: a JSON object of the film's variables for this render")
    s.add_argument("--batch", help="HyperFrames: a JSON list of variable rows, one video per row, into renders/<slug>-batch-N/")
    s.add_argument("--test", action="store_true", help="a cut: render only the first, middle and last frame of its Blender scenes (or --beat's), to look at (film sheet --beat) and time them")
    s.add_argument("--no-assemble", action="store_true", help="a cut: render the Blender scenes that changed, and don't put the film together yet")
    s.set_defaults(fn=cmd_render)
    s = sub.add_parser("render-status", help="how the film's background render is going: running, finished or failed, with the end of its log")
    s.add_argument("slug"); s.set_defaults(fn=cmd_render_status)
    s = sub.add_parser("mode", help="who picks up the person's notes: auto (chats fix them as they come) or manual (only notes handed over in a prompt)")
    s.add_argument("slug"); s.add_argument("mode", nargs="?", choices=NOTE_MODES); s.set_defaults(fn=cmd_mode)
    s = sub.add_parser("watch", help="auto mode: wait for the person's next notes, print them and return (run it in the background)")
    s.add_argument("slug"); s.add_argument("--quiet", type=float, default=8, help="seconds without a new note before returning (notes typed in a burst come together)")
    s.add_argument("--timeout", type=float, default=0, help="give up after this many seconds (0: wait as long as it takes)")
    s.add_argument("--by", default="", help='who is listening, shown to the person, e.g. "Claude Code in Terminal"'); s.set_defaults(fn=cmd_watch)
    s = sub.add_parser("done", help="close the person's notes (pinned, beat or sound note ids) with what changed")
    s.add_argument("slug"); s.add_argument("ids", nargs="+"); s.add_argument("--done", required=True); s.add_argument("--render", help="the render with the fix (default: newest)")
    s.set_defaults(fn=lambda a: (lambda r: (print(f"{a.slug}: closed {', '.join(r[0]) or 'nothing'}"), r[1] and sys.exit(f"no note called {', '.join(r[1])}")))(close_notes(a.slug, a.ids, a.done, a.render)))
    s = sub.add_parser("note-reply", help="say what's done on a note that isn't finished yet; it stays open")
    s.add_argument("slug"); s.add_argument("id"); s.add_argument("text"); s.add_argument("--by", default="claude")
    s.set_defaults(fn=lambda a: (update_pin(a.slug, a.id, reply=a.text, by=a.by), print(f"{a.slug}: replied on {a.id}")))
    s = sub.add_parser("sound-done", help="file an open sound note with what you changed")
    s.add_argument("slug"); s.add_argument("note_id"); s.add_argument("--done", required=True)
    s.set_defaults(fn=lambda a: (update_sound_note(a.slug, a.note_id, {}, done=a.done), print(f"{a.slug} sound note {a.note_id}: filed")))
    s = sub.add_parser("takes", help="list each sound track's takes (alternatives), the chosen one marked"); s.add_argument("slug"); s.set_defaults(fn=cmd_takes)
    s = sub.add_parser("take", help="add a take (an alternative file) to a sound track")
    s.add_argument("slug"); s.add_argument("track", help="sound.json track id, e.g. music or voice"); s.add_argument("file"); s.add_argument("--name", default="")
    s.add_argument("--note", default=""); s.add_argument("--offset", type=float, default=0.0); s.add_argument("--label", default="", help="the track's label, e.g. Score")
    s.add_argument("--fps", type=float, help="a cut's scene: the frame rate of a folder of frames (default: the film's)")
    s.add_argument("--brief", default="", help="a cut's scene: the brief that made it (a file in the project, or the words)")
    s.add_argument("--model", default="", help="a cut's scene: the model that made it"); s.add_argument("--via", default="", help="a cut's scene: what ran it (codex, claude, blender)")
    s.add_argument("--tokens", type=int, help="a cut's scene: tokens it took"); s.add_argument("--seconds", type=float, help="a cut's scene: seconds it took")
    s.add_argument("--use", action="store_true", help="a cut's scene: the film plays this take from now on")
    s.set_defaults(fn=cmd_take)
    s = sub.add_parser("take-use", help="make a take the one the film plays: a cut's scene, or a sound track (writes sound.json)")
    s.add_argument("slug"); s.add_argument("track", help="a scene of a cut, or a sound track"); s.add_argument("take")
    s.set_defaults(fn=cmd_take_use)
    s = sub.add_parser("proxies", help=argparse.SUPPRESS); s.add_argument("slug")   # (started by the app: the clips a cut's frame folders play as)
    s.set_defaults(fn=lambda a: __import__("cut").make_proxies(hf_dir(a.slug), a.slug))
    s = sub.add_parser("cut", help="a film made as a cut: show it, or add, trim, move or drop a scene")
    s.add_argument("slug"); s.add_argument("scene", nargs="?", help="the scene to add or change (an id: lowercase letters, digits, dashes)")
    s.add_argument("--title"); s.add_argument("--after", help="put it after this scene"); s.add_argument("--first", action="store_true", help="put it first")
    s.add_argument("--in", dest="start", help="where it starts in its take: seconds, m:ss or frames (132f)")
    s.add_argument("--out", dest="end", help="where it ends in its take (\"\" for the take's end)")
    s.add_argument("--len", type=float, help="a gap (a scene with no take yet): how long it lasts")
    s.add_argument("--prompt", help="a gap: what should go there, for whoever makes it")
    s.add_argument("--blend", help="made in Blender: the .blend (its scene, camera and output settings)"); s.add_argument("--frames", help="the frames to render, e.g. 1-168")
    s.add_argument("--note"); s.add_argument("--refs", help="the library scenes it borrows, comma-separated (film/s03)")
    s.add_argument("--drop", action="store_true", help="take the scene out of the cut (its takes are kept)")
    s.set_defaults(fn=cmd_cut)
    s = sub.add_parser("note", help="pin a note to a moment of the film (the person's feedback, from the app or the chat)")
    s.add_argument("slug"); s.add_argument("at", help="film time (0:18.66 or 18.66), or a beat id / number (its start)"); s.add_argument("note")
    s.add_argument("--by", default="chat", choices=["person", "chat", "claude"]); s.add_argument("--render", help="the render it was seen in (default: the newest)")
    s.set_defaults(fn=cmd_note)
    s = sub.add_parser("notes", help="the notes pinned to moments (open ones; --all for done too)"); s.add_argument("slug"); s.add_argument("--all", action="store_true"); s.set_defaults(fn=cmd_notes)
    s = sub.add_parser("note-done", help="close a pinned note with what changed")
    s.add_argument("slug"); s.add_argument("id"); s.add_argument("--done", required=True); s.add_argument("--render", help="the render that has the fix (default: the newest)")
    s.set_defaults(fn=cmd_note_done)
    s = sub.add_parser("assets", help="every still and clip the film uses, where, and what made it"); s.add_argument("slug")
    s.add_argument("--frames", action="store_true", help="list every frame of a stack (a render's frames) instead of one line for the stack"); s.set_defaults(fn=cmd_assets)
    s = sub.add_parser("compile", help="write a HyperFrames film's index.html and scenes from its film.json")
    s.add_argument("slug"); s.set_defaults(fn=cmd_compile)
    s = sub.add_parser("scenes", help="the scene types and moves a film.json can use"); s.set_defaults(fn=lambda a: print(hf.describe()))
    s = sub.add_parser("kit", help="a HyperFrames film written as code: start one with the film kit (motion, 3D, its profile), or bring its kit up to date")
    s.add_argument("slug", nargs="?"); s.add_argument("--profile", help="the profile it is made in (default: its STORYBOARD.md's, else the project's)")
    s.add_argument("--format", help="WIDTHxHEIGHT for a new film (default 1920x1080)"); s.add_argument("--force", action="store_true", help="replace kit files changed by hand")
    s.add_argument("--board", help="start the film from a board: one beat per beat of it, each paired with the scene it borrows")
    s.add_argument("--all", action="store_true", help="bring every code film's kit up to date"); s.set_defaults(fn=cmd_kit)
    s = sub.add_parser("edit", help="change a film.json film in small steps, then compile it (JSON edits, or: set|retime|move|remove ...)")
    s.add_argument("slug"); s.add_argument("edit", nargs="*", help="an edit: JSON, or e.g. set fast value=17 / retime fast 2.5 / move fast after open")
    s.add_argument("--file", help="edits from a JSON file (- for stdin)")
    s.add_argument("--unlock", action="store_true", help="the person said yes: change a locked (approved) scene, and unlock it"); s.set_defaults(fn=cmd_edit)
    s = sub.add_parser("check", help="HyperFrames' check of a film (lint, layout, contrast, timing), in a few lines")
    s.add_argument("slug"); s.add_argument("--limit", type=int, default=8); s.add_argument("--all", action="store_true", help="every finding, also the ones a compiled film always has")
    s.add_argument("--shapes", action="store_true", help="also lay a film written as code out in all four shapes, and name words outside the clear area or too small to read")
    s.add_argument("--timeout", type=int, default=600); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("guide", help="one short section on making a HyperFrames film: scenes, scene <type>, edits, motion, variables, check, craft, sound")
    s.add_argument("topic", nargs="?"); s.add_argument("arg", nargs="?"); s.add_argument("--film", help="motion: the film whose profile to describe")
    s.set_defaults(fn=cmd_guide)
    s = sub.add_parser("specimen", help="a HyperFrames film that shows every scene and move of the kit, in a profile")
    s.add_argument("slug", nargs="?", default="kit-specimen"); s.add_argument("--profile", help="the profile to show it in (default: the project's)")
    s.add_argument("--force", action="store_true"); s.set_defaults(fn=cmd_specimen)
    s = sub.add_parser("strip", help="how a scene moves, as one picture: 12 to 16 frames in order with their times, and when it moves and stands still")
    s.add_argument("what", help="a library scene (film/sNN or uploads/<id>), or a film of yours"); s.add_argument("beat", nargs="?", help="a film of yours: the beat"); s.set_defaults(fn=cmd_strip)
    s = sub.add_parser("sheet"); s.add_argument("slug"); s.add_argument("--beat"); s.add_argument("--render", help="this render of it, not the newest (or a Blender scene's newer test)"); s.add_argument("--out")
    s.add_argument("--tool", action="store_true", help=argparse.SUPPRESS); s.set_defaults(fn=cmd_sheet)   # (asked by film_sheet: said in its words)
    a = ap.parse_args()
    try:
        a.fn(a)
    except (KeyError, ValueError, FileExistsError) as e:
        sys.exit(str(e.args[0] if isinstance(e, KeyError) and e.args else e).strip("'\""))


if __name__ == "__main__":
    main()
