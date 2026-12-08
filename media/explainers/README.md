# Explainer videos

The sources of the app's videos, so they can be made again when the app changes:

| What | Where it ships | Made by |
| --- | --- | --- |
| The Welcome film | `spliced/web/intro.mp4` and `intro.jpg` (its first frame) | `welcome.py`, from `welcome.json` |
| The "?" loops, one per view | `spliced/web/explainers/<key>.mp4`, the keys of `VIEWS` in `spliced/web/explain.js` | `clips.py`, from `clips.json` |
| The docs' clips | `docs/videos/<name>.mp4` | `clips.py`, from `clips.json` |

A loop serves both the app and the docs: the site takes `spliced/web/explainers/` and `docs/videos/` together, so no
clip is stored twice. Only `spliced/web/explainers/` goes into the npm package; the docs' own clips stay in the repo.

Everything is the real app, recorded, on a made-up project. No frame of a real film and no real company: the project's
library is "Plan it together", the made-up Acme film the README's pictures use (drawn in code by
`starter/films/splice-explainer/src/demo_frames.py`), and its own film is Acme's spring launch, whose scenes are in
`project/spring-launch/compositions/`.

## Make them again

You need uv, ffmpeg and Node (HyperFrames runs through npx, pinned by `spliced/hfcli.py`).

```sh
uv run media/explainers/record.py            # record every take: footage/<take>.mp4 and .json
uv run media/explainers/clips.py             # compose and encode every clip in clips.json
uv run media/explainers/welcome.py           # compose and encode the Welcome film
```

One step at a time is fine: `record.py notes export` records only those takes, `clips.py notes` makes only that clip,
and `--preview` on either composer opens the HyperFrames preview instead of rendering. `record.py --list` names the
takes. The made-up project is built once into `footage/cache/acme`; `record.py --rebuild` builds it again (after a
change to `project.py`, or to how a project is laid out).

Nothing here is kept in git but the scripts and plans: `footage/`, `build/` and the HyperFrames project written into
`welcome/` (all but its `SPEC.md`) are made again from them.

## How it works

1. **`project.py`** builds the Acme project: the library (from `scripts/readme_shots.py`), favourites, collections,
   boards, two profiles and one HyperFrames film, already rendered once.
2. **`record.py`** runs one take per thing to show. Each take gets a fresh copy of the project and its own server, and
   drives the app with the mouse and keyboard in Playwright's own Chromium, headless, at 1440 by 810 (twice that in
   pixels, so a punch-in stays sharp). The browser's screencast is the footage. The take also writes what happened when:
   the pointer, the clicks and keys, and its marks (`focus`, the part of the screen to frame; `say`, a caption).
3. **`clips.py`** writes a HyperFrames project per clip in `build/<clip>/`: the footage, cut where `clips.json` says, a
   camera that eases to each `focus`, a cursor that follows the real pointer, a ring on each click, and the captions.
   It renders, then encodes 1280 by 720, H.264, silent, about 40 to 60 KB a second.
4. **`welcome.py`** does the same for the Welcome film from `welcome.json`: nine scenes, each a take and the spans of it
   kept, with a line of words above the app's window. The music is the example film's score, cut on its bar lines so
   its last hit lands on the end card. Its sounds are the kit's own UI sounds, one per real click and typing run.
   `welcome/SPEC.md` says why it looks as it does.

## When the app changes

- **A view looks different:** record its take again, then make the clips and the film that use it (`clips.json` and
  `welcome.json` name the take of each).
- **A control moved or was renamed:** the take finds controls by their text or selector, so it fails on the step that
  changed. Fix that step in `record.py` and record again.
- **A take got longer or shorter:** check the cuts in `clips.json` and the spans in `welcome.json`. The Welcome film's
  scenes must still add up to its length (the music's hit lands on the end card), so take time from one scene and give
  it to another.
- **A new view gets a "?" loop:** add a take, then an entry in `clips.json` whose `out` is
  `spliced/web/explainers/<key>.mp4` with the view's key in `VIEWS`. The server finds it by its name.

## Nothing reaches the Mac

A take never touches the machine it runs on. The browser is Playwright's own, headless, so no window opens. The page's
clipboard is a stand-in. The server runs with `SPLICED_PICKER=false` (no folder dialog), its own config folder, and no
update check or analytics. Downloads stay in the browser's temporary folder. The free stock libraries are stubbed out,
since their pictures are other people's. The take that adds a folder of films gets its own home folder, so the path it
types is the take's.
