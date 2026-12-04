"""How many tokens does it take an agent to make a film? Runs a headless Claude Code session per brief and counts.

  python3 scripts/token_bench.py --setup upstream --brief all
  python3 scripts/token_bench.py --setup upstream --brief teaser --model sonnet
  python3 scripts/token_bench.py --report .cache/token-bench/*/results.json         one table of earlier runs
  python3 scripts/token_bench.py --setup spliced --brief all --score                 cost and quality
  python3 scripts/token_bench.py --score-only .cache/token-bench/*/results.json --reviews 2   score earlier films

Quality, so a cheaper run can't hide a worse film: with --score (or --score-only on earlier runs) each rendered film
is cut into a contact sheet (eight frames evenly spaced, tiled 4x2) and a separate headless session (--review-model,
default opus) reads the sheet and the brief and scores it against RUBRIC: five criteria from 1 to 5 and an overall
mark out of 10. The review is blind: it sees the brief and the frames, never which setup made the film. --reviews N
asks N independent reviews and keeps their mean and spread, which says how much one review can be trusted. The
review's own cost is kept beside the film's.

Each brief (scripts/token_bench_briefs.json, all for made-up companies) is run in a fresh scratch folder outside the
repo, so nothing in the repo, the person's projects or their global settings is read or changed:

  upstream   the HyperFrames skills as published (every skill in --skills-dir whose SKILL.md says "HyperFrames"),
             linked into the scratch folder's .claude/skills, driving the HyperFrames CLI pinned to HF below.
  spliced    Spliced's own setup: the scratch folder is a Spliced project (`spliced init`, `agents install`: the
             make-film-hf skill and AGENTS.md), with this checkout's `spliced` on the PATH. The agent writes a plan
             (film.json) and drives `spliced film` commands; HyperFrames runs pinned, as in upstream.
  spliced-code  the same Spliced project, the film written as code on Spliced's HyperFrames film kit (`spliced film
             kit`: compositions per beat, the profile's motion, the 3D), as the make-film-hf skill makes a film.
  spliced-refs  as a person works in Spliced: a HyperFrames project with a reference film in its library (the example
             film that ships with Spliced, starter/films/splice-explainer, broken down from its own storyboard: ours,
             nothing of anyone else's), a profile, and a board whose beats name the reference scenes they borrow. The
             agent gets the board's build prompt, as the app's Copy build prompt gives it. Only briefs with a "board".

The session loads only that folder's settings and skills (--setting-sources project), no MCP server
(--strict-mcp-config), runs without permission prompts in that folder, and is told to ask nothing, render to out.mp4
at draft quality, and send HyperFrames no usage note. Its environment switches off the CLI's telemetry, update check
and skill installer.

What is counted, from the session's stream-json: input, output, cache-write and cache-read tokens (the final result's
per-model totals when the session finished, which include side calls and subagents; else the sum over the stream's
assistant messages, whose output counts are low: each carries the usage as it stood at its first block), turns, tool
calls, the cost the session reports, and the wall time. A run succeeds when out.mp4 exists, is not empty, and ffprobe
gives a length within 20% of the brief's. A run past --timeout (60 minutes) is stopped and kept with its tokens so
far. Anything the session left running in its folder (a preview server, a warm browser) is stopped after it.

Writes <out>/results.json, each session's stream (<brief>.jsonl) and film (<brief>.mp4), and prints a Markdown table.
Standard library only. Needs claude, node 22+ (npx) and ffprobe on PATH (and ffmpeg to score). It spends real tokens.
"""
import argparse, datetime, json, os, re, shutil, signal, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEFS = os.path.join(REPO, "scripts", "token_bench_briefs.json")
HF = "hyperframes@0.10.0"
TIMEOUT = 60 * 60
TOLERANCE = 0.2
# the HyperFrames CLI's own switches: no telemetry, no update check, no skills installed anywhere; npx asks nothing
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
         "HYPERFRAMES_SKIP_SKILLS": "1", "npm_config_yes": "true"}
TOKENS = ("input", "output", "cache_creation", "cache_read")
# what a reviewer scores a film on, each from 1 (poor) to 5 (excellent), from a contact sheet of its frames
RUBRIC = (
    ("hierarchy", "Hierarchy and legibility: one clear focal point per frame, words large enough and on calm ground, "
                  "readable at a glance at the delivered size."),
    ("beats", "The brief's beats: every beat the brief asks for is on screen, in the order it asks, with its words."),
    ("craft", "Visual craft: illustration, layout, type and colour look designed for this film, not like a template "
              "or a default."),
    ("motion", "Motion, as far as the sequence shows it: frames differ with purpose, variety across beats, "
               "transitions that carry the story rather than repeat one move."),
    ("fit", "Brand and tone: the look and the words fit what the brief says about the product, audience and mood."),
)
SHEET_FRAMES, SHEET_COLS, SHEET_WIDTH, SHEET_MAX_BYTES = 8, 4, 480, 400_000
REVIEW_MODEL = "opus"
REVIEW_TIMEOUT = 10 * 60


def load_briefs(path=BRIEFS):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def upstream_skills(skills_dir):
    """The published HyperFrames skills in skills_dir: each folder whose SKILL.md names HyperFrames."""
    names = []
    for n in sorted(os.listdir(skills_dir)):
        p = os.path.join(skills_dir, n, "SKILL.md")
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                if "HyperFrames" in f.read():
                    names.append(n)
    return names


