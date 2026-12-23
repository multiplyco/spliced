---
title: The trash
description: What you delete can be put back, and your AI asks before it deletes. Where deleted things go, how to restore one, and how to empty the trash.
section: app
order: 11
---

What you delete in Spliced goes to your project's trash first: a film, a storyboard, a collection, an upload, a reference film, a profile or a skill. Nothing leaves it by itself.

Cutting a scene from a storyboard, deleting a note or taking a scene out of a collection is an edit, and doesn't go to the trash.

## Your AI asks first

When your AI wants to delete something, nothing happens until you say so. A card in Spliced lists every thing it asked for, with one answer for all of it:

- **Move to trash** moves what the card lists there.
- **Keep them** leaves everything as it is. Your AI is told you said no.

"Delete everything" is one card with the whole list, and each thing on it says when your AI asked. A question you don't answer goes away after an hour. It is about the thing as it was when your AI asked: if you have deleted it or made it again since, the question doesn't apply to the new one. If Spliced isn't open, the card is there when you open it, within that hour.

It works the same for every AI, whether it runs a `spliced` command or uses Spliced's tools, and for a script or a scheduled job of your own: those delete nothing, end without an error, and say so in what they print. Your own **Delete** buttons work as before, and a delete you type in your own terminal asks you there. No option and no setting answers for you.

This covers what an AI deletes through Spliced. An AI that can run any command on your computer can still remove, move or empty files without Spliced. Keep your project in git, or in a backup.

## If an edit empties a list

Your storyboards and collections are in one file, `library/state.json`, and the list of uploads is in another. If an edit, by an AI, a program or you, takes some of them out, Spliced keeps what was lost in the trash as one thing, such as "3 storyboards, as before an edit". It notices while it is open, and when it starts. **Restore** puts them back.

## If a plug-in replaces a file

A [plug-in](plugins.md) that replaces a file or settings of yours can keep yours in the trash first. The list calls it a replaced file, or replaced settings. **Restore** swaps the two: yours goes back, and what was there goes to the trash, so **Undo** swaps them again. If the plug-in is gone, or the place isn't its own any more, it stays in the trash, and Spliced says which folder the kept file is in.

These are swapped one at a time. If something else is being kept or put back at that moment, or the trash is on a disk that can't lock a file, Spliced says so and nothing changes.

## Put something back

- **Undo**, on the message after you delete something.
- **Settings**, **Trash**: everything that was deleted, newest first, with its size, when and by whom. **Restore** puts it back where it was. <kbd>⌘K</kbd>, **Trash** opens it.

A film comes back with its storyboard, its renders, its versions and its places in your collections, moments and favourites.

A restore that can't be finished, because the disk is full or a folder is locked, loses nothing: Spliced says what went wrong, and restoring again carries on from there.

Restoring never writes over anything you would lose. If you have made something of the same name since:

- A storyboard or a collection comes back beside the new one, as "Launch (restored)".
- A film, a reference film, an upload, a profile or a skill stays in the trash, and Spliced says what is in the way. Move or delete the new one, then restore.

## Empty it

Nothing leaves the trash by itself, so it grows until you empty it. Each thing in it takes as much room as its files did, and a file a plug-in replaced takes as much each time it is kept, up to 500 MB. The list shows the size of each, and of all of it.

**Empty trash…**, at the foot of the list, deletes everything in it for good and frees the space. It asks first, and it can't be undone. Your AI can look in the trash and put things back. If it wants to empty it, you get a card, like for any other delete.

## In a terminal

```bash
spliced delete film:launch "board:Spring ideas"   # delete several things at once: asks you first
spliced delete                    # what waits for your answer, and what you said last
spliced trash                     # what is in it, and how big it is
spliced trash restore launch      # put one back, by its name or its id
spliced trash empty               # delete it all for good: it asks at your keyboard
```

## Where it is

`.trash/` in your project's folder, one folder for each thing. Git leaves it out, so it stays on your computer and isn't shared. `git clean -fdx`, or deleting the project's folder, takes the trash with it.

What you delete in a git worktree is kept in the main checkout's trash, so it is still there when the worktree is removed: the project's other checkouts list it then. Until then each one lists what was deleted in it. One limit: while the main checkout doesn't have the project, because you started it on a branch that isn't merged yet, the worktree keeps its trash in its own folder, and removing the worktree takes it along. Once the main checkout has the project, Spliced moves it there the next time you open the trash in the worktree.

If your films are in a folder you linked to another disk, only you delete and restore them there: in the app, or in your own terminal. Anything else in a linked folder you delete yourself, in that folder.

A thing goes back only to the folder it was deleted from. If that folder is now a link to somewhere else, Spliced says so and puts nothing there.

A film you deleted before Spliced had its own trash went to the Mac's Trash, and is still there.
