# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "librosa", "numba>=0.68", "soundfile", "requests"]
# ///
"""A film's voice-over, line by line: record only what changed, keep every take, fit the film to the read.

The script is the storyboard: each beat's `vo` (Studio's Words). The film's voice lines are cues.json
`film.voLines` (one clip each, placed on its beat) plus the bridge's `film.vo`. A line whose script text differs from what
was recorded is "changed"; `record` reads only those (or the ids you name), each with the line before it as context:
Kai reads the previous line first and it is cut away, so the new line keeps the script's tone and pace and never starts
soft. Every take is levelled to the same loudness, saved under audio/vo/<line>/, and added to takes.json, where
`spliced film take-use` picks one. `fit` then puts the chosen reads in the film: each on its beat in sound.json, the music dipped under
them, and it says when each line is spoken and which run past their beat. (A project with a remotion/scripts/score_sketch.py of its own is
timed by that instead: on-screen word timings follow the voice, and the bridge's moments its phrases.)

A film whose cues.json names no lines takes them from the board: one for each beat with a `vo`, spoken from the beat's start. A line with an
`at` of its own in cues.json keeps it.

  spliced voice status <slug>                     # every line: script vs recorded, takes, fits its beat?
  spliced voice record <slug> [line ...] [--takes 2] [--direction "crisp, clear"] [--dry-run]
  spliced voice record <slug> [line ...] --agent [--json]
                                                  # no key needed: the prompts, voice and model for your AI's own
                                                  # ElevenLabs connector, and the command that files each read
  spliced voice file <slug> <line> <audio> [<audio> ...] [--direction ..] [--plain] [--source <service | recording>]
                                                  # reads made that way: lead-in cut away, levelled, filed as takes
                                                  # (--plain: the file is the line alone, no lead-in)
  spliced voice fit <slug>                        # put the chosen takes in the film, and say what each beat needs
  spliced voice take <slug> <line> <file>@<a>-<b> [<file>@<a>-<b> ...] --text ".." [--gap 0.42] [--use] [--note ..]
                                                          # a take from pieces of any recordings (a session read, the
                                                          # connector's files, a re-read of one sentence), joined with
                                                          # natural pauses, levelled and filed like a recorded take

`record` reads through ElevenLabs with ELEVENLABS_API_KEY in the project's .env; without a key, `record --agent` hands
the same prompts to your AI's ElevenLabs connector and `file` takes its reads in. Voice and model: cues.json `film.voice`
(default Kai, eleven_v4). Takes are recorded in the film's assets.json with their prompt and characters.

Any other voice works the same way from `file` on: another voice service your AI is connected to (spliced.json "voice":
{"provider": "<its name>", "name": "<the voice>"}), or a person reading into a microphone. Spliced doesn't call those
itself: `record --agent` lists the lines, your AI (or you) makes one audio file a line, and
`file <slug> <line> <audio> --plain [--source <where it came from>]` levels it and files it as a take. A film needs no
voice at all: with no "voice" set, its words are the ones on screen.
"""
import contextlib, json, os, re, shutil, subprocess, sys, tempfile

KEY_HELP = """`record` reads through ElevenLabs with ELEVENLABS_API_KEY in the project's .env; without a key, `record --agent` hands
the same prompts to your AI's ElevenLabs connector"""   # (what the help above leaves out when own keys are off: apikeys.own)

import numpy as np, librosa, soundfile as sf

import paths, starts

ROOT = paths.ROOT
REM = paths.REMOTION; PUB = paths.PUBLIC
SR = 44100
# The project's voice: spliced.json "voice": {"voice_id", "name", "model_id", "tone"}. A film's cues.json `film.voice` overrides any of it.
VOICE = dict(paths.CONFIG.get("voice") or {})
LUFS = -19.0


def film_paths(slug):
    d = os.path.join(REM, "src", "films", slug)
    if not os.path.isdir(d): sys.exit(f"no film {slug} in remotion/src/films")
    return d, os.path.join(d, "cues.json"), os.path.join(d, "storyboard.json"), os.path.join(d, "takes.json"), os.path.join(d, "assets.json")


def load(p, default=None):
    try: return json.load(open(p))
    except (OSError, ValueError): return default


def save(p, doc):
    with paths.writing(p, keep=True) as f:
        json.dump(doc, f, indent=2, ensure_ascii=False); f.write("\n")


def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w: return 1
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee", "ye")) and n > 1: n -= 1
    return max(1, n)


def speech_spans(path, thresh_db=-34, gap=0.12):
    """(start, end) of speech in a file, joined across pauses shorter than `gap`."""
    y, _ = librosa.load(path, sr=SR, mono=True)
    hop = 256; rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    on = 20 * np.log10(rms + 1e-9) > thresh_db
    t = librosa.frames_to_time(np.arange(len(on)), sr=SR, hop_length=hop)
    spans, s = [], None
    for i, v in enumerate(on):
        if v and s is None: s = t[i]
        if not v and s is not None: spans.append([s, t[i]]); s = None
    if s is not None: spans.append([s, t[-1]])
    out = []
    for a, b in spans:
        if out and a - out[-1][1] < gap: out[-1][1] = b
        else: out.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in out if b - a > 0.05]


SKETCH = os.path.join(REM, "scripts", "score_sketch.py")   # the project's own, and only some have one
# How far the music steps back under a voice: a starting value, to be judged by ear. It sits UNDER dB below the words while they are spoken,
# by a dip of DEEPEST dB at most, that comes in over ATTACK and goes over RELEASE seconds. Music that is that far below already isn't dipped.
UNDER, DEEPEST, ATTACK, RELEASE = 12.0, 14.0, 0.2, 0.4


# ---------- the lines ----------
def window(c, b):
    """(start, end) of a beat in the film, or None: no time yet, or one only the film's own code can read."""
    import film
    try:
        a, e = film.cue_window(c, b)
        return float(a), float(e)
    except (KeyError, TypeError, ValueError, IndexError):
        return None


UNTIMED = []   # the beats with words to say and no time in cues.json, as `lines` last found them


