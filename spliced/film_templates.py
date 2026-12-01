"""Film templates: an approved film becomes how a kind of film is made.

  spliced template                                      the project's templates (the same as list)
  spliced template add <film> --as "<kind>" [--note "..."] [--shared <path> ...] [--first]
  spliced template show "<kind>"                        a short brief for an agent: the films it comes from, the
                                                        files that hold its grammar, its sound, its profile and rules
  spliced template remove "<kind>" [<film>]             forget a template, or one film of it
  spliced film new <slug> --template "<kind>"           start a HyperFrames film of that kind

A template is the project's: a kind of film ("feature video", "customer story") and the films that show how one is
made, the first of them the pilot. It is kept in library/templates.json and points at the films by their slug; it
never copies them, so a film that changes changes the template. Add a second film to the same kind and the template
learns what stays the same from one film to the next and what changes.

What a new film of the kind starts with (`film new --template`): a BRIEF.md with the pilot's brief's shape (its front
matter keys, the values every film of the kind shares, <fill in> for the rest, its section headings), and the
template's shared files, never a film's content. Shared files are the design spec (frame.md, or any other note that
isn't the brief or the storyboard), assets/shared/, the HyperFrames project files, what `--shared` names, and, once
the template has two films, every file that is the same in all of them (the logo, the fonts, the UI kit, the house
sound effects).

Only HyperFrames films (videos/<slug>/, or <folder>/<slug>/) can be a template's films for now.
"""
import datetime as dt, hashlib, json, os, re, shutil, sys
from html.parser import HTMLParser

import paths

FILE = paths.FILM_TEMPLATES
FILL = "<fill in>"
# what a film folder holds that is never the template's to copy: its plan and content, its renders, its packages
NEVER = {"brief.md", "storyboard.md", "index.html", "film.json", "package.json", "package-lock.json", "meta.json", "review.json",
         "sound.json", "takes.json", "notes.json"}
SKIP_DIRS = set(paths.PREVIEW_SKIP) | {"capture", "build", ".cache"}
NOTES = {"brief.md", "storyboard.md", "agents.md", "claude.md", "gemini.md", "readme.md"}   # notes that aren't a design spec
SCAFFOLD = ("hyperframes.json", "AGENTS.md", "CLAUDE.md", "GEMINI.md")   # HyperFrames' own project files: never content
AUDIO = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
# with a single film, which brief values are its own content (with two or more, the films themselves say so)
CONTENT_KEYS = {"message", "title", "length", "duration", "feature", "subject", "name", "date", "hook", "headline", "cta", "product"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def now():
    return dt.datetime.now().replace(microsecond=0).isoformat()


def key_of(kind):
    return re.sub(r"[^a-z0-9]+", "-", str(kind or "").lower()).strip("-")[:60]


# ---------- the store ----------
def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    t = d.get("templates")
    return {"format": 1, "templates": t if isinstance(t, dict) else {}}


def save(d):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, FILE)


def find(kind, d=None):
    """(key, template) for a kind by its name or key, any case. KeyError says which kinds there are."""
    d = d or load()
    k = key_of(kind)
    if k in d["templates"]:
        return k, d["templates"][k]
    names = ", ".join(f'"{t.get("name") or x}"' for x, t in d["templates"].items())
    raise KeyError(f"no template called {kind!r}" + (f" (the project has {names})" if names else
                                                       f" (the project has none yet: {paths.CLI} template add <film> --as \"<kind>\")"))


# ---------- films ----------
def _films():
    import film
    return film.hf_dirs()


def film_dir(slug):
    d = _films().get(slug)
    if not d:
        raise KeyError(f"no HyperFrames film called {slug!r} ({paths.CLI} film list); a template's films are HyperFrames films")
    return d


def _walk(d):
    """Every file of a film folder, relative to it, without its renders, packages, captures or dot names."""
    out = []
    for dp, dn, fn in os.walk(d):
        dn[:] = sorted(x for x in dn if not x.startswith(".") and not (dp == d and x in SKIP_DIRS) and x != "node_modules")
        for f in sorted(fn):
            if not f.startswith("."):
                out.append(os.path.relpath(os.path.join(dp, f), d).replace(os.sep, "/"))
    return out


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def _named(d, names):
    """The file in d whose name is one of names, any case, or None."""
    low = {n.lower() for n in names}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.lower() in low and os.path.isfile(os.path.join(d, f)):
            return f
    return None


