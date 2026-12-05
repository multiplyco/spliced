# QUESTIONS: kept as it is, because I wasn't sure (SPL-94)

Each is something I left as today's behaviour, or reachable as today, instead of deciding for you. The first line
is my recommendation.

1. **Classic Build at `#/classic/<slug>`.** Recommend: keep it one release as a fallback (⋯ menu and ⌘K: Open in
   classic Build), then remove it with `build.js`'s film page once nobody misses anything. It is how nothing is lost
   while the new screen settles: the full Sound tab with takes and stems, the timeline zoom, the beat-by-beat plan.

2. **Boards.** Recommend: keep them out of the sidebar as decided, reachable by ⌘K (Go to Boards), a board's own
   address, and the film that came from one. Commands, data and MCP tools are unchanged. Open: should the Library's
   film page offer "Start a board" next to Make one like this, or is Make one like this enough?

3. **Timeline zoom.** Recommend: none on the film screen (the tracks show the whole film; Shift-click and the Controls
   tab give the exact frame). If you work on films over a minute, I'd add ⌘-scroll zoom on the tracks.

4. **The full Sound view (lanes, takes, stems, separate).** Recommend: keep it in classic Build until the Music
   foldout grows takes; the film screen only has the light sound check the brief asks for.

5. **"In other workspaces" on Your films** (films being made in other Conductor worktrees). Recommend: keep, as a
   quiet section at the end of the list.

6. **Auto / Manual notes in the open-source app.** Recommend: keep (the gear in the Notes tab's head). The brief
   removes them in Pro, where the chat is the AI listening; without Pro, "an AI picks up notes as you add them" is
   still how `film watch` works.

7. **A person's reply on a note.** Recommend: the answer goes on the note (its thread) and the note waits to be sent
   again, so the next Copy notes prompt carries it. Today replies were the AI's only.

8. **Hardware sounds** (Settings, Control sounds). Recommend: leave the setting; it only applies to classic Build and
   the specimen sheet now. Remove with classic Build.

9. **Listen to one track (music, voice or effects alone).** Recommend: not on the film screen. A render is one mixed
   sound, so the app can't take the music out of it; the Controls tab sets the film's volume and the reference's.
   Classic Build's Sound tab plays stems where a film has them.

10. **Restore an older version.** Recommend: not a button. Versions shows every render and **Before** plays any of them
    beside the film; going back is a note ("make scene 2 like v3 again"), so the AI does it and the plan stays right.
    A button that swapped files would leave the plan saying the newer thing.

11. **Switch the profile, Use a piece of music, Use an asset.** Recommend: as today, through the AI. Each leaves a note
    on the film ("Make this film in Acme house", "Use bed.mp3 as the music", "Use plate.png here"), sent with the next
    notes prompt. The film's code is the AI's; the app doesn't rewrite it.