def from_board(slug, c, sb):
    """The film's lines as the board has them: one for each beat with words to say that no line of cues.json has, from the beat's start. Such
    a line has no `at`, so it follows its beat; one with an `at` is somebody's own and is left as it is."""
    F = c.get("film") or {}
    had = F.get("voLines") or []
    own, ours = [l for l in had if "at" in l], {l.get("beat"): l for l in had if "at" not in l}
    windows = {b["id"]: window(c, b) for b in sb.get("beats", [])}
    has = {l.get("beat") or next((k for k, w in windows.items() if w and w[0] - 0.05 <= l["at"] < w[1] - 0.05), None) for l in own}
    if (F.get("vo") or {}).get("src"):
        has |= {b.get("storyboard") for b in F.get("beats") or [] if b.get("kind") == "bridge"}
    ids, new = {l["id"] for l in own}, []
    UNTIMED.clear()
    for b in sb.get("beats", []):
        if not (b.get("vo") or "").strip() or b["id"] in has:
            continue
        if not windows[b["id"]]:
            UNTIMED.append(b["id"]); continue
        l = ours.get(b["id"]) or {}
        i = l.get("id") or b["id"]
        while i in ids: i += "-line"
        ids.add(i)
        new.append({**l, "id": i, "beat": b["id"], "src": l.get("src") or f"films/{slug}/audio/vo/{i}/{i}-1.wav", "text": l.get("text", "")})
    if had or new:
        c["film"] = {**F, "voLines": own + new}


def untimed():
    return [f"{b}: has words to say and no time in the film. Give it one in cues.json `scenes`, in seconds: \"{b}\": [start, end]" for b in UNTIMED]


def lines(slug):
    """Every voice line: id, track id, beat (storyboard id), at, file, recorded text, script text, and when its beat ends."""
    _, cp, sp, tp, _ = film_paths(slug)
    c = load(cp, {}) or {}
    if not os.path.isfile(SKETCH):   # (a project's own script reads lines it has written itself)
        from_board(slug, c, load(sp, {}) or {})
        if not (c.get("film") or {}).get("voLines") and not ((c.get("film") or {}).get("vo") or {}).get("src"):
            sys.exit("\n".join([f"{slug} has no voice lines yet: no beat of its storyboard.json has both words to say (`vo`) and a time "
                                "(the make-film skill, \"Voice-over is optional\")", *untimed()]))
    if "film" not in c:   # a film whose cues.json has no voice-over section yet (or no cues.json)
        sys.exit(f"{slug} has no voice lines yet: its cues.json has no \"film\" section with voLines ({paths.rel(SKETCH)} reads them)")
    F = c["film"]; sb = load(sp, {"beats": []}); win = c.get("scenes", {})
    windows = {b["id"]: window(c, b) or (None, None) for b in sb.get("beats", [])}
    beat_at = lambda t: next((k for k, v in win.items() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (int, float)) and v[0] - 0.05 <= t < v[1] - 0.05), None)
    vo = {b["id"]: b.get("vo", "") for b in sb.get("beats", [])}
    out = []
    if F.get("vo", {}).get("src"):
        br = next(b for b in F["beats"] if b.get("kind") == "bridge")
        out.append({"id": "bridge", "track": "voice", "beat": br.get("storyboard"), "at": F["vo"]["at"], "file": F["vo"]["src"],
                    "recorded": F["vo"].get("text", br.get("sub", "")), "direction": F["vo"].get("direction")})
    for l in F.get("voLines", []):
        out.append({"id": l["id"], "track": f"voice-{l['id']}", "beat": l.get("beat") or beat_at(l["at"]), "at": l["at"] if "at" in l else windows[l["beat"]][0], "file": l["src"],
                    "recorded": l.get("text", ""), "direction": l.get("direction")})
    out.sort(key=lambda x: x["at"])
    for x in out:
        paths.name_of(x["id"], "a voice line")
        x["end"] = windows.get(x["beat"], (None, None))[1]
        x["script"] = (vo.get(x["beat"]) or "").strip() or x["recorded"]
        x["changed"] = norm(x["script"]) != norm(x["recorded"])
    takes = load(tp, {}).get("tracks", {})
    for x in out:
        tr = takes.get(x["track"], {}); x["takes"] = tr.get("takes", []); x["chosen"] = tr.get("chosen")
    return c, out


def norm(s):
    return re.sub(r"[^a-z0-9' ]", "", s.lower().replace("’", "'")).split()


# ---------- status ----------
def status(slug):
    c, ls = lines(slug); F = c["film"]
    beats = {b.get("storyboard"): b for b in F.get("beats") or []}
    print(f"# {slug}: {len(ls)} voice lines ({sum(x['changed'] for x in ls)} changed in the script)\n")
    for x in ls:
        f = os.path.join(PUB, x["file"]); n = librosa.get_duration(path=f) if os.path.exists(f) else 0
        sp = speech_spans(f) if n else []
        end = x["at"] + (sp[-1][1] if sp else n)
        b = beats.get(x["beat"]) or {}
        over = end - (b.get("at", 0) + b.get("dur", 1e9)) if b else end - x["end"] if not beats and x["end"] is not None else 0
        flag = "CHANGED" if x["changed"] else "ok"
        print(f"{x['id']:10} {x['at']:6.2f}s  beat {str(x['beat'])[:28]:28} [{flag}]  takes {len(x['takes'])}{' (chosen ' + x['chosen'] + ')' if x['chosen'] else ''}")
        print(f"           recorded: {x['recorded']}")
        if x["changed"]: print(f"           script:   {x['script']}")
        if over > 0.05: print(f"           ! runs {over:.2f}s past its beat")
    for u in UNTIMED and untimed(): print(u)


# ---------- record ----------
def api_key():
    """The ElevenLabs key: the project's .env first, then the environment; hosted, the environment first (apikeys.value)."""
    import apikeys
    return apikeys.value("ELEVENLABS_API_KEY", env_first=False) or None


def tts(text, voice, seed):
    import requests
    key = api_key() or sys.exit("No voice service is set up here: use record --agent")   # (record() says how, before it gets here)
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice['voice_id']}", params={"output_format": "mp3_44100_128"},
                      headers={"xi-api-key": key, "content-type": "application/json"}, timeout=180,
                      json={"text": text, "model_id": voice["model_id"], "seed": seed})
    if r.status_code != 200: sys.exit(f"ElevenLabs said {r.status_code}: {r.text[:300]}")
    return r.content, r.headers.get("x-character-count") or r.headers.get("character-cost")


