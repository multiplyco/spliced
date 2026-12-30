"""What an agent reads on demand while making a HyperFrames film: one short section per topic, never a whole manual.

`spliced film guide` lists the topics; `spliced film guide <topic>` prints one. The make-film-hf skill is the start;
this is the rest, a few hundred words at a time, so a session's context stays small.

  code                 a film written as code: the page, a beat, the kit (Spliced.motion, Spliced.look, Spliced.three)
  scenes               every scene type, its fields, the moves (what `film scenes` prints)
  scene <type>         one scene type: its fields, limits, and an example to copy
  edits                the edits `film edit` takes
  motion [<profile>]   how the film moves: the motion profiles, or one profile's moves role by role
  variables            one film, many videos: {{variables}} and batch renders
  theme                the film's colours, typefaces, type style and backdrop
  type                 *accent words*, [boxed words], display and stacked type, backdrops
  illustration         drawing an SVG the kit animates (objects, products, diagrams)
  3d                   a model from Blender, or a logo made solid, in a "model" scene
  cut                  a film made as a cut: scenes that each play a take (a clip or a frame folder), no code
  blender              a scene rendered in Blender for a cut: setting it up, the GPU, a budget, test frames, its caches
  check                what `film check` findings mean, and the edit that fixes each
  revise               a round of fixes: notes as moment, element, change; one axis per pass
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
    "device": {"id": "app", "type": "device", "dur": 4, "frame": "phone", "heading": "Send it from your phone",
               "ui": {"title": "Invoice #042", "rows": [["Logo design", "$1,800"], ["Brand guide", "$600"]], "total": ["Total", "$2,400"], "button": "Send invoice", "note": "Paid by Globex: $2,400"}},
    "logo": {"id": "mark", "type": "logo", "dur": 2.5, "name": "Acme Pay", "tagline": "Payments that get out of the way"},
    "compare": {"id": "vs", "type": "compare", "dur": 3.5, "heading": "Before and after", "left_title": "Today", "left": ["Queues", "Paper receipts"],
                "right_title": "With Acme", "right": ["No queue", "Instant receipts"]},
    "chart": {"id": "growth", "type": "chart", "dur": 3.5, "heading": "Payments per hour", "bars": [{"label": "Cash", "value": 40}, {"label": "Acme", "value": 120}]},
    "illustration": {"id": "lamp", "type": "illustration", "dur": 4, "src": "assets/lamp.svg", "heading": "Wakes with you", "body": "Cool light in the morning, warm at night.", "side": "right"},
    "model": {"id": "phone", "type": "model", "dur": 4, "src": "assets/phone.glb", "clip": "Open", "screen": {"part": "Screen", "src": "assets/inbox.png"},
              "shot": "orbit", "heading": "Your inbox, *anywhere*", "side": "right"},
    "endcard": {"id": "end", "type": "endcard", "dur": 3, "title": "Try it at {{merchant}}", "cta": "Start free", "url": "acme.example"},
    "html": {"id": "own", "type": "html", "dur": 4, "src": "compositions/own.html"},
}
NOTES = {
    "stat": "value may be a {{number variable}}; decimals follow the value unless set. Hold it at least 2.5 s so the count lands and is read.",
    "media": "fit: cover (full frame), contain, framed (a card with a shadow). The picture pushes in slowly on the camera move.",
    "split": "side: where the picture goes. Keep body to one sentence.",
    "device": ("frame: laptop, phone or browser (url shows in its address bar). src: a real screenshot (it pushes in slowly). Or ui: a "
               "screen drawn from data, {title, rows: [[label, value]] (up to 5), total: [label, value], button, note (a notification "
               "on top)}; on a laptop or browser the rows become dashboard tiles over a trend chart. Rows, button and note arrive in turn."),
    "illustration": ("src: an SVG you draw into assets/ (see `film guide illustration`). It is inlined and drawn on: strokes with "
                     "fill=\"none\" draw in, parts arrive in order. side: right (default), left, or below the words."),
    "model": ("src: a .glb (a model from Blender) or an .svg (a logo or mark, made solid) in the film folder; `film guide 3d` says how. "
              "shot: orbit (default), turntable (one full turn), push-in, crane, still: the camera eases on the profile's camera curve. "
              "clip: the model's animation by name (or all, or none), played at the scene's time. screen: a picture on a named part. "
              "finish dresses it all (clay, matte, gloss, metal, brushed, glass, frosted, glow) in color (default the accent); "
              "leave it out to keep the model's own materials. light: studio (default), soft, night. side: where the object sits beside "
              "heading and body. At most six model scenes a film."),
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
    "shapes": "film check --shapes: the words of a film written as code in all four shapes, each line where it last stands in full. NOT measured: the scene has words but none was on screen when it was looked at (from its middle on); look at that scene yourself. Fix the rest: a rule for that shape, #root[data-shape=\"tall\"] { ... }, with a smaller picture, fewer rows or a smaller gap; never type under minText. Words meant to run off or to be tiny (a ticker, a texture): data-layout-ignore on their element.",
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
        what = {"ui": lambda: "a screen drawn from data: {title, rows: [[label, value]], total, button, note}",
                "text": lambda: f"one line, up to {lim} characters", "para": lambda: f"a few lines, up to {lim} characters",
                "list": lambda: f"a list of up to {lim} lines", "number": lambda: "a number, or a {{number variable}}",
                "media": lambda: "a .glb or .svg in the film folder" if kind == "model" else "a file in the film folder, or an {{image variable}}",
                "choice": lambda: " | ".join(lim), "color": lambda: "a colour: #RRGGBB or rgb(...)",
                "name": lambda: "a name, as the model file calls it", "screen": lambda: "{\"part\": a part's name in the model, \"src\": a .png, .jpg or .webp}",
                "bars": lambda: f"up to {lim} bars, each {{\"label\", \"value\"}}"}[t]()
        lines.append(f"  {f}: {what}")
    lines.append("Every scene also takes: in, out, change, bg, fg, accent, align, style, backdrop, note.")
    if kind in NOTES:
        lines.append(NOTES[kind])
    lines.append("Example: " + json.dumps(EXAMPLES[kind], ensure_ascii=False))
    return "\n".join(lines)


def motion(profile=None):
    if profile:
        return hfmotion.describe(hfmotion.derive(profile if isinstance(profile, dict) else {"base": profile}))
    lines = ["A film moves as its profile says: a base motion and what the look changes. The film asks for roles, never curves.",
             "Bases:"]
    for k, b in hfmotion.bases().items():
        lines.append(f"  {k}: {b['feel']}" + ("" if k in hfmotion.BASES else " (the project's own, profiles/" + k + "/motion.json)"))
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


ILLUSTRATION = """Draw the moments words can't show (a product, an object, a diagram) as a small SVG in assets/, then an
"illustration" scene draws it on. Keep it simple and bold, like a good explainer:
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
    <g data-part="1"><line x1="40" y1="260" x2="360" y2="260" stroke="fg" stroke-width="4" fill="none"/></g>
    <g data-part="2"><path d="M300 258 V120 Q300 70 250 70 H200" stroke="fg" stroke-width="6" fill="none" stroke-linecap="round"/></g>
    <g data-part="3"><ellipse cx="200" cy="70" rx="44" ry="10" fill="none" stroke="accent" stroke-width="5"/></g>
    <g data-part="4"><text x="40" y="40" font-size="22" fill="accent">Made for {{merchant}}</text></g>
  </svg>
