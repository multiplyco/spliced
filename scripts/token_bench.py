"""How many tokens does it take an agent to make a film? Runs a headless Claude Code session per brief and counts.

  python3 scripts/token_bench.py --setup upstream --brief all
  python3 scripts/token_bench.py --setup upstream --brief teaser --model sonnet
  python3 scripts/token_bench.py --report .cache/token-bench/*/results.json         one table of earlier runs

Each brief (scripts/token_bench_briefs.json, all for made-up companies) is run in a fresh scratch folder outside the
repo, so nothing in the repo, the person's projects or their global settings is read or changed:

  upstream   the HyperFrames skills as published (every skill in --skills-dir whose SKILL.md says "HyperFrames"),
             linked into the scratch folder's .claude/skills, driving the HyperFrames CLI pinned to HF below.
  spliced    Spliced's own setup: the scratch folder is a Spliced project (`spliced init`, `agents install`: the
             make-film-hf skill and AGENTS.md), with this checkout's `spliced` on the PATH. The agent writes a plan
             (film.json) and drives `spliced film` commands; HyperFrames runs pinned, as in upstream.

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
Standard library only. Needs claude, node 22+ (npx) and ffprobe on PATH. It spends real tokens.
"""
import argparse, datetime, json, os, shutil, signal, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEFS = os.path.join(REPO, "scripts", "token_bench_briefs.json")
HF = "hyperframes@0.10.0"
TIMEOUT = 60 * 60
TOLERANCE = 0.2
# the HyperFrames CLI's own switches: no telemetry, no update check, no skills installed anywhere; npx asks nothing
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
         "HYPERFRAMES_SKIP_SKILLS": "1", "npm_config_yes": "true"}
TOKENS = ("input", "output", "cache_creation", "cache_read")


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


def setup_spliced(scratch):
    """Make the scratch folder a Spliced project with this checkout's skills, and put a `spliced` command for this
    checkout in scratch/.bench-bin (added to the session's PATH by run_brief). Nothing global is touched."""
    cli = os.path.join(REPO, "spliced", "cli.py")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
    env["SPLICED_NO_UPDATE_CHECK"] = "1"
    for args in (["init", scratch, "--name", "Bench"], ["--project", scratch, "agents", "install"]):
        r = subprocess.run([sys.executable, cli, *args], capture_output=True, text=True, env=env, cwd=scratch, timeout=300)
        if r.returncode:
            raise SystemExit(f"spliced {' '.join(args[:3])} failed in {scratch}:\n{r.stdout[-800:]}{r.stderr[-800:]}")
    bindir = os.path.join(scratch, ".bench-bin")
    os.makedirs(bindir, exist_ok=True)
    shim = os.path.join(bindir, "spliced")
    with open(shim, "w") as f:
        f.write(f'#!/bin/sh\nexec "{sys.executable}" "{cli}" "$@"\n')
    os.chmod(shim, 0o755)
    skills = os.path.join(scratch, ".claude", "skills")
    return sorted(n for n in os.listdir(skills) if not n.startswith(".")) if os.path.isdir(skills) else []


def prompt(brief, setup="upstream"):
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
    linked = setup_upstream(scratch, skills_dir) if setup == "upstream" else setup_spliced(scratch)
    if setup == "spliced":
        env = dict(env, PATH=os.path.join(scratch, ".bench-bin") + os.pathsep + env.get("PATH", ""))
    stream_path = os.path.join(out_dir, f"{name}.jsonl")
    print(f"[{name}] {scratch}", flush=True)
    start, status = time.time(), "done"
    with open(stream_path, "w") as so, open(os.path.join(out_dir, f"{name}.stderr.txt"), "w") as se:
        p = subprocess.Popen(command(prompt(brief, setup), model), cwd=scratch, env=env, stdout=so, stderr=se,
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
    return dict(brief=name, title=brief["title"], format=brief["format"], target_seconds=brief["seconds"],
                status=status, exit_code=rc, ok=render["rendered"], render=render, scratch=scratch,
                skills_linked=linked, wall_seconds=round(wall, 1), minutes=round(wall / 60, 1),
                authored_bytes=authored_bytes(scratch), stray_processes_stopped=len(strays), **stats)


def _n(v):
    return "" if v is None else f"{v:,}"


def table(runs):
    rows = ["| Brief | Rendered | Length | Input | Output | Cache write | Cache read | Total | Turns | Tool calls | Minutes | Cost |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in runs:
        t, sec = r["tokens"], r["render"].get("seconds")
        done = "yes" if r["ok"] else ("no" + (f" ({r['status']})" if r["status"] != "done" else ""))
        length = f"{sec:.1f} / {r['target_seconds']} s" if sec else f"- / {r['target_seconds']} s"
        cost = f"${r['cost_usd']:.2f}" if r.get("cost_usd") is not None else "-"
        rows.append(f"| {r['brief']} ({r['format']}) | {done} | {length} | {_n(t['input'])} | {_n(t['output'])} | "
                    f"{_n(t['cache_creation'])} | {_n(t['cache_read'])} | {_n(t['total'])} | {r['turns']} | "
                    f"{r['tool_calls']} | {r['minutes']} | {cost} |")
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--setup", choices=("upstream", "spliced"), default="upstream")
    ap.add_argument("--brief", default="all", help="a brief's name in token_bench_briefs.json, or all")
    ap.add_argument("--model", default=None, help="passed to claude --model; default: the session's default")
    ap.add_argument("--out", default=None, help="default .cache/token-bench/<timestamp>/ in the repo")
    ap.add_argument("--skills-dir", default=os.path.expanduser("~/.agents/skills"))
    ap.add_argument("--timeout", type=int, default=TIMEOUT, help="seconds per brief before the run is stopped")
    ap.add_argument("--report", metavar="RESULTS_JSON", nargs="+", help="print one table of earlier runs and stop")
    a = ap.parse_args(argv)
    if a.report:
        runs = []
        for p in a.report:
            with open(p) as f:
                runs += json.load(f)["runs"]
        print(table(runs))
        return 0
    briefs = load_briefs()
    names = list(briefs) if a.brief == "all" else [a.brief]
    for n in names:
        if n not in briefs:
            raise SystemExit(f"no brief {n!r}: {', '.join(briefs)}")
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
    print(f"\n{out_dir}/results.json\n\n{table(results['runs'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