def prompt_for(x, prev, voice, direction):
    """The previous line (or a warm-up) first, then the line in its own direction; the lead-in is cut away after."""
    lead = re.split(r"(?<=[.?!])\s+", prev.strip())[-1] if prev else "Here's the thing."   # the last sentence is enough context
    d = direction or x.get("direction") or voice["tone"]
    return f"[{voice['tone']}] {lead} ... [{d}] {x['script']}", lead


def cut_lead(src, lead, line, out):
    """Keep only the line: drop everything up to the pause that ends the lead-in (the silence nearest where the lead's
    share of the text predicts it), trim to the speech with 40 ms before and 140 ms after, fade, level to LUFS."""
    y, _ = librosa.load(src, sr=SR, mono=True); dur = len(y) / SR
    sp = speech_spans(src, gap=0.25)
    if len(sp) < 2: sys.exit(f"couldn't find the line after the lead-in in {src}")
    expect = dur * len(lead) / (len(lead) + len(line) + 6)
    gaps = [(sp[i][1], sp[i + 1][0]) for i in range(len(sp) - 1)]
    a = min(gaps, key=lambda g: abs((g[0] + g[1]) / 2 - expect) - (g[1] - g[0]))[1]
    b = sp[-1][1]
    seg = y[int(max(0, a - 0.04) * SR): int(min(dur, b + 0.14) * SR)].copy()
    fi, fo = int(0.015 * SR), int(0.06 * SR)
    seg[:fi] *= np.linspace(0, 1, fi); seg[-fo:] *= np.linspace(1, 0, fo)
    with paths.beside(out, ".raw.wav") as tmp, paths.beside(out, ".wav") as level:
        sf.write(tmp, seg, SR)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", f"loudnorm=I={LUFS}:TP=-1.5:LRA=7", "-ar", str(SR), "-ac", "1", level], check=True)
        paths.settle(level, out)
    return round(len(seg) / SR, 3)


def clarity(path):
    """Share of energy above 3 kHz: higher reads crisper. Printed per take so the person can compare."""
    y, _ = librosa.load(path, sr=SR, mono=True)
    S = np.abs(librosa.stft(y)) ** 2; f = librosa.fft_frequencies(sr=SR)
    return float(S[f > 3000].sum() / (S.sum() + 1e-9))


PROVIDERS = {"elevenlabs": "ElevenLabs"}   # the one Spliced can call itself; any other name is a service your AI reaches, or "recording"


def provider_name(voice):
    p = str(voice.get("provider") or "elevenlabs").strip()
    return PROVIDERS.get(p.lower(), p)


def plugin_service(voice_id=None):
    """(make, the service a plug-in brings for a voice) when this person has no ElevenLabs key, else (None, None):
    with no such plug-in, which is how Spliced comes, nothing here changes."""
    if api_key():
        return None, None
    import make
    r = make.own_service("voice", {"kind": "voice", "voice": voice_id or None})
    return (make, r) if r else (None, None)


def _voice(c, required=True):
    """The film's voice. `required`: one must be named (a plug-in's service may have one of its own)."""
    voice = {**VOICE, **c["film"].get("voice", {})}
    voice["provider"] = str(voice.get("provider") or "elevenlabs").strip().lower()
    if required and voice["provider"] == "elevenlabs" and not voice.get("voice_id"):
        sys.exit('No voice is set: add "voice": {"voice_id": "...", "name": "...", "model_id": "..."} to spliced.json, or film.voice to this film\'s cues.json.\n'
                 'With another voice service, or your own recording: "voice": {"provider": "<its name, or recording>", "name": "<the voice>"}')
    voice.setdefault("voice_id", ""); voice.setdefault("model_id", "")
    voice.setdefault("tone", "natural"); voice.setdefault("name", voice["voice_id"] or provider_name(voice))
    return voice


def _file_read(slug, x, raw, lead, n, meta):
    """One read of line x (a file that starts with the lead-in, unless lead is None): cut the lead away, level it,
    add it to takes.json and assets.json as take n. Returns the take."""
    d, cp, sp, tp, ap = film_paths(slug)
    folder = os.path.join(PUB, "films", slug, "audio", "vo", x["id"]); os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, f"{x['id']}-{n}.wav")
    if lead is None:   # a plain read: trim to the speech and level it, like a take built from one piece
        y, _ = librosa.load(raw, sr=SR, mono=True); sp_ = speech_spans(raw) or [(0, len(y) / SR)]
        a, b = sp_[0][0], sp_[-1][1]
        seg = y[int(max(0, a - 0.04) * SR): int(min(len(y) / SR, b + 0.14) * SR)].copy()
        fi, fo = int(0.015 * SR), int(0.06 * SR); seg[:fi] *= np.linspace(0, 1, fi); seg[-fo:] *= np.linspace(1, 0, fo)
        with paths.beside(out, ".raw.wav") as tmp, paths.beside(out, ".wav") as level:
            sf.write(tmp, seg, SR)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", f"loudnorm=I={LUFS}:TP=-1.5:LRA=7", "-ar", str(SR), "-ac", "1", level], check=True)
            paths.settle(level, out)
        dur = round(len(seg) / SR, 3)
    else:
        dur = cut_lead(raw, lead, x["script"], out)
    cl = clarity(out)
    takes = load(tp, {"_note": "Alternatives for the film's sound tracks, keyed by sound.json track id; `chosen` is what plays.", "tracks": {}})
    tr = takes["tracks"].setdefault(x["track"], {"label": x["script"], "chosen": "", "takes": []})
    tid = f"{x['id']}-{n}"
    t = {"id": tid, "name": f"{x['script']} (take {n})", "file": os.path.relpath(out, ROOT), "dur": dur, "text": x["script"],
         "note": f"clarity {cl:.3f}" + (f"; read after: {lead}" if lead else "")}
    tr["takes"] = [o for o in tr["takes"] if o["id"] != tid] + [t]
    save(tp, takes)
    assets = load(ap, {}); assets[os.path.relpath(out, PUB)] = meta; save(ap, assets)
    print(f"  take {n}: {dur:.2f}s  clarity {cl:.3f}  -> {t['file']}")
    return t


def _choose(slug, x, new):
    """The crisper of the new reads plays; the person can ask for another."""
    d, cp, sp, tp, ap = film_paths(slug)
    takes = load(tp, {}); tr = takes["tracks"][x["track"]]
    best = max(new, key=lambda t: float(re.search(r"clarity ([\d.]+)", t["note"]).group(1)))
    tr["chosen"] = best["id"]; tr["label"] = x["script"]; save(tp, takes)
    print(f"  chosen: {best['id']} (the crisper read; pick another with {paths.CLI} film take-use)")