def specs(d):
    """A film's design notes: every Markdown file in its folder that isn't the brief, the storyboard or an agent's
    instructions (frame.md, design.md, SERIES.md...)."""
    return [f for f in sorted(os.listdir(d)) if f.lower().endswith(".md") and f.lower() not in NOTES and os.path.isfile(os.path.join(d, f))]


def _digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _same_everywhere(dirs):
    """Files at the same place, byte for byte the same, in every one of the film folders."""
    if len(dirs) < 2:
        return set()
    out = set()
    for f in _walk(dirs[0]):
        if os.path.basename(f).lower() in NEVER:
            continue
        a = os.path.join(dirs[0], f)
        others = [os.path.join(x, f) for x in dirs[1:]]
        if not all(os.path.isfile(o) and os.path.getsize(o) == os.path.getsize(a) for o in others):
            continue
        h = _digest(a)
        if all(_digest(o) == h for o in others):
            out.add(f)
    return out


def shared(t, dirs=None):
    """The files of the pilot a new film of the kind starts with: {relative path: why}."""
    dirs = dirs or [film_dir(s) for s in t["films"]]
    pilot = dirs[0]
    files = _walk(pilot)
    out = {}
    for f in SCAFFOLD:
        if os.path.isfile(os.path.join(pilot, f)):
            out[f] = "HyperFrames project file"
    for f in specs(pilot):
        out[f] = "design spec"
    for f in files:
        if f.startswith("assets/shared/"):
            out[f] = "assets/shared"
    for f in _same_everywhere(dirs):
        out.setdefault(f, "the same in every film")
    for m in t.get("shared") or []:
        m = m.strip("/")
        for f in files:
            if f == m or f.startswith(m + "/"):
                out[f] = "marked shared"
    return {f: why for f, why in sorted(out.items()) if os.path.basename(f).lower() not in NEVER}


def _grouped(files, pilot):
    """Shared files for reading: a folder whose every file is shared is one line ("assets/brand/ (5 files)")."""
    every, chosen = set(_walk(pilot)), set(files)
    lines, done = [], set()
    for f in sorted(chosen):
        if f in done:
            continue
        parts, pick = f.split("/"), f
        for i in range(1, len(parts)):   # the highest folder whose files are all shared
            pre = "/".join(parts[:i]) + "/"
            inside = {x for x in every if x.startswith(pre)}
            if inside and inside <= chosen:
                pick = pre
                break
        if pick.endswith("/"):
            inside = {x for x in chosen if x.startswith(pick)}
            done |= inside
            lines.append(f"{pick} ({len(inside)} file{'s' if len(inside) != 1 else ''})")
        else:
            done.add(f)
            lines.append(f)
    return lines


# ---------- briefs ----------
FRONT = re.compile(r"^---\n(.*?)\n---\n?", re.S)


def _front_lines(md):
    """A brief's front matter as [(key, [its lines])], in order; a line that doesn't start a key belongs to the one
    before it."""
    m = FRONT.match(md)
    out = []
    for line in (m.group(1).splitlines() if m else []):
        km = re.match(r"^([A-Za-z_][\w-]*)\s*:", line)
        if km:
            out.append((km.group(1), [line]))
        elif out:
            out[-1][1].append(line)
    return out


def _front_value(lines):
    v = lines[0].split(":", 1)[1] if ":" in lines[0] else ""
    return " ".join([v.strip()] + [x.strip() for x in lines[1:]]).strip().strip('"')


def _sections(md):
    """A brief's body as {heading: [non-empty lines]} for each `## ` heading."""
    body = FRONT.sub("", md, count=1)
    out = {}
    for part in re.split(r"(?m)^## ", body)[1:]:
        head, _, rest = part.partition("\n")
        out[head.strip()] = [x.rstrip() for x in rest.splitlines() if x.strip()]
    return out


