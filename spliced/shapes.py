"""The same film in another shape, as a copy: wide, tall, square or portrait. The film it is made from is only read.

The copy is a film of its own, with its own files. It has the film's words, times, colours, sounds, borrowed scenes and what was
changed by hand (hand.json and the files with it). It starts with no renders, notes, locks or approvals: they were about the other
frame. A film made from a plan (film.json) is laid out again for the new shape by the compiler. In a film written as code the
layout is the code's, so the copy keeps its old shape until the person's AI has fitted it, and says so (`state`, `request`).

Where it came from is one field of its review.json, `made_from`: {film, title, format, to}. Everything else about it is worked out
from the pages as they are now, so nothing has to be ticked off when the AI is done."""
import json, os, re, secrets, shutil

import hf
import hfkit
import paths
import readfile
import writefile

SHAPES = {"wide": (16, 9), "tall": (9, 16), "square": (1, 1), "portrait": (4, 5)}
SKIP = {"node_modules", "renders", "exports", "snapshots", "out", "__pycache__"}   # what a film makes, never what it is made of
PIECE = 1 << 20
SIZE = re.compile(r"([1-9]\d{1,4})x([1-9]\d{1,4})")


class Changed(ValueError):
    pass


def name_of(w, h):
    """What a frame's shape is called: one of SHAPES, else its size."""
    return next((s for s, (a, b) in SHAPES.items() if abs(w * b - h * a) <= max(a, b)), f"{w}x{h}")


def size_of(shape, w, h):
    """The size of a film of w by h in another shape: its shorter side stays (1080 for a film in none of these shapes)."""
    a, b = SHAPES[shape]
    short = min(w, h) if name_of(w, h) in SHAPES else 1080
    even = lambda n: int(round(n / 2)) * 2
    return (even(short * a / b), even(short)) if a > b else (even(short), even(short * b / a))


def size_text(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(1, round(n / 1e6))} MB"


def _why_not(slug):
    """(the film, its folder), or why it has no other shape: a ValueError for the person."""
    import film
    p = film.production(slug)
    if not p:
        raise KeyError(f"no film called {slug}")
    if p["engine"] != "hyperframes":
        raise ValueError("Only a HyperFrames film can be copied in another shape" + (": this one is a cut, and its clips have a shape of their own" if p["engine"] == "cut" else ""))
    d = film.hf_dir(slug)
    if not p["beats"]:
        raise ValueError("This film has no scenes yet, so there is nothing to copy")
    if os.path.islink(d):
        raise ValueError("This film's folder is a link, and nothing is copied through one")
    if p.get("spec") and not hf.is_generated(os.path.join(d, "index.html")):
        raise ValueError("This film has a plan (film.json), but its page was written by hand, so Spliced can't lay it out in another shape")
    return p, d


def _files(d):
    """{path in the film: what tells that it changed} of everything the film is made of. A link, or anything but a plain file, is a
    ValueError: nothing is copied through one."""
    out = {}

    def stop(e):
        raise e
    for at, dirs, names in os.walk(d, onerror=stop):
        dirs[:] = sorted(n for n in dirs if n not in SKIP and not n.startswith("."))
        for n in dirs + names:
            p = os.path.join(at, n)
            if n not in dirs and (n.startswith(".") and n != hfkit.MANIFEST or p == os.path.join(d, "review.json")):
                continue
            r = os.path.relpath(p, d)
            if os.path.islink(p):
                raise ValueError(f"{r} in this film is a link, and nothing is copied through one. Put the file itself there, then try again")
            if n in dirs:
                continue
            st = os.stat(p, follow_symlinks=False)
            if not os.path.isfile(p):
                raise ValueError(f"{r} in this film isn't a plain file, so the film can't be copied")
            out[r] = (st.st_ino, st.st_size, st.st_mtime_ns)
    return out


def _spare(total):
    """The bytes a copy leaves free on a disk of this size: a twentieth of it, from 2 GB to 10 GB."""
    return int(min(max(total / 20, 2e9), 10e9))


def _room(base, size):
    disk = shutil.disk_usage(base)
    if size + _spare(disk.total) > disk.free:
        raise ValueError(f"The copy needs {size_text(size)}, and the project's disk has {size_text(disk.free)} left, of which Spliced keeps {size_text(_spare(disk.total))} free. "
                         "Make room on it, then try again")


