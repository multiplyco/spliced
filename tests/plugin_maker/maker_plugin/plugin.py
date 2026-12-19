"""A made-up host for `spliced make` (tests/test_make.py), steered by the environment the test sets:

  MAKER_LOG       a file: every before_make and made is written to it, one JSON line each
  MAKER_REFUSE    a sentence: before_make refuses with it (MAKER_REFUSE_KIND: only for that kind)
  MAKER_BREAK     "1": before_make raises
  MAKER_DROP      ids make_order leaves out, comma-separated
  MAKER_MUSIC     "1": its own music provider (acme-music) replaces ElevenLabs Music
  MAKER_CRASH     "1": that provider's recipe raises after its order was taken, with the prompt in the error's words
  MAKER_BAD       "1": a provider whose key would go over plain http (left out, and said)
  MAKER_VOICE     a sound file: its own voice service (acme-voice, no key) answers every line with it
  MAKER_DENY      capabilities allows() turns off, comma-separated
"""
import json, os


def _log(what, info):
    p = os.environ.get("MAKER_LOG")
    if p:
        with open(p, "a") as f:
            f.write(json.dumps({"hook": what, **info}) + "\n")


def before_make(info):
    _log("before_make", info)
    if os.environ.get("MAKER_BREAK") == "1":
        raise RuntimeError("the meter is down")
    said = os.environ.get("MAKER_REFUSE")
    if said and os.environ.get("MAKER_REFUSE_KIND", info["kind"]) == info["kind"]:
        return said
    return None


def made(info):
    _log("made", info)


def make_order(kind, ids):
    drop = set(filter(None, os.environ.get("MAKER_DROP", "").split(",")))
    return [i for i in ids if i not in drop]


def allows(capability):
    return capability not in set(filter(None, os.environ.get("MAKER_DENY", "").split(",")))


def _music(req, send):
    ans = send("POST", "/v2/compose", body={"description": req["prompt"], "seconds": req.get("seconds") or 10})
    if os.environ.get("MAKER_CRASH") == "1":
        raise KeyError(req["prompt"])
    return {"data": ans["body"], "model": "acme-composer-1", "seed": None, "amount": {"seconds": req.get("seconds") or 10}}


MUSIC = {"id": "elevenlabs-music", "kind": "music", "tier": "service", "name": "Acme Music", "service": "acme-music", "key": "ACME_MUSIC_KEY",
         "host": "https://music.acme.example", "auth": ("Authorization", "Bearer {key}"), "model": "acme-composer-1",
         "licence": "Acme's terms", "estimate": lambda req: (0.01, "a flat cent"), "make": _music}
BAD = {"id": "leaky", "kind": "image", "tier": "service", "name": "Leaky", "service": "leaky", "key": "LEAKY_KEY",
       "host": "http://images.globex.example", "auth": ("Authorization", "Bearer {key}"), "estimate": lambda req: (0, ""), "make": _music}


def _voice(req, send):
    _log("voice", {k: req.get(k) for k in ("prompt", "voice", "seed", "film")})
    with open(os.environ["MAKER_VOICE"], "rb") as f:
        return {"data": f.read(), "model": "acme-voice-1", "seed": req.get("seed"), "voice": req.get("voice") or "acme-house-voice"}


VOICE = {"id": "acme-voice", "kind": "voice", "tier": "service", "name": "Acme Voice", "service": "acme-voice",
         "licence": "Acme's terms", "estimate": lambda req: (0, ""), "make": _voice}

MAKE_PROVIDERS = ([VOICE] if os.environ.get("MAKER_VOICE") else []) + ([MUSIC] if os.environ.get("MAKER_MUSIC") == "1" else []) + ([BAD] if os.environ.get("MAKER_BAD") == "1" else [])