def brief_shape(t, dirs=None):
    """What a brief of this kind keeps and what each film fills in: {"same": {key: value}, "varies": [key], "keys": [...]}."""
    dirs = dirs or [film_dir(s) for s in t["films"]]
    briefs = [_read(os.path.join(d, _named(d, ["BRIEF.md"]) or "BRIEF.md")) for d in dirs]
    fronts = [dict((k, _front_value(v)) for k, v in _front_lines(b)) for b in briefs]
    keys = [k for k, _ in _front_lines(briefs[0])]
    same, varies = {}, []
    for k in keys:
        vals = [f.get(k) for f in fronts]
        if k == "template":
            continue
        if (len(dirs) > 1 and len(set(vals)) == 1) or (len(dirs) == 1 and k.lower() not in CONTENT_KEYS):
            same[k] = vals[0]
        else:
            varies.append(k)
    return {"keys": keys, "same": same, "varies": varies, "briefs": briefs}


def new_brief(t, slug, dirs=None):
    """A new film's BRIEF.md: the pilot's brief's shape, the values every film of the kind shares, <fill in> for the
    rest, and under each heading only the lines every film's brief has there."""
    dirs = dirs or [film_dir(s) for s in t["films"]]
    shape = brief_shape(t, dirs)
    briefs = shape["briefs"]
    name = t.get("name") or ""
    lines = ["---"]
    for k, kl in _front_lines(briefs[0]):
        if k == "template":
            continue
        lines += kl if k in shape["same"] else [f"{k}: {FILL}"]
    lines += [f"template: {name}", "---", ""]
    pilot = paths.rel(dirs[0])
    lines += [f"Made from the template \"{name}\" (`{paths.CLI} template show \"{name}\"`). Its pilot is {pilot}/: read its",
              "BRIEF.md, STORYBOARD.md and design spec, and write this film in the same grammar with its own content. Replace",
              f"every {FILL} below; a section's lines that are already here are the same in every film of the kind.", ""]
    others = [_sections(b) for b in briefs[1:]]
    for head, body in _sections(briefs[0]).items():
        keep = [x for x in body if others and all(x.strip() in {y.strip() for y in o.get(head, [])} for o in others)]
        lines += [f"## {head}", "", FILL, *keep, ""]
    if not _sections(briefs[0]):
        lines += ["## Intent", "", FILL, ""]
    return "\n".join(lines).rstrip() + "\n"


# ---------- index.html: the pilot's page with its frames taken out ----------
class _Root(HTMLParser):
    """Where the first element with a data-composition-id (the film's root) opens and closes."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.open_at = self.open_end = self.close_at = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if self.close_at is not None:
            return
        if self.open_at is None:
            if any(k == "data-composition-id" for k, _ in attrs):
                self.open_at = self.getpos()
                self.open_len = len(self.get_starttag_text() or "")
                self.depth = 1
            return
        if tag not in VOID:
            self.depth += 1

    def handle_endtag(self, tag):
        if self.open_at is None or self.close_at is not None or tag in VOID:
            return
        self.depth -= 1
        if self.depth == 0:
            self.close_at = self.getpos()


def skeleton(html, note):
    """The pilot's index.html with everything inside its root composition taken out: its head (fonts, styles, the
    stage) and the root's size stay; its frames, music and effects are the pilot's content. None if it has no root."""
    p = _Root()
    try:
        p.feed(html)
        p.close()
    except Exception:   # (an HTML parser error on a page someone wrote is a page we don't start from)
        return None
    if p.open_at is None or p.close_at is None:
        return None
    starts = [0]
    for line in html.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def at(pos):
        return starts[pos[0] - 1] + pos[1]

    head_end = at(p.open_at) + p.open_len
    close = at(p.close_at)
    indent = re.search(r"([ \t]*)$", html[:at(p.open_at)]).group(1)
    return html[:head_end] + f"\n{indent}  <!-- {note} -->\n{indent}" + html[close:]


# ---------- what a template is ----------
def add(slug, kind, note="", marked=(), first=False):
    d = load()
    film_dir(slug)   # it must be a film
    name = " ".join(str(kind or "").split())
    k = key_of(name)
    if not k:
        raise ValueError("name the kind of film, e.g. --as \"feature video\"")
    t = d["templates"].get(k) or {"name": name, "films": [], "shared": [], "note": "", "added": now()}
    if first:
        t["films"] = [slug] + [f for f in t["films"] if f != slug]
    elif slug not in t["films"]:
        t["films"].append(slug)
    if note:
        t["note"] = " ".join(str(note).split())
    for m in marked or ():
        m = str(m).strip().strip("/")
        if not m or m.startswith(("/", "~")) or ".." in m.split("/"):
            raise ValueError(f"{m!r} is not a path inside the film")
        if not os.path.exists(os.path.join(film_dir(t["films"][0]), m)):
            raise ValueError(f"{m!r} is not in {t['films'][0]}'s folder")
        if m not in t["shared"]:
            t["shared"].append(m)
    t["updated"] = now()
    d["templates"][k] = t
    save(d)
    return k, t


def remove(kind, slug=None):
    d = load()
    k, t = find(kind, d)
    if slug:
        if slug not in t["films"]:
            raise KeyError(f"{slug!r} is not one of the films of \"{t['name']}\" ({', '.join(t['films'])})")
        t["films"] = [f for f in t["films"] if f != slug]
        if t["films"]:
            d["templates"][k] = t
            save(d)
            return t
    del d["templates"][k]
    save(d)
    return None


def _profile(t, pilot):
    """The profile the template's films are made in: what it says, the pilot's film.json's, else the project's default."""
    import profiles
    spec = os.path.join(pilot, "film.json")
    name = t.get("profile") or ""
    if not name and os.path.isfile(spec):
        try:
            with open(spec) as f:
                name = str((json.load(f) or {}).get("profile") or "")
        except (OSError, ValueError, AttributeError):
            name = ""
    where = "the template's" if t.get("profile") else "its film's" if name else "the project's default"
    name = name or profiles.default()
    try:
        return name, where, (profiles.get(name) if name and name != "none" else None)
    except KeyError:
        return name, where, None


def _sound(d):
    """A film's sound files, by folder: ["assets/el/: bed-A1.wav, plan-A1.json", "assets/sfx/ (8 sounds)"]."""
    by = {}
    for f in _walk(d):
        if f.lower().endswith(AUDIO):
            by.setdefault(os.path.dirname(f), []).append(os.path.basename(f))
    out = []
    for folder, names in sorted(by.items()):
        plans = sorted(x for x in os.listdir(os.path.join(d, folder) if folder else d) if x.lower().endswith(".json") and x.lower() not in NEVER)
        where = (folder + "/") if folder else "./"
        if len(names) > 3:
            out.append(f"{where} ({len(names)} sounds)" + (f", {', '.join(plans)}" if plans else ""))
        else:
            out.append(f"{where}: {', '.join(names + plans)}")
    return out