def options(slug):
    """For the sheet: {own, title, shapes: [{id, width, height, own, title}], code, bytes, size, no}. `no`: why there is no room for it."""
    import film
    p, d = _why_not(slug)
    w, h = film.film_size(p)
    size = sum(x[1] for x in _files(d).values())
    try:
        no = _room(d, size) or ""
    except ValueError as e:
        no = str(e)
    return {"own": name_of(w, h), "title": p["title"], "code": not p.get("spec"), "bytes": size, "size": size_text(size), "no": no,
            "shapes": [{"id": s, **dict(zip(("width", "height"), (w, h) if s == name_of(w, h) else size_of(s, w, h))), "own": s == name_of(w, h), "title": _title(p["title"], s)} for s in SHAPES]}


def _title(title, shape):
    return f"{title[:120 - len(shape) - 2]}, {shape}"


def _copy(d, to):
    """The film's files into `to`, all as they were at one moment, or Changed."""
    before = _files(d)
    _room(os.path.dirname(to), sum(x[1] for x in before.values()))
    for r in before:
        dst = os.path.join(to, r)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            with readfile.opened(os.path.join(d, r)) as fd, open(fd, "rb", closefd=False) as a, paths.writing(dst, "wb") as b:
                shutil.copyfileobj(a, b, PIECE)
        except FileNotFoundError:
            raise Changed() from None
        os.utime(dst, ns=(before[r][2],) * 2)
    if _files(d) != before:
        raise Changed()


def another(slug, shape, title=None):
    """Copy a film into another shape. Returns the new film (film.production). KeyError or ValueError says why nothing was made."""
    import film
    if not isinstance(slug, str):
        raise ValueError("Say which film to copy, by its name")
    if not isinstance(shape, str) or shape not in SHAPES:
        raise ValueError(f"a shape is one of {', '.join(SHAPES)}")
    if title is not None and not isinstance(title, str):
        raise ValueError("A title is words: 1 to 120 characters")
    p, d = _why_not(slug)
    w, h = film.film_size(p)
    if name_of(w, h) == shape:
        raise ValueError(f"{p['title']} is {shape} already")
    title = " ".join((title or "").split()) or _title(p["title"], shape)
    if len(title) > 120 or not title.isprintable():
        raise ValueError("A title is 1 to 120 characters")
    size = "{}x{}".format(*size_of(shape, w, h))
    kept = paths.to_change(os.path.join(d, "review.json")) or {}   # (one that can't be read is refused: the borrowed scenes are in it)
    beats = kept.get("beats") if isinstance(kept.get("beats"), dict) else {}
    beats = {k: {f: b[f] for f in ("refs", "copy", "vo") if b.get(f)} for k, b in beats.items() if isinstance(b, dict)}
    review = {"title": title, "made_from": {"film": slug, "title": p["title"], "format": f"{w}x{h}", "to": size},
              **({"notes_mode": kept["notes_mode"]} if kept.get("notes_mode") in film.NOTE_MODES else {}), "beats": {k: b for k, b in beats.items() if b}}
    base = os.path.dirname(d)
    new = os.path.join(base, f".spliced-{secrets.token_hex(8)}.tmp")   # (in no list until it is whole: writefile.leftover)
    os.mkdir(new)
    try:
        for last in (False, True):
            try:
                _copy(d, new)
                break
            except Changed:
                if last:
                    raise ValueError(f"{p['title']} was being changed while it was copied, so nothing was made. Try again in a moment") from None
                shutil.rmtree(new)
                os.mkdir(new)
        film.write_json(os.path.join(new, "review.json"), review)
        if p.get("spec"):
            spec = hf.load(new)
            spec["format"] = size
            if spec.get("title"):
                spec["title"] = title
            hf.write_spec(new, spec)
            hf.compile_film(new, film.film_profile(spec, new))
        name = film.slugify(title, 48) or film.slugify(f"{slug}-{shape}", 48) or shape
        return film.production(_place(new, base, name))
    except hf.SpecError as e:
        raise ValueError(f"The copy couldn't be laid out, so nothing was made: {e}") from None
    except OSError as e:
        if isinstance(e, ValueError):
            raise
        raise ValueError(writefile.full(base, project=True) or f"The film couldn't be copied, so nothing was made ({e.strerror or e})") from None
    finally:
        shutil.rmtree(new, ignore_errors=True)


def _place(new, base, name):
    """The finished copy under the first free name, never over anything that is there (a link counts, wherever it leads)."""
    import film
    base, videos, slug, n = os.path.normpath(base), os.path.normpath(film.VIDEOS_DIR), name, 2
    while True:
        to = os.path.normpath(os.path.join(base, slug))
        beside = os.path.normpath(os.path.join(videos, slug))   # (the same place, unless the film is in one of the project's folders)
        if not to.startswith(base + os.sep) or not beside.startswith(videos + os.sep):
            raise ValueError("That title can't name a film")
        if not os.path.lexists(to) and not os.path.lexists(beside) and not film.taken(slug):
            try:
                os.mkdir(to)   # (never onto what is there; the name is ours from here, so two copies at once get two)
            except FileExistsError:
                pass
            else:
                os.rename(new, to)   # (onto the empty folder, in one step)
                return slug
        slug, n = f"{name[:44]}-{n}", n + 1


