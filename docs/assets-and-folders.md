---
title: Assets and folders
description: Every still, clip and sound your films use, and a way to sort your work by kind of video or by client.
section: app
order: 6
---

## Assets

Assets lists every still, clip and sound across your films and profiles, with what made each one and whether it is used.

Pictures and video are grouped by where they come from: each [profile](profiles.md) (what it was drafted from, the default profile first), then **Films**, with each film's own files under its name, then **Uploads**, **Made for the films** (generated, rendered in Blender, or made in code) and **Stock footage**. Each group shows two rows; **+** and the number shows the rest. Click a group's name to fold it, and Assets remembers. **Open profile** beside a profile's group takes you to it, and a film's name opens the film with its assets beside it.

Every tile keeps its own shape, and each row fills the width. Point at a tile for its name, where it is used and where it comes from; a clip plays, and its length shows in its corner. Click one to open it with everything known about it: the prompt, the model, the author and licence, the file. Its **⋯** copies the path or opens its film or profile.

The row at the top picks **All**, **Pictures**, **Video** or **Sound**. **From** narrows it to one place: a profile, a film, Uploads, Made for the films, Stock footage, or what made it (Higgsfield, ElevenLabs and the like). **Show drafts**, at the foot of the same menu, adds placeholders and raw takes.

**Add files** adds your own pictures, clips and sounds from this computer; you can also drop them anywhere on Assets. They belong to the project, not to a film: they are kept in its `assets/uploads/` folder and show under **Uploads**, marked for a moment when they come in. A file with a name that is already there is kept beside the first, with a number. A sound is filed as music or an effect by its name or its length ([Sound](sound.md#add-your-own-music-and-sound-effects)).

To use one in a film, open the film: pictures and clips are in its Assets foldout under **Project assets**, and sounds are in Music. Assets then says which films use it.

The search also looks in free footage libraries. **Add** pulls a clip or photo into a film and writes down its author and licence, so you can see later where it came from.

### Sounds

**Sound** turns Assets into a list in three parts, **Music**, **Effects** and **Voice**, with a player at the foot of the page. Each row has its waveform, where the sound is used and what made it, and its length; click a row to play it, and click the waveform of the one playing to jump in it. The player steps back and forward, shows how far in you are (drag the bar to move), loops the one sound or plays on through the list, and copies the path. With a sound picked:

| Key | What it does |
| --- | --- |
| <kbd>Space</kbd> | Play or pause |
| <kbd>↓</kbd> or <kbd>]</kbd>, <kbd>↑</kbd> or <kbd>[</kbd> | Next sound, previous sound |
| <kbd>←</kbd> and <kbd>→</kbd> | Back and forward five seconds. With <kbd>Shift</kbd>, one |
| <kbd>L</kbd> | Loop the sound, or play through the list |

### Stacks

When a render lands as numbered frames (`f_0001.png`, `f_0002.png` and so on), Assets shows them as one stack: the middle frame, how many there are, and the frames running under your pointer as you move across it. Click a stack to see every frame. Each is still its own file, and the arrow keys step from one to the next.

**Copy the path** gives the frames' path with `#` for the number, to hand to your AI.

## Folders

Sort your work into folders, one per kind of video or one per client. Studio groups films by folder, and Assets says each film's folder beside its name. **Filter** in Studio, and a row of folder names on Assets, show one folder or everything. The choice stays the same as you move between the two.

- Make your first folder from an open film's ⋯ menu: **Move to folder…**, then **New folder…**. After that, Studio's **Filter** and the **+** on Assets make more. A folder is a real folder inside your project.
- Move a film with **Move to folder…**, in its ⋯ menu.
- A new film made while a folder is picked goes into it.
- A film's renders go into its folder's `renders/`, so you find them where you expect them.
- Pictures, clips and sounds you put straight into a folder show under it in Assets.

Everything not in a folder is **Shared**. The Library is never sorted: every folder borrows from all of it.

```bash
spliced folders                              # each folder, with its films and boards
spliced folders add branding-videos --name "Branding videos"
spliced film move launch branding-videos     # its renders move with it
spliced board folder "Launch" branding-videos
spliced folders remove branding-videos       # stop sorting into it; nothing is moved or deleted
```

Your AI follows the same folders: opened inside one, it starts its films and boards there.
