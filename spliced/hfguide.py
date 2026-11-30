"""What an agent reads on demand while making a HyperFrames film: one short section per topic, never a whole manual.

`spliced film guide` lists the topics; `spliced film guide <topic>` prints one. The make-film-hf skill is the start;
this is the rest, a few hundred words at a time, so a session's context stays small.

  scenes               every scene type, its fields, the moves (what `film scenes` prints)
  scene <type>         one scene type: its fields, limits, and an example to copy
  edits                the edits `film edit` takes
  motion [<profile>]   how the film moves: the motion profiles, or one profile's moves role by role
  variables            one film, many videos: {{variables}} and batch renders
  theme                the film's colours and typefaces
  check                what `film check` findings mean, and the edit that fixes each
  craft [<section>]    the film kit's craft (CRAFT.md), section by section
  sound [<section>]    the film kit's sound (SOUND.md), section by section
"""
import json
import os
import re

import hf
import hfmotion

KIT_DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit", "managed", "docs")

EXAMPLES = {
    "title": {"id": "open", "type": "title", "dur": 3, "kicker": "For {{merchant}}", "title": "Checkout, done", "subtitle": "Acme Pay in thirty seconds"},
    "text": {"id": "why", "type": "text", "dur": 3.5, "heading": "Queues cost sales", "body": "One in five shoppers leaves a line longer than four people."},
    "stat": {"id": "fast", "type": "stat", "dur": 3, "value": 42, "suffix": "%", "label": "faster checkout"},
    "list": {"id": "how", "type": "list", "dur": 3.5, "heading": "Three taps to paid", "items": ["Scan", "Confirm", "Done"]},
    "quote": {"id": "say", "type": "quote", "dur": 3.5, "quote": "Our queue disappeared overnight.", "by": "Head of Retail, Globex"},
    "media": {"id": "store", "type": "media", "dur": 2.5, "src": "assets/store.jpg", "caption": "In the store", "fit": "framed"},
    "split": {"id": "counter", "type": "split", "dur": 3, "heading": "Built for counters", "body": "Works with the hardware you have.", "src": "assets/counter.jpg", "side": "right"},
    "device": {"id": "app", "type": "device", "dur": 3.5, "src": "assets/dashboard.png", "frame": "browser", "url": "pay.acme.example", "heading": "One screen, every payment"},
    "logo": {"id": "mark", "type": "logo", "dur": 2.5, "name": "Acme Pay", "tagline": "Payments that get out of the way"},
    "compare": {"id": "vs", "type": "compare", "dur": 3.5, "heading": "Before and after", "left_title": "Today", "left": ["Queues", "Paper receipts"],
                "right_title": "With Acme", "right": ["No queue", "Instant receipts"]},
    "chart": {"id": "growth", "type": "chart", "dur": 3.5, "heading": "Payments per hour", "bars": [{"label": "Cash", "value": 40}, {"label": "Acme", "value": 120}]},
    "endcard": {"id": "end", "type": "endcard", "dur": 3, "title": "Try it at {{merchant}}", "cta": "Start free", "url": "acme.example"},
    "html": {"id": "own", "type": "html", "dur": 4, "src": "compositions/own.html"},
}
NOTES = {
    "stat": "value may be a {{number variable}}; decimals follow the value unless set. Hold it at least 2.5 s so the count lands and is read.",
    "media": "fit: cover (full frame), contain, framed (a card with a shadow). The picture pushes in slowly on the camera move.",
    "split": "side: where the picture goes. Keep body to one sentence.",
    "device": "frame: laptop, phone or browser (url shows in its address bar). Use a real screenshot of the product; it pushes in slowly.",
    "logo": "src defaults to the profile's logo, so leave it out unless this film needs another.",
    "endcard": "logo defaults to the profile's logo. Hold it 3 s: the last line needs time to be read.",
    "chart": "Bars scale to the largest value; each counts up to its value. Up to six.",
    "html": ("A sub-composition you write yourself (the escape hatch): a file in compositions/ with <template>, a root "
             "data-composition-id equal to the scene id, its styles and one paused GSAP timeline registered on "
             "window.__timelines[id], all inside the template. Variables do not reach it. Use it only when no kit scene can."),
    "title": "Words arrive in the profile's word style. A kicker sits above in the accent colour.",
}
CHECK = {
    "line_unread": "A line is on screen too briefly to read. Fix: retime the scene longer (about 0.5 s + 0.3 s a word), or cut words.",
    "first_frame_empty": "Frame 0 is the thumbnail on social players and it is empty. Fix: set \"in\": \"none\" on the first scene, so its words are there at once.",
    "film_silent": "No sound. Fix: add a music bed: \"audio\": [{\"id\": \"music\", \"src\": \"assets/bed.mp3\", \"volume\": 0.4}] (a file in the film folder).",
    "text_below_floor": "Text too small to read on a phone. Fix: shorter text in a bigger field (a heading instead of a caption), or a shorter url.",
    "text_overflow": "Text runs out of its box. Fix: fewer words (the field limits in `film guide scene <type>`), or a scene with more room.",
    "contrast": "Words too close in colour to what is behind them. Fix: set the scene's fg or bg, or a different accent in the film's theme.",
    "container_overflow": "Usually the slow push-in on a picture; a note, nothing to fix.",
    "duplicate_media_discovery_risk": "The same picture used in two scenes; a note, nothing to fix.",
    "gsap_repeated_fromto_without_baseline": "Two moves on one element in a scene; a note from how scenes change, nothing to fix.",
    "outside_safe_zone": "On a vertical film, words under the app's buttons or caption. Fix: shorter words (fewer, or a shorter title), or move the line into a heading with a kicker.",
    "canvas_overflow": "Text runs off the frame. Fix: fewer characters in that field (a number with a short suffix: \"18h\" not \"18 hours\"), or the words in a text scene.",
    "text_box_overflow": "Text runs out of its box. Fix: fewer words in that field.",
    "contrast_aa_failure": "Words too close in colour to what is behind them. Fix: set the scene's fg, or a darker or lighter bg.",
    "font_face_local_only": "The typeface would only work on this machine. Fix: a Google Fonts typeface in theme.font (the default source), or theme.font_source \"local\" only when it is installed everywhere the film renders.",
    "overlapping_gsap_tweens": "Two moves on one element at once. Fix: a different \"in\" on that scene (rise or fade).",
    "font_family_without_font_face": "A typeface with nothing to load it. Fix: name it in theme.font (Google Fonts) or leave it out.",
    "media_missing": "A picture or clip the plan names isn't in the film folder. Fix: put the file there, or point the field at one that is.",
}


