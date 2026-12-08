# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright", "pillow"]
# ///
"""Record the real app doing one thing per take, on the made-up Acme project (project.py).

  uv run media/explainers/record.py                 # every take
  uv run media/explainers/record.py scenes notes    # only these
  uv run media/explainers/record.py --list          # the takes

Each take gets a fresh copy of the project and its own server, opens the app in Playwright's own Chromium (headless,
never the installed browser) and drives it with the mouse and keyboard. The browser's own screencast is the footage:
footage/<take>.mp4 (30 fps, near lossless) and footage/<take>.json, which says what happened when, in the footage's
own clock: where the pointer was, the clicks and keys, and the marks a take sets (`focus`: the part of the screen the
camera should frame; `say`: a caption). The clips and the welcome film are composed from these (see README.md).

Nothing reaches the Mac: the server runs with SPLICED_PICKER=false and its own config folder, the page's clipboard is a
stand-in, downloads stay in the browser's temporary folder, and no window opens.
"""
import base64, glob, json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.parse, urllib.request

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FOOTAGE = os.path.join(HERE, "footage")
sys.path.insert(0, HERE)
import project  # noqa: E402

W, H, DSF = 1440, 810, 2    # the window in CSS pixels, and the pixels per CSS pixel the footage keeps (for punch-ins)
FPS = 30

