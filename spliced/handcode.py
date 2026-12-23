"""A film written as code, as hand.py changes it: the words and lengths in it that a person can change by hand, read from the
film's own files and written back to them.

Words: a beat that asks the kit for its words, `Spliced.words("open.title", "One place for every client")`, can have them
changed. What the person writes goes into the film's words.json, {"open.title": {"from": the text in the code, "to": theirs}},
and from there into kit/profile.js, which the page loads already. It stands for exactly the text it replaced: once the text in
the code is another one, that is what shows, so an AI's later change is never hidden. The code itself is never touched.

Lengths: only when the page is in the kit's own form (`film guide code`): one host per beat, each starting where the last ends,
sounds with a start, and nothing else that knows about time. Then a beat's data-duration, the data-start of what comes after
it and the film's length are changed in index.html, and nothing else in it. Any other page keeps its lengths in its code.

Colours and typefaces: the film's theme.json, over its profile's (handlook.py), as far as its code asks the kit for them.

`book` gives the film in the shape of a plan, so one hand.py serves both."""
import json
import os
import re
from collections import Counter
from html import unescape

import hf
import handlook
import hfkit
import readfile

FILE = "words.json"
NAME = r"[a-z][a-z0-9_-]{0,39}"
KEY = re.compile(rf"([a-z][a-z0-9-]{{0,39}})\.({NAME})")
CALL = re.compile(r"""Spliced\.words\(\s*(["'`])([\w.-]{3,81})\1\s*,\s*("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`[^`\\$]*`)\s*(?:,\s*)?\)""")
# a page, read as a browser reads it
KIT, KIT_END = "<!-- spliced:kit", "<!-- /spliced:kit -->"
OPENS = re.compile(r"<!--|<(/?)([a-zA-Z][^\s/>]*)")
COMMENT_END = re.compile(r"--!?>")   # (a browser ends a comment at --!> too)
RAW = {x: re.compile(rf"</{x}(?=[\s/>])", re.I) for x in ("script", "style", "title", "textarea", "xmp", "noembed", "noframes", "noscript")}   # no tags in these
GAP, ATTRIBUTE, SPACE, BARE = re.compile(r"[\s/]*"), re.compile(r"=?[^\s/>=]*"), re.compile(r"\s*"), re.compile(r"[^\s>]*")
OWN_CLOCK = {"iframe", "object", "embed", "animate", "animatemotion", "animatetransform", "set"}   # tags that keep a time of their own
CSS_CLOCK = re.compile(r"\banimation\b|@(-\w+-)?keyframes\b", re.I)
# a script, read as far as where its strings, comments and templates begin and end
TOKEN = re.compile(r"//[^\n\r]*|<!--[^\n\r]*|/\*|[\"'`{}/]|(?<![\w$.])Spliced\.words\s*\(")
STRING = {q: re.compile(rf"{q}(?:[^{q}\\\n\r]|\\[\s\S])*{q}?") for q in "\"'"}
TEMPLATE = re.compile(r"(?:[^`\\$]|\\[\s\S]|\$(?!\{))*")
REGEX = re.compile(r"/(?:[^/\\\[\n\r]|\\.|\[(?:[^\]\\\n\r]|\\.)*\])+/")
BEFORE_REGEX = re.compile(r"^$|[(,=:\[!&|?{;+*%~^<>-]$|\b(?:return|typeof|case|in|of|else|do|void|throw|yield|await)$")
FUNCTION = re.compile(r"(?:^|[;{}\n])\s*(?:async\s+)?function\s*\*?\s*([\w$]+)\s*\([^()]*\)$|([\w$]+)\s*=\s*(?:async\s*)?(?:function\s*\([^()]*\)|(?:\([^()]*\)|[\w$]+)\s*=>)$")
AS_TEXT = re.compile(r"\.(?:textContent|innerText)\s*=\s*$|\bcreateTextNode\(\s*$")
AFTER = re.compile(r"(\s*)(.?)", re.S)
NUMBER = re.compile(r"\d{1,6}(\.\d{1,6})?")
SAME = 0.011   # seconds: a host starts where the last one ended
# what the kit's own page says in its script, and all it may say for its lengths to be changed here
OWN_SCRIPT = [re.compile(x) for x in (
    r"""document\.documentElement\.style\.setProperty\(\s*["']--[\w-]+["']\s*,\s*Spliced\.look\.\w+\s*\)\s*;?""",
    r"""window\.__timelines\s*=\s*window\.__timelines\s*\|\|\s*\{\s*\}\s*;?""",
    r"""window\.__timelines(\[\s*["']main["']\s*\]|\.main)\s*=\s*gsap\.timeline\(\s*\{\s*paused\s*:\s*true\s*(?:,\s*)?\}\s*\)\s*;?""")]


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


