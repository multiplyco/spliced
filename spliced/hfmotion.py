"""Motion for HyperFrames films: the film kit's motion profiles, as GSAP eases and durations.

The same vocabulary and the same data as the Remotion kit (kit/managed/src/lib/motion: spec.ts, data.ts, derive.ts,
profile.tsx), so a film made in a profile moves the same whichever engine draws it. Film code never names a curve; it
asks for a ROLE:

  enter       things arriving            exit        things leaving
  move        things moving across       ui          buttons, cards, rows, bars
  emphasis    the one thing to look at   camera      slow pushes on pictures and devices
  textReveal  words arriving

A motion profile maps every role to a tween (a curve and seconds) or a spring (natural frequency and damping), plus
how long between grouped items (stagger), how scenes change (viewChange), how words arrive (text) and how much held
things float (idle). It is data: the kit's own four in kit/managed/src/lib/motion/kit-profiles.json, a project's own in
profiles/<slug>/motion.json (profiles.motion_data), both in the shape `check` holds them to (docs/profiles.md, "Motion
as data"). `from_data` reads one with the formulas data.ts uses, so both engines get the same curves and springs.

A Spliced profile's motion is a base (soft, material, apple, splice, or a profile with a motion of its own) and what
the look changes about it (pace, bounce, stagger, transition, text, idle): `derive` turns it into a full profile, as
derive.ts does.

`ease(spec)` gives the GSAP ease as a JavaScript expression over the small runtime RUNTIME_JS (one per film), and
the seconds the move takes, so every frame can be rendered on its own: nothing depends on callbacks or the clock.
"""
import json, math, os, re

FILM_STRETCH = 2   # M3's UI durations, slowed for film (material3.ts)
ROLES = ("enter", "exit", "move", "ui", "emphasis", "camera", "textReveal")
# the package's own copy of the kit (kit.py MANAGED), found from this file: it is the package's, not a project's
KIT_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit", "managed", "src", "lib", "motion", "kit-profiles.json")

# cubic-bezier control points: Material 3's curves, the kit's own and Spliced's (spec.ts, material3.ts)
CURVES = {
    "standard": (0.2, 0, 0, 1), "standardAccelerate": (0.3, 0, 1, 1), "standardDecelerate": (0, 0, 0, 1),
    "emphasizedAccelerate": (0.3, 0, 0.8, 0.15), "emphasizedDecelerate": (0.05, 0.7, 0.1, 1),
    "legacy": (0.4, 0, 0.2, 1), "legacyAccelerate": (0.4, 0, 1, 1), "legacyDecelerate": (0, 0, 0.2, 1), "linear": (0, 0, 1, 1),
    "glide": (0.32, 0, 0.12, 1),
    "spliceOut": (0.16, 1, 0.3, 1), "spliceInOut": (0.45, 0, 0.55, 1), "spliceUi": (0.3, 0, 0.2, 1), "spliceSink": (0.7, 0, 0.2, 1),
}
# M3 emphasized is a two-segment path, not one bezier
PATHS = {"emphasized": [[0, 0, 0.05, 0, 0.133333, 0.06, 0.166666, 0.4], [0.166666, 0.4, 0.208333, 0.82, 0.25, 1, 1, 1]]}
LAND = 0.2   # the kit's land: arrive 20% of the remaining way each frame
CURVE_NAMES = (*CURVES, *PATHS, "land")
VIEW_CHANGES = ("cut", "sharedAxisX", "sharedAxisY", "sharedAxisZ", "fadeThrough", "blurThrough")


def tw(curve, seconds, source):
    """A tween: a curve by name (or four bezier values) for so many seconds."""
    return {"kind": "tween", "curve": list(curve) if isinstance(curve, (list, tuple)) else curve, "seconds": seconds, "source": source}


def sp(omega, zeta, source):
    return {"kind": "spring", "omega": omega, "zeta": zeta, "source": source}


def apple(duration, bounce):
    """Apple's spring (duration, bounce) as natural frequency and damping ratio (apple.ts appleSpec)."""
    return 2 * math.pi / duration, (1 - bounce) if bounce >= 0 else 1 / (1 + bounce)


