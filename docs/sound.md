---
title: Sound
description: A film's sound on its screen. The music against the cuts, other music and your own sounds to try, and each track on its own.
section: app
order: 5
---

A film's sound is on its screen in [Studio](build.md): the tracks under the picture, **Music** on the left, and **Controls**.

## On the tracks

**Music** is drawn as the film's waveform, with a mark at every cut, amber where a cut misses the beat. A film with voice has a **Voice** row under it. In a HyperFrames film the music is the `<audio>` named as such (`music`, `bed`, `score`, `soundtrack`), or else a long one that isn't a voice or an effect. A cut or a sound effect opens a menu: **Note on this cut**, **Put it on the beat**, **Copy the exact time**. A note on the sound is listed with the film's [notes](build.md#leave-a-note).

The first time Spliced looks at a film's sound it fetches the tool for it, so your computer has to be online. When the sound can't be analysed, the **Music** track says why, with **Try again** beside it.

## The Music foldout

The film's music with its tempo, which cuts miss the beat, and your project's other music to play under the film; **Use** leaves a note asking your AI to put it in.

Under it, **Your sound effects** lists the project's effects. Play one to hear it alone; **Use here** leaves a note at the playhead asking your AI to put the sound there.

## Add your own music and sound effects

Drop audio files (mp3, wav, m4a, aac or ogg) anywhere on a film's screen, or click **Add** at the top of the Music foldout. They go into the film's assets, and Music opens with them at the top, marked **New**. A long sound is filed as music and a short one (under 20 seconds) as an effect, unless its name says which (`theme`, `song`, `sfx`, `whoosh` and the like). Each one is kept in the film's `uploads/music/` or `uploads/sfx/` folder, which is how [Assets](assets-and-folders.md) and your AI tell them apart. Nothing changes in the film until you click **Use** or **Use here**.

On **Assets**, **Add files** and a drop add sounds to the project instead of a film, sorted the same way, in `assets/uploads/music/` and `assets/uploads/sfx/`. Every film's Music foldout lists them. Dropped anywhere else in the app, a sound isn't added: the app says to drop it on Assets or on an open film.

For anything else (another take of a voice line or the music, separating voice and music, listening to the film again), ask your AI in a note or a chat.

## Listen to one track

**Controls**, under **Listen**, has a mute and a level for **Music**, **Voice** and **Effects** when the film keeps them as separate tracks. <kbd>Alt</kbd>-click a speaker to hear only that one. It changes only what you hear.

## Takes and stems

- A **take** is one of several versions of a sound: a voice line read again, or another try at the music.
- A **stem** is one part of the sound on its own, such as the voice or the music.
- The **bed** is the music that runs under the film.

## Where the sound comes from

Making the sound is covered in [Voice, sound and footage](voice-and-sound.md): the voice-over line by line, the score arranged to the cuts, and the UI sounds placed on the film's cues.
