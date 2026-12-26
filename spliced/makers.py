"""The providers `spliced make` knows: a recipe each, and at most a key (apikeys.py).

A recipe is a table (a plug-in's MAKE_PROVIDERS take the same shape, plugins.py):
  id, kind, tier ("service" or "local"), name, service (the account: its key, and SPLICED_MAKE_HOST_<SERVICE>),
  key (the environment name of its key, or None), host (the https address its key goes to, and only there),
  hosts ({name: the provider's own other https address}, one a project picks by name in spliced.json "make":
  {"hosts": {service: name}}: an account that keeps its requests in a region), or none,
  auth ((header, "... {key}"): how the key is sent), model (its default), licence, licence_url, docs,
  estimate(req) -> (US dollars or None for unknown, "how that was worked out"),
  ready(req) -> None, or why it can't be used here,
  make(req, send) -> {"data": bytes, "model", "seed", "voice", "amount": {...}}.
`send(method, path, body=None, query=None, headers=None, timeout=180)` is make.sender's: the request goes to the
recipe's host with its key in its header; the recipe never sees the key. req holds prompt, model, voice, seconds,
size, seed, instrumental, film, name, kind.

Prices are list prices read from the providers' pages on 17 Dec 2026, used only to estimate before a call; a plan's
own credits may differ. NONE OF THESE RECIPES HAS BEEN RUN AGAINST THE REAL SERVICE: each was built from the
documentation named in its `docs`, and tested against a stand-in that answers the way that documentation says.
"""
import json, os, re, shutil, subprocess, tempfile

import make
import paths

ELEVENLABS = "https://api.elevenlabs.io"
GATEWAY = "https://ai-gateway.vercel.sh"
# The Gateway's address for an account whose requests must stay in the EU. Its usual address refuses such an
# account with a 403 that names this one ("... require Regional Hosting, so it must be sent to ..."), read 17 Dec 2026.
GATEWAY_REGIONS = {"eu": "https://eu.ai-gateway.vercel.sh"}
EL_AUTH = ("xi-api-key", "{key}")
BEARER = ("Authorization", "Bearer {key}")
EL_LICENCE = ("ElevenLabs' terms: commercial use on a paid plan, not on the free plan",
              "https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform")


def _voice_cfg(req):
    """The voice to read with: --voice, else the project's spliced.json "voice" (voice_id, model_id)."""
    v = paths.CONFIG.get("voice") if isinstance(paths.CONFIG.get("voice"), dict) else {}
    return str(req.get("voice") or v.get("voice_id") or "").strip(), str(req.get("model") or v.get("model_id") or "").strip(), str(v.get("name") or "")


def _seconds(req, lo, hi, default):
    s = req.get("seconds")
    s = default if s is None else float(s)
    if not lo <= s <= hi:
        raise make.MakeError(f"this makes {lo:g} to {hi:g} seconds, not {s:g}")
    return s


def _no_seed(r, req):
    """A seed asked for where the provider takes none: said, and not sent (the record says none)."""
    if req.get("seed") is not None:
        req.setdefault("notes", []).append(f"{r['name']} takes no seed here: it wasn't sent, and the record says none")


# ---------- voice ----------
def _el_voice_price(model):
    return 0.04 if re.search(r"flash|turbo", model or "") else 0.08   # per 1,000 characters (ElevenLabs API pricing)


def _el_voice_ready(req):
    vid, _, _ = _voice_cfg(req)
    if not vid:
        return 'no voice is set: --voice <ElevenLabs voice id>, or spliced.json "voice": {"voice_id": ...}'
    if not re.fullmatch(r"[A-Za-z0-9]{1,64}", vid):
        return f"{vid!r} isn't an ElevenLabs voice id"
    return None


def _el_voice_estimate(req):
    _, model, _ = _voice_cfg(req)
    model = model or "eleven_multilingual_v2"
    n = len(req.get("prompt") or "")
    p = _el_voice_price(model)
    return n / 1000 * p, f"{n} characters at ${p:.2f} a 1,000, {model}, list price"


def _el_voice(req, send):
    vid, model, name = _voice_cfg(req)
    model = model or "eleven_multilingual_v2"
    body = {"text": req["prompt"], "model_id": model}
    if req.get("seed") is not None:
        body["seed"] = int(req["seed"])
    ans = send("POST", f"/v1/text-to-speech/{vid}", body=body, query={"output_format": "mp3_44100_128"})
    return {"data": ans["body"], "model": model, "seed": req.get("seed"), "voice": f"{name} ({vid})" if name else vid,
            "amount": {"characters": len(req["prompt"])}}


