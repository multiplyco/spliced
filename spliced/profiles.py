"""A project's profiles: the looks its films are made in, each one built up over time.

A profile is a folder in the project, profiles/<slug>/:
  profile.json   its name, palette, typefaces (headlines and text, each from this Mac or Google Fonts), motion, the
                 scenes that show the look, the rules learned while making films
  PROFILE.md     the profile in prose: voice, stage, type, what to do and never do. The person's to write, and the
                 first thing an agent reads before building in it.
  digest/        its sources digested once (digest.py, `spliced profile digest`): a PDF's text and pages on one sheet,
                 every picture taken out and measured (size, kind, subject box, a device's screen, colours), logos as clean
                 SVG, and the colours, typefaces, products and image URLs JSON or HTML holds. Rebuilt when sources change,
                 when one is added, and before a draft job, so an agent reads README.md there instead of the sources
  sources/       what a profile was drafted from, when the person dropped a brand book, logo, screenshots, a film or a
                 website on it: the person's AI reads them and fills the profile in (an import job, importer.py, type
                 "profile"). A website is read by Spliced first (website.py): <site>.site.md and its pictures

One profile may be the default: a brief starts in it. Every brief can choose another, or none ("as the reference":
recreate what the reference shows, in its own look).

Motion is a base (one of the project's motion profiles: the kit's soft, material, apple, splice, or its own) and
what this look changes about it: pace (how long every move takes, against the base), bounce, stagger, how scenes
change, how words arrive, and whether things float while held. Each is optional: unset follows the base. They are
the fields of the film kit's Profile (remotion/src/lib/motion/spec.ts).

A profile can have a motion of its own, as data: profiles/<slug>/motion.json, every role's curve or spring, the
stagger, scene change, idle and words (the shape hfmotion.check holds it to; docs/profiles.md, "Motion as data").
It is then a base like the kit's, named by its slug, and both engines read it: HyperFrames films through hfmotion,
Remotion films through GENERATED_MOTION in profiles.generated.ts (the kit's data.ts). `motion import` brings one
across from Remotion code once (tsprofile.py reads remotion/src/profiles.ts without running it). Spliced writes every profile as code into the
project's remotion/src/profiles.generated.ts (write_code: on every change, `spliced kit update` and `spliced profile code`):
its motion as data plus its palette, typefaces and logo. The kit derives the full motion profile from them
(lib/motion/derive.ts), so a film says motion('<profile>') and profileTokens('<profile>') with nothing written by hand.

In git, each checkout keeps its own profiles/ (a Conductor workspace is a git worktree): its branch carries them and
the merge brings them home (spliced.json "worktree_profiles", paths.profile_dir). The profiles of the project's other
checkouts are listed after this one's, each marked with where it is (`away`), and a film here can be made in one.
Changing one brings a copy here first (bring): the change is this branch's, and the other workspace's stays as it was.
A profile this checkout has that another has changed since is marked `newer_in`; `spliced profile bring <profile>
--replace` takes that one. With "worktree_profiles": "main", every worktree reads and writes the main checkout's
profiles/ instead (edits land there, uncommitted); a profile a worktree made in its own profiles/ then is listed
marked local, and `spliced profile move-home <profile>` moves it to the main checkout.

A project from before profiles had one brand (spliced.json) and remotion/docs/HOUSE.md: `spliced setup` makes them
its first profile, once, and leaves both files where they were.

  spliced profile                                   the profiles, the default marked
  spliced profile show <profile>                    everything an agent needs to build in it (words, motion, rules, scenes)
  spliced profile new "<name>" [--motion soft] [--about ".."] [--from-film <slug>] [--default]
                                                    --from-film starts it from a reference film's palette, type and moves
  spliced profile set <profile> [--name ..] [--about ..] [--font ..] [--font-source local|google] [--text-font ..]
                      [--text-font-source local|google] [--type ..] [--palette "#hex name, #hex name"]
  spliced profile motion <profile> [--base soft] [--pace 1.2] [--bounce 0.15] [--stagger 0.08]
                         [--transition "blur, whip"] [--text "sharpen, typewriter"] [--idle 0.4]
                                                    scene changes and word styles: as many as fit, the first leading
                                                    "base" for any of them goes back to the base's own
  spliced profile motion <profile> --from <motion>  start again from a kit motion profile or a saved motion (spliced profile motions)
  spliced profile motion import <profile> [--from remotion/src/profiles.ts] [--entry <name>] [--force] [--dry-run]
                                                    a motion profile written as Remotion code, brought across once as the
                                                    profile's own motion data (motion.json), which both engines read; says
                                                    what it couldn't carry over, and never replaces motion.json without --force
  spliced profile motions                           the motions to start from: the kit's, the project's, and the ones saved here
  spliced profile save-motion <profile> "<name>"    keep this profile's motion as a starting point for others
  spliced profile draft <profile | "New name"> <file | website>...   copy a brand book, logo, screenshots or a film into
                                                    its sources/, read a website into them (its colours, type, motion,
                                                    screenshots), and have the person's AI fill the profile in from them
  spliced profile ask <profile> "<what to change>"  the person's request, for their AI to make in the profile
  spliced profile drafted <profile>                 the agent that drafted or changed it says it is done
  spliced profile default <profile | none>          the profile a brief starts in
  spliced profile learn <profile> "never bounce the logo" [--from "launch-film note 3"]
  spliced profile forget <profile> <n>              take rule n out
  spliced profile pin <profile> <film/sNN>          a scene that shows the look; unpin takes it out
  spliced profile remove <profile>                  to the project's trash, once the person says yes: spliced trash restore <profile> puts it back
  spliced profile digest <profile> [--fetch] [--force]   its sources digested into digest/ (only when they changed);
                                                    --fetch also downloads the image URLs its JSON lists, once each
  spliced profile code                              write remotion/src/profiles.generated.ts now (it is kept current anyway)
  spliced profile bring <profile> [--from <workspace>] [--replace]   a profile another workspace of the project keeps
                                                    is copied into this one (changing one does this first)
  spliced profile move-home <profile>               ("worktree_profiles": "main") a profile kept in this worktree's own
                                                    profiles/ goes to the main checkout's
"""
import argparse, datetime as dt, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, starts
import plugins

LOCAL = paths.PROFILE_DIR   # this folder's own profiles/: the store, except in a worktree (store())
NONE = "none"   # a build in no profile: as the reference
FONT_SOURCES = ("local", "google")
SOURCE_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".mp4", ".mov", ".m4v", ".webm", ".txt", ".md", ".key", ".pptx",
              ".json", ".html", ".htm"}
SOURCE_MAX = 400 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}\Z")   # \Z, not $: "acme\n" is no profile


def _slug(slug):
    """A profile's slug, checked here as well as by every caller: it becomes a folder name and a command's argument."""
    slug = str(slug or "")
    if not SLUG.match(slug):
        raise ValueError(f"{slug!r} isn't a profile (a short kebab-case name)")
    return slug
MD_INTRO = ("<!-- This profile in your own words: the voice, the stage, the type, what its films always do and never do. "
            "Your AI reads it before building a film in this profile. -->\n")

# What a look may change about its base motion profile: (allowed values or a number range, what it means).
# Numbers: pace multiplies every move's length (1 = the base's); bounce is a spring's overshoot (0 = none);
# stagger is the seconds between grouped items; idle is how much held things float (0 = still).
MOTION = {
    "pace": ((0.5, 2.0), "how long every move takes, against the base (1 = the base's, 1.3 = slower, 0.8 = brisker)"),
    "bounce": ((0.0, 0.5), "overshoot on UI and emphasis (0 = none, 0.15 = a little, 0.3 = playful)"),
    "stagger": ((0.0, 0.3), "seconds between grouped items: words, cards, rows"),
    "transition": (None, "how one scene becomes the next: as many as fit the look, the first leading"),
    "text": (None, "how words arrive: as many as fit the look, the first leading"),
    "idle": ((0.0, 1.0), "how much held things float (0 = still)"),
}
# The kit's own motion profiles as the app shows them (remotion/src/lib/motion/profile.tsx): the base values a
# look changes, and the curve and length of an entrance, for the app's preview. A project's own profiles have no row
# here; they are previewed with the soft row's values.
KIT_MOTION = {
    "soft": {"pace": 1, "bounce": 0, "stagger": 0.1, "transition": ["cut"], "text": ["sharpen"], "idle": 1, "curve": [0.2, 0.8, 0.2, 1], "enter": 0.6},
    "material": {"pace": 1, "bounce": 0.1, "stagger": 0.05, "transition": ["push-in"], "text": ["sharpen"], "idle": 0, "curve": [0.05, 0.7, 0.1, 1], "enter": 0.8},
    "apple": {"pace": 1, "bounce": 0.15, "stagger": 0.06, "transition": ["slide"], "text": ["sharpen"], "idle": 0.6, "curve": [0.25, 0.9, 0.3, 1], "enter": 0.6},
    "splice": {"pace": 1, "bounce": 0, "stagger": 0.07, "transition": ["blur"], "text": ["sharpen"], "idle": 0.3, "curve": [0.16, 1, 0.3, 1], "enter": 0.75},
}
# The scene changes and word styles a look may use, each: (what it is, the kit's own helper for it or None, the library's tag).
# The kit's viewChange kinds (remotion/src/lib/motion/spec.ts) cover the first few; the rest an agent builds in the film's
# code, looking at the library's scenes with the same tag (library/TAXONOMY.md) for how others did it.
TRANSITIONS = {
    "cut": ("a straight cut", "viewChange cut", "hard-cut"),
    "cut-on-beat": ("a cut on the music's beat", "viewChange cut, placed on the beat grid", "cut-on-beat"),
    "match-cut": ("a match cut: the next shot shares a shape, place or motion with the last", None, "match-cut"),
    "blur": ("blur out of one scene and sharpen into the next", "viewChange blurThrough", "blur-dissolve"),
    "fade": ("a fade through", "viewChange fadeThrough", "crossfade"),
    "dip": ("a dip through a colour of the palette", None, "dip-to-colour"),
    "slide": ("the next scene slides in along the x axis", "viewChange sharedAxisX", "push-slide"),
    "push-in": ("push in: the old scene grows and fades, the new one settles in", "viewChange sharedAxisZ", "zoom-through"),
    "whip": ("a whip pan: a fast blurred move into the next scene", None, "whip-pan"),
    "wipe": ("a shape or line wipes the next scene on", None, "mask-wipe"),
    "colour-wipe": ("a flat colour sweeps across and carries the cut", None, "colour-wipe"),
    "iris": ("an iris: a circle closes on one scene and opens the next", None, "iris"),
    "morph": ("an element of one scene becomes the next", "the kit's container transform (MOTION-SYSTEMS.md)", "morph-transition"),
    "carry": ("an element stays while the world changes around it", None, "shared-element-carry"),
    "pull-out": ("the old scene shrinks into a frame in the new one", None, "pull-out-transition"),
    "one-move": ("one unbroken camera move, the cuts hidden in it", None, "continuous-move"),
}
TEXT_STYLES = {
    "sharpen": ("words sharpen in from a blur", "text.style sharpen", "blur-in"),
    "grey-to-ink": ("words land light grey, then darken", "text.style greyToInk", "word-by-word"),
    "word-by-word": ("a word at a time, rising", "m.textReveal", "word-by-word"),
    "typewriter": ("typed letter by letter", None, "typewriter"),
    "mask-reveal": ("lines wipe up out of a mask", None, "mask-reveal"),
    "highlight": ("a line lights up word by word, as if read aloud", None, "type-highlight-sweep"),
    "kinetic": ("type moves big: scale, tracking, slides", None, "kinetic-type"),
    "slot-reel": ("a word spins through options and lands", None, "slot-reel"),
    "scramble": ("letters scramble, then resolve", None, "scramble-type"),
    "swap": ("one word in a line swaps in place", None, "inline-swap"),
    "fly-past": ("type scales past the lens", None, "fly-past"),
}
LISTS = {"transition": TRANSITIONS, "text": TEXT_STYLES}
OLD = {"blurThrough": "blur", "fadeThrough": "fade", "sharedAxisX": "slide", "sharedAxisZ": "push-in", "greyToInk": "grey-to-ink"}   # names before lists


