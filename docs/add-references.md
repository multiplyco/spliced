---
title: Add references
description: Bring films into the library from a link, a file, or a whole folder you already have.
section: app
order: 2
clip: Paste a link
---

A reference is a film you like, added to the library to study and borrow from. Spliced downloads it and runs the machine pass. Reading it is your AI's work.

> Only add films you have the right to download, and keep to the terms of the site they come from. See [Safety and responsibility](responsibility.md).

## From a link

Press **Add reference** in the app and paste a link. Pasting a link anywhere in the app, or into <kbd>⌘K</kbd>, queues it too. From a terminal:

```bash
spliced reference add "<link>"
spliced reference add "<link>" --slug brand-what     # choose its name yourself
spliced reference status                              # every film: analysed? broken down?
spliced reference remove <slug>                       # take one out again (see The Library)
```

Links are downloaded with `yt-dlp` into `reference/`, at up to 1080p. A slug is the film's permanent ID once scenes are borrowed from it, so pick a good one. `spliced reference rename <old> <new>` changes it, and [Remove a film](library.md#remove-a-film) takes one out.

`yt-dlp` can have settings files of its own. Spliced has it ignore them all, in the project's folder and in your own settings. If your downloads need a proxy, set it for your computer (or in `HTTPS_PROXY`), not there.

A link needs `yt-dlp` and `ffmpeg` on this machine. When one is missing, the import stops before it starts and says so in a sentence, with the command that gets it here (`brew install yt-dlp` on a Mac with Homebrew, `uv tool install yt-dlp` without); run it, then press **Retry**. The same goes for `uv`, which every import runs with. [Setup](setup.md) shows the same command.

### Links that need a sign-in

Some sites, Reddit among them, only show a video to a signed-in account. By default Spliced doesn't sign in anywhere, and the import says the link needs a sign-in. Then you have two ways in:

- Save the video yourself and bring it in from a folder (below).
- Let Spliced use your browser's sign-in. In **Settings**, **Links**, pick the browser you are signed in with and confirm. From a terminal it explains what it does and asks you first; with no one at the keyboard to ask, as when your AI runs it, it refuses.

```bash
spliced reference cookies             # on or off?
spliced reference cookies chrome      # turn it on (asks you first)
spliced reference cookies off         # turn it off
```

What it does: a link is always tried without a sign-in first. Only when the site answers that it needs one does `yt-dlp` read that browser's cookies on this machine and download the video as you, so the site sees your account. Nothing is sent to Spliced, saved in the project or shown to your AI. The choice is kept for you on this machine, for every project, in `~/.config/spliced/settings.json`, never in `spliced.json`. Your computer may ask to let it read the browser's saved logins (Chrome and the like), and Safari needs Full Disk Access for the app that runs Spliced.

Turn it off with **Off** in **Settings**, **Links**, or `spliced reference cookies off`.

## Pictures, GIFs and clips

Drop files anywhere in the app, or paste an image. They become uploaded references, shown in the Library as `uploads/<id>`, and can be favourited, noted and borrowed like any scene.

```bash
spliced uploads add <file-or-image-url> --title "..." --tags "a, b"
spliced uploads list
```

## A folder you already have

In the Add references sheet, **Add a folder** takes a folder's path, looks inside and tells you what is there before anything happens: how many pictures and GIFs, how many videos. Then one button brings it in.

- Pictures and GIFs become uploaded references.
- Videos up to 15 seconds become clips: one moment to borrow.
- Longer videos become films, cut into scenes like a link you paste.

Files are copied into the project, so nothing breaks when the folder moves, and your own folder is left exactly as it was. Each thing comes in once. Spliced tells files apart by what they hold, not by their names, so running it again on the same folder only takes what is new.

```bash
spliced import ~/Movies/references          # look only: what is in there
spliced import ~/Movies/references --go     # bring it in
```

Looking, copying and cutting films into shots happen on your machine and cost nothing. Describing and tagging them is your AI's work, and waits until you ask for it.

## What happens next

Each import is a job in a queue. The Add references sheet lists your recent imports, and **Hide history** puts the finished ones out of sight. A film that is downloaded and analysed waits as "needs your AI", with **Copy for your AI** beside it; while something waits, <kbd>⌘K</kbd> offers the same. [Imports and breakdowns](imports.md) says how that hand-over works.