def _next_take(slug, x):
    d, cp, sp, tp, ap = film_paths(slug)
    tr = (load(tp, {}) or {}).get("tracks", {}).get(x["track"], {})
    return max([int(m.group(1)) for t in tr.get("takes", []) for m in [re.search(r"-(\d+)$", t["id"])] if m], default=0) + 1


def record(slug, ids, n_takes=2, direction=None, dry=False, agent=False, as_json=False):
    c, ls = lines(slug); as_json = as_json and agent   # --json is the agent's hand-off, for the MCP tool
    made = {**VOICE, **c["film"].get("voice", {})}
    make, service = (None, None) if agent or str(made.get("provider") or "elevenlabs").strip().lower() != "elevenlabs" else plugin_service(made.get("voice_id"))
    voice = _voice(c, required=not service)
    todo = [x for x in ls if (x["id"] in ids if ids else x["changed"])]
    if not todo:
        if as_json: return print(json.dumps({"slug": slug, "lines": []}))
        print(f"Nothing changed in the script. Name lines to re-record them: {paths.CLI} voice record <slug> <line> ..."); return
    if voice["provider"] != "elevenlabs" and not (dry or agent):
        sys.exit(f"Spliced records through ElevenLabs itself. This project's voice is {provider_name(voice)}: list the lines with\n"
                 f"  {paths.CLI} voice record {slug}{' ' + ' '.join(ids) if ids else ''} --agent\nmake one audio file a line, and file each with {paths.CLI} voice file {slug} <line> <audio> --plain")
    if not (dry or agent or api_key() or service):
        import apikeys
        if not apikeys.own():   # (nothing to set: make.not_yet is the one answer for what can't be made here)
            import make
            sys.exit((make.not_yet("voice") or "No voice service is set up for this here.") + " A recording of a person reading works: "
                     f"{paths.CLI} voice file {slug} <line> <audio> --plain --source recording")
        sys.exit(f"ELEVENLABS_API_KEY isn't set in this project's .env.\n"
                 f"Without one, your AI can read the lines with its own ElevenLabs connector: {paths.CLI} voice record {slug}{' ' + ' '.join(ids) if ids else ''} --agent")
    jobs = []
    for x in todo:
        i = ls.index(x); prev = ls[i - 1]["script"] if i > 0 else None
        text, lead = prompt_for(x, prev, voice, direction)
        other = voice["provider"] != "elevenlabs" or service   # the prompt's tone tags and lead-in are ElevenLabs': another voice, or a plug-in's service, reads the line alone
        jobs.append({"line": x["id"], "script": x["script"], "prompt": x["script"] if other else text, "lead_in": "" if other else lead,
                     "then": f"{paths.CLI} voice file {slug} {x['id']} <audio file> [<audio file> ...]" + (f" --plain --source {voice['provider']}" if voice["provider"] != "elevenlabs" else "")
                             + (f' --direction "{direction}"' if direction else "")})
        if as_json: continue
        print(f"\n{x['id']}: {x['script']}\n  prompt: {jobs[-1]['prompt']}")
        if agent: print(f"  then:   {jobs[-1]['then']}")
    if agent:
        if as_json:
            return print(json.dumps({"slug": slug, "provider": voice["provider"], "voice_id": voice["voice_id"], "voice": voice["name"], "model_id": voice["model_id"],
                                     "tone": voice.get("tone", ""), "takes": n_takes, "lines": jobs}, indent=1))
        if voice["provider"] != "elevenlabs":
            print(f"\nRead each line above with {provider_name(voice)} (voice: {voice['name']}; tone: {voice.get('tone', 'natural')}), the words exactly as"
                  f"\nwritten and nothing before or after them, {n_takes} take{'s' if n_takes != 1 else ''} a line. Save each read as a file, then file"
                  f"\nthe line's reads with the `then` command. After the last: {paths.CLI} voice fit {slug}")
            return
        print(f"\nRead each prompt above with your ElevenLabs connector, exactly as written (the [tone] tags direct it, and the"
              f"\nlead-in before the line is cut away when it is filed): voice {voice['name']} ({voice['voice_id']}),"
              f" model {voice['model_id']}, {n_takes} take{'s' if n_takes != 1 else ''} a line."
              f"\nDownload each read, then file the line's reads with the `then` command. After the last: {paths.CLI} voice fit {slug}")
        return
    if dry: return
    if service and direction:
        print(f"\n({service['name']} reads the words as they are written: --direction isn't used)")
    for x, job in zip(todo, jobs):
        n0 = _next_take(slug, x); new = []
        print(f"\n{x['id']}:")
        for k in range(n_takes):
            seed = 1000 + n0 + k
            folder = os.path.join(PUB, "films", slug, "audio", "vo", x["id"]); os.makedirs(folder, exist_ok=True)
            if service:
                try:
                    got = make.take(service, {"kind": "voice", "prompt": x["script"], "film": slug, "voice": voice["voice_id"] or None, "seed": seed})
                except make.MakeError as e:   # (what was read before it is filed already, and stays)
                    if new: _choose(slug, x, new)
                    sys.exit(f"Spliced: {e}")
                raw = os.path.join(folder, f"{x['id']}-{n0 + k}-raw{got['ext']}")
                with paths.writing(raw, "wb") as f: f.write(got["data"])
                new.append(_file_read(slug, x, raw, None, n0 + k, {
                    "source": service.get("service") or service["id"], "model": got.get("model") or "", "voice": got.get("voice") or voice["name"],
                    "prompt": x["script"], "characters": len(x["script"]), "seed": got.get("seed"), "note": "voice.py: levelled to %.0f LUFS" % LUFS}))
                continue
            audio, chars = tts(job["prompt"], voice, seed)
            raw = os.path.join(folder, f"{x['id']}-{n0 + k}-raw.mp3")
            with paths.writing(raw, "wb") as f: f.write(audio)
            new.append(_file_read(slug, x, raw, job["lead_in"], n0 + k, {
                "source": "elevenlabs", "model": voice["model_id"], "voice": f"{voice['name']} ({voice['voice_id']})",
                "prompt": job["prompt"], "characters": chars, "seed": seed, "note": "voice.py: lead-in cut, levelled to %.0f LUFS" % LUFS}))
        _choose(slug, x, new)
    print(f"\nNow: {paths.CLI} voice fit {slug}")


