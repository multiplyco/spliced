---
title: New film
description: An empty film you lay out scene by scene, before anything is built. What happens, the words on screen and the scenes it borrows.
section: app
order: 3
clip: Board it
---

**New film**, in [Studio](build.md), opens an empty film. It looks like any film on its screen, with nothing in it yet: the list on the left, the picture in the middle, the tracks below and your AI on the right.

![An empty film: Add a scene on the Scenes track, and a box on the right to describe the film](images/new-film.jpg)

## Lay it out

![A new film laid out scene by scene, each borrowing a scene from the Library, then Build the film](../spliced/web/explainers/new.mp4)

- **Add a scene** on the Scenes track. In the middle, say what happens in it and, if you like, the words on screen.
- **Borrow from the Library** shows how a scene should look and move. The scene it borrows plays no part in the timing; it sits beside yours to compare.
- **A whole film**, in the same window, lays yours out like a film you like: one scene for each of its scenes, each borrowing it.
- A scene's **⋯** duplicates it, moves it earlier or later, or deletes it.
- **Profile**, in the list on the left, picks the [look](profiles.md) the film is made in.
- The **⋯** under the picture borrows a whole film, names the film, copies the storyboard or deletes it.

There is no timing yet: every scene is the same width, and your AI times them when it builds.

Or describe the film in the box on the right and press **Copy prompt**. Paste it to your AI, and the scenes appear as it writes them.

## Build the film

**Build the film**, at the top right, makes the film from your scenes, opens it, and copies a prompt for your AI to build the first version. The scenes stay as the film's plan.

A storyboard you haven't built is in Studio, marked **Not built**.

## From the command line

A storyboard is kept as a board, in `library/state.json`, so your AI works on the same one with these commands. With the app open, a change appears at once.

```bash
spliced board boards                                   # list them
spliced board show "Launch"                            # one, as a script
spliced board new "Launch" --profile soft --length 40
spliced board add "Launch" --note "The inbox opens" --copy "Too much to read"
spliced board add "Launch" launch-film/s05 --beat hook # borrowing a scene
spliced board edit "Launch" 3 --copy "New words"
spliced board mv "Launch" 3 1                          # move scene 3 to the top
spliced board rm "Launch" 3
spliced board show-in-app "Launch"                     # point the open app at it
```

<kbd>⌘K</kbd> has **Export all storyboards and reviews**, one file to keep or move, and **Import storyboards and reviews from an export** to bring it back.

## Git worktrees

A project in git can have several checkouts: your main project folder and its git worktrees (each Conductor workspace is one). Each keeps its own storyboards, and its branch carries them home when it is merged.

Studio shows the others' under **In other workspaces**. Opening one copies it into this workspace; the other workspace's stays as it is.

```bash
spliced board bring "Launch"                            # copy it here now
spliced board bring "Launch" --from lisbon --replace    # take that workspace's copy over this one's
```

`spliced film new <film> --board "Launch"` finds a board in another workspace too, and brings it here beside the film.
