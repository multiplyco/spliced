---
title: Generated media
description: One way to get a voice-over, music, a sound effect, a picture, a video clip or a 3D model, from whichever provider you have, filed in the film with what made it.
section: make
order: 5
---

`spliced make` is the one way to ask for generated media. You say what you want and which film it is for; Spliced uses the first provider this project can use, puts the file in the film's folder, and writes down what made it.

```bash
spliced make                                        # what each kind can use here, and why not
spliced make music "a calm piano bed" --seconds 30 --film launch --dry-run
spliced make music "a calm piano bed" --seconds 30 --film launch
```

The kinds are `voice`, `music`, `effect` (a sound effect), `image`, `video` and `3d`.

No service is required. With no key and no connector, `spliced make` makes nothing, says what the choices are, and still files a file you bring.

## Where it comes from

Each kind has its providers in an order of preference:

1. **A service Spliced calls**, with a key in the project's `.env` (Settings, Service keys, or `spliced keys set`). That key is sent to the service's own address and nowhere else.
2. **Your AI's own connector.** Your AI makes it with a service it is connected to, then files it here with what made it.
3. **A tool on this machine**, such as HyperFrames' own speech, or Blender for 3D.
4. **A file you bring.**

| Kind | Services Spliced calls | On this machine |
| --- | --- | --- |
| `voice` | ElevenLabs (`ELEVENLABS_API_KEY`); speech through Vercel AI Gateway (`AI_GATEWAY_API_KEY`) | HyperFrames' speech (Kokoro): needs Node.js 22 and Python with `kokoro-onnx` and `soundfile`, and fetches its model once |
| `music` | ElevenLabs Music (`ELEVENLABS_API_KEY`) | |
| `effect` | ElevenLabs sound effects (`ELEVENLABS_API_KEY`) | |
| `image` | Pictures through Vercel AI Gateway (`AI_GATEWAY_API_KEY`) | |
| `video` | None yet | |
| `3d` | None | Blender: Spliced says how to build and export the model, then checks it as it is filed |

Your AI's connector and a file you bring work for every kind. `spliced make list <kind>` shows the order here and why a provider isn't ready. Without `--provider`, the first service that is ready is used. Stock footage is never used in place of something generated: that is `spliced stock`, and only when you ask for it.

Vercel AI Gateway has a second address, for an account whose requests must stay in the EU. Such an account is refused at the usual address, and Spliced then says to pick the other one in `spliced.json`:

```json
"make": {"hosts": {"ai-gateway": "eu"}}
```

A project can only pick among a provider's own addresses, by name, so its key still goes to that provider and nowhere else.

## File one your AI made, or your own

```bash
spliced make image --file ~/Downloads/kite.png --from "Acme Images" --model acme-2 \
  --prompt "a red kite over a beach" --seed 42 --cost 0.04 --film launch
spliced make voice --file ~/Desktop/line-3.wav --film launch      # your own recording
```

`--from` names the service your AI's connector used; leave it out for a file of your own. Spliced checks that the file is what it says (a picture, a sound, a clip, a `.glb`) by what it holds, not its name, and a 3D model is read as it is filed, with what to fix before a film shows it.

## What made it

The file lands in the film's folder, under `made/<kind>/` (with no `--film`, in the project's `assets/made/`). Music for a Remotion film goes to `audio/takes/`, where `spliced soundkit` reads music takes: give it the take's id with `--name`. Nothing is ever replaced: a new file gets a name of its own. Its record goes into the film's `assets.json`, the same list `spliced film assets` and the Assets view read, so there is one place that says what made each file:

```json
"films/launch/audio/takes/a-calm-piano-bed.mp3": {
  "source": "elevenlabs",
  "label": "a calm piano bed",
  "model": "music_v1",
  "prompt": "a calm piano bed",
  "license": "ElevenLabs' terms: commercial use on a paid plan, not on the free plan",
  "license_url": "https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform",
  "made": {"kind": "music", "provider": "elevenlabs-music", "tier": "service", "via": "Spliced called ElevenLabs Music",
           "seed": null, "estimate_usd": 0.075, "cost_basis": "30 s at $0.15 a minute, list price",
           "amount": {"seconds": 30.0}, "at": "2026-12-17T14:02:11+01:00", "by": "person"}
}
```

`spliced film assets launch` then shows it as `generated ... made by elevenlabs music_v1, $0.075`. Keys are never written into a record.

## What it costs

A call that costs money shows its estimate before it is made, from the provider's list price. `--dry-run` shows only that: the provider, the model, the estimate and whether it would be refused.

- **One call** above the project's ceiling is refused until you say go ahead (`--go-ahead`). The ceiling is $0.50. That covers a voice-over of about 6,000 characters, three minutes of music, the longest sound effect and any listed picture, and stops anything bigger, such as a long piece of music, until you have seen its price.
- **A call whose price Spliced doesn't know** (a model it has no price for) is refused until you say go ahead. Once made, it counts towards the day as one call at the ceiling ($0.50, and never less), so calls nobody can price stop at the day's limit too.
- **A day** stops at $5 of estimates, across every kind, whatever `--go-ahead` says. Only you raise it.

Both are set in `spliced.json`:

```json
"make": {"ceiling": 0.5, "daily": 5}
```

Each paid call a service took is counted in the project's `.cache/make/spend.jsonl`, also when what it sent back couldn't be filed: the service has likely charged for it. A call the service refused, or that got no answer, isn't counted. The estimate is what Spliced worked out beforehand; what your account is charged is the provider's own figure, and a plan's credits may differ.

A [plug-in](plugins.md) that makes media with its own service, and counts and limits its use there, can turn prices off (`allows("prices")`). Then no cost is said or recorded, and none of these limits apply. With no such plug-in, all of this stays as it is.

## For your AI

Over [MCP](mcp.md) the same command is three tools: `make_list`, `make` and `make_file`. Your AI is told to try `dry_run` first, to ask you before a call above the ceiling, and to set `go_ahead` only with your yes.