# ---------- file: reads your AI made with its own connector ----------
SOUNDS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".aif", ".aiff", ".caf", ".mp4", ".m4v", ".mov", ".webm")
LARGEST, LONGEST = 300_000_000, 30 * 60   # bytes, and seconds: more than any line's read
READERS = "mp3,wav,w64,aac,ogg,flac,aiff,mov,matroska,caf"   # ffmpeg's, for the kinds above. None of them opens another file


def _no_sound(f):
    sys.exit(f"{os.path.basename(f)} isn't a sound file, so nothing was filed. Give the read itself as a sound file (MP3, WAV, M4A, OGG, FLAC or AIFF): "
             "the one the voice service made, or a recording.")


def _too_big(f):
    sys.exit(f"{os.path.basename(f)} is too big for a line's read, so nothing was filed: under {LARGEST // 1_000_000} MB and {LONGEST // 60} minutes, please.")


@contextlib.contextmanager
def _sounds_in(files, at):
    """The sound of each of the files, and nothing else they hold (no tags, no picture), as new FLACs in a room of their own, gone when the
    block ends. `at`: where they are headed. What can't be read as sound ends here, before anything comes into the project."""
    with paths.room(at) as room:
        sounds = []
        for k, f in enumerate(files):
            given, out = os.path.join(room, f"{k}.given"), os.path.join(room, f"{k}.flac")
            shutil.copyfile(f, given)
            try:
                subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "quiet", "-protocol_whitelist", "file", "-format_whitelist", READERS, "-i", given, "-map", "0:a:0",
                                "-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", "-t", str(LONGEST + 1),
                                "-ar", str(SR), "-ac", "1", "-c:a", "flac", "-sample_fmt", "s16", out], check=True, timeout=300)   # (what every step after this reads it as)
                n = sf.info(out).duration
            except (subprocess.SubprocessError, sf.SoundFileError):
                n = 0
            os.remove(given)
            if not n: _no_sound(f)
            if n > LONGEST: _too_big(f)
            sounds.append(out)
        yield sounds


def file_reads(slug, line_id, files, direction=None, plain=False, source=None):
    """File reads of one line made elsewhere (your AI's ElevenLabs connector) from the prompt `record --agent` gave:
    the lead-in is cut away (unless plain: the file is the line alone), each is levelled and becomes a take. Every file is looked at
    before anything comes into the project, a link by what it leads to, and only the sound in it comes in."""
    c, ls = lines(slug); voice = _voice(c); tp = film_paths(slug)[3]
    x = next((l for l in ls if l["id"] == line_id), None) or sys.exit(f"no line {line_id} ({paths.CLI} voice status {slug})")
    i = ls.index(x); prev = ls[i - 1]["script"] if i > 0 else None
    text, lead = prompt_for(x, prev, voice, direction)
    for f in files:
        if not os.path.isfile(f): sys.exit(f"no file {f}. Nothing was filed.")
        for name in (os.path.basename(f), os.path.basename(os.path.realpath(f))):   # (a download may have no ending at all)
            if name.startswith(".") or os.path.splitext(name)[1].lower() not in ("", *SOUNDS): _no_sound(f)
        if os.path.getsize(f) > LARGEST: _too_big(f)
    no = paths.missing("ffmpeg", "Filing a read")
    if no: sys.exit(no)
    with _sounds_in(files, tp) as sounds:
        folder = os.path.join(PUB, "films", slug, "audio", "vo", x["id"]); os.makedirs(folder, exist_ok=True)
        n0 = _next_take(slug, x); new = []
        print(f"{x['id']}: {x['script']}")
        for k, (f, sound) in enumerate(zip(files, sounds)):
            raw, out = (os.path.join(folder, f"{x['id']}-{n0 + k}{end}") for end in ("-raw.flac", ".wav"))
            theirs = {os.path.realpath(f)} | {p for p in (raw, out) if os.path.lexists(p)}   # (there before this: not this run's to take away)
            src = str(source or voice["provider"]).strip().lower()
            try:
                if not paths.settle(sound, raw): sys.exit(f"{os.path.basename(f)} couldn't be brought into the project. It wasn't filed.")
                new.append(_file_read(slug, x, raw, None if plain else lead, n0 + k, {
                    "source": src, "via": "recorded by a person" if src == "recording" else f"your AI's {PROVIDERS.get(src, src)} connector", "model": voice["model_id"],
                    "voice": f"{voice['name']} ({voice['voice_id']})" if voice["voice_id"] else voice["name"], "prompt": x["script"] if plain else text,
                    "note": "voice.py file: " + ("levelled" if plain else "lead-in cut, levelled") + " to %.0f LUFS" % LUFS}))
            except BaseException:   # one that can't be used leaves nothing, unless it is a take already; the person's own file is where it was
                listed = [t.get("file") for t in ((load(tp, {}) or {}).get("tracks", {}).get(x["track"]) or {}).get("takes", [])]
                if os.path.relpath(out, ROOT) not in listed:
                    for p in (raw, out):
                        if p not in theirs and os.path.isfile(p): os.remove(p)
                    if not os.listdir(folder): os.rmdir(folder)
                raise
    _choose(slug, x, new)
    print(f"\nWhen every line is in: {paths.CLI} voice fit {slug}")