- Parts arrive in data-part order (else its top-level groups, in order). Strokes with fill="none" draw in.
- Colours: write fill or stroke as accent, fg, bg or muted and it takes the film's colours; or any #hex.
- A {{variable}} in its text is filled per video.
- 3 to 8 parts, thick strokes (4 to 8 at 400 wide), few colours, no tiny detail: it is seen for three seconds.
- Only drawing is kept: scripts, links, events and embedded HTML are removed.
- Draw with filled shapes, not only thin lines: a desk with a surface, a lamp with a head and a lit pool of
  colour, a phone with a screen. Fill most of the 400x300 box; it is shown big.
- When the same object changes (morning to night), change what matters in the drawing (the light's colour and
  size, the sky, the shadow), not only the caption; one SVG per state is fine."""


REVISE = """A round of fixes, on notes from the person, a reviewer or your own look at a render.

Write a note as moment, element, change, so it can be done without asking:
  0:03.2 headline: arrive after the chart finishes, 0.4 s later; keep the beat's length
  0:11.0 phone: the camera pushes in too fast; ease it over the whole beat, end on the same framing
Reviewing a render yourself, file at most three: the ones that matter most. File them on their moments
(`film note <slug> <time> "..."`), so they are in the film's history.

One axis per pass. Name what each note is about: camera, pacing, light, material, type or sound. A pass changes
only that axis, so everything the person approved stays as it is. Pacing passes keep each beat's length unless the
note asks otherwise; a light pass leaves the camera alone.