PATHLIKE = re.compile(r"(?<![\w@/.-])((?:[\w.-]+/)*[\w.-]+\.(?:md|py|sh|js|mjs|ts|json|txt|wav|mp3|m4a)|[\w.-]+/[\w./-]*[\w-])(?![\w/-])")


def outside_files(dirs):
    """Files outside the films that their notes name (a series' notes, the scripts that cut the music): each once,
    relative to the project."""
    root = os.path.realpath(paths.ROOT)
    found = []
    for d in dirs:
        text = "\n".join(_read(os.path.join(d, f)) for f in os.listdir(d) if f.lower().endswith(".md"))
        bases = [os.path.dirname(d), paths.ROOT]
        for tok in sorted(set(PATHLIKE.findall(text))):
            tok = tok.rstrip(".")
            if tok.startswith(("http", "www.")) or os.path.exists(os.path.join(d, tok)):
                continue
            for b in bases:
                p = os.path.realpath(os.path.join(b, tok))
                if (p.startswith(root + os.sep)) and os.path.exists(p):
                    r = paths.rel(p) + ("/" if os.path.isdir(p) else "")
                    if r not in found and not any(r.startswith(paths.rel(x) + "/") for x in dirs):
                        found.append(r)
                    break
    return found


def _music_folder():
    try:
        n = len([f for f in os.listdir(paths.MUSIC) if f.lower().endswith(AUDIO)])
    except OSError:
        return ""
    return f"{paths.rel(paths.MUSIC)}/ ({n} track{'s' if n != 1 else ''})" if n else ""


def _length(d):
    """A film's length and number of frames, from its page and storyboard: "43s, 9 frames"."""
    import film
    html = _read(os.path.join(d, "index.html"))
    root = re.search(r'data-composition-id="main"[^>]*data-duration="([\d.]+)"', html)
    comps = film.hf_compositions(html)
    bits = []
    if root:
        bits.append(f"{float(root.group(1)):g}s")
    if comps:
        bits.append(f"{len(comps)} frames")
    return ", ".join(bits)


