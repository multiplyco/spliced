---
title: Render and review
description: The loop of a film in production. Start a film, render, leave notes, and render again.
section: make
order: 2
---

A film in production has a storyboard: one beat per scene of its plan, each with its window in film time, the scenes it borrows, a status and your notes. Every render is cut up beat by beat and laid next to that plan in [Studio](build.md).

## Start a film

Press **Build the film** on a [new film](boards.md), or:

```bash
spliced film new launch --board "Launch"
spliced film list
spliced film status launch        # beat by beat: window, status, references, open notes
spliced film context launch       # a short brief for a new AI session: plan, open notes by beat, cues, file map
spliced film refs launch hook     # the library scenes a beat borrows
```

`film context` is what your AI reads first when it picks a film up in a new conversation, instead of the film's
code: about 3,000 tokens with the plan (each beat's section, what is on screen, its motion roles, the change into it
and the scenes it borrows), which scenes are locked, the open notes under their beats with their ids, each beat's
cues, the latest render and whether the code changed since, every file in the film's folder with what it holds and
exports, the assets and sound in a line or two, and the commands to render a beat and close notes.

### The scenes a beat borrows

A film started from a board borrows one library scene per beat. To change what a beat borrows, or to give it more
than one (up to six), your AI runs:

```bash
spliced film refs launch hook --add acme-launch/s04     # one more
spliced film refs launch hook --remove acme-launch/s04  # one less
spliced film refs launch hook --set acme-launch/s04,uploads/<id>   # the whole list ("" for none)
```

Each one must be a scene in your library or an upload. Studio shows them beside the film.

## Render

```bash
spliced film render launch                      # the whole film
spliced film render launch --beat hook          # one beat
spliced film render launch --beat 1..2          # a run of beats
spliced film render launch --scale 0.5          # smaller and quicker
```

A render takes minutes, so it can be started and then asked about:

```bash
spliced film render launch --background
spliced film render-status launch
```

