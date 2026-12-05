---
title: Build
description: Films in production. Your latest render on one side, the scene each beat borrows from on the other.
section: app
order: 4
clip: Build view
---

Each film in Build started from a board. Open one to see it next to what it borrows from, beat by beat.

## Your films

**Your films**, at the top of the sidebar, lists every film you are making, newest first. Hover a film's picture and it plays a few seconds of three of its beats. Under its name is what is going on in it:

- **Building**: your AI is working on a scene.
- **New since you looked**: scenes that changed since you last watched them in the film.
- **Notes open**: notes no one has dealt with yet.
- A lock and a number: how many scenes you have locked.

With none of these, it says how many scenes the film has and when it was last rendered (hover the line for that, and the render's file, when there is more to say). **Search your films** finds a film by its name, a beat or a note.

## Your film beside its references

On the left is your latest render. On the right is the scene the current beat borrows, playing alongside so you can compare. A render is a video file made from the film as it stands, and each new one gets a version number.

A HyperFrames film plays live from its code until it has a render, and **Live** in the render picker under the film's name shows it that way again. See [Watch it live before it is rendered](rendering.md#watch-it-live-before-it-is-rendered).

Under the film, the beat bar shows every beat in order. Below it are the film's tabs: Beats, Notes, Script, Sound and Assets.

## Export

**Export**, at the right of the film's header, saves the render on screen as a file: in the Mac app it goes into your Downloads folder and is shown in Finder; in a browser it downloads. With no render on screen (none yet, or the live preview), Export renders the whole film first, at full size, and the button shows how far it has come; you can keep working meanwhile. <kbd>⌘E</kbd> does the same.

## Play through, or loop a beat

Build plays the film through, and the beat bar follows the playhead. **Loop beat** (<kbd>L</kbd>) plays the selected beat over and over instead, and <kbd>L</kbd> again goes back to playing through.

You hear the render's own sound. To hear the film's parts one by one, choose **Stems** in the [Sound](sound.md) tab.

## Zoom in on the timeline

A ruler under the beat bar marks the time. Zoom with the magnifying glasses under the bar, with <kbd>=</kbd> and <kbd>-</kbd>, or with a pinch or <kbd>⌘</kbd>-scroll on the bar, which zooms where the pointer is. <kbd>0</kbd> shows the whole film again. Scroll sideways to move along, or drag the thin strip under the ruler, which shows where you are in the film.

The closer you go, the finer the ruler: seconds, half seconds, then single frames with their numbers. While the film plays, the view follows the playhead. The Sound tab's lanes share the same view.

## Leave a note

Pause on a frame and press <kbd>N</kbd> to pin a note right there. Your AI picks the notes up, fixes them and renders again. Feedback you give your AI in the chat lands in the same place.

**Copy notes prompt** copies every open note as one prompt to paste into a chat with your AI.

Notes on the sound (an effect, the music, the voice or the mix) are listed in the Notes tab too, with the frame notes, in film order, each marked SFX, Music, Voice or Mix.

Every note shows when it was added, a reply shows when it came, and a done note shows when it was closed and what changed. **Hide done notes**, at the right under the beat bar, takes the done ones off the bar and leaves the open ones. Nothing is deleted: done notes stay in the Notes tab.

## Statuses

Every beat has a status.

| Status | What it means |
| --- | --- |
| `todo` | Not started |
| `wip` | Being built |
| `review` | Rendered, and waiting for you |
| `changes` | You left notes |
| `approved` | You are happy with it: the scene is locked |

Your AI sets the first three as it works. You set `changes` and `approved`.

An approved scene is locked: it is yours. A note you leave on it keeps it locked, and your AI reads LOCKED on it in `spliced film status` and `spliced film context`, so it asks you before changing it. Locking is yours: your AI's Spliced tools refuse to lock or unlock a scene. Setting any other status unlocks it.

## Keys in Build

| Key | What it does |
| --- | --- |
| <kbd>↓</kbd> or <kbd>]</kbd>, <kbd>↑</kbd> or <kbd>[</kbd> | Next beat, previous beat |
| <kbd>Space</kbd> | Play or pause |
| <kbd>,</kbd> and <kbd>.</kbd> | Back and forward one frame |
| <kbd>←</kbd> and <kbd>→</kbd> | Back and forward one second. With <kbd>Shift</kbd>, a tenth |
| <kbd>N</kbd> | Pin a note to the frame |
| <kbd>X</kbd> | Compare with another render, and <kbd>V</kbd> swaps the two |
| <kbd>H</kbd> | Show or hide the reference beside the render |
| <kbd>L</kbd> | Loop the beat, or play through |
| <kbd>=</kbd> and <kbd>-</kbd> | Zoom the timeline in and out. <kbd>0</kbd> shows the whole film |
| <kbd>S</kbd> | Time the reference to the beat |
| <kbd>M</kbd> | Sound on or off |
| <kbd>F</kbd> | Full screen |
| <kbd>R</kbd> | Reload the plan and the renders |
| <kbd>⌘E</kbd> | Export: save the film as a file |
| <kbd>T</kbd> | Copy the time with the beat |

Turning the sound on brings the volume knob back up if it was all the way down.

## Folders and workspaces

Build groups films by [folder](assets-and-folders.md), and the filter above shows one folder or everything. A film being made in another git worktree (a Conductor workspace, say) or in your main project folder is listed under **In other workspaces** until its branch is merged; its open button takes you there. See [Render and review](rendering.md).
