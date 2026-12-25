"""HyperFrames films written as code: Spliced's film kit in the film's own kit/ folder.

A Remotion film is code built on the film kit's library (remotion/src/lib). A HyperFrames film can be the same: hand-
written compositions (index.html and compositions/*.html, one per beat), built on this kit, so it moves on its
profile and can do anything code can draw. HyperFrames renders a film's folder as its whole world, and Build's preview
serves only from inside one film's folder, so the kit lives in each film:

  kit/motion.js    the profile's motion for GSAP (Spliced.motion: roles, words, counts, scene changes, at() for frame
                   code) and Spliced.three(fn), which loads kit/3d.js. The package's hfkit/motion.js
  kit/3d.js        three.js on the film's clock: stages, models from Blender, SVGs made solid, finishes, shots. The
                   package's hfkit/3d.js, with the film kit's look.json (finishes and lights, shared with Remotion)
  kit/profile.js   the film's profile as code: its motion as GSAP eases, its colours, typefaces and logo, and the words a
                   person changed by hand (words.json, handcode.py). Written again
                   from the profile every time (film kit, and before a render), never edited
  index.html       a block in <head> between <!-- spliced:kit --> markers: GSAP, the profile's fonts, the kit's
                   scripts, and the import map for three.js (pinned, every file by its hash) and "spliced/" -> kit/

kit/.spliced-kit.json remembers what each kit file held, so one changed by hand is kept (and named) instead of written
over, as the Remotion kit does. A new film gets a starting index.html, one beat in compositions/open.html and a
STORYBOARD.md (the plan Build reads: a frame per beat, naming its composition); `film kit` never touches them again.
"""
import hashlib, json, os, re

import hf, hfmotion, paths, readfile

SRC = os.path.join(paths.TOOLS, "hfkit")
LOOK = os.path.join(paths.TOOLS, "kit", "managed", "src", "lib", "three", "look.json")
FILES = ("motion.js", "3d.js")
MANIFEST = ".spliced-kit.json"   # a dot name: the preview never serves it
BEGIN, END = "<!-- spliced:kit", "<!-- /spliced:kit -->"
BLOCK = re.compile(r"[ \t]*<!-- spliced:kit.*?<!-- /spliced:kit -->\n?", re.S)
MARK = "written by `spliced film kit`"


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def look():
    with open(LOOK, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if k != "_note"}


def managed():
    """{name: text} of the kit's own files, as this Spliced has them."""
    out = {}
    for name in FILES:
        with open(os.path.join(SRC, name), encoding="utf-8") as f:
            text = f.read()
        if name == "3d.js":
            text = text.replace("/*LOOK*/ {}", json.dumps(look(), separators=(",", ":")), 1)
        out[name] = text
    return out


def words(film_dir, unread=None):
    """The words a person changed by hand in a film written as code (words.json, handcode.py): {key: {from, to}}, only what
    is one. The page gets them with the profile, and Spliced.words puts each in place of the text it was written over.
    `unread` is the answer for a file that is there and can't be read, {} when it isn't given."""
    try:
        text = readfile.read_text(os.path.join(film_dir, "words.json"))
        got = json.loads(text) if text.strip() else {}
        if not isinstance(got, dict):
            raise ValueError
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return {} if unread is None else unread
    return {k: {"from": v["from"], "to": v["to"]} for k, v in got.items() if re.fullmatch(r"[a-z][a-z0-9-]{0,39}\.[a-z][a-z0-9_-]{0,39}", k)
            and isinstance(v, dict) and all(isinstance(v.get(x), str) for x in ("from", "to"))}


WORDS = "window.SPLICED_WORDS = "


def with_words(js, said):
    """kit/profile.js with these words in it: one line at its end, as data (nothing in it can end the script)."""
    js = "".join(x for x in js.splitlines(True) if not x.startswith(WORDS))
    return js + (WORDS + json.dumps(said, separators=(",", ":")).replace("<", "\\u003c") + ";\n" if said else "")


# The colours and typefaces a person set by hand in a film written as code (theme.json, handlook.py), over its profile's.
THEME = "theme.json"
THEME_BAD = ("theme.json can't be used, so the film keeps the colours and typefaces it had. It holds only bg, fg, accent and muted (each #RRGGBB), "
             "and font and text_font (a typeface's name). Mend it, or move it away")
