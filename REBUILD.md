# REBUILD: what moved, merged, went or changed look (SPL-94)

Every view or control the calm-app rebuild removes, moves, merges or restyles: where it was ("today", at the commit
this branch started from, `1c25cf2`), where it is now, and why. Nothing is dropped without a line here. What I kept
as it is because I wasn't sure is in `QUESTIONS.md`.

## The sidebar

| Today | Now | Why |
| --- | --- | --- |
| Group headings "Reference" and "Make" (`web/index.html:46`, `:56`) | Gone. One list: Your films, Library (and its foldout), Assets, Profiles | The brief's sidebar. The headings sorted five links into two piles |
| **Build** (`web/index.html:58`), "Films in production" | **Your films**, first in the list, same address `#/build` | Decided name. The word Build goes from the sidebar and the tab |
| **Boards** (`web/index.html:57`) | Out of the sidebar. `#/boards` works; ⌘K **Go to Boards**; a board's film still links to it | Decided: Boards hidden from the main nav, commands and data kept (see QUESTIONS.md) |
| Moments' count (`web/index.html:52`, `app.js:2649`) and each collection's count | No counts in the sidebar | Decided: no counts |
| The current board pill above the foot (`web/index.html:63`) | Shown only while Boards is on screen | It named a board in every view, for a view that is now off the sidebar |
| The foot's three icons: Settings, Keyboard shortcuts, theme (`app.js:345-355`) | One row: the person (or, with no plug-in, the project) with a menu: Settings, Appearance (Dark, Light, System), Keyboard shortcuts, Welcome | Decided: the person menu. Same four things, one click deeper; the theme is named instead of cycled through an icon |
| "Browser only" / "Reconnecting" at the foot | Same words, beside the person row, only when the connection is lost | Unchanged behaviour |

## Library

