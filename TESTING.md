# TESTING: how to try the calm-app rebuild (SPL-94)

Everything runs from this branch's checkout. Nothing here touches a real project unless you point it at one.

## 1. Get the branch

```sh
gh pr checkout <the pull request's number>
```

## 2. Open it on the test project (films, references and notes)

The test fixture has two reference films, a Remotion film (`demo`, rendered, three scenes that borrow from the
Library, one locked) and a board. Copy it so nothing you do changes the repo:

```sh
rm -rf /tmp/spliced-try && cp -R tests/fixture /tmp/spliced-try
cd /tmp/spliced-try
SPLICED_NO_UPDATE_CHECK=1 PYTHONPATH="$OLDPWD" python3 -m spliced.cli open --port 8811
```

The app opens at http://localhost:8811/app/. To start clean again, run the two commands above again.

## 3. Or on one of your own projects

```sh
cd <your project>
PYTHONPATH=<this checkout> python3 -m spliced.cli open --port 8812
```

(`<this checkout>` is the folder this file is in.) Your project's data is read and written as usual: notes you
leave are saved on the film, and a lock is the status `approved`.

## What to look at

Each line is one thing to try, in the order the app shows it. Anything I left as it was because I wasn't sure is in
`QUESTIONS.md`; everything that moved or went is in `REBUILD.md`.

- **Sidebar.** Your films, Library (its views folded under it), Assets, Profiles. No counts. Boards are gone from
  it (⌘K, Go to Boards). At the foot: What's new, Share feedback, and the project's name with a menu: Settings,
  Appearance (Dark, Light, System), Keyboard shortcuts, Welcome.
- **Tabs.** Taller, each film's tab with its picture. In the Mac app they sit beside the window's buttons (not yet
  tried on screen: QUESTIONS 27).
- **Your films.** Search, Filter and **New film** in the heading (New film copies a prompt for your AI). 16:9
  picture cards with the length on the picture, one line of facts (Building, N new since you looked, N notes open,
  a lock count, timing changed since the render) and a ⋯ menu.
- **Your films → Demo film.** The sidebar folds away. The film large, the scene it borrows beside it at about half
  its height, in step; the transport right under the film; the tracks as one block across the foot (Scenes, Words,
  Music with its waveform). **Export ⌘E** and the right column's button (⌘J) at the end of the title row. Play (Space),
  ← → for scenes, ⇧← ⇧→ for frames, ↑ ↓ for speed, L to loop a scene, H to hide the reference, B for Before.
- **Notes.** Click the picture: a note at that spot. Enter saves it to the film at once; its number sits on the
  picture at that moment and a dot above the scene. Drag across the ruler for a note on a stretch. The Notes tab
  on the right has **Copy notes prompt**; the Notes foldout on the left has Open and Done, Reply and Reopen.
  Check it reached the film (in `/tmp/spliced-try`):
  `PYTHONPATH=<this checkout> python3 -m spliced.cli film context demo` prints each note with its scene, frame,
  version and spot, who answered it last, and REOPENED with what was tried.
- **A scene's menu** (right-click a scene on the track, or its ⋯): Lock, Borrow a scene (the Library picker), See
  its versions, Loop, Copy the exact time.
- **Rail foldouts.** Words (edit the words on screen), Assets (drag one onto the picture), Music (tempo, which cuts
  miss the beat, your other music), Profile (colours, type, rules: add one with Enter), Notes, Versions (Film and
  Scene).
- **Controls** (the left list, below Versions): speed, loop, steps, the exact time and Copy, the reference in step or at its own
  pace, what you hear, the keys and Change keys.
- **T** copies `demo / scene 2 "Demo" @ 0:02.50 (f60, 0.50s into the scene) in v1`.
- **Library.** Search the library, Filter (Show, Media, Steal-worthy, every tag as chips), Sort (orders, Grid or
  List, card size), Add reference. A card's two quick buttons and its ⋯ menu.
- **Library → Films → Demo one.** The film at the left (click to play), its scenes as a bar to scrub, what it is
  at the right. Make one like this (Rebuild it in a profile, or As it is), Make a profile from
  this film, Copy prompt. A Library card's hover has Copy prompt.
- **Assets.** All, Stills, Clips, Sound; From; groups by where things come from; Add files.
- **Profiles.** New profile's menu; a profile's page with its look beside its rules; Forget a rule, add one.
- **Settings** (the person menu, or ⌘,): a nav of sections at the left, one beside it; rows as cards, switches
  for On and Off. The section is in the address (`#/settings?sec=keys`).
- **Light mode** (the person menu, Appearance, Light): the same screens.
- **Classic Build** is still there for anything missing: the film's ⋯ menu, **Open in classic Build**. Tell me
  what you went there for.

## The checks

```sh
python3 -m unittest discover tests     # engine and server
uv run tests/smoke.py                  # the app in a real browser
```
