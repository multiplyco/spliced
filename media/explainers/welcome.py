# /// script
# requires-python = ">=3.10"
# ///
"""The Welcome film (spliced/web/intro.mp4): the app's first minute, made of the real app's footage.

  uv run media/explainers/welcome.py             # write welcome/, render it, and encode intro.mp4 and intro.jpg
  uv run media/explainers/welcome.py --preview   # write welcome/ and open it in the HyperFrames preview

The plan is welcome.json: each scene names a take and the spans of it to keep, and the words above the window. This
writes a HyperFrames project in welcome/ (index.html and one composition per scene) from it and the takes in footage/:
the app in a window, its own camera easing to what each take marked, the pointer, a ring on each click, and a UI sound
on each real click and typing run. The music is the example film's own score, extended on its bar lines so its final
hit lands on the end card. SPEC.md in welcome/ says why it looks the way it does.
"""
import html, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FOOTAGE = os.path.join(HERE, "footage")
OUT = os.path.join(HERE, "welcome")
STARTER = os.path.join(REPO, "starter", "films", "splice-explainer", "public")
sys.path.insert(0, HERE)
import clips  # noqa: E402  (keep_map, cursor_moves, camera)

W, H = 1920, 1080
WIN = (240, 236, 1440, 810)      # the app's window in the frame: x, y, w, h (the footage's own CSS size, so 1:1)
FPS = 30
OVER = 0.4                       # each scene arrives over the last one's final 0.4 s


def plan():
    return json.load(open(os.path.join(HERE, "welcome.json")))


