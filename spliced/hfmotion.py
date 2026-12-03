"""Motion for HyperFrames films: the film kit's motion profiles, as GSAP eases and durations.

The same vocabulary as the Remotion kit (kit/managed/src/lib/motion: spec.ts, derive.ts, profile.tsx), so a film
made in a profile moves the same whichever engine draws it. Film code never names a curve; it asks for a ROLE:

  enter       things arriving            exit        things leaving
  move        things moving across       ui          buttons, cards, rows, bars
  emphasis    the one thing to look at   camera      slow pushes on pictures and devices
  textReveal  words arriving

A profile maps every role to a tween (a curve and seconds) or a spring (natural frequency and damping), plus how
long between grouped items (stagger), how scenes change (viewChange), how words arrive (text) and how much held
things float (idle). A Spliced profile's motion is a base (soft, material, apple, splice) and what the look changes
about it (pace, bounce, stagger, transition, text, idle): `derive` turns it into a full profile, as derive.ts does.

`ease(spec)` gives the GSAP ease as a JavaScript expression over the small runtime RUNTIME_JS (one per film), and
the seconds the move takes, so every frame can be rendered on its own: nothing depends on callbacks or the clock.
"""
import math

FILM_STRETCH = 2   # M3's UI durations, slowed for film (material3.ts)
ROLES = ("enter", "exit", "move", "ui", "emphasis", "camera", "textReveal")

# cubic-bezier control points: Material 3's curves, the kit's own and Spliced's (spec.ts, material3.ts)
CURVES = {
    "standard": (0.2, 0, 0, 1), "standardAccelerate": (0.3, 0, 1, 1), "standardDecelerate": (0, 0, 0, 1),
    "emphasizedAccelerate": (0.3, 0, 0.8, 0.15), "emphasizedDecelerate": (0.05, 0.7, 0.1, 1),
    "glide": (0.32, 0, 0.12, 1),
    "spliceOut": (0.16, 1, 0.3, 1), "spliceInOut": (0.45, 0, 0.55, 1), "spliceUi": (0.3, 0, 0.2, 1), "spliceSink": (0.7, 0, 0.2, 1),
}
# M3 emphasized is a two-segment path, not one bezier
PATHS = {"emphasized": [[0, 0, 0.05, 0, 0.133333, 0.06, 0.166666, 0.4], [0.166666, 0.4, 0.208333, 0.82, 0.25, 1, 1, 1]]}
LAND = 0.2   # the kit's land: arrive 20% of the remaining way each frame


def tw(curve, seconds, source):
    return {"kind": "tween", "curve": curve, "seconds": seconds, "source": source}


def sp(omega, zeta, source):
    return {"kind": "spring", "omega": round(omega, 4), "zeta": round(zeta, 4), "source": source}


def apple(duration, bounce):
    """Apple's spring (duration, bounce) as natural frequency and damping ratio (apple.ts appleSpec)."""
    return 2 * math.pi / duration, (1 - bounce) if bounce >= 0 else 1 / (1 + bounce)


M3_SPRINGS = {"expressive": {"fastSpatial": (0.6, 800), "defaultSpatial": (0.8, 380), "slowSpatial": (0.8, 200)},
              "standard": {"fastSpatial": (0.9, 1400), "defaultSpatial": (0.9, 700), "slowSpatial": (0.9, 300)}}


def m3(token, scheme="expressive"):
    """A Material 3 spring token, slowed for film by lowering stiffness and keeping the damping ratio (material3.ts)."""
    zeta, stiffness = M3_SPRINGS[scheme][token]
    return math.sqrt(stiffness / FILM_STRETCH ** 2), zeta