def _doc_sections(name):
    try:
        with open(os.path.join(KIT_DOCS, name), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return {}
    parts = re.split(r"(?m)^## ", text)
    out = {}
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        out[head.strip()] = body.strip()
    return out


def _section(name, which):
    secs = _doc_sections(name)
    if not secs:
        return f"{name} isn't there"
    if not which:
        return f"{name}, by section (`film guide {name.split('.')[0].lower()} <number or word>`):\n" + "\n".join(f"  {h}" for h in secs)
    w = which.lower().strip()
    for h, body in secs.items():
        num = re.match(r"(\d+)\.", h)
        if (num and num.group(1) == w) or w in h.lower():
            return f"## {h}\n{body}"
    return f"no section {which!r} in {name}: " + "; ".join(secs)


def scene(kind):
    if kind not in hf.SCENES:
        return f"no scene type {kind!r}: {', '.join(hf.SCENES)}"
    v = hf.SCENES[kind]
    lines = [f"{kind}: {v['about']}.", "Fields (* required):"]
    for f, (t, lim) in v["fields"].items():
        what = {"text": lambda: f"one line, up to {lim} characters", "para": lambda: f"a few lines, up to {lim} characters",
                "list": lambda: f"a list of up to {lim} lines", "number": lambda: "a number, or a {{number variable}}",
                "media": lambda: "a file in the film folder, or an {{image variable}}", "choice": lambda: " | ".join(lim),
                "bars": lambda: f"up to {lim} bars, each {{\"label\", \"value\"}}"}[t]()
        lines.append(f"  {f}: {what}")
    lines.append("Every scene also takes: in, out, change, bg, fg, accent, align, note.")
    if kind in NOTES:
        lines.append(NOTES[kind])
    lines.append("Example: " + json.dumps(EXAMPLES[kind], ensure_ascii=False))
    return "\n".join(lines)


def motion(profile=None):
    if profile:
        return hfmotion.describe(hfmotion.derive(profile if isinstance(profile, dict) else {"base": profile}))
    lines = ["A film moves as its profile says: a base motion and what the look changes. The film asks for roles, never curves.",
             "Bases:"]
    for k, b in hfmotion.BASES.items():
        lines.append(f"  {k}: {b['feel']}")
    lines += ["Change it for one film with \"motion\": {\"base\": \"apple\", \"pace\": 1.2, \"bounce\": 0.15, \"stagger\": 0.08, "
              "\"transition\": [\"blur\"], \"text\": [\"grey-to-ink\"], \"idle\": 0.5}.",
              "A scene's \"in\" picks the direction things come from (rise, slide-left, scale, words ...); the profile sets speed and curve.",
              "\"change\" on a scene picks how the cut into it looks: " + ", ".join(hf.CHANGES) + ".",
              "One profile role by role: film guide motion <base>."]
    return "\n".join(lines)


VARIABLES = """One film, many videos. Declare what changes per video:
  "variables": [{"id": "merchant", "type": "text", "default": "Globex"},
                {"id": "saving", "type": "number", "default": 42},
                {"id": "brand", "type": "color", "default": "#7DD3FC"},
                {"id": "storefront", "type": "image", "default": "assets/storefront.jpg"}]
Use them: "{{merchant}}" anywhere in a text ("Made for {{merchant}}"); a whole field for a number ("value": "{{saving}}"),
a colour ("accent": "{{brand}}") or a picture ("src": "{{storefront}}").
Defaults are what the preview and a plain render show. Render one video per row of data:
  rows.json: [{"merchant": "Initech", "saving": 17, "brand": "#F97316", "storefront": "assets/initech.jpg"}, ...]
  spliced film render <slug> --batch rows.json
Pictures a row names must be files in the film folder. Keep texts that hold a variable short: a long name must still fit."""


THEME = """The film's look, in the plan's "theme" (a profile's palette and typefaces are the default; these change them):
  "theme": {"bg": "#14100C", "fg": "#FFF4E6", "accent": "#FF8A1F", "muted": "#B8AFA4",
            "font": "Archivo", "text_font": "Inter", "font_source": "google"}
  bg, fg, accent, muted: colours (#hex or rgb()); accent is the kicker, numbers, bars, the call to action.
  font: headings and numbers; text_font: everything else (default: font). A Google Fonts name loads by itself;
  font_source "local" only for a typeface installed wherever the film renders.
Per scene: "bg" (a colour, or a picture in the film folder), "fg", "accent". Keep to the theme unless a scene needs to stand out."""


def guide(topic=None, arg=None, film_profile=None):
    t = (topic or "").lower()
    if not t:
        return __doc__.split("\n\n", 2)[2].rstrip()
    if t == "scenes":
        return hf.describe()
    if t == "scene":
        return scene(arg or "") if arg else "film guide scene <type>: " + ", ".join(hf.SCENES)
    if t == "edits":
        return "film edit takes one edit or a list, all or none:\n" + "\n".join(f"  {k}: {v}" for k, v in hf.OPS.items())
    if t == "motion":
        return motion(arg or film_profile)
    if t == "variables":
        return VARIABLES
    if t in ("theme", "look", "colours", "colors", "fonts", "font"):
        return THEME
    if t == "check":
        if arg:
            return CHECK.get(arg, f"no note on {arg!r}; the finding's own message says what is wrong")
        return "What film check findings mean, and the fix:\n" + "\n".join(f"  {k}: {v}" for k, v in CHECK.items())
    if t == "craft":
        return _section("CRAFT.md", arg)
    if t == "sound":
        return _section("SOUND.md", arg)
    if t in hf.SCENES:
        return scene(t)
    return f"no topic {topic!r}.\n" + guide()