def _styles(k, v):
    """A list field's value as a clean list: from a list, one name, or "a, b"; old names read as their new ones."""
    items = v if isinstance(v, list) else str(v or "").split(",")
    out = []
    for x in items:
        x = OLD.get(str(x).strip(), str(x).strip())
        if x in LISTS[k] and x not in out:
            out.append(x)
    return out


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:48].strip("-")


def store():
    """Where profiles are kept: this project's profiles/, or in a git worktree the main checkout's (paths.profile_dir)."""
    return paths.profile_dir()


def motions_file():
    """Motions saved as starting points: {slug: {name, base, pace?, ...}}, beside the profiles."""
    return os.path.join(store(), "motions.json")


def _local_only(slug):
    """A profile this worktree made in its own profiles/ (before profiles went home) that the store has no namesake of."""
    slug = _slug(slug)
    return (store() != LOCAL and os.path.isfile(os.path.join(_in(LOCAL, slug), "profile.json"))
            and not os.path.isdir(_in(store(), slug)))


def _in(base, slug):
    """base/<slug>, held directly inside base by its real path whatever the name holds. A slug is checked when it
    arrives (_slug); this says it again where a path is made from one, so no name can lead out of the store."""
    b = os.path.realpath(base)
    p = os.path.realpath(os.path.join(b, slug))
    if not p.startswith(b + os.sep) or os.path.dirname(p) != b:
        raise KeyError(f"{slug!r} is not a profile name")
    return p


def _own_dir(slug):
    slug = _slug(slug)
    return _in(LOCAL, slug) if _local_only(slug) else _in(store(), slug)


def _is_profile(d):
    return os.path.isfile(os.path.join(d, "profile.json"))


def _away_stores():
    """[(checkout, its profiles folder)] of the project's other checkouts (paths.checkouts: the main checkout first),
    leaving out the folders this checkout reads its own from."""
    mine = {os.path.realpath(store()), os.path.realpath(LOCAL)}
    out = []
    for c in paths.checkouts():
        d = os.path.realpath(paths.in_checkout(c, LOCAL))
        if d not in mine and d not in {x[1] for x in out} and os.path.isdir(d):
            out.append((c, d))
    return out


def _away(slug, where=None):
    """(checkout, folder) of the other checkout that keeps profile `slug` (the given one, else the first that has it),
    or (None, None)."""
    only = paths.checkout(where) if where else None
    for c, d in _away_stores():
        if (not only or c["path"] == only["path"]) and _is_profile(_in(d, slug)):
            return c, _in(d, slug)
    return None, None


def _dir(slug):
    """Where profile `slug` is read from: this checkout's own, else the other checkout that keeps it."""
    own = _own_dir(slug)
    if _is_profile(own):
        return own
    c, d = _away(_slug(slug))
    return d or own


BROUGHT = []   # what bring_here did in this process, for the command line and the server to say


def bring(slug, where=None, replace=False):
    """Copy another checkout's profile `slug` into this one's store, as it is there. Refuses when this checkout has one
    of that name, unless `replace` (this one's goes to the project's trash first). Returns the new folder."""
    slug = _slug(slug)
    c, src = _away(slug, where)
    if not src:
        raise KeyError(f"no other workspace of this project keeps a profile called {slug!r}" + (f" ({where})" if where else ""))
    dest = _in(store(), slug)
    if _is_profile(dest):
        if not replace:
            raise ValueError(f"this workspace has a profile called {slug!r} already: --replace takes {paths.checkout_label(c)}'s")
        import trash
        trash.put("profile", slug, get(slug)["name"], [dest], {}, by=paths.env("BY", "someone"))
    os.makedirs(store(), exist_ok=True)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".*"))
    mine = [p for p in every() if p["default"] and not p.get("away") and p["slug"] != slug]
    if mine:   # this checkout's default stays its default
        with open(os.path.join(dest, "profile.json")) as f:
            j = json.load(f)
        if j.get("default"):
            j["default"] = False
            _write(os.path.join(dest, "profile.json"), json.dumps(j, indent=1, ensure_ascii=False) + "\n")
    write_code()
    return dest


def _here(slug):
    """Before a change: a profile kept in another checkout is brought into this one first, so the change is this
    branch's and the other workspace's copy stays as it was."""
    slug = _slug(slug)
    if _is_profile(_own_dir(slug)):
        return
    c, d = _away(slug)
    if d:
        bring(slug)
        BROUGHT.append(f"{slug} is kept in {paths.checkout_label(c)}: brought into this workspace first")


def shown(path):
    """A path as a person or agent is told it: project-relative, or in full when it is in the main checkout."""
    return path if paths.rel(path).startswith(paths.MAIN_PREFIX) else paths.rel(path)


def where(slug):
    """A profile's folder as an agent is told it (shown)."""
    return shown(_dir(slug))


def agent_path(relpath):
    """A path Spliced wrote down (paths.rel) as an agent can open it: "@main/..." becomes the full path."""
    return paths.abspath(relpath) if str(relpath).startswith(paths.MAIN_PREFIX) else relpath


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with paths.writing(path) as f:
        f.write(text)


def _motion(v):
    """A stored motion as {base, and only the fields it changes}. An old profile's motion was just a base's name."""
    v = {"base": v} if isinstance(v, str) else v if isinstance(v, dict) else {}
    out = {"base": v.get("base") if v.get("base") in paths.PROFILES or has_own_motion(v.get("base")) else paths.DEFAULT_PROFILE}
    if isinstance(v.get("from"), str) and SLUG.match(v["from"]):
        out["from"] = v["from"]   # the motion it started from (a kit one or a saved one), so the app can say "edited" and reset
    for k, (allowed, _) in MOTION.items():
        x = v.get(k)
        if x is None:
            continue
        if k in LISTS:
            if _styles(k, x):
                out[k] = _styles(k, x)
        else:
            try:
                out[k] = round(min(allowed[1], max(allowed[0], float(x))), 3)
            except (TypeError, ValueError):
                pass
    return out


def _save(slug, p, code=True):
    _here(slug)
    keep = {k: p[k] for k in ("name", "about", "palette", "font", "font_source", "text_font", "text_font_source", "type", "motion", "scenes", "rules",
                              "from_film", "drafted", "created", "updated") if k in p}
    keep["default"] = bool(p.get("default"))
    keep["motion"] = _motion(p.get("motion"))
    _write(os.path.join(_dir(slug), "profile.json"), json.dumps(keep, indent=1, ensure_ascii=False) + "\n")
    if code:
        write_code()