# ---------- take: build one from pieces ----------
def take(slug, line_id, pieces, text, gap=0.42, use=False, note=""):
    """Join speech spans from any files into one take of `line_id` (pieces: (file, a, b) in seconds), each trimmed to
    40 ms before and 140 ms after its speech with short fades, `gap` seconds of silence between, levelled to LUFS."""
    d, cp, sp, tp, ap = film_paths(slug)
    c, ls = lines(slug); x = next((l for l in ls if l["id"] == line_id), None) or sys.exit(f"no line {line_id}")
    parts = []
    for i, (f, a, b) in enumerate(pieces):
        y, _ = librosa.load(f, sr=SR, mono=True)
        seg = y[int(max(0, a - 0.04) * SR): int(min(len(y) / SR, b + 0.14) * SR)].copy()
        fi, fo = int(0.012 * SR), int(0.05 * SR); seg[:fi] *= np.linspace(0, 1, fi); seg[-fo:] *= np.linspace(1, 0, fo)
        rms = np.sqrt(np.mean(seg ** 2)) + 1e-9; parts.append(seg / rms * 0.05)     # match the pieces to each other first
        if i < len(pieces) - 1: parts.append(np.zeros(int(max(0.0, gap - 0.18) * SR)))
    takes = load(tp, {"_note": "Alternatives for the film's sound tracks, keyed by sound.json track id; `chosen` is what plays.", "tracks": {}})
    tr = takes["tracks"].setdefault(x["track"], {"label": text, "chosen": "", "takes": []})
    k = len(tr["takes"]) + 1; tid = f"{line_id}-{k}"
    folder = os.path.join(PUB, "films", slug, "audio", "vo", line_id); os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, f"{tid}.wav")
    with paths.beside(out, ".raw.wav") as tmp, paths.beside(out, ".wav") as level:
        sf.write(tmp, np.concatenate(parts), SR)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", f"loudnorm=I={LUFS}:TP=-1.5:LRA=7", "-ar", str(SR), "-ac", "1", level], check=True)
        paths.settle(level, out)
    dur = round(librosa.get_duration(path=out), 3); cl = clarity(out)
    src = ", ".join(f"{os.path.basename(f)}@{a:.2f}-{b:.2f}" for f, a, b in pieces)
    tr["takes"].append({"id": tid, "name": f"{text} (take {k})", "file": os.path.relpath(out, ROOT), "dur": dur, "text": text,
                        "note": f"clarity {cl:.3f}; from {src}" + (f"; {note}" if note else "")})
    if use or not tr.get("chosen"): tr["chosen"] = tid
    tr["label"] = text
    assets = load(ap, {}); assets[os.path.relpath(out, PUB)] = {"source": "elevenlabs", "voice": "Kai", "prompt": text, "note": f"voice.py take: {src}" + (f"; {note}" if note else "")}
    save(tp, takes); save(ap, assets)
    print(f"{tid}: {dur:.2f}s clarity {cl:.3f}{'  (chosen)' if tr['chosen'] == tid else ''}  <- {src}")
    return tid


# ---------- fit ----------
def fit(slug):
    """Point every line at its chosen take, retime what the film shows to the reads, rebuild sound.json."""
    d, cp, sp, tp, _ = film_paths(slug)
    if not os.path.isfile(SKETCH):
        return put_in(slug)
    c, ls = lines(slug); F = c["film"]; takes = load(tp, {}).get("tracks", {})
    beats = {b.get("storyboard"): b for b in F["beats"]}
    for x in ls:
        tr = takes.get(x["track"]); t = next((t for t in (tr or {}).get("takes", []) if t["id"] == (tr or {}).get("chosen")), None)
        if not t: continue
        rel = os.path.relpath(os.path.join(ROOT, t["file"]), PUB); text = t.get("text", x["script"])
        if x["id"] == "bridge": F["vo"].update(src=rel, text=text)
        else:
            l = next(l for l in F["voLines"] if l["id"] == x["id"]); l.update(src=rel, text=text); l["beat"] = x["beat"]
        x["file"], x["recorded"] = rel, text
    save(cp, c)
    # the bridge: its moments follow the read's phrases (score_sketch.py voice), "the joy of the work" its last words
    br_line = next((x for x in ls if x["id"] == "bridge"), None)
    env = {**os.environ, "FILM": slug}
    if br_line:
        subprocess.run(**starts.theirs(SKETCH, "voice", os.path.join(PUB, br_line["file"]), root=ROOT, env=env), check=True)
        c = load(cp); F = c["film"]; beats = {b.get("storyboard"): b for b in F["beats"]}
        br = next(b for b in F["beats"] if b.get("kind") == "bridge")
        if br.get("joyWords"):
            spans = speech_spans(os.path.join(PUB, br_line["file"]), gap=0.3)
            a, e = spans[-1]; words = br_line["recorded"].split(". ")[-1].split()
            times = word_times(words, a, e - a, F["vo"]["at"] - br["at"])
            jw = [w.strip(".,").lower() for w in words]
            k = len(jw) - 5
            if jw[k:] == ["the", "joy", "of", "the", "work"]:
                br["joyWords"] = [[w, times[k + i]] for i, w in enumerate(["the", "joy", "of", "the", "work"])]
                j = dict(zip(["the", "joy", "of", "the2", "work"], [t for _, t in br["joyWords"]]))
                if br.get("joyLine"):
                    br["joyLine"].update(soften=round(j["the"] - 0.16, 2), paint=[round(j["joy"] - 0.05, 2), br["joyLine"]["paint"][1]],
                                         rays=round(j["joy"] + 0.24, 2), cursor=round(j["work"] - 0.33, 2), ripple=round(j["work"] + 0.15, 2))
        br["sub"] = br_line["recorded"]
    # every other line: its beat's on-screen words land on the read
    for x in ls:
        if x["id"] == "bridge": continue
        b = beats.get(x["beat"]); f = os.path.join(PUB, x["file"])
        if not b or not os.path.exists(f): continue
        sp_ = speech_spans(f); a, e = sp_[0][0], sp_[-1][1]
        shown = (b.get("copyText") or b.get("line") or " ".join(b.get("copy") or [])).replace(" / ", " ").split()
        if not shown or b.get("kind") == "opening": continue
        rel_beat = "copyText" in b                       # chapter lines time words from the beat; think/ideas use film time
        base = x["at"] - (b["at"] if rel_beat else 0)
        b["wordTimes"] = word_times(shown, a, e - a, base)
        if norm(" ".join(shown)) != norm(x["recorded"]): print(f"  note: {x['beat']} shows '{' '.join(shown)}' while the voice says '{x['recorded']}'")
    save(cp, c)
    subprocess.run(**starts.theirs(SKETCH, "sound", root=ROOT, env=env), check=True)
    # the script: what's recorded is what's planned
    sb = load(sp)
    for x in ls:
        for b in sb.get("beats", []):
            if b["id"] == x["beat"] and not b.get("vo"): b["vo"] = x["recorded"]
    save(sp, sb)
    status(slug)


# ---------- fit, in a project with no script of its own ----------
def _heard(path):
    """A file's samples, every channel, at SR."""
    return np.atleast_2d(librosa.load(path, sr=SR, mono=False)[0])


