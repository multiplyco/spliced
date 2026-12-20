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

`.trash/` in your project's folder, one folder for each thing. Git leaves it out, so it stays on your computer and isn't shared. A git worktree has a trash of its own, which goes when the worktree is removed. A film you deleted before Spliced had its own trash went to the Mac's Trash, and is still there.