def _page(html):
    """The tags of a page as a browser reads it, each {name, attrs: {name: value}, spans: {name: where its value is written},
    twice, body: a script's or a style's}. The kit's own block is left out. None when something in it never ends. One pass from
    the start, whatever is in it: the file is an AI's."""
    tags, at, kit = [], 0, True
    for m in iter(lambda: OPENS.search(html, at), None):
        at = m.end()
        if m.group(0) == "<!--":
            if kit and html.startswith(KIT, m.start()):
                kit = html.find(KIT_END, at) + 1   # (looked for once, when there is none)
                if kit:
                    at = kit - 1 + len(KIT_END)
                    continue
            e = COMMENT_END.search(html, m.start() + 2)
            if not e:
                return None
            at = e.end()
            continue
        tag = {"name": m.group(2).lower(), "attrs": {}, "spans": {}, "twice": False, "body": ""}
        while True:
            at = GAP.match(html, at).end()
            if at >= len(html):
                return None
            if html[at] == ">":
                at += 1
                break
            n = ATTRIBUTE.match(html, at)
            name, at, value, span = n.group(0).lower(), SPACE.match(html, n.end()).end(), "", None
            if html.startswith("=", at):
                start = SPACE.match(html, at + 1).end()
                if html[start:start + 1] in ('"', "'"):
                    at = html.find(html[start], start + 1) + 1
                    if not at:
                        return None
                    value = html[start + 1:at - 1]
                else:
                    at = BARE.match(html, start).end()
                    value = html[start:at]
                span = (start, at)
            tag["twice"] = tag["twice"] or name in tag["attrs"]
            tag["attrs"].setdefault(name, unescape(value)), tag["spans"].setdefault(name, span)
        if m.group(1):
            continue
        if tag["name"] in RAW:
            e = RAW[tag["name"]].search(html, at)
            if not e:
                return None
            tag["body"], at = html[at:e.start()], e.start()
        tags.append(tag)
    return tags


def _script(code):
    """Each Spliced.words( that is code in this script, not in a comment, a string or a regular expression, as (at, the named
    functions it is in, template); and the script with all of those blanked. template: None, or whether what is written there
    in the template it is in becomes an element's text. One pass, as with _page."""
    plain, stack, calls, at, tail = list(code), [], [], 0, ""   # stack: a function's name, None for another {, a template as a table

    def hide(a, b):
        plain[a:b] = " " * (b - a)
    while at < len(code):
        top = stack[-1] if stack else None
        if isinstance(top, dict) and top["here"]:   # in a template's own text, up to its end or the next ${
            e = TEMPLATE.match(code, at).end()
            if top["html"] is not None:   # (what of it a browser hasn't come to the end of)
                html = top["html"] + code[at:e]
                tags = _page(html)
                top["seen"] = top["seen"] or bool(tags)
                top["html"] = None if re.search(r"</?$", html) or tags is None and len(html) > 1000 else html + " " if tags is None else ""
            hide(at, e)
            top["here"] = False
            if code.startswith("${", e):
                hide(e, e + 1)
                at, tail = e + 2, "{"
            else:
                stack.pop()
                at, tail = e + 1, '"'
            continue
        m = TOKEN.search(code, at)
        if not m:
            break
        tail, t, here, at = code[at:m.start()].rstrip()[-12:] or tail, m.group(0), m.start(), m.end()
        if t[:2] in ("//", "<!"):
            hide(here, at)
        elif t == "/*":
            at = code.find("*/", at) + 2
            at = at if at > 1 else len(code)
            hide(here, at)
        elif t in "\"'" or t == "/":
            x = STRING[t].match(code, here) if t != "/" else BEFORE_REGEX.search(tail) and REGEX.match(code, here)
            at, tail = x.end() if x else at, '"' if x else t
            if x:
                hide(here, at)
                plain[here] = '"'
        elif t == "`":
            stack.append({"here": True, "html": "", "seen": False})
        elif t == "{":
            f = FUNCTION.search("".join(plain[max(0, here - 160):here]).rstrip()) if tail.endswith((")", "=>")) else None
            stack.append(f and (f.group(1) or f.group(2)))
            tail = t
        elif t == "}":
            tail = t
            if isinstance(top, dict):
                top["here"] = True
            elif stack:
                stack.pop()
        else:
            calls.append((here, [x for x in stack[-99:] if isinstance(x, str)], top["html"] == "" and top["seen"] if isinstance(top, dict) else None))
            tail = "("
    return calls, "".join(plain)