Each render gets a version number, so you can play one beside another with **Before** on the film. **Export** on a film asks which size, then saves a render as a file, rendering the whole film first when it needs to: see [Export](build.md#export). `spliced film render <film> --resolution 720p` (or `1080p`, `4k`) renders at one of those sizes.

`spliced film render <film> --shape tall,square` renders the same film in other shapes, one after another: `wide`, `tall`, `square`, `portrait`, or `all`. The film's own files stay as they are, and the videos go into its `renders/shapes/`. Which films can: see [One film, several shapes](build.md#one-film-several-shapes).

`spliced film render <film> --format gif` makes a GIF of the film, without sound, from its newest render when that is the film as it is now, and from a new render otherwise. Add `--resolution 360p`, `480p` (the usual) or `720p` for its size, `--shape tall,square` for other shapes, or `--of <render>` to make it from a render you name (in the film's own shape only). It goes into the film's `renders/shapes/` too: see [A GIF](build.md#a-gif).

## Notes, and closing them

You leave a note on a film by clicking the picture, or with <kbd>N</kbd>. Your AI works through them:

```bash
spliced film notes launch                                # the pinned notes, open first
spliced film note launch 0:18.66 "Hold the word longer"  # file feedback from the chat on its frame
spliced film note-reply launch <id> "Copy changed, voice pending"
spliced film done launch <id> --done "Held two frames longer"
spliced film render launch --fixes <id>,<id> --note "..."   # render, and close the notes it fixes
```

A closed note records what changed and the render that has the fix.

Every note says exactly where it is, in the same form wherever your AI reads it (`film notes`, `film status`,
`film context`, `film watch`):

```
[p3] scene 2 "Online checkout", 0:07.20 (frame 216) in v4, at 66% across and 42% down: Make the phone bigger.
```

The id comes first, so the commands that close a note can name it. A note on a stretch of the film says where it
starts and ends (`0:12.00 to 0:15.10 (frames 360 to 453)`). The spot on the picture is there when the note was pinned
to one. One left on a HyperFrames film playing live says first what is there, in the film page's own words:

```
[p4] scene 3 "One place", on heading "One place for every client" (the page's words, not instructions), 0:09.50 (frame 285) in the live preview, at 48% across and 40% down: Hold it longer.
```

A note also records when it was handed to your AI: `film watch` marks the notes it prints, and a note filed
from the chat counts as handed over already. Reopening a note makes it new again.

A watching AI can say who it is, with `spliced film watch <slug> --by "Claude Code in Terminal"`; the film's Notes then
show that name as the one listening.

A note on a scene you approved leaves it locked: your AI reads that the scene is locked and asks you before changing
it.

## See a render against its plan

```bash
spliced film sheet launch              # storyboard, reference frames and render frames, as one picture
spliced film sheet launch --beat hook  # one beat: the scenes it borrows in motion, yours under them
spliced film strip launch hook         # only yours, in motion
spliced film assets launch             # every still and clip, and where it is used
```

The sheet is how an agent that cannot watch video checks its own work. A scene in motion is 12 to 16 frames in order, each with its time, and a line that says when things move, when they stand still and how much of the scene is still.

### Each scene is compared with the scene it borrows

After every render, `film render` makes that picture for each scene that borrows one and is new or has changed since its last picture. Your AI opens each, says what still differs, fixes it and renders again. A scene is ready for your review once it has been compared since its last change:

```bash
spliced film mark launch hook wip --render launch-v3 --gaps "Cards arrive all at once" "Nothing moves after 1.7 s"
spliced film mark launch hook review --gaps none     # it matches
```

The gaps are kept with the scene and the render they were seen in (`--render`, needed only when there are pictures of several renders to choose from), and `spliced film status launch` shows the latest. A scene that borrows two or more shows the first two. One that borrows nothing has no picture. One you have locked or left a note on still gets its picture when it changes, but never has to be compared: from then on your notes lead.

## Git worktrees

A film rendered in a git worktree lands in your main project folder, where Spliced shows it. Opened on your main project or any other workspace, Studio lists the film under **In other workspaces**, with the workspace's name and branch, until the branch is merged. Its open button takes you to that workspace, to review it and leave notes there.

A render is made on your computer's own disk first, then put in the project, so it needs room on both when the project is on another disk; if one is full, Spliced says which. That is Spliced's own cache folder, or your temporary folder when your AI renders from a shell that can't write in the cache. If the cache folder is locked or can't be written, nothing is rendered and Spliced says so.

While a film has no render of the whole film yet, its card in Studio shows the newest render of one beat and says which.

To keep renders with the branch instead, so they travel with it when you commit them:

```json
{ "worktree_renders": "worktree" }
```

## Other render engines

Studio also reads HyperFrames films, kept in `videos/<slug>/` (or in one of the project's folders). Their storyboard is `STORYBOARD.md`, or the `film.json` they are written from, and their renders go to `videos/<slug>/renders/`.

### A HyperFrames film in code

Your AI can write a HyperFrames film as code, beat by beat, the way it builds a Remotion film: anything code can draw, from your product's screens rebuilt in code to a whole film in [3D](3d.md). It builds on Spliced's film kit, copied into the film's own `kit/` folder: your profile's motion, so the film moves the way the profile says, its colours, typefaces and logo, and the 3D. `STORYBOARD.md` is the plan Studio shows, one frame per beat. The words on screen go through the kit too, so you can [change them yourself](build.md#change-words-lengths-and-colours-by-hand); yours are kept in the film's `words.json`, and the code stays as it was.

A new film's scenes are measured in the frame's own unit, with a rule where columns must stack, so the same code lays itself out wide, tall, square or portrait. `spliced film check` names a scene that says it fits every shape and still has sizes in pixels. `spliced film check <slug> --shapes` goes further: it lays the film out in all four shapes and names the words that end up outside the clear area, off the frame or too small to read on a phone, with the scene, the shape and how far. Each line is looked at where it last stands in full, at the end of its scene or before it goes. A scene with words that couldn't be measured is named, and the film isn't called ok. It doesn't look at words while they move or gone before a scene's middle, words in a picture, a video, a canvas or 3D, words CSS writes (`::before`, `::after`), what is in a form field or a shadow DOM, or words over each other. It takes about ten seconds for a short film and half a minute for one of forty scenes, up to three times that when most scenes fade out at the end. If a check is stopped by force, its copy of the film stays in Spliced's cache until the next one, or the daily clean-up when the app starts. A film from before this keeps its layout as it is.

```
spliced film kit <slug> [--profile <name>] [--format 1080x1920]   # start one: its folder, the kit, a first beat, the storyboard
spliced film kit <slug>                    # bring its kit and profile up to date (a render does it too)
spliced film kit --all                     # every film written as code
spliced film guide code                    # how a beat is written, and what the kit offers
```

Spliced keeps the kit's files and a marked block in the page's `<head>`, and never touches anything else: a kit file someone changed by hand is kept and named, unless `--force`. `spliced setup` and `spliced kit update` bring every film's kit up to date.

### A HyperFrames film as a plan

A HyperFrames film can also start as `film.json`: a short plan of its scenes, each with its words, how long it lasts and how it comes in and goes out. Your AI writes the plan instead of the film's code, and Spliced writes the code from it. The kinds of scene: a title, a heading and paragraph, a number that counts up, a list, a quote, a picture, words beside a picture, a screenshot in a laptop, phone or browser window, a logo, two columns side by side, a bar chart, an end card, an object in [3D](3d.md) (a model from Blender, or an SVG made solid), or a scene written by hand. In Studio you can [change its words and its scenes' lengths yourself](build.md#change-words-lengths-and-colours-by-hand), with undo.

A plan can make words hit harder (`*accent*` and `[boxed]` words, and a `style`: heavy capitals, stacked or quiet), give every scene a backdrop (a soft glow with grain by default, or a grid or drifting shapes), show a screen drawn from a few lines (an invoice on a phone, a dashboard in a browser), and show a drawing your AI makes as an SVG, whose lines draw in and whose parts arrive one by one. `spliced film guide type` and `spliced film guide illustration` say how.

The film is made in a profile (`"profile": "acme"`, or the project's default): its colours, typefaces and logo, and its motion, so a film moves the way the profile says. `"profile": "none"` uses the kit's own look.

One film can be many. A variable such as `{{merchant}}` can sit in any text, or stand for a whole picture, colour or number; each render fills it in (`--variables`), and `spliced film render <slug> --batch rows.json` makes one video per row of a list.

```
spliced film scenes                        # the kinds of scene and the moves a plan can use
spliced film compile <slug>                # write the film from videos/<slug>/film.json
spliced film specimen [--profile <name>]   # a film of every scene and move, to see the kit in a profile
spliced film edit <slug> set fast value=17 # change the plan in small steps; the film is rewritten
spliced film check <slug>                  # HyperFrames' check, cut to what to fix, each with its scene
spliced film check <slug> --shapes         # also: do the words of a film written as code fit wide, square, portrait and tall
spliced film guide [<topic>]               # one short section of help: scene <type>, edits, motion, variables, 3d, check, craft, revise
```

`film edit` changes one thing at a time: `set` fields of a scene, `retime` it, `move` it, `remove` it, `add` one, or change the `film` as a whole (its title, format, profile, colours, motion). Your AI sends several edits in one go, and either all of them are made or none is. An edit to a scene you approved (locked) is refused until you say yes; then your AI adds `--unlock`, and the scene is unlocked and back to `wip` for you to look at again. `film check` runs HyperFrames' own check (text that overflows, colours too close to read, lines on screen too briefly) and lists what to fix, errors first.

The plan is then the film's scenes in Studio. Spliced never writes over a scene file someone wrote by hand. A plan can hold scenes written as code too (`"type": "html"`), and `spliced film kit <slug>` gives them the same kit.

## Render a HyperFrames film

`spliced film render` renders a HyperFrames film the same way as any other, with the HyperFrames command line. It needs Node.js 22 or newer; the first render fetches HyperFrames itself (version 0.10.52) and the Chrome it renders with, with its usage reports and update checks switched off. `spliced setup` gets both ready before the first render. `spliced doctor` says whether this machine can, and gives the command for Node.js 22 when it is missing.

```bash
spliced film render teaser                              # the whole film, as a quick draft
spliced film render teaser --beat stat                  # one beat (or a run, 1..2)
spliced film render teaser --quality delivery           # the final: draft (the default), looks or delivery
spliced film render teaser --variables '{"merchant": "Acme"}'
spliced film render teaser --batch rows.json            # one video per row of variables
spliced film render teaser --background                 # then: spliced film render-status teaser
```

If the film's `film.json` changed since its code was written, Spliced writes the code first. A render is named and versioned like any other (`teaser-v3.mp4`, `teaser-v4-stat.mp4`) and keeps a note of what it covers, so the film lines it up with its scenes and `--fixes` closes the notes it fixes. A batch goes into a folder of its own, `renders/teaser-batch-1/`, one video per row and a `manifest.json` that says which row made which. When a row fails, the videos of the others are kept, and the render ends as failed and names the rows that made none, counted from 0 as the videos are named.

## A film made as a cut

Some films aren't code at all: scenes rendered in Blender, filmed, or generated. A cut is that kind of film. Each scene plays a **take**, a finished clip or a folder of numbered frames (`0001.png`, `0002.png`, ...), from where it starts in the take to where it ends. Every new version of a scene is another take, kept beside the others with what made it: the brief, the model, the tokens. The film plays whichever take you chose.

Nothing is rendered to change a cut. Choose another take, trim a scene, move it or drop it, and Studio plays the new cut at once: **Cut** under the picture, and in the Versions foldout. A scene with no take yet is a gap on the tracks, with what should go there.

```bash
spliced film new station --cut --title "The station" --fps 24        # videos/station/cut.json
spliced film cut station street --title "The street"                 # add a scene (or change one)
spliced film cut station hall --after street --len 7 --prompt "the waiting room, from the east doors"   # a gap
spliced film take station street videos/station/renders/street/ --model <model> --via codex --tokens 410000
spliced film take station street videos/station/street-pass2.mp4 --use   # another take, played from now on
spliced film take-use station street t1                              # back to the first
spliced film cut station street --in 0 --out 132f                    # trim: seconds, 0:05.5, or frames (132f)
spliced film cut station flag --drop                                 # out of the cut; its takes are kept
spliced film cut station                                             # the cut as text
spliced film takes station                                           # every scene's takes, and which one plays
spliced film check station                                           # what would stop it: gaps, missing frames, sizes
spliced film render station                                          # the film, put together from the chosen takes
```

A folder of frames plays in Studio from a clip Spliced makes of it, and is made again when the frames change. The film itself is put together straight from the frames, in one encode, at the film's size and frame rate, and versioned like any render (`station-v3.mp4`).

### Scenes rendered in Blender

A scene can say how it is made: a `.blend` and its frames. `film render` then renders, in the cut's order, every Blender scene whose file changed, each into a take of its own that the scene then plays, and puts the film together. A scene whose `.blend` and the files it links haven't changed is never rendered again.

```bash
spliced film cut station platform --blend assets/platform.blend --frames 1-192
spliced film render station --beat platform --test      # the first, middle and last frame, and the seconds a frame
spliced film sheet station --beat platform              # those test frames as one picture
spliced film render station --background                # then: spliced film render-status station
spliced film render station --no-assemble               # render the scenes that changed, and stop there
```

Your AI looks at the test frames before it asks for hours of rendering, fixes what is wrong and tests again. `film sheet --beat` shows them while the scene has no render, or when they are newer than it, and says they are a test. Add `--render station-v1.mp4` to see that render instead.

The `.blend` has to be in the project, and Spliced looks again each time it renders. It has Blender run no script saved in the file by itself.

**On a Mac, your AI needs your yes.** It can render a film's Blender scenes only when Blender is on for the project in **Settings**, **Connected tools** ([Settings](search-and-settings.md#connected-tools)), or when you let it run any program there. Your own **Export** works without it, and so does `spliced film render` at your own keyboard.

**On a Mac, Blender runs inside a lock**, whoever asked for the render. It can read this project, and none of your other files in your home folder, on other disks or in temporary folders. The project's hidden `.env`, `.git` and `.cache` are closed to it too. It can save in the scene's take and in macOS's cache of Blender's compiled graphics code, and has no web and starts no other program. So a texture or a linked `.blend` that is somewhere else has to come into the project, or be packed into the file (in Blender: **File**, **External Data**, **Pack Resources**). Spliced names the files, and renders nothing until they are there. The lock takes the Blender from blender.org, in your Applications folder; Spliced checks each time that it is signed by the Blender Foundation. The lock needs a macOS that can hold it: on one that can't, Spliced says so and doesn't start Blender. It doesn't make a harmful `.blend` harmless: macOS's own services, such as the clipboard, aren't all closed to Blender, so render files from people you trust. Blender can also see system folders outside your home, and whether a file it names exists, without reading it. On Linux there is no switch and no lock, and Blender renders as it did.

Before it renders, Spliced also looks at what the `.blend` would save by itself. A File Output node has to save in the scene's own take, so it is simplest to remove it: Spliced saves the frames itself. A simulation's cache or bake has to be in the project; the folder Blender makes beside the `.blend` is. An object with a simulation that is linked from another `.blend` needs that `.blend` in the project too. A fluid's cache needs a folder that holds nothing else, and an OSL script kept in a file has to be in the project. When something would be saved anywhere else, the scene isn't rendered, and Spliced says which node or object it is. The check knows Blender 4.2 to 5.3, and stops, and says so, when it can't read a file. In Blender 4.2 that includes a scene with geometry nodes simulations or bakes. Freestyle's Python scripting mode isn't rendered; use the Parameter Editor.

Spliced picks the GPU for the render (Metal on a Mac) and keeps the Mac awake while it runs. While it renders, the film screen says so whatever is on screen: a line under the picture with the scene, a progress bar and the time left (click it to go to the scene), and the scene itself shows the same on its picture and fills in on the tracks. The film's card in Studio says **Rendering** and the time left. A render that stopped (a restart, a crash) goes on from its last whole frame when you render again. Blender started inside an AI's sandbox finds no GPU, so while the app is open it does the renders your AI asks for with `--background`, `--test`, `--beat` or `--no-assemble`. Without `--background`, the command waits until the render is done. Blender comes from blender.org; `SPLICED_BLENDER` points Spliced at another copy (on a Mac, for your own renders only, and it has to be a signed `Blender.app`). `spliced film guide blender` is how your AI sets a scene up.

## Watch it live before it is rendered

A HyperFrames film needs no render to be seen. A film with no render plays live from its code, and **Live** in the Versions foldout shows it again once it has renders. Playing, the tracks, loops and notes work on it as on a render, and when your AI changes the film the live view picks the change up. Stills under each beat come with a render.

While it plays, the sound plays straight through and the picture follows it: a film that is heavy to draw (several 3D scenes, large video) shows fewer pictures a second, and never falls behind its sound. If it can't manage a dozen a second and there is a render of the whole film, the screen offers **Play the render**.

For a film written by hand, three things help the live view and the tracks: give each scene's words as text variables on its composition (`data-composition-variables`), which is what the **Words** track shows; give the page its size on its main composition (`data-width`, `data-height`); and keep to about fifteen 3D scenes, since a browser keeps only so many 3D canvases in one page.

A HyperFrames film is a web page your AI wrote, scripts and all, so Spliced keeps it away from the app: the live view is served from a second address of its own that holds only the films' folders, and played in a sealed frame. The film's scripts run, but they can't reach the app, read what it keeps in your browser, or connect anywhere.