def setup_upstream(scratch, skills_dir):
    """Link the upstream skills into the scratch folder's project skills. Nothing global is touched."""
    names = upstream_skills(skills_dir)
    if not names:
        raise SystemExit(f"no HyperFrames skills in {skills_dir} (--skills-dir)")
    target = os.path.join(scratch, ".claude", "skills")
    os.makedirs(target, exist_ok=True)
    for n in names:
        os.symlink(os.path.realpath(os.path.join(skills_dir, n)), os.path.join(target, n))
    return names


APPS = {"spliced-web": os.path.join(REPO, "spliced", "web")}   # a brief's product, whose real code its film rebuilds


def setup_spliced(scratch, brief=None):
    """Make the scratch folder a Spliced project with this checkout's skills, and put a `spliced` command for this
    checkout in scratch/.bench-bin (added to the session's PATH by run_brief). Nothing global is touched. A brief that
    names its product's code ("app") gets a copy of it in product/ (no films: the film rebuilds screens, never lifts
    frames), named in spliced.json as the project's "app", as a person points Spliced at their product."""
    cli = os.path.join(REPO, "spliced", "cli.py")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
    env["SPLICED_NO_UPDATE_CHECK"] = "1"
    for args in (["init", scratch, "--name", "Bench"], ["--project", scratch, "agents", "install"]):
        r = subprocess.run([sys.executable, cli, *args], capture_output=True, text=True, env=env, cwd=scratch, timeout=300)
        if r.returncode:
            raise SystemExit(f"spliced {' '.join(args[:3])} failed in {scratch}:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    app = APPS.get((brief or {}).get("app") or "")
    if app:
        dst = os.path.join(scratch, "product", os.path.basename(app))
        shutil.copytree(app, dst, ignore=shutil.ignore_patterns("*.mp4", "*.mov", "*.webm", "__pycache__", ".*"))
        cfg_p = os.path.join(scratch, "spliced.json")
        with open(cfg_p) as f:
            cfg = json.load(f)
        cfg["app"] = {"code": dst}
        with open(cfg_p, "w") as f:
            json.dump(cfg, f, indent=1)
    bindir = os.path.join(scratch, ".bench-bin")
    os.makedirs(bindir, exist_ok=True)
    shim = os.path.join(bindir, "spliced")
    with open(shim, "w") as f:
        f.write(f'#!/bin/sh\nexec "{sys.executable}" "{cli}" "$@"\n')
    os.chmod(shim, 0o755)
    skills = os.path.join(scratch, ".claude", "skills")
    return sorted(n for n in os.listdir(skills) if not n.startswith(".")) if os.path.isdir(skills) else []


STARTER = os.path.join(REPO, "starter", "films", "splice-explainer")
INTRO = os.path.join(REPO, "spliced", "web", "intro.mp4")   # the example film, rendered: the reference's video


def bench_reference(scratch, slug):
    """The example film as a reference in the scratch project's library: its scenes are its beats (cues.json), each
    described from its storyboard (what is on screen and how it moves) and the move its BRIEF.md names, with a frame
    from the middle of each cut from its render. Ours, so free to borrow; made fresh each run, so it never drifts."""
    with open(os.path.join(STARTER, "src", "storyboard.json")) as f:
        beats = {b["id"]: b for b in json.load(f)["beats"]}
    with open(os.path.join(STARTER, "src", "cues.json")) as f:
        cues = json.load(f)
    with open(os.path.join(STARTER, "src", "BRIEF.md")) as f:
        brief_md = f.read()
    moves = {m.group(1): m.group(2) for m in re.finditer(r"^\| \d+ \| ([a-z-]+) \| ([^|]+?) \|", brief_md, re.M)}
    d = os.path.join(scratch, "library", "references", slug)
    os.makedirs(os.path.join(d, "scenes"), exist_ok=True)
    os.makedirs(os.path.join(scratch, "reference"), exist_ok=True)
    shutil.copy(INTRO, os.path.join(scratch, "reference", f"{slug}.mp4"))
    # each beat in the library's own words (TAXONOMY.md): role, subject, motion, how it cuts in, its type
    tags = {
        "open-a-caret": ("cold-open", ["typography", "cursor"], ["typewriter", "blur-in"], "hard-cut", ["centered-headline"]),
        "paste-a-link": ("feature-demo", ["ui-rebuild", "cursor"], ["arrive-soft", "ui-interaction"], "whip-pan", ["type-in-ui"]),
        "cut-into-scenes": ("feature-demo", ["ui-fragment"], ["stagger-cascade", "mask-reveal"], "hard-cut", ["centered-headline"]),
        "name-every-move": ("feature-demo", ["ui-fragment"], ["shared-element", "slot-reel"], "shared-element-carry", ["inline-icon-chips"]),
        "find-it": ("feature-demo", ["ui-rebuild", "cursor"], ["ui-interaction", "data-reshuffle"], "hard-cut", ["type-in-ui"]),
        "board-it": ("use-case", ["ui-rebuild"], ["physics-tumble", "data-reshuffle"], "blur-dissolve", ["left-aligned-headline"]),
        "with-claude": ("use-case", ["ui-rebuild", "cursor"], ["ui-interaction", "stagger-cascade"], "hard-cut", ["type-in-ui"]),
        "build-view": ("feature-demo", ["ui-rebuild"], ["arrive-soft"], "blur-dissolve", ["label-callout"]),
        "end-card": ("end-card", ["logo"], ["stagger-cascade", "arrive-soft"], "hard-cut", ["centered-headline"]),
    }
    scenes = []
    for i, (bid, (a, b)) in enumerate(sorted(cues["scenes"].items(), key=lambda kv: kv[1][0]), 1):
        role, subject, motion, cut_in, type_t = tags.get(bid, ("feature-demo", ["ui-rebuild"], ["arrive-soft"], "hard-cut", ["centered-headline"]))
        sid, beat = f"s{i:02d}", beats.get(bid, {})
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(a + b) / 2:.2f}", "-i", INTRO, "-frames:v", "1", "-vf", "scale=640:-1",
                        os.path.join(d, "scenes", f"{sid}.jpg")], check=True)
        scenes.append({"id": sid, "start": a, "end": b, "title": beat.get("title") or bid, "role": role, "world": "dark-stage",
                       "subject": subject, "camera": ["locked"], "motion": motion, "transition_in": cut_in, "type_treatment": type_t,
                       "pace": "medium", "energy": "steady", "sound_sync": ["sfx-per-element"], "production": ["code-only"], "palette": ["#0B0F14", "#DFFF1A"],
                       "on_screen": beat.get("on_screen", ""), "how_it_moves": beat.get("on_screen", ""),
                       "recreate": moves.get(bid, ""), "steal": 3})
    news = re.search(r"\*\*News:\*\* (.+)", brief_md)
    breakdown = {"title": "Spliced: how it works", "brand": "Spliced", "source": "the example film that ships with Spliced",
                 "file": f"reference/{slug}.mp4", "duration": cues["duration"], "format": "16x9", "category": "explainer",
                 "voice": "on-screen-type-only", "music_feel": ["driving-electronic"], "summary": news.group(1) if news else "",
                 "tempo": {}, "structure": "A caret, then the product shown move by move, each beat one idea, then the mark.",
                 "style_signature": {"palette": [{"hex": "#0B0F14", "name": "ink"}, {"hex": "#DFFF1A", "name": "volt"}],
                                     "type": "Wide uppercase headlines, a plain UI face, mono labels.",
                                     "motion": "Things arrive fast and settle long; words sharpen in; no bounce."},
                 "signature_moves": [], "takeaways": [], "scenes": scenes}
    with open(os.path.join(d, "breakdown.json"), "w") as f:
        json.dump(breakdown, f, indent=1)