def show(kind):
    """A short brief for an agent about to make a film of this kind."""
    k, t = find(kind)
    dirs, missing = [], []
    for s in t["films"]:
        try:
            dirs.append(film_dir(s))
        except KeyError:
            missing.append(s)
    cli, name = paths.CLI, t.get("name") or k
    L = [f"# Template: {name}"]
    if t.get("note"):
        L.append(t["note"])
    if not dirs:
        L.append(f"Its films are gone ({', '.join(missing)}). Add one: {cli} template add <film> --as \"{name}\"")
        return "\n".join(L)
    pilot = dirs[0]
    L += [f"How the project makes a {name}: {len(dirs)} film{'s' if len(dirs) != 1 else ''}, the pilot first. Make a new one in the same",
          "grammar (structure, design, pacing, sound) with its own content: never their words, people or screens.",
          f"Start one: {cli} film new <slug> --template \"{name}\"  (a BRIEF.md to fill in, and the shared files below)", ""]
    for i, (s, d) in enumerate(zip([x for x in t["films"] if x not in missing], dirs)):
        L.append(f"{s}{'  (the pilot: read it first)' if i == 0 else ''}  {paths.rel(d)}/  {_length(d)}".rstrip())
        b, sb = _named(d, ["BRIEF.md"]), _named(d, ["STORYBOARD.md"])
        if b:
            L.append(f"  brief        {b}")
        if sb:
            frames = len(re.findall(r"(?m)^## Frame ", _read(os.path.join(d, sb))))
            L.append(f"  storyboard   {sb}" + (f" ({frames} frames)" if frames else ""))
        if os.path.isfile(os.path.join(d, "film.json")):
            L.append("  plan         film.json")
        sp = specs(d)
        if sp:
            L.append(f"  design spec  {', '.join(sp)}")
        comps = [f for f in _walk(d) if f.startswith("compositions/") and f.endswith(".html")]
        if comps:
            L.append(f"  frames       compositions/ ({len(comps)} files): how each frame is built")
        for line in _sound(d)[:4]:
            L.append(f"  sound        {line}")
    if missing:
        L.append(f"(gone from the project: {', '.join(missing)})")
    shape = brief_shape(t, dirs)
    L.append("")
    if shape["same"]:
        L.append("The brief, the same in every film:")
        L += [f"  {k}: {v}" for k, v in shape["same"].items() if v]
    if shape["varies"]:
        L.append("The brief, each film's own: " + ", ".join(shape["varies"]))
    sh = shared(t, dirs)
    if sh:
        L.append(f"Shared files (film new copies them from {t['films'][0]}): " + ", ".join(_grouped(list(sh), pilot)))
    out = outside_files(dirs)
    if out:
        L.append("Named in their notes, outside the films: " + ", ".join(out[:12]))
    mf = _music_folder()
    if mf or any(_sound(d) for d in dirs):
        L.append("Music: cut a bed for the new film the way the pilot's was cut (its storyboard's music map, and the plan or"
                 " script beside its bed)" + (f", from the project's source tracks in {mf}" if mf else "") + ".")
    if paths.APP_CODE:
        L.append(f"The product's UI and copy come from its code ({', '.join(paths.APP_CODE)}), word for word.")
    pname, where, p = _profile(t, pilot)
    if p:
        L += ["", f"Profile: {pname} ({where}): `{cli} profile show {pname}`. Where it and the films' design spec differ, the films win."]
        if p["rules"]:
            L.append("Rules learned in it:")
            L += [f"  - {r['text']}" for r in p["rules"][:12]]
    elif pname == "none":
        L += ["", "Profile: none (the films are their own look)."]
    L += ["", "Then the usual loop: storyboard, build frame by frame, check, render a draft, look at it beside the pilot."]
    return "\n".join(L)


def listing():
    d = load()
    if not d["templates"]:
        return f"No templates yet. An approved film becomes one: {paths.CLI} template add <film> --as \"<kind of film>\""
    out = []
    for k, t in sorted(d["templates"].items()):
        out.append(f"{t.get('name') or k}: {', '.join(t['films'])}" + (f"  ({t['note']})" if t.get("note") else ""))
    out.append(f"\nRead one before making a film of its kind: {paths.CLI} template show \"<kind>\"")
    return "\n".join(out)