def _level(y, gain):
    return 10 * np.log10(np.mean(y ** 2) + 1e-12) + 20 * np.log10(max(float(gain), 1e-6))


def _gain(t):
    return 1.0 if t.get("gain") is None else t["gain"]


def _phrases(t, gap):
    """When a voice track speaks, in film seconds: what its file says between its offset and its end, joined over pauses shorter than `gap`."""
    off, start = float(t.get("offset") or 0), float(t.get("start") or 0)
    end = off + float(t.get("dur") or 1e9)
    return [(round(max(a, off) - off + start, 2), round(min(b, end) - off + start, 2)) for a, b in speech_spans(os.path.join(ROOT, t["file"]), gap=gap) if b > off and a < end]


def _made_dip(k):
    """Is this dip one `dip` wrote, and as it wrote it? One whose numbers somebody changed is theirs."""
    return isinstance(k, dict) and k.get("made") == [k.get("db"), k.get("attack"), k.get("release")]


def dip(S, scored=False):
    """The music in this sound.json leans back under the lines `voice fit` put in: measured, phrase by phrase, and no deeper than it must be.
    The player has one depth a track, so the phrase that needs most decides it. Somebody's own `duck` is kept. Returns what is left to do:
    music so loud that the deepest dip isn't enough. `scored`: its gain is in cues.json too, where `soundkit score` takes it from."""
    there = lambda t: t.get("file") and os.path.isfile(os.path.join(ROOT, t["file"]))
    voices = [t for t in S["tracks"] if t.get("lane") == "voice" and there(t)]
    if not any(t.get("made") == "voice" for t in voices):
        return []
    said, loud = [], []
    for t in voices:
        y, at = _heard(os.path.join(ROOT, t["file"])), float(t.get("offset") or 0) - float(t.get("start") or 0)
        words = _phrases(t, 0.12)
        for a, b in _phrases(t, ATTACK + RELEASE):   # (pauses too short for the music to come back in are a part of the phrase)
            part = [y[:, int((p + at) * SR): int((q + at) * SR)] for p, q in words if p >= a - 0.01 and q <= b + 0.01]
            if sum(x.shape[1] for x in part):
                said.append((a, b, _level(np.concatenate(part, axis=1), _gain(t))))
    for m in S["tracks"]:
        if m.get("lane") != "music" or not there(m) or ("duck" in m and not _made_dip(m["duck"])):
            continue
        y, at = _heard(os.path.join(ROOT, m["file"])), float(m.get("offset") or 0) - float(m.get("start") or 0)
        need = []
        for a, b, level in said:
            under = y[:, max(0, int((a + at) * SR)): max(0, int((b + at) * SR))]
            if under.shape[1]:
                need.append((_level(under, _gain(m)) - (level - UNDER), a, b))
        need = [n for n in need if n[0] > 0.1]
        m.pop("duck", None)
        if need:
            db = -round(min(DEEPEST, max(n[0] for n in need)), 1)
            m["duck"] = {"db": db, "attack": ATTACK, "release": RELEASE, "phrases": [[a, b] for _, a, b in need], "made": [db, ATTACK, RELEASE]}
            over = max(n[0] for n in need) - DEEPEST
            if over > 0.05:
                lower = max(0.01, int(_gain(m) * 10 ** (-over / 20) * 100) / 100)   # (rounded down, so that it is enough)
                fix = "Turn the music down some other way: its `gain` is as low as it goes" if lower >= _gain(m) else (
                    f"Lower its `gain` in sound.json from {_gain(m):g} to {lower:g}"
                    + (", and give `music` in cues.json the same `gain`, which the next `soundkit score` uses" if scored and m.get("id") == "music" else ""))
                loud.append(f"{m.get('id')}: still {over:.1f} dB too loud under the words when it is dipped by {DEEPEST:g} dB, the most Spliced dips it. {fix}")
    return loud


def _plays(d):
    """Does the film's code play its sound.json?"""
    code = ""
    for dp, _, files in os.walk(d):
        for n in files:
            if n.endswith((".tsx", ".ts", ".jsx", ".js")):
                with open(os.path.join(dp, n), encoding="utf-8", errors="replace") as f:
                    code += f.read() + "\n"
    return bool(re.search(r"""(?:\bfrom|\brequire\(|\bimport\()\s*['"][^'"]*sound\.json['"]""", code) and re.search(r"<(SoundTracks|Audio|Html5Audio)\b", code))