def setup_spliced_refs(scratch, brief):
    """A Spliced project as a person has it: HyperFrames, a reference in the library, a profile, and the brief's board.
    Returns the board as `spliced board show --md` prints it (the build prompt carries it)."""
    linked = setup_spliced(scratch, brief)
    cli = os.path.join(REPO, "spliced", "cli.py")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
    env["SPLICED_NO_UPDATE_CHECK"] = "1"

    def run(*args):
        r = subprocess.run([sys.executable, cli, "--project", scratch, *args], capture_output=True, text=True, env=env, cwd=scratch, timeout=300)
        if r.returncode:
            raise SystemExit(f"spliced {' '.join(args[:3])} failed in {scratch}:\n{r.stdout[-800:]}{r.stderr[-800:]}")
        return r.stdout

    board = brief["board"]
    run("kit", "engine", "hyperframes")
    bench_reference(scratch, board["reference"])
    run("library")
    pr = board["profile"]
    run("profile", "new", pr["name"], "--motion", pr["motion"], "--default")
    slug = re.sub(r"[^a-z0-9]+", "-", pr["name"].lower()).strip("-")
    run("profile", "set", slug, "--palette", pr["palette"], "--font", pr["font"], "--font-source", "google",
        *(["--text-font", pr["text_font"], "--text-font-source", "google"] if pr.get("text_font") else []))
    run("board", "new", board["name"], "--style", slug, "--motion", pr["motion"], "--news", board["news"],
        "--audience", board["audience"], "--aspect", brief["format"], "--length", str(brief["seconds"]))
    for b in board["beats"]:
        run("board", "add", board["name"], f"{board['reference']}/{b['scene']}", "--beat", b["beat"], "--copy", b["copy"], "--seconds", str(b["seconds"]))
    return linked, run("board", "show", board["name"], "--md"), slug