Close what the render fixes and say what changed and what you put back:
  film render <slug> --beat <id> --fixes <id>,<id> --note "pacing: headline after the chart; reverted the slower push-in"
A note you can't do yet gets a reply (`film note-reply <slug> <id> "what's left"`), not silence."""


CODE = """A film written as code (`spliced film kit <slug>` starts one): index.html is the film, one clip per beat; each beat
is a composition, compositions/<beat>.html; STORYBOARD.md is the plan (a "## Frame N: Title (compositions/<beat>.html)"
per beat, with - status, - scene, - voiceover lines), which Build shows beside the render.

The page, index.html
- Spliced keeps a block in <head> between <!-- spliced:kit --> markers (GSAP, the profile's fonts, kit/profile.js,
  kit/motion.js, the import map for three.js): never edit inside it; film kit writes it again.
- The root: <div id="main" data-composition-id="main" data-start="0" data-width="1920" data-height="1080"
  data-duration="<the film's seconds>">, and in it one host per beat, in order, each starting where the last ends:
  <div id="hook" data-composition-id="hook" data-composition-src="compositions/hook.html" data-start="0"
       data-duration="3.5" data-track-index="1" data-width="1920" data-height="1080"></div>
- After the root: window.__timelines["main"] = gsap.timeline({ paused: true }).

A beat, compositions/<id>.html (start from compositions/open.html)
- Everything goes inside <template>: its <style>, one root <div id="root" data-composition-id="<id>" data-width
  data-height> (the host's id), and its <script>. Style the root by #root. Only the template reaches the film.
- The script, wrapped in (() => { ... })(), builds one paused GSAP timeline and registers it:
  window.__timelines["<id>"] = tl. Times are seconds into the beat. const root = Spliced.fit("<id>") gives the beat's
  root: find its nodes from there (root.querySelector(".title")), never by a bare id another beat may share, nor by
  '#root[...]' in a script (a render has no such id; in the <style> it works).
- Every frame renders on its own: everything moves on the timeline (or, in frame code, from t). No Date.now(),
  unseeded Math.random(), setTimeout, requestAnimationFrame, or CSS animations and transitions that run by themselves.
- Pictures, clips, models: files in the film folder (assets/...), named relative to index.html. No URLs.

Layout: design the frame you were asked for, as boldly as you like, and measure it in the frame's own unit. The same code
is then the film in every other shape.
- Spliced.fit("<id>") puts the frame in the beat's CSS. var(--u) is one unit, the short side / 1080: think in pixels at
  1080 and write calc(96 * var(--u)) for type, gaps, radii, columns (%, fr and em are fine too). A hairline can stay in px.
- var(--safe) is the safe area as padding, --safe-top, --safe-right, --safe-bottom, --safe-left each side. Words stay inside
  it; pictures may fill the whole frame.
- Where a layout can't only scale, write one rule for it as you make the beat. data-shape on #root is wide, square,
  portrait or tall:
    #root[data-shape="tall"] .cols, #root[data-shape="portrait"] .cols { grid-template-columns: 1fr; }
  Columns stack, a picture goes above its words, a row of cards becomes rows. A centred line needs no rule.
  Tall's clear area is near 4:5 (740 x 922 units), not the whole frame: a picture above words takes at most half its
  height, words are larger and rows fewer, so the scene fills it.
- In the script: Spliced.frame() is {w, h, vertical, safe: {top, right, bottom, left}, minText, u, shape} in pixels, and a
  move's distance is a share of the frame or units: x: ["w", 0.05], y: ["u", 40].
- No text is smaller than minText (4% of the short side: 43 units), labels, prices, timestamps and the words
  inside a diagram or a screen included. Words that would need to be smaller aren't worth a place on screen: cut
  them, or give them a beat of their own.
- 9:16 (a social cut): the app covers the top bar, the buttons down the right and the bottom third (its caption). Set
  words big at the top of the safe area (a headline at least 7% of the width tall) and let the picture fill the
  middle and lower frame below and behind them: use the frame top to bottom, never a block of words over an empty half.
- Nothing crosses words: a ring, a bar, a shape or a 3D object sits beside or behind a line, never through it, at
  every moment of its move. Look at each beat's sheet at its start, middle and end before marking it review.
- No frame is empty. A beat's headline or picture is on screen from its first moments (an arrival in the first 0.15 s
  starts half there: cut on action; { build: true } builds from nothing on purpose), and a beat never empties
  before its end: its last frame is still a frame, and the next beat's arrival (or M.change) replaces it.

The kit
- Spliced.look: bg, fg, accent, muted, font, textFont, logo, colors.<name> (the profile's palette, by name). Colours
  and typefaces come from here, never typed in: that is what lets the person change them in the app (theme.json, over the profile's).
- Spliced.words("<beat>.<name>", "The line"): a plain line, so the person can change it in the app. The line is a string in
  the call, set as it is: el.textContent = Spliced.words("open.title", "One place"). A line with styling inside it (an
  accent word in a span, a break), a list built in code or a counter stays in your code: never flatten one for this.
  M.words moves either kind word by word. A line they changed is in words.json and shows until you change it here.
- Spliced.motion (M): never write an ease or a duration; ask for a role (enter, exit, move, ui, emphasis, camera,
  textReveal) and the profile decides.
    M.words(tl, el, at)                         a line's words, in the profile's word style
    M.enter(tl, els, at, {move, role, stagger}) move: fade rise drop slide-left slide-right scale pop blur wipe
    M.exit(tl, els, at, {move})                 move: fade fall lift blur scale
    M.tween(tl, els, from, to, at, role)        any properties: {scaleX: 0} to {scaleX: 1}, x: ["w", 0.05] is 5% of the width
    M.count(tl, el, to, at, {prefix, suffix, decimals})
    M.camera(tl, els, from, to, at, seconds)    a slow push or drift on the camera's curve
    M.change(tl, fromEl, toEl, at)              one view handing over to the next, in the profile's scene change
    M.idle(tl, els, at, until)                  held things float, never quite still
    M.at(role, t, start, seconds)               in frame code (canvas, 3D): the role's eased progress at t
- Spliced.fit("<id>"), Spliced.frame(): the frame, in CSS and in code (Layout, above).
- Spliced.three(fn): the kit's 3D (film guide 3d).
- Anything else code can draw (SVG, canvas, CSS, Lottie, video) is yours to write; keep its timing on the timeline.
Then: film check <slug>, film render <slug> --beat <id>, film sheet <slug> --beat <id>, and mark the beat review."""


