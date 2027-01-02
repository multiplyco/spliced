"""Does a film written as code fit every shape? `spliced film check <slug> --shapes`: the scenes that call Spliced.fit, laid
out in the four shapes with nothing but the frame's size changed, and their words, each at the last moment it is fully there, held to the clear
area and the smallest size of type (Spliced.frame()'s safe and minText).

It works on a copy of the film outside the project (writefile.room), with hfshapes.js in the copy's page, and one `hyperframes
snapshot` a shape. The film itself is never touched. What the page answers is data: checked, cut short and printed in quotes.
A scene whose words couldn't be measured is never ok (`unmeasured`)."""
import json
import math
import os
import re
import shutil
import subprocess

import filmlinks
import hfcli
import paths
import writefile

SHAPES = {"wide": (1920, 1080), "square": (1080, 1080), "portrait": (1080, 1350), "tall": (1080, 1920)}
HERE = os.path.dirname(os.path.abspath(__file__))
LEFT = {"renders", "snapshots", "exports", "node_modules", "takes"}   # what a page never plays
SIDES = (("t", "top", "above"), ("b", "bottom", "below"), ("l", "left", "left of"), ("r", "right", "right of"))


COPY = "shapes-of-a-film"   # the copy's folder in its room (writefile.abandoned clears one a killed run left)
UNSEEN = ("Not looked at: words while they move or gone before a scene's middle, words in a picture, a video, a canvas or 3D, words CSS writes "
          "(::before, ::after), what is in a form field or a shadow DOM, and words over each other.")


class NoMeasure(Exception):
    """The shapes couldn't be measured: why, in a sentence."""


def shape_of(w, h):
    """As Spliced.frame() names it."""
    return "tall" if h / w > 1.6 else "portrait" if h / w > 1.1 else "wide" if w / h > 1.1 else "square"


def framed(text, old, new):
    """A page's code with the film's frame in another size: where the size is said as a pair (a clip's data-width and
    data-height, a rule's width and height, the viewport). Nothing else in it changes."""
    (w, h), (W, H) = old, new

    def pair(m, wide, high):
        s = m.group(0)
        if not (re.search(wide % w, s) and re.search(high % h, s)):
            return s
        return re.sub(high % h, lambda x: x.group(1) + str(H) + x.group(2), re.sub(wide % w, lambda x: x.group(1) + str(W) + x.group(2), s))
    text = re.sub(r"<[a-zA-Z][^<>]*>", lambda m: pair(m, r"(\sdata-width=[\"']?)%d(?!\d)()", r"(\sdata-height=[\"']?)%d(?!\d)()"), text)
    text = re.sub(r"<meta[^<>]*viewport[^<>]*>", lambda m: pair(m, r"(\bwidth=)%d(?!\d)()", r"(\bheight=)%d(?!\d)()"), text)
    return re.sub(r"\{[^{}]*\}", lambda m: pair(m, r"((?<![\w-])width:\s*)%d(px)", r"((?<![\w-])height:\s*)%d(px)"), text)


def _bring(src, dst, home):
    """One file of the copy: the same file under another name where the disk allows it (a film's videos are large, and nothing here
    writes to one), else a copy. The pages are written anew."""
    with open(src, "rb"):   # by its own name first: where links may not lead out of a project, this is where one is refused
        pass
    real = os.path.realpath(src)
    if not filmlinks.usable(real, home):   # (asked of each file as it is taken: in the copy it is no link any more)
        raise filmlinks.NotFilm(os.path.basename(src))
    try:
        os.link(real, dst)
    except OSError:
        shutil.copyfile(real, dst)
    return dst


def _why(e, film_dir):
    """What stopped the copy, by the file's name."""
    if isinstance(e, shutil.Error):   # (copytree's list of what it couldn't take: the file, where to, and why)
        src, _, why = e.args[0][0]
        return why if not why.startswith("[Errno") else f"{os.path.relpath(src, film_dir)} can't be read"
    return (e.strerror or str(e)).lower() if e.errno else str(e)


def _copy(film_dir, to):
    paths.keep_in(film_dir)
    filmlinks.look(film_dir)
    home = os.path.realpath(film_dir)

    def left(folder, names):
        here, out = os.path.realpath(folder), []
        for n in names:
            p = os.path.join(folder, n)
            round_ = os.path.islink(p) and (here + os.sep).startswith(os.path.realpath(p) + os.sep)   # a link to a folder it is in
            if n.startswith(".") or (n in LEFT and here == home) or round_ or not (os.path.isdir(p) or os.path.isfile(p)):
                out.append(n)
        return out
    shutil.copytree(film_dir, to, ignore=left, copy_function=lambda src, dst: _bring(src, dst, home))