SET = "Object.assign(window.SPLICED_PROFILE.look, "


def families(profile):
    """{typeface: where it comes from} for those the profile names."""
    f = (profile or {}).get("fonts") or {}
    return {d["family"]: d.get("source") or "local" for d in (f.get("text") or {}, f.get("headline") or {}) if hf.FONT.fullmatch(d.get("family") or "")}


def theme(film_dir, unread=None):
    """theme.json: {bg, fg, accent, muted, font, text_font}, those that are set. A file with anything else in it isn't used at
    all. `unread` is the answer for that one and for one that can't be read, {} when it isn't given."""
    try:
        got = readfile.read_json(os.path.join(film_dir, THEME))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        got = None
    good = isinstance(got, dict) and all(isinstance(v, str) and (hf.HEX6.fullmatch(v) if k in ("bg", "fg", "accent", "muted") else k in ("font", "text_font") and hf.FONT.fullmatch(v))
                                         for k, v in got.items())
    return got if good else {} if unread is None else unread


def _look(L):
    return {"bg": L.bg, "fg": L.fg, "accent": L.accent, "muted": L.muted, "font": L.stack(L.head), "textFont": L.stack(L.body), "fontName": L.head, "textFontName": L.body}


def with_look(js, said, profile):
    """kit/profile.js with these over the profile's: one line at its end, as data. A typeface the profile doesn't name is left out."""
    js = "".join(x for x in js.splitlines(True) if not x.startswith(SET))
    said = {k: v for k, v in said.items() if k not in ("font", "text_font") or v == hf.SYSTEM_FONT or v in families(profile)}
    was, now = _look(hf.Look({}, profile)), _look(hf.Look({"theme": said}, profile))
    new = {k: v for k, v in now.items() if v != was[k]}
    return js + (SET + json.dumps(new, separators=(",", ":")).replace("<", "\\u003c") + ");\n" if new else "")


def profile_js(profile, name=""):
    """The film's profile as code: window.SPLICED_PROFILE, read by kit/motion.js. `profile` is what film.film_profile
    gives (palette, fonts, motion, logo); its motion becomes GSAP eases with the formulas the plan compiler uses."""
    import profiles
    L = hf.Look({}, profile)
    m = hfmotion.derive(profile.get("motion") or {})
    roles = ",".join(f'{json.dumps(r)}:{{ease:{e},seconds:{s:g}}}' for r, (e, s) in ((r, hfmotion.ease(sp)) for r, sp in m["roles"].items()))
    curves = ",".join(f"{k}:{hfmotion.ease(hfmotion.tw(k, 1, ''))[0]}" for k in ("emphasizedDecelerate", "emphasizedAccelerate", "standard"))
    lk = {**_look(L), "logo": profile.get("logo") or "", "colors": profiles._colors(profile.get("palette") or [])}
    data = {"name": name or "none", "motion": m["name"], "stagger": m["stagger"], "viewChange": m["viewChange"], "text": m["text"],
            "idle": m["idle"], **({"grey": m["grey"]} if m.get("grey") else {}), "look": lk, "safe": hf.SAFE}
    body = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return (f"// {MARK} from the profile {name or 'none'}: its motion as GSAP eases, its colours, typefaces and logo.\n"
            "// Written again from the profile every time; change the profile (spliced profile), not this file.\n"
            + "(() => {\n" + hfmotion.RUNTIME_JS + "\n"   # its own scope: a page may have an E of its own
            + f"window.SPLICED_PROFILE = Object.assign({body}, {{ roles: {{{roles}}}, curves: {{{curves}}} }});\n}})();\n")


def importmap():
    return {"imports": {"three": hf.THREE_CDN + "build/three.module.js", "three/addons/": hf.THREE_CDN + "examples/jsm/", "spliced/": "./kit/"},
            "integrity": {hf.THREE_CDN + f: h for f, h in hf.THREE_FILES.items()}}