def routed(code, beat):
    """{name: text} for each word this beat's code asks the kit for in a way that can be changed by hand: a plain line, given
    in the call, that becomes an element's text (`el.textContent = Spliced.words(...)`, or `<h1>${Spliced.words(...)}</h1>`).
    Not one with markup in it, one joined to other text or set in a tag, one in a function nothing calls, or one name with two
    texts."""
    out, two = {}, set()
    for tag in _page(code) or []:
        calls, plain = _script(tag["body"]) if tag["name"] == "script" and "src" not in tag["attrs"] else ([], "")
        used = Counter(re.findall(r"[\w$]+", plain)) if calls else {}
        for at, functions, template in calls:
            m = CALL.match(tag["body"], at)
            key, text = m and KEY.fullmatch(m.group(2)), m and _literal(m.group(3))
            if not key or key.group(1) != beat or text is None:
                continue
            name, before = key.group(2), plain[max(0, at - 80):at]
            gap, then = AFTER.match(plain, m.end()).groups()
            if template is None:
                shown = AS_TEXT.search(before) and (then in ("", ";", ",", "}", ")") or "\n" in gap and (then.isalnum() or then in "_$"))
            else:
                shown = template and before.rstrip().endswith("{") and then == "}"
            if name in out and out[name] != text or "<" in text or not text.isprintable() or " ".join(text.split()) != text or not text \
                    or not shown or any(used[f] < 2 for f in functions):
                two.add(name)
            out.setdefault(name, text)
    return {k: v for k, v in out.items() if k not in two}


def said(d, unread=None):
    """words.json, as far as it can be used: {key: {from, to}}. The kit's own reading of it (hfkit.words)."""
    return hfkit.words(d, unread)


def _says_length(code, beat):
    """Whether a beat's composition says its own length, which would have to be changed in its code too. So does one that
    can't be told."""
    own = [t["attrs"] for t in _page(code) or [] if t["attrs"].get("data-composition-id") == beat]
    return not own or any({"data-start", "data-duration"} & set(a) for a in own)