# ---------- what a copy says about itself ----------
def _plain(s, most=120):
    return " ".join("".join(c if c.isprintable() else " " for c in s).split())[:most]


def _page_size(text):
    """The size a page says it has: its first element with both."""
    for tag in re.findall(r"<[a-z][^>]*\bdata-composition-id=[^>]*>", text, re.I):
        w, h = (re.search(rf"""\bdata-{k}=["']?(\d+)""", tag, re.I) for k in ("width", "height"))
        if w and h:
            return f"{w[1]}x{h[1]}"
    return ""


def state(d, slug, review, beats, html, spec):
    """made_from as the app and the AI read it, or None: {film, title, format, to, was, now, here, waits, scenes, ask}. waits: the film's page
    still has its old size. scenes: the ones whose own page has. The field may have been written by anything: what isn't as `another`
    writes it is no field."""
    import film
    m = review.get("made_from") if isinstance(review, dict) else None
    if not isinstance(m, dict) or not all(isinstance(m.get(k), str) for k in ("film", "title", "format", "to")):
        return None
    if not film.SLUG_RE.match(m["film"]) or not SIZE.fullmatch(m["format"]) or not SIZE.fullmatch(m["to"]) or not _plain(m["title"]):
        return None
    shape = lambda s: name_of(*map(int, s.split("x")))
    pages = [(b["id"], b["src"]) for b in beats if isinstance(b.get("src"), str) and "#" not in b["src"] and b["src"].endswith(".html")]
    old = [i for i, src in pages if os.path.realpath(os.path.join(d, src)).startswith(os.path.realpath(d) + os.sep)
           and _page_size(film._text(os.path.join(d, src))) not in ("", m["to"])]
    there = film.hf_dirs().get(m["film"])
    named = (film.load_json(os.path.join(there, "review.json")) or {}) if there else {}   # (its title as it is now: it may have been renamed since)
    title = named.get("title") if isinstance(named, dict) and isinstance(named.get("title"), str) else ""
    out = {"film": m["film"], "title": _plain(title) or _plain(m["title"]), "format": m["format"], "to": m["to"], "was": shape(m["format"]), "now": shape(m["to"]),
           "here": there is not None, "waits": not spec and _page_size(html) not in ("", m["to"]), "scenes": old}
    return {**out, "ask": request(slug, out) if out["waits"] or old else ""}


def request(slug, m):
    """What the person hands their AI to fit a copy that isn't laid out for its shape yet."""
    what = "It" if m["waits"] else f"Its scene{'s' if len(m['scenes']) > 1 else ''} {', '.join(f'`{x}`' for x in m['scenes'])}"
    size = " and ".join(f"{k}=\"{v}\"" for k, v in zip(("data-width", "data-height"), m["to"].split("x")))
    return "\n".join([
        f"Fit the film `{slug}` to {m['to']} ({m['now']}). It is a copy of `{m['film']}`, which is {m['format']} ({m['was']}).",
        f"{what} {'is' if m['waits'] or len(m['scenes']) == 1 else 'are'} written as code, and still laid out for {m['format']}.", "",
        f"- Start with `{paths.CLI} film context {slug}`.",
        f"- Give {'index.html and ' if m['waits'] else ''}each {'' if m['waits'] else 'such '}scene's page {size}" + (f", and STORYBOARD.md `format: {m['to']}`." if m["waits"] else "."),
        "- Lay each scene out for the new frame: move, stack and resize what is in it. Don't shrink the old picture into it.",
        "- Keep the words, the times, the colours and the sounds.",
        f"- Don't change `{m['film']}`.",
        "- Look at every scene when you are done, and tell me which ones to check."])


def lines(p):
    """The same for the AI, in `film status` and `film context`."""
    m = p.get("made_from")
    if not m:
        return []
    out = [f"A copy of {json.dumps(m['title'], ensure_ascii=False)} (`{m['film']}`, {m['format']}) in another shape, {m['to']}. They are two films: a change to one doesn't reach the other."]
    if m["waits"]:
        out.append(f"! NOT FITTED YET: its code is still laid out for {m['format']}. When the person asks for it, give index.html and each scene's page the size {m['to']} and lay every scene out again for it.")
    elif m["scenes"]:
        out.append(f"! NOT FITTED YET: {', '.join(f'`{x}`' for x in m['scenes'])} (written as code) still laid out for {m['format']}, not {m['to']}.")
    return out
