"""The film's colours and typefaces, as a person changes them by hand (hand.py does it, undoes it and tells the AI).

Six of them, for the whole film: the background, the text, the accent and the quiet text, and the typefaces of the headlines and
of the rest. What is set by hand is the film's own, over its profile: the profile is never touched, and taking a value out again
is the profile's own back. In a film made from a plan that is the plan's `theme`, which was there already; in one written as code
it is the film's theme.json, {"accent": "#FF5500"}, which reaches the page as data in kit/profile.js (hfkit.with_look).

A colour is #RRGGBB. A typeface is one the film's profile names, or the system's own: nothing new is ever loaded for one.

What a change can't reach is said (`state`), never guessed at: a scene with colours of its own, colours typed into code, a value
the code never asks for."""
import os
import re

import hf
import hfkit
import paths
import readfile

ROLES = {"bg": ("Background", "background colour"), "fg": ("Text", "text colour"), "accent": ("Accent", "accent colour"),
         "muted": ("Quiet text", "quiet text colour"), "font": ("Headlines", "headline typeface"), "text_font": ("Other text", "text typeface")}
FONTS = ("font", "text_font")
SHOWS = {"bg": "bg", "fg": "fg", "accent": "accent", "muted": "muted", "font": "head", "text_font": "body"}   # on hf.Look
SYSTEM = "System font"
# WCAG 2's contrast ratio, and what its level AA asks of text (4.5) and of large text (3), which is what an accent is used for.
READABLE = {"fg": 4.5, "muted": 4.5, "accent": 3}
# what the kit calls each in code
ASKED = {"bg": ("bg",), "fg": ("fg",), "accent": ("accent",), "muted": ("muted",), "font": ("font", "fontName"), "text_font": ("textFont", "textFontName")}
LOOK = re.compile(r"\bSpliced\.look\b|\bSPLICED_PROFILE\b")
ALIAS = re.compile(r"([\w$]{1,40})\s{0,4}=\s{0,4}(?:window\.)?(?:Spliced\.look|SPLICED_PROFILE\.look)\b(?!\s{0,4}[.\[])")
TAKEN = re.compile(r"\{([^{}]{0,300})\}\s{0,4}=\s{0,4}(?:window\.)?(?:Spliced\.look|SPLICED_PROFILE\.look)\b")
FALLBACK = re.compile(r"var\(\s{0,4}--[\w-]{1,60}\s{0,4},[^()]{0,200}\)")
TYPED = re.compile(r"""(?<![\w&/-])\#(?:[0-9a-f]{8}|[0-9a-f]{6})(?![\w-])|:\s{0,4}["']?\#[0-9a-f]{3,4}(?![\w-])
    |\b(?:rgb|hsl)a?\(\s{0,4}(?!0\s{0,4},\s{0,4}0\s{0,4},\s{0,4}0\b|255\s{0,4},\s{0,4}255\s{0,4},\s{0,4}255\b)\d|\bokl(?:ch|ab)\(\s{0,4}[\d.]
    |\b(?:color|background|fill|stroke)["']?\s{0,4}:\s{0,4}["']?(?:white|black|gr[ae]y|red|green|blue|yellow|orange|purple|pink|gold|silver|navy|teal)\b
    |font-family\s{0,4}:\s{0,4}(?!var\(|inherit|\$)["'\w]|\bfontFamily\s{0,4}[:=]\s{0,4}["'`](?!var\(|\$)""", re.I | re.X)
CODE = (".html", ".js", ".mjs", ".css")


def ok(role, v):
    """Is this a value the role can have had, in a plan or in theme.json? None is the profile's own."""
    if v is None:
        return role in ROLES
    if role not in ROLES or not isinstance(v, str) or len(v) > 60:
        return False
    return bool(hf.FONT.fullmatch(v) if role in FONTS else hf.COLOR.fullmatch(v) or hf.WHOLE_VAR.fullmatch(v))


def theme(spec):
    t = spec.get("theme")
    return t if isinstance(t, dict) else {}


def put(spec, role, v):
    """Set one, or take it out (None). A theme left with nothing in it goes."""
    t = {**theme(spec)}
    t.pop(role, None) if v is None else t.__setitem__(role, v)
    if t or spec.get("code"):
        spec["theme"] = t
    else:
        spec.pop("theme", None)


