"""The made-up project the explainers are recorded on: "Acme", a company that doesn't exist.

Its library is "Plan it together", the made-up Acme film the README's pictures use (scripts/readme_shots.py draws its
frames in code). On top of that it has what a project in use has: two profiles, collections, favourites, boards, a
HyperFrames film made from a board ("Spring launch", written here in project/spring-launch/ and rendered once), a film
half built, and a storyboard not built yet. Nothing in it is a real film or a real company.

  build(root, browser)   makes it in root (empty). The render of Spring launch is kept in footage/cache/ so a second
                         build doesn't render again; delete that folder after changing the film.
"""
import json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(HERE, "footage", "cache")
sys.path.insert(0, os.path.join(REPO, "scripts"))
import readme_shots as rs  # noqa: E402  (the made-up film and its library)

REF = rs.SLUG   # acme-plan-it-together
FILM = "spring-launch"
HOSTS = [("cold-open", 2.5), ("headline", 3.5), ("feature-demo", 4.0), ("product-reveal", 3.5), ("end-card", 2.5)]
TITLE = {"cold-open": "Logo", "headline": "Headline", "feature-demo": "Every task", "product-reveal": "The plan", "end-card": "End card",
         "hook": "Your first plan"}
WORDS = {"cold-open": "acme", "headline": "Launch day, planned together", "feature-demo": "Every task in one place",
         "product-reveal": "Spring launch", "end-card": "Plan it together.", "hook": "Launch day, planned together"}
SCORE = os.path.join(REPO, "starter", "films", "splice-explainer", "public", "audio", "score-deep-techno.mp3")   # ours: the example film's score
SCENE = {
    "cold-open": "An amber diamond pops on near-black and the acme wordmark slides in beside it.",
    "headline": "Launch day, planned together, word by word, a teal, amber and coral glow rising underneath.",
    "feature-demo": "Every task in one place on deep teal; five frosted pills cascade in on the right.",
    "product-reveal": "A white card on cream: the Spring launch plan, four rows landing, progress bars filling.",
    "end-card": "Plan it together. blurs in through a coral sweep; the acme lockup rises under it.",
    "hook": "Your first plan, word by word, over a soft glow.",
}


def sp(root, *args, check=True):
    """A spliced command on this project."""
    r = subprocess.run([sys.executable, os.path.join(REPO, "spliced", "cli.py"), "--project", root, *args],
                       env={**os.environ, "SPLICED_OFFLINE": "1", "SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_NO_ANALYTICS": "1"},
                       capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"spliced {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def board(root, name, beats, **brief):
    sp(root, "board", "new", name, "--style", "acme", *sum(([f"--{k}", str(v)] for k, v in brief.items()), []))
    for scene, beat, copy, secs in beats:
        sp(root, "board", "add", name, f"{REF}/{scene}", "--beat", beat, "--copy", copy, "--seconds", str(secs))


def film_from(root, slug, name, written, status="review"):
    """A HyperFrames film started from a board (as Build the film does), with the scenes in `written` written."""
    sp(root, "film", "kit", slug, "--profile", "acme", "--format", "1280x720", "--board", name)
    d = os.path.join(root, "videos", slug)
    src = os.path.join(HERE, "project", FILM, "compositions")
    os.remove(os.path.join(d, "compositions", "cold-open.html")) if "cold-open" not in written and os.path.exists(os.path.join(d, "compositions", "cold-open.html")) else None
    for beat in written:
        shutil.copy(os.path.join(src, f"{written[beat]}.html"), os.path.join(d, "compositions", f"{beat}.html"))
        with open(os.path.join(d, "compositions", f"{beat}.html")) as f:
            t = f.read().replace(f'"{written[beat]}"', f'"{beat}"')
        with open(os.path.join(d, "compositions", f"{beat}.html"), "w") as f:
            f.write(t)
    return d


def hosts(d, beats, music=False):
    """index.html's root: one host per beat, each starting where the last ends, and the music under them."""
    t, rows = 0.0, []
    for beat, secs in beats:
        rows.append(f'      <div id="{beat}" data-composition-id="{beat}" data-composition-src="compositions/{beat}.html"\n'
                    f'           data-start="{t:g}" data-duration="{secs:g}" data-track-index="1" data-width="1280" data-height="720"></div>')
        t += secs
    if music:
        os.makedirs(os.path.join(d, "assets"), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4", "-t", f"{t:g}", "-i", SCORE, "-af", f"afade=t=out:st={t - 1.2:g}:d=1.2",
                        "-c:a", "libmp3lame", "-b:a", "128k", os.path.join(d, "assets", "music.mp3")], check=True)
        rows.append(f'      <audio id="music" src="assets/music.mp3" data-start="0" data-duration="{t:g}" data-track-index="2" data-volume="0.8"></audio>')
    p = os.path.join(d, "index.html")
    html = open(p).read()
    html = re.sub(r'<div id="main".*?\n    </div>', f'<div id="main" data-composition-id="main" data-start="0" data-width="1280" data-height="720" data-duration="{t:g}">\n'
                  + "\n".join(rows) + "\n    </div>", html, flags=re.S)
    open(p, "w").write(html)