THREE_D = """3D in a film: three.js on the film's clock, the same parts as the Remotion kit (models, SVGs made solid, finishes,
lights, camera shots). In a film written as code, a canvas in a beat and the kit's 3D:
  Spliced.three(async ({ stage, shots, between, THREE }) => {
    const st = stage(root.querySelector("canvas"), { light: "studio", ground: 0 });     // or soft, night; background
    const phone = await st.model("assets/phone.glb", { size: 2.2, clip: "Open", screen: { part: "Screen", src: "assets/ui.png" } });
    const mark = await st.solid("assets/logo.svg", { size: 1.4, finish: "metal", color: Spliced.look.accent });
    st.mesh(new THREE.SphereGeometry(0.3, 64, 32), "glass", Spliced.look.accent).position.set(1, 0.3, 1);
    const wide = shots.orbit({ radius: 9, from: -30, to: 0, target: [0, 1, 0] }), close = shots.pushIn({ from: 6, to: 4, target: [1.5, 1, 0] });
    st.frame((t) => {                                         // t: seconds into the beat
      st.shot(between(wide, close, Spliced.motion.at("camera", t, 2, 2))(Spliced.motion.at("camera", t, 0, 5)));
      phone.at(t);                                            // its Blender animation at the beat's time
      mark.object.rotation.y = Spliced.motion.at("move", t, 1) * Math.PI;
      const [x, y] = st.onScreen([1.5, 2, 0]);                // pin 2D (a label) to a 3D point
    });
  });
  One stage is one world: as many objects as the film needs, one camera; a stage can span a whole film.
  Shots: still, orbit, pushIn, crane, dolly, zoom; between(a, b, k) hands one to another. Finishes: clay, matte,
  gloss, metal, brushed, glass, frosted, glow. st.fit(object) says where to look and how far to stand.
In a film built from film.json: a "model" scene (film guide scene model) shows one object with words beside it.

- A model from Blender: export File > Export > glTF 2.0, Format glTF Binary (.glb), Compression off, Animation on
  (Mode Actions), Cameras and Punctual Lights off. Name the parts the film uses (the screen "Screen"); one action per
  movement, named for it ("Open"). Put it in the film folder (assets/phone.glb).
- `spliced model <file>` says what it holds: its parts, its clips and their seconds, its size, and what won't load or
  will be slow. Read that, never the file. film compile refuses a clip or a screen part the model doesn't have.
- A logo or mark: an .svg of filled shapes (the profile's logo is one), made solid with a rounded edge, each shape in
  its own fill unless color is set.
- In a model scene, shot is orbit, turntable, push-in, crane or still, eased on the profile's camera curve over the
  scene (a turntable turns once a scene, at an even speed); at most six model scenes a film. In code there is no limit.
- Glass and frosted bend only what is in the 3D scene: give the stage a background, or something 3D behind them.
- A film can be 3D from start to end (one stage, the camera travelling); in a mostly flat film, 3D lands hardest
  where the story turns."""