GATEWAY_SPEECH_PRICES = {"elevenlabs/eleven-v4": 0.00008, "elevenlabs/eleven-v3": 0.00008, "elevenlabs/eleven-multilingual-v2": 0.00008,
                         "elevenlabs/eleven-v4-turbo": 0.00004, "elevenlabs/eleven-flash-v2.5": 0.00004}   # a character


def _gw_speech_estimate(req):
    model = req.get("model") or "elevenlabs/eleven-v4"
    n = len(req.get("prompt") or "")
    p = GATEWAY_SPEECH_PRICES.get(model)
    return (None, f"Spliced has no price for {model}") if p is None else (n * p, f"{n} characters at ${p * 1000:.3f} a 1,000, {model}, list price")


def _gw_speech_ready(req):
    vid, _, _ = _voice_cfg(req)
    return None if vid else 'no voice is set: --voice <the voice>, or spliced.json "voice": {"voice_id": ...}'


def _gw_speech(req, send):
    model = req.get("model") or "elevenlabs/eleven-v4"
    vid, _, name = _voice_cfg({**req, "model": ""})
    r = RECIPE["gateway-speech"]
    _no_seed(r, req)
    ans = send("POST", "/v4/ai/speech-model", body={"text": req["prompt"], "voice": vid, "outputFormat": "mp3"},
               headers={"ai-gateway-protocol-version": "0.0.1", "ai-speech-model-specification-version": "4", "ai-model-id": model})
    j = make.answer_json(r, ans)
    if not isinstance(j, dict) or not j.get("audio"):
        raise make.MakeError(f"{r['name']} answered with no audio. Nothing was filed.")
    return {"data": make.b64(r, j["audio"]), "model": model, "seed": None, "voice": f"{name} ({vid})" if name else vid,
            "amount": {"characters": len(req["prompt"])}}


def _hf_ready(req):
    import hfcli
    own = os.environ.get("HYPERFRAMES_CLI")
    if own and os.path.isfile(own):
        return None
    if not hfcli.available():
        return "needs HyperFrames (Node.js 22 or newer)"
    major = hfcli.node_major()
    if major is None or major < 22:
        return "needs Node.js 22 or newer for HyperFrames"
    py = os.environ.get("HYPERFRAMES_PYTHON") or shutil.which("python3") or "python3"
    try:
        has = subprocess.run([py, "-c", "import importlib.util as u, sys; sys.exit(0 if u.find_spec('kokoro_onnx') and u.find_spec('soundfile') else 1)"],
                             capture_output=True, timeout=20, cwd=os.path.abspath(os.sep)).returncode == 0
    except (OSError, subprocess.SubprocessError):
        has = False
    return None if has else "needs Python with kokoro-onnx and soundfile (pip install kokoro-onnx soundfile); its model is fetched once on first use"


def _hf_speech(req, send):
    """HyperFrames' own speech (its `tts` command, the Kokoro-82M model, on this machine; it needs Python with
    kokoro-onnx and soundfile, and fetches its model once). The text goes in a file, so no word is taken for an option."""
    import hfcli
    voice = str(req.get("voice") or "af_heart")
    if not re.fullmatch(r"[a-z]{2}_[a-z0-9]{1,30}", voice):
        raise make.MakeError(f"{voice!r} isn't one of HyperFrames' voices (like af_heart)")
    with tempfile.TemporaryDirectory(prefix="spliced-tts-") as d:
        txt, wav = os.path.join(d, "line.txt"), os.path.join(d, "speech.wav")
        with open(txt, "w", encoding="utf-8") as f:
            f.write(req["prompt"])
        try:
            p = subprocess.run(hfcli.argv("tts", "--text-file", txt, "--voice", voice, "--output", wav, "--json", at=d), env=hfcli.env(),
                               capture_output=True, text=True, timeout=900, cwd=hfcli.start(d))
        except (OSError, subprocess.TimeoutExpired) as e:
            raise make.MakeError(f"HyperFrames' speech couldn't run ({type(e).__name__})") from None
        said = {}
        for line in reversed((p.stdout or "").splitlines()):
            try:
                said = json.loads(line)
                break
            except ValueError:
                continue
        if p.returncode != 0 or not os.path.isfile(wav):
            why = (said.get("error") or {}).get("message") if isinstance(said.get("error"), dict) else said.get("message")
            raise make.MakeError("HyperFrames' speech didn't make a file: " + re.sub(r"\s+", " ", str(why or (p.stderr or p.stdout or "no reason given")))[:300])
        with open(wav, "rb") as f:
            data = f.read()
    return {"data": data, "model": "Kokoro-82M (HyperFrames tts)", "seed": None, "voice": voice,
            "amount": {"characters": len(req["prompt"]), **({"seconds": said["durationSeconds"]} if isinstance(said.get("durationSeconds"), (int, float)) else {})}}