def _read(slug):
    try:
        p = paths.read_json(os.path.join(_dir(slug), "profile.json"))
    except (OSError, ValueError):
        return None
    if not isinstance(p, dict):
        return None
    try:
        md = paths.read_text(os.path.join(_dir(slug), "PROFILE.md"))
    except (OSError, ValueError):
        md = ""
    return {"slug": slug, "name": str(p.get("name") or slug), "default": bool(p.get("default")), "about": str(p.get("about") or ""),
            "palette": _palette(p.get("palette") or []), "font": str(p.get("font") or ""), "type": str(p.get("type") or ""),
            "font_source": p.get("font_source") if p.get("font_source") in FONT_SOURCES else "",
            "text_font": str(p.get("text_font") or ""), "text_font_source": p.get("text_font_source") if p.get("text_font_source") in FONT_SOURCES else "",
            "sources": sources(slug), "drafted": p.get("drafted") or "",
            "motion": _motion(p.get("motion")), "scenes": [str(x) for x in (p.get("scenes") or [])],
            "rules": [r for r in (p.get("rules") or []) if isinstance(r, dict) and r.get("text")], "from_film": p.get("from_film") or "",
            "created": p.get("created") or "", "updated": p.get("updated") or "", "md": md.replace(MD_INTRO, "", 1),
            "local": _local_only(slug),   # kept in this worktree's own profiles/, not the project's store
            **_where_fields(slug, p),
            "found": {"palette": colours_in(md)}}   # what its words name, for the app to offer in one click