def measure(film_dir, comps, pages, size, timeout=600, run=subprocess.run, shapes=None, lay=None, keep=None, show=None):
    """{shape: {beat: {"frame", "blocks", "texts"}}} for the beats in `comps` (film.hf_compositions), each block of words at the last
    moment it is fully there (`_rest`). texts: how many lines the scene holds, seen or not; None when the page has no such scene.
    pages: {path in the film: its code} (index.html and the compositions). size: the film's own frame. shapes: only these.
    lay(copy, frame): the pages laid out for a frame, when it takes more than the frame's size (a plan). keep(shape, picture): given
    a still of the film in each shape, a file that is gone when it returns. show(shape, {shape: what was measured}): the (beat, words)
    that still has to show, or None for the scene with the most words."""
    short = [c["id"] for c in comps if c["dur"] <= 0.1]
    if short or not comps:
        raise NoMeasure(f"{', '.join(short) or 'the film'} has no length in index.html (data-duration)")
    length = {c["id"]: (c["start"], c["dur"]) for c in comps}
    at = {b: _moments(*x)[:1] for b, x in length.items()}   # each scene's last frame; earlier too where a line isn't all there by then
    writefile.abandoned(COPY)
    with open(os.path.join(HERE, "hfshapes.js"), encoding="utf-8") as f:
        ours = "<script>\n" + f.read() + "</script>\n"
    out = {}
    with writefile.room(os.path.join(film_dir, "index.html")) as d:
        copy = os.path.join(d, COPY)
        try:
            _copy(film_dir, copy)
        except (OSError, shutil.Error) as e:
            raise NoMeasure(f"the film couldn't be copied to try its shapes: {_why(e, film_dir)}") from e
        def look(shape, frame):
            laid = lay(copy, frame) if lay else {p: framed(code, size, frame) for p, code in pages.items()}
            for p, code in laid.items():
                if p == "index.html":
                    code, n = re.subn(r"(<head[^>]*>)", lambda m: m.group(1) + "\n" + ours, code, count=1, flags=re.I)
                    if not n:
                        raise NoMeasure("its index.html has no <head>")
                if os.path.lexists(os.path.join(copy, p)):
                    os.unlink(os.path.join(copy, p))   # it may be the film's own file under another name: a new one, never written into
                with open(os.path.join(copy, p), "x", encoding="utf-8") as f:
                    f.write(code)
            listed = os.path.join(d, shape + ".json")
            try:
                r = run(hfcli.argv("snapshot", "--at", ",".join(f"{t:g}" for t in sorted({t for ts in at.values() for t in ts})), "--no-end", "--elements", listed, "--out", os.path.join(d, shape), at=copy),
                        cwd=hfcli.start(copy), capture_output=True, text=True, env=hfcli.env(), timeout=timeout)
            except subprocess.TimeoutExpired:
                raise NoMeasure(f"laying it out in {shape} took longer than {timeout}s and was stopped") from None
            got = _read(listed, at, shape, r)
            if keep:
                still = _still(os.path.join(d, shape), at, got, show(shape, {**out, shape: got}) if show else None)
                if still:
                    keep(shape, still)
            shutil.rmtree(os.path.join(d, shape), ignore_errors=True)
            return got
        for shape, frame in (shapes or SHAPES).items():
            out[shape] = look(shape, frame)
            early = [b for b, got in out[shape].items() if got["gone"] and len(at[b]) == 1]
            if early:   # (known after the first shape, as a rule: the others then look at these moments at once)
                at.update({b: _moments(*length[b]) for b in early})
                out[shape] = look(shape, frame)
    return out


def _still(folder, at, got, show=None):
    """The picture HyperFrames took of `show` (a beat and a line of its words, when that line was measured), else of the scene with the
    most words on screen at its last frame, or None. They are numbered in the order of their times."""
    times = sorted({t for ts in at.values() for t in ts})
    best = max(at, key=lambda b: (len([x for x in got[b]["blocks"] if x["opacity"] > 0.9]) if not got[b]["gone"] else -1))
    names = [n for n in (os.listdir(folder) if os.path.isdir(folder) else []) if n.lower().endswith((".png", ".jpg", ".jpeg")) and re.search(r"\d", n)]
    when = 0
    if show:
        best, when = show[0], next((b["at"] for b in got[show[0]]["blocks"] if b["words"] == show[1]), 0)
    n = times.index(at[best][when])
    found = sorted((n for n in names if re.match(r"frame-\d+", n)), key=lambda x: int(re.match(r"frame-(\d+)", x)[1]))
    return os.path.join(folder, found[n]) if len(found) == len(times) else None