M3_SPRINGS = {"expressive": {"fastSpatial": (0.6, 800), "defaultSpatial": (0.8, 380), "slowSpatial": (0.8, 200),
                             "fastEffects": (1, 3800), "defaultEffects": (1, 1600), "slowEffects": (1, 800)},
              "standard": {"fastSpatial": (0.9, 1400), "defaultSpatial": (0.9, 700), "slowSpatial": (0.9, 300),
                           "fastEffects": (1, 3800), "defaultEffects": (1, 1600), "slowEffects": (1, 800)}}


def m3(token, scheme="expressive"):
    """A Material 3 spring token, slowed for film by lowering stiffness and keeping the damping ratio (material3.ts)."""
    zeta, stiffness = M3_SPRINGS[scheme if scheme in M3_SPRINGS else "expressive"].get(token, M3_SPRINGS["expressive"]["defaultSpatial"])
    return math.sqrt(stiffness * (1 / FILM_STRETCH) * (1 / FILM_STRETCH)), zeta


# ---------- motion as data ----------
def _n(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


SPRING_FORMS = ({"duration", "bounce"}, {"duration"}, {"stiffness", "damping", "mass"}, {"stiffness", "damping"},
                {"stiffness", "dampingRatio"}, {"m3", "scheme"}, {"m3"}, {"omega", "zeta"})


def spring_of(s):
    """A spring in any of the forms data.ts springFromData reads, as (natural frequency, damping ratio)."""
    if "omega" in s:
        return float(s["omega"]), float(s["zeta"])
    if "m3" in s:
        return m3(s["m3"], s.get("scheme") or "expressive")
    if "duration" in s:
        return apple(float(s["duration"]), float(s.get("bounce") or 0))
    if "dampingRatio" in s:
        return math.sqrt(float(s["stiffness"])), float(s["dampingRatio"])
    k, c, mass = float(s["stiffness"]), float(s["damping"]), float(s.get("mass") or 1)
    return math.sqrt(k / mass), c / (2 * math.sqrt(k * mass))


def _check_spring(where, s, out):
    if not isinstance(s, dict) or set(s) not in SPRING_FORMS:
        out.append(f"{where}.spring is one of {{duration, bounce}}, {{stiffness, damping, mass}}, {{stiffness, dampingRatio}}, {{m3, scheme}} or {{omega, zeta}}")
        return
    for k, v in s.items():
        if k == "m3":
            if v not in M3_SPRINGS["expressive"]:
                out.append(f"{where}.spring.m3 is one of {', '.join(M3_SPRINGS['expressive'])}")
        elif k == "scheme":
            if v not in M3_SPRINGS:
                out.append(f"{where}.spring.scheme is expressive or standard")
        elif k == "bounce":
            if not (_n(v) and -0.9 <= v <= 0.9):
                out.append(f"{where}.spring.bounce is a number from -0.9 to 0.9")
        elif k in ("zeta", "dampingRatio", "damping"):
            if not (_n(v) and 0 < v <= 1000):
                out.append(f"{where}.spring.{k} is a number above 0")
        elif not (_n(v) and 0 < v <= 100000):
            out.append(f"{where}.spring.{k} is a number above 0")


def check(d):
    """What is wrong with a motion profile as data, in sentences (none: it is good)."""
    out = []
    if not isinstance(d, dict):
        return ["a motion profile is an object: {name, feel, roles, stagger, viewChange, idle, text}"]
    extra = set(d) - {"name", "feel", "roles", "stagger", "viewChange", "idle", "text", "imported"}
    if extra:
        out.append(f"a motion profile has name, feel, roles, stagger, viewChange, idle and text; not {', '.join(sorted(extra))}")
    for k in ("name", "feel"):
        if k in d and not isinstance(d[k], str):
            out.append(f"{k} is text")
    roles = d.get("roles")
    if not isinstance(roles, dict):
        out.append("roles is an object with " + ", ".join(ROLES))
        roles = {}
    for r in ROLES:
        if r not in roles:
            out.append(f"roles.{r} is missing")
    for r, v in roles.items():
        where = f"roles.{r}"
        if r not in ROLES:
            out.append(f"{where}: the roles are {', '.join(ROLES)}")
            continue
        if not isinstance(v, dict) or not (("curve" in v) ^ ("spring" in v)):
            out.append(f"{where} is a tween {{curve, seconds}} or a spring {{spring}}")
            continue
        if set(v) - {"curve", "seconds", "spring", "source"}:
            out.append(f"{where} has curve and seconds, or spring; and a source")
        if "source" in v and not isinstance(v["source"], str):
            out.append(f"{where}.source is text")
        if "spring" in v:
            _check_spring(where, v["spring"], out)
            continue
        c = v["curve"]
        if isinstance(c, list):
            if not (len(c) == 4 and all(_n(x) for x in c) and 0 <= c[0] <= 1 and 0 <= c[2] <= 1 and all(-5 <= x <= 5 for x in c)):
                out.append(f"{where}.curve as numbers is a cubic-bezier: four numbers, the first and third from 0 to 1")
        elif c not in CURVE_NAMES:
            out.append(f"{where}.curve is one of {', '.join(CURVE_NAMES)}, or four bezier numbers")
        if not (_n(v.get("seconds")) and 0 < v["seconds"] <= 20):
            out.append(f"{where}.seconds is a number above 0")
    if not (_n(d.get("stagger")) and 0 <= d["stagger"] <= 5):
        out.append("stagger is the seconds between grouped items, from 0 to 5")
    vc = d.get("viewChange")
    if not (isinstance(vc, dict) and vc.get("kind") in VIEW_CHANGES and _n(vc.get("seconds")) and 0 <= vc["seconds"] <= 10 and set(vc) <= {"kind", "seconds"}):
        out.append(f"viewChange is {{kind, seconds}}, kind one of {', '.join(VIEW_CHANGES)}")
    if not (_n(d.get("idle")) and 0 <= d["idle"] <= 10):
        out.append("idle is how much held things float, a number from 0")
    t = d.get("text")
    if t is not None and not (isinstance(t, dict) and t.get("style") in ("sharpen", "greyToInk") and set(t) <= {"style", "grey"}
                              and (t.get("grey") is None or (isinstance(t["grey"], str) and re.fullmatch(r"#[0-9a-fA-F]{6}", t["grey"])))):
        out.append("text is {style: sharpen | greyToInk, grey: \"#rrggbb\"}")
    return out


def role_of(v):
    """One role's data as a tween or a spring (data.ts roleFromData)."""
    if "spring" in v:
        return sp(*spring_of(v["spring"]), v.get("source") or "")
    return tw(v["curve"], float(v["seconds"]), v.get("source") or "")


def from_data(d, name=None):
    """A whole motion profile from its data (data.ts profileFromData). Raises ValueError with what is wrong."""
    bad = check(d)
    if bad:
        raise ValueError("; ".join(bad))
    t = d.get("text") or {}
    return {"name": name or d.get("name") or "", "feel": d.get("feel") or "", "roles": {r: role_of(d["roles"][r]) for r in ROLES},
            "stagger": d["stagger"], "viewChange": {"kind": d["viewChange"]["kind"], "seconds": d["viewChange"]["seconds"]},
            "idle": d["idle"], "text": "greyToInk" if t.get("style") == "greyToInk" else "sharpen", **({"grey": t["grey"]} if t.get("grey") else {})}


def _kit():
    with open(KIT_DATA, encoding="utf-8") as f:
        return {k: from_data(v, k) for k, v in json.load(f).items()}


BASES = _kit()   # the kit's own: soft, material, apple, splice


def bases():
    """Every base a film's motion can name: the kit's, then the project's profiles that have a motion of their own."""
    try:
        import profiles
        own = profiles.motion_bases()
    except Exception:   # no project here, or one whose profiles can't be read: the kit's alone
        own = {}
    return {**BASES, **own}


TRANSITIONS = {"cut": "cut", "cut-on-beat": "cut", "blur": "blurThrough", "fade": "fadeThrough", "slide": "sharedAxisX", "push-in": "sharedAxisZ"}
TEXT_STYLES = {"sharpen": "sharpen", "grey-to-ink": "greyToInk", "typewriter": "typewriter"}
BOUNCY = ("ui", "emphasis")


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def derive(motion=None, base=None, known=None):
    """A full profile from a Spliced profile's motion ({"base": "soft", "pace": 1.2, "bounce": 0.15, ...}), as derive.ts:
    pace scales every move, bounce makes UI and emphasis overshoot (a tween there becomes a spring of the same length),
    stagger and idle as given, the first scene change and word style the kit draws. The base is the kit's or a profile's
    own motion (`known`, else bases())."""
    m = dict(motion or {})
    asked = base or m.get("base") or "soft"
    known = bases() if known is None else known
    b = known.get(asked) or BASES["soft"]
    pace = float(m["pace"]) if _num(m.get("pace"), 0.2, 5) else 1.0
    bounce = float(m["bounce"]) if _num(m.get("bounce"), 0, 0.9) else None
    roles = {}
    for r, s in b["roles"].items():
        bo = bounce if r in BOUNCY else None
        note = s["source"] + (f" x{pace:g}" if pace != 1 else "") + (f", bounce {bo:g}" if bo is not None else "")
        if s["kind"] == "tween":
            raw = s["seconds"] * pace
            roles[r] = sp(2 * math.pi / raw, 1 - bo, note + " (as a spring)") if bo else {**s, "seconds": round(raw, 3), "source": note}
        else:
            roles[r] = sp(s["omega"] / pace, (1 - bo) if bo is not None else s["zeta"], note)
    kind = next((TRANSITIONS[t] for t in (m.get("transition") or []) if t in TRANSITIONS), b["viewChange"]["kind"])
    text = next((TEXT_STYLES[t] for t in (m.get("text") or []) if t in TEXT_STYLES), b.get("text", "sharpen"))
    return {"name": b["name"], "feel": b["feel"], "roles": roles,
            "stagger": float(m["stagger"]) if _num(m.get("stagger"), 0, 1) else b["stagger"],
            "viewChange": {"kind": kind, "seconds": 0 if kind == "cut" else round((b["viewChange"]["seconds"] or 0.6) * pace, 3)},
            "idle": float(m["idle"]) if _num(m.get("idle"), 0, 3) else b["idle"], "text": text,
            **({"grey": b["grey"]} if b.get("grey") else {}), **({"unknown_base": asked} if asked not in known else {})}


def unknown_note(p):
    """What to say when a profile's motion names a base HyperFrames films don't have (a project's own motion profile,
    still only Remotion code in remotion/src/profiles.ts): it moves as soft, and the person should know how to fix it."""
    if not p.get("unknown_base"):
        return ""
    import paths
    return (f"motion base {p['unknown_base']!r} isn't one HyperFrames films have ({', '.join(bases())}), so it moves as soft. "
            "If it is the project's own motion profile in remotion/src/profiles.ts, bring it across once as data both engines read: "
            f"`{paths.CLI} profile motion import <profile>`. Or give the film the nearest base in film.json "
            "(\"motion\": {\"base\": ...}) and what it changes.")


def spring_step(s, omega, zeta):
    """Position of a spring released at rest from 0 towards 1, s seconds later (spring.ts springStep)."""
    if s <= 0:
        return 0.0
    if zeta < 1:
        wd = omega * math.sqrt(1 - zeta * zeta)
        return 1 - math.exp(-zeta * omega * s) * (math.cos(wd * s) + (zeta * omega / wd) * math.sin(wd * s))
    if zeta == 1:
        return 1 - math.exp(-omega * s) * (1 + omega * s)
    r = math.sqrt(zeta * zeta - 1)
    r1, r2 = -omega * (zeta - r), -omega * (zeta + r)
    return 1 + (r2 * math.exp(r1 * s) - r1 * math.exp(r2 * s)) / (r1 - r2)


def settle(omega, zeta, eps=0.002):
    """Seconds until the spring stays within eps of its target: how long the tween that plays it lasts. The ease scales
    the spring by what it reached by then (E.sp), so the tween ends on its target without a step on its last frame."""
    last, s = 0.0, 0.0
    while s < 8:
        if abs(1 - spring_step(s, omega, zeta)) > eps:
            last = s
        s += 1 / 240
    return round(max(0.2, math.ceil(last * 100) / 100), 2)


def seconds(spec):
    return spec["seconds"] if spec["kind"] == "tween" else settle(spec["omega"], spec["zeta"])


def _f(x):
    return f"{x:.12g}"


def ease(spec):
    """(the GSAP ease as a JavaScript expression over RUNTIME_JS, the seconds it takes)."""
    if spec["kind"] == "spring":
        d = settle(spec["omega"], spec["zeta"])
        return f"E.sp({_f(spec['omega'])},{_f(spec['zeta'])},{d:g})", d
    c = spec["curve"]
    if c == "land":
        return f"E.land({LAND:g})", spec["seconds"]
    if isinstance(c, str) and c in PATHS:
        return f"E.path({PATHS[c]})".replace(" ", ""), spec["seconds"]
    x1, y1, x2, y2 = c if isinstance(c, (list, tuple)) else CURVES.get(c, CURVES["standard"])
    return f"E.bz({_f(x1)},{_f(y1)},{_f(x2)},{_f(y2)})", spec["seconds"]


# The eases as plain functions of progress (0..1), so GSAP plays exactly the curve or spring the profile names. A spring
# never quite arrives, and its tween stops where it is within 0.2% (settle): sp divides by where it is then, so the last
# frame of the tween lands on the target instead of stepping onto it (within 0.2% of the kit's spring throughout).
RUNTIME_JS = """const E = (() => {
  const cub = (a, b, c, d, s) => { const u = 1 - s; return u * u * u * a + 3 * u * u * s * b + 3 * u * s * s * c + s * s * s * d; };
  const solve = (x0, x1, x2, x3, y0, y1, y2, y3, x) => { let lo = 0, hi = 1; for (let i = 0; i < 32; i++) { const m = (lo + hi) / 2; if (cub(x0, x1, x2, x3, m) < x) lo = m; else hi = m; } return cub(y0, y1, y2, y3, (lo + hi) / 2); };
  const bz = (x1, y1, x2, y2) => (x) => x <= 0 ? 0 : x >= 1 ? 1 : solve(0, x1, x2, 1, 0, y1, y2, 1, x);
  const path = (segs) => (x) => { if (x <= 0) return 0; if (x >= 1) return 1; const g = segs.find((s) => x <= s[6]) || segs[segs.length - 1]; return solve(g[0], g[2], g[4], g[6], g[1], g[3], g[5], g[7], x); };
  const land = (rate) => (x) => x <= 0 ? 0 : x >= 1 ? 1 : (1 - Math.pow(1 - rate, x * 30)) / (1 - Math.pow(1 - rate, 30));
  const step = (s, w, z) => { if (s <= 0) return 0; if (z < 1) { const wd = w * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w * s) * (Math.cos(wd * s) + (z * w / wd) * Math.sin(wd * s)); } if (z === 1) return 1 - Math.exp(-w * s) * (1 + w * s); const r = Math.sqrt(z * z - 1), r1 = -w * (z - r), r2 = -w * (z + r); return 1 + (r2 * Math.exp(r1 * s) - r1 * Math.exp(r2 * s)) / (r1 - r2); };
  const sp = (w, z, d) => { const end = step(d, w, z); return (x) => x >= 1 ? 1 : step(x * d, w, z) / end; };
  return { bz, path, land, sp };
})();"""


def describe(p):
    """One line per role, for `spliced film scenes --profile` and the agent."""
    out = [f"{p['name']}: {p['feel']}"]
    for r in ROLES:
        s = p["roles"][r]
        out.append(f"  {r}: {seconds(s):g}s, {s['source']}")
    out.append(f"  stagger {p['stagger']:g}s, scene change {p['viewChange']['kind']} {p['viewChange']['seconds']:g}s, "
               f"words {p['text']}, idle {p['idle']:g}")
    if p.get("unknown_base"):
        out.append("  " + unknown_note(p))
    return "\n".join(out)
