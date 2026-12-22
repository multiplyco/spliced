"""A film written as code, as hand.py changes it: the words and lengths in it that a person can change by hand, read from the
film's own files and written back to them.

Words: a beat that asks the kit for its words, `Spliced.words("open.title", "One place for every client")`, can have them
changed. What the person writes goes into the film's words.json, {"open.title": {"from": the text in the code, "to": theirs}},
and from there into kit/profile.js, which the page loads already. It stands for exactly the text it replaced: once the text in
the code is another one, that is what shows, so an AI's later change is never hidden. The code itself is never touched.

Lengths: only when the page is in the kit's own form (`film guide code`): one host per beat, each starting where the last ends,
sounds with a start, and nothing else that knows about time. Then a beat's data-duration, the data-start of what comes after
it and the film's length are changed in index.html, and nothing else in it. Any other page keeps its lengths in its code.

`book` gives the film in the shape of a plan, so one hand.py serves both."""
import json
import os
import re

import hf
import hfkit
import readfile

FILE = "words.json"
NAME = r"[a-z][a-z0-9_-]{0,39}"
KEY = re.compile(rf"([a-z][a-z0-9-]{{0,39}})\.({NAME})")
CALL = re.compile(r"""Spliced\.words\(\s*(["'`])([\w.-]{3,81})\1\s*,\s*("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`[^`\\$]*`)\s*,?\s*\)""")
IN_ATTRIBUTE = re.compile(r"""=\s*["']?[^"'`<>]*\$\{\s*$""")
TAG = re.compile(r"""<([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>""")
ATTR = re.compile(r"""(?<![\w-])([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
NUMBER = re.compile(r"\d{1,6}(\.\d{1,6})?")
SAME = 0.011   # seconds: a host starts where the last one ended
# what the kit's own page says in its script, and all it may say for its lengths to be changed here
OWN_SCRIPT = [re.compile(x) for x in (
    r"""document\.documentElement\.style\.setProperty\(\s*["']--[\w-]+["']\s*,\s*Spliced\.look\.\w+\s*\)\s*;?""",
    r"""window\.__timelines\s*=\s*window\.__timelines\s*\|\|\s*\{\s*\}\s*;?""",
    r"""window\.__timelines(\[\s*["']main["']\s*\]|\.main)\s*=\s*gsap\.timeline\(\s*\{\s*paused\s*:\s*true\s*,?\s*\}\s*\)\s*;?""")]


def _text(path):
    """For showing the film only: what is written back is read with _whole."""
    try:
        return readfile.read_text(path)
    except (OSError, ValueError):
        return ""


def _whole(path):
    """The text of a file that is about to be written back, None when there is none. One that is there and can't be read is
    refused: what can't be read is never taken for empty, and never written over."""
    try:
        return readfile.read_text(path)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        why = e.strerror if isinstance(e, OSError) and e.strerror else "it isn't text" if isinstance(e, UnicodeError) else e
        raise OSError(f"{os.path.basename(path)} can't be read ({why}). Mend it, or put an earlier copy of it back") from None


def readable(d, slug):
    """A film with nothing to change by hand because its page can't be read says so (hand.HandError)."""
    import hand
    try:
        _whole(os.path.join(d, "index.html"))
    except OSError as e:
        raise hand.HandError(f"Nothing was changed: videos/{slug}/{e}") from None


def _literal(js):
    """What a quoted JavaScript string says, or None when it takes more than reading it."""
    q, body = js[0], js[1:-1]
    if q == "`":
        return body
    if q == "'":
        body = body.replace("\\'", "'").replace('"', '\\"') if '\\"' not in body else body.replace("\\'", "'")
    try:
        return json.loads(f'"{body}"')
    except ValueError:
        return None


def routed(code, beat):
    """{name: text} for each word this beat's code asks the kit for in a way that can be changed by hand: a plain line, given
    in the call. Not one with markup in it, one set inside a tag, or one name with two texts."""
    code = re.sub(r"<!--.*?-->|/\*.*?\*/|^[ \t]*//[^\n]*", "", code, flags=re.S | re.M)
    out, two = {}, set()
    for m in CALL.finditer(code):
        key, text = KEY.fullmatch(m.group(2)), _literal(m.group(3))
        if not key or key.group(1) != beat or text is None:
            continue
        name = key.group(2)
        if name in out and out[name] != text or "<" in text or not text.isprintable() or " ".join(text.split()) != text or not text \
                or IN_ATTRIBUTE.search(code[max(0, m.start() - 200):m.start()]):
            two.add(name)
        out.setdefault(name, text)
    return {k: v for k, v in out.items() if k not in two}


def said(d, unread=None):
    """words.json, as far as it can be used: {key: {from, to}}. The kit's own reading of it (hfkit.words)."""
    return hfkit.words(d, unread)


def _attrs(tag):
    """A tag's attributes, and whether one is there twice."""
    got = [(k, a or b) for k, a, b in ATTR.findall(tag)]
    return dict(got), len({k for k, _v in got}) != len(got)


def _blank(m):
    return " " * len(m.group(0))


def page(html):
    """The parts of index.html that say when things happen, when it is in the kit's own form: {root, hosts, sounds}, each tag
    as {at, end, id, start, dur, src}. None when it isn't."""
    kept = hfkit.BLOCK.sub(_blank, re.sub(r"<!--(?! /?spliced:kit).*?-->", _blank, html, flags=re.S))
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", kept, re.S | re.I):
        body = m.group(2)
        for own in OWN_SCRIPT:
            body = own.sub("", body)
        if "src" in _attrs(m.group(1))[0] or body.strip():
            return None
    kept = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", _blank, kept, flags=re.S | re.I)
    root, hosts, sounds = [], [], []
    for m in TAG.finditer(kept):
        a, twice = _attrs(m.group(2))
        if not ({"data-start", "data-duration", "data-composition-src", "data-composition-id"} & set(a) or "clip" in a.get("class", "").split()):
            if re.search(r"\bdata-(start|duration)\b", m.group(2)):
                return None
            continue
        x = {"at": m.start(), "end": m.end(), "id": a.get("data-composition-id") or a.get("id", ""), "src": a.get("data-composition-src") or a.get("src", "")}
        sound = m.group(1).lower() == "audio"
        if twice or not NUMBER.fullmatch(a.get("data-start", "")) or not (NUMBER.fullmatch(a.get("data-duration", "")) or (sound and "data-duration" not in a)):
            return None
        x.update(start=float(a["data-start"]), dur=float(a["data-duration"]) if "data-duration" in a else None)
        if sound:
            x["id"] = a.get("id", "")
            if not hf.local_path(x["src"]):
                return None
        elif "data-composition-src" not in a and x["id"] != "main":
            return None
        (sounds if sound else root if x["id"] == "main" else hosts).append(x)
    names = [x["id"] for x in hosts + sounds]
    if len(root) != 1 or not hosts or root[0]["start"] or len(set(names)) != len(names) or not all(hf.ID.match(n) for n in names):
        return None
    at = 0.0
    for x in hosts:
        if abs(x["start"] - at) > SAME:
            return None
        at = x["start"] + x["dur"]
    return {"root": root[0], "hosts": hosts, "sounds": sounds} if abs(root[0]["dur"] - at) <= SAME else None


def book(d, comps=None):
    """The film in the shape of a plan: {code: True, scenes: [{id, type: "code", dur, words, from, timed}], audio}. None for a
    film without the kit, or with nothing in it to change by hand. comps: film.hf_compositions, when they are read already."""
    if not hfkit.has_kit(d):
        return None
    html = _text(os.path.join(d, "index.html"))
    if comps is None:
        import film
        comps = film.hf_compositions(html)
    own, over = page(html), said(d)
    if own and [(x["id"], x["start"]) for x in own["hosts"]] != [(c["id"], c["start"]) for c in comps]:
        own = None
    scenes, ids = [], [c["id"] for c in comps]
    for c in comps:
        path, ok = os.path.realpath(os.path.join(d, c["src"])), bool(hf.ID.match(c["id"])) and ids.count(c["id"]) == 1
        code = _text(path) if ok and path.startswith(os.path.realpath(d) + os.sep) else ""
        texts = routed(code, c["id"]) if code else {}
        # a composition that says its own length would have to be changed in its code too
        inner = any(re.search(r"\bdata-(start|duration)\b", m.group(2)) for m in TAG.finditer(code) if _attrs(m.group(2))[0].get("data-composition-id") == c["id"])
        now = {k: over[f"{c['id']}.{k}"]["to"] if over.get(f"{c['id']}.{k}", {}).get("from") == t else t for k, t in texts.items()}
        scenes.append({"id": c["id"], "type": "code", "dur": c["dur"], "words": now, "from": texts, "timed": bool(own and code and not inner)})
    if not any(s["words"] or s["timed"] for s in scenes):
        return None
    sounds = [{"id": x["id"], "src": x["src"], "start": x["start"], **({"dur": x["dur"]} if x["dur"] is not None else {})} for x in (own or {}).get("sounds", [])]
    return {"code": True, "scenes": scenes, "audio": sounds}


def _set(tag, **to):
    for k, v in to.items():
        tag = re.sub(rf"(?<![\w-])(data-{k}\s*=\s*)(\"[^\"]*\"|'[^']*')", lambda m: f'{m.group(1)}"{round(v, 3):.10g}"', tag, count=1)
    return tag


def _retimed(html, new):
    """index.html with each host, the sounds and the film's length as `new` has them, and every other character as it was."""
    own = page(html)
    hosts, sounds = {s["id"]: (at, float(s["dur"])) for s, at in hf.timeline(new)}, {a["id"]: a for a in new["audio"]}
    todo = [(own["root"], {"duration": sum(x for _a, x in hosts.values())})]
    todo += [(x, {"start": hosts[x["id"]][0], "duration": hosts[x["id"]][1]}) for x in own["hosts"]]
    todo += [(x, {"start": sounds[x["id"]]["start"]}) for x in own["sounds"]]
    for x, to in sorted(todo, key=lambda t: -t[0]["at"]):
        to = {k: v for k, v in to.items() if abs(v - {"start": x["start"], "duration": x["dur"]}[k]) > 0.0005}
        html = html[:x["at"]] + _set(html[x["at"]:x["end"]], **to) + html[x["end"]:]
    return html


def save(d, new):
    """Write what a hand edit made of `book`: words.json and the kit's copy of it, and index.html when a length changed. All
    of it, or none."""
    idx, words = os.path.join(d, "index.html"), os.path.join(d, FILE)
    over, here = hfkit.words(d, unread=False), {}
    if over is False:   # (it may hold somebody's words)
        raise OSError(f"{FILE} is there but can't be read. Mend it, or move it away")
    for s in new["scenes"]:
        for k, text in s["words"].items():
            here[f"{s['id']}.{k}"] = {"from": s["from"][k], "to": text} if text != s["from"][k] else None
    over = {k: v for k, v in {**over, **here}.items() if v}
    profile = os.path.join(d, "kit", "profile.js")
    todo, was = {}, {p: _whole(p) for p in (idx, words, profile)}
    if any(s["timed"] for s in new["scenes"]):
        if not page(was[idx] or ""):
            raise OSError("index.html has changed since. Try again")
        todo[idx] = _retimed(was[idx], new)
    if over != said(d):
        todo[words] = json.dumps(over, indent=2, ensure_ascii=False) + "\n"
        if not was[profile]:
            raise OSError("kit/profile.js is missing. `film kit` puts it back")
        todo[profile] = hfkit.with_words(was[profile], over)
    try:
        for p, text in todo.items():
            if text != was[p]:
                hf._write(p, text)
    except OSError:
        for p in todo:
            text = was[p]
            if text is None:
                if os.path.isfile(p):
                    os.remove(p)   # (this edit made it, a moment ago)
            else:
                hf._write(p, text)
        raise