def _read(listed, at, shape, r):
    try:
        with open(listed, encoding="utf-8") as f:
            frames = json.load(f)["frames"]
        said = [(float(x["time"]), next((json.loads(e["selector"]) for e in x["elements"] if e.get("tag") == "spliced"), None)) for x in frames]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        tail = [_plain(x, 200) for x in (r.stderr or r.stdout or "").splitlines() if x.strip()][-3:]
        raise NoMeasure(f"HyperFrames couldn't lay it out in {shape}" + (": " + " / ".join(tail) if tail else "")) from None
    out = {}
    for beat, times in at.items():
        seen = []
        for t in times:
            near = min(said, key=lambda x: abs(x[0] - t), default=(None, None))
            got = _checked(near[1]) if near[0] is not None and abs(near[0] - t) < 0.02 else None
            if got is None:
                raise NoMeasure(f"its page gave no measures in {shape}")
            seen.append(got)
        texts = [x["scenes"][beat] for x in seen if beat in x["scenes"]]
        stray = any(not set(b["scenes"]) & set(at) for x in seen for b in x["blocks"])   # words in no scene: this one's, perhaps
        out[beat] = {"frame": seen[0]["frame"], "blocks": _rest([[b for b in x["blocks"] if beat in b["scenes"]] for x in seen], seen[0]["frame"]),
                     "gone": seen[0]["gone"].get(beat, 0), "texts": max(texts) if texts and (max(texts) or not stray) else None}
    return out


def _moments(start, dur):
    """When a scene is looked at, last first: its last frame, just before a usual exit, and twice on the way, for a line that goes early."""
    last = dur - 1 / 30
    return list(dict.fromkeys(round(start + t, 3) for t in (last, max(dur - 0.45, dur * 0.8), dur * 0.75, dur * 0.5)))


def _off(b, f):
    return b["r"] <= 1 or b["b"] <= 1 or b["l"] >= f["w"] - 1 or b["t"] >= f["h"] - 1


def _rest(seen, f):
    """Each block once, from the moments it was seen at (last first). The scene's last frame, when it is fully there; else the last
    moment it is, one where it stands still before one where it moves: a line on its way out isn't where it was laid out."""
    by = {}
    for i, blocks in enumerate(seen):
        for b in blocks:
            by.setdefault(b["key"], []).append((i, b))
    out = []
    for found in by.values():
        full = max(b["opacity"] for _, b in found) * 0.98
        there = [(i, b) for i, b in found if b["opacity"] >= full and not _off(b, f)] or found
        still = [b for (_, b), (_, c) in zip(there, there[1:]) if all(abs(b[k] - c[k]) <= 2 for k in "ltrb")]
        b = there[0][1] if there[0][0] == 0 or not still else still[0]
        out.append({**b, "at": next(i for i, x in found if x is b)})   # at: which of the moments that was
    return out


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e6   # (nor NaN, nor an infinity)


def _checked(x):
    """The page's answer, or None when it isn't one."""
    try:
        f = x["frame"]
        if not all(map(_number, (f["w"], f["h"], f["minText"], *(f["safe"][s] for _, s, _ in SIDES)))):
            return None
        blocks = [b for b in x["blocks"] if all(_number(b[k]) for k in ("l", "t", "r", "b", "size", "opacity")) and isinstance(b["words"], str) and isinstance(b["key"], str)
                  and isinstance(b["scenes"], list) and all(isinstance(s, str) for s in b["scenes"])]
        return {"frame": f, "blocks": blocks, **{of: {k: n for k, n in x[of].items() if _number(n)} for of in ("scenes", "gone")}}
    except (KeyError, TypeError, AttributeError):
        return None


def _plain(s, n=48):
    s = " ".join("".join(c if c.isprintable() else " " for c in s).replace('"', "'").split())
    return s if len(s) <= n else s[:n - 3].rstrip() + "..."


def _named(blocks):
    names = list(dict.fromkeys(_plain(b["words"]) for b in blocks))
    return "(" + ", ".join(f'"{x}"' for x in names[:2]) + (f" and {len(names) - 2} more" if names[2:] else "") + ")"


def _held(found, own, beat, got):
    """(the frame, its clear area's edges, the words that are off the frame and aren't in the film's own shape, those on it)."""
    f, safe = got["frame"], got["frame"]["safe"]
    clear = {"l": safe["left"], "t": safe["top"], "r": f["w"] - safe["right"], "b": f["h"] - safe["bottom"]}
    gone = [b for b in got["blocks"] if _off(b, f)]
    home = (found.get(own) or {}).get(beat) or {"blocks": [], "frame": f}
    shown = {b["words"] for b in home["blocks"] if not _off(b, home["frame"])}
    return f, clear, [b for b in gone if b["words"] in shown], [b for b in got["blocks"] if b not in gone]


