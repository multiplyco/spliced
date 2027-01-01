---
title: Voice, sound and footage
description: The voice-over line by line, the score arranged to the cuts, UI sounds on the cues, and free footage with its licence.
section: make
order: 3
---

Voice and music come from your own services, and Spliced does the bookkeeping: which line changed, which take is chosen, where each sound lands. To make one file (a voice-over line, a music take, a sound effect, a picture) from whichever provider you have, use [`spliced make`](make.md).

## Voice-over

The script is the storyboard: each beat's spoken line. A line whose script differs from what was recorded is "changed", and only those are recorded again. Every take is levelled to the same loudness and kept, and you choose which one plays in the [Sound](sound.md) tab.

```bash
spliced voice status launch       # every line: script against recorded, takes, fits its beat?
spliced voice record launch       # record the changed lines
spliced voice fit launch          # time the film to the chosen reads
```

A film needs no voice at all: without one, its words are the ones on screen. When it has one, there are three ways to get the reads, whichever you have.

### An ElevenLabs key

`record` reads through ElevenLabs with a key in the project's `.env`. Add one in Settings, or with `spliced keys set elevenlabs`.

### A voice service your AI is connected to

ElevenLabs or any other: your AI makes the reads with its own connector, and Spliced files them. No key is needed in the project.

```bash
spliced voice record launch --agent           # each changed line as a ready prompt, and the command that files it
spliced voice file launch <line> <files>      # take its reads in as takes
```

For a service other than ElevenLabs, name it in `spliced.json`: `"voice": {"provider": "<its name>", "name": "<the voice>"}`.

### Your own recording

One audio file a line, filed the same way:

```bash
spliced voice file launch <line> <file> --plain --source recording
```

## Music and UI sounds

```bash
spliced soundkit takes launch       # every music take: length, tempo, brightness; splits its stems
spliced soundkit score launch       # arranges each take to the picture
spliced soundkit sfx launch         # places the film's UI sounds on its cues
spliced soundkit loudness <file>    # a render's loudness; aim for about -16 LUFS
```

A music take is an audio file from anywhere: `spliced make music` (with an ElevenLabs key, or a music generator your AI is connected to, filed with what made it), a track you have the rights to, or none. See [Generated media](make.md). The UI sounds come with the film kit and need no service. The kit's `docs/SOUND.md` has the whole recipe, and says how each kind of take is filed.

A Remotion film's `sound_events.py` says which UI sound plays when, and `spliced soundkit sfx <film>` makes them. On a Mac the script runs locked in: it can read this project and the packages Spliced gives it, it writes only in a temporary folder of its own, and it can't go online or start other programs. If it needs a file from somewhere else, put that file in the project. If the lock can't be put on, the command stops, says why, and changes nothing. A command that is itself started inside a sandbox, such as an AI's, can't put on a second lock: the script then runs inside the sandbox the command was started from, and the command says so. A command that one of Spliced's tools or the app started inside a sandbox stops instead. On Linux, and when Spliced is hosted, the script runs without a lock.

## A film's sound, taken apart

```bash
spliced sound analyze launch      # voice, music and effects on separate lanes, on the music's beat grid
spliced sound show launch         # the sound map as text, with open sound notes
spliced sound analyze --video <file> --separate    # any video or audio file, such as a reference
```

When the music has a steady beat, `sound show` also lists each cut between scenes against the beat grid, so your AI
can see a scene that starts late:

```
cut into scene 4 at 0:16.00: 140 ms after the beat (bar 9, beat 1)  OFF THE BEAT
```

A cut within 35 ms of a beat is on the beat; one more than 80 ms off is flagged.

## Free footage and photos

Not everything has to be generated. `spliced stock` searches free libraries and records where each file came from.

| Source | What it has | Key |
| --- | --- | --- |
| `pexels` | Photos and videos | A free key |
| `pixabay` | Photos and videos | A free key |
| `unsplash` | Photos | A free key |
| `nasa` | Photos and videos | None |
| `openverse` | Photos | None |

```bash
spliced stock sources
spliced stock search "studio photoshoot" --kind video
spliced stock get pexels:video:12345 --film launch
```

`get` downloads the file into the film and records its source, author, licence and page, so Assets shows where it came from.

> Depicted people, brands and logos can carry rights of their own. Check before a person or a trademark is the subject of a shot.