def storyboard(d, message, status):
    p = os.path.join(d, "STORYBOARD.md")
    md = open(p).read().replace("message: One sentence: what the film says, and to whom", f"message: {message}")
    for beat, line in SCENE.items():
        md = re.sub(rf"(## Frame \d+: )[^\n(]*(\(compositions/{beat}\.html\)\n- status: )todo\n- scene: what is on screen, and how it moves",
                    lambda m: f"{m.group(1)}{TITLE.get(beat, beat)} {m.group(2)}{status.get(beat, 'todo')}\n- scene: {line}\n- words: {WORDS.get(beat, '')}", md)
    open(p, "w").write(md)


def build(root, browser):
    rs.make_project(root, browser)
    # only Acme's own things: the example film the README shows is left out
    shutil.rmtree(os.path.join(root, "remotion"), ignore_errors=True)
    state = json.load(open(os.path.join(root, "library", "state.json")))
    state["boards"] = {}
    json.dump(state, open(os.path.join(root, "library", "state.json"), "w"), indent=1)
    rs.write(root, "spliced.json", {"format": 1, "name": "Acme", "brand": {"name": "Acme"}, "engine": "hyperframes", "updates": False})

    sp(root, "profile", "new", "Acme", "--motion", "soft", "--from-film", REF, "--default",
       "--about", "Warm, calm product films: cream stages, teal and amber, soft arrivals.")
    sp(root, "profile", "set", "acme", "--palette", "#FBF7EF cream, #10201F ink, #12A594 teal, #FFB703 amber, #FB6F5C coral, #0E3B43 deep",
       "--font", "Inter", "--text-font", "Inter", "--type", "One grotesk, bold headlines with tight tracking.")
    sp(root, "profile", "learn", "acme", "Headlines sit on cream or near-black, never on a photo.", check=False)
    sp(root, "profile", "learn", "acme", "Amber is for one thing per frame.", check=False)
    sp(root, "profile", "new", "Night shift", "--motion", "material", "--about", "Dark, fast cuts, one coral accent.")
    sp(root, "profile", "set", "night-shift", "--palette", "#0B1214 night, #F4F1EA paper, #FB6F5C coral, #3A4A4F slate",
       "--font", "Inter", "--text-font", "Inter")

    for scene in ("s02", "s05", "s11", "s21"):
        sp(root, "board", "review", f"{REF}/{scene}", "--fav")
    for scene in ("s02", "s03", "s27"):
        sp(root, "board", "collect", "Warm openings", f"{REF}/{scene}")
    for scene in ("s06", "s11", "s13", "s25"):
        sp(root, "board", "collect", "Soft product UI", f"{REF}/{scene}")

    board(root, "Spring launch", [("s01", "cold-open", "acme", 2.5), ("s02", "headline", "Launch day, planned together", 3.5),
                                  ("s05", "feature-demo", "Every task in one place", 4), ("s06", "product-reveal", "See who is on what", 3.5),
                                  ("s27", "end-card", "Plan it together.", 2.5)],
          news="Acme's spring release: plans the whole team can see", audience="teams who run launches", aspect="16:9", length=16)
    board(root, "Onboarding tips", [("s04", "hook", "Your first plan", 3), ("s05", "feature-demo", "Add the people", 3),
                                    ("s06", "product-reveal", "Share the board", 3), ("s27", "end-card", "Ready when you are", 2.5)],
          news="Three tips for a team's first week", audience="new Acme teams", aspect="16:9", length=12)
    board(root, "Holiday offer", [("s02", "hook", "Plan the holidays early", 3), ("s05", "feature-demo", "Every team, one calendar", 4),
                                  ("s27", "end-card", "Two months free", 2.5)],
          news="Two months free for teams who start in December", audience="team leads", aspect="16:9", length=10)

    # Spring launch: made, rendered, one scene locked
    d = film_from(root, FILM, "Spring launch", {b: b for b, _ in HOSTS})
    hosts(d, HOSTS, music=True)
    storyboard(d, "Acme's spring release, for teams who run launches", {b: "review" for b, _ in HOSTS} | {"cold-open": "approved"})
    os.makedirs(os.path.join(d, "renders"), exist_ok=True)
    cached = os.path.join(CACHE, f"{FILM}-v1.mp4")
    if not os.path.exists(cached):
        sp(root, "film", "render", FILM, "--note", "first cut")
        os.makedirs(CACHE, exist_ok=True)
        for ext in ("mp4", "json"):
            shutil.copy(os.path.join(d, "renders", f"{FILM}-v1.{ext}"), os.path.join(CACHE, f"{FILM}-v1.{ext}"))
    else:
        for ext in ("mp4", "json"):
            shutil.copy(os.path.join(CACHE, f"{FILM}-v1.{ext}"), os.path.join(d, "renders", f"{FILM}-v1.{ext}"))
    stills(d)
    for ext in ("mp4", "json"):   # the render is the newest thing in the film: v1 is on screen, not the live preview
        os.utime(os.path.join(d, "renders", f"{FILM}-v1.{ext}"))
    return root


LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 120"><rect x="22" y="38" width="44" height="44" rx="9" fill="#FFB703" transform="rotate(45 44 60)"/>
<text x="92" y="80" font-family="Inter, Helvetica, Arial, sans-serif" font-size="64" font-weight="700" letter-spacing="-2" fill="#10201F">acme</text></svg>
"""


def stills(d):
    """The film's own pictures and a clip, taken from its render: what Assets lists for it."""
    a = os.path.join(d, "assets")
    os.makedirs(a, exist_ok=True)
    open(os.path.join(a, "acme-logo.svg"), "w").write(LOGO)
    render = os.path.join(d, "renders", f"{FILM}-v1.mp4")
    for name, t in (("glow.jpg", 4.8), ("task-pills.jpg", 8.4), ("plan-card.jpg", 12.6), ("tagline.jpg", 15.2)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", render, "-frames:v", "1", "-q:v", "3", os.path.join(a, name)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "6", "-t", "3", "-i", render, "-an", "-c:v", "libx264", "-crf", "26", "-pix_fmt", "yuv420p",
                    os.path.join(a, "pills-loop.mp4")], check=True)


def half_built(root, slug="onboarding-tips"):
    """Onboarding tips with two of its four scenes written: Studio shows it Building. Call it just before recording,
    since the pill goes when nothing has changed for a few minutes."""
    d = film_from(root, slug, "Onboarding tips", {"hook": "headline", "feature-demo": "feature-demo"})
    hosts(d, [(b, 3) for b in beats_of(d)])   # every beat placed, two written: "Building scene 3 of 4"
    storyboard(d, "Three tips for a team's first week", {"hook": "review", "feature-demo": "review"})
    sp(root, "film", "mark", slug, beats_of(d)[2], "wip")   # what an AI says while it writes a scene
    return d


def beats_of(d):
    """A film's beat ids, in order, from its STORYBOARD.md."""
    return re.findall(r"^## Frame \d+:.*\(compositions/([\w-]+)\.html\)", open(os.path.join(d, "STORYBOARD.md")).read(), flags=re.M)


def write_scene(d, beat, src, words, hosts=None, secs=3.0):
    """Write one beat the way an AI would: its composition (one of Spring launch's, with other words), the page's hosts
    so far, and its status in the plan."""
    with open(os.path.join(HERE, "project", FILM, "compositions", f"{src}.html")) as f:
        html = f.read().replace(f'"{src}"', f'"{beat}"')
    for a, b in words.items():
        html = html.replace(a, b)
    with open(os.path.join(d, "compositions", f"{beat}.html"), "w") as f:
        f.write(html)
    if hosts:
        globals()["hosts"](d, [(h, secs) for h in hosts])
    p = os.path.join(d, "STORYBOARD.md")
    md = open(p).read()
    md = re.sub(rf"(\(compositions/{beat}\.html\)\n- status: )todo", r"\1review", md)
    open(p, "w").write(md)


TEASER = "acme-spring-teaser"