def _same(a, b):
    drop = ("updated", "created", "default")
    return {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


def _where_fields(slug, p):
    """Where a profile is, for the list: `away` (the other checkout that keeps it) when this one doesn't, and
    `newer_in` when this one does and another checkout has changed its own copy since."""
    if not _is_profile(_own_dir(slug)):
        c, d = _away(slug)
        return {"away": {"name": c["name"], "branch": c["branch"], "main": c["main"], "path": c["path"], "label": paths.checkout_label(c)}} if c else {}
    for c, d in _away_stores():
        try:
            other = paths.read_json(os.path.join(_in(d, slug), "profile.json"))
        except (OSError, ValueError):
            continue
        if isinstance(other, dict) and str(other.get("updated") or "") > str(p.get("updated") or "") and not _same(other, p):
            return {"newer_in": {"name": c["name"], "branch": c["branch"], "path": c["path"], "label": paths.checkout_label(c)}}
    return {}


def _slugs(d):
    return sorted(x for x in os.listdir(d) if SLUG.match(x)) if os.path.isdir(d) else []


def every():
    """Every profile: this checkout's (the default first, then by name), then those only the project's other
    checkouts keep, each marked `away` with where (the main checkout's first)."""
    names = _slugs(store()) + [x for x in _slugs(LOCAL) if store() != LOCAL and _local_only(x)]
    seen = set(names)
    for c, d in _away_stores():
        for x in _slugs(d):
            if x not in seen and _is_profile(os.path.join(d, x)):
                seen.add(x)
                names.append(x)
    out = [p for p in (_read(d) for d in names) if p]
    if any(p["default"] and not p.get("away") for p in out):   # this checkout's default is the default
        for p in out:
            if p.get("away"):
                p["default"] = False
    return sorted(out, key=lambda p: (bool(p.get("away")), not p["default"], p["local"], p["name"].lower()))


def shadowed():
    """Profiles this worktree keeps in its own profiles/ that the store has one of the same name: not used, never removed."""
    if store() == LOCAL:
        return []
    return [x for x in _slugs(LOCAL) if os.path.isfile(os.path.join(LOCAL, x, "profile.json")) and os.path.isdir(os.path.join(store(), x))]


def move_home(slug):
    """Move a profile this worktree keeps in its own profiles/ into the store (the main checkout's). Refuses when the
    store has one of that name; nothing is written over. Returns the new folder."""
    if store() == LOCAL:
        raise ValueError("this project keeps its profiles here: there is nowhere else to move one")
    if not SLUG.match(str(slug or "")) or not os.path.isfile(os.path.join(LOCAL, slug, "profile.json")):
        raise KeyError(f"this worktree keeps no profile called {slug!r} in its own profiles/")
    home = _in(store(), slug)
    if os.path.exists(home):
        raise ValueError(f"the main checkout already has a profile called {slug!r}, so both are kept as they are: rename this "
                         f"worktree's folder (profiles/{slug}) and move that, or copy what you need across by hand")
    was_default = default()
    os.makedirs(store(), exist_ok=True)
    shutil.copytree(os.path.join(LOCAL, slug), home)
    p = _read(slug)
    if p and p["default"] and was_default and was_default != slug:   # the store's default stays the default
        p["default"] = False
        _save(slug, p)
    shutil.rmtree(os.path.join(LOCAL, slug))
    write_code()
    return home


def get(slug):
    p = _read(slug)
    if not p:
        raise KeyError(f"no profile called {slug!r} (`{paths.CLI} profile` lists them)")
    return p


def default():
    """The default profile's slug, or "" when the project has none: this checkout's own, else (while it keeps none of
    its own) the one the project's other checkouts use."""
    return next((p["slug"] for p in every() if p["default"]), "")


def _own_default():
    return next((p["slug"] for p in every() if p["default"] and not p.get("away")), "")


def _palette(v):
    """[{hex, name}] from a list of them, or from text like "#0E3B43 deep teal, #FFB703 amber"."""
    if isinstance(v, list):
        return [{"hex": str(c["hex"]).upper(), **({"name": str(c["name"])} if c.get("name") else {})} for c in v
                if isinstance(c, dict) and re.fullmatch(r"#[0-9a-fA-F]{3,8}", str(c.get("hex", "")))]
    out = []
    for part in str(v or "").split(","):
        m = re.match(r"\s*(#[0-9a-fA-F]{3,8})\s*(.*)", part)
        if m:
            out.append({"hex": m.group(1).upper(), **({"name": m.group(2).strip()} if m.group(2).strip() else {})})
    return out


def _film(slug):
    try:
        with open(os.path.join(paths.inside(paths.REFS, slug), "breakdown.json")) as f:
            b = json.load(f, **paths.READ)
        import build_library
        b["slug"] = slug
        build_library.shape(b)
        return b
    except (OSError, ValueError, TypeError, AttributeError):
        raise KeyError(f"no film called {slug!r} in the library")


def create(name, motion=None, about="", from_film=None, md=None, is_default=False):
    name = str(name or "").strip()
    if not name:
        raise ValueError("a profile needs a name")
    slug = slugify(name)
    if not slug:
        raise ValueError(f"{name!r} can't be a profile's name")
    if os.path.exists(_dir(slug)):
        raise ValueError(f"there is already a profile called {slug!r}")
    if motion and motion not in paths.PROFILES and not has_own_motion(motion):
        raise ValueError(f"motion is one of {', '.join(base_names())}")
    p = {"name": name, "motion": {"base": motion or paths.DEFAULT_PROFILE}, "about": str(about or ""), "palette": [], "font": "", "type": "",
         "scenes": [], "rules": [], "created": now(), "updated": now()}
    body = md or ""
    if from_film:
        b = _film(from_film)
        sig = b.get("style_signature") or {}
        p.update(from_film=from_film, palette=_palette(sig.get("palette") or []), type=str(sig.get("type") or ""),
                 about=p["about"] or f"Started from {b.get('title', from_film)}{(' (' + b['brand'] + ')') if b.get('brand') else ''}.",
                 scenes=list(dict.fromkeys(f"{from_film}/{sid}" for m in b.get("signature_moves") or [] for sid in m.get("scenes") or []))[:12])
        if (b.get("tempo") or {}).get("avg_shot_s"):
            p["motion"]["pace"] = 1.3 if b["tempo"]["avg_shot_s"] > 3.5 else 0.8 if b["tempo"]["avg_shot_s"] < 1.5 else 1
        if not md:
            moves = "".join(f"- **{m.get('name')}**: {m.get('description', '')}\n" for m in b.get("signature_moves") or [])
            body = (f"Started from the reference film {b.get('title', from_film)} (`{from_film}`): its look, to explore in our own films.\n\n"
                    + (f"## Motion\n\n{sig['motion']}\n\n" if sig.get("motion") else "") + (f"## Moves\n\n{moves}\n" if moves else ""))
    _save(slug, p)
    _write(os.path.join(_dir(slug), "PROFILE.md"), MD_INTRO + body)
    if is_default or not _own_default():   # a workspace's first profile of its own is its default
        set_default(slug)
    return get(slug)


def update(slug, patch):
    p = get(slug)
    _here(slug)
    for k in ("name", "about", "font", "type", "text_font"):
        if k in patch and patch[k] is not None:
            p[k] = str(patch[k]).strip() or (p[k] if k == "name" else "")
    for k in ("font_source", "text_font_source"):
        if patch.get(k) is not None:
            if patch[k] not in ("", *FONT_SOURCES):
                raise ValueError(f"{k} is local or google")
            p[k] = patch[k]
    if patch.get("palette") is not None:
        p["palette"] = _palette(patch["palette"])
    if patch.get("md") is not None:
        _write(os.path.join(_dir(slug), "PROFILE.md"), MD_INTRO + str(patch["md"]))
    if isinstance(patch.get("motion"), dict):
        set_motion(slug, patch["motion"], p)
    p["updated"] = now()
    _save(slug, p)
    return get(slug)


def set_motion(slug, changes, p=None):
    """Change a profile's motion: {base?, pace?, bounce?, ...}; a value of None or "base" goes back to the base's own."""
    own = p is not None
    p = p or get(slug)
    m = dict(p["motion"])
    if changes.get("from"):
        start = motion_start(changes["from"])
        m = {"base": start["base"], "from": changes["from"], **{k: start[k] for k in MOTION if k in start}}
        changes = {k: v for k, v in changes.items() if k != "from"}
    for k, v in changes.items():
        if k == "base":
            if v not in paths.PROFILES and not has_own_motion(v):
                raise ValueError(f"the base is one of {', '.join(base_names())}")
            m["base"] = v
            m.pop("from", None)
        elif k in MOTION:
            if v is None or v == "base" or v == "":
                m.pop(k, None)
                continue
            allowed = MOTION[k][0]
            if k in LISTS:
                names = [OLD.get(x.strip(), x.strip()) for x in (v if isinstance(v, list) else str(v).split(",")) if str(x).strip()]
                bad = [x for x in names if x not in LISTS[k]]
                if bad or not names:
                    raise ValueError(f"{k} takes one or more of {', '.join(LISTS[k])}" + (f"; not {', '.join(bad)}" if bad else ""))
                m[k] = _styles(k, names)
            else:
                try:
                    x = float(v)
                except (TypeError, ValueError):
                    raise ValueError(f"{k} is a number from {allowed[0]} to {allowed[1]}")
                if not allowed[0] <= x <= allowed[1]:
                    raise ValueError(f"{k} is a number from {allowed[0]} to {allowed[1]}")
                m[k] = x
        else:
            raise ValueError(f"motion has base, {', '.join(MOTION)}; not {k!r}")
    p["motion"] = m
    if not own:
        p["updated"] = now()
        _save(slug, p)
        return get(slug)
    return p


def saved_motions():
    try:
        d = paths.read_json(motions_file())
    except (OSError, ValueError):
        return {}
    return {k: {"name": str(v.get("name") or k), **_motion(v)} for k, v in (d.items() if isinstance(d, dict) else []) if SLUG.match(k) and isinstance(v, dict)}


def motions():
    """Every motion a profile can start from: the kit's and the project's motion profiles, then the ones saved here."""
    out = [{"slug": k, "name": k, "about": v, "kind": "kit" if k in KIT_MOTION else "project", "base": k} for k, v in paths.PROFILES.items()]
    out += [{"slug": k, "name": k, "about": b["feel"], "kind": "project", "base": k} for k, b in motion_bases().items() if k not in paths.PROFILES]
    return out + [{"slug": k, "kind": "saved", "about": "", **v} for k, v in saved_motions().items()]


def motion_start(name):
    if name in paths.PROFILES or has_own_motion(name):
        return {"base": name}
    m = saved_motions().get(name)
    if not m:
        raise ValueError(f"no motion called {name!r} (`{paths.CLI} profile motions` lists them)")
    return m


def save_motion(slug, name):
    """Keep a profile's motion as a starting point any profile can begin from."""
    p = get(slug)
    name = str(name or "").strip()
    key = slugify(name)
    if not key or key in paths.PROFILES:
        raise ValueError(f"{name!r} can't be a motion's name" + (" (the kit has one called that)" if key in paths.PROFILES else ""))
    d = paths.to_change(motions_file()) or {}   # (the file as it is, whatever else it holds)
    d[key] = {"name": name, **{k: v for k, v in p["motion"].items() if k != "from"}}
    _write(motions_file(), json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    return key


def remove_motion(key):
    d = paths.to_change(motions_file()) or {}
    if key not in d:
        raise ValueError(f"no saved motion called {key!r}")
    del d[key]
    _write(motions_file(), json.dumps(d, indent=1, ensure_ascii=False) + "\n")


# ---------- a profile's own motion, as data: profiles/<slug>/motion.json ----------
MOTION_JSON = "motion.json"
TS_PROFILES = os.path.join(paths.REMOTION, "src", "profiles.ts")


def has_own_motion(slug):
    """Does profile `slug` have a motion of its own (motion.json), so other profiles (and itself) can name it as a base?"""
    if not isinstance(slug, str) or not SLUG.match(slug):
        return False
    try:
        return os.path.isfile(os.path.join(_dir(slug), MOTION_JSON))
    except KeyError:
        return False


def motion_data(slug):
    """(profile `slug`'s own motion as data, what is wrong with it): (None, []) when it has none."""
    try:
        d = paths.read_json(os.path.join(_dir(slug), MOTION_JSON))
    except FileNotFoundError:
        return None, []
    except (OSError, ValueError) as e:
        return None, [f"{MOTION_JSON} isn't JSON this can read ({e})"]
    import hfmotion
    bad = hfmotion.check(d)
    return (None if bad else d), bad


def motion_bases():
    """{slug: the full motion profile} of every profile with a motion of its own, as hfmotion reads them (HyperFrames
    films); the Remotion kit gets the same data in profiles.generated.ts (GENERATED_MOTION). One that can't be read is
    left out, and `profile show` says why."""
    import hfmotion
    out = {}
    for p in every():
        d, _ = motion_data(p["slug"])
        if d:
            out[p["slug"]] = hfmotion.from_data(d, p["slug"])
    return out


def base_names():
    return list(dict.fromkeys([*paths.PROFILES, *(p["slug"] for p in every() if has_own_motion(p["slug"]))]))


def _register(slug, about):
    """Name a profile's own motion in spliced.json ("profiles"), so boards and the app offer it as a motion profile."""
    if slug in paths.PROFILES:
        return False
    import folders
    one = str(about or slug).strip().split("\n")[0][:160]

    def add(c):
        if c.get("profiles") is None:
            c["profiles"] = {}
        if not isinstance(c["profiles"], dict):
            raise paths.Unreadable(os.path.join(paths.ROOT, paths.MARKER))
        c["profiles"][slug] = one
    folders._write_config(add)
    paths.PROFILES[slug] = one
    return True


def motion_rows():
    """KIT_MOTION, and a row in the same shape for every profile with a motion of its own, read from its data, so the
    app previews it moving as it does (its entrance's curve and seconds, stagger, scene change, words and float)."""
    import hfmotion
    out = dict(KIT_MOTION)
    for slug, b in motion_bases().items():
        enter = b["roles"]["enter"]
        curve = enter.get("curve")
        bz = list(curve) if isinstance(curve, list) else list(hfmotion.CURVES[curve]) if curve in hfmotion.CURVES else KIT_MOTION["soft"]["curve"]
        out[slug] = {"pace": 1, "bounce": round(max(0.0, 1 - b["roles"]["ui"]["zeta"]), 3) if b["roles"]["ui"]["kind"] == "spring" else 0,
                     "stagger": b["stagger"], "transition": [OLD.get(b["viewChange"]["kind"], "cut")],
                     "text": ["grey-to-ink" if b["text"] == "greyToInk" else "sharpen"], "idle": b["idle"], "curve": bz,
                     "enter": hfmotion.seconds(enter)}
    return out


def import_motion(slug, src=None, entry=None, force=False, dry=False):
    """Bring a motion profile written as Remotion code (remotion/src/profiles.ts, or `src` in the project) across once,
    as profile `slug`'s own motion data, which both engines read. Never writes over motion.json without `force`.
    Returns {"data", "lost", "file", "entry", "written", "base_was", "registered"}; raises ValueError when something
    the data needs couldn't be read (nothing is written then)."""
    import tsprofile
    p = get(slug)
    path = paths.resolve(src) if src else TS_PROFILES
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        raise ValueError(f"no {paths.rel(path)} to bring a motion profile from" + ("" if src else f" (give the file with --from)"))
    have = tsprofile.names(text)
    if not entry:
        base = p["motion"]["base"]
        entry = next((x for x in (base, slug) if x in have and x not in KIT_MOTION), have[0] if len(have) == 1 else "")
        if not entry:
            raise ValueError(f"which of {paths.rel(path)}'s motion profiles? It has {', '.join(have) or 'none'}: give one with --entry")
    data, lost, missing = tsprofile.entry(text, entry, slug)
    if missing:
        raise ValueError(f"couldn't bring {entry!r} across, so nothing was written. What the data needs and couldn't read:\n  "
                         + "\n  ".join(missing + lost))
    dest = os.path.join(_own_dir(slug), MOTION_JSON)
    if has_own_motion(slug) and not force and not dry:
        raise ValueError(f"{slug} has a motion of its own already ({shown(dest)}): --force replaces it")
    data["imported"] = {"from": paths.rel(path), "entry": entry, "at": now()}
    out = {"data": data, "lost": lost, "file": paths.rel(path), "entry": entry, "written": None, "base_was": p["motion"]["base"], "registered": False}
    if dry:
        return out
    _here(slug)
    dest = os.path.join(_own_dir(slug), MOTION_JSON)
    _write(dest, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    out["written"] = shown(dest)
    out["registered"] = _register(slug, data.get("feel"))
    if p["motion"]["base"] != slug:
        p = get(slug)
        p["motion"] = {**{k: v for k, v in p["motion"].items() if k != "from"}, "base": slug}
        p["updated"] = now()
        _save(slug, p, code=False)
    write_code()
    return out


def import_lines(r):
    """What `profile motion import` says: the roles it brought, what it couldn't, and what to do with the old code."""
    import hfmotion
    d, slug = r["data"], r["data"]["name"]
    prof = hfmotion.from_data(d, slug)
    head = (f"Brought {r['entry']!r} across from {r['file']} into {r['written']}" if r["written"]
            else f"Would bring {r['entry']!r} across from {r['file']} (nothing written: --dry-run)") + ":"
    out = [head]
    for role in hfmotion.ROLES:
        v, spec = d["roles"][role], prof["roles"][role]
        what = (f"{v['curve'] if isinstance(v['curve'], str) else 'bezier ' + ', '.join(f'{x:g}' for x in v['curve'])} {v['seconds']:g}s" if "curve" in v
                else "spring " + ", ".join(f"{k} {x:g}" if not isinstance(x, str) else f"{k} {x}" for k, x in v["spring"].items())
                + f" (settles in {hfmotion.seconds(spec):g}s)")
        out.append(f"  {role:11} {what}")
    t = d.get("text") or {}
    out.append(f"  stagger {d['stagger']:g}s, scene change {d['viewChange']['kind']} {d['viewChange']['seconds']:g}s, idle {d['idle']:g}"
               + (f", words {t['style']}" + (f" (grey {t['grey']})" if t.get("grey") else "") if t else ""))
    out.append("Couldn't carry over:" + ("" if r["lost"] else " nothing, it is all data now."))
    out += [f"  - {x}" for x in r["lost"]]
    if r["written"]:
        out.append(f"Both engines read it now: a Remotion film's motion('{slug}') and a HyperFrames film made in {slug} move on the same curves and springs."
                   + (f" Its motion base was {r['base_was']}; it is its own now, with what it changes on top." if r["base_was"] not in (slug, r["entry"]) else "")
                   + (f" Named in spliced.json (\"profiles\"), so boards and the app offer it." if r["registered"] else ""))
        if r["entry"] == slug:
            out.append(f"{r['file']} still has {slug!r}: the data wins over it now, so delete that entry when you're ready, and change the motion in {r['written']}.")
        else:
            out.append(f"{r['file']}'s {r['entry']!r} is still Remotion code: a profile whose base is {r['entry']} still moves on it in Remotion films.")
    return out


SITE = ".site.md"   # a website Spliced read for a profile: <site>.site.md, its pictures beside it as "<site> logo.svg" ...
SITE_FILES = ("logo", "icon", "share", "first screen", "page")


def sources(slug):
    """What a profile was drafted from: [{file, name, kind, bytes}], project-relative paths. A website's read is kind "site"."""
    d = os.path.join(_dir(slug), "sources")
    if not os.path.isdir(d):
        return []
    kind = lambda n, e: "site" if n.endswith(SITE) else "video" if e in (".mp4", ".mov", ".m4v", ".webm") else \
        "image" if e in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg") else "document"
    return [{"file": paths.rel(os.path.join(d, n)), "name": n, "kind": kind(n, os.path.splitext(n)[1].lower()), "bytes": os.path.getsize(os.path.join(d, n))}
            for n in sorted(os.listdir(d)) if not n.startswith(".") and os.path.isfile(os.path.join(d, n))]


def digest_stamp(files):
    """A cheap fingerprint of a profile's sources (names, sizes, times): whether its digest looks current, unread."""
    import hashlib
    return hashlib.sha256("\n".join(f"{os.path.basename(f)}\t{os.path.getsize(f)}\t{int(os.path.getmtime(f))}" for f in files).encode()).hexdigest()[:16]


def digest_state(slug):
    """{state: none (no sources) | missing | stale | current, and what the digest holds}, without reading the sources."""
    d = _dir(slug)
    files = [os.path.join(d, "sources", x["name"]) for x in sources(slug)]
    if not files:
        return {"state": "none"}
    try:
        with open(os.path.join(d, "digest", "index.json")) as f:
            idx = json.load(f)
    except (OSError, ValueError):
        return {"state": "missing"}
    return {"state": "current" if idx.get("stamp") == digest_stamp(files) else "stale", "readme": f"{where(slug)}/digest/README.md",
            **{k: len(idx.get(k) or []) for k in ("images", "logos", "colours", "fonts", "products")}}


def _on_disk(slug):
    """A profile's name as its folder has it on disk, or None: what goes into a command is a name read from the
    store, never the words a request carried (those are checked by _slug, and must name a profile that is there)."""
    d = _dir(_slug(slug))
    parent, name = os.path.split(d)
    return next((x for x in os.listdir(parent) if x == name), None) if os.path.isdir(d) else None


def _digest_cmd(slug, fetch=False, force=False):
    name = _on_disk(slug)
    if not name:
        raise ValueError(f"there's no profile called {slug}")
    if not shutil.which("uv"):
        raise ValueError("digesting a profile's sources needs uv: https://docs.astral.sh/uv/getting-started/installation/")
    return starts.uv(paths.tool("digest"), name, *(["--fetch"] if fetch else []), *(["--force"] if force else []), root=paths.ROOT, at=paths.ROOT)


def digest(slug, fetch=False, force=False, quiet=False):
    """Digest a profile's sources into its digest/ (digest.py, in its own uv environment: PyMuPDF and Pillow). Only
    what changed is redone; --fetch is the one time it goes online. Returns the command's exit code."""
    get(slug)
    import subprocess
    r = subprocess.run(**_digest_cmd(slug, fetch, force), capture_output=quiet, text=True, timeout=3600)
    return r.returncode


def digest_later(slug):
    """Digest a profile's sources in the background (a source was just added); never fails the caller. Not while one is
    already running: a draft job digests again first when the sources changed since (digest.py's content hash)."""
    import subprocess
    try:
        slug = _slug(slug)
    except ValueError:
        return
    try:
        import fcntl
        with paths.adding(paths.inside(paths.profile_home(), ".cache", f"digest-{slug}.lock")) as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)   # the lock digest.build holds while it works
    except BlockingIOError:
        return
    except (OSError, ImportError):
        pass
    try:
        subprocess.Popen(**_digest_cmd(slug), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, ValueError):
        pass


def is_site(arg):
    """Whether something given to `profile draft` is a web address rather than a file: http(s)://, or a bare
    acme.com/about that is no file here."""
    arg = str(arg or "").strip()
    if re.match(r"^https?://", arg, re.I):
        return True
    if os.path.exists(os.path.expanduser(arg)) or os.path.splitext(arg.split("/")[0])[1].lower() in SOURCE_EXT:
        return False   # brand-book.pdf is a file, even where .pdf could be a domain
    return bool(re.match(r"^(([\w-]+\.)+[a-z]{2,}|localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?([/?#]\S*)?\Z", arg, re.I))   # acme.com, localhost:3000


def add_site(slug, url, progress=None):
    """Read a website into a profile's sources/ (website.py): <site>.site.md, what its page is made of, with its
    logo, icon, share picture, the pictures it shows and screenshots beside it. A site read again replaces its last
    read. Returns {site, url, files, missing}; a ValueError in a sentence when the page can't be read or the site
    turns Spliced away (saying what to drop in instead)."""
    get(slug)
    _here(slug)
    import website
    r = website.read(url, progress)
    d = os.path.join(_dir(slug), "sources")
    label = r["label"]
    if os.path.isdir(d):   # the last read of this site goes, only the files Spliced named for it
        for n in os.listdir(d):
            stem, ext = os.path.splitext(n)
            if n == label + SITE or (ext.lower() in {*website.IMAGE_EXT.values(), ".jpeg"} and (stem in {f"{label} {w}" for w in SITE_FILES}
                                                                                             or re.fullmatch(re.escape(label) + r" picture \d+", stem))):
                os.remove(os.path.join(d, n))
    saved = {what: add_source(slug, name, data) for what, name, data in r["files"]}
    md = add_source(slug, label + SITE, website.markdown(r, saved).encode())
    missing = ([] if r.get("logo") else ["their logo (an SVG or a large PNG)"]) + ([] if r.get("pictures") else ["product and lifestyle pictures"])
    return {"site": label, "url": r["final"], "files": [md, *saved.values()], "pictures": len(r.get("pictures") or []),
            "missing": (f"Spliced found no {' and no '.join(missing)} on {label}: drop them on the profile." if missing else "")}


def source_file(given):
    """Where a file given to `profile draft` really is. A person at their own terminal may give any; asked by an AI, it is a file of this
    project, a link by what it leads to. ValueError in a sentence that says what to do instead."""
    import person
    path, root = os.path.realpath(os.path.expanduser(given)), os.path.realpath(paths.ROOT)
    if person.at_keyboard() or not os.path.exists(path):   # (one that isn't there is said by who opens it)
        return path if os.path.exists(path) else os.path.expanduser(given)
    inside = path.startswith(root + os.sep)
    if not inside or re.search(r"/\.(env|git(/|$))", path[len(root):], re.I) or os.path.splitext(path)[1].lower() not in SOURCE_EXT:
        raise ValueError(f"{os.path.basename(given)} " + ("can't be a profile's source" if inside else "isn't in this project, and your AI can bring in only the project's own files")
                         + ". Nothing was brought in. Ask the person to put the brand book, logo or picture in the project, or to drop it on Profiles in the app.")
    return path


def add_source(slug, name, data):
    """Keep one file a profile is drafted from in its sources/: a safe name, a kind Spliced knows, never over another."""
    get(slug)
    _here(slug)
    base, ext = os.path.splitext(os.path.basename(str(name or "")))
    ext = ext.lower()
    if ext not in SOURCE_EXT:
        raise ValueError(f"{ext or 'a file with no extension'} can't be a profile's source: a PDF, an image, a film, a deck, text, or JSON or HTML")
    if len(data) > SOURCE_MAX:
        raise ValueError("that file is too big (under 400 MB, please)")
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "", base).strip(" .")[:80] or "source"
    d = os.path.join(_dir(slug), "sources")
    os.makedirs(d, exist_ok=True)
    out, n = paths.inside(d, stem + ext), 2
    while os.path.lexists(out):
        out, n = paths.inside(d, f"{stem} {n}{ext}"), n + 1
    with paths.writing(out, "wb") as f:
        f.write(data)
    return paths.rel(out)


def draft(slug, request=""):
    """Have the person's AI fill the profile in from its sources and its words, or make a change they asked for: an
    import job (importer.py), so it is worked like a film's breakdown (in the background, or by their own AI)."""
    p = get(slug)
    _here(slug)
    request = " ".join(str(request or "").split())
    if not (p["sources"] or p["md"].strip() or request):
        raise ValueError(f"{slug} has nothing to draft from: drop a brand book, logo, screenshots, a film or a website on it, or say what it should be")
    import importer
    return importer.add_profile_job(slug, request)


def colours_in(text):
    """The colours a text names, as a palette: every hex code, named by the word just before it ("ink `#0B152B`")."""
    out, seen = [], set()
    for m in re.finditer(r"([A-Za-z][\w-]{1,24})?[\s:=(`'\"]*(#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b)", text or ""):
        hx = m.group(2).upper()
        if hx in seen:
            continue
        seen.add(hx)
        name = (m.group(1) or "").strip("-")
        out.append({"hex": hx, **({"name": name} if name and name.lower() not in ("the", "and", "or", "on", "is", "a", "to", "sampled", "of") else {})})
    return out[:8]


def mark_drafted(slug):
    p = get(slug)
    p["drafted"] = now()
    p["updated"] = now()
    _save(slug, p)
    return get(slug)


_FONTS = [0.0, []]


def installed_fonts():
    """The font families on this machine (macOS: what Font Book has; Linux: fontconfig), asked once an hour at most."""
    import subprocess, time
    if _FONTS[1] and time.time() - _FONTS[0] < 3600:
        return _FONTS[1]
    out = []
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["osascript", "-l", "JavaScript", "-e",
                                'ObjC.import("AppKit"); JSON.stringify($.NSFontManager.sharedFontManager.availableFontFamilies.js.map(x => x.js))'],
                               capture_output=True, text=True, timeout=20)
            out = json.loads(r.stdout or "[]")
        elif shutil.which("fc-list"):
            r = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=20)
            out = [ln.split(",")[0].strip() for ln in r.stdout.splitlines() if ln.strip()]
    except (OSError, ValueError, subprocess.SubprocessError):
        out = []
    fams = sorted({f for f in out if f and not f.startswith(".")}, key=str.lower)
    _FONTS[:] = [time.time(), fams]
    return fams