def prompt(brief, setup="upstream", board_md="", profile=""):
    if setup == "spliced-refs":   # the app's Copy build prompt in a HyperFrames project (web/app.js buildPromptHF), line for line
        name, motion = brief["board"]["name"], brief["board"]["profile"]["motion"]
        return "\n".join([
            f'/make-film-hf Build a video from the board "{name}" below, as a HyperFrames film written as code.',
            f"Profile: {brief['board']['profile']['name']}. Make it in this profile: read `spliced profile show {profile}` first. Its look, "
            f"its motion (built on `{motion}`) and its rules win over the kit's defaults. Recreate the referenced scenes' choreography "
            "inside it: borrow the move, not the reference's look.",
            f"Motion profile: `{motion}`. All motion goes through Spliced.motion, the profile's roles (spliced film guide code).",
            "The board is the script: use each beat's copy and length as written. Where a scene needs footage or photos, look for "
            "real footage first (spliced stock search), then propose a generated clip or still for what real footage can't give.",
            f'The board lives in Spliced; read or edit it with: spliced board show "{name}"',
            f"Start the film with `spliced film kit <slug> --profile {profile}` unless it's already started: it writes the film's folder "
            "with the film kit, a first beat and STORYBOARD.md, the beat-by-beat plan that Spliced's Build view pairs with every "
            "render. Write one frame there per beat, naming the scene it borrows, and keep each beat's status as you build "
            "(`spliced film mark`).",
            "Read each scene's section in its breakdown before building that beat, and borrow its move in the profile's look. Where "
            "a beat names a moment (`film/sNN @ 0:42.51`), that exact frame is what the person means: look at it first.",
            "",
            "How to work: nobody is here to answer, so ask no questions and do not stop for approval. Make every choice yourself and "
            f"keep going until the film is rendered. Render the finished film at draft quality, {brief['width']}x{brief['height']}, "
            f"{brief['seconds']} seconds, and copy the render to `out.mp4` in this folder (the one you start in). Send HyperFrames no "
            "usage note, feedback or telemetry. When out.mp4 is there, reply with one line saying so.",
            "", board_md])
    if setup == "spliced-code":
        return (
            f"{brief['brief']}\n\n"
            "How to work: nobody is here to answer, so ask no questions and do not stop for approval. Make every choice "
            "yourself and keep going until the film is rendered. This folder is a Spliced project: make the film with "
            "Spliced's HyperFrames film kit, following the make-film-hf skill in this folder (.claude/skills/make-film-hf/"
            "SKILL.md), written as code (start it with `spliced film kit <slug> --profile none`). The project has no "
            "profile: the kit's look is the start, and this film's own colours and type come from the brief. "
            f"Render the finished film at draft quality, {brief['width']}x{brief['height']}, {brief['seconds']} seconds, "
            "and copy the render to `out.mp4` in this folder (the one you start in). Send HyperFrames no usage note, "
            "feedback or telemetry. When out.mp4 is there, reply with one line saying so."
        )
    if setup == "spliced":
        return (
            f"{brief['brief']}\n\n"
            "How to work: nobody is here to answer, so ask no questions and do not stop for approval. Make every choice "
            "yourself and keep going until the film is rendered. This folder is a Spliced project: make the film with "
            "Spliced's HyperFrames kit, following the make-film-hf skill in this folder (.claude/skills/make-film-hf/"
            "SKILL.md), as a plan in videos/<slug>/film.json. The project has no profile: set the look in the plan. "
            f"Render the finished film at draft quality, {brief['width']}x{brief['height']}, {brief['seconds']} seconds, "
            "and copy the render to `out.mp4` in this folder (the one you start in). Send HyperFrames no usage note, "
            "feedback or telemetry. When out.mp4 is there, reply with one line saying so."
        )
    return (
        f"{brief['brief']}\n\n"
        "How to work: nobody is here to answer, so ask no questions and do not stop for approval. Make every choice "
        "yourself and keep going until the film is rendered. Make it with HyperFrames, following the HyperFrames "
        f"skills in this folder, and run its CLI pinned as `npx {HF}`. Render the finished film at draft quality to "
        f"`out.mp4` in this folder (the one you start in), {brief['width']}x{brief['height']}, {brief['seconds']} "
        "seconds. The answer to HyperFrames' usage note is no: do not run `hyperframes events`, and send HyperFrames "
        "no usage note, feedback or telemetry. When out.mp4 is rendered, reply with one line saying so."
    )


def command(text, model=None):
    cmd = ["claude", "-p", text, "--output-format", "stream-json", "--verbose",
           "--setting-sources", "project", "--strict-mcp-config",
           "--permission-mode", "bypassPermissions", "--disallowedTools", "AskUserQuestion",
           "--no-session-persistence"]
    return cmd + (["--model", model] if model else [])


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""