# ---------- music and sound effects ----------
def _el_music_estimate(req):
    s = _seconds(req, 3, 600, 30)
    return s / 60 * 0.15, f"{s:g} s at $0.15 a minute, list price"


def _el_music(req, send):
    s = _seconds(req, 3, 600, 30)
    r = RECIPE["elevenlabs-music"]
    _no_seed(r, req)   # (the API takes no seed with a prompt)
    model = req.get("model") or "music_v1"
    body = {"prompt": req["prompt"], "music_length_ms": int(round(s * 1000)), "model_id": model}
    if req.get("instrumental"):
        body["force_instrumental"] = True
    ans = send("POST", "/v1/music", body=body, timeout=600)
    return {"data": ans["body"], "model": model, "seed": None, "amount": {"seconds": s}}


def _el_effect_estimate(req):
    s = req.get("seconds")
    if s is None:
        return 30 / 60 * 0.12, "up to 30 s at $0.12 a minute (the model picks the length), list price"
    s = _seconds(req, 0.5, 30, 30)
    return s / 60 * 0.12, f"{s:g} s at $0.12 a minute, list price"


def _el_effect(req, send):
    r = RECIPE["elevenlabs-effect"]
    _no_seed(r, req)
    model = req.get("model") or "eleven_text_to_sound_v2"
    body = {"text": req["prompt"], "model_id": model}
    if req.get("seconds") is not None:
        body["duration_seconds"] = _seconds(req, 0.5, 30, 30)
    ans = send("POST", "/v1/sound-generation", body=body, query={"output_format": "mp3_44100_128"})
    return {"data": ans["body"], "model": model, "seed": None, "amount": ({"seconds": body["duration_seconds"]} if "duration_seconds" in body else {})}


# ---------- pictures ----------
IMAGE_PRICES = {   # US dollars an image, from the Gateway's model list (17 Dec 2026): {size: price}, "" for its base price
    "bfl/flux-3.1-image": {"": 0.015, "1024x1024": 0.015, "1536x1536": 0.021, "2048x2048": 0.03, "2560x2560": 0.065, "3584x3584": 0.1015, "4096x4096": 0.14},
    "bfl/flux-3-image-klein": {"": 0.009, "768x768": 0.008, "1024x1024": 0.009, "1536x1536": 0.011, "2048x2048": 0.014, "4096x4096": 0.036},
    "bfl/flux-pro-1.1": {"": 0.04},
    "meta/muse-image-2.0": {"": 0.01},
}


def _gw_image_estimate(req):
    model = req.get("model") or "bfl/flux-3.1-image"
    table = IMAGE_PRICES.get(model)
    if not table:
        return None, f"Spliced has no price for {model}"
    size = req.get("size") or ""
    p = table.get(size)
    if p is None:   # a size the table doesn't list: the dearest it lists, to be safe
        p = max(table.values())
        return p, f"one image, at most ${p:g}: {model} lists no price at {size}"
    return p, f"one image at ${p:g}, {model}{' at ' + size if size else ''}, list price"


def _gw_image(req, send):
    r = RECIPE["gateway-image"]
    _no_seed(r, req)
    model = req.get("model") or "bfl/flux-3.1-image"
    body = {"model": model, "prompt": req["prompt"], "n": 1, "response_format": "b64_json"}
    if req.get("size"):
        body["size"] = req["size"]
    ans = send("POST", "/v1/images/generations", body=body, timeout=300)
    j = make.answer_json(r, ans)
    data = (j.get("data") if isinstance(j, dict) else None) or []
    first = data[0] if isinstance(data, list) and data and isinstance(data[0], dict) else {}
    if not first.get("b64_json"):
        raise make.MakeError(f"{r['name']} answered with no picture. Nothing was filed.")
    return {"data": make.b64(r, first["b64_json"]), "model": model, "seed": None, "amount": {"images": 1, **({"size": req["size"]} if req.get("size") else {})}}