SCENE = """<!doctype html>
<html>
<body>
<template>
<style>
  #root {{ position: absolute; inset: 0; font-family: Inter, sans-serif; }}
  #root .win {{ position: absolute; left: {wx}px; top: {wy}px; width: {ww}px; height: {wh}px; overflow: hidden; border-radius: 14px; background: #0E0E10;
               transform-origin: 0 0; }}
  #root .world {{ position: absolute; left: 0; top: 0; width: {fw}px; height: {fh}px; transform-origin: 0 0; }}
  #root .world video {{ position: absolute; left: 0; top: 0; width: {fw}px; height: {fh}px; }}
  #root .cur {{ position: absolute; left: 0; top: 0; width: 30px; height: 30px; margin: -2px 0 0 -4px; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.5)); }}
  #root .cur svg {{ display: block; width: 30px; height: 30px; transform-origin: 4px 2px; }}
  #root .ring {{ position: absolute; left: 0; top: 0; width: 46px; height: 46px; margin: -23px 0 0 -23px; border-radius: 50%; border: 3px solid #DFFF1A; opacity: 0; }}
  #root .words {{ position: absolute; left: 0; right: 0; top: 64px; text-align: center; }}
  #root .l1 {{ font-size: 64px; line-height: 1.05; font-weight: 700; letter-spacing: -0.035em; color: #FFFFFF; }}
  #root .l2 {{ margin-top: 14px; font-size: 30px; line-height: 1.2; font-weight: 400; letter-spacing: -0.01em; color: #9C9CA3; }}
</style>
<div id="root" data-composition-id="{id}" data-width="{W}" data-height="{H}">
  <div class="win" id="{id}-win">
    <div class="world" id="{id}-world">
{videos}
      <div class="cur" id="{id}-cur"><svg viewBox="0 0 24 24"><path d="M3.5 2.2 L3.5 19.6 L8.2 15.3 L11.1 21.8 L14.2 20.4 L11.4 14.1 L17.8 13.6 Z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg></div>
{rings}
    </div>
  </div>
  <div class="words" id="{id}-words"><div class="l1" id="{id}-l1">{l1}</div><div class="l2" id="{id}-l2">{l2}</div></div>
</div>
<script>
(() => {{
  const id = "{id}", CAM = {cam}, MOVES = {moves}, CLICKS = {clicks}, DUR = {dur}, ENTER = {enter}, MORPH = {morph}, EXIT = {exit_};
  const q = (s) => document.querySelector('[data-composition-id="{id}"] ' + s);
  const tl = gsap.timeline({{ paused: true }});
  tl.set(q(".world"), {{ x: CAM[0].x, y: CAM[0].y, scale: CAM[0].s }}, 0);
  CAM.slice(1).forEach((c) => tl.to(q(".world"), {{ x: c.x, y: c.y, scale: c.s, duration: 0.8, ease: "power3.inOut" }}, Math.max(0, c.t - 0.15)));
  const first = MOVES.find((m) => m.x0 != null) || {{ x0: {fw} / 2, y0: {fh} + 40 }};
  tl.set(q(".cur"), {{ x: first.x0, y: first.y0 }}, 0);
  MOVES.forEach((m) => m.d ? tl.fromTo(q(".cur"), {{ x: m.x0, y: m.y0 }}, {{ x: m.x, y: m.y, duration: m.d, ease: "power2.inOut", immediateRender: false }}, m.t)
                          : tl.set(q(".cur"), {{ x: m.x, y: m.y }}, m.t));
  CLICKS.forEach((c, i) => {{
    tl.fromTo(q(".cur svg"), {{ scale: 1 }}, {{ scale: 0.82, duration: 0.08, ease: "power1.out", immediateRender: false }}, c.t);
    tl.to(q(".cur svg"), {{ scale: 1, duration: 0.18, ease: "power2.out" }}, c.t + 0.1);
    tl.fromTo(q("#" + id + "-ring" + i), {{ x: c.x, y: c.y, scale: 0.4, opacity: 0.9 }}, {{ scale: 1.5, opacity: 0, duration: 0.55, ease: "power2.out", immediateRender: false }}, c.t);
  }});
  if (MORPH) {{
    // the film opens on the app filling the frame, then it settles into its window as the words arrive
    tl.fromTo(q(".win"), {{ x: -{wx}, y: -{wy}, scale: {full}, borderRadius: 0 }}, {{ x: 0, y: 0, scale: 1, borderRadius: 14, duration: 1.0, ease: "power3.inOut", immediateRender: true }}, MORPH);
    tl.fromTo([q(".l1"), q(".l2")], {{ y: 24, opacity: 0, filter: "blur(8px)" }}, {{ y: 0, opacity: 1, filter: "blur(0px)", duration: 0.7, ease: "power3.out", stagger: 0.12, immediateRender: true }}, MORPH + 0.45);
  }} else if (ENTER) {{
    tl.fromTo(q(".win"), {{ opacity: 0, scale: 0.985, x: {ww} * 0.0075, y: {wh} * 0.0075 }}, {{ opacity: 1, scale: 1, x: 0, y: 0, duration: 0.4, ease: "power2.out", immediateRender: true }}, 0);
    tl.fromTo([q(".l1"), q(".l2")], {{ y: 22, opacity: 0, filter: "blur(8px)" }}, {{ y: 0, opacity: 1, filter: "blur(0px)", duration: 0.6, ease: "power3.out", stagger: 0.1, immediateRender: true }}, 0.15);
  }}
  if (EXIT) tl.to([q(".win"), q(".words")], {{ opacity: 0, scale: 0.97, duration: 0.6, ease: "power2.in" }}, DUR - 0.65);
  window.__timelines[id] = tl;
}})();
</script>
</template>
</body>
</html>
"""

END = """<!doctype html>
<html>
<body>
<template>
<style>
  #root {{ position: absolute; inset: 0; font-family: Inter, sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
  #root .lock {{ width: 640px; }}
  #root .lock img {{ display: block; width: 100%; }}
  #root .tag {{ margin-top: 40px; font-size: 40px; font-weight: 500; letter-spacing: -0.02em; color: #C9C9CE; }}
  #root .tag span {{ display: inline-block; }}
</style>
<div id="root" data-composition-id="end" data-width="{W}" data-height="{H}">
  <div class="lock" id="end-lock"><img src="assets/lockup.svg" alt="Spliced"></div>
  <div class="tag" id="end-tag"><span>Study it.</span> <span>Name it.</span> <span>Make it.</span></div>
</div>
<script>
(() => {{
  const q = (s) => document.querySelectorAll('[data-composition-id="end"] ' + s);
  const tl = gsap.timeline({{ paused: true }});
  tl.fromTo(q(".lock"), {{ scale: 0.92, opacity: 0, filter: "blur(10px)" }}, {{ scale: 1, opacity: 1, filter: "blur(0px)", duration: 0.9, ease: "power3.out", immediateRender: true }}, 0.05);
  tl.fromTo(q(".tag span"), {{ y: 16, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.55, ease: "power3.out", stagger: 0.5, immediateRender: true }}, 0.9);
  tl.to(q(".lock"), {{ scale: 1.03, duration: 4, ease: "none" }}, 0.95);
  window.__timelines["end"] = tl;
}})();
</script>
</template>
</body>
</html>
"""

INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Spliced: welcome</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
  html, body {{ margin: 0; background: #0B0B0C; }}
  #main {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #0B0B0C; }}
  #stage {{ position: absolute; inset: 0; z-index: 0; background: radial-gradient(120% 90% at 50% 100%, #17171A 0%, #0B0B0C 60%); }}
  #frame {{ position: absolute; left: {wx}px; top: {wy}px; width: {ww}px; height: {wh}px; border-radius: 14px; box-shadow: 0 0 0 1px rgba(255,255,255,0.09), 0 40px 120px rgba(0,0,0,0.55); opacity: 0; }}
  #fade {{ position: absolute; inset: 0; background: #0B0B0C; opacity: 0; pointer-events: none; }}
</style>
</head>
<body>
<div id="main" data-composition-id="main" data-start="0" data-width="{W}" data-height="{H}" data-duration="{dur}">
  <div id="stage"></div>
  <div id="frame"></div>
{hosts}
  <audio id="score" src="assets/score.mp3" data-start="0" data-duration="{dur}" data-track-index="10" data-volume="0.85"></audio>
{sfx}
  <div id="fade"></div>
</div>
<script>
  const tl = gsap.timeline({{ paused: true }});
  tl.fromTo("#frame", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.6, ease: "power2.out", immediateRender: true }}, {morph} + 0.4);
  tl.to("#frame", {{ opacity: 0, duration: 0.5, ease: "power2.in" }}, {end} - 0.5);
  tl.fromTo("#fade", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.8, ease: "none", immediateRender: false }}, {dur} - 0.8);
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
</script>
</body>
</html>
"""


def score(path, parts):
    """The bed: spans of the score, joined with 10 ms fades so no seam clicks."""
    src = os.path.join(STARTER, "audio", "score-deep-techno.mp3")
    chains, labels = [], []
    for i, (a, b) in enumerate(parts):
        chains.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={b - a - 0.01}:d=0.01[p{i}]")
        labels.append(f"[p{i}]")
    fc = ";".join(chains) + ";" + "".join(labels) + f"concat=n={len(parts)}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "160k", path], check=True)


def scene_html(s, start, first, last):
    meta = json.load(open(os.path.join(FOOTAGE, s["take"] + ".json")))
    fw, fh = meta["size"]
    f, dur, spans = clips.keep_map(s["spans"], meta["duration"])
    pad = 0 if first else OVER
    videos = "\n".join(f'      <video id="{s["id"]}-v{i}" class="clip" muted playsinline src="assets/{s["take"]}.mp4" data-start="{at:.3f}" '
                       f'data-duration="{b - a:.3f}" data-media-start="{a:.3f}" data-track-index="0"></video>' for i, (a, b, at) in enumerate(spans))
    clicks = [{"t": round(f(e["t"]), 3), "x": e["x"], "y": e["y"]} for e in meta["events"] if e["type"] == "down" and f(e["t"], False) is not None]
    rings = "\n".join(f'      <div class="ring" id="{s["id"]}-ring{i}"></div>' for i in range(len(clicks)))
    cam = clips.camera(meta["marks"], f, (fw, fh), out=(WIN[2], WIN[3]), t0=spans[0][0])
    page = SCENE.format(id=s["id"], W=W, H=H, wx=WIN[0], wy=WIN[1], ww=WIN[2], wh=WIN[3], fw=fw, fh=fh, videos=videos, rings=rings,
                        l1=html.escape(s["words"][0]), l2=html.escape(s["words"][1] if len(s["words"]) > 1 else ""),
                        cam=json.dumps(cam), moves=json.dumps(clips.cursor_moves(meta["events"], f)), clicks=json.dumps(clicks), dur=round(dur, 3),
                        enter="true" if not first else "false", morph=json.dumps(s.get("morph")), full=round(W / WIN[2], 5),
                        exit_="true" if last else "false")
    # the sounds this scene makes: a click on each click, a run of keys while typing
    keys = [e for e in meta["events"] if e["type"] == "key" and f(e["t"], False) is not None]
    runs, cur = [], []
    for k in keys:
        if cur and k["t"] - cur[-1]["t"] > 0.4:
            runs.append(cur)
            cur = []
        cur.append(k)
    if cur:
        runs.append(cur)
    sfx = [("click", start + c["t"]) for c in clicks] + [("keys", start + f(r[0]["t"]), f(r[-1]["t"]) - f(r[0]["t"])) for r in runs if len(r) > 2]
    return page, dur, sfx


def build():
    p = plan()
    shutil.rmtree(os.path.join(OUT, "compositions"), ignore_errors=True)
    os.makedirs(os.path.join(OUT, "compositions"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "assets"), exist_ok=True)
    for take in {s["take"] for s in p["scenes"]}:
        dst = os.path.join(OUT, "assets", take + ".mp4")
        if os.path.exists(dst):
            os.remove(dst)
        os.link(os.path.join(FOOTAGE, take + ".mp4"), dst)
    shutil.copy(os.path.join(REPO, "spliced", "web", "brand", "splice-lockup-horizontal-white.svg"), os.path.join(OUT, "assets", "lockup.svg"))
    for fx in ("add-click", "search-click", "render-click", "type-note", "whip"):
        shutil.copy(os.path.join(STARTER, "audio", "fx", fx + ".wav"), os.path.join(OUT, "assets", fx + ".wav"))

    hosts, sfx, t = [], [], 0.0
    for i, s in enumerate(p["scenes"]):
        page, dur, fx = scene_html(s, t, i == 0, i == len(p["scenes"]) - 1)
        open(os.path.join(OUT, "compositions", f"{s['id']}.html"), "w").write(page)
        start, slot = t, dur
        hosts.append(f'  <div id="{s["id"]}" data-composition-id="{s["id"]}" data-composition-src="compositions/{s["id"]}.html" data-start="{start:.3f}" '
                     f'data-duration="{slot:.3f}" data-track-index="{1 + i % 2}" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; z-index: {i + 2}"></div>')
        sfx += fx
        if i and s.get("whoosh"):
            sfx.append(("whoosh", t - 0.2))
        t += dur - OVER
        print(f"  {s['id']:10} {start:6.2f} to {start + dur:6.2f}")
    end_at = round(t + OVER - 0.3, 3)
    open(os.path.join(OUT, "compositions", "end.html"), "w").write(END.format(W=W, H=H))
    total = round(end_at + p["end"], 3)
    hosts.append(f'  <div id="end" data-composition-id="end" data-composition-src="compositions/end.html" data-start="{end_at:.3f}" data-duration="{p["end"]}" '
                 f'data-track-index="3" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; z-index: 50"></div>')
    score(os.path.join(OUT, "assets", "score.mp3"), p["score"])
    rows, clicks = [], ["add-click", "search-click", "render-click"]
    for i, (kind, at, *rest) in enumerate(sorted(sfx, key=lambda x: x[1])):
        if kind == "click":
            name, d, vol = clicks[i % 3], 0.12, 1.6
        elif kind == "keys":
            name, d, vol = "type-note", min(1.47, max(0.3, rest[0])), 1.2
        else:
            name, d, vol = "whip", 1.0, 0.8
        lane = 12 if kind == "whoosh" else 11
        rows.append(f'  <audio id="fx{i}" src="assets/{name}.wav" data-start="{max(0, at + 1 / FPS):.3f}" data-duration="{d:.3f}" data-track-index="{lane}" data-volume="{vol}"></audio>')
    open(os.path.join(OUT, "index.html"), "w").write(INDEX.format(W=W, H=H, wx=WIN[0], wy=WIN[1], ww=WIN[2], wh=WIN[3], dur=total, hosts="\n".join(hosts),
                                                                   sfx="\n".join(rows), morph=p["scenes"][0].get("morph") or 0, end=end_at))
    print(f"welcome/: {len(p['scenes'])} scenes, the end card at {end_at:.2f}s, {total:.2f}s in all")
    return total


def render():
    raw = os.path.join(OUT, "render.mp4")
    clips.hf("render", "--output", raw, "--quality", "delivery", cwd=OUT)
    web = os.path.join(REPO, "spliced", "web")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-preset", "veryslow", "-crf", "26",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "112k", "-movflags", "+faststart", os.path.join(web, "intro.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(web, "intro.mp4"), "-frames:v", "1", "-q:v", "4", os.path.join(web, "intro.jpg")], check=True)
    print(f"  spliced/web/intro.mp4  {os.path.getsize(os.path.join(web, 'intro.mp4')) // 1024} KB")


if __name__ == "__main__":
    build()
    if "--preview" in sys.argv:
        clips.hf("preview", cwd=OUT)
    elif "--no-render" not in sys.argv:
        render()
