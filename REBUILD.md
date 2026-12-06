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
| The **All / Favourites / With notes / Your films** segment and its counts | **Filter > Show**: the same four (Your films once there are rendered films); with their counts (back with the 2026-12-06 rule), a hover says what each holds | Moved into a menu: the prototype's Filter starts with Show. Same state and address (`?fav=1`, `?notes=1`, `?mine=1`); a chip under the heading says Show: Favourites while it is on |
| Filter popover: a search field, a list of facets at the left and a value list with counts at the right, Alt-click for "only this one" (`openFpop`, `paintFpop`) | One column of sections: Show, Media, Steal-worthy (Any, ★★ and up, ★★★), then every facet (role, world, motion, transition in, camera, type, subject, production, pace, energy, sound sync, film category, film) as chips, a long one showing its 12 most used values and **N more**; counts in each chip's tooltip | Prototype. Every filter is still there; the search, Alt-click and the counts came back with the 2026-12-06 rule (below) |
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
| *Design pass* | | |
| Kinds **All, Stills, Clips, Sound** in a filled segment | **All, Pictures, Video, Sound** in the prototype's outlined segment (24 px buttons, the one picked raised). Same addresses (`?kind=still`, `?kind=clip`) | Matches the prototype (the founder's design pass); its simpler words |
| Search placeholder "Search assets and free libraries" / "Search sounds"; 260 px field | "Search"; 200 px, 34 px high, on the surface colour. What it searches (and whether it reaches the free libraries) is in its title | Matches the prototype (the founder's design pass) |
| **Add files** as a quiet icon button; From with a 1 px border | Add files as the prototype's ghost button; From as its picker (30 px, inset line, "From" in the quiet colour) | Matches the prototype (the founder's design pass) |
| A group per film ("Demo film · a film", **Open film** at its right) | One **Films** group, "what each film uses"; each film under its name (the name is the link that opened the film; its folder beside it), films side by side while they fit | Matches the prototype (the founder's design pass). The fold of a film's group is now the fold of Films (`cr.assetsFolded` holds `films`) |
| Group subtitles "the default profile: what it was drafted from", "your own files, in each film's uploads/", ... | "your default profile", "read from acme.com and 2 files" (from the profile's sources), "files you added", "generated, rendered in Blender, or made in code", "free photos and clips, with author and licence" | Matches the prototype (the founder's design pass): shorter, and a profile says what it was read from |
| Rows of 150 px tiles that grow to fill (pictures cropped), about two rows by count | Justified rows at 132 px (118 px inside Films): every tile keeps its picture's exact shape and a full row meets the right edge, the row's height giving a little; two rows, the second ending in **+N** (`assets.js` `justify`) | Matches the prototype (the founder's design pass) |
| Tile: 10 px corners and no ring, an unused file dimmed, a clip's round play badge, the stack's pill | 8 px corners with the prototype's inner ring (brighter on hover); not dimmed (the hover says "Not used yet"); a clip's length in a small tag in its corner (measured from the file), the stack's frames in the same tag; tags give way to the name on hover; **⋯** a 24 px dark square | Matches the prototype (the founder's design pass). Unused is said in words instead of by fading |
| Hover: name, then "film · source · not used" | Name; where it is used ("Used in Demo film", "Not used yet"); where it comes from and what made it. A narrow tile (a phone screen) shows only its name, three lines at most | Matches the prototype (the founder's design pass) |
| Sound: a table (#, cover drawn from the data, title and kind, Film, Made with, length) with its own row of kinds (All, Music, Voice, Effects) | Sections **Music**, **Effects**, **Voice**; a row: play, name, its real waveform (decoded from the file, two at a time, lit as it plays; click it to jump), "Used in …" or "Not used yet" with what made it, length, and Copy the path on hover. No covers, no column heads, no kinds row (`?kind=music` still narrows it; clicking Sound again shows all) | Matches the prototype (the founder's design pass). The kinds became the sections |
| The player: a floating card at the foot of the list (cover, name, ⏮ ▶ ⏭, a waveform scrubber, Play through / Loop, Copy the path) | A bar across the foot of the page (60 px, surface, a line above): ⏮ ▶ ⏭, name, kind and where it is used, time, a thin bar to drag, length, **Loop** as one toggle (on: loops the sound; off: plays on through the list), Copy the path. With nothing picked it says how to start | Matches the prototype (the founder's design pass). Play through and Loop were two buttons; they are one toggle, L still switches |
| The footnote "Prompts, models and credits show when the film's assets.json records them. Files come from …" | Gone from the page; the lightbox still says "No prompt recorded for this file" where one is missing | Matches the prototype (the founder's design pass); QUESTIONS.md 21 recommended moving it off the page |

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
| *Design pass: the list and New profile* | | |
| "Profiles" alone, the button at its right | 26 px heading with a line under it ("The looks your films are made in. Each keeps its colours, type, motion and the rules your AI learned."), **New profile** as the prototype's ghost button | Matches the prototype (the founder's design pass) |
| Cards in an auto grid, 1 px border, the cover the name in its typeface on its first colour | Three columns, gap 20, an inner ring, padding 10/10/14, 14 px corners. The cover is the profile's logo when its sources hold one (a file named like `*logo*`), else its name in its typeface on its colours, larger (34 px). The look still plays on hover | Matches the prototype (the founder's design pass). The logo is found by file name (QUESTIONS.md) |
| Body: Default as a volt-less chip, dots with a ring, the font named in its own face | **Default** as the prototype's small boxed badge; 12 px round swatches, each titled with its colour; the font named in plain type at the right; "N rules learned" | Matches the prototype (the founder's design pass) |
| A drop zone ("Drop a brand book, logo or screenshots here") and a footnote under the cards | Gone while there are profiles; dropping files or a link anywhere on Profiles still drafts one. With no profiles the drop zone stays as the empty state | Matches the prototype (the founder's design pass); the page itself takes the drop |
| Menu: "From files or a website…", "From a film in the Library…", "Blank" | "From a site or files…", "From a film in the Library…", "Blank…", each with its icon; the sheet's first way is named the same | Matches the prototype's words (the founder's design pass); Blank kept (the prototype has no Blank) |
| *Design pass: a profile's page* | | |
| Heading "Profiles / <name>" at 22 px, the about line as a field under the heading | A crumb **‹ Profiles** above; the name alone at 26 px (still click to change it) with a **Default** badge beside it when it is the default; the about line under it at 13.5 px in the quiet colour (still click to change it) | Matches the prototype (the founder's design pass) |
| **Default profile** switch (volt) in the heading | **Moved into the ⋯ menu**: "Make it the default" / "Stop being the default", beside Remove profile. The badge says which one is | Matches the prototype (the founder's design pass), which has no switch; nothing lost, one click further (QUESTIONS.md) |
| **Copy for your AI** as a bordered button; ⋯ as an icon button | Both ghost buttons | Matches the prototype (the founder's design pass) |
| Look and the rules in two equal columns, gap 40 | 380 px for Look, the rest for the words and rules, gap 48 | Matches the prototype (the founder's design pass) |
| "Palette" and "Typefaces" labels; swatches 68 px tiles with the name in a strip | No labels; swatches 52 × 38 with 8 px corners and the name under each in 11 px; the × on hover at the corner; **+** a dashed 52 × 38 box; **From its scenes** a small quiet link under them | Matches the prototype (the founder's design pass). Changing, renaming, adding and taking out a colour are as before |
| Typefaces as two cards (Aa, role, name, where from, a chevron) | A row each: the face in itself (headlines 17 px, text 13 px), its role at the right; where it comes from in the row's title. Click opens the same typeface picker | Matches the prototype (the founder's design pass) |
| Rules learned first, then In its own words as a bordered textarea, each with a line of explanation under its heading | **In its own words** first, then **Rules learned**. The explanations moved into the headings' titles. A text that is a few lines with an Always and a Never list reads as those two lists side by side (click to write); any other text is a quiet, borderless field | Matches the prototype (the founder's design pass). PROFILE.md stays free text (QUESTIONS.md) |
| Add a rule: "Add a rule, in a sentence: never bounce the logo" with an **Add rule** button always shown | "Add a rule. For example: never centre the logo" in the prototype's 38 px field; **Add** shows once something is typed; Return adds as before | Matches the prototype (the founder's design pass) |
| The ask bar with a message icon and a bordered button | Same bar on the surface colour with the prototype's inset line, a sparkles icon and a ghost **Ask your AI** | Matches the prototype's inputs (the founder's design pass); the prototype has no ask bar, so it keeps its place under the top |
| "Scenes that show the look" with "A mood board your AI looks at before building…" under it | **Scenes pinned to its look**, "Your AI looks at these before it builds in <name>." beside the heading, **Add scenes** at the right. A scene's page pinning it is in the button's title | Matches the prototype (the founder's design pass) |
| Motion and Drafted from: heading, then the explanation under it | The same heading style as Scenes pinned: the line beside the heading. Motion's controls are as before | Matches the prototype's section heads (the founder's design pass); the prototype has neither section |

## Make a profile from this film (`Profiles.create(film)`)

| Today | Now | Why |
| --- | --- | --- |
| The film page's **Start a profile** (`app.js:2042`, `:2058`) opened the New profile sheet on "From a film", then went to the new profile's page (`profiles.js:448`, `:464`) | `Profiles.create(film)` opens its own sheet: **Make a profile from <film>**: Name (Like <brand>), the film's colours (click one to drop it), its type and moves as read, one line on what comes along, Cancel and **Save profile**. Saving stays on the film and toasts "Saved: <name>. Use it from any film's Profile panel." with **Open**. A film with no breakdown still gets the old sheet | Spec 4.6. Same server call (`op: new, from_film`); a dropped colour is taken out with `op: set` |
| *Design pass* | | |
| A centred sheet on the surface colour with a line under its title and above its buttons, 540 px | The prototype's sheet: 520 px, raised, 16 px corners, 20 px inside, no lines; it sits near the top of the window, as the prototype's do | Matches the prototype (the founder's design pass) |
| Rows of an 84 px label and the value, labels at the top; the name field bordered at 36 px | Rows of a 72 px label and the value, centred on each other; the name in the prototype's 34 px field (an inset line on the page colour) | Matches the prototype (the founder's design pass) |
| Swatches 32 px with an outer ring; a dropped one at 35% with a line across; the hint under them | 30 px with 7 px corners and an inner ring; a dropped one at 22% with the line; the hint beside them at 12 px in the quietest colour | Matches the prototype (the founder's design pass) |
| Moves as bordered 26 px tags | Moves as the prototype's 28 px chips | Matches the prototype (the founder's design pass) |
| "Its pace, its moves and the scenes that show them come along, written into the profile's own words for your AI. You can change everything after." | "The rest comes from the film's breakdown: its pace, the scenes that show its moves, and its own words." (the longer line is its title) | The prototype's shorter note, in words true of what the server does: the prototype says "Your AI fills in the rest", but no AI is asked; `from_film` writes it |

## The design pass (the owner's review: match the prototype on every decided screen)

### The shell (`web/shell.css`, new; `app.js`, `index.html`, `keys.js`, `mac/Sources/Spliced/ProjectWindow.swift`)

| Today | Now | Why |
| --- | --- | --- |
| The tab strip ran right of the sidebar, 40 px (`style.css:2051`) | One title row across the whole window, 44 px; the sidebar starts under it | The review: a taller top bar with room for the tabs, as in the prototype |
| In the Mac app the traffic lights sat over the sidebar's top strip (`style.css:2092`) | The traffic lights are at the start of the title row, centred on it (`placeLights`); the page leaves them 84 px | The review: the tabs sit beside the traffic lights, as in the prototype |
| The fixed "Show the sidebar" button over the page when the sidebar is folded (`app.js:1111`) | The same button at the start of the title row, before Recently viewed | Prototype |
| A tab showed its view's icon | A film's tab (yours or the Library's) and a scene's tab show a frame of it; other views keep their icon | The review: tabs show a thumbnail of the film |
| Close (x) on every tab on hover | x only on the tab you are in; middle-click still closes any | Prototype |
| A line between Back/Forward and the tabs: none | A short divider | Prototype |
| Sidebar 252 px, logo alone | 232 px; the logo, and under it the person's team and plan when a plug-in gives one (`SP.person` detail) | Prototype |
| Search's key: / | Shows ⌘K (both still open it) | Prototype |
| Your films' icon: a list | A film | Prototype |
| A collection in the sidebar: an icon | A still of its first scene | Prototype |
| What's new and Share feedback sat above the foot with no line; "New" pill | A line above them; a small volt dot when there is something new | The review: the divider above What's new and Share feedback, as in the prototype |
| The person row: avatar, name and "Settings and appearance" | Avatar, name, chevrons on one line | Prototype |
| Person menu: head "This project", Settings, Appearance with text-only Dark / Light / System, Keyboard shortcuts, Welcome | Head with the name and the team and plan (Pro) or the Spliced version, Settings with ⌘ ,, Appearance with one segmented control with icons, Keyboard shortcuts with ?, Welcome, then a plug-in's rows (Pro's Sign out) | The decided menu |
| No key for Settings | ⌘ , opens Settings (rebindable; in the Mac app the menu's ⌘ , opens the app's own settings) | The prototype's menu shows it |

### The film screen (`web/filmview.js`, `filmview.css`; `app.js` for the sidebar and the title row's end; `keys.js`)

| Today | Now | Why |
| --- | --- | --- |
| The sidebar stayed open on a film | It folds as a film opens and comes back as it closes, as the person left it (`onFilmScreen` in `app.js`); hover the edge or the title row's button to open it meanwhile | Prototype: the film gets the whole window |
| Film and reference as two equal panes in a grid (`.fv-stage` two `1fr` columns) | The film large, the reference beside it at 0.47 of its height, both sized by `layoutStage` from the stage (the film keeps 560 wide before the reference gives way; a reference under 140 wide isn't shown); a vertical film is sized by its own aspect | The review: the film large, the reference smaller, in the prototype's proportions |
| The transport was a full-width bar between the stage and the tracks | Right under the film, as wide as it: play, the time (its length in grey), the version chip, then what is on, the reference, sound, full screen, ⋯ | The review: the transport right under the film |
| Export at the end of the transport | **Export ⌘E** at the right end of the title row while a film is open, with the right column's button beside it (`#tabs-view`, a place a view fills, kept across tab redraws) | Prototype |
| The right column's hide button in its head, and a floating button to bring it back | The title row's button shows and hides it; <kbd>⌘J</kbd> too (`fvSide`, rebindable) | Prototype |
| Tracks: a thin strip under the transport (rows 34/24/24 px), labels in 11 px | A block across the foot, 304 px on the surface colour under a line, running under the foldout and the stage: ruler 22, notes 14, Scenes 46, Words 38, Music 64 (Effects 22), 8 px apart, 76 px labels with the prototype's icons and "Aa" | The review: the tracks as a block with the prototype's row heights |
| Clips touched; the selected one had a white outline | A pixel apart; selected is the overlay colour with a quiet outline, its words selected with it; a changed scene's number in a volt ring | Prototype |
| Words as plain cells with a line between | A clip per scene that has words; none for one without | Prototype |
| Music: a bar with beat ticks, cuts as full-height bars (red when they miss) | The name over the music's own waveform (from the sound check's peaks); each cut a short mark at the top, amber with a dot when it misses the beat | Prototype |
| Note dots in volt; the playhead all volt | Notes as small dots in the text colour (hollow once sent), ranges as thin bars; the playhead a pale line with the volt head | Prototype |
| Rail 64 px, items 56 wide | 56 px, items 48 by 54, "Aa" for Words, Music's audio-lines icon, Assets' images icon | Prototype |
| Foldout 300 px, head 48 with a line under it | 280 px, head 50 with none; the right column narrows to 320 while one is open (384 otherwise) | Prototype |
| Words foldout: every scene as an open card with a hint above | A line per scene (number, words, name, time); the scene you are on opens with its fields and character count, the hint at the foot | Prototype |
| Assets foldout: plain search, a hint, 16:10 tiles with the name under, an Add tile | Search with its icon, **Add** in the head, 3:2 tiles with the name on the picture, the prototype's group heads; the Add tile only while this film has none | Prototype |
| Controls: compact speed buttons, flat steps, volt switches, wide sliders, the whole key list | Sections under lines, a full-width speed control, outlined steps, neutral switches with their key, the time in a well with **Copy** and its key, thin sliders, and one line of the main keys (every key in its tooltip) with **Change them in Settings** | Prototype |
| Note cards on the card colour; "Waiting to send" in amber | On the raised colour; "Waiting to send" in grey, "Partly done" in amber | Prototype |

### Settings (`app.js` `renderSettings`, `settingsNav`; `web/shell.css`; `docs/search-and-settings.md`)

| Today | Now | Why |
| --- | --- | --- |
| One long page of ten sections, each a heading in small capitals over rows split by lines | A panel with a nav of sections at its left and one section beside it, the choice kept in the address (`#/settings?sec=keys`); Help and the film screen's **Change them in Settings** open Keyboard shortcuts | Prototype: Settings as a nav of sections |
| Ten sections: Workspace, Spliced, This machine, Service keys, Links, Usage analytics, Appearance, Library, Build, Keyboard shortcuts | Seven: Workspace, Appearance (theme, grain, hover play, card details, control sounds, panel sizes), Keyboard shortcuts, Service keys, Links, Usage analytics, Help (Setup, Welcome, Glossary, explainers, the version and Check for updates) | Prototype: Appearance, Keyboard shortcuts and Help; Library's and Build's single settings are how the app looks and sounds |
| Rows as lines across the page | Rows as cards (the title, a line under it, the control at the right) on the app's colour inside the raised panel | Prototype |
| On and Off as a two-button control | A neutral switch (the text colour when on), for grain, hover play and control sounds | Prototype |
| Theme as words | Dark, Light and System with their icons | Prototype |

### Nothing that works is lost (the 2026-12-06 rule; coverage.json)

| Today | Now | Why |
| --- | --- | --- |
| The design pass's Filter dropped its search field, Alt-click for only this one, and the counts | All three back inside the prototype's Filter: a field at its top finds a tag in any group, Alt-click keeps only that tag (said in the foot, beside **Clear all**), every chip and Show's choices carry a quiet count | The rule: nothing that works is dropped because the prototype didn't draw it |