def set_default(slug):
    """Make one profile the default, or none ("" or "none")."""
    if slug and slug != NONE:
        get(slug)
        _here(slug)
    for p in every():
        if p.get("away"):   # another checkout's profiles are its own: never written from here
            continue
        if p["default"] != (p["slug"] == slug):
            p["default"] = p["slug"] == slug
            _save(p["slug"], p, code=False)
    return default()


def learn(slug, text, source=""):
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("a rule needs some words")
    p = get(slug)
    if any(r["text"].lower() == text.lower() for r in p["rules"]):
        return p
    p["rules"].append({"text": text, **({"from": str(source)} if source else {}), "at": now()})
    p["updated"] = now()
    _save(slug, p)
    return get(slug)


def forget(slug, n):
    p = get(slug)
    n = int(n)
    if not 1 <= n <= len(p["rules"]):
        raise ValueError(f"{slug} has {len(p['rules'])} rules")
    p["rules"].pop(n - 1)
    p["updated"] = now()
    _save(slug, p)
    return get(slug)


def pin(slug, key, on=True):
    p = get(slug)
    key = str(key or "").strip()
    if not re.match(r"^[\w.-]+/[\w.-]+\Z", key):
        raise ValueError(f"{key!r} isn't a scene (film/sNN)")
    if on and key not in p["scenes"]:
        p["scenes"].append(key)
    elif not on and key in p["scenes"]:
        p["scenes"].remove(key)
    p["updated"] = now()
    _save(slug, p)
    return get(slug)