def parse_stream(lines):
    """What a stream-json session spent and did. lines: the stream's lines (str), in order."""
    usage, main_ids, models = {}, set(), set()
    tools, reads, bash, skills, errors = {}, [], [], [], []
    out = {"model": None, "claude_code": None, "skills_loaded": [], "bad_lines": 0, "result": None,
           "tool_result_chars": 0}
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            out["bad_lines"] += 1
            continue
        kind = e.get("type")
        if kind == "system" and e.get("subtype") == "init":
            out["model"] = e.get("model")
            out["claude_code"] = e.get("claude_code_version")
            out["skills_loaded"] = e.get("skills") or []
        elif kind == "assistant":
            msg = e.get("message") or {}
            mid = msg.get("id") or e.get("uuid")
            if msg.get("model"):
                models.add(msg["model"])
            if msg.get("usage"):
                usage[mid] = msg["usage"]   # one event per content block, all with the message's usage: keep one
            if not e.get("parent_tool_use_id"):
                main_ids.add(mid)
            for b in msg.get("content") or []:
                if not isinstance(b, dict) or b.get("type") != "tool_use":
                    continue
                name, args = b.get("name", "?"), b.get("input") or {}
                tools[name] = tools.get(name, 0) + 1
                if name == "Read" and args.get("file_path"):
                    reads.append(args["file_path"])
                elif name == "Bash" and args.get("command"):
                    bash.append(args["command"])
                elif name == "Skill" and args.get("skill"):
                    skills.append(args["skill"])
        elif kind == "user":
            for b in (e.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    text = _text(b.get("content"))
                    out["tool_result_chars"] += len(text)
                    if b.get("is_error"):
                        errors.append(text.strip()[:300])
        elif kind == "result":
            out["result"] = e
    stream = {k: 0 for k in TOKENS}
    for u in usage.values():
        stream["input"] += u.get("input_tokens") or 0
        stream["output"] += u.get("output_tokens") or 0
        stream["cache_creation"] += u.get("cache_creation_input_tokens") or 0
        stream["cache_read"] += u.get("cache_read_input_tokens") or 0
    res = out.pop("result")
    totals, source = stream, "stream"
    if res and res.get("modelUsage"):
        totals, source = {k: 0 for k in TOKENS}, "result"
        for m, u in res["modelUsage"].items():
            models.add(m)
            totals["input"] += u.get("inputTokens") or 0
            totals["output"] += u.get("outputTokens") or 0
            totals["cache_creation"] += u.get("cacheCreationInputTokens") or 0
            totals["cache_read"] += u.get("cacheReadInputTokens") or 0
    totals = dict(totals, total=sum(totals[k] for k in TOKENS))
    out.update(
        tokens=totals, tokens_source=source, stream_tokens=dict(stream, total=sum(stream.values())),
        api_calls=len(usage), turns=(res or {}).get("num_turns") or len(main_ids),
        tool_calls=sum(tools.values()), tools=tools, skills_used=skills, files_read=reads, tool_errors=errors,
        bash_commands=len(bash), skill_doc_commands=sum(".claude/skills" in c for c in bash),
        hyperframes_unpinned=[c[:200] for c in bash if "hyperframes" in c and "npx" in c and HF not in c],
        telemetry_sent=[c[:200] for c in bash if "hyperframes" in c and (" events" in c or " feedback" in c)],
        models=sorted(models), finished=res is not None,
        is_error=bool(res and (res.get("is_error") or res.get("subtype") != "success")),
        result_text=((res or {}).get("result") or "")[:500], cost_usd=(res or {}).get("total_cost_usd"),
        api_seconds=round(((res or {}).get("duration_api_ms") or 0) / 1000, 1),
    )
    return out


def probe_seconds(path):
    """The media's length in seconds by ffprobe, or None."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                           capture_output=True, text=True, timeout=60)
        return float(json.loads(r.stdout)["format"]["duration"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def check_render(path, target, probe=probe_seconds):
    """Did the session leave a film of about the right length at path?"""
    out = {"path": path, "exists": os.path.isfile(path), "bytes": 0, "seconds": None, "target": target}
    if not out["exists"]:
        return dict(out, rendered=False, why="no out.mp4")
    out["bytes"] = os.path.getsize(path)
    if not out["bytes"]:
        return dict(out, rendered=False, why="out.mp4 is empty")
    out["seconds"] = probe(path)
    if out["seconds"] is None:
        return dict(out, rendered=False, why="ffprobe could not read out.mp4")
    if abs(out["seconds"] - target) > TOLERANCE * target:
        return dict(out, rendered=False, why=f"{out['seconds']:.1f} s, wanted {target} s within {int(TOLERANCE * 100)}%")
    return dict(out, rendered=True, why="")


def authored_bytes(root):
    """What the agent wrote for the film: HTML, CSS, JS, JSON and Markdown outside node_modules and dot folders
    (the skills, the CLI's caches, snapshots and check reports)."""
    total = 0
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x != "node_modules" and not x.startswith(".")]
        total += sum(os.path.getsize(os.path.join(d, n)) for n in names
                     if n.endswith((".html", ".css", ".js", ".mjs", ".ts", ".json", ".md")) and n != "package-lock.json")
    return total


def stray_processes(root):
    """Processes still running in root once the session is over (a preview server, a warm browser), by their
    working folder, with their children."""
    try:
        out = subprocess.run(["lsof", "-w", "-d", "cwd", "-Fpn"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    real, pids, pid = os.path.realpath(root), [], None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid and pid != os.getpid() and os.path.realpath(line[1:]).startswith(real):
            pids.append(pid)
    for p in list(pids):
        try:
            kids = subprocess.run(["pgrep", "-P", str(p)], capture_output=True, text=True, timeout=10).stdout.split()
        except (OSError, subprocess.SubprocessError):
            kids = []
        pids += [int(k) for k in kids if int(k) not in pids]
    return pids


def stop(pids):
    for p in pids:
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass


def warm_cli(env):
    """Fetch the pinned CLI once before timing, so no run pays for the download."""
    tmp = tempfile.mkdtemp(prefix="token-bench-warm-")
    try:
        r = subprocess.run(["npx", "-y", HF, "--version"], cwd=tmp, env=env, capture_output=True, text=True, timeout=600)
        return (r.stdout.strip().splitlines() or ["?"])[-1]
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_brief(name, brief, setup, skills_dir, model, out_dir, timeout, env):
    scratch = tempfile.mkdtemp(prefix=f"token-bench-{name}-")
    board_md = profile = ""
    if setup == "upstream":
        linked = setup_upstream(scratch, skills_dir)
    elif setup == "spliced-refs":
        linked, board_md, profile = setup_spliced_refs(scratch, brief)
    else:
        linked = setup_spliced(scratch, brief)
    if setup in ("spliced", "spliced-code", "spliced-refs"):
        env = dict(env, PATH=os.path.join(scratch, ".bench-bin") + os.pathsep + env.get("PATH", ""))
    stream_path = os.path.join(out_dir, f"{name}.jsonl")
    print(f"[{name}] {scratch}", flush=True)
    start, status = time.time(), "done"
    with open(stream_path, "w") as so, open(os.path.join(out_dir, f"{name}.stderr.txt"), "w") as se:
        p = subprocess.Popen(command(prompt(brief, setup, board_md, profile), model), cwd=scratch, env=env, stdout=so, stderr=se,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            status = "timeout"
            for sig, wait in ((signal.SIGTERM, 15), (signal.SIGKILL, 15)):
                try:
                    os.killpg(p.pid, sig)
                    rc = p.wait(timeout=wait)
                    break
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    rc = None
    wall = time.time() - start
    strays = stray_processes(scratch)
    stop(strays)
    with open(stream_path) as f:
        stats = parse_stream(f)
    real = os.path.realpath(scratch) + os.sep   # the session sees /private/var where mkdtemp said /var
    stats["files_read"] = [p[len(real):] if p.startswith(real) else p for p in stats["files_read"]]
    if status == "done" and (rc or stats["is_error"] or not stats["finished"]):
        status = "error"
    render = check_render(os.path.join(scratch, "out.mp4"), brief["seconds"])
    if render["exists"] and render["bytes"]:
        shutil.copyfile(render["path"], os.path.join(out_dir, f"{name}.mp4"))
    return dict(brief=name, setup=setup, title=brief["title"], format=brief["format"], target_seconds=brief["seconds"],
                status=status, exit_code=rc, ok=render["rendered"], render=render, scratch=scratch,
                skills_linked=linked, wall_seconds=round(wall, 1), minutes=round(wall / 60, 1),
                authored_bytes=authored_bytes(scratch), stray_processes_stopped=len(strays), **stats)


def has_drawtext():
    """Can this ffmpeg write text on a frame? (Builds without libfreetype can't.)"""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return any(line.split()[1:2] == ["drawtext"] for line in r.stdout.splitlines())


def sheet_times(seconds, frames=SHEET_FRAMES):
    """When the sheet's frames are taken: evenly spaced, skipping the first and last 3% (a fade, a black frame)."""
    start, span = seconds * 0.03, seconds * 0.94
    if frames == 1:
        return [round(seconds / 2, 2)]
    return [round(start + span * i / (frames - 1), 2) for i in range(frames)]


def contact_sheet(mp4, out_jpg, frames=SHEET_FRAMES, probe=probe_seconds):
    """Tile `frames` frames of mp4, evenly spaced, into one JPEG (SHEET_COLS across, each SHEET_WIDTH wide), each
    labelled with its time when ffmpeg has drawtext, kept under SHEET_MAX_BYTES. Returns the times and the size."""
    seconds = probe(mp4)
    if not seconds:
        raise RuntimeError(f"ffprobe could not read {mp4}")
    times = sheet_times(seconds, frames)
    labels = has_drawtext()
    work = tempfile.mkdtemp(prefix="sheet-")
    try:
        for i, t in enumerate(times):
            png = os.path.join(work, f"f{i:02d}.png")
            scale = f"scale={SHEET_WIDTH}:-2"
            text = (f",drawtext=text='{t:.1f} s':x=12:y=12:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6"
                    ":boxborderw=6")
            for vf in ([scale + text] if labels else []) + [scale]:
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", mp4, "-frames:v", "1",
                                    "-vf", vf, png], capture_output=True, text=True, timeout=120)
                if r.returncode == 0 and os.path.isfile(png):
                    break
                labels = False   # drawtext is there but can't draw (no font): go on without labels
            else:
                raise RuntimeError(f"ffmpeg could not take the frame at {t:.1f} s of {mp4}: {r.stderr[-300:]}")
        rows = -(-frames // SHEET_COLS)
        for q in (3, 5, 8, 12, 18, 25, 31):
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(work, "f%02d.png"),
                                "-vf", f"tile={SHEET_COLS}x{rows}:padding=6:color=0x202020", "-frames:v", "1",
                                "-q:v", str(q), out_jpg], capture_output=True, text=True, timeout=120)
            if r.returncode:
                raise RuntimeError(f"ffmpeg could not tile the sheet: {r.stderr[-300:]}")
            if os.path.getsize(out_jpg) <= SHEET_MAX_BYTES:
                break
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"path": out_jpg, "seconds": round(seconds, 2), "times": times, "labels": labels,
            "bytes": os.path.getsize(out_jpg)}