# ---------- a new film of a kind ----------
def new_film(slug, kind, folder=None):
    """Start a HyperFrames film of a kind: its folder, a BRIEF.md to fill in, the template's shared files, a page with
    the pilot's stage and no frames. Never the pilot's content."""
    import film
    k, t = find(kind)
    if not re.match(r"^[a-z0-9][a-z0-9-]{0,63}$", str(slug or "")):
        raise ValueError(f"{slug!r} can't be a film's name: lowercase letters, digits and dashes, e.g. acme-search")
    if slug in film.slugs():
        raise FileExistsError(f"there is already a film called {slug}")
    dirs = [film_dir(s) for s in t["films"]]
    pilot = dirs[0]
    if folder not in (None, ""):
        if paths.clean_folder(folder) not in paths.FOLDER_NAMES:
            raise ValueError(f"no folder called {folder!r} ({', '.join(sorted(paths.FOLDER_NAMES)) or 'the project has none'})")
        folder = paths.clean_folder(folder)
    else:
        folder = paths.here_folder() or paths.folder_of(pilot)
    base = paths.folder_path(folder) if folder else paths.VIDEOS
    d = os.path.join(base, slug)
    if os.path.exists(d):
        raise FileExistsError(f"{paths.rel(d)}/ is already there")
    copied = []
    os.makedirs(d)
    for f in shared(t, dirs):
        dst = os.path.join(d, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(pilot, f), dst)
        copied.append(f)
    with open(os.path.join(d, "BRIEF.md"), "w", encoding="utf-8") as f:
        f.write(new_brief(t, slug, dirs))
    pkg = os.path.join(pilot, "package.json")
    if os.path.isfile(pkg):
        try:
            with open(pkg) as f:
                pj = json.load(f)
            if isinstance(pj, dict):
                pj["name"] = slug
                with open(os.path.join(d, "package.json"), "w") as f:
                    json.dump(pj, f, indent=2)
                    f.write("\n")
        except (OSError, ValueError):
            pass
    if os.path.isfile(os.path.join(pilot, "meta.json")):
        with open(os.path.join(d, "meta.json"), "w") as f:
            json.dump({"id": slug, "name": slug, "createdAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}, f, indent=2)
            f.write("\n")
    page = skeleton(_read(os.path.join(pilot, "index.html")),
                    f"{slug}: a {t.get('name') or k}. Its frames go here, built as {t['films'][0]}'s are (BRIEF.md, then STORYBOARD.md)")
    if page:
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
    return {"slug": slug, "dir": paths.rel(d), "folder": folder, "template": t.get("name") or k, "pilot": t["films"][0],
            "copied": copied, "grouped": _grouped(copied, pilot), "page": bool(page)}


def main():
    import argparse
    ap = argparse.ArgumentParser(prog="spliced template", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list", help="the project's templates")
    s = sub.add_parser("add", help="make a film a template's film (the first one is the pilot)")
    s.add_argument("film"); s.add_argument("--as", dest="kind", required=True, help="the kind of film, e.g. \"feature video\"")
    s.add_argument("--note", default="", help="one line about the kind")
    s.add_argument("--shared", nargs="+", default=[], help="files or folders in the pilot that every film of the kind starts with")
    s.add_argument("--first", action="store_true", help="make this film the pilot")
    s = sub.add_parser("show", help="a short brief for making a film of this kind"); s.add_argument("kind")
    s = sub.add_parser("remove", help="forget a template, or one of its films"); s.add_argument("kind"); s.add_argument("film", nargs="?")
    a = ap.parse_args()
    try:
        if a.cmd in (None, "list"):
            print(listing())
        elif a.cmd == "add":
            k, t = add(a.film, a.kind, a.note, a.shared, a.first)
            print(f"\"{t['name']}\": {', '.join(t['films'])} (the pilot: {t['films'][0]}).")
            print(f"Read it: {paths.CLI} template show \"{t['name']}\"   Start a film of it: {paths.CLI} film new <slug> --template \"{t['name']}\"")
        elif a.cmd == "show":
            print(show(a.kind))
        elif a.cmd == "remove":
            t = remove(a.kind, a.film)
            print(f"\"{t['name']}\" now comes from {', '.join(t['films'])}." if t else f"Forgot the template {a.kind!r}; its films are untouched.")
    except (KeyError, ValueError, FileExistsError) as e:
        sys.exit(str(e.args[0] if isinstance(e, KeyError) and e.args else e).strip("'\""))


if __name__ == "__main__":
    main()