def remove(slug, by="someone"):
    """Take a profile out, to the project's trash (trash.py). The entry it became there."""
    import trash
    p = get(slug)
    if p.get("away"):
        raise ValueError(f"{slug} is kept in {p['away']['label']}, another workspace of this project: remove it there")
    home = paths.ROOT if p["local"] else paths.profile_home()   # kept beside the store it came from
    d, rest = _dir(slug), [x["slug"] for x in every() if x["slug"] != slug]
    e = trash.put("profile", slug, p["name"], [d], {"next": rest[0] if p["default"] and rest else ""}, by=by, root=home)
    write_code()
    if p["default"] and rest:
        set_default(rest[0])
    return e


def untrash(e, state):
    """A removed profile put back (trash.restore), and the default again when the person has chosen no other since."""
    import trash
    slug, after = _slug(e["name"]), e["data"].get("next")
    if (_is_profile(_own_dir(slug)) or any(p["slug"] == slug and not p.get("away") for p in every())) and not trash.carrying_on(e):
        raise trash.Refused(f"there is a profile called {slug} again, so the removed one stays in the trash. Remove the new one first, then restore this one")
    others = [p["slug"] for p in every() if p["default"] and not p.get("away")]
    back = os.path.join(paths.ROOT if e["root"] is None else e["root"], paths.LAYOUT["profiles"], slug)
    trash.put_back(e)
    path = os.path.join(back, "profile.json")
    try:
        with open(path) as f:
            j = json.load(f)
    except (OSError, ValueError):
        j = None
    was = bool(j and j.get("default"))
    if was:   # one default at a time: its own mark goes, and set_default gives it back below
        _write(path, json.dumps({**j, "default": False}, indent=1, ensure_ascii=False) + "\n")
    write_code()
    if was and (not others or others == [after]):
        set_default(slug)
    return {}


def take_in_house():
    """A project from before profiles: its brand (spliced.json) and remotion/docs/HOUSE.md become its first profile, the
    default. Only when it has no profiles yet and has one of the two; both files stay where they are. Returns the new
    profile, or None when there was nothing to do."""
    if every():
        return None
    house = ""
    if os.path.isfile(paths.HOUSE_MD):
        with open(paths.HOUSE_MD) as f:
            house = f.read()
    if not paths.BRAND and not house.strip():
        return None
    name = paths.BRAND or paths.NAME
    p = create(name, about=f"{name}'s own look: its brand, type and product.",
               md=house if house.strip() else f"How {name}'s films look and sound.\n", is_default=True)
    if colours_in(house):   # the colours its house rules name are its palette from the start
        p = update(p["slug"], {"palette": colours_in(house)})
    return p


# ---------- the profiles as code: remotion/src/profiles.generated.ts ----------
CODE = os.path.join(paths.REMOTION, "src", "profiles.generated.ts")
CODE_HEAD = ("// Generated by Spliced from the project's profiles (profiles/<slug>/profile.json and its digest): `spliced profile code`\n"
             "// writes it, and so does every change to a profile and `spliced kit update`. Don't edit it: it is written over.\n"
             "// Each entry is a profile's motion as data (its base and what it changes) and its tokens; the kit derives the motion\n"
             "// profile (src/lib/motion/derive.ts), so a film says motion('<profile>') and profileTokens('<profile>').\n"
             "// GENERATED_MOTION is each profile's own motion (profiles/<slug>/motion.json), as data: a base like the kit's, read\n"
             "// with the same formulas by Spliced's HyperFrames films (src/lib/motion/data.ts). Change it there, not here.\n")


def _camel(name):
    words = re.findall(r"[A-Za-z0-9]+", name)
    return (words[0].lower() + "".join(w[:1].upper() + w[1:].lower() for w in words[1:])) if words else ""


def _colors(palette):
    """The palette by name, camelCase (deep teal -> deepTeal); unnamed ones are color1, color2 ..."""
    out = {}
    for i, c in enumerate(palette, 1):
        key = _camel(c.get("name", "")) or f"color{i}"
        key = key if not key[0].isdigit() else "c" + key
        k, n = key, 2
        while k in out:
            k, n = f"{key}{n}", n + 1
        out[k] = c["hex"]
    return out


def logo_source(slug):
    """The first logo the profile's digest found: the SVG the digest cleaned into its own digest/logos/, or ""."""
    d = _dir(slug)
    try:
        with open(os.path.join(d, "digest", "index.json")) as f:
            logos = json.load(f).get("logos") or []
    except (OSError, ValueError):
        return ""
    src = os.path.join(d, logos[0]["path"]) if logos and isinstance(logos[0], dict) and isinstance(logos[0].get("path"), str) else ""
    # index.json is a file an agent can write: only an SVG the digest cleaned into its own logos/ is ever copied into a
    # film, never a path that leads elsewhere (the project's .env, the main checkout's, a file in the person's home)
    home = os.path.realpath(os.path.join(d, "digest", "logos")) + os.sep
    if not src or not os.path.realpath(src).startswith(home) or os.path.islink(src) or not src.lower().endswith(".svg"):
        return ""
    return src if os.path.isfile(src) else ""


def _logo(slug, copy=True):
    """The first logo the profile's digest found, copied to remotion/public/profiles/<slug>/: its staticFile path, or ""."""
    src = logo_source(slug)
    if not src or not os.path.isdir(paths.PUBLIC):
        return ""
    rel = f"profiles/{slug}/logo{os.path.splitext(src)[1]}"
    dst = os.path.join(paths.PUBLIC, *rel.split("/"))
    if not copy:
        return rel if os.path.isfile(dst) else ""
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
    return rel


def code_entry(p):
    """One profile as the generated file holds it: its motion as data, then its tokens."""
    e = {"name": p["name"], **({"about": p["about"]} if p["about"] else {}),
         "motion": {k: v for k, v in p["motion"].items() if k != "from"}}
    if p["palette"]:
        e["palette"] = p["palette"]
        e["colors"] = _colors(p["palette"])
    fonts = {role: {"family": fam, **({"source": src} if src else {})}
             for role, fam, src in (("headline", p["font"], p["font_source"]), ("text", p["text_font"], p["text_font_source"])) if fam}
    if fonts:
        e["fonts"] = fonts
    logo = _logo(p["slug"])
    if logo:
        e["logo"] = logo
    return e


def _used_here():
    """The profiles this checkout's films and boards are made in (storyboard.json and board `style`), and the default:
    another checkout's profile goes into the generated code only when something here uses it."""
    used = {default()}
    films = os.path.join(paths.REMOTION, "src", "films")
    for slug in os.listdir(films) if os.path.isdir(films) else []:
        try:
            used.add(str(paths.read_json(os.path.join(films, slug, "storyboard.json")).get("style") or ""))
        except (OSError, ValueError, AttributeError):
            pass
    try:
        used |= {str(b.get("style") or "") for b in (paths.read_json(paths.state_file()).get("boards") or {}).values() if isinstance(b, dict)}
    except (OSError, ValueError, AttributeError):
        pass
    return used - {"", NONE}