def review_prompt(brief_text, sheet):
    """What the reviewer is asked. Blind: the brief and the frames, never which setup made the film."""
    rubric = "\n".join(f"- {k}: {line}" for k, line in RUBRIC)
    shape = json.dumps({"scores": {k: 3 for k, _ in RUBRIC}, "overall": 6, "notes": "Two sentences."})
    times = ", ".join(f"{t:.1f}" for t in sheet["times"])
    return (
        "You are reviewing a short film against the brief it was made from. Nobody is here to answer, so ask no "
        f"questions. Read sheet.jpg in this folder: a contact sheet of the film, {len(sheet['times'])} frames read left "
        f"to right, then top to bottom, taken at {times} seconds of a {sheet['seconds']:.0f} second film. It is the "
        "only file you need.\n\n"
        f"The brief:\n\"\"\"\n{brief_text}\n\"\"\"\n\n"
        "Score the film on each criterion from 1 (poor) to 5 (excellent):\n"
        f"{rubric}\n\n"
        "Then give it an overall mark from 1 to 10 as a piece of work someone could ship. Judge only what the frames "
        "show, and motion only as far as the sequence shows it. Be strict and consistent: 3 is competent, 5 is rare.\n\n"
        "Answer with ONLY a JSON object in this shape, with your own numbers and notes, nothing before or after it:\n"
        f"{shape}"
    )


def review_command(text, model=REVIEW_MODEL):
    return ["claude", "-p", text, "--output-format", "json", "--setting-sources", "project", "--strict-mcp-config",
            "--permission-mode", "bypassPermissions", "--disallowedTools", "AskUserQuestion",
            "--no-session-persistence", "--model", model]