| Today | Now | Why |
| --- | --- | --- |
| The feed (`#/scenes`): masonry, hover plays, title and meta over the picture on hover (`app.js:760-790`, `style.css:1990-1996`) | Unchanged. The windowing (`libWindow`, `.card-ph`) is untouched; `tests/perf.py` the same before and after | Brief: stays as alive as today, most info on hover (already so) |
| A card's quick buttons: Favourite, Save to a collection, Add to board (`app.js:763`) | The same three, then **Copy prompt** (copy icon): the scene's brief in the profile last chosen for a scene (`Profiles.briefFor("scene", "", (v) => sceneBrief(s, v))`), the same text as the open scene's split copy | Decided: Copy prompt on a Library card's hover, quiet |
| Films view heading: title and search (`app.js:2010`) | The same, then a quiet **Boards** link (`#/boards`) | Decided: Boards off the sidebar, reached from the Library and ⌘K |
| Films grid card ⋯: Its scenes in Library, Remove from library (`app.js:2016`, `:2105`) | **Make one like this…**, **Make a profile from this film…**, then Its scenes in Library, Remove from library… | Spec 4.3: the film's actions from its card too. Nothing removed |
| Film page heading: Moment, **Its scenes in Library**, **Start a profile**, **Copy build brief** (primary, with its profile), ⋯ Remove (`app.js:2040-2043`, `:2055`) | Heading: the crumb, the meta and the scene search only. Beside the film, under its description: **Make one like this** (primary), **Make a profile from this film** (today's Start a profile, the same `Profiles.create(f)`), then **Copy prompt** (today's split copy, now quiet, the profile beside it), the moment button, and ⋯ (Its scenes in Library, Remove from library…) | Decided: three actions, Make one like this primary. "Its scenes in Library" moved into ⋯ (simplification); ⌘K "Show this film's scenes in Library" still runs it directly |
| (none) | **Make one like this** sheet: **Rebuild it in a profile** (default, the default profile picked; the profile menu as everywhere) or **As it is (a study)**; "What is it about?" (optional, for a rebuild); the footer says scenes, length and whose look. The button calls each `SP.slots("film.make-like")` fn with `{film, profile, about, title}`; one returning `true` starts the film (the button then reads **Make it**). With none, **Copy prompt** copies `filmBrief(slug, profile)` (or with `Profiles.NONE` for a study), with the "about" line after its first two lines | Decided; spec 4.5 |
| The film page's ⋯ showed only with the server and not on the kit's moves | ⋯ always (Its scenes in Library); Remove only with the server, not on the kit's moves | So Its scenes in Library is always reachable |
| Films heading: the title, "2 references · 9 scenes", the search, Boards | The title, then the search (280 px) and a quiet **Boards**; the count shows only while searching ("1 of 2 films") | Prototype. Boards stays: it is the Library's way to them now they are off the sidebar |
| A film card: the picture contained in a box with a border, the length as `0:34.00`, the palette as a 3 px bar, ⋯ as a 28 px icon | The picture fills a 16:9 box (radius 10, a hairline that brightens on hover), the length as `0:34`, the title 14 px, the facts in one line, the palette as 12 px dots, ⋯ 24 px and only on hover or while its menu is open; the menu on the overlay surface | Prototype. A tall film is cropped to fill the box, as in the prototype; its page shows it whole |
| Film page heading: `Films / <title>`, the meta, the scene search (`renderFilm`) | A **‹ Films** crumb on its own row; the title (24 px), brand · scenes · length beside the film; the scene search moved to the **Scenes** heading, the count there only while searching | Prototype |
| The film as a `<video>` with the browser's controls, the description and actions beside it | Two columns (the film up to 720 px, what it is at the right). The picture is the player: click plays or pauses, a round play button at its foot, the length on it, double-click for full screen. The browser's controls are gone; volume follows the system | Prototype. Full screen kept with a double-click |
| The scene bar: 28 px, the scene IDs written on it, "Drag to scrub · click a scene to open it · shift-click copies a time" | 14 px, the role colours at 60 %, a 2 px playhead; under it the time (click to copy) and "Drag to scrub"; the rest of the hint is the bar's tooltip | Prototype. Click and shift-click do what they did |
| Palette as named chips (`.swatches`), the style signature folded under a summary line | **Palette** as 24 px colours (click copies), **Look** (the signature's layout, else its type), **Pace** (seconds a scene and bpm), **Moves** (the signature moves, to Moves) in a short list; **Style signature** folds out the rest (type, motion, camera, transitions, sound, category, voice, tempo notes, structure) | Prototype |
| Actions: Make one like this (volt), Make a profile (ghost); Copy prompt split, moment, ⋯ | The same, in the prototype's sizes: Make a profile from this film outlined; the second row quiet | Prototype |
| The film's scenes: a grid of cards with their captions | **Scenes** with "N, in film order. Open one to see how it moves." and its search; the cards as in the Library: the picture, details and buttons on hover | Prototype. Not masonry: a film's scenes share one shape |
| (none) | Not built: the prototype's "used in" line (which of your films borrow from this one) | The page has no cheap way to know it today; QUESTIONS.md |
| Make one like this sheet: the popover surface, 10 px option rows | The raised sheet, options as 12 px-radius cards with a filled radio, What is it about? as a field, Cancel and the one volt action as small buttons | Prototype |
| Library heading: **Video / Images / GIFs** segment, **All / Favourites / With notes / Your films** segment, Filter, Grid/List, card-size slider, Sort icon, **Add reference** (volt) (`app.js` `renderScenes`) | The title, then **Search the library** (280 px), **Filter**, **Sort** and **Add reference**, all quiet small buttons; Filter says **Filter · on** while anything is chosen | Prototype: one calm row, the volt kept for the one primary action of a view that has none here |
| The **Video / Images / GIFs** segment in the heading | **Filter > Media**: chips Video, Images, GIFs (several at once now, as the Filter's Media facet always allowed) | Moved into a menu: the prototype's Filter holds Media. Same filter (`ui.filters.media`) and address (`?media=`) |
| The **All / Favourites / With notes / Your films** segment and its counts | **Filter > Show**: the same four (Your films once there are rendered films); the counts went into nothing, a hover says what each holds | Moved into a menu: the prototype's Filter starts with Show. Same state and address (`?fav=1`, `?notes=1`, `?mine=1`); a chip under the heading says Show: Favourites while it is on |
| Filter popover: a search field, a list of facets at the left and a value list with counts at the right, Alt-click for "only this one" (`openFpop`, `paintFpop`) | One column of sections: Show, Media, Steal-worthy (Any, ★★ and up, ★★★), then every facet (role, world, motion, transition in, camera, type, subject, production, pace, energy, sound sync, film category, film) as chips, a long one showing its 12 most used values and **N more**; counts in each chip's tooltip | Prototype. Every filter is still there. The search inside Filter and Alt-click are gone (QUESTIONS.md) |
| Grid / List switch and the card-size slider in the heading | In the **Sort** menu, under the orders: **Show as** Grid or List, and **Card size**. <kbd>-</kbd>, <kbd>=</kbd> and pinch still size the cards | Moved into a menu: the prototype's Sort holds Card size. List is ours, kept beside it |
| Sort: an icon button with a plain menu of six orders | **Sort** with its name; the menu has the heading Sort, the six orders with a check, then the view and size | Prototype |
| The search: the sidebar's Search (⌘K) only, shown as a **Search** chip under the heading | **Search the library** in the heading searches as you type (the same `ui.q`, the same `?q=`); the sidebar's Search still opens ⌘K; no Search chip | Prototype |
| Filter chips under the heading: `Role hook ×`, margin −16 px | `Role: hook ×`, 26 px, the raised surface with a hairline, 16 px under the heading; **Clear all** | Prototype |
| A card's quick buttons: Favourite, Save to a collection, Add to board, Copy prompt | Save to a collection, Copy prompt, **⋯** | Prototype: two quick buttons and a menu |
| (none) | A card's **⋯**: Favourite / Unfavourite (F), Open the scene, Open its film (a reference film's page; Your films' beat opens the film in Build), Add to *board* (B) or Take it off *board*, Save this frame as a moment (K), Copy the exact time (T), then Make one like its film… | Favourite and Add to board moved into a menu; the rest is the scene page's, one click nearer. The prototype's **Use for scene N** needs a film being made beside the Library, which this app doesn't have |
| Hover: the title and the film and time, tags at the bottom only with captions always shown | The title, the film, time and length, and its tags (click to filter) over the picture; the quick buttons stay while the card's menu is open | Prototype |
| The Add references sheet: popover surface, 17 px title, a well with the links and the file row | The raised sheet, 15 px title, the links field, then a dashed place to drop files with Choose files and Add a folder in it; Name, Break it down and Add as before | Prototype (its look); every control kept. Its words are `imports.js`'s, not changed here |

## Your films (`#/build`)

| Today | Now | Why |
| --- | --- | --- |
| Heading "Build", search "Search films" (`build.js:188`) | Heading **Your films**, "Search your films" | Decided name |
| Explainer "Films in production" | "Every film you are making": one line, shown the first time | Decided: helpers first time, then out of the way |
| A raised panel per film: picture, name, status strip, "N beats", notes count, "rendered 2h ago" (`build.js:220-226`) | The picture, its name under it, and one facts line: **Building** (a pulsing dot, any scene `wip`), **N new since you looked** (scenes whose `changed` is after the film screen's `cr.fvSeen.<slug>`), **N notes open** (open pins plus beat review notes, as today's count), a lock and the number of locked scenes, and **times changed** when the render is out of step. With none of these: "N scenes · rendered 2h ago". The size and render are the line's hover title otherwise. Grid of 260 px cards (4 at 1440) | Decided: three facts instead of five statuses; spec 5. The five statuses stay in the data, the CLI and `film context` |
| Status strip per card (`build.js:124-127`) | Gone from the list (`strip()` removed) | Decided, as above |
| The Finder button on a card (`build.js:225`) | Same button, at the right of the facts line on hover | Unchanged behaviour |
| In other workspaces: the branch shown in the card's foot (`build.js:242`) | The workspace's name stays at the right of the title, with the branch in its title; the foot has the facts line like every card | Simplification: one line per card. Section kept (QUESTIONS.md 5) |
| `/api/productions` beats had no change time | Each beat carries `changed` (`film.py` `summaries`, already worked out per film by `production()`) | So the list can say "new since you looked" without a request per film |
| Search, `build.new` slot buttons, folders and their chips | Unchanged | |
| Two groups, Remotion and HyperFrames, each with an empty box when it has no film (`build.js:225`) | One grid with no heading when the project uses one engine; both headings only when it has films in both; folders as before | Clear simplification: an empty "HyperFrames 0" box beside a Remotion project said nothing |
| "No film in production yet... Start from a board" | "No film yet. Open a film in the Library and press Make one like this, or ask your AI" | Boards are off the sidebar; Make one like this is the way in |
| "times changed" on a card | "timing changed since the render" | Says what it means |
| Heading: title, then search (232 px), plug-in start buttons (`build.js` `starters`) | 26 px title; at its right a 264 px search, **Filter** and **New film** (the one volt button) | Prototype (`your-films.png`) |
| The prototype's **Everyone / Mine** and the person avatar on each card | Not built | Needs accounts, which the open-source app has no idea of. Logged in QUESTIONS.md |
| Folder chips above the grid (`Folders.chips`) | In **Filter**, under Folder (All, each folder, Shared, New folder); the same `cr.folder` choice Boards and Assets share. Folder headings stay | Prototype: one Filter button instead of a row of chips |
| Two engine groups when a project has films in both | One grid; **Filter**, Made with: Remotion or HyperFrames (shown only when both are used); the engine is in a card's hover title | Prototype: one grid |
| (none) | **Filter**, Show: All, Building, With notes | The facts line's two states worth finding, in the prototype's Show row |
| The `build.new` plug-in buttons in the heading | In the **New film** sheet, under "Other ways to start" | New film is the one way in; a plug-in's way sits beside the prompt |
| (none) | **New film** sheet: what it is about, the profile (`Profiles.pick`), a line to Films' Make one like this, then **Copy prompt** (`/make-film` or `/make-film-hf`, the profile's line, "brief, then a storyboard I say yes to") | The open-source app has no Home to start from; copying a prompt for the person's AI is what it can honestly do. Logged in QUESTIONS.md |
| A panel-less card with a hairline box, 14.5 px name, facts line with icons | The prototype's card: 16:9 picture with a 1 px inner line, duration bottom right (20 px, Inter tabular), 13.5 px name, 12.5 px facts in the tertiary colour with a dot per fact (pulsing amber for building, a ring for notes, volt ring for new, amber ring for timing), 4 a row, 28 px between rows | Prototype |
| **Building** only in the facts line | Also a **Building** pill at the picture's top left, and the facts line says "Your AI is working" | Prototype |
| The Finder button at the right of the facts line on hover | A white **⋯** on the picture's top right on hover: Open the film, Open in classic Build, Move to folder…, Show the render in Finder, Open the film's folder | Prototype: its card menu (`your-films-menu.png`), with what the engine can do (no rename, duplicate or delete exist) |
| In other workspaces: an open button at the right of the facts line | The same, as the white button on the picture | Same place as every card's ⋯ |

## The film screen (`#/build/<slug>`, new: `web/filmview.js`, `filmview.css`)

Today's Build page for a film (`build.js`) stays, whole, at `#/classic/<slug>` (the film's ⋯ menu and ⌘K: **Open in
classic Build**) while the new screen settles. Everything below is "today in classic Build, now on the film screen".