def code_text():
    """The file: one profile per block, one field per line (a diff shows what changed)."""
    j = lambda v: json.dumps(v, ensure_ascii=False)
    used = _used_here()
    ps = [p for p in sorted(every(), key=lambda p: p["slug"]) if not p.get("away") or p["slug"] in used]
    blocks = ["  " + j(p["slug"]) + ": {\n" + "".join(f"    {j(k)}: {j(v)},\n" for k, v in code_entry(p).items()) + "  },\n" for p in ps]
    motion = []
    for p in ps:
        d, _ = motion_data(p["slug"])
        if d:
            d = {k: v for k, v in d.items() if k in ("name", "feel", "roles", "stagger", "viewChange", "idle", "text")}
            body = "".join(f"      {j(r)}: {j(v)},\n" for r, v in d["roles"].items())
            motion.append("  " + j(p["slug"]) + ": {\n" + "".join(
                f"    {j(k)}: {{\n{body}    }},\n" if k == "roles" else f"    {j(k)}: {j(v)},\n" for k, v in d.items()) + "  },\n")
    return (CODE_HEAD + "export const GENERATED_PROFILES = {" + ("\n" + "".join(blocks) if blocks else "") + "};\n"
            + "export const GENERATED_MOTION = {" + ("\n" + "".join(motion) if motion else "") + "};\n")


def write_code(always=False):
    """Write the profiles as code into this project's remotion/src/ when it has one (the film kit is in), only when it
    changed. Returns the path when written, else None. Never fails a profile's save."""
    if not (always or os.path.isdir(os.path.dirname(CODE))):
        return None
    try:
        text = code_text()
        try:
            if paths.read_text(CODE) == text:
                return None
        except (OSError, ValueError):
            pass
        _write(CODE, text)
        return CODE
    except (OSError, ValueError, KeyError):
        return None


def motion_lines(m, slug=""):
    """A profile's motion as an agent builds with it: the base, then each thing the look changes."""
    base = m["base"]
    own, bad = motion_data(base) if has_own_motion(base) else (None, [])
    if own:
        where_ = f"{where(base)}/{MOTION_JSON}"
        out = [f"Base: `{base}`, " + ("this profile's own motion" if base == slug else "the profile's own motion") + f", as data ({where_}): "
               "both engines read it, so a Remotion film and a HyperFrames film move on the same curves and springs. "
               f"{own.get('feel') or ''}".rstrip()]
        for r, v in own["roles"].items():
            out.append(f"  - {r}: " + (f"{v['curve'] if isinstance(v['curve'], str) else 'bezier ' + str(v['curve'])} {v['seconds']:g}s" if "curve" in v
                                       else "spring " + json.dumps(v["spring"])) + (f" ({v['source']})" if v.get("source") else ""))
        out.append(f"  - stagger {own['stagger']:g}s, view change {own['viewChange']['kind']} {own['viewChange']['seconds']:g}s, idle {own['idle']:g}"
                   + (f", words {own['text']['style']}" if own.get("text") else ""))
        out.append(f"  To change it, edit {where_} (the shape is in the docs: Profiles, Motion as data); Spliced writes it into the film kit.")
    elif bad:
        out = [f"Base: `{base}`, but its {MOTION_JSON} can't be used, so films move as {paths.DEFAULT_PROFILE}: " + "; ".join(bad)]
    else:
        out = [f"Base: `{base}` ({paths.PROFILES.get(base, '')})."]
        if base not in KIT_MOTION and os.path.isfile(TS_PROFILES):
            out.append(f"`{base}` is Remotion code in remotion/src/profiles.ts, which a HyperFrames film can't read: "
                       f"`{paths.CLI} profile motion import {slug or '<profile>'}` brings it across once, as data both engines read.")
    changed = [k for k in MOTION if k in m]
    name = slug or "<profile>"
    if not changed:
        if own and base == name:
            return out + [f"Nothing changed on top: `const m = motion('{name}')` from lib/motion moves exactly as its {MOTION_JSON} says, and so does a HyperFrames film made in it."]
        return out + [f"Nothing changed from the base: motion('{name}') moves like motion('{base}')."]
    for k in changed:
        v = m[k]
        if k in LISTS:
            label = {"transition": "scene changes", "text": "words"}[k]
            out.append(f"- {label} ({MOTION[k][1]}):")
            for i, x in enumerate(v):
                what, kit, tag = LISTS[k][x]
                out.append(f"  - {x}{' (leads)' if i == 0 and len(v) > 1 else ''}: {what}; " + (f"in the kit: {kit}" if kit else f"no kit helper: build it in the film, and see the library's `{tag}` scenes"))
        else:
            out.append(f"- {k}: {v} ({MOTION[k][1]})")
    out.append(f"It is code already: `const m = motion('{name}')` from lib/motion. Spliced writes this profile into "
               "remotion/src/profiles.generated.ts whenever it changes, and the kit derives it from "
               f"`{base}`: every move's seconds times pace, the bounce on UI and emphasis, stagger and idle as above, and the "
               "view change and word style from the first ones the kit has a helper for. Use the other scene changes and word "
               "styles where a beat calls for them, so the film varies inside the look. "
               + ("A HyperFrames film made in it derives the same from the same data." if own else
                  f"To hand-tune it, add an entry named '{name}' to remotion/src/profiles.ts: it wins (a profile with motion data of its own moves on that instead)."))
    return out