TYPE = """Make words feel designed, without code:
- *words* in a text are set in the accent colour; [words] sit on an accent box that wipes in after them.
  "Chasing payments takes [hours] every month", "Light that knows *what time* it is". One or two per film line.
- style on a title, text or stat scene (or theme.type for the whole film): plain (default), display (heavy caps, tight),
  stacked (one word a line, every other word in the accent), quiet (light, for calm films).
- backdrop on the film's theme or a scene: glow and grain (default), grid, shapes, none; a list combines them.
  Glow and shapes drift slowly. A scene with a picture as bg has no backdrop."""


THEME = """The film's look, in the plan's "theme" (a profile's palette and typefaces are the default; these change them):
  "theme": {"bg": "#14100C", "fg": "#FFF4E6", "accent": "#FF8A1F", "muted": "#B8AFA4",
            "font": "Archivo", "text_font": "Inter", "font_source": "google", "type": "display", "backdrop": ["glow", "grain"]}
  bg, fg, accent, muted: colours (#hex or rgb()); accent is the kicker, numbers, bars, the call to action.
  font: headings and numbers; text_font: everything else (default: font). A Google Fonts name loads by itself;
  font_source "local" only for a typeface installed wherever the film renders.
Per scene: "bg" (a colour, or a picture in the film folder), "fg", "accent". Keep to the theme unless a scene needs to stand out."""


CUT = """A film made as a cut: its scenes in order, each playing one take (a rendered clip, or a folder of numbered frames)
from its in point to its out point. For films that aren't code: Blender renders, footage, generated clips. Nothing is
rendered to change the cut; the person sees every change at once in Studio.
  spliced film new <film> --cut [--title ... --format 1920x1080 --fps 24]   cut.json in videos/<film>/
  spliced film cut <film>                                  the cut as text: scenes, takes, in and out, film times
  spliced film cut <film> arcade --title "Arcade" --after street            add a scene (or change one)
  spliced film cut <film> arcade --len 7 --prompt "the arcade, between the street and the waiting room"   a gap
  spliced film cut <film> concourse --in 0 --out 132f      trim: seconds, m:ss, or frames (132f, at the film's rate)
  spliced film cut <film> flag --drop                      out of the cut; its takes are kept
  spliced film take <film> arcade renders/arcade-pass2/ --brief briefs/round-2.md --model <model> --via codex --tokens 410000
  spliced film take-use <film> arcade t1                   which take the scene plays
  spliced film takes <film>                                every scene's takes, what made each, the one that plays
  spliced film check <film>; spliced film render <film>    put together from the frames, in one encode
Every new version of a scene is a new take, never written over an old one: the person compares them and picks.
Say what made it (--brief, --model, --via, --tokens) so the take carries its own story. A Blender scene renders into
its own takes: `film guide blender`."""

