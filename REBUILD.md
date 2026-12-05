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