def brief(slug):
    """A profile as an agent reads it before building in it: what `spliced profile show` prints."""
    p = get(slug)
    home = where(slug)
    lines = [f"# Profile: {p['name']}", "", f"{home}/{' · the default' if p['default'] else ''}"
             + (" · kept in this worktree only (`" + paths.CLI + f" profile move-home {slug}` moves it to the main checkout)" if p["local"]
                else " · the main checkout's: every worktree shares it, and edits land there" if os.path.isabs(home) else ""), ""]
    if p["about"]:
        lines += [p["about"], ""]
    if p["palette"]:
        lines += ["**Palette:** " + ", ".join(f"{c['hex']}{(' (' + c['name'] + ')') if c.get('name') else ''}" for c in p["palette"]), ""]
    face = lambda f, src: f"{f} ({'Google Fonts: load it with @remotion/google-fonts' if src == 'google' else 'installed on this Mac'})" if f else ""
    if p["font"] or p["text_font"] or p["type"]:
        lines += ["**Type:** " + "; ".join(x for x in (p["font"] and f"headlines in {face(p['font'], p['font_source'])}",
                                                         p["text_font"] and f"text in {face(p['text_font'], p['text_font_source'])}", p["type"]) if x), ""]
    lines += ["## Motion", "", *motion_lines(p["motion"], slug), ""]
    has = [f"its palette and `colors` by name ({', '.join(f'{k} {v}' for k, v in list(_colors(p['palette']).items())[:6])})" if p["palette"] else "",
           "its fonts" if p["font"] or p["text_font"] else "", "its logo (`logo`, a staticFile path)" if _logo(slug, copy=False) else ""]
    has = [x for x in has if x]
    if has:
        lines += [f"**In code:** `profileTokens('{slug}')` from lib/motion gives " + "; ".join(has)
                  + ". Use those, never copied hex codes or names, so the film follows the profile when it changes.", ""]
    if p["md"].strip():
        lines += [p["md"].strip(), ""]
    if p["rules"]:
        lines += ["## Rules learned while making films", ""] + [f"{i}. {r['text']}{(' (from ' + r['from'] + ')') if r.get('from') else ''}" for i, r in enumerate(p["rules"], 1)] + [""]
    if p["sources"]:
        lines += ["## What it was drafted from", "", ", ".join(f"`{agent_path(x['file'])}`" for x in p["sources"]), ""]
        st = digest_state(slug)
        lines += ["## Digest", ""]
        if st["state"] in ("current", "stale"):
            lines += [f"Spliced digested the sources into `{home}/digest/`. Read `digest/README.md` there first: every picture with its size, "
                      "kind (cutout, photo, backdrop) and subject box, a device's screen, the logos, colours, typefaces and products. A document's "
                      "text is in `digest/pages/`, its pages at a glance on one image in `digest/sheets/`. Use the digest's files as the film's "
                      "assets (copy them under remotion/public/) and don't open the sources themselves: a deck read page by page as pictures "
                      "costs tens of thousands of tokens."
                      + (f" The sources changed since it was made: `{paths.CLI} profile digest {slug}` brings it up to date." if st["state"] == "stale" else ""), ""]
        else:
            lines += [f"Not digested yet: run `{paths.CLI} profile digest {slug}`, then read `{home}/digest/README.md` instead of opening the sources.", ""]
    if p["scenes"]:
        lines += ["## Scenes that show the look", "", "Read each with `" + paths.CLI + " board scene <id>`: " + ", ".join(f"`{k}`" for k in p["scenes"]), ""]
    return "\n".join(lines).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list")
    x = sub.add_parser("show"); x.add_argument("profile")
    x = sub.add_parser("new"); x.add_argument("name"); x.add_argument("--motion")
    x.add_argument("--about", default=""); x.add_argument("--from-film"); x.add_argument("--default", action="store_true")
    x = sub.add_parser("set"); x.add_argument("profile")
    for f in ("name", "about", "font", "font-source", "text-font", "text-font-source", "type", "palette"):
        x.add_argument(f"--{f}")
    x = sub.add_parser("motion"); x.add_argument("profile"); x.add_argument("rest", nargs="?", help="motion import <profile>: the profile")
    x.add_argument("--base"); x.add_argument("--from", dest="start", help="a motion to start again from; with import, the file to read")
    x.add_argument("--entry", help="import: the motion profile's name in the file"); x.add_argument("--force", action="store_true")
    x.add_argument("--dry-run", action="store_true", help="import: say what it would bring, write nothing")
    for f in MOTION:
        x.add_argument(f"--{f}")
    sub.add_parser("motions")
    x = sub.add_parser("save-motion"); x.add_argument("profile"); x.add_argument("name")
    x = sub.add_parser("draft"); x.add_argument("profile"); x.add_argument("files", nargs="+", help="files, or websites (acme.com)")
    x = sub.add_parser("drafted"); x.add_argument("profile")
    x = sub.add_parser("ask"); x.add_argument("profile"); x.add_argument("request")
    x = sub.add_parser("default"); x.add_argument("profile")
    x = sub.add_parser("learn"); x.add_argument("profile"); x.add_argument("rule"); x.add_argument("--from", dest="source", default="")
    x = sub.add_parser("forget"); x.add_argument("profile"); x.add_argument("n", type=int)
    for name in ("pin", "unpin"):
        x = sub.add_parser(name); x.add_argument("profile"); x.add_argument("scene")
    x = sub.add_parser("remove"); x.add_argument("profile")
    x = sub.add_parser("move-home"); x.add_argument("profile")
    x = sub.add_parser("bring", help="copy a profile another workspace of this project keeps into this one")
    x.add_argument("profile"); x.add_argument("--from", dest="where", help="the workspace (its name or branch)")
    x.add_argument("--replace", action="store_true", help="replace this workspace's profile of the same name")
    sub.add_parser("code", help="write remotion/src/profiles.generated.ts now: every profile's motion and tokens, as code")
    x = sub.add_parser("digest", help="its sources digested into digest/; --fetch also downloads the image URLs they list, once each")
    x.add_argument("profile"); x.add_argument("--fetch", action="store_true"); x.add_argument("--force", action="store_true")
    sub.add_parser("setup", help="spliced setup's step: a project from before profiles gets its first one")
    a = ap.parse_args()
    try:
        if a.cmd in (None, "list"):
            ps = every()
            if not ps:
                print(f"No profiles yet. Make one: {paths.CLI} profile new \"<name>\" (or in the app: Profiles)")
                return
            for i, p in enumerate(ps):
                if p.get("away") and not any(q.get("away") for q in ps[:i]):
                    print(f"\nIn other workspaces of this project (a film here can be made in one; changing one brings it here first):")
                print(f"{'*' if p['default'] else ' '} {p['slug']:24} {p['name']:28} motion {p['motion']['base']:9} {len(p['rules'])} rules  {len(p['scenes'])} scenes"
                      + ("  (local: this worktree only)" if p["local"] else "") + (f"  in {p['away']['label']}" if p.get("away") else "")
                      + (f"  (newer in {p['newer_in']['label']}: `{paths.CLI} profile bring {p['slug']} --from {p['newer_in']['name']} --replace` takes it)" if p.get("newer_in") else ""))
            print(f"\n* the default: a brief starts in it. `{paths.CLI} profile show <profile>` before building in one.")
            if store() != LOCAL:
                print(f"Profiles live in the main checkout ({store()}): every worktree shares them, and edits land there.")
            if any(p["local"] for p in ps):
                print(f"A local one was made in this worktree before that: `{paths.CLI} profile move-home <profile>` moves it to the main checkout.")
            for x in shadowed():
                print(f"This worktree's own profiles/{x} is not used: the main checkout has a profile called {x} too. Both are kept.")
        elif a.cmd == "show":
            print(brief(a.profile), end="")
        elif a.cmd == "new":
            p = create(a.name, a.motion, a.about, a.from_film, is_default=a.default)
            print(f"Made the profile {p['slug']}{', the default' if p['default'] else ''}: profiles/{p['slug']}/PROFILE.md is its text.")
        elif a.cmd == "set":
            p = update(a.profile, {k: getattr(a, k) for k in ("name", "about", "font", "font_source", "text_font", "text_font_source", "type", "palette")})
            print(f"{p['slug']}: saved")
        elif a.cmd == "motion" and a.profile == "import" and a.rest:
            print("\n".join(import_lines(import_motion(a.rest, a.start, a.entry, a.force, a.dry_run))))
        elif a.cmd == "motion":
            if a.rest:
                sys.exit(f"`{paths.CLI} profile motion <profile>` changes a profile's motion; "
                         f"`{paths.CLI} profile motion import <profile>` brings one across from remotion/src/profiles.ts")
            ch = {k: getattr(a, k) for k in ("base", *MOTION) if getattr(a, k) is not None}
            if a.start:
                ch["from"] = a.start
            p = set_motion(a.profile, ch) if ch else get(a.profile)
            print("\n".join(motion_lines(p["motion"], p["slug"])))
        elif a.cmd == "motions":
            for m in motions():
                print(f"  {m['slug']:24} {m['kind']:8} " + (m["about"] if m["kind"] != "saved" else f"on {m['base']}: " + ", ".join(f"{k} {m[k]}" for k in MOTION if k in m)))
            print(f"\nStart a profile's motion from one: {paths.CLI} profile motion <profile> --from <motion>")
        elif a.cmd == "save-motion":
            print(f"Saved the motion {save_motion(a.profile, a.name)}: any profile can start from it now")
        elif a.cmd == "draft":
            files = {fp: source_file(fp) for fp in a.files if not is_site(fp)}   # (all of them, before anything is made)
            if not SLUG.match(a.profile) or not _read(a.profile):
                a.profile = create(a.profile)["slug"] if not _read(slugify(a.profile)) else slugify(a.profile)
            for fp in a.files:
                if is_site(fp):
                    r = add_site(a.profile, fp, progress=lambda m: print(f"  {m}...", flush=True))
                    print(f"  read {r['url']}: " + ", ".join(r["files"]))
                    if r["missing"]:
                        print(f"  {r['missing']}")
                    continue
                with open(files[fp], "rb") as f:
                    print(f"  {add_source(a.profile, os.path.basename(fp), f.read())}")
            try:   # digested now, so the agent that drafts it reads digest/README.md instead of the sources
                digest(a.profile)
            except (ValueError, OSError) as e:
                print(f"  (not digested: {e})")
            j = draft(a.profile)
            print(f"Drafting the profile {a.profile} from {len(sources(a.profile))} source(s): import {j['id']} ({j['status']}). `{paths.CLI} imports list` follows it.")
        elif a.cmd == "ask":
            j = draft(a.profile, a.request)
            print(f"Asked: import {j['id']} ({j['status']}). Your AI makes the change; `{paths.CLI} imports list` follows it.")
        elif a.cmd == "drafted":
            mark_drafted(a.profile)
            print(f"{a.profile}: drafted")
        elif a.cmd == "default":
            d = set_default("" if a.profile == NONE else a.profile)
            print(f"The default profile is {d}" if d else "No default profile: a brief starts with no profile, recreating its reference as it is")
        elif a.cmd == "learn":
            p = learn(a.profile, a.rule, a.source)
            print(f"{p['slug']}: {len(p['rules'])} rules")
        elif a.cmd == "forget":
            p = forget(a.profile, a.n)
            print(f"{p['slug']}: {len(p['rules'])} rules")
        elif a.cmd in ("pin", "unpin"):
            p = pin(a.profile, a.scene, a.cmd == "pin")
            print(f"{p['slug']}: {len(p['scenes'])} scenes")
        elif a.cmd == "remove":
            import asks
            if not asks.agreed([("profile", a.profile)]):   # (an AI's: a question for the person, in the app)
                return
            e = remove(a.profile, by=paths.env("BY", "claude"))
            print(f"{e['title']} is in the trash ({e['kept']}/). Put it back with: {paths.CLI} trash restore {e['name']}")
        elif a.cmd == "code":
            if not os.path.isdir(os.path.dirname(CODE)):
                sys.exit(f"No film kit in {paths.rel(paths.REMOTION)}/ yet: `{paths.CLI} kit install` puts it there, with this file")
            w = write_code(always=True)
            print(f"{'Wrote' if w else 'Already current:'} {paths.rel(CODE)} ({len(every())} profile{'' if len(every()) == 1 else 's'}): "
                  "motion('<profile>') and profileTokens('<profile>') in a film")
        elif a.cmd == "digest":
            sys.exit(digest(a.profile, a.fetch, a.force))
        elif a.cmd == "bring":
            if a.replace and _is_profile(_in(store(), _slug(a.profile))):   # (this workspace's own goes to the trash for it)
                import asks, person
                if not person.at_keyboard():
                    sys.exit(f"Spliced: --replace deletes this workspace's {a.profile}, and a delete waits for the person's yes. Nothing was changed. Ask with "
                             f"`{paths.CLI} delete profile:{a.profile}`, and bring the other one once they have said yes.")
                if not asks.agreed([("profile", a.profile)]):
                    return
            print(f"Brought {a.profile} into this workspace: {shown(bring(a.profile, a.where, a.replace))}. Commit it with this branch.")
        elif a.cmd == "move-home":
            print(f"Moved {a.profile} to the main checkout: {move_home(a.profile)}. Every worktree sees it now; commit it there.")
        elif a.cmd == "setup":
            p = take_in_house()
            print(f"Your house rules are now the profile {p['name']} (profiles/{p['slug']}/), the default. Profiles holds it, and any other looks you make."
                  if p else f"{len(every())} profile{'' if len(every()) == 1 else 's'}" if every() else "No profiles yet: make one in the app (Profiles) when you want one.")
    except (KeyError, ValueError) as e:
        sys.exit(str(e.args[0]) if e.args else str(e))
    except OSError as e:   # a file to draft from that isn't there, or can't be read
        sys.exit(f"Couldn't read {e.filename or 'it'}: {e.strerror or e}" + (" (for a website, give its address: acme.com)" if getattr(e, "filename", None) else ""))
    finally:
        for note in BROUGHT:
            print(note, file=sys.stderr)


if __name__ == "__main__":
    main()