BLENDER = """A scene rendered in Blender (Cycles or Eevee), in a film made as a cut (`film guide cut`).
Set up: one .blend per scene, holding its camera, frame range, fps and resolution (the film's). Spliced sets where
the frames go (a take of their own, numbered PNGs) and keeps the frames already written.
  spliced film cut <film> platform --title Platform --blend assets/platform.blend --frames 1-192
The switch: on a Mac you may render these only when the person has turned Blender on (Settings, Connected tools). When it is
off, the render says so: tell them once, don't try another way, and carry on without it. It is theirs to turn on.
Links: keep every file the .blend uses (textures, caches, motion, volumes) in the project with relative paths (//),
and never in /tmp: on a Mac, Blender can read nothing outside the project, and the render names what it couldn't. Blender runs with --factory-startup: nothing may depend on an add-on. Spliced lists the files each
render read, so a scene whose .blend and links haven't changed is never rendered again.
GPU: Spliced picks it for the render's process only (Metal on a Mac, else OptiX, CUDA, HIP or oneAPI). Blender
started inside an agent's sandbox finds no GPU and crawls, so while the app is open a render you ask for with
--background, --test or --beat is handed to it, and the log names the device. --test and --beat wait for it and say how it went.
Test first, and look: the first, middle and last frame, as a picture, with the seconds a frame takes:
  spliced film render <film> --beat platform --test
  spliced film sheet <film> --beat platform                (test frames until the scene is rendered, and it says so)
Fix the worst thing you see, with a copy of the .blend kept beside it, and test the same frames again.
Keep the earlier version if the new one isn't clearly better. Tests cost time too: stop when what is left to fix isn't
worth another round.
The picture (the brief and the film's profile come first; this is for what they leave open): block the scene in plain
grey with the real camera, scale and main light, and test that before any detail. Look at the frames small: what does
the eye land on, and is it the subject? If something competes, move or dim it before you add anything. Metal and glass
show what they reflect: give them something bright and something dark, even out of frame. Bevel edges, give thin things
thickness. A glowing object has to light what is near it. Use the least haze that separates near from far. The three
test frames can miss the hardest moment (a contact, a close pass): test that with a short --frames around it, then set
the range back (those test frames are then said to be from before a change, which is expected).
Budget: frames x seconds a frame is the render (192 x 17 s is about 55 min), so time it before promising it. Set the
samples yourself: a new Cycles scene renders up to 4096 samples a pixel. Keep a scene under about 25 s a frame;
cut samples, use denoising, and turn off what the camera never sees before asking for hours.
The queue: `spliced film render <film> --background` renders every changed Blender scene in the cut's order, keeps
the Mac awake, and puts the film together. Studio shows each scene filling in, frames and time left. A render that
stopped (a restart, a crash) goes on from its last whole frame when it is run again. Ask the person before
starting anything over an hour."""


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
        return THEME + "\n" + TYPE
    if t in ("type", "emphasis", "style", "styles", "backdrop"):
        return TYPE
    if t in ("illustration", "illustrations", "svg", "draw"):
        return ILLUSTRATION
    if t in ("revise", "revision", "revisions", "fixes", "pass"):
        return REVISE
    if t in ("code", "html", "compositions", "kit"):
        return CODE
    if t in ("3d", "three", "model", "models", "glb"):
        return THREE_D
    if t in ("blender", "cycles"):
        return BLENDER
    if t in ("cut", "cuts", "takes", "take", "clips", "frames"):
        return CUT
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
