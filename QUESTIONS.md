# QUESTIONS: kept as it is, because I wasn't sure (SPL-94)

Each is something I left as today's behaviour, or reachable as today, instead of deciding for you. The first line
is my recommendation.

Items 1 to 27 were answered on 7 December and are marked; the answer wins where it differs from the recommendation.
Items 28 to 46 are still open.

**Third round, 7 December (the old film page's remaining features, for simplicity).** Kept, tucked away: timeline zoom,
listening to one track, the out-of-date chip, Copy a prompt for this scene, Move to folder, sound notes on a cut or
effect, Loop this stretch, bar and beat in the copied time, the Voice row. Removed from the app (the data, commands and
API stay): partial-render hatching, stills on hover, section labels and Go to section, About this scene and Copy the
plan, the Music foldout's sections, bed plan, takes, Analyse again and Separate voice and music, the film's message in
its menu, and Open the board it came from. Where an item above says otherwise, this wins.

1. [Answered 7 Dec: keep classic Build for now (answered with the Boards question). Not removed.] **Classic Build at `#/classic/<slug>`.** Recommend: keep it one release as a fallback (⋯ menu and ⌘K: Open in
   classic Build), then remove it with `build.js`'s film page once nobody misses anything. It is how nothing is lost
   while the new screen settles: the full Sound tab with takes and stems, the timeline zoom, the beat-by-beat plan.

2. [Answered 7 Dec: keep classic Build for now; Boards should later fold into a new empty film. Needs a prototype first, not built.] **Boards.** Recommend: keep them out of the sidebar as decided, reachable by ⌘K (Go to Boards), a board's own
   address, and the film that came from one. Commands, data and MCP tools are unchanged. Open: should the Library's
   film page offer "Start a board" next to Make one like this, or is Make one like this enough?

3. [Answered 7 Dec: changed: keep timeline zoom, to hone in on a scene. Built (2564df8).] **Timeline zoom.** Recommend: none on the film screen (the tracks show the whole film; Shift-click and the Controls
   tab give the exact frame). If you work on films over a minute, I'd add ⌘-scroll zoom on the tracks.

4. [Answered 7 Dec: changed: the prototype's sound UI is the standard; more control only if needed.] **The full Sound view (lanes, takes, stems, separate).** Recommend: keep it in classic Build until the Music
   foldout grows takes; the film screen only has the light sound check the brief asks for.

5. [Answered 7 Dec: as recommended.] **"In other workspaces" on Your films** (films being made in other Conductor worktrees). Recommend: keep, as a
   quiet section at the end of the list.

6. [Answered 7 Dec: as recommended.] **Auto / Manual notes in the open-source app.** Recommend: keep (the gear in the Notes tab's head). The brief
   removes them in Pro, where the chat is the AI listening; without Pro, "an AI picks up notes as you add them" is
   still how `film watch` works.

7. [Answered 7 Dec: as recommended.] **A person's reply on a note.** Recommend: the answer goes on the note (its thread) and the note waits to be sent
   again, so the next Copy notes prompt carries it. Today replies were the AI's only.

8. [Answered 7 Dec: as recommended.] **Hardware sounds** (Settings, Control sounds). Recommend: leave the setting; it only applies to classic Build and
   the specimen sheet now. Remove with classic Build.

9. [Answered 7 Dec: changed: yes, listen to one track. Built (e4b0c53).] **Listen to one track (music, voice or effects alone).** Recommend: not on the film screen. A render is one mixed
   sound, so the app can't take the music out of it; the Controls tab sets the film's volume and the reference's.
   Classic Build's Sound tab plays stems where a film has them.

10. [Answered 7 Dec: changed: a button that sends the prompt to the AI. Built (6b7e86a).] **Restore an older version.** Recommend: not a button. Versions shows every render and **Before** plays any of them
    beside the film; going back is a note ("make scene 2 like v3 again"), so the AI does it and the plan stays right.
    A button that swapped files would leave the plan saying the newer thing.

11. [Answered 7 Dec: as recommended.] **Switch the profile, Use a piece of music, Use an asset.** Recommend: as today, through the AI. Each leaves a note
    on the film ("Make this film in Acme house", "Use bed.mp3 as the music", "Use plate.png here"), sent with the next
    notes prompt. The film's code is the AI's; the app doesn't rewrite it.

12. [Answered 7 Dec: as recommended. Was already so.] **A Library card's "Add to board" (+).** Recommend: take it off the card's hover and leave it to the open scene's
   button and B, now that Boards are off the sidebar; a card then has Favourite, Save to a collection and Copy
   prompt, as the spec draws it. Kept for now, because it is the quickest way to borrow a scene into a board.

13. [Answered 7 Dec: as recommended.] **The film page's layout.** The three actions moved from the heading into the column beside the film (spec 4.4),
    under the description; the palette, the style signature and the scene bar are as they were. Recommend: keep. The
    spec's Look / Pace / Moves rows and the "Used in" line (films that follow it) are not built: they would need new
    data on the page.

14. [Answered 7 Dec: as recommended.] **"What is it about?" in Make one like this.** Recommend: keep it for a rebuild, off for a study (a study takes the
    film's own words too). With no plug-in it adds one line to the copied prompt; a plug-in gets it as `about`
    (with the reference's `title` beside it, which the slot's first description did not name).

15. [Answered 7 Dec: as recommended: actions hidden on the kit's moves page. Built (43a7d66).] **Make one like this on the kit's moves** (`#/film/system-moves`). Kept, as Copy build brief and Start a profile
    were there before. Recommend: hide the three actions on that page; the kit's moves are not a film to remake.

16. [Answered 7 Dec: as recommended: the menu always. Built (43a7d66).] **The Films grid's ⋯ without a server.** Today it shows only when Spliced's server runs (static pages could
    only remove films, which needs it). Kept. Recommend: show it always now that it also makes and copies.

17. [Answered 7 Dec: as recommended.] **Your films with nothing going on** says "N scenes · rendered 2h ago"; with any fact, those move to the line's
    hover title. Recommend: keep, to hold the card to one calm line. The spec's person avatar and "Exported Tuesday"
    are not built: Spliced does not record who changed a film or when it was exported.

18. [Answered 7 Dec: as recommended.] **Assets: a film and a maker at once.** Recommend: one choice in From is enough. Today two selects let you pick a
   film and a maker together; From picks one, and the address still takes both (`#/assets?film=demo&source=higgsfield`,
   the button then reads "demo, Higgsfield").

19. [Answered 7 Dec: as recommended.] **Assets: groups by folder.** Recommend: groups by where things come from, as built. Today, with folders and none
    picked, Assets grouped by folder; now each film's group names its folder, a folder's own files are their own group,
    and the folder chips still filter. If you sort by client a lot, grouping films under their folder could come back.

20. [Answered 7 Dec: as recommended.] **Assets: "Show where it is used" and "Delete…" on a tile's ⋯ (spec 6).** Not built: the engine doesn't know which
    scene uses a file (only whether the film names it) and has no delete for assets. The ⋯ has Open, Copy the path and
    Open its film or profile. "Use in scene N" needs a film open beside Assets, which only the film screen's foldout has.

21. [Answered 7 Dec: as recommended: moved into the Assets helper. Built (43a7d66).] **Assets: the footnote** ("Prompts, models and credits show when the film's assets.json records them. Files come
    from..."). Kept, quietly, at the foot. Recommend: move it into the Assets explainer and drop it from the page.

22. [Answered 7 Dec: as recommended.] **Profile page: "In its own words" as Always and Never lines (spec 7).** Kept as today's free text (PROFILE.md),
    since your AI reads and writes it as prose. Recommend: keep, and let the AI keep Always/Never headings in it.

23. [Answered 7 Dec: as recommended: copy the hex from the swatch's hover. Built (43a7d66).] **Profile palette: click copies (spec 7).** Kept today's: click a swatch to change the colour, its name below.
    Recommend: keep editing on click; copying a hex is one more control we can add to the swatch's hover if wanted.

24. [Answered 7 Dec: as recommended.] **Make a profile from this film: Moves.** Shown as read, not droppable (the spec draws them as chips without saying).
    Their scenes come along as the scenes that show the look and can be taken out on the profile's page.

25. [Answered 7 Dec: as recommended.] **Make a profile from this film: where you land.** Built as the spec says: you stay on the film, with **Open** in the
    toast. Today it opened the new profile's page. Recommend the spec's way: the next step is usually back to the film.

26. [Answered 7 Dec: as recommended: ⌘, opens the page's Settings, with a Mac app section. Built (43a7d66); not yet tried in a built app.] **⌘ , in the Mac app.** The page's person menu shows Settings ⌘ , (as the prototype does), but in the Mac app the
    menu bar's Settings… (⌘ ,) opens the app's own small settings window (engine, reopen, command line tool), so the
    page never sees the key there. Recommend: the Mac menu's Settings… opens the page's Settings, with the app's own
    settings as a section in it.

27. [Answered 7 Dec: as recommended: check the title row in a fresh Mac build. Not done yet.] **The title row's height in the Mac app.** It is 44 px everywhere; in the app the traffic lights are moved down
    to sit centred on it (`placeLights`). I built it but did not open it on this Mac (it would have put a window on your
    screen and the test project in your recent list). Recommend: open a project in a fresh build and check the
    lights line up with the tabs; if AppKit moves them back somewhere, it is one more delegate call.

28. **Assets: a Logos kind (the prototype's All, Pictures, Video, Logos, Sound).** Not built: nothing in Spliced knows
    which picture is a logo. Recommend: leave it out until the digest (`spliced profile digest`) marks logos, then add
    it as a kind that reads that mark.

29. **Assets: "Use in scene N" on a tile, and dragging a tile onto a film (the prototype's hover).** Not possible from
    Assets, which has no film open beside it; the film screen's Assets foldout is where it belongs. Recommend: build it
    there.

30. **Sound: the waveform.** The prototype draws a made-up wave; ours is the file's own, decoded in the browser (two at
    a time, cached while the page is open). A long library decodes slowly the first time. Recommend: keep the real
    one; if it is too slow on big projects, have the server write the peaks once beside each sound.

31. **Sound: previous and next in the player.** The prototype's bar has play, the name, the time and the bar; ours keeps
    ⏮ and ⏭ (and the ↑/↓ keys) because stepping through a list of effects is how people audition them. Recommend: keep.

32. **The REBUILD.md wording.** The brief asked for the founder's name in each row's Why; `tests/test_guard.py` refuses a
    person's name in a tracked file, so every row says "the founder's design pass". Recommend: keep it that way.

33. **A profile's page: the Default switch moved into the ⋯ menu** ("Make it the default" / "Stop being the default"),
    with a **Default** badge beside the name. The prototype has no switch. Recommend: keep; making a profile the
    default is rare, and the badge still says which one is.

34. **A profile's page: In its own words.** PROFILE.md stays free text. When it is only a few lines with an Always and a
    Never list, it reads as the prototype's two columns (click to write); any other shape shows the text field.
    Recommend: have the drafting prompt (`importer.py`) write Always and Never as lists, so more profiles read as
    columns.

35. **Profile cards: the logo as cover.** A card shows a source picture whose name has "logo" in it; otherwise the
    name in its typeface, as before. The prototype assumes every profile has a logo. Recommend: let the digest mark
    the logo it found and use that; the file name is the stand-in until then.

36. **A profile's page: the stage under Look.** The prototype shows the logo there; ours keeps the stage that plays the
    look (the name in its typeface, its palette, its motion), since it is how the motion settings below are previewed.
    Recommend: keep the stage, and put the logo on it once logos are known (35).

37. **Settings is a page, not a dialog.** The prototype opens Settings as a sheet over whatever view is open; ours keeps
    the `#/settings` page (a tab, a place in history, ⌘K and the person menu go there) and draws the sheet's panel on
    it: the nav of sections, one section, rows as cards. Recommend: keep the page, since a dialog can't be a tab or be
    linked to a section, and Pro's Account section slots in as one more nav item.

38. **Your films: Everyone / Mine and the person on each card (fidelity pass).** Not built: they need accounts, and the
    open-source app has none. Recommend: a plug-in point later (`SP.who` already draws a person on a reference film's
    card), not in the engine.

39. **Your films: what New film does with no Home.** Built as a small sheet: what the film is about, the profile, then
    **Copy prompt** for the person's AI (`/make-film` or `/make-film-hf`), with a line pointing at Films' Make one like
    this and any plug-in's `build.new` buttons under "Other ways to start". Recommend: keep; a plug-in with a Home (Pro)
    can take the button over later through the same slot.

40. **Your films: what Filter holds.** Show (All, Building, With notes), Made with (only when a project uses both
    engines) and Folder (only when it has folders; the same choice as Boards and Assets). Not kept between visits except
    the folder, as before. Recommend: keep it this small.

41. **Library Filter: the search inside it and Alt-click.** Answered by the 2026-12-06 rule (nothing that works is
    dropped): both are back inside the prototype's Filter. A field at its top finds a tag in any group (each found
    chip names its group), and Alt-click keeps only that tag; the foot says so and has **Clear all**.

42. **Library: the counts on Show and Media.** Back, by the same rule: every chip and Show's Favourites, With notes
    and Your films carry their count in a quiet number, as today's segments did.

43. **Library card ⋯: Use for scene N.** The prototype's quick buttons start with **Use for scene N**, for a film being
    made beside the Library. This app has no such film on the Library page, so it is left out. Recommend: when the film
    screen's scene picker opens the Library, pass the scene and show it there.

44. **Add reference: its words.** The sheet now looks like the prototype's, but its copy is still `imports.js`'s ("Add
    references" and a three-line lead), which this pass doesn't own. Recommend: "Add a reference" and the prototype's
    one line, "Films, images, GIFs and clips. Spliced cuts films into scenes.", with the folder and name options as
    they are.

45. **A film's page: "used in".** The prototype ends the facts with which of your films borrow from this one ("Acme
    launch follows it scene by scene"). Not built in this pass: the remove sheet already asks the server what uses a
    film (`GET /api/references/<film>`). Recommend: the page asks the same once and shows the films in that answer.

46. **A film's page: the browser's video controls are gone.** The picture plays and pauses on a click, a double-click
    fills the screen, and the scene bar scrubs; there is no volume slider. Recommend: keep, as the prototype; add a
    mute button on the picture if anyone misses it.