def choices(spec, profile):
    """The typefaces that can be picked: the profile's, and the system's own. One that the plan's font_source would load from
    somewhere else than the profile does isn't among them."""
    source = theme(spec).get("font_source")
    return [n for n, s in hfkit.families(profile).items() if not source or s == source] + [hf.SYSTEM_FONT]


def picked(role, v, spec, profile):
    """What a person chose, as the film keeps it. ValueError says why it can't be."""
    v = " ".join(str(v or "").split())
    if not v:
        return None
    if role in FONTS:
        if v not in choices(spec, profile):
            raise ValueError("Only the profile's own typefaces and the system font can be picked here")
        return v
    v = v if v.startswith("#") else "#" + v
    if re.fullmatch(r"#[0-9a-fA-F]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    if not hf.HEX6.fullmatch(v):
        raise ValueError("A colour is # and six letters or digits, like #FF5500")
    return v.upper()


# ---------- a film written as code: what its code does with the look ----------
def _files(d):
    """The film's own code, by its real path. A link that leads out of its folder isn't followed where it may not (paths.links_held)."""
    out, home, held = {}, os.path.realpath(d) + os.sep, paths.links_held()
    for at, dirs, names in os.walk(d):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("kit", "node_modules", "renders", "exports", "snapshots", "out", "assets"))
        for f in sorted(names):
            if f.endswith(CODE) and len(out) < 300:
                p = os.path.realpath(os.path.join(at, f))
                if held and not p.startswith(home):
                    continue
                try:
                    out[p] = readfile.read_text(p)
                except (OSError, ValueError):
                    pass
    return out


def asked(code):
    """The roles this code takes from the kit by name; all of them when it hands the whole look on."""
    if not LOOK.search(code):
        return set()
    names = {m.group(1) for m in ALIAS.finditer(code)} | {"look"}
    if len(names) > 20:
        return set(ROLES)
    taken = " ".join(m.group(1) for m in TAKEN.finditer(code))
    words = set(re.findall(r"\.([\w$]+)", code)) | set(re.findall(r"""["']([\w$]+)["']""", code)) | set(re.findall(r"[\w$]+", taken))
    if any(re.search(rf"(?:[(,]|\.\.\.)\s{{0,4}}(?:Spliced\.)?{re.escape(n)}\s{{0,4}}[,)}}]", code) for n in names):
        return set(ROLES)
    return {r for r, called in ASKED.items() if set(called) & words}


def code(d, comps):
    """{asked: the roles the film's code uses, typed: the beats with colours or typefaces of their own in their code, apart: the
    beats that take nothing from the look, page: whether index.html has some of its own, names: whether the profile's other
    colours are used}."""
    files = _files(d)
    index = os.path.realpath(os.path.join(d, "index.html"))
    if index in files:
        a, b = files[index].find(hfkit.BEGIN), files[index].find(hfkit.END)   # (without the kit's own block)
        files[index] = files[index][:a] + files[index][b:] if 0 <= a < b else files[index]
    own = lambda text: bool(TYPED.search(FALLBACK.sub("", text)))
    typed, apart = [], []
    for n, c in enumerate(comps, 1):
        text = files.get(os.path.realpath(os.path.join(d, c["src"])), "")
        if own(text):
            typed.append(n)
        elif not LOOK.search(text) and "var(--" not in text:
            apart.append(n)
    # what the page alone asks for shows only where a beat takes it on (the kit's page sets --bg for them)
    asks = set().union(*(asked(t) for p, t in files.items() if p != index or any("var(--" in x for q, x in files.items() if q != index)))
    return {"asked": sorted(asks), "typed": typed, "apart": apart, "page": own(files.get(index, "")),
            "names": any(LOOK.search(t) and re.search(r"\.colors\b", t) for t in files.values())}


# ---------- for the app ----------
def _scenes(ns):
    return f"Scene {ns[0]}" if len(ns) == 1 else "Scenes " + ", ".join(map(str, ns[:-1])) + f" and {ns[-1]}"