BASES = {
    "soft": {"name": "soft", "feel": "Calm and precise: arrive fast, land soft, slow camera, never a bounce.",
             "roles": {"enter": tw("land", 0.6, "kit land"), "exit": tw("emphasizedAccelerate", 0.3, "M3 emphasized accelerate"),
                       "move": tw("land", 0.75, "kit land"), "ui": tw("land", 0.45, "kit land"), "emphasis": tw("land", 0.5, "kit land"),
                       "camera": tw("glide", 1.0, "kit glide"), "textReveal": tw("land", 0.5, "kit land, word sharpen")},
             "stagger": 0.1, "viewChange": {"kind": "cut", "seconds": 0}, "idle": 1, "text": "sharpen"},
    "material": {"name": "material", "feel": "Precise and editorial: emphasized curves, view changes along an axis.",
                 "roles": {"enter": tw("emphasizedDecelerate", 0.8, "M3 emphasized decelerate"), "exit": tw("emphasizedAccelerate", 0.4, "M3 emphasized accelerate"),
                           "move": tw("emphasized", 1.0, "M3 emphasized"), "ui": sp(*m3("defaultSpatial"), "M3 expressive default spatial"),
                           "emphasis": sp(*m3("fastSpatial"), "M3 expressive fast spatial"), "camera": tw("emphasized", 1.4, "M3 emphasized"),
                           "textReveal": tw("emphasizedDecelerate", 0.6, "M3 emphasized decelerate")},
                 "stagger": 0.05, "viewChange": {"kind": "sharedAxisZ", "seconds": 0.6}, "idle": 0, "text": "sharpen"},
    "apple": {"name": "apple", "feel": "Physical and friendly: springs everywhere, a small bounce on UI.",
              "roles": {"enter": sp(*apple(0.6, 0), "Apple smooth 0.6s"), "exit": tw("standardAccelerate", 0.3, "accelerate 0.3s"),
                        "move": sp(*apple(0.7, 0), "Apple smooth 0.7s"), "ui": sp(*apple(0.5, 0.15), "Apple snappy"),
                        "emphasis": sp(*apple(0.6, 0.3), "Apple bouncy 0.6s"), "camera": sp(*apple(1.1, 0), "Apple smooth 1.1s"),
                        "textReveal": sp(*apple(0.5, 0), "Apple smooth 0.5s")},
              "stagger": 0.06, "viewChange": {"kind": "sharedAxisX", "seconds": 0.6}, "idle": 0.6, "text": "sharpen"},
    "splice": {"name": "splice", "feel": "Spliced brand: crisp ease-out arrivals, ease-sink camera, sharpened words, no bounce.",
               "roles": {"enter": tw("spliceOut", 0.75, "Spliced ease-out 0.75s"), "exit": tw("emphasizedAccelerate", 0.3, "M3 emphasized accelerate"),
                         "move": tw("spliceOut", 0.85, "Spliced ease-out 0.85s"), "ui": tw("spliceUi", 0.4, "Spliced ease-ui 0.4s"),
                         "emphasis": tw("spliceSink", 0.9, "Spliced ease-sink 0.9s"), "camera": tw("spliceSink", 1.0, "Spliced ease-sink 1.0s"),
                         "textReveal": tw("spliceOut", 0.55, "Spliced ease-out 0.55s, word sharpen")},
               "stagger": 0.07, "viewChange": {"kind": "blurThrough", "seconds": 0.5}, "idle": 0.3, "text": "sharpen"},
}
TRANSITIONS = {"cut": "cut", "cut-on-beat": "cut", "blur": "blurThrough", "fade": "fadeThrough", "slide": "sharedAxisX", "push-in": "sharedAxisZ"}
TEXT_STYLES = {"sharpen": "sharpen", "grey-to-ink": "greyToInk", "typewriter": "typewriter"}
BOUNCY = ("ui", "emphasis")


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def derive(motion=None, base=None):
    """A full profile from a Spliced profile's motion ({"base": "soft", "pace": 1.2, "bounce": 0.15, ...}), as derive.ts:
    pace scales every move, bounce makes UI and emphasis overshoot (a tween there becomes a spring of the same length),
    stagger and idle as given, the first scene change and word style the kit draws."""
    m = dict(motion or {})
    asked = base or m.get("base") or "soft"
    b = BASES.get(asked) or BASES["soft"]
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
            **({"unknown_base": asked} if asked not in BASES else {})}


def unknown_note(p):
    """What to say when a profile's motion names a base HyperFrames films don't have (a project's own motion profile,
    written as Remotion code in remotion/src/profiles.ts): it moves as soft, and the person should know."""
    if not p.get("unknown_base"):
        return ""
    return (f"motion base {p['unknown_base']!r} isn't one HyperFrames films have ({', '.join(BASES)}), so it moves as soft. "
            "A project's own motion profile is Remotion code (remotion/src/profiles.ts) that a HyperFrames film can't read: "
            "give the film the nearest base in film.json (\"motion\": {\"base\": ...}) and what it changes.")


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


def ease(spec):
    """(the GSAP ease as a JavaScript expression over RUNTIME_JS, the seconds it takes)."""
    if spec["kind"] == "spring":
        d = settle(spec["omega"], spec["zeta"])
        return f"E.sp({spec['omega']:g},{spec['zeta']:g},{d:g})", d
    c = spec["curve"]
    if c == "land":
        return f"E.land({LAND:g})", spec["seconds"]
    if c in PATHS:
        return f"E.path({PATHS[c]})".replace(" ", ""), spec["seconds"]
    x1, y1, x2, y2 = CURVES.get(c, CURVES["standard"])
    return f"E.bz({x1:g},{y1:g},{x2:g},{y2:g})", spec["seconds"]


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