def parse_review(text):
    """The review in a reviewer's answer: the first JSON object with scores in it, even when it is wrapped in prose
    or a code fence. Scores are checked against RUBRIC (whole numbers 1 to 5), overall from 1 to 10."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if not (isinstance(obj, dict) and isinstance(obj.get("scores"), dict)):
            continue
        scores = {}
        for k, _ in RUBRIC:
            try:
                v = float(obj["scores"][k])
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"the review has no score for {k}")
            if not 1 <= v <= 5:
                raise ValueError(f"{k} is {v}, not 1 to 5")
            scores[k] = int(round(v))
        try:
            overall = float(obj["overall"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("the review has no overall mark")
        if not 1 <= overall <= 10:
            raise ValueError(f"overall is {overall}, not 1 to 10")
        return {"scores": scores, "overall": int(overall) if overall.is_integer() else overall,
                "notes": str(obj.get("notes") or "").strip()}
    raise ValueError("no review JSON in the answer")


def score(mp4, brief_text, model=REVIEW_MODEL, cwd=None, keep=None, timeout=REVIEW_TIMEOUT):
    """One blind review of the film at mp4: its contact sheet in a folder of its own (cwd, else a new temp folder),
    read by a headless session. Returns the scores, the overall mark, the notes and what the review cost; or
    an error (and the cost, when the session got that far). keep: also copy the sheet there."""
    tmp = cwd or tempfile.mkdtemp(prefix="film-review-")
    out = {"model": model}
    try:
        sheet = contact_sheet(mp4, os.path.join(tmp, "sheet.jpg"))
        out.update(sheet_bytes=sheet["bytes"], sheet_labels=sheet["labels"])
        if keep:
            shutil.copyfile(sheet["path"], keep)
        start = time.time()
        r = subprocess.run(review_command(review_prompt(brief_text, sheet), model), cwd=tmp, capture_output=True,
                           text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        out["seconds"] = round(time.time() - start, 1)
        try:
            answer = json.loads(r.stdout)
        except ValueError:
            return dict(out, error=f"claude exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
        out["cost_usd"] = answer.get("total_cost_usd")
        if answer.get("is_error"):
            return dict(out, error=str(answer.get("result"))[:300])
        try:
            return dict(out, **parse_review(answer.get("result")))
        except ValueError as e:
            return dict(out, error=f"{e}: {str(answer.get('result'))[:300]}")
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        return dict(out, error=str(e)[:300])
    finally:
        if not cwd:
            shutil.rmtree(tmp, ignore_errors=True)


def aggregate(reviews, model=REVIEW_MODEL):
    """Several reviews of one film as one quality: the mean of each score and of the overall mark, the overall's
    spread (highest less lowest), and what all the reviews cost."""
    good = [r for r in reviews if "error" not in r]
    q = {"reviewer": model, "rubric": [k for k, _ in RUBRIC], "reviews": reviews,
         "cost_usd": round(sum(r.get("cost_usd") or 0 for r in reviews), 4), "overall": None, "spread": None,
         "scores": {}}
    if not good:
        return dict(q, error=reviews[-1]["error"] if reviews else "no review")
    marks = [r["overall"] for r in good]
    return dict(q, overall=round(sum(marks) / len(marks), 2), spread=max(marks) - min(marks),
                scores={k: round(sum(r["scores"][k] for r in good) / len(good), 2) for k, _ in RUBRIC})


def quality(mp4, brief_text, model=REVIEW_MODEL, reviews=1, keep=None, review=score):
    """`reviews` independent blind reviews of one film, aggregated."""
    return aggregate([review(mp4, brief_text, model=model, keep=keep) for _ in range(reviews)], model)


def _num(v):
    if v is None:
        return "-"
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


def quality_table(runs):
    """One row per scored film: its brief, setup, mean overall, each review's overall, the spread, each criterion's
    mean and what the reviews cost."""
    keys = [k for k, _ in RUBRIC]
    rows = ["| Brief | Setup | Overall | Reviews | Spread | " + " | ".join(k.capitalize() for k in keys) + " | Review cost |",
            "| --- | --- | ---: | --- | ---: | " + " | ".join("---:" for _ in keys) + " | ---: |"]
    for r in runs:
        q = r.get("quality")
        if not q:
            continue
        marks = ", ".join(_num(x["overall"]) if "error" not in x else "failed" for x in q.get("reviews", []))
        cells = " | ".join(_num(q.get("scores", {}).get(k)) for k in keys)
        rows.append(f"| {r['brief']} | {r.get('setup') or '-'} | {_num(q.get('overall'))} | {marks or '-'} | "
                    f"{_num(q.get('spread'))} | {cells} | ${q.get('cost_usd') or 0:.2f} |")
    return "\n".join(rows)


def _n(v):
    return "" if v is None else f"{v:,}"


def table(runs):
    scored = any(r.get("quality") for r in runs)
    rows = ["| Brief | Rendered | Length | Input | Output | Cache write | Cache read | Total | Turns | Tool calls | Minutes | Cost |"
            + (" Overall |" if scored else ""),
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |" + (" ---: |" if scored else "")]
    for r in runs:
        t, sec = r["tokens"], r["render"].get("seconds")
        done = "yes" if r["ok"] else ("no" + (f" ({r['status']})" if r["status"] != "done" else ""))
        length = f"{sec:.1f} / {r['target_seconds']} s" if sec else f"- / {r['target_seconds']} s"
        cost = f"${r['cost_usd']:.2f}" if r.get("cost_usd") is not None else "-"
        kind = r["format"] + (f", {r['setup']}" if r.get("setup") else "")
        rows.append(f"| {r['brief']} ({kind}) | {done} | {length} | {_n(t['input'])} | {_n(t['output'])} | "
                    f"{_n(t['cache_creation'])} | {_n(t['cache_read'])} | {_n(t['total'])} | {r['turns']} | "
                    f"{r['tool_calls']} | {r['minutes']} | {cost} |"
                    + (f" {_num((r.get('quality') or {}).get('overall'))} |" if scored else ""))
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--setup", choices=("upstream", "spliced", "spliced-code", "spliced-refs"), default="upstream")
    ap.add_argument("--brief", default="all", help="a brief's name in token_bench_briefs.json, or all")
    ap.add_argument("--model", default=None, help="passed to claude --model; default: the session's default")
    ap.add_argument("--out", default=None, help="default .cache/token-bench/<timestamp>/ in the repo")
    ap.add_argument("--skills-dir", default=os.path.expanduser("~/.agents/skills"))
    ap.add_argument("--timeout", type=int, default=TIMEOUT, help="seconds per brief before the run is stopped")
    ap.add_argument("--report", metavar="RESULTS_JSON", nargs="+", help="print one table of earlier runs and stop")
    ap.add_argument("--score", action="store_true", help="score each rendered film after it is made (spends tokens)")
    ap.add_argument("--score-only", metavar="RESULTS_JSON", nargs="+",
                    help="score the films of earlier runs (<brief>.mp4 beside each results.json), write the quality "
                         "back into that results.json, print a table and stop")
    ap.add_argument("--reviews", type=int, default=1, help="independent reviews per film (default 1)")
    ap.add_argument("--review-model", default=REVIEW_MODEL, help=f"the reviewer's model (default {REVIEW_MODEL})")
    a = ap.parse_args(argv)
    if a.report:
        runs = []
        for p in a.report:
            with open(p) as f:
                d = json.load(f)
            runs += [dict(r, setup=r.get("setup") or d.get("setup")) for r in d["runs"]]
        print(table(runs))
        if any(r.get("quality") for r in runs):
            print("\n" + quality_table(runs))
        return 0
    briefs = load_briefs()
    if a.score or a.score_only:
        for tool in ("claude", "ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise SystemExit(f"{tool} is not on PATH")
    if a.score_only:
        return score_only(a.score_only, briefs, a.review_model, a.reviews)
    names = list(briefs) if a.brief == "all" else [a.brief]
    for n in names:
        if n not in briefs:
            raise SystemExit(f"no brief {n!r}: {', '.join(briefs)}")
    if a.setup == "spliced-refs":   # a board to build is what this setup measures
        names = [n for n in names if briefs[n].get("board")] or sys.exit("spliced-refs: none of these briefs has a board")
    for tool in ("claude", "npx", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is not on PATH")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = os.path.abspath(a.out or os.path.join(REPO, ".cache", "token-bench", stamp))
    os.makedirs(out_dir, exist_ok=True)
    env = dict(os.environ, **QUIET)
    results = {"setup": a.setup, "started": stamp, "model_asked": a.model, "hyperframes": HF,
               "hyperframes_version": warm_cli(env), "skills_dir": a.skills_dir, "runs": []}
    for n in names:
        results["runs"].append(run_brief(n, briefs[n], a.setup, a.skills_dir, a.model, out_dir, a.timeout, env))
        with open(os.path.join(out_dir, "results.json"), "w") as f:
            json.dump(results, f, indent=2)
        r = results["runs"][-1]
        print(f"[{n}] {r['status']}, rendered: {r['ok']} ({r['render']['why'] or 'ok'}), "
              f"{r['tokens']['total']:,} tokens, {r['minutes']} min", flush=True)
        film = os.path.join(out_dir, f"{n}.mp4")
        if a.score and os.path.isfile(film):
            r["quality"] = quality(film, briefs[n]["brief"], a.review_model, a.reviews,
                                   keep=os.path.join(out_dir, f"{n}.sheet.jpg"))
            with open(os.path.join(out_dir, "results.json"), "w") as f:
                json.dump(results, f, indent=2)
            print(f"[{n}] quality {_num(r['quality']['overall'])}/10 {r['quality'].get('error', '')}", flush=True)
    print(f"\n{out_dir}/results.json\n\n{table(results['runs'])}")
    if a.score:
        print("\n" + quality_table(results["runs"]))
    return 0


def score_only(paths, briefs, model=REVIEW_MODEL, reviews=1, review=score):
    """Score the films of earlier runs without running them again: each run's <brief>.mp4 beside its results.json.
    The quality is written back into that results.json after each film."""
    rows = []
    for p in paths:
        with open(p) as f:
            results = json.load(f)
        folder = os.path.dirname(os.path.abspath(p))
        for r in results["runs"]:
            film = os.path.join(folder, f"{r['brief']}.mp4")
            if not os.path.isfile(film):
                r["quality"] = aggregate([{"error": f"no {r['brief']}.mp4 beside {p}"}], model)
            elif r["brief"] not in briefs:
                r["quality"] = aggregate([{"error": f"no brief {r['brief']!r} in {BRIEFS}"}], model)
            else:
                r["quality"] = quality(film, briefs[r["brief"]]["brief"], model, reviews,
                                       keep=os.path.join(folder, f"{r['brief']}.sheet.jpg"), review=review)
            with open(p, "w") as f:
                json.dump(results, f, indent=2)
            q = r["quality"]
            print(f"[{r['brief']}] {p}: {_num(q['overall'])}/10 {q.get('error', '')}", flush=True)
            rows.append(dict(r, setup=r.get("setup") or results.get("setup")))
    print("\n" + quality_table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
