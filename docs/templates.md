---
title: Film templates
description: Turn an approved film into how a kind of film is made, so anyone on the team can ask for the next one.
section: make
order: 4
---

Some films are made again and again: a feature video for every release, a customer story a month. Once one of them is approved, make it a template. Then anyone on the team can say "Create a new feature video for search" and their AI makes it the way that film was made: the same arc, frames, design, pacing and sound, with its own content.

A template points at the films it comes from. It never copies them, so it is always as good as those films are today.

## Make one

```bash
spliced template add launch-search --as "feature video" --note "One feature, step by step, no narration"
spliced template add launch-billing --as "feature video"     # a second film of the same kind
spliced template                                             # the project's templates
spliced template show "feature video"                        # what your AI reads before making one
spliced template remove "feature video" launch-billing       # take a film out (no film: forget the template)
```

The first film is the pilot: the one your AI reads first. `--first` makes another film the pilot.

A template's films are HyperFrames films (in `videos/`, or in one of the project's [folders](assets-and-folders.md)), each with its own notes: a `BRIEF.md` (what the film says, who it is for, how long it runs), a `STORYBOARD.md` (its frames, and the music cut to the bar), and a design spec such as `frame.md`.

## What your AI reads

`spliced template show` is a short brief:

- the films, the pilot first, and the files in each that hold how it is made: the brief, the storyboard, the design spec, the frames, the sound
- what every film's brief says the same way (the audience, the angle, the format) and what each film says for itself
- the shared files a new film starts with
- files outside the films that their notes name, such as the script that cuts the music, and the project's music folder
- where the product's own code is (spliced.json `app`), since a film's screens and words come from there
- the profile and the rules learned in it

## Start a film of a kind

```bash
spliced film new launch-export --template "feature video"
```

This makes the film's folder beside the pilot's, with:

- a `BRIEF.md` in the pilot's shape: the same headings and keys, the values every film of the kind shares, and `<fill in>` where each film says its own thing
- the shared files: the design spec and anything in `assets/shared/`, the HyperFrames project files, what `--shared` named, and, once the template has two films, every file that is the same in all of them, such as the logo, the fonts and the house sounds
- an `index.html` with the pilot's stage and no frames

It never copies a film's frames, words, screens or music. Your AI writes those for the new film, following the [make-film-hf skill](skills.md#make-film-hf). Build shows a film started this way with its template beside its profile, and the prompts it copies tell your AI to read the template first.

Name more shared files when you add a film, a file or a folder in the pilot:

```bash
spliced template add launch-search --as "feature video" --shared assets/ui assets/kit.css
```

## Where it is kept

In `library/templates.json`, beside your boards. It is the project's, like everything in `library/`.