| Today (classic Build) | Now | Why |
| --- | --- | --- |
| Render left, reference right, under a "Storyboard"/"Compare" label (`build.js:527`) | The film large in the middle, the reference beside it whenever any scene borrows; one caption under the reference (film, scene, length, **Breakdown**, **Swap**, hide) | Decided layout. The pane stays for the whole film when any scene borrows, so the film never jumps in size; a scene that borrows nothing says so and offers **Borrow a scene** |
| Reference tabs by scene id (`build.js:1093`) | Tabs named by film and scene, each with an x to stop borrowing it; **Before** is a tab too | Decided: several refs as tabs |
| The storyboard card when a beat had no reference (`build.js:1105`) | Gone. "Scene N borrows nothing" and **Borrow a scene** | Decided: no storyboard card |
| The hardware transport: keys, Loop/Play-through slide switch, speed and volume knobs (`build.js:560-570`) | A slim row: play, the time (click for frames, Shift-click copies), the version, then speed and loop only while they're on, the reference, sound, full screen, ⋯, **Export** | Decided: hardware transport look gone from this screen. The kit (`hardware.css`, `hardware.js`, the specimen sheet) is untouched and still drives classic Build |
| Speed knob, volume knob, Loop beat / Play through (`build.js:563-570`) | **Controls** tab on the right: speed (0.25, 0.5, 1, 2), loop this scene, frame and second steps, the exact time with Copy, the reference in step or at its own pace, film and reference volume, the keys and **Change keys** | Decided: Controls |
| Compare with another render (X), swap compared (V) (`build.js:1074`, `keys.js:41,43`) | **Before** in the reference pane (B): the same moment of the scene in an older version, in step; **Pick a version** chooses which | Decided: Before in the ref pane. Compare of two arbitrary renders is Before with Pick a version |
| Tabs Beats, Notes, Script, Sound (`build.js:718-721`) | Rail foldouts: Words, Assets, Music, Profile, then Notes, Versions | Decided: the rail |
| Script tab: picture, on-screen words, voice-over per beat (`build.js:1270-1330`) | **Words** foldout: the words on screen and (when the film has any) what is spoken, per scene, saved as you type; "In the film:" and "Recorded:" when they differ. ⌘K **Copy the script as a table** | Decided: Script tab gone; its editing kept in Words |
| Beats tab: plan, references, frames, history per beat | Scene's ⋯ on the track (note, loop, borrow, versions, lock, copy time); **Versions** foldout's Scene tab: the same moment in each version | Merged. The plan lines go to the AI's context (`film context`), not the screen (decided) |
| Notes tab and notes list | **Notes** on the right (open notes, who is listening, **Copy notes prompt**) and the **Notes** foldout (Open / Done, done grouped by the version that fixed it, Reply, Reopen) | Decided |
| A note pinned to a time (N) | Click the picture: a note at that spot and moment, saved to the film at once; N for one at the playhead. Its number sits on the picture at its moment | Decided: exact place (film, scene, version, frame, spot) |
| Sound tab: lanes, takes, stems (`build.js:721`) | **Music** track under the film: the bed, its beats and bars, every cut with a mark (red when more than 80 ms off the beat); an Effects line only when the film has effects. **Music** foldout says tempo and which cuts miss. Takes and stems: classic Build's Sound tab, linked from the foldout | Decided: light sound check. The full Sound tab stays reachable (QUESTIONS.md) |
| Acts on the timeline (`build.js:927`) | Off screen; in `spliced film context` (section headers, plan lines) | Decided |
| Beat status buttons: To do, In progress, Review, Changes, Approved (`build.js:614`) | Shown as Building (a moving line), New since you looked (a dot until you watch it), Open notes (pins), and **Lock** (a lock; the scene menu locks and unlocks). All five statuses stay in the data and the CLI | Decided |
| Status strip on each film card in the list (`build.js:126`) | The facts line on Your films (see Your films above) | Decided: three facts, not five statuses |
| The docked card strip (`build.js:909`) | Gone | Decided |
| Timeline zoom (=, -, 0) (`build.js:649`, `:1707`) | The tracks always show the whole film | See QUESTIONS.md |
| Reference timed to the beat (S) (`keys.js:45`) | Controls: **In step** / **Own pace**; ⌘K | Same switch, no default key (S is the Library's collect key) |
| Reload (R) (`keys.js:51`) | The screen follows the film every 4 s; ⌘K **Reload the plan and renders** | |
| Keys: Build group (`keys.js:33-53`) | A **Film** group: Space, ← → scenes, Shift+← → and , . frames, ↑ ↓ speed, L, H, B, N, T, M, F, ⌘E. All rebindable in Settings | Decided: arrows by default, all rebindable. The Build group stays for classic Build |
| Auto / Manual and "No chat listening" (`build.js:450-470`) | Kept in the Notes tab's head (the dot and the gear). A plug-in that replaces Notes (a chat) takes them away there | Brief: gone in Pro, kept in the open-source app |

### The film screen's foldouts (phase 3)

| Today | Now | Why |
| --- | --- | --- |
| Assets for a film: the Assets view filtered to the film (`assets.js`) | **Assets** foldout: This film, its profile's, the house's, Uploads; search; All, Pictures, Video, Logos; drag one onto the picture to leave a note that uses it there; **Add** uploads to the film | Decided: assets beside the film |
| Music: the Sound tab (`build.js:721`) | **Music** foldout: the music in this film with its tempo, which cuts miss the beat, your project's other music (play it from the playhead, **Use** leaves a note); the whole sound is classic Build's Sound tab | Decided: light sound check (QUESTIONS.md 4, 9) |
| The film's profile: the Profiles view (`profiles.js`) | **Profile** foldout: the profile it is made in (switching leaves a note), logo, colours, type, its last rules with Forget, a new rule on Enter, All rules and Edit profile | Decided: the profile beside the film; a rule learned here is the same `profile learn` |
| Notes on a stretch of time: none (a note was one moment) | Drag across the ruler: a note from one time to another (`end` on the pin) | Decided: exact place |
| A note marked done stayed done | **Reopen** puts it back, waiting to be sent, and its thread keeps what was tried ("Reopened: not fixed by ... in v3"), which `film context` gives the AI as REOPENED | Decided |
| Copied time: `beat @ 0:07.20 (f216, 1.20s into the scene)` | `film / scene 2 "Title" @ 0:07.20 (f216, 1.20s into the scene) in v4` | Spec 9.7.2: the film and the version, so any AI finds it |

## Assets (`#/assets`, `web/assets.js`, styles in `web/collection.css`)

| Today | Now | Why |
| --- | --- | --- |
| Visuals / Sound switch with counts (`assets.js:112`) and a second row of kinds All, Stills, Clips with counts (`assets.js:122`) | One row at the top: **All, Stills, Clips, Sound**. Sound opens today's track list and player, with its own row under the head: All, Music, Voice, Effects (with their marks). Same addresses (`?view=sound`, `?kind=`) | Spec 6 (one kind row); no counts in tabs (spec 1) |
| "What made it" select (`assets.js:124`), film select (`assets.js:125`), Drafts checkbox (`assets.js:126`) | One **From** menu: Everywhere, each profile, each film, Uploads, Made for the films, Stock footage, then each maker present (Higgsfield, ElevenLabs, Made in code...), and **Show drafts** at its foot. The button names the choice. `?source=` and `?film=` work as before; `?profile=` is new | Spec 6 "From"; three controls in one menu. A film and a maker at once is still reachable by address (QUESTIONS.md) |
| One grid, or with folders a group per folder (`assets.js:145-149`), uniform 16:10 tiles with the name under each (`assets.js:162`) | Groups by where things come from: each profile's sources (the default first), each film's own files (its folder named beside it), each project folder's own files, then Uploads, Made for the films, Stock footage. Each folds (remembered, `cr.assetsFolded`) and shows about two rows, then **+N**. **Open profile** / **Open film** beside a group | Spec 6 groups |
| Tiles 16:10, name and source always under the picture | Tiles in their own shape in rows of one height; name, film and source on hover; a **⋯** on hover: Open, Copy the path, Open its film or profile | Spec 6 tiles; "most info on hover" as in the Library |
| A profile's files only on its page (Drafted from) | Also in Assets, as a group per profile; the lightbox says which profile and links to it | Spec 6 (each profile is a group) |
| **Upload** (white button, `assets.js:114`), its popover titled Upload (`assets.js:515`), ⌘K "Upload into a film's assets…" (`assets.js:562`) | **Add files** (quiet button), the same popover titled Add files, ⌘K "Add files to a film's assets…". Same drop on the page | Spec 6 names it; no volt on Assets (spec 6) |
| "In the films" heading with a count above the project's results when a search reaches the free libraries (`assets.js:143`) | Gone: the groups say where each result is; "From free libraries" stays under them, unchanged | No counts; the groups carry it |
| Lightbox: **Open in Build** (`assets.js:388`) | **Open the film** (same address: the film screen with its Assets foldout). A profile's file shows Profile with a link, no Used row | The word Build goes (brief) |
| Stacks, the frames page, Copy the path, the free-library search with Add and its author and licence, the sound list and player, keys | Unchanged (a stack tile keeps its shape and runs its frames on hover) | |

## Profiles (`#/profiles`, `web/profiles.js`, styles in `web/collection.css`)

| Today | Now | Why |
| --- | --- | --- |
| "N profiles" beside the heading (`profiles.js:487`) | Gone | No counts (spec 1) |
| **New profile** volt button opening the sheet on "From files" (`profiles.js:488-489`) | **New profile** quiet button with a menu: From files or a website…, From a film in the Library…, Blank. Each opens today's sheet on that way in | Spec 7 (ghost button with a menu); the volt is kept for Save |
| Card cover: the stage looping on every card, or three scenes (`profiles.js:512-514`) | The profile's name in its typeface on its first colour, still; the stage plays only while the pointer is on the card. Three scenes as before | Calmer list; spec 7 cards |
| Card body: name, about line, dots, font, "N scenes", "N rules" (`profiles.js:506-508`) | Name and badges, dots and font, "N rules learned" (or "No rules yet"). The about line and the scene count are in the card's tooltip and on the page | Spec 7 card; nothing lost, one hover away |
| "In other workspaces" with a count (`profiles.js:518`) | Same heading, no count | No counts |
| Page: a hero (stage left; name, about, palette, typefaces right) (`profiles.js:628-634`), then ask bar, scenes, motion, own words (`:643`), rules (`:645`), drafted from | Name in the heading (click to change), the about line under it; then **Look** (stage, palette, typefaces) beside **Rules learned** and **In its own words**; then the ask bar, scenes, motion, drafted from | Spec 7: the look and its learned rules side by side |
| Rules: a numbered list, "from X", an x always shown, Add rule button (`profiles.js:827`, `:647`) | One rule a line with where it came from and its date under it, **Forget this rule** on hover; an **Add a rule** field, Enter adds (the Add rule button stays) | Spec 7 rows. Rules stay in the profile (`profile learn/forget`, unchanged) |
| **Ask your AI** volt (`profiles.js:637`) | Same button, quiet | One volt per screen at most (spec 1); on this page the switch already carries volt |
| Explainer: "its page has Start a profile" (`explain.js:51`) | "its page has Make a profile from this film" | The film page's decided name |

## Make a profile from this film (`Profiles.create(film)`)

| Today | Now | Why |
| --- | --- | --- |
| The film page's **Start a profile** (`app.js:2042`, `:2058`) opened the New profile sheet on "From a film", then went to the new profile's page (`profiles.js:448`, `:464`) | `Profiles.create(film)` opens its own sheet: **Make a profile from <film>**: Name (Like <brand>), the film's colours (click one to drop it), its type and moves as read, one line on what comes along, Cancel and **Save profile**. Saving stays on the film and toasts "Saved: <name>. Use it from any film's Profile panel." with **Open**. A film with no breakdown still gets the old sheet | Spec 4.6. Same server call (`op: new, from_film`); a dropped colour is taken out with `op: set` |
