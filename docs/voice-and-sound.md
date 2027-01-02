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
spliced voice fit launch          # put the chosen reads in the film
```

`voice fit` puts each read at the start of its beat, leans the music back under the words, and says when each line is spoken, which ones run past their beat, and what else is left to do, such as music that is still too loud under the words. Run it again when a beat or a read has changed. A line you moved yourself in the film's `sound.json` stays where you put it. A project with its own `remotion/scripts/score_sketch.py` is timed by that script instead.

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

A read, your AI's or your own, is a sound file, such as MP3, WAV, M4A (a phone's voice memo), OGG, FLAC or AIFF, under 300 MB and 30 minutes. From a video file, its sound is taken. Spliced keeps the sound alone, in mono at 44.1 kHz, without tags or pictures. Anything else is refused, and nothing is filed.

## Music and UI sounds

```bash
spliced soundkit takes launch       # every music take: length, tempo, brightness; splits its stems
spliced soundkit score launch       # arranges each take to the picture
spliced soundkit sfx launch         # places the film's UI sounds on its cues
spliced soundkit loudness <file>    # a render's loudness; aim for about -16 LUFS
```

A music take is an audio file from anywhere: `spliced make music` (with an ElevenLabs key, or a music generator your AI is connected to, filed with what made it), a track you have the rights to, or none. See [Generated media](make.md). The UI sounds come with the film kit and need no service. The kit's `docs/SOUND.md` has the whole recipe, and says how each kind of take is filed.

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
