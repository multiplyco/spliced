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