# ---------- 3D: what the engine already does with Blender ----------
def _blender_ready(req):
    import cut
    return None if cut.blender() else "needs Blender (blender.org, or SPLICED_BLENDER naming its program)"


def _blender(req, send):
    raise make.Handoff([
        "Spliced doesn't make a model from words: build it in Blender (your AI can drive Blender through its own connector), then",
        "export it as glTF 2.0 (.glb), and file it here, which also checks it (parts, clips, size, what to fix):",
        f"  {paths.CLI} make 3d --file <the .glb> --prompt {make.shlex.quote(req.get('prompt') or '<what it is>')}" + (f" --film {req['film']}" if req.get("film") else ""),
        f"Then `{paths.CLI} model <the file>` says what a film needs from it."])


RECIPES = [
    {"id": "elevenlabs-voice", "kind": "voice", "tier": "service", "name": "ElevenLabs", "service": "elevenlabs", "key": "ELEVENLABS_API_KEY",
     "host": ELEVENLABS, "auth": EL_AUTH, "model": "eleven_multilingual_v2", "licence": EL_LICENCE[0], "licence_url": EL_LICENCE[1],
     "docs": "https://elevenlabs.io/docs/api-reference/text-to-speech/convert", "estimate": _el_voice_estimate, "ready": _el_voice_ready, "make": _el_voice},
    {"id": "gateway-speech", "kind": "voice", "tier": "service", "name": "Vercel AI Gateway (speech)", "service": "ai-gateway", "key": "AI_GATEWAY_API_KEY",
     "host": GATEWAY, "hosts": GATEWAY_REGIONS, "auth": BEARER, "model": "elevenlabs/eleven-v4", "licence": "the model maker's terms, through Vercel AI Gateway",
     "licence_url": "https://vercel.com/docs/ai-gateway", "docs": "https://vercel.com/docs/ai-gateway/modalities/text-to-speech",
     "estimate": _gw_speech_estimate, "ready": _gw_speech_ready, "make": _gw_speech},
    {"id": "hyperframes-speech", "kind": "voice", "tier": "local", "name": "HyperFrames' speech (Kokoro, on this machine)", "service": "hyperframes",
     "model": "Kokoro-82M", "licence": "Kokoro-82M is Apache-2.0", "licence_url": "https://huggingface.co/hexgrad/Kokoro-82M",
     "docs": "hyperframes tts --help", "estimate": lambda req: (0, "runs on this machine"), "ready": _hf_ready, "make": _hf_speech},
    {"id": "elevenlabs-music", "kind": "music", "tier": "service", "name": "ElevenLabs Music", "service": "elevenlabs", "key": "ELEVENLABS_API_KEY",
     "host": ELEVENLABS, "auth": EL_AUTH, "model": "music_v1", "licence": EL_LICENCE[0], "licence_url": EL_LICENCE[1],
     "docs": "https://elevenlabs.io/docs/api-reference/music/compose", "estimate": _el_music_estimate, "make": _el_music},
    {"id": "elevenlabs-effect", "kind": "effect", "tier": "service", "name": "ElevenLabs sound effects", "service": "elevenlabs", "key": "ELEVENLABS_API_KEY",
     "host": ELEVENLABS, "auth": EL_AUTH, "model": "eleven_text_to_sound_v2", "licence": EL_LICENCE[0], "licence_url": EL_LICENCE[1],
     "docs": "https://elevenlabs.io/docs/api-reference/text-to-sound-effects/convert", "estimate": _el_effect_estimate, "make": _el_effect},
    {"id": "gateway-image", "kind": "image", "tier": "service", "name": "Vercel AI Gateway (pictures)", "service": "ai-gateway", "key": "AI_GATEWAY_API_KEY",
     "host": GATEWAY, "hosts": GATEWAY_REGIONS, "auth": BEARER, "model": "bfl/flux-3.1-image", "licence": "the model maker's terms (for Flux, Black Forest Labs'), through Vercel AI Gateway",
     "licence_url": "https://vercel.com/docs/ai-gateway", "docs": "https://vercel.com/docs/ai-gateway/modalities/image-generation/openai",
     "estimate": _gw_image_estimate, "make": _gw_image},
    {"id": "blender", "kind": "3d", "tier": "local", "name": "Blender, on this machine", "service": "blender", "model": "Blender",
     "docs": "docs/3d.md", "estimate": lambda req: (0, "runs on this machine"), "ready": _blender_ready, "make": _blender},
]
RECIPE = {r["id"]: r for r in RECIPES}