def _cant(spec):
    """What a change here doesn't reach, one plain sentence each."""
    out, one = [], lambda ns, a, b: a if len(ns) == 1 else b
    if spec.get("code"):
        c = spec["look"]
        if c["typed"]:
            out.append(f"{_scenes(c['typed'])} {one(c['typed'], 'has', 'have')} colours or typefaces typed into {one(c['typed'], 'its', 'their')} code. Those stay as they are")
        if c["apart"]:
            out.append(f"{_scenes(c['apart'])} {one(c['apart'], 'does', 'do')}n't use the film's colours and typefaces, so {one(c['apart'], 'it stays as it is', 'they stay as they are')}")
        if c["page"]:
            out.append("The film's page has colours or typefaces typed into its code. Those stay as they are")
        if c["names"]:
            out.append("The film also uses other colours of its profile, by their names. Those are changed in the profile")
        return out
    own = {}   # the colours scenes set for themselves: the scenes with the same ones in one sentence
    for n, s in enumerate(spec["scenes"], 1):
        roles = tuple(r for r in ("bg", "fg", "accent") if s.get(r))
        if roles:
            own.setdefault(roles, []).append(n)
    for roles, ns in own.items():
        names = [{"bg": "background", "fg": "text", "accent": "accent"}[r] for r in roles]
        what = (", ".join(names[:-1]) + " and " if names[1:] else "") + names[-1] + (" colours" if names[1:] else " colour")
        out.append(f"{_scenes(ns)} {one(ns, 'has its', 'have their')} own {what}, and {one(ns, 'keeps', 'keep')} {'them' if names[1:] else 'it'}")
    ns = [n for n, s in enumerate(spec["scenes"], 1) if s.get("type") == "html"]
    if ns:
        out.append(f"{_scenes(ns)} {one(ns, 'is', 'are')} written as code, and {one(ns, 'keeps its', 'keep their')} own colours and typefaces")
    return out


def state(spec, profile):
    """{colors, fonts: [{role, label, value: the film's own or "", own: the profile's, shows: what is on screen, off: why it can't
    be changed}], note: why none of them can, choices: [{name, label}], cant: [sentences], hard: [what is hard to read now]}."""
    t = whole = theme(spec)
    if spec.get("code"):   # (a typeface its profile no longer names isn't used)
        t = {k: v for k, v in t.items() if k not in FONTS or v in choices(spec, profile)}
    look = lambda x: hf.Look({"theme": x}, profile)
    now, rows = look(t), {}
    for role, (label, _what) in ROLES.items():
        off, v = "", whole.get(role) or ""
        if spec.get("theme_bad"):
            off = hfkit.THEME_BAD
        elif spec.get("code") and role not in spec["look"]["asked"]:
            off = "The film's code never asks for this one, so a change wouldn't show"
        elif not ok(role, v or None):
            off = "The film's plan has something here that isn't a colour or a typeface"
        elif role not in FONTS and hf._whole_var(v):
            off = f"This colour is filled in for each version of the film ({v})"
        rows[role] = {"role": role, "label": label, "value": v if isinstance(v, str) else "", "off": off,
                      "own": getattr(look({k: x for k, x in t.items() if k != role}), SHOWS[role]) if not off else "", "shows": getattr(now, SHOWS[role])}
    hard = []
    if hf.HEX6.match(str(now.bg)):
        for role, least in READABLE.items():
            c = rows[role]["shows"]
            if hf.HEX6.match(str(c)) and not (spec.get("code") and role not in spec["look"]["asked"]):
                r = hf.contrast(c, now.bg)
                if r < least:
                    hard.append(f"{ROLES[role][0]} is hard to read on this background: contrast {int(r * 10) / 10:g} to 1, and {least:g} or more reads well")
    cant = [f"{ROLES[k][0]}: this film was set in {v}, which its profile doesn't name any more, so the profile's own is used" for k, v in whole.items() if k not in t]
    none = spec.get("code") and not spec["look"]["asked"]
    return {"note": "This film's colours and typefaces are written in its code" if none else "", "colors": [r for k, r in rows.items() if k not in FONTS], "fonts": [rows[k] for k in FONTS], "cant": [] if none else cant + _cant(spec), "hard": hard,
            "choices": [{"name": n, "label": SYSTEM if n == hf.SYSTEM_FONT else n} for n in choices(spec, profile)]}