def page(html):
    """The parts of index.html that say when things happen, when it is in the kit's own form: {root, hosts, sounds}, each tag
    as {id, src, start, dur, spans}. None when it isn't: when anything else in it has a time or code of its own."""
    root, hosts, sounds = [], [], []
    for tag in _page(html) or []:
        a, body = tag["attrs"], tag["body"]
        if tag["name"] == "script":
            for own in OWN_SCRIPT:
                body = own.sub("", body)
            if "src" in a or body.strip():
                return None
        if tag["name"] in OWN_CLOCK or any(k.startswith("on") for k in a) or CSS_CLOCK.search(a.get("style", "")) or tag["name"] == "style" and CSS_CLOCK.search(body):
            return None
        if not ({"data-start", "data-duration", "data-composition-src", "data-composition-id"} & set(a) or "clip" in a.get("class", "").split()):
            continue
        sound = tag["name"] == "audio"
        if tag["twice"] or not NUMBER.fullmatch(a.get("data-start", "")) or not (NUMBER.fullmatch(a.get("data-duration", "")) or (sound and "data-duration" not in a)):
            return None
        x = {"id": a.get("id", "") if sound else a.get("data-composition-id") or a.get("id", ""), "src": a.get("data-composition-src") or a.get("src", ""), "spans": tag["spans"],
             "start": float(a["data-start"]), "dur": float(a["data-duration"]) if "data-duration" in a else None}
        if not hf.local_path(x["src"]) if sound else "data-composition-src" not in a and x["id"] != "main":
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
    """The film in the shape of a plan: {code: True, scenes: [{id, type: "code", dur, words, from, timed}], audio,
    theme, look: handlook.code}. None for a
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
        now = {k: over[f"{c['id']}.{k}"]["to"] if over.get(f"{c['id']}.{k}", {}).get("from") == t else t for k, t in texts.items()}
        scenes.append({"id": c["id"], "type": "code", "dur": c["dur"], "words": now, "from": texts, "timed": bool(own and code and not _says_length(code, c["id"]))})
    look, theme = handlook.code(d, comps), hfkit.theme(d, unread=False)
    if not look["asked"] and not any(s["words"] or s["timed"] for s in scenes):
        return None
    sounds = [{"id": x["id"], "src": x["src"], "start": x["start"], **({"dur": x["dur"]} if x["dur"] is not None else {})} for x in (own or {}).get("sounds", [])]
    return {"code": True, "scenes": scenes, "audio": sounds, "theme": theme or {}, "look": look, **({"theme_bad": True} if theme is False else {})}


def _retimed(html, new):
    """index.html with each host, the sounds and the film's length as `new` has them, and every other character as it was."""
    own = page(html)
    hosts, sounds = {s["id"]: (at, float(s["dur"])) for s, at in hf.timeline(new)}, {a["id"]: a for a in new["audio"]}
    todo = [(own["root"], {"duration": sum(x for _a, x in hosts.values())})]
    todo += [(x, {"start": hosts[x["id"]][0], "duration": hosts[x["id"]][1]}) for x in own["hosts"]]
    todo += [(x, {"start": sounds[x["id"]]["start"]}) for x in own["sounds"]]
    put = [(*x["spans"]["data-" + k], v) for x, to in todo for k, v in to.items() if abs(v - {"start": x["start"], "duration": x["dur"]}[k]) > 0.0005]
    for start, end, v in sorted(put, reverse=True):   # (where the attribute's value is, and nowhere that only looks like it)
        html = f'{html[:start]}"{round(v, 3):.10g}"{html[end:]}'
    return html


def save(d, new, profile=None):
    """Write what a hand edit made of `book`: words.json, theme.json and the kit's copy of each, and index.html when a length
    changed. All of it, or none."""
    idx, words, looks = os.path.join(d, "index.html"), os.path.join(d, FILE), os.path.join(d, hfkit.THEME)
    over, here = hfkit.words(d, unread=False), {}
    if over is False:   # (it may hold somebody's words)
        raise OSError(f"{FILE} is there but can't be read. Mend it, or move it away")
    for s in new["scenes"]:
        for k, text in s["words"].items():
            here[f"{s['id']}.{k}"] = {"from": s["from"][k], "to": text} if text != s["from"][k] else None
    over = {k: v for k, v in {**over, **here}.items() if v}
    js = os.path.join(d, "kit", "profile.js")
    theme = hfkit.theme(d, unread=False)
    restyled = not new.get("theme_bad") and new["theme"] != theme   # (one that can't be used is left, and so is the look it had)
    if restyled and theme is False:
        raise OSError(hfkit.THEME_BAD)
    todo, was = {}, {p: _whole(p) for p in (idx, words, js, *([looks] if restyled else []))}
    if any(s["timed"] for s in new["scenes"]):
        if not page(was[idx] or ""):
            raise OSError("index.html has changed since. Try again")
        todo[idx] = _retimed(was[idx], new)
    if over != said(d):
        todo[words] = json.dumps(over, indent=2, ensure_ascii=False) + "\n"
        todo[js] = hfkit.with_words(was[js] or "", over)
    if restyled:
        todo[looks] = json.dumps(new["theme"], indent=2, ensure_ascii=False) + "\n"
        todo[js] = hfkit.with_look(todo.get(js) or was[js] or "", new["theme"], profile)
    if js in todo and not was[js]:
        raise OSError("kit/profile.js is missing. `film kit` puts it back")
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
