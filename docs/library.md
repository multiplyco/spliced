---
title: The Library
description: Every scene from the films you have added, and the pictures and clips you uploaded. Browse, filter, and borrow.
section: app
order: 1
clip: Find it
---

The Library holds every scene from your reference films, next to the images, GIFs and clips you uploaded. It is where you look for a move and decide what to borrow.

## Browse

- Move the pointer across a card to run through the scene.
- Click a card to open it. It plays just that scene, and says what is on screen, how it moves and how to recreate it.
- Press **+** on a card to borrow it for your board, the heart to keep it as a favourite, and the pictures button to save it to a [collection](#collections).
- <kbd>-</kbd> and <kbd>=</kbd> make the cards smaller and bigger.

The Library makes only the cards near the window, so thousands of scenes open as quickly as a few hundred.

## Filter and sort

**Filter**, or <kbd>F</kbd>, narrows the Library by any tag. Tags come from the project's own fixed list in `library/TAXONOMY.md`, so scenes from different films can be found together: every `mask-reveal`, every `typewriter`.

Sort by **Best first**, **Newest first** or **Oldest first** (when the film or the upload came into the library), **Film order**, **Shortest** or **Longest**. **All**, **Favourites** and **With notes** show everything, only your favourites, or only the scenes you left a note on.

## A scene, open

A scene is written as `film/s05`: the fifth scene of that film.

Under its title is a box for a note of your own: what you would steal from the scene, and what you would change. <kbd>N</kbd> puts the caret in it, and it saves as you type. A scene with a note gets a mark on its card, **With notes** finds it, and the note goes into the brief you copy, so your AI reads your take along with the breakdown.

With a scene open:

| Key | What it does |
| --- | --- |
| <kbd>↓</kbd> or <kbd>]</kbd>, <kbd>↑</kbd> or <kbd>[</kbd> | Next scene, previous scene |
| <kbd>Space</kbd> | Play or pause |
| <kbd>,</kbd> and <kbd>.</kbd> | Back and forward one frame |
| <kbd>←</kbd> and <kbd>→</kbd> | Back and forward one second. With <kbd>Shift</kbd>, a tenth |
| <kbd>F</kbd> | Favourite |
| <kbd>K</kbd> | Save the frame as a moment |
| <kbd>B</kbd> | Add the scene to the current board |
| <kbd>S</kbd> | Save the scene to a collection |
| <kbd>N</kbd> | Write a note on the scene |
| <kbd>C</kbd> | Copy the brief, to paste into your AI |
| <kbd>T</kbd> | Copy the time with the scene's ID |

## Films, Moves, Styles and Moments

Library in the sidebar folds out into more ways into the same library (the arrow beside it folds them away again):

| View | What it shows |
| --- | --- |
| Films | Each reference film as a whole: its video, its look and its signature moves |
| Moves | The named pieces of motion the films are known for, with the scenes that show them. **From the film kit** shows the kit's own moves, each as a scene you can borrow like any other |
| Styles | What the films do, grouped into looks, pace and moves, from `library/STYLES.md` |
| Moments | The exact frames you saved with <kbd>K</kbd> |

## Collections

A collection is a set of scenes you gather because they share a look, a client or a mood, like a mood board. **Collections** sits under Library in the sidebar and folds out into your collections; a scene can be in as many as you like.

- **+** beside **Collections** starts one.
- On a card, the pictures button saves the scene to a collection, or makes a new one. You can also drag the card onto a collection in the sidebar, or press <kbd>S</kbd> with the scene open.
- A moment's card has the same button, to save that exact frame.
- A collection opens as the Library with only its scenes, newest first, so filters and sorting work the same. **⋯** beside its name copies it for your AI, renames it or deletes it. Deleting a collection leaves its scenes in the Library.

**Copy for your AI** hands the collection over as the look to aim for: your AI reads it with `spliced board collection "<name>"`.

## Recreate a whole film

A reference film's page has **Copy build brief**: one prompt for your AI to rebuild the whole film as closely as it can. It holds the whole breakdown, every scene with its timing, what is on screen, how it moves and how to recreate it, and the film's palette, type, tempo and signature moves. It asks for a study, not a restyle: the same scenes in the same order and length, in the film's own look. Your AI starts it as a board of every scene and a film from that board, so [Build](build.md) plays each beat beside the scene it recreates. In a project whose films are made with HyperFrames, the brief asks for a HyperFrames film written as code, started with `spliced film kit <film> --board "<board>"`, and Build pairs its beats with the scenes the same way.

## Remove a film

A reference film you no longer want can go, with all its scenes. In **Films**, hover the film and press **⋯** beside its title (or the same button on the film's page), then **Remove from library…**.

A sheet says what goes and where the film is still used, before anything happens:

- **What goes**: the film's file in `reference/`, its scenes with their stills, its breakdown and notes, its line in `library/references.tsv`, and the import that brought it in. A file kept anywhere else in the project stays where it is.
- **Still used**: the boards whose beats borrow its scenes, the films in [Build](build.md) whose plan names them, your moments, favourites and notes on them, the profiles started from it, and `library/STYLES.md` when it names the film.

Press **Remove film** and its scenes leave the Library at once, in every open tab. Boards, films and moments are not changed: a board shows a borrowed scene as missing, and a moment says it is not in the library. `library/STYLES.md` is yours to edit by hand.

Nothing is deleted for good. Spliced moves everything it took to `.cache/removed/<film>-<time>/`, and **Undo** on the message that follows, or `spliced reference restore <film>`, puts it all back where it was, so the boards and films that used it find their scenes again. Delete that folder to free the space.

```bash
spliced reference remove launch-film --dry-run    # what would go, and where it is still used
spliced reference remove launch-film              # the same, then asks
spliced reference restore launch-film             # put it back
```

Your AI can do it too, with the person's yes: `spliced reference remove <film> --yes`, or the `reference_remove` tool, which only looks until it is called with `confirm`.

## From the command line

```bash
spliced board find "slot reel"                    # search the library
spliced board find "headline" --tag motion=typewriter --film launch
spliced board scene launch-film/s05               # one scene's breakdown
spliced board review launch-film/s05 --fav        # favourite it
spliced board moment launch-film/s12 0:42.51 "the whip"   # save a moment
spliced board collections                         # the collections, and how many scenes each holds
spliced board collection "Soft product shots"     # one collection's scenes, each with what it shows
spliced board collect "Soft product shots" launch-film/s05   # save a scene to one (made if there is none)
spliced board new "Study: launch" --from-film launch-film # a board of every scene of one film, in order
```