# In the page: every pointer move, click and key in the page's clock (Date.now(), the screencast's clock too), and
# stand-ins for what would reach the machine: the clipboard.
SPY = """
(() => {
  const ev = (window.__rec = window.__rec || []);
  const t = () => Date.now() / 1000;
  addEventListener("mousemove", (e) => ev.push({ t: t(), type: "move", x: e.clientX, y: e.clientY }), { capture: true, passive: true });
  addEventListener("mousedown", (e) => ev.push({ t: t(), type: "down", x: e.clientX, y: e.clientY }), { capture: true, passive: true });
  addEventListener("mouseup", (e) => ev.push({ t: t(), type: "up", x: e.clientX, y: e.clientY }), { capture: true, passive: true });
  addEventListener("keydown", (e) => ev.push({ t: t(), type: "key", key: e.key }), { capture: true, passive: true });
  const clip = { writeText: async () => {}, write: async () => {}, readText: async () => "", read: async () => [] };
  try { Object.defineProperty(navigator, "clipboard", { value: clip, configurable: true }); } catch (e) {}
  localStorage.setItem("cr.welcomed", "1"); localStorage.setItem("cr.analyticsAsked", "1");
  if (!localStorage.getItem("cr.recSeeded")) {
    localStorage.setItem("cr.recSeeded", "1");
    localStorage.setItem("cr.explainOff", "1");
  }
})();
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ease(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


class Take:
    """One recording: the screencast running, the pointer driven like a hand, marks for the camera and captions."""

    def __init__(self, ctx, page, name, base):
        self.ctx, self.page, self.name, self.base = ctx, page, name, base
        self.dir = tempfile.mkdtemp(prefix=f"spliced-take-{name}-")
        self.frames, self.events, self.marks = [], [], []
        self.pos = (W * 0.5, H + 30)
        self.cdp = ctx.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self._frame)

    def _frame(self, e):
        n = len(self.frames)
        path = os.path.join(self.dir, f"f{n:05d}.jpg")
        with open(path, "wb") as f:
            f.write(base64.b64decode(e["data"]))
        self.frames.append((e["metadata"]["timestamp"], path))
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
        except Exception:
            pass

    # ---- the hand
    def start(self):
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": W * DSF, "maxHeight": H * DSF, "everyNthFrame": 1})
        self.wait(0.4)
        self.t0 = self.now()

    def now(self):
        return self.page.evaluate("Date.now() / 1000")

    def wait(self, s):
        self.page.wait_for_timeout(int(s * 1000))
        self.flush()   # the app reloads a tab when the library is rebuilt: keep what the page logged so far

    def glide(self, x, y, dur=0.7):
        """Move the pointer to (x, y) as a hand would: eased, by the clock, about 60 steps a second."""
        x0, y0 = self.pos
        t0 = time.monotonic()
        while True:
            p = min(1.0, (time.monotonic() - t0) / dur)
            e = ease(p)
            self.page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            if p >= 1:
                break
            self.page.wait_for_timeout(12)
        self.pos = (x, y)

    def box(self, sel, nth=0):
        loc = self.page.locator(sel).nth(nth)
        loc.wait_for(state="visible", timeout=8000)
        b = loc.bounding_box()
        return b

    def to(self, sel, nth=0, dur=0.7, dx=0.5, dy=0.5):
        b = self.box(sel, nth)
        self.glide(b["x"] + b["width"] * dx, b["y"] + b["height"] * dy, dur)
        return b

    def click(self, sel=None, nth=0, dur=0.7, after=0.5, dx=0.5, dy=0.5):
        if sel:
            self.to(sel, nth, dur, dx, dy)
            self.wait(0.12)
        self.page.mouse.down()
        self.wait(0.08)
        self.page.mouse.up()
        self.wait(after)

    def type(self, text, delay=0.06):
        self.page.keyboard.type(text, delay=int(delay * 1000))

    def press(self, key, after=0.4):
        self.page.keyboard.press(key)
        self.wait(after)

    def mark(self, kind, **data):
        self.marks.append({"t": self.now(), "type": kind, **data})

    def focus(self, sel=None, rect=None, nth=0, pad=24, hold=None):
        """Frame this part of the screen from now on (the clip's camera eases there)."""
        if sel:
            b = self.box(sel, nth)
            rect = [b["x"] - pad, b["y"] - pad, b["width"] + 2 * pad, b["height"] + 2 * pad]
        self.mark("focus", rect=[round(v, 1) for v in (rect or [0, 0, W, H])])

    def wide(self):
        self.mark("focus", rect=[0, 0, W, H])

    def say(self, text):
        self.mark("say", text=text)

    def flush(self):
        """Collect the page's events (before a navigation drops them)."""
        try:
            self.events += self.page.evaluate("(window.__rec || []).splice(0)")
        except Exception:
            pass

    def goto(self, hash_, settle=1.2):
        self.flush()
        self.page.goto(f"{self.base}/app/{hash_}", wait_until="domcontentloaded")
        try:
            self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        self.wait(settle)

    def stop(self, out):
        self.flush()
        t1 = self.now()
        self.cdp.send("Page.stopScreencast")
        self.page.wait_for_timeout(200)
        frames = sorted(self.frames)
        if not frames:
            sys.exit(f"{self.name}: no frames came")
        t0 = self.t0
        # a frame shows until the next one: concat with durations, then a steady 30 fps
        lst = os.path.join(self.dir, "list.txt")
        with open(lst, "w") as f:
            first = max((i for i, (ts, _) in enumerate(frames) if ts <= t0), default=0)
            seq = frames[first:]
            for i, (ts, p) in enumerate(seq):
                nxt = seq[i + 1][0] if i + 1 < len(seq) else t1
                start = max(ts, t0)
                f.write(f"file '{p}'\nduration {max(0.001, nxt - start):.4f}\n")
            f.write(f"file '{seq[-1][1]}'\n")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf", f"fps={FPS},scale={W * DSF}:{H * DSF}:flags=lanczos,format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-movflags", "+faststart", out + ".mp4"], check=True)
        rel = lambda e: {**e, "t": round(e["t"] - t0, 3)}
        meta = {"take": self.name, "size": [W, H], "scale": DSF, "fps": FPS, "duration": round(t1 - t0, 3), "frames": len(frames),
                "events": [rel(e) for e in self.events if e["t"] >= t0 - 0.05], "marks": [rel(m) for m in self.marks]}
        with open(out + ".json", "w") as f:
            json.dump(meta, f, indent=1)
        shutil.rmtree(self.dir, ignore_errors=True)
        print(f"  {self.name}: {meta['duration']:.1f}s, {len(frames)} frames ({len(frames) / meta['duration']:.0f}/s)")


# ---------------------------------------------------------------- the takes
TAKES = {}


def take(fn):
    TAKES[fn.__name__.removeprefix("take_").replace("_", "-")] = fn
    return fn


@take
def take_probe(t):
    t.goto("#/scenes")
    t.start()
    t.to(".card", 0, dur=0.8)
    t.wait(1)


def card(t, title):
    """The index of the Library card whose scene is called this (its title is on the card's tooltip)."""
    i = t.page.evaluate("(s) => [...document.querySelectorAll('.card')].findIndex((c) => (c.innerText + ' ' + (c.title || '') + ' ' + (c.dataset.key || '')).includes(s))", title)
    if i < 0:
        raise SystemExit(f"{t.name}: no card for {title!r}")
    return i


def scrub(t, sel, nth=0, dur=1.6):
    """Run the pointer across a card from its left to its right edge: the card plays through its scene."""
    b = t.box(sel, nth)
    t.glide(b["x"] + b["width"] * 0.12, b["y"] + b["height"] * 0.55, 0.8)
    t.glide(b["x"] + b["width"] * 0.88, b["y"] + b["height"] * 0.5, dur)
    return b


def text_box(t, text, right_of=0, exact=True):
    """The box of the visible element that says exactly this, right of x (to skip the sidebar's)."""
    loc = t.page.get_by_text(text, exact=exact)
    for i in range(loc.count()):
        b = loc.nth(i).bounding_box()
        if b and b["width"] > 0 and b["x"] >= right_of and loc.nth(i).is_visible():
            return b
    raise SystemExit(f"{t.name}: nothing says {text!r}")


def click_at(t, b, dur=0.7, after=0.5, dx=0.5, dy=0.5):
    t.glide(b["x"] + b["width"] * dx, b["y"] + b["height"] * dy, dur)
    t.wait(0.12)
    t.click(after=after)


@take
def take_scenes(t):
    t.goto("#/scenes", settle=2)
    t.start()
    t.say("Every scene from the films you add")
    t.focus(rect=[262, 112, 790, 444])
    t.wait(0.6)
    b = scrub(t, ".card", card(t, "s02"), 1.8)
    t.wait(0.2)
    scrub(t, ".card", card(t, "s03"), 1.6)
    t.say("Click a tag to see every scene like it")
    i = card(t, "s05")
    t.to(".card", i, 0.8)
    t.wait(0.6)
    t.click(f".card >> nth={i} >> button.tag[title*='stagger-cascade']", dur=0.6, after=0.1)
    t.focus(rect=[262, 50, 1150, 450])
    t.glide(t.pos[0] + 260, t.pos[1] + 160, 0.9)
    t.wait(2.2)


@take
def take_scene(t):
    t.goto("#/scenes", settle=2)
    t.start()
    t.say("Open a scene to study it")
    i = card(t, "s05")
    t.to(".card", i, 0.9)
    t.wait(0.5)
    t.click(after=0.3)
    t.focus(rect=[900, 44, 540, 420])
    t.wait(2.6)
    t.say("It says what is on screen and how it moves")
    t.focus(rect=[900, 360, 540, 450])
    t.glide(1180, 700, 0.8)
    t.wait(1.4)
    t.say("Press N to keep a note on it")
    t.press("n", after=0.4)
    t.type("The pills, for our feature scene", 0.05)
    t.wait(1.6)
    t.wide()
    t.wait(1.2)


@take
def take_collection(t):
    t.goto("#/scenes", settle=2)
    t.start()
    t.say("Save a scene to a collection")
    i = card(t, "s01")
    b = t.box(".card", i)
    t.focus(rect=[b["x"] - 40, b["y"] - 60, 720, 405])
    t.to(".card", i, 0.9)
    t.wait(0.5)
    t.click(f".card >> nth={i} >> [data-a=coll]", dur=0.5, after=0.5)
    click_at(t, text_box(t, "Warm openings", right_of=240), 0.5, after=0.9)
    t.say("A collection is a mood board")
    t.wide()
    click_at(t, text_box(t, "Warm openings"), 1.0, after=0.6)
    t.focus(rect=[0, 30, 1000, 562])
    t.glide(760, 470, 0.9)
    t.wait(2.6)


@take
def take_build(t):
    project.half_built(t.root)
    t.goto("#/studio", settle=2)
    t.start()
    t.say("Every film you are making")
    t.focus(rect=[262, 60, 880, 495])
    b = text_box(t, "Spring launch", right_of=240)
    t.glide(b["x"] + 40, b["y"] - 80, 0.9)
    t.glide(b["x"] + 220, b["y"] - 70, 3.2)
    t.say("A film your AI is still making says so")
    b2 = text_box(t, "Onboarding tips", right_of=240)
    t.glide(b2["x"] + 130, b2["y"] - 70, 1.0)
    t.wait(2.4)


@take
def take_build_film(t):
    t.goto("#/studio", settle=2)
    t.start()
    b = text_box(t, "Spring launch", right_of=240)
    t.glide(b["x"] + 120, b["y"] - 80, 0.9)
    t.click(after=1.6)
    t.say("Your film, beside the scene it borrows")
    t.press(" ", after=0.2)
    t.glide(560, 640, 0.8)
    t.focus(rect=[90, 60, 930, 430])
    t.wait(4.6)
    t.say("Click a scene to go straight to it")
    t.wide()
    click_at(t, text_box(t, "The plan"), 0.9, after=0.2)
    t.wait(3.2)


@take
def take_notes(t):
    t.goto("#/studio/spring-launch", settle=2.5)
    ruler = t.box(".fv-tracks")
    t.start()
    t.say("Click the picture to leave a note")
    click_at(t, text_box(t, "Every task"), 0.9, after=1.0)
    f = t.box("iframe")
    t.focus(rect=[f["x"] - 30, f["y"] - 30, f["width"] + 60, f["height"] + 90])
    t.glide(f["x"] + f["width"] * 0.78, f["y"] + f["height"] * 0.42, 1.0)
    t.wait(0.3)
    t.click(after=0.6)
    t.type("Let the pills arrive a little slower", 0.045)
    t.wait(0.4)
    t.press("Enter", after=1.0)
    t.say("It is saved on the film, where your AI reads it")
    t.wide()
    t.glide(1240, 300, 1.0)
    t.wait(2.6)


@take
def take_export(t):
    t.goto("#/studio/spring-launch", settle=2.5)
    t.page.get_by_text("Every task", exact=True).first.click()
    t.page.mouse.move(700, 790)
    t.wait(1.2)
    t.start()
    t.say("Export saves the film as a file")
    t.click("[data-a=export]", dur=1.0, after=0.9)
    t.focus(rect=[330, 70, 780, 270])
    t.to(".xp-card", 0, 0.7)
    t.wait(0.8)
    t.click(".lb-btn.primary[data-a=go]", dur=0.7, after=0.4)
    t.say("It renders first, then it downloads")
    t.focus(rect=[1060, 0, 380, 214])
    t.glide(1250, 140, 0.8)
    try:
        with t.page.expect_download(timeout=180000):
            pass
    except Exception as e:
        print(f"  export: no download ({e.__class__.__name__})")
    t.wait(2.5)


@take
def take_new(t):
    t.goto("#/studio", settle=2)
    t.start()
    t.say("Lay out a new film, scene by scene")
    t.click("text=New film", dur=0.9, after=1.2)
    t.click("[data-a=add]", dur=0.8, after=0.6)
    t.focus(rect=[150, 50, 900, 506])
    t.page.locator(".sk-what").last.focus()
    t.type("Five tasks cascade in beside the headline", 0.04)
    t.wait(0.3)
    t.page.locator(".sk-words").last.focus()
    t.type("Every task in one place", 0.05)
    t.wait(0.4)
    t.say("Borrow a scene from the Library for it")
    t.click("[data-a=borrow]", dur=0.8, after=0.8)
    t.focus(rect=[420, 120, 600, 338])
    t.click(".sk-pickc[data-k$='/s05']", dur=0.9, after=1.2)
    t.say("Build the film hands it to your AI")
    t.wide()
    t.to("[data-a=build]", dur=1.0)
    t.focus(rect=[700, 0, 740, 416])
    t.wait(2.0)


@take
def take_add_reference(t):
    project.teaser(t.home)
    t.goto("#/scenes", settle=2)
    t.start()
    t.say("Add a film you like")
    t.click("#add-ref", dur=0.9, after=0.8)
    t.focus(sel=".imp-sheet", pad=30)
    t.click("[data-a=folder]", dur=0.8, after=0.8)
    t.page.locator("input[placeholder='~/Movies/references']").focus()
    t.type("~/Films/Acme", 0.07)
    t.wait(0.3)
    t.click("text=Look inside", dur=0.7, after=1.2)
    t.click("text=Bring in 1 file", dur=0.8, after=0.5)
    t.say("Spliced downloads it and cuts it into shots")
    job = None
    for _ in range(120):   # the machine pass, then the job waits for an AI
        t.wait(0.5)
        for f in glob.glob(os.path.join(t.root, ".cache", "imports", "*.json")):
            j = json.load(open(f))
            if j.get("status") == "waiting":
                job = j
        if job:
            break
    t.wait(1.0)
    t.say("Your AI writes each scene down")
    slug = job.get("slug") or job.get("film") or project.TEASER
    project.teaser_breakdown(t.root, slug)
    subprocess.run([sys.executable, os.path.join(REPO, "spliced", "cli.py"), "--project", t.root, "imports", "done", job["id"]],
                   env={**os.environ, "SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_NO_ANALYTICS": "1"}, capture_output=True)
    t.wait(3.5)
    t.press("Escape", after=0.6)
    t.wide()
    t.say("Its scenes are in the Library")
    click_at(t, text_box(t, "Films"), 1.0, after=1.2)
    b = text_box(t, "Spring teaser", right_of=240)
    click_at(t, b, 1.0, after=1.4)
    t.glide(760, 520, 0.8)
    t.wait(2.0)


take_add_reference.home = True


@take
def take_building(t):
    d = os.path.join(t.root, "videos", "holiday-offer")
    t.goto("#/new/" + urllib.parse.quote("Holiday offer"), settle=2.2)
    t.start()
    t.say("Build the film hands it to your AI")
    t.click("[data-a=build]", dur=1.0, after=0.6)
    t.focus(rect=[56, 44, 1000, 562])
    t.wait(1.9)
    t.say("Each scene shows as it is written")
    beats = project.beats_of(d)
    plan = [("headline", {"Launch day,<br>planned together": "Plan the holidays<br>early"}),
            ("feature-demo", {"Every task in one place": "Every team, one calendar"}),
            ("end-card", {"Plan it together.": "Two months free."})]
    for i, (beat, (src, words)) in enumerate(zip(beats, plan)):   # what an AI does, scene by scene
        project.sp(t.root, "film", "mark", "holiday-offer", beat, "wip")
        t.wait(1.2)
        project.write_scene(d, beat, src, words, hosts=beats if i == 0 else None)
        project.sp(t.root, "film", "mark", "holiday-offer", beat, "review")
        t.wait(1.6)
    t.say("Then it plays, and you leave notes")
    t.wait(0.8)
    t.click("[data-a=play]", dur=0.9, after=0.2)
    t.glide(560, 640, 0.8)
    t.wait(4.5)


@take
def take_assets(t):
    t.goto("#/assets", settle=2)
    t.start()
    t.say("Every picture, clip and sound your films use")
    t.focus(rect=[262, 60, 1150, 520])
    for i in (0, 2, 3):
        t.to(".as-tile", i, 0.9)
        t.wait(0.9)
    t.say("Find one by its name, or by where it is from")
    t.click("input.as-search, .as-search input", dur=0.9, after=0.3)
    t.type("pills", 0.09)
    t.wait(2.4)


@take
def take_profiles(t):
    t.goto("#/profiles", settle=2)
    t.start()
    t.say("A profile is the look your films are made in")
    t.focus(rect=[262, 60, 760, 428])
    b = text_box(t, "Acme", right_of=240)
    t.glide(b["x"] + 80, b["y"] - 60, 1.0)
    t.wait(0.8)
    t.click(after=1.2)
    t.say("Its colours, type, motion and the rules it learned")
    t.focus(rect=[262, 100, 1150, 600])
    t.glide(560, 450, 1.0)
    t.wait(1.0)
    t.say("Teach it a rule, and every film follows it")
    t.click("input[placeholder^='Add a rule']", dur=0.9, after=0.3)
    t.focus(rect=[700, 420, 700, 394])
    t.type("Never more than five words on screen", 0.05)
    t.press("Enter", after=1.6)


# ---------------------------------------------------------------- running them
def serve(root, tmp, home=False):
    port = free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
    env.update({"SPLICED_PROJECT": root, "SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_NO_ANALYTICS": "1", "SPLICED_PICKER": "false",
                "XDG_CONFIG_HOME": os.path.join(tmp, "config")})
    if home:   # its own home folder, so a path typed as ~/... is the take's (renders need the real one: npx's cache)
        env.setdefault("UV_CACHE_DIR", os.path.expanduser("~/.cache/uv"))   # the machine pass runs with uv: keep its cache
        env["HOME"] = os.path.join(tmp, "home")
        os.makedirs(env["HOME"], exist_ok=True)
    log = open(os.path.join(tmp, "server.log"), "w")
    server = subprocess.Popen([sys.executable, os.path.join(REPO, "spliced", "toolbox.py"), "--port", str(port), "--no-open"],
                              env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/info", timeout=1)
            return server, base
        except Exception:
            time.sleep(0.2)
    server.terminate()
    sys.exit("the server didn't start:\n" + open(log.name).read())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--list" in sys.argv:
        print("\n".join(TAKES))
        return
    names = args or [n for n in TAKES if n != "probe"]
    unknown = [n for n in names if n not in TAKES]
    if unknown:
        sys.exit(f"no take named {', '.join(unknown)}; --list shows them")
    tmp = tempfile.mkdtemp(prefix="spliced-rec-")
    with sync_playwright() as p:
        browser = p.chromium.launch()   # Playwright's own Chromium, headless: never the installed browser
        base_root = os.path.join(FOOTAGE, "cache", "acme")   # built once; --rebuild (or deleting it) builds it again
        if "--rebuild" in sys.argv or not os.path.isdir(base_root):
            shutil.rmtree(base_root, ignore_errors=True)
            os.makedirs(base_root)
            print("building the made-up project")
            project.build(base_root, browser)
        for name in names:
            root = os.path.join(tmp, f"run-{name}", "acme")
            shutil.copytree(base_root, root)   # copy2: times kept, so the render stays newer than the code
            home = getattr(TAKES[name], "home", False)
            server, base = serve(root, os.path.dirname(root), home)
            try:
                ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=DSF, color_scheme="dark", accept_downloads=True)
                ctx.add_init_script(SPY)
                # the free footage libraries are other people's pictures: never in a recording
                ctx.route("**/api/stock/**", lambda r: r.fulfill(status=200, content_type="application/json", body='{"sources": [], "results": []}'))
                page = ctx.new_page()
                t = Take(ctx, page, name, base)
                t.root, t.home = root, os.path.join(os.path.dirname(root), "home")
                TAKES[name](t)
                t.stop(os.path.join(FOOTAGE, name))
                ctx.close()
            finally:
                server.terminate()
                server.wait()
        browser.close()
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