def teaser(home):
    """The film the Add reference take brings in: Spring launch's render, as a file in ~/Films/Acme of the take's home."""
    d = os.path.join(home, "Films", "Acme")
    os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(CACHE, f"{FILM}-v1.mp4"), os.path.join(d, "Acme spring teaser.mp4"))
    return d


def teaser_breakdown(root, slug=TEASER):
    """Write the breakdown an AI would write for the teaser (what the import waits for)."""
    sc = rs.sc
    scenes = [
        sc("s01", 2.5, "Amber diamond pops, wordmark slides in", "cold-open", "dark-stage", ["logo"], ["scale-pop", "arrive-soft"], trans="none", tt=(),
           palette=("#0C1114", "#FFB703", "#FFFFFF"), on="An amber diamond and the word acme on near-black.", moves="The diamond pops from half size; the word slides in beside it.",
           recreate="Scale 0.5 to 1 on a soft curve, then the word from the right."),
        sc("s02", 3.5, "Headline word by word over a rising glow", "headline", "gradient-field", ["typography", "abstract-shapes"], ["blur-in", "arrive-soft"],
           palette=("#05080A", "#12A594", "#FFB703", "#FB6F5C"), on="\"Launch day, planned together\" in white over a teal, amber and coral glow.",
           moves="The words arrive one by one while the glow rises from below.", recreate="Split the line into words; three blurred circles rise behind it."),
        sc("s03", 4.0, "Five frosted pills cascade beside the claim", "feature-demo", "gradient-field", ["ui-fragment", "typography"], ["stagger-cascade", "arrive-soft"],
           tt=("left-aligned-headline",), palette=("#0E3B43", "#12A594", "#FFFFFF"), on="\"Every task in one place\" on the left; five frosted pills on the right.",
           moves="The pills slide in one after another and float while held.", recreate="Five pills with a short stagger, then a slow idle float."),
        sc("s04", 3.5, "Plan card fills row by row", "product-reveal", "light-tint-stage", ["ui-rebuild"], ["stagger-cascade"], tt=("type-in-ui",),
           palette=("#FBF7EF", "#10201F", "#12A594", "#FFB703"), on="A white card on cream: four tasks with owners, status and progress.",
           moves="Rows rise in one by one; each progress bar fills.", recreate="A card, four rows on a stagger, bars scaled from the left."),
        sc("s05", 2.5, "Tagline sharpens through a coral sweep", "end-card", "light-tint-stage", ["typography", "logo"], ["blur-in"], tt=("centered-headline",),
           palette=("#FBF7EF", "#10201F", "#FB6F5C"), on="\"Plan it together.\" with the acme lockup under it.", moves="A coral glow sweeps across as the line comes into focus.",
           recreate="Blur to sharp, timed to a moving gradient."),
    ]
    t, out = 0.0, []
    for s in scenes:
        s = dict(s)
        dur = s.pop("dur")
        s["start"], s["end"] = round(t, 3), round(t + dur, 3)
        t += dur
        out.append(s)
    bd = {"title": "Spring teaser", "brand": "Acme", "source": "made up: Spliced's explainer recordings", "file": f"reference/Acme spring teaser.mp4",
          "duration": round(t, 3), "format": "16x9", "category": "product-launch", "voice": "on-screen-type-only", "music_feel": ["minimal-pulse"],
          "summary": "A made-up teaser for a made-up planning app: a logo, a headline over a glow, the features, the plan, the tagline.",
          "tempo": {"bpm": 120, "avg_shot_s": round(t / len(out), 2), "cuts_per_min": round(len(out) / t * 60, 1), "notes": "Even, calm cuts."},
          "structure": "Logo, headline, features, product, tagline.",
          "style_signature": {"palette": [{"hex": "#0E3B43", "name": "deep teal"}, {"hex": "#12A594", "name": "teal"}, {"hex": "#FFB703", "name": "amber"}],
                              "type": "One grotesk, bold, tight tracking.", "motion": "Soft arrivals, a short stagger, a slow float."},
          "signature_moves": [{"name": "Frosted pills", "scenes": ["s03"], "description": "Rounded labels on glass arrive one after another.", "recreate": "A short stagger over a list of pills."}],
          "takeaways": ["One idea per scene."], "scenes": out}
    p = os.path.join(root, "library", "references", slug, "breakdown.json")
    bd["file"] = json.load(open(os.path.join(root, "library", "references", slug, "analysis.json"))).get("file", bd["file"])
    json.dump(bd, open(p, "w"), indent=1, ensure_ascii=False)