def put_in(slug):
    """Each line's chosen read on its beat in sound.json, and its words in cues.json. A track whose start isn't the one written here was moved
    by somebody: it stays where it is. Says when each line is spoken, and what there is left to do."""
    d, cp, _, _, _ = film_paths(slug)
    c, ls = lines(slug)
    path = os.path.join(d, "sound.json")
    S = load(path) if os.path.exists(path) else {"_note": "The film's mix. Remotion plays it (lib/sound.tsx); sound.py reads it for the film screen.", "tracks": []}
    if not isinstance(S, dict) or not isinstance(S.get("tracks"), list):
        sys.exit(f"{paths.rel(path)} can't be read as a film's sound. Nothing was changed.")
    had, new, do = {t.get("id"): t for t in S["tracks"]}, {}, untimed()
    ours = lambda t: t.get("made") == "voice" and t.get("start") == t.get("placed")
    for x in ls:
        t = next((t for t in x["takes"] if t["id"] == x["chosen"]), None)
        file = t["file"] if t else paths.rel(os.path.join(PUB, x["file"]))
        if not os.path.isfile(os.path.join(ROOT, file)):
            do.append(f"{x['id']}: has no read yet ({paths.CLI} voice record {slug} {x['id']})"); continue
        x["read"], x["text"] = file, (t.get("text") if t else None) or x["recorded"] or x["script"]
        old = had.get(x["track"])
        tr = {**(old or {"id": x["track"], "lane": "voice", "gain": 1}), "name": x["text"]}
        if old and old.get("name") not in (None, "", x["recorded"]): tr["name"] = old["name"]   # (not the words it was given here: somebody's own)
        if tr.get("file") != file:
            off = float((t or {}).get("offset") or 0)
            tr.update(file=file, offset=off, dur=round(float((t or {}).get("dur") or librosa.get_duration(path=os.path.join(ROOT, file))) - off, 3))
            tr.pop("take", None)
        if not old or ours(old):
            tr.update(start=round(x["at"], 3), made="voice", placed=round(x["at"], 3))
        elif abs(float(tr.get("start") or 0) - x["at"]) > 0.001:
            do.append(f"{x['id']}: starts at {float(tr.get('start') or 0):.2f}s, where somebody put it, and is kept there (its beat would have it at {x['at']:.2f}s)")
        new[x["track"]] = tr
    if not new:
        sys.exit("\n".join([f"{slug}: no line can be put in the film yet. Nothing was changed.", *do]))
    lined = {x["track"] for x in ls}
    gone = {i for i, t in had.items() if ours(t) and i not in lined}   # (put in here once, for a line there is no longer)
    spoken = {i: _phrases(t, 0.3) for i, t in new.items()}
    for t in S["tracks"]:
        if t.get("lane") != "voice" or t.get("id") in lined | gone or not t.get("file"):
            continue
        f, a = os.path.join(ROOT, t["file"]), float(t.get("start") or 0)
        b = a + float(t.get("dur") or (librosa.get_duration(path=f) - float(t.get("offset") or 0) if os.path.isfile(f) else 0))
        hit = [i for i, ph in spoken.items() if ph and ph[0][0] < b and ph[-1][1] > a]
        if hit:
            sys.exit(f"The voice track {t.get('id')!r} in {paths.rel(path)} wasn't put there by Spliced, and it would speak at the same time as "
                     f"{', '.join(i.removeprefix('voice-') for i in hit)}. Take it out, or move it, and run this again. Nothing was changed.")
    S["tracks"] = [new.pop(t.get("id"), t) for t in S["tracks"] if t.get("id") not in gone]
    S["tracks"] += new.values()
    loud = dip(S, bool(c.get("music")))
    for x in ls:
        if "text" in x:
            l = c["film"]["vo"] if x["track"] == "voice" else next(l for l in c["film"]["voLines"] if l["id"] == x["id"])
            l.update(src=os.path.relpath(os.path.join(ROOT, next(t["file"] for t in S["tracks"] if t.get("id") == x["track"])), PUB), text=x["text"])
    save(path, S); save(cp, c)
    do += [f"{x['id']}: no speech found in its read ({x['read']})" for x in ls if x["track"] in spoken and not spoken[x["track"]]] + loud
    print("Spoken, in film seconds:")
    put = [(x, spoken[x["track"]]) for x in ls if spoken.get(x["track"])]
    for n, (x, ph) in enumerate(put):
        print(f"  {x['id']}: " + ", ".join(f"{a:.2f} to {b:.2f}" for a, b in ph) + f"  \"{x['text']}\"")
        if x["end"] is not None and ph[-1][1] - x["end"] > 0.05:
            do.append(f"{x['id']}: runs {ph[-1][1] - x['end']:.2f}s past its beat, which ends at {x['end']:.2f}s. Make the beat longer: "
                      "its end in cues.json `scenes`, the beats after it, and any time the film's code has of its own")
        if n + 1 < len(put) and put[n + 1][1][0][0] < ph[-1][1]:
            do.append(f"{x['id']}: is still speaking when {put[n + 1][0]['id']} begins")
        if norm(x["text"]) != norm(x["script"]):
            do.append(f"{x['id']}: the board now says \"{x['script']}\" ({paths.CLI} voice record {slug} {x['id']})")
    if not _plays(d):
        do.append(f"The film's code doesn't play its sound yet. In its component, in {paths.rel(d)}:\n"
                  "    import sound from './sound.json';\n    import {SoundTracks, type Sound} from '../../lib/sound';\n"
                  "    <SoundTracks sound={sound as unknown as Sound} duration={<the film's length in seconds>} />")
    if do:
        print("\nTo do:\n" + "\n".join(f"  {x}" for x in do) + f"\nThen, when a beat or a read has changed: {paths.CLI} voice fit {slug}")


def word_times(words, start, dur, base):
    """Each word's onset: the read's speech span shared out by syllables, offset into the beat (or the film)."""
    syl = [syllables(w) for w in words]; per = dur / max(1, sum(syl)); t, out = 0, []
    for s in syl: out.append(round(base + start + t * per, 3)); t += s
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        import apikeys
        sys.exit(__doc__ if apikeys.own() else __doc__.replace(KEY_HELP, "`record --agent` lists the prompts for your AI's voice connector")
                 .replace("# no key needed: the prompts", "# the prompts"))
    cmd, slug, rest = a[0], paths.name_of(a[1], "a film", os.path.join(REM, "src", "films"), paths.PUBLIC_FILMS), a[2:]
    opt = lambda k, d=None: rest[rest.index(k) + 1] if k in rest else d
    VALUED = {"--takes", "--direction", "--text", "--gap", "--note", "--source"}
    ids = [x for i, x in enumerate(rest) if not x.startswith("--") and (i == 0 or rest[i - 1] not in VALUED)]
    # a voice made by a service may be turned off by a plug-in (plugins.allows("voice")): a person's own recording never is
    if (cmd == "record" or (cmd == "file" and str(opt("--source") or "").lower() != "recording")):
        import plugins
        if not plugins.allows("voice"):
            sys.exit(plugins.refused("voice") + (" A recording of a person reading still works: "
                     f"{paths.CLI} voice file {slug} <line> <audio> --plain --source recording" if cmd == "file" else
                     " A film needs no voice: its words can be the ones on screen."))
    if cmd == "status": status(slug)
    elif cmd == "record": record(slug, ids, int(opt("--takes", 2)), opt("--direction"), "--dry-run" in rest, "--agent" in rest, "--json" in rest)
    elif cmd == "file":
        if len(ids) < 2: sys.exit(f"usage: {paths.CLI} voice file <slug> <line> <audio> [<audio> ...]")
        file_reads(slug, ids[0], [os.path.abspath(f) for f in ids[1:]], opt("--direction"), "--plain" in rest, opt("--source"))
    elif cmd == "fit": fit(slug)
    elif cmd == "take":
        ps = []
        for r in ids[1:]:
            f, rng = r.rsplit("@", 1); a, b = (float(v) for v in rng.split("-")); ps.append((os.path.abspath(f), a, b))
        take(slug, ids[0], ps, opt("--text") or sys.exit("--text is the line's words"), float(opt("--gap", 0.42)), "--use" in rest, opt("--note", ""))
    else: sys.exit(__doc__)
