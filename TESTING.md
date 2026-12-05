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

- **Sidebar.** Your films, Library (its views folded under it), Assets, Profiles. No counts. Boards are gone from
  it (⌘K, Go to Boards). At the foot: What's new, Share feedback, and the project's name with a menu: Settings,
  Appearance (Dark, Light, System), Keyboard shortcuts, Welcome.
- **Your films → Demo film.** The film large in the middle, the scene it borrows beside it, in step. Play (Space),
  ← → for scenes, ⇧← ⇧→ for frames, ↑ ↓ for speed, L to loop a scene, H to hide the reference, B for Before.
- **Notes.** Click the picture: a note at that spot. Enter saves it to the film at once; its number sits on the
  picture at that moment and a dot above the scene. The Notes tab on the right has **Copy notes prompt**; the
  Notes foldout on the left has Open and Done. Check it reached the film (in `/tmp/spliced-try`):
  `PYTHONPATH=<this checkout> python3 -m spliced.cli film notes demo` prints it with its scene, frame, version and spot.
- **A scene's menu** (right-click a scene on the track, or its ⋯): Lock, Borrow a scene (the Library picker), See
  its versions, Loop.
- **Rail foldouts.** Words (edit the words on screen), Assets, Music (tempo, which cuts miss the beat), Profile,
  Versions (Film and Scene).
- **Controls** (right column): speed, loop, steps, the reference in step or at its own pace, what you hear, the
  keys and Change keys.
- **Classic Build** is still there for anything missing: the film's ⋯ menu, **Open in classic Build**. Tell me
  what you went there for.

## The checks

```sh
python3 -m unittest discover tests     # engine and server
uv run tests/smoke.py                  # the app in a real browser
```
