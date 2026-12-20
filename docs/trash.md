---
title: The trash
description: What you delete can be put back. Where deleted films, storyboards, collections and uploads go, how to restore one, and how to empty the trash.
section: app
order: 11
---

What you delete in Spliced goes to your project's trash first: a film, a storyboard, a collection, an upload, a reference film, a profile or a skill. Nothing leaves it by itself.

Cutting a scene from a storyboard, deleting a note or taking a scene out of a collection is an edit, and doesn't go to the trash.

## Put something back

- **Undo**, on the message after you delete something.
- **Settings**, **Trash**: everything that was deleted, newest first, with its size, when and by whom. **Restore** puts it back where it was. <kbd>⌘K</kbd>, **Trash** opens it.

A film comes back with its storyboard, its renders, its versions and its places in your collections, moments and favourites.

A restore that can't be finished, because the disk is full or a folder is locked, loses nothing: Spliced says what went wrong, and restoring again carries on from there.

Restoring never writes over anything. If you have made something of the same name since:

- A storyboard or a collection comes back beside the new one, as "Launch (restored)".
- A film, a reference film, an upload, a profile or a skill stays in the trash, and Spliced says what is in the way. Move or delete the new one, then restore.

## Empty it

**Empty trash…**, at the foot of the list, deletes everything in it for good and frees the space. It asks first, and it can't be undone. Your AI can look in the trash and put things back, but can't empty it.

## In a terminal

```bash
spliced trash                     # what is in it, and how big it is
spliced trash restore launch      # put one back, by its name or its id
spliced trash empty               # delete it all for good: it asks at your keyboard
```

## Where it is

`.trash/` in your project's folder, one folder for each thing. Git leaves it out, so it stays on your computer and isn't shared. `git clean -fdx`, or deleting the project's folder, takes the trash with it.

What you delete in a git worktree is kept in the main checkout's trash, so it is still there when the worktree is removed: the project's other checkouts list it then. Until then each one lists what was deleted in it. One limit: while the main checkout doesn't have the project, because you started it on a branch that isn't merged yet, the worktree keeps its trash in its own folder, and removing the worktree takes it along. Once the main checkout has the project, Spliced moves it there the next time you open the trash in the worktree.

If your films are in a folder you linked to another disk, only you delete and restore them there: in the app, or in your own terminal.

A film you deleted before Spliced had its own trash went to the Mac's Trash, and is still there.
