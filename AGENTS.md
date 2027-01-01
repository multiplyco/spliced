# AGENTS.md: working on Spliced

Spliced is a tool that works on a project. Keep the two apart in everything you write.

- **The tool** is this repo: the package in `spliced/` (the command line, the server, the pipelines, the web app
  in `spliced/web/`, the skills in `spliced/skills/`), the tests, and nothing that belongs to one company or person.
- **A project** is a folder with a `spliced.json`: someone's library, boards and films. The tool never assumes
  one exists beside it, and never keeps a user's data in its own folders.

| Path | What |
| --- | --- |
| `spliced/cli.py` | The `spliced` command: lists and dispatches to the tools; `setup` (everything in one go), `init`, `agents install` |
| `spliced/updates.py` | Whether a newer Spliced is out (`spliced update`, `/api/update`, the doctor's first lines), and how this copy is updated |
| `spliced/analytics.py`, `web/analytics.js` | Usage analytics: off until the person chooses (the app asks once; Settings; `spliced analytics on`/`off`), names of views and commands only, queued beside the person's settings and sent to PostHog by the running server. A plug-in's `ANALYTICS` words the ask and adds its edition; with `"default": "on"` sharing is on until the person says no, and the app tells them once (`status.tell`) instead of asking. A no already given stays no. Also whether the daily update check may be counted (`count_on`) |
| `spliced/doctor.py` | What this machine and project can do, and the next step. Also `/api/doctor`, which the app's Setup view (`web/setup.js`) shows |
| `spliced/sessions.py` | What a Claude Code session in a project loads (`agents context`, names and counts from `~/.claude.json`, never a value) and lean film sessions (`agents install --lean`, written to `.claude/settings.local.json`, undone with `--lean off`) |
| `spliced/limits.py` | What the person's AI may do when Spliced or a plug-in starts it (`fence`, `web`): the person's own choice per project folder, in `~/.config/spliced/limits.json`, changed only by their click (Settings, AI models, `/api/limits`), and turned off only after their yes (`askperson.py`). They are kept in the account's own `~/.config/spliced`, whatever `HOME` or `XDG_CONFIG_HOME` say (`folder`). So every command a test starts is given a stand-in account (`support.py`), and the real one is closed to the tests (`tests/run_on_top/`; a run that reaches for it fails). `lifted()` is what every session asks, `asked()` what the project's file asks for in vain; a plug-in names the switches it follows (`LIMITS`) |
| `spliced/connected.py`, `web/connected.js` | Settings, Connected tools: the apps on this Mac the person's AI may use, one switch a tool, off until the person's own click. Kept in the same file as the limits (`limits.choose_tool`, `limits.tools`), with the same checks. `on()` is what a tool's use must ask (`blenderlock.may` does); it is also yes where the person let their AI run any program (`limits.lifted("fence")`), and the row then says so and rests, the choice kept. A tool's mark is its owner's own file, unaltered, in `web/brand/tools/` (NOTICE says where from) |
| `spliced/soundevents.py`, `soundevents.sb` | A film's `sound_events.py` (`soundkit sfx`), run in a process of its own that hands back a list; `checked` looks at every value before a sound is made. On a Mac it runs inside macOS's own sandbox, and doesn't run without, but for a command whose caller is in a sandbox already, by macOS's own word (`maclock.inside`): there it runs in place, said as that and never as locked. One that a tool or the app started (`SPLICED_STARTED_BY`) stops instead, since its limits may be wider than the asker's. Elsewhere there is no lock. Its text is fixed, every path a parameter |
| `spliced/maclock.py` | What the locks on a Mac share (`blenderlock.py`, `soundevents.py`): a folder as the disk spells it, which paths a lock can hold, the command |
| `spliced/blenderlock.py`, `blender/render.sb` | How Blender is started on a Mac: inside macOS's own sandbox, one fixed text for everyone, every path a parameter (`places` refuses one it can't hold), and only the Blender Foundation's signed app. Whose render it is decides only whether the switch is asked (`may`): the person's word goes from the Export click to the render through a socket whose maker the system names (`person.passing`, `asked`), never a flag. No lock, no render. Off a Mac nothing here applies (`here`). Tests never find the real Blender: `tests/blender_locked/` is on their path |
| `spliced/askperson.py` | One question to the person in a window of the system's own (`osascript`, `zenity`), before a limit is turned off (`limits.ask`). The answer never travels in a request, and nothing but the person's press is a yes: no flag, setting or environment variable. One at a time (a file that is there while it is up, never a lock a reader could hold), a rest after a no, none after two until Spliced is closed (a restart in place keeps the count), and none where no window can be shown. No test may open a real one: `tests/asperson.py` puts a stand-in there, and a test in the same process patches `command` |
| `spliced/connect.py` | `spliced connect`: this project's MCP entry in a chat app's own settings (Claude desktop app, Cursor, Codex) |
| `spliced/mcp_server.py` | The tools offered to an agent over MCP. Each one is a `spliced` command run as its own process |
| `spliced/plugins.py` | What an installed package adds (entry points in the group `spliced.plugins`): commands, `/api/` routes, web files the page loads (`SP.slot`, `SP.view` with `home` and `top`, `SP.welcome`, `SP.toast`, `SP.allows`, `SP.filmBrief`, `SP.sidebarItem`, `KB.add` in `web/core.js` and `keys.js`), MCP tools, doctor rows, lines in AGENTS.md, a way to start a film, the environment commands run in, what may be used here (`allows`: stock, a generated voice, a person's own service keys, whether prices are said) and how a refusal is worded (`refused`), a hook after each render (`rendered`), whether a finished render may be used again (`may_reuse`), providers for `spliced make` and their order, a check before each one is used and word of what was made (`MAKE_PROVIDERS`, `make_order`, `before_make`, `made`), and its own list in What's new (`web/changelog.js`). `docs/plugins.md` is the developer's page |
| `spliced/projects.py` | The projects this person has opened (kept with their settings, `~/.config/spliced/`): `spliced projects`, and the app's Settings, Workspace (`/api/projects`; the app calls a project a workspace, and New workspace makes one by name in `~/Spliced`, `projects.place_for`) |
| `spliced/locate.py`, `paths.py` | Which folder is the project, and where everything in it is. The only place that knows |
| `spliced/bounds.py` | Whether a link, or a `layout` folder, may lead out of a project: yes, unless a plug-in says `LINKS_OUT = False`. Then the one rule for it: such a project isn't opened (`why_not`, asked by `paths.outside`, the command line and every request), what a tool opens, lists, makes, moves or hands to a program is looked at where it is used (`hold`, an audit hook), and `leading_out` lists everything that leads out |
| `spliced/projects.py` `closed`, `mcp_closed.py`, `mac/Sources/Spliced/Gate.swift` | Whether a folder may be opened as a project: any, unless a plug-in's `may_open` says no. Asked by the command line, `paths.hold`, the app's switcher and, in a Mac app whose Info.plist says `SplicedKeepsProjects`, every way in (`spliced projects check`). Such a copy (`projects.keeps`: the app tells the engine with `SPLICED_KEEPS_PROJECTS`, and the engine inside it reads the same key) refuses whenever it has no clear yes: no plug-in answers, no answer in time, or one that can't be read. `projects.library()` is the one place that knows where new projects go; the Mac app asks for it (`spliced projects place`), and runs the engine through `Work.swift`, never on its main thread |
| `spliced/readfile.py` | How a JSON or text file of the project is read (`paths.read_json`, `paths.read_text`): it never waits, has a limit, and anything wrong with the file is a ValueError |
| `spliced/writefile.py` | How a file of the project is written (`paths.writing`, `adding`, `copy`, `tree`; for a program that writes, `beside` or `room`, a new folder in the person's own cache (`rooms`), outside the project, then `settle`, which takes only a plain file made there): whole or not at all, through a new temporary file of its own, and never through a file that is a link out of the project (`LeadsOut`, said in a sentence); a folder the person links in is followed. What a killed run left (`leftover`) is in no list, and goes when the app starts (`sweep`, after a day). `tests/test_writefile.py` fails on a write that goes round it |
| `spliced/toolbox.py` | The server: `/app/` (the web app), `/project/<path>` (media only), `/api/` |
| `spliced/hosted.py` | Hosted mode (`SPLICED_HOSTED=1`): the settings, what is off, the verified identity of the request being answered. Section "Hosted mode and extension points" below |
| `spliced/bring.py`, `web/missing.js` | A video the app can't play, said for what it is (`/api/media`): not on this machine, and where it belongs, or here but unreadable. A plug-in that keeps the file elsewhere (`missing_media`, `bring_media`) brings it when it is opened, with its progress in the player |
| `spliced/handoff.py` | The server restarting in place (new code, or `spliced.json` changed): the requests it took are answered first, and its ports stay open across it, so none is cut or refused. And the server stopping for good (`leave`): what a person asked for is finished within two seconds, then the process ends without Python's own teardown, which aborts when a thread is in the middle of writing. Anything that must happen as the server ends is an `atexit` function or a thread that isn't a daemon |
| `spliced/toolbox_state.py`, `board.py` | Boards, reviews, moments: named operations on `library/state.json` |
| `spliced/hf.py`, `hfmotion.py`, `hfguide.py`, `hfcli.py`, `hf3d.js` | HyperFrames films from a plan: `film.json` compiled into one `index.html` (`film compile`, `edit`, `check`, `guide`, `specimen`), the motion profiles (the kit's `kit-profiles.json` and a profile's own `motion.json`) as GSAP eases, the help an agent reads one section at a time, and the HyperFrames CLI pinned and kept quiet. A `model` scene is 3D: `hf3d.js` inlined as a module, three.js pinned in an import map with every file's hash (`hf.THREE_FILES`), driven by `hf-seek` and the timeline. The skill is `skills/make-film-hf` |
| `spliced/film_plan.py` | A film directed from a plan (`spliced plan start\|write\|read\|look\|finish`; the MCP tools `film_start`, `film_write`, `film_plan`, `film_look`, `film_finish`): JSON in, JSON out, every call held to one list of ready-made scenes and fields (`problems_in`), and the saved plan held to it again. Media is named by its library id. `from` starts a film as a copy of another's plan and the files it names, and nothing else in its folder. The version is a digest of `film.json`, compared and written under `hf.one_writer`, so any writer moves it. `SPLICED_FILM_OWNER`, from the program that runs Spliced and never in a call, says whose films these tools may change (the older ones don't ask); `film_plan.give` sets it for a host's own code and must stay out of reach of every command, tool and route. A text's length is looked at before anything else in it, and `ADDRESS` has no repeats, so no text takes long. A new field of a scene is refused here until it is put on the list |
| `spliced/look.py` | A look at such a film before a render (`spliced plan look`): HyperFrames' check and a frame a scene, as a process of its own, kept in `.cache/looks/<id>/`. The id comes from the built page and its media; a lock on the folder says the process is alive. HyperFrames' findings become codes, scenes, fields and numbers: never pass on its sentences, selectors or paths |
| `spliced/film_finish.py` | The render of such a film (`spliced plan finish`), made as a look is: a process of its own, a page built fresh, an id from the page and its media, so one version has one render; state in `.cache/finishes/<id>/`. HyperFrames begins only once its process, that one's start time (none where the system won't say it) and which folder the project is are written down (`runs.json`), so what a killed render left is ended before the next, and nothing that note doesn't prove to be ours is ended or waited for. A video whose render was stopped just after it came in has the rest done when it is asked about (`_after`). The video, its number, the file beside it and the plug-ins' call are `film render`'s (`film._rendered`), so change them together |
| `spliced/planpage.py`, `pagenet.cjs` | The page of such a film, built fresh in a room outside the project from the plan and its media only, and what it may load (`SPLICED_PAGE_ADDRESSES`, copies by hash in `SPLICED_PAGE_FILES`): every address in the page checked, a Content-Security-Policy in it, and, with the addresses set, HyperFrames' own Node process held to their hosts. The policy is for what a page loads, not for a script somebody else wrote, so a plan must never be able to hold one |
| `spliced/hand.py` | What a person changes in a film by hand in the app, with no AI and no render (`POST /api/productions/<slug>/hand`, the person's own click only): a scene's words and its length, straight into `film.json`, then compiled. Undo and redo go through `videos/<slug>/hand.json`, one value at a time and only while the plan still holds what the hand edit wrote, so an AI's change is never undone. A new length moves the sounds and live notes after it and says what no longer lines up; the AI is told what to keep (`hand.lines`) and what it replaced (`hand.overwritten`). For a film from a plan whose page Spliced writes, and one written as code as far as `handcode.py` can |
| `spliced/handlook.py` | The film's colours and typefaces as a person changes them by hand (the Profile foldout, same route, same history): over its profile, never in it. A plan's `theme`; in a film written as code its `theme.json`, held to #RRGGBB and the profile's own typefaces (or the system's), which reaches the page as one line of data in `kit/profile.js` (`hfkit.with_look`). A `theme.json` with anything else in it is refused whole and never written over. What a change can't reach is said (`state`) |
| `spliced/handcode.py` | A film written as code, read in the shape of a plan so `hand.py` serves both. Words: the literal `Spliced.words("<beat>.<name>", "text")` calls; the person's go into the film's `words.json` and `kit/profile.js`, over exactly the text they replaced, so an AI's later line shows. Lengths: `data-duration` and `data-start` in `index.html`, only when the page is in the kit's own form (`page`). The code itself is never changed |
| `spliced/hfkit.py`, `hfkit/` | HyperFrames films written as code (`film kit`): the film kit copied into each film's own `kit/` (HyperFrames renders a film's folder as its whole world): `motion.js` (`Spliced.motion`, the profile's roles for GSAP), `3d.js` (`Spliced.three`: stages, models, solids, finishes, shots, on the film's clock), and `profile.js`, the film's profile as code. A new beat is measured from its frame (`Spliced.fit("<beat>")`: `--u`, `--safe`, `data-shape`), which is how it says it fits every shape (`hfkit.fitting`; the check names sizes still typed in px); a block in the page's `<head>` between `<!-- spliced:kit -->` markers. A plan's 3D runs on the same `3d.js`; finishes and lights are the Remotion kit's `lib/three/look.json` |
| `spliced/hfshapes.py`, `hfshapes.js` | `film check --shapes`: a film written as code laid out in the four shapes, on a copy outside the project with only the frame's size changed, one `hyperframes snapshot` a shape. The script put in the copy's page answers HyperFrames' question for its elements with the words at rest, where they are and their size; what is past `Spliced.frame().safe`, off the frame or under `minText` is said by scene and shape |
| `spliced/reshape.py` | One film exported in several shapes (`film render --shape`, the Export sheet's Shapes, `POST /api/productions/<slug>/shapes`): each laid out in a copy outside the project and rendered there, into `renders/shapes/`, never among the film's own renders. Whether its words fit (`look`, measured by `hfshapes.py`) is kept in `.cache/shapes/` until the film changes; a line that doesn't is a warning, never a refusal |
| `spliced/gif.py` | A film as a GIF (`film render --format gif`, the Export sheet's Format): made from a finished video, never from the page, so what a plug-in did to the video is in it (`rendered` isn't called for the GIF). Which render it is made from (`source`), its sizes, how large it will be (`about`, a few seconds tried) and from when that is said to be large (`LARGE`). Into `renders/shapes/`, beside the shapes |
| `spliced/strip.py` | Motion strips: how a scene moves, as one picture (12 to 16 frames with times) and a sentence measured from the video (when it moves, when it stands still). `film strip`, `film sheet --beat`, `board scene`; kept in `.cache/strips/`. After a render `film.compare_lines` hands the AI each scene that changed since its last picture, under its references (`strip.same` measures it), and `film.next_look` holds `film mark review` until it was compared since its last change. A cut's Blender scene with nothing newer than its test shows that (`film.test_frames`, `test_strip`), said to be a test and never counted as compared |
| `spliced/cut.py`, `blender/render.py`, `web/cut.js` | A film made as a cut (`videos/<slug>/cut.json`): scenes that each play a take (a clip or a frame folder, kept in takes.json under `scenes` with what made it) from an in to an out point (`film cut`, `film take`). Studio plays it with no render (`cut.js`, driven like a `<video>`); `film render` renders its Blender scenes that changed (the queue: in order, resumable, the GPU, the Mac awake, handed to the running app) and puts it together from the frames. A frame folder plays in the app from a clip made of it (`takes/<scene>/<take>.mp4`) |
| `spliced/model.py` | 3D models for films (a `.glb` from Blender): `spliced model` says a file's parts, clips, size and what to fix, for an agent and for `film compile`. The Remotion side is the kit's `src/lib/three` and `docs/THREE.md` |
| `spliced/preview.py`, `preview.js`, `web/live.js` | A HyperFrames film playing live in Build: a second, read-only server on its own port serving only film folders behind a token, every page sandboxed to scripts with no origin (scripts only from itself and the pinned GSAP and three.js; fetch only from itself, for a 3D scene's model), and the player Build drives like a `<video>` |
| `spliced/make.py`, `makers.py` | Generated media, one way (`spliced make`, the MCP tools `make_list`, `make`, `make_file`): each kind's providers in order (a service with a key, the person's AI's connector, a tool here, a file they bring), the recipes (`makers.py`, built from each provider's docs), the one way a key leaves the machine (`make.sender`: its own host, its own header, no redirect), the estimate, the ceiling for one call and the day (spliced.json `make`), and the record in the film's `assets.json` under `made` |
| `spliced/hfstart/`, `stems.py` | How two programs from outside are started so that it is always the one Spliced names. `npx` runs in `hfstart/` (a folder with no packages), and `start.py` there then runs the HyperFrames it brought in the film's folder: every call is `hfcli.argv(..., at=folder)` started in `hfcli.start(folder)`, with `hfcli.env()`. `stems.py` is Demucs as a uv script of its own (`sound.separate`) |
| `spliced/starts.py` | How uv is started for Spliced's own tools with packages (`subprocess.run(**starts.uv(paths.tool("digest"), ...))`): at the top of the disk, with an environment that holds nothing of the project's (`clean`). `locate.py`, the first of Spliced's modules a tool imports, goes back to the folder it was asked in. Never write `["uv", "run", ...]` anywhere else. An entry in an app's settings (`connect.entry`) points npx and uv at the top of the disk too, and a session Spliced starts is told `runners.command()`, never `npx` or `uv run` |
| `spliced/film.py`, `sound.py`, `soundkit.py`, `voice.py` | Films in production. `film.own_films` (`/api/own-films`) gives the Library each film with a whole render, its beats as scenes keyed `@<slug>/<beat>` |
| `spliced/profiles.py`, `web/profiles.js` | Profiles: the looks a project's films are made in (`profiles/<slug>/`: profile.json, PROFILE.md, and its own motion as data in motion.json), the default, the rules learned on films, saved motions (`profiles/motions.json`), and the files one is drafted from (`sources/`, read by the person's AI as an import job of type "profile"). A board, a brief or a film names one, or none (as the reference). `web/google-fonts.json` is the Google Fonts name list the typeface picker offers |
| `spliced/tsprofile.py` | A motion profile written as Remotion code (`remotion/src/profiles.ts`) read without running it, for `spliced profile motion import`: what it brings across as a profile's `motion.json`, and what it can't |
| `spliced/digest.py` | A profile's sources digested once into `profiles/<slug>/digest/` (`spliced profile digest`; PyMuPDF and Pillow in its own uv environment): a PDF's text and contact sheet, every picture extracted and measured (kind, subject box, a device's screen, colours), clean SVG logos, and the colours, fonts, products and image URLs in JSON or HTML. `README.md` there is what an agent reads instead of the sources. Online only with `--fetch` |
| `spliced/webget.py` | How Spliced opens a web address somebody gave (uploads, a website, the digest's `--fetch`, stock): one look-up, the connection to an address from it, five redirects at most, each checked again. Hosted: the public internet only. On a person's own computer: what they give, their dev server too, but a public page never leads to a private address (`webget.Trip`). A new thing that opens a given link uses it |
| `spliced/svgclean.py` | An SVG that keeps to itself: the one check of whether anything in it asks for something outside (`reaches_out`, behind every place that cleans one), and the cleaner for a profile's logos (`drawing`: `digest.clean_svg`, `website.clean_svg`). An illustration in a film keeps fewer parts still (`hf.svg_inline`) |
| `spliced/website.py` | A website read for a profile (`profile draft <profile> acme.com`, the `site` op): the colours, typefaces and motion its own CSS uses, its words, logo and screenshots (a Chrome-family browser driven headless over its DevTools pipe), written into the profile's `sources/` as `<site>.site.md` and pictures. Standard library only |
| `spliced/folders.py`, `web/folders.js` | The project's folders (spliced.json "folders"): films, boards and assets sorted by kind of video or by client. Build, Boards and Assets group and filter by them; the Library never |
| `spliced/signin.py` | A browser's sign-in for links that need one (Reddit and the like): off unless the person picks a browser in Settings, Links, or `spliced reference cookies <browser>` at their own keyboard. Kept per person in `~/.config/spliced/settings.json`, never in a project, and tried only after a site refuses a link without it |
| `spliced/add_reference.py`, `analyze_reference.py`, `build_library.py`, `importer.py`, `runners.py`, `uploads.py`, `stock.py` | The library and what feeds it |
| `spliced/remove_reference.py` | A reference film out of the library with all its scenes (`reference remove`, the Films view's Remove, `/api/references/<film>`), kept in the project's trash to put back (`reference restore`). What uses its scenes is left as it is and shows them as missing |
| `spliced/asks.py`, `web/asks.js` | An AI's delete is a question: filed in `.cache/asks/`, shown as one card that lists everything (`/api/asks`), and done by the app after the person's click. Every command, tool and route that deletes goes through `asks.agreed` or the server's `_asked` (`spliced delete`) |
| `spliced/person.py` | Is it the person or an AI? `at_keyboard()` for a command, `clicked(handler)` for a request. The one place that tells them apart |
| `spliced/trash.py`, `web/trash.js` | The project's trash (`.trash/`, git leaves it out; a worktree's is the main checkout's): where every delete goes (a film, a storyboard, a collection, an upload, a reference film, a profile, a skill) and comes back from (`spliced trash`, Settings, Trash, `/api/trash`). The module that deletes a kind puts it back (`untrash`, named in `trash.RESTORE`) |
| `spliced/web/` | The app: plain HTML, CSS and JavaScript, no build step |
| `spliced/web/libviews.js` | The Library's views as one library: what each view's bar holds, its orders, and what a filter leaves in it. Rules only; `app.js` draws the one bar (`barButtons`, `libSearch`) |
| `spliced/web/filmview.js`, `filmview.css` | The film screen (`#/studio/<slug>`): the film large with the scene it borrows beside it, a rail of foldouts, read-only tracks, notes left on the picture, and a right column of tabs. A plug-in adds a tab (`SP.filmTab`) or a foldout (`SP.filmFoldout`) and reads the film through `SP.film` (`core.js`); Studio's grid of films is `build.js` |
| `spliced/web/making.js` | A film being made: the film screen's layout with a status read from its files (`film.making`, `/api/productions/<slug>/making`) until the film screen has something to play; `SP.film.status` is a plug-in's line under it. When the line goes, or nobody ever says one, and nothing comes, it says so and leads to a film made meanwhile under another name (`ended`; what it remembers across a reload is `cr.waits`; its times are held in `tests/test_waiting.py`), and never that the AI stopped while a line is on another film (`elsewhere`). `tests/ai_standin.py` is the AI the browser test has do that |
| `spliced/web/sketch.js` | New film (`#/new`, `#/new/<board>`): the film screen, empty. A storyboard is a board in `library/state.json`; Build the film makes the film from it (`film.new_from_board`) |
| `spliced/web/welcome.js` | The first-run welcome (three steps; plays `web/intro.mp4` when the app ships one) |
| `spliced/skills/`, `skillset.py` | What an agent follows; `spliced agents install` copies them into a project. `skillset.py` remembers what it put there, so a file the person changed is kept |
| `spliced/keep.py` | What a plug-in replaces (one file, or values of its own), kept in the trash first (`trash.keep`, `trash.keep_values`) and swapped with what is there now on restore. The plug-in says which places are its own (`trash_place`, `trash_values`) and may hold a lock around a restore (`trash_restoring`) |
| `spliced/skillstore.py`, `web/skills.js` | Settings, Skills: the skills in a project's `.claude/skills/`, and the ways one comes in (a .zip, .skill or SKILL.md; GitHub; skills.sh; a folder on this computer; written with the person's AI). Everything from outside is staged in `.cache/skills-staging/` and shown (its files, its scripts, a word on trust) before Install copies it; removed or replaced ones go to the project's trash. Plug-in slots `skills.tab`, `skills.discover`, `skills.note` |
| `skills/` | Free skills that stand alone, outside the package: they need nothing of Spliced and never run a `spliced` command (`skills/README.md`). One goes in only once it has been run start to finish and did what its `SKILL.md` says |
| `spliced/templates/project/` | What `spliced init` writes |
| `spliced/kit.py`, `spliced/kit/` | Which engine a project's films are made with (spliced.json `engine`, `paths.ENGINE`, written by `spliced init`: `remotion` for a new project unless `--engine hyperframes` or a plug-in's `DEFAULT_ENGINE`; with none named, `remotion` unless the project has only HyperFrames films), and what works here per engine (`spliced kit`, `kit engine`). The Remotion film kit: `managed/` is copied into a project's `remotion/` and replaced on `spliced kit update` (the motion library, specimens, CRAFT/MOTION-SYSTEMS/SOUND docs, UI sounds); `project/` is written once if missing (package.json, Root.tsx, `src/profiles.ts`) and is the project's from then on |
| `spliced/npmkit.py`, `kit/lock.json`, `web/kitup.js` | The packages a project's Remotion films render with: installed when missing, and updated on the person's click (`/api/kit`, Setup, `kit packages --update`; no MCP tool, on purpose). npm runs in a room outside the project, without the project's `.npmrc` (nor what `npx` hands on of one, `_env`), without install scripts and without git, held to the hashes in `kit/lock.json` (`scripts/kit_lock.py` makes it from `kit/project/package.json`); what it made goes in by renames, finished or undone at the next start (`recover`). `WAS` is what an older Spliced wrote: only those versions move. `TRIGGER` is when it happens (ask, open, hold) |
| `starter/films/` | Example films `spliced kit starter` adds to a project (outside the package: a checkout, the npm package and the Mac app carry it). Each has a `starter.json` |
| `package.json`, `bin/spliced.js` | The npm package `spliced-app`: the `spliced/` package plus a Node launcher that finds a Python (or uv) and starts it clean (`-I`, the package put on its path by the line it starts with; of the `PYTHON*` variables it was given only the few in `KEPT` go on). Under npx it sets `SPLICED_VIA`, so what Spliced writes for agents names `npx -y spliced-app` |
| `mac/` | The Mac app: a native window per project around the same server and page (`mac/README.md`). Swift, built by `mac/build.sh` |
| `tests/` | Unit tests, `smoke.py` (a real browser), and `fixture/`, the tiny project they run on. `perf.py` measures the app on a synthetic library of 600 and 5,000 scenes. `real_blender.py` tries `blender/render.py` in Blender itself, on GitHub's Linux machine only (`.github/workflows/blender.yml`, the label `run-blender`) |
| `scripts/check.sh`, `tests/parallel.py` | The evidence for a merge, and the only place that says how the suites run: unit, browser and, on a Mac, `mac`. GitHub runs the same script |
| `.github/workflows/ci.yml`, `nightly.yml`, `codeql.yml`, `codeql-swift.yml`, `.github/scripts/what-runs.sh` | What GitHub runs, and when (README.md, "What GitHub checks, and when"; `tests/test_ci.py`). `ci.yml` is the pull request's: branch protection waits for its `tests` and `mac`. Leave `mac` out with the job's `if`, never with `paths`, and start nothing in that file on a label. The lists of files that matter on a Mac are in `what-runs.sh` |
| `scripts/night_issue.py` | The one issue that says `main`'s scheduled checks went red, and closes when they pass (the `tell` job of `nightly.yml`, `codeql.yml` and `codeql-swift.yml`: the only one there that may write an issue, and only on the schedule) |
| `scripts/chrome_check.py`, `.github/workflows/chrome.yml` | Whether the Chrome that renders films (`hfcli.CHROME`, the kit's `remotion`) is behind Chrome's stable release: every Monday, one issue while it is. Read only |
| `scripts/readme_shots.py`, `docs/readme/` | The README's and the docs' pictures of the app, taken on a made-up project (the example film's made-up Acme film), never a real library |
| `docs/` | The docs: how to use Spliced, one Markdown page per file, pictures in `docs/images/` (`docs/README.md`). spliced.video/docs renders this folder at the released version |

## Rules

- **Paths come from `paths.py`.** No tool works out a root from its own file. A project-relative path is turned
  into a real one with `paths.resolve` (stays inside the project) or `paths.media` (also: a media file, no dot name).
- **In the web app**, a file URL is `SP.fileUrl(path)` and a command the person or their AI would type is
  `SP.cmd("film", "status", slug)` (`spliced/web/core.js`). Never build either by hand.
- **Nothing company-specific in the tool.** A brand, a motion profile, a voice, a default: those are the
  project's, in `spliced.json`. `tests/test_guard.py` fails if one creeps in (see "Nothing in the repo is one company's").
- **A film's code never runs on the app's origin.** HyperFrames films are agent-written JavaScript: they play only from the
  preview server (`preview.py`), in an `<iframe sandbox="allow-scripts">` without `allow-same-origin`, and the app's
  `_guard` refuses anything from that origin. Path rules for it live in `paths.preview_file`.
- **The server only answers its own page.** Every request passes `Handler._guard()`; a new endpoint needs no
  extra work, and must not weaken it. Only media is served from a project, never source, JSON or keys.
- **The app explains itself.** Every control has a `title` (it is shown by the app's own tooltip, `web/tips.js`; the
  browser test fails a control with no label). A film word in the app's copy is written `SP.term("beat")`, so its
  meaning is one hover away; a new word goes into the glossary in `tips.js`, in plain terms. The app calls the
  person's AI `SP.ai`, never a product's name.
- **A change someone using Spliced would notice gets an entry in `spliced/web/changelog.md`**, at the top, written
  for them: a title, the date, one line in italics, a paragraph, a picture if it helps (under `web/changelog/`, a
  JPEG below 250 KB, taken on the fixture project or an empty one, never on a real library: a real library's
  thumbnails are frames of other people's films). The app shows it under What's new, at the foot of the sidebar,
  which opens with the newest of the `highlights` named at the top of that file, and only those light its dot: a new
  feature, or a change a person would want to know about, adds its title there. Never edit the version by hand.
- **The docs change with the tool.** `docs/` is how to use Spliced, and spliced.video/docs is that folder rendered
  at the version npm serves. A change someone using Spliced would notice updates every page it touches in the same
  pull request: a new control, key or command gets its line, and one that is renamed, moved or removed is changed
  wherever a page says it (search `docs/` for the old word). Every sentence is true of the tool as it is; nothing
  planned. `docs/README.md` has the page format; `tests/test_docs.py` fails on a `spliced` command that doesn't exist
  and on a link or picture that isn't there.
- **A release is cut when the owner says "release"**, with `scripts/release.py`: `prepare minor` (something a user would
  notice) or `prepare patch` (fixes only) writes the number and marks the changelog; that goes through a pull request
  like any change; after the merge, `publish` tags it and makes the GitHub release. Below 1.0 until the repo is public.
- **The Chrome that renders films is kept current.** `hfcli.VERSION` and `hfcli.CHROME` move together, and the kit's
  `remotion` with every `@remotion/*` beside it. `.github/workflows/chrome.yml` runs `scripts/chrome_check.py` every
  Monday and keeps one issue open while a pin is behind by its rule (HyperFrames against Chrome's stable release,
  Remotion against what Remotion ships); the steps to bump one are in README.md,
  "Keeping its Chrome current". The check only reads: never give it a token that can push.
- **A folder import copies, and takes each thing once** (`spliced/folder.py`). Files come into the project (uploads and
  `reference/`), never served from where they were; what is already in the library is told by what a file holds
  (`fingerprint`), not its name. Looking is cheap and queues nothing; only `--go` (or the app's button) brings anything in.
- **The Library is windowed.** Only cards near the window exist; every other scene is a `.card-ph` in its place with the
  same `data-key` (`libWindow` in `web/app.js`). Code that looks for a scene's card must expect the place instead, and
  must not assume every card is in the page. `uv run tests/perf.py` measures it at 600 and 5,000 scenes; run it
  before and after a change to how the Library draws.
- **Stacks.** Images in one folder whose names differ only by a number (three or more) are a stack
  (`film.stack_assets`). The asset lists still carry every frame, marked with `stack` and `frame`, so an agent reaches
  each one; only the app folds them into one card. Don't drop frames from an API to make a list shorter.
- **A film is made in a profile, or in none.** What a film looks like is the project's, in `profiles/`, never the
  tool's: a prompt names the profile (`Profiles.line` in `web/profiles.js`), and the make-film skill reads it with
  `spliced profile show`. "none" recreates the references as they are. A board's `style` is its profile and its
  `profile` its motion profile; a film keeps the profile it was started in (storyboard.json `style`).
- **A new main view gets an explainer**: an entry in `VIEWS` in `web/explain.js` (a title and two or three lines, for
  someone who has never edited a film; a plug-in's view brings its own, `SP.view`'s `explain`). Views don't call it; it puts a "?" in the view's heading (the film screen's on its rail) that opens it. A loop can
  sit beside the words when `web/explainers/<key>.mp4` exists.
- **The introduction film ships with the app**: `spliced/web/intro.mp4`, with `intro.jpg` as its first frame. The welcome
  plays it beside the three steps. It is the example film (`starter/films/splice-explainer`) rendered and scaled to
  1280 wide, near 2 MB. It shows only what is made up or ours: the app rebuilt in code, the frames of a film that
  doesn't exist (`demo_frames.py` draws them), and the kit's own moves. No frame of a real film, no real company.
  A change to the example film means a new cut of this file.
- **Nothing in the repo is one company's.** No brand, product word, person, private path or link into someone's
  account, in the tool, the kit, the example film, the tests or the docs; examples use made-up names (Acme, Globex).
  The names it must not hold are hashes in `tests/support.py` (`named`), and `tests/test_guard.py` checks every
  tracked file. The publisher is named only in the files that test lists (copyright, the repository's address, the
  Mac app's identifier).
- **The Mac app is a window, not a second app.** Everything a person does happens in `spliced/web/`, the same in the
  browser and the app. The app only adds what a browser can't (a folder picker, folders dropped on the window, Finder,
  downloads); the page reaches it through `SP.native` (null in a browser), and every such control has a browser
  fallback. Logic stays in the engine: when the app needs something new, it runs a `spliced` command.
- **A render made in a git worktree goes home.** A Conductor workspace is a worktree: `spliced film render` there writes
  to the main checkout (`paths.render_home`), and a file there is written down as `@main/<path>` (`paths.rel`), served
  by the same media rule as the project's own. The main checkout lists the worktrees' films (`film.workspace_films`).
  spliced.json `"worktree_renders": "worktree"` keeps renders with the branch instead.
- **A running server says where it is** in the project's `.cache/server.json` (port, pid). Anything that talks to a
  running app (`board.py`) reads it; never assume port 8765. With no `--port`, a project takes the port it had last
  (`.cache/port`) or the next free one, so two projects open side by side. A port that is taken is said in a
  sentence, never a traceback. `spliced open --background` is how an agent opens the app: it returns once the app
  answers.
- **`spliced setup` is the front door, and safe to run twice.** It is what the README's setup message runs and what
  brings a project up to date after an update. Each step does only what is missing; a new step must do the same, and
  must never turn a folder that holds someone's files into a project.
- **No service is required.** A film can be made with no key and no connector: voice, music and generated footage
  are extras, each from any provider (a service Spliced calls, one the person's AI is connected to, or a file the
  person brings). The doctor, the skills and the kit's docs must not read as if one service were needed, and a new
  provider is a recipe (`makers.py`, or a plug-in's `MAKE_PROVIDERS`) plus, at most, a key in `apikeys.py`. `spliced make`
  is the one way in: with nothing ready it says the choices and still files a file the person brings, and it never
  puts stock footage in place of what was asked for.
- **Spliced goes online for itself once a day, and says so**, and only while it is published (`updates.PUBLISHED`,
  held to package.json's `private` by `tests/test_guard.py`): a package name that isn't ours is never asked about and
  never offered to a person to install. One request for the newest version number
  (`updates.py`), nothing about the person or the project, switched off by `"updates": false` in spliced.json or
  `SPLICED_NO_UPDATE_CHECK`. It asks spliced.video, which counts it (the version, how Spliced was installed, the
  system, whether this machine asked before; never an id), unless `analytics.count_on` says no: then it asks npm and
  nothing is counted. The doctor only reports what that learned. Anything else that would phone home needs the
  same: said in the README, and a switch. Usage analytics (`analytics.py`) are the one other: off until the person
  chooses (a plug-in's `ANALYTICS` may make it on until they say no, and the app then says so once), only names from the tool (a view, a command) through `SP.track`, never a
  value someone made or typed. `spliced setup --no-analytics` and `spliced analytics off --all` turn both off.
- **A person's change to a skill is theirs.** `skillset.py` records what each skill file held when Spliced put it in
  a project (`.claude/skills/.spliced.json`). A file unchanged since then is replaced by a newer version; one changed
  by hand is left and named, unless `--force`, and then the old one is kept in `.cache/skills-kept/`. Never copy a
  skill into a project any other way. Skills a person brings in are `skillstore.py`'s: staged and shown first, never
  under one of Spliced's own names, and never installed until the person says they trust where it comes from.
- **What a browser can't do, the server does, and the tests never see it.** The system's folder picker
  (`/api/pick-folder`), a new project from the page (`/api/projects/new`), Connect your AI (`/api/connect`): each is
  the Mac app's extra offered to a browser, and each runs a `spliced` command or a system dialog on this machine. A
  test that could reach the picker sets `SPLICED_PICKER` to a stand-in, so no dialog opens on anyone's screen.
- **A missing program gets a command that works here.** The doctor's fix for a tool is the command for this machine
  (Homebrew when it is there; for ffmpeg otherwise `uv tool install static-ffmpeg`, which `paths.py` links in as
  `ffmpeg` and `ffprobe`). A tool that runs a program the machine lacks says so in one sentence with that command (`paths.missing`, with a plug-in's `install_hint` first for yt-dlp and ffmpeg), never a traceback. A hint that names a Spliced command writes it `paths.CLI`, never a bare `spliced`.
- **The film kit is the source of the motion library.** Change motion, specimens, the craft or sound docs in
  `spliced/kit/managed/`, never in a project's copy: `spliced kit update` brings it there. A company's own motion
  profile belongs in that project's `profiles/<slug>/motion.json`, not in the kit: data both engines read with the
  same formulas (`hfmotion.from_data`, the kit's `lib/motion/data.ts`; `tests/test_motion_data.py` holds them to each
  other). Its Spliced profiles reach the kit as data in `remotion/src/profiles.generated.ts` (written by
  `profiles.write_code`, its motion.json as `GENERATED_MOTION`), derived by `lib/motion/derive.ts`. The kit's own four
  are data too (`lib/motion/kit-profiles.json`); a motion still written as code in `remotion/src/profiles.ts` comes
  across once with `spliced profile motion import`. An example film in `starter/` shows only what
  is ours (no frames of other people's films, no citations of their films, no review history): `tests/test_kit.py`
  checks it.
- **Nothing is erased.** Whatever deletes something a person made moves it into the project's trash (`trash.put`, or `trash.change` for
  operations on the state) and says how to put it back; its module defines `untrash(entry, state)`, which never writes over what is there.
  Files move through `trash._move`, never `shutil.move`: nothing is taken from where it was before the trash has all of it, and a restore
  that stopped is carried on by the next (`trash.carrying_on`). Nothing leaves the trash by itself, and only a person empties it.
  A thing goes back only to the folder it came from (`trash._place`).
- **An AI asks, a person deletes.** Nothing that deletes a thing a person made runs for anyone but the person: a command asks `asks.agreed`
  first, a route `Handler._asked`, and an AI gets a question filed, never a delete. What tells them apart is `person.py` alone. No flag, no
  setting and no environment variable may ever count as the person: `--yes` only skips the question for a person already at their keyboard.
  A new kind of thing that can be deleted is added to `asks.KINDS` and `trash.RESTORE`, and to `tests/test_asks.py`.
- **Keys never pass through an agent.** Service keys live in the project's `.env`, written by `apikeys.py` (Settings,
  Service keys, or `spliced keys set` at a person's keyboard). No MCP tool sets or reads one, no endpoint or command
  output carries a value back, and `agents install` fences `.env` off from Claude Code. `spliced keys` is the one
  command with no MCP tool, on purpose.
  A plug-in can turn a person's own keys off (`allows("keys")`): `apikeys.own()` is the one place that asks, every tool
  gets a key through `apikeys.value()`, and `make.not_yet()` is the one answer for what nothing here can make then. New
  text that names a key says it only when `apikeys.own()`, or `SP.allows("keys")` in the page (`tests/test_own_keys.py`).
- **One page names Spliced Pro, by the owner's decision (2026-12-19).** `docs/claude-connector.md` may name Spliced Pro and Spliced Cloud, and so may the sentence on another docs page that links to it. Keep the page, and name them nowhere else: not in the tool, its copy, the changelog or the rest of the docs.
- **A plug-in is a guest.** Spliced never names one, and works the same with none installed. What a plug-in adds goes
  through `plugins.py` and the same rules as Spliced's own: its routes pass `Handler._guard()` and come after Spliced's,
  its web files are JavaScript and CSS from its own folder only, its MCP tools run `spliced` commands, and one that
  fails to load is said in one sentence (the doctor, stderr), never a traceback. A new hook is added for something a
  plug-in needs, not in case.
- **A new command for agents gets an MCP tool too**, as a thin wrapper in `mcp_server.py` that runs the command.
  No logic lives only in the server, and nothing but protocol messages may reach its stdout.
- **An agent is the user's.** Spliced starts one only when the project asks (`runners.py`), fenced in unless
  the person turned that off themselves (`limits.py`): nothing in a project, no command and no environment variable does. A fenced
  session loads none of the project's own Claude Code settings, hooks, skills, commands, agents or MCP servers (`runners.ALONE`); a job
  that needs one names the file to read in its prompt. What those settings deny or ask about is passed on as denied
  (`theirs_kept_out`), and when it can't be, no session starts.
- **Heavy packages stay out of the core.** `cli.py`, the server and the state engine are standard library only.
  A pipeline that needs numpy, librosa or the like declares it in its own `# /// script` header and is run with `uv run`.
  One that names `librosa` names `numba>=0.68` too, or uv may pair a new numpy with an old numba that crashes on it (`tests/test_python.py`).
- **Check before you say it works:** `scripts/check.sh` (the unit tests and `uv run tests/smoke.py`, as GitHub runs them), on the branch with
  `main` merged in before a merge; on a Mac, `scripts/check.sh mac` too when `mac/` or a file in `what-runs.sh`'s list changed. A change
  to the app is looked at in a browser, not only tested.
- No em dashes in any copy or docs.

## Hosted mode and extension points

Spliced can be served to a team from a machine that isn't any of theirs (a container per team, its ports on public
addresses), behind a host whose gateway signs every request it forwards. The engine names no host and no vendor: it
offers the switch, the settings and one plug-in point, and a hosting plug-in does the rest. Everything is in
`spliced/hosted.py`; with the switch off, nothing changes and `tests/` runs as before.

**The switch.** `SPLICED_HOSTED=1`, read like every `SPLICED_*` setting (`paths.env`; `hosted.on()`).

**The settings** (only read when hosted):

| Setting | What |
| --- | --- |
| `SPLICED_HOST` | The address the app's server binds. Default `127.0.0.1`; `0.0.0.0` for every address. The engine's own processes reach it on `127.0.0.1`, so a bind must include it |
| `SPLICED_PORT` | The app's port, from the first start (locally it is only read across a restart). `--port` still wins |
| `SPLICED_PUBLIC_URL` | Where the person's browser reaches the app (`https://team.example.com/`). The page's address in `.cache/server.json`, the only page that may frame a film, and the only `Origin` a change may come from. Unset: any `Origin` the browser marks same-origin |
| `SPLICED_PREVIEW_HOST` | The address the film preview binds. Default: `SPLICED_HOST` |
| `SPLICED_PREVIEW_PORT` | The film preview's port, from the first start. It is never moved to another port when taken: previews are off instead |
| `SPLICED_PREVIEW_URL` | Where the browser reaches the film preview, on another origin than the app's (a same-origin address is ignored). The page is given `<SPLICED_PREVIEW_URL><token>/`. Without it, or without `SPLICED_PUBLIC_URL`, live previews are off and the app works on |
| `SPLICED_TRASH` | As before, another folder for the project's trash. Unset: `.trash/` in the project, hosted or not. Never a folder in the project or in the temporary folder: an agent's session may be fenced to those, and where kept copies are written isn't its to choose |

**The verifier** is the plug-in point `verify(request)` (`plugins.verify`, `docs/plugins.md`):

- `request` is `{"server": "app" | "preview", "method", "path"` (with its query, as sent)`, "headers"` (lower-case
  names; a header sent twice is joined with `", "`)`, "client"` (the peer's address)`}`. It is a copy; the body is
  never read before it is asked, so a signature over the body is the gateway's to check.
- It returns the identity of who sent it: a table with at least `"name"` (cleaned to one line of up to 80
  characters). Other fields are kept for the length of the request (`hosted.who()`). `None`, `False`, anything
  without a name, or an exception: refused with 403.
- Fail closed. Hosted with no plug-in that defines it, or more than one, every request is refused (said once on the
  server's error output). Nothing of a request or an answer is logged, only the kind of trouble (`its verify failed
  (RuntimeError)`).
- It replaces the localhost `Host` and `Origin` rules, it doesn't stack on them: the `Host` is a public name. Still
  refused after it says yes: anything from a film's page (`Origin: null`, the preview's origin), a cross-site
  `Sec-Fetch-Site`, and a change or `/api/` read that carries an `Origin` other than `SPLICED_PUBLIC_URL`'s. One
  with no `Origin` at all passes, as it does locally: a browser sends none with its own page's reads.
- It is asked for every request to both servers: the page, its scripts, event streams, uploads, a video's byte
  ranges, `/project/` media and every plug-in route. Keep it quick.

**The engine's own processes** (`spliced board`, `film render` handing a render to the app, `open --stop`) carry no
signature. The server writes a key for its run into `.cache/server.json` (`local_key`, owner-only, kept across a
restart) and lets in a request that shows it in `X-Spliced-Local` from this machine's own address
(`hosted.local_headers`), sent straight to `127.0.0.1:<port>` or `localhost:<port>` (`hosted.direct`): one that names
another `Host`, or that a proxy passed on (`Forwarded`, `X-Forwarded-*`, `X-Real-IP`, `Via`), goes to the verifier
like any other, key or not, so a host's proxy on the same machine can't make an outside request the engine's own.
Anything new that talks to the running server sends the key the same way. An agent started on that machine runs as
the engine's own user: it can read the key and it runs `spliced` commands, so to the server it is one of the
engine's own processes, with no person and no role. What a role must keep from an agent is held outside the
machine, or the host runs the agent as another user.

**Who did something** (`by` in the state's log, a note's author, a scene approved) is the verified identity's name
for the length of the request (`hosted.by`, `Handler._by`), whatever the page says. A request with the run key keeps
what it says (`claude`, `browser`). A film's note and each reply on it also keep `ai`: false when the verifier vouched
for who wrote it, true from a command or a request with the run key (`film.wrote`), so nobody is told from an AI by name.

**Switched off when hosted**, each with a short JSON answer (403, `{"error": "...", "hosted": true}`, `hosted.OFF`):
`/api/pick-folder`, `/api/folder/look`, `/api/folder/import`, `/api/reveal`, `/api/projects/new`, `/api/projects/open`, `/api/connect`, `/api/fonts` (this
machine's font families; Google Fonts still work), `/api/link-signin`, `/api/limits` (an AI's limits are always on), `/api/connected-tools` (none is ever on). `/api/imports` takes web links only, no file paths (`hosted.links_refusal`), and so does everything that queues an import: a retry, the commands and the tools (`importer.allowed`), and `spliced reference add` itself (`add_reference.links_only`). A film's scenes, sounds and code are read only when they really are in its folder, links followed (`paths.links_held`, also so where a plug-in says `LINKS_OUT = False`; anywhere else a person's linked files count), and a film's folder with a link out of the project in it isn't rendered or checked with HyperFrames (`paths.keep_in`). `plugins.allows("folder")` and `"finder"` are
`False` (skills from this computer's folders, Open the film's folder, Show in Finder). A film's Blender scenes aren't rendered, whoever asks (`blenderlock.may`). The doctor leaves out what
belongs to a person's computer: chat apps, lean Claude Code sessions, the app's code folders and the GitHub sign-in.
The page is told (`/api/info` and `/api/boot.js` say `"hosted": true`, `SP.hosted`) and hides those controls: Show
in Finder, Add a folder, Connect your AI, Links, the workspace switcher. A browser is never opened. Deleting a film
moves it to the project's trash, as everywhere, never a hard delete.

**Keys.** Hosted, a key in the environment wins over one in the project's `.env` (`apikeys.value`, which every tool
that calls a service reads through: voice, stock). Locally each reads as before (voice: `.env` first; stock: the
environment first).
Hosted, nothing in the engine writes a key: `POST /api/keys`, `POST /api/stock/key` and `spliced keys set/remove`
refuse (403, `hosted: true`, "Service keys are set by the host here"), `GET /api/keys` still says which are set, and
the page shows no key field (a plug-in may add its own).

**What a hosting plug-in must do:** define `verify(request)` and check the gateway's signature in it, and the
`Host` with it (against the name it expects, or as part of what the gateway signs); start the server with
`SPLICED_HOSTED=1`, `SPLICED_HOST`, `SPLICED_PORT`, `SPLICED_PUBLIC_URL`, and for live previews
`SPLICED_PREVIEW_PORT` and `SPLICED_PREVIEW_URL` on a separate origin whose requests the gateway signs too; put the
team's service keys in the environment; give the app's user a cache folder of its own (`~/.cache`, or
`XDG_CACHE_HOME`), where renders are made first: one that someone else owns, or that a group or others can write in, is
refused; keep `.cache/server.json` readable only inside the container; and set
`SPLICED_NO_UPDATE_CHECK` if the engine's version is pinned. The engine never needs a private key: only the plug-in
holds what checks a signature.

## The Spliced brand (the app)

`spliced/web/splice-tokens.css` and `spliced/web/brand/`. Dark by default; volt (`#DFFF1A`) only for the primary
button, selection, playhead and focus, and never as text or a line on light; one font, Inter, with hierarchy from
size, weight and colour (timecodes in tabular figures); use the outlined logo files, never retype the wordmark
(`scripts/brand_wordmark.py` cuts it from the typeface).