def head_block(profile):
    """What Spliced keeps in the page's <head>, between its markers."""
    L = hf.Look({}, profile)
    links, faces = L.font_head()
    lines = [f"{BEGIN}: {MARK}: GSAP, the profile's fonts, the kit and three.js. Kept current, so put your own tags outside it -->",
             f'<script src="{hf.GSAP}" integrity="{hf.GSAP_SRI}" crossorigin="anonymous"></script>', *links]
    if faces.strip():
        lines.append(f"<style>{faces.strip()}</style>")
    lines += ['<script src="kit/profile.js"></script>', '<script src="kit/motion.js"></script>',
              '<script type="importmap">' + json.dumps(importmap(), separators=(",", ":")) + "</script>", END]
    return "".join(f"    {x}\n" for x in lines)


def starter_index(fmt, title, block, first="open", beats=None):
    w, h = fmt.split("x")
    hosts, at = [], 0.0
    for b in beats or [{"id": first, "length": 4}]:
        hosts.append(f'''      <div id="{b['id']}" data-composition-id="{b['id']}" data-composition-src="compositions/{b['id']}.html"
           data-start="{at:g}" data-duration="{b['length']:g}" data-track-index="1" data-width="{w}" data-height="{h}"></div>''')
        at = round(at + b["length"], 3)
    hosts, total = "\n".join(hosts), f"{at:g}"
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w}, height={h}" />
    <title>{hf.esc(title)}</title>
{block}    <style>
      html, body {{ margin: 0; background: var(--bg, #0B0F14); }}
      #main {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; }}
    </style>
  </head>
  <body>
    <!-- The film: one clip per beat, each a composition in compositions/ (STORYBOARD.md names them). Add a beat with
         its own host below: data-start (seconds into the film), data-duration, and the same id in its file. -->
    <div id="main" data-composition-id="main" data-start="0" data-width="{w}" data-height="{h}" data-duration="{total}">
{hosts}
    </div>
    <script>
      document.documentElement.style.setProperty("--bg", Spliced.look.bg);
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""


def starter_beat(fmt, first="open", heading="A first beat", line="Words arrive in the profile's own style.", fit=True):
    """A new film's beat. fit=False is the one an older Spliced wrote, sized for one frame (film._untouched_starter knows both)."""
    w, h = fmt.split("x")
    short = int(min(w, h, key=int))
    size = lambda share: f"calc({round(1080 * share)} * var(--u))" if fit else f"{round(short * share)}px"
    pad = "var(--safe)" if fit else "0 9%"
    root = f'Spliced.fit("{first}")' if fit else f"""document.querySelector('[data-composition-id="{first}"]')"""
    note = """        /* Sizes are calc(<at 1080> * var(--u)), so the beat fits every shape. Where columns must stack:
           #root[data-shape="tall"] .cols { grid-template-columns: 1fr; } */
""" if fit else ""
    js = lambda s: json.dumps(" ".join(s.split()), ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html>
  <body>
    <template>
      <style>
{note}        #root {{ position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: {pad};
                 box-sizing: border-box; background: var(--bg); color: var(--fg); font-family: var(--font); }}
        #root h1 {{ font-size: {size(0.1)}; line-height: 1; margin: 0; letter-spacing: -0.03em; }}
        #root p {{ font-size: {size(0.04 if fit else 0.035)}; color: var(--muted); margin: 0.6em 0 0; }}
      </style>
      <div id="root" data-composition-id="{first}" data-width="{w}" data-height="{h}">
        <h1 id="title"></h1>
        <p id="line"></p>
      </div>
      <script>
        (() => {{
          const L = Spliced.look, M = Spliced.motion, root = {root};
          for (const [k, v] of Object.entries({{ bg: L.bg, fg: L.fg, muted: L.muted, accent: L.accent, font: L.font }})) root.style.setProperty("--" + k, v);
          root.querySelector("#title").textContent = Spliced.words("{first}.title", {js(heading)});
          root.querySelector("#line").textContent = Spliced.words("{first}.line", {js(line)});
          const tl = gsap.timeline({{ paused: true }});
          M.words(tl, root.querySelector("#title"), 0.05);
          M.enter(tl, root.querySelector("#line"), 0.6, {{ move: "rise" }});
          window.__timelines["{first}"] = tl;
        }})();
      </script>
    </template>
  </body>
</html>
"""


def starter_storyboard(title, fmt, profile_name):
    return f"""---
title: {title}
format: {fmt}
profile: {profile_name or "none"}
message: One sentence: what the film says, and to whom
---

# {title}

One frame per beat, in order. Each names its composition (compositions/<beat>.html, the same id as its host in
index.html); Build reads this as the film's plan and shows each beat beside its part of the render.

## Frame 1: Opening (compositions/open.html)
- status: todo
- scene: what is on screen, and how it moves
- time: when each element arrives and settles, in seconds from the beat's start; how long it holds
- voiceover: ""
"""


def board_storyboard(title, fmt, profile_name, board, beats):
    """STORYBOARD.md for a film started from a board (film kit --board): one frame per beat, each naming its
    composition by the beat's id, and what it borrows. beats: [{id, title, note, ref, ref_title, length}]."""
    frames = []
    for n, b in enumerate(beats, 1):
        borrow = f"Borrows {b['ref']}" + (f" ({b['ref_title']}, {b['length']:g} s): read its breakdown and frames first, "
                                          f"and keep its length" if b.get("ref_title") else "") if b.get("ref") else ""
        frames.append(f"## Frame {n}: {b['title']} (compositions/{b['id']}.html)\n- status: todo\n- scene: {b.get('note') or 'what is on screen, and how it moves'}\n"
                      f"- time: when each element arrives and settles; keep the beat's length\n"
                      f"- voiceover: \"\"\n" + (f"\n{borrow}.\n" if borrow else ""))
    return f"""---
title: {title}
format: {fmt}
profile: {profile_name or "none"}
board: {board}
message: One sentence: what the film says, and to whom
---

# {title}

One frame per beat of the board {board!r}, in order. Each names its composition (compositions/<beat>.html, the same id
as its host in index.html); Build shows each beat beside its part of the render and the scene it borrows. Keep each
beat's id: Build pairs a beat with its scene by it.

""" + "\n".join(frames)


def front_matter(film_dir):
    try:
        md = readfile.read_text(os.path.join(film_dir, "STORYBOARD.md"))
    except (OSError, ValueError):
        return {}
    m = re.match(r"^---\n(.*?)\n---", md, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else []):
        k, _, v = line.partition(":")
        if v:
            out[k.strip()] = v.strip().strip('"')
    return out


def write_files(film_dir, profile, name="", force=False):
    """kit/'s files: the kit's own (unless changed by hand, or force) and profile.js. ([written], [kept by hand])."""
    kit = os.path.join(film_dir, "kit")
    os.makedirs(kit, exist_ok=True)
    mp = os.path.join(kit, MANIFEST)
    try:
        with open(mp, encoding="utf-8") as f:
            had = json.load(f).get("files", {})
    except (OSError, ValueError):
        had = {}
    wrote, kept, files = [], [], {}
    for fname, text in managed().items():
        p = os.path.join(kit, fname)
        files[fname] = _sha(text)
        try:
            with open(p, encoding="utf-8") as f:
                now = f.read()
        except OSError:
            now = None
        if now == text:
            continue
        if now is not None and _sha(now) != had.get(fname) and not force:
            kept.append(f"kit/{fname}")
            files[fname] = had.get(fname, "")
            continue
        hf._write(p, text)
        wrote.append(f"kit/{fname}")
    p, said = os.path.join(kit, "profile.js"), words(film_dir, unread=False)
    try:
        was = readfile.read_text(p)
    except (OSError, ValueError):
        was = ""
    pj = with_words(profile_js(profile, name), said or {})
    look = {} if os.path.isfile(os.path.join(film_dir, "film.json")) else theme(film_dir, unread=False)   # (a plan has its own theme)
    pj = with_look(pj, look or {}, profile)
    for bad, line in ((said is False, WORDS), (look is False, SET)):   # a file that can't be used: the page keeps what it had
        if bad:
            pj += "".join(x for x in was.splitlines(True) if x.startswith(line))
    if was != pj:
        hf._write(p, pj)
        wrote.append("kit/profile.js")
    with paths.writing(mp, keep=True) as f:
        json.dump({"_note": "Written by spliced film kit: what each kit file held, so one changed by hand is kept. "
                            "The kit's files are Spliced's; put your own code beside them.", "files": files}, f, indent=1)
        f.write("\n")
    return wrote, kept


def write(film_dir, profile, name="", fmt="1920x1080", title="", force=False, first="open", beats=None):
    """The kit in a film written as code: kit/, the <head> block, and for a new film a starting index.html, beat and
    STORYBOARD.md. A film built from film.json gets kit/ only (film compile puts the block in its page).
    beats ([{id, length, heading, line}]) gives a new film one clip each, from a storyboard laid out in the app.
    Returns {written, kept, started}."""
    os.makedirs(film_dir, exist_ok=True)
    wrote, kept = write_files(film_dir, profile, name, force)
    idx = os.path.join(film_dir, "index.html")
    title = title or os.path.basename(film_dir).replace("-", " ").capitalize()
    started = False
    if os.path.isfile(os.path.join(film_dir, "film.json")):
        pass   # the plan's compiler writes index.html, with the block when kit/ is there
    elif not os.path.isfile(idx):
        hf._write(idx, starter_index(fmt, title, head_block(profile), first, beats))
        os.makedirs(os.path.join(film_dir, "compositions"), exist_ok=True)
        for b in beats or [{"id": first}]:
            beat = os.path.join(film_dir, "compositions", f"{b['id']}.html")
            if not os.path.isfile(beat):
                hf._write(beat, starter_beat(fmt, b["id"], **{k: b[k] for k in ("heading", "line") if k in b}))
        sb = os.path.join(film_dir, "STORYBOARD.md")
        if not os.path.isfile(sb):
            hf._write(sb, starter_storyboard(title, fmt, name))
        wrote += ["index.html", f"compositions/{first}.html", "STORYBOARD.md"]
        started = True
    else:
        with open(idx, encoding="utf-8") as f:
            page = f.read()
        block = head_block(profile)
        if BLOCK.search(page):
            new = BLOCK.sub(lambda _: block, page, count=1)
        else:
            m = re.search(r"<head\b[^>]*>\n?", page, re.I)
            if not m:
                raise ValueError("index.html has no <head>: add one, then run film kit again")
            new = page[:m.end()] + block + page[m.end():]
        if new != page:
            hf._write(idx, new)
            wrote.append("index.html (the kit's block in <head>)")
    return {"written": wrote, "kept": kept, "started": started}


def has_kit(film_dir):
    return os.path.isfile(os.path.join(film_dir, "kit", "motion.js"))


# ---------- a film that fits every shape ----------
FITS = re.compile(r"\bSpliced\.fit\(\s*([\"'`])([a-z0-9][\w-]*)\1\s*\)")
NOTES = re.compile(r"/\*.*?(?:\*/|\Z)|<!--.*?(?:-->|\Z)|(?<![:\w\"'`])//[^\n]*", re.S)
SIZED = re.compile(r"(?<![\w-])((?:font-size|(?:min-|max-)?(?:width|height)|top|right|bottom|left|inset|gap|(?:row|column)-gap|flex-basis|grid-template(?:-columns|-rows)?|(?:margin|padding)(?:-\w+)?)"
                   r"\s*:[^;{}\"'`]{0,200}?(?<![\w.])(\d{1,5})(?:\.\d+)?px)", re.I)
HAIR = 8   # px: a line, a nudge


def fitting(film_dir, comps):
    """Which beats of a film written as code say they fit every shape, by calling Spliced.fit("<beat>"), and which of those still
    have sizes typed for one frame: {beat: None (it doesn't say so) or [the sizes typed in px]}. comps: film.hf_compositions. Only the
    film's own files are read (film.own_file: one linked in counts where links may lead out)."""
    import film
    out = {}
    for c in comps:
        path = film.own_file(film_dir, c["src"])
        try:
            code = NOTES.sub("", readfile.read_text(path)) if path else ""
        except (OSError, ValueError):
            code = ""
        says = any(m.group(2) == c["id"] for m in FITS.finditer(code))
        out[c["id"]] = [" ".join(m.group(1).split()) for m in SIZED.finditer(code) if int(m.group(2)) > HAIR] if says else None
    return out


def typed_lines(found):
    """What the check says about them: a line per beat that says it fits every shape and doesn't."""
    return [f"  note {beat}: it calls Spliced.fit but has sizes in px ({', '.join(px[:3])}{', ...' if px[3:] else ''}), which stay as they are in another shape. "
            "Write each as calc(<at 1080> * var(--u))" for beat, px in found.items() if px]