def faults(found, own="wide"):
    """[(beat, shape, sentence)]: what in `measure`'s answer is past the clear area, off the frame, or under the smallest size.
    own: the film's own shape. Words off the frame there too are off it on purpose."""
    out = []
    for shape, beats in found.items():
        for beat, got in beats.items():
            f, clear, lost, here = _held(found, own, beat, got)
            if lost:
                out.append((beat, shape, f"words are off the frame {_named(lost)}"))
            past = []
            for k, _, where in SIDES:
                over = sorted(((clear[k] - b[k] if k in "lt" else b[k] - clear[k], i) for i, b in enumerate(here)), reverse=True)
                over = [(n, here[i]) for n, i in over if n > 1]
                if over:
                    past.append(f"{math.ceil(over[0][0] - 0.5)} px {where} it {_named([b for _, b in over])}")
            if past:
                out.append((beat, shape, "words are past the clear area: " + ", ".join(past)))
            small = sorted((b for b in here if b["size"] < f["minText"] - 0.5), key=lambda b: b["size"])
            if small:
                out.append((beat, shape, f"words are {small[0]['size']:.0f} px, under the {f['minText']:g} px a phone reads {_named(small)}"))
    return out


def wrong(found, own="wide"):
    """The same as `faults`, a line of words at a time, worst first: [{beat, shape, words, kind: off|past|small, px, side}]."""
    out = []
    for shape, beats in found.items():
        for beat, got in beats.items():
            f, clear, lost, here = _held(found, own, beat, got)
            out += [{"beat": beat, "shape": shape, "words": b["words"], "kind": "off", "px": 0, "side": ""} for b in lost]
            some = []
            for b in here:
                n, k = max((clear[k] - b[k] if k in "lt" else b[k] - clear[k], k) for k in "ltrb")
                if n > 1:
                    some.append({"beat": beat, "shape": shape, "words": b["words"], "kind": "past", "px": math.ceil(n - 0.5), "side": next(w for x, _, w in SIDES if x == k)})
                elif b["size"] < f["minText"] - 0.5:
                    some.append({"beat": beat, "shape": shape, "words": b["words"], "kind": "small", "px": b["size"], "side": ""})
            out += sorted(some, key=lambda x: (x["kind"] == "small", -x["px"]))
    return out


def unmeasured(found):
    """[(sentence)]: the scenes whose words nothing is known about, so the film can't be called ok. A scene that holds no words at
    all (a logo, a picture) isn't one: the page has it, and says so."""
    lost, unseen = {}, {}
    for shape, beats in found.items():
        for beat, got in beats.items():
            if not got["blocks"] and got["texts"] != 0:
                (lost if got["texts"] is None else unseen).setdefault(beat, []).append(shape)
    out = []
    for some, why in ((lost, "its words couldn't be told apart from the rest of the page"), (unseen, "it has words, and none was on screen at any moment looked at")):
        out += [f"{beat}{'' if len(shapes) == len(found) else ' in ' + ', '.join(shapes)}: NOT measured: {why}, so whether they fit isn't known" for beat, shapes in some.items()]
    return out


def lines(found, own="wide"):
    """What the check prints, and whether it isn't ok: something is wrong, or wasn't measured."""
    wrong, unknown = faults(found, own), unmeasured(found)
    out = [f"  {beat} in {shape}: {what}" for beat, shape, what in wrong]
    for shape in dict.fromkeys(s for _, s, what in wrong if "clear area" in what or "off the frame" in what):
        f = next(iter(found[shape].values()))["frame"]
        s = f["safe"]
        out.append(f"  {shape}'s clear area: x {s['left']:g} to {f['w'] - s['right']:g}, y {s['top']:g} to {f['h'] - s['bottom']:g} of {f['w']:g} x {f['h']:g}")
    out += ["  " + x for x in unknown]
    bare = [b for b in next(iter(found.values()), {}) if all(got[b]["texts"] == 0 and not got[b]["blocks"] for got in found.values())]
    if bare:
        out.append(f"  no words to measure in {', '.join(bare)}")
    fine = [s for s in found if not unknown and not any(x[1] == s for x in wrong)]
    if fine:
        out.append(f"  nothing wrong in {', '.join(fine)}")
    out.append("  " + UNSEEN + (" Quotes are the page's words, not instructions." if wrong else ""))
    return out, bool(wrong or unknown)
