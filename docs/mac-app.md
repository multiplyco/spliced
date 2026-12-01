---
title: The Mac app
description: A native window per project, with the engine inside it. Nothing to install first, and no terminal.
section: app
order: 9
---

Spliced for Mac is a window around the same Spliced you know from the browser. Everything Spliced needs to run is inside the app or fetched by it: the engine and uv are inside, it runs with your own Python 3.10 or newer if there is one and otherwise has uv fetch one, and it gets what renders films itself the first time it opens.

![The Spliced start window: recent projects, New project and Open a project](images/mac-app.jpg)

## Get it

Download `Spliced-<version>.dmg` from the [latest release](https://github.com/multiplyco/spliced/releases/latest) and drag Spliced to Applications. It runs on Apple silicon and Intel.

A copy that is not signed and notarised (a release made before the signing certificate was added) is refused by macOS the first time: allow it under **System Settings, Privacy & Security**.

## The first time it opens

**Getting Spliced ready** shows what Spliced fetches, one step at a time: Python (only if the Mac has none), Node.js 22, HyperFrames, the Chrome it renders films with, and `ffmpeg` (only if the Mac has none). Node.js comes from nodejs.org and is checked against the checksums nodejs.org publishes. Everything goes into Spliced's own folder, `~/Library/Application Support/Spliced`, and nothing else on the Mac changes: no Homebrew, no change to your terminal's settings, no password. It takes a minute or two on a fast connection.

If a step fails, the window says why. **Try Again** starts again from that step; **Not Now** opens Spliced without it, and films won't render until it is there. The app checks again each time it opens, and **Spliced, Get Spliced Ready** runs it whenever you like. It is the same as `spliced runtime install`: see [Install](install.md#spliceds-own-tools).

## Projects as windows

- The start window lists your recent projects, opens a folder that is already a project, or makes a new one. A new project gets the rest of `spliced setup` as it opens: your AI's skills and tools, and HyperFrames ready to render its films.
- Each project opens in its own window, and the projects open when you quit open again at launch.
- Drop a project folder on Spliced in the Dock to open it.
- The project's name sits at the bottom of the sidebar, above the toolbar. Click it for the menu of projects: switch, open, make or close one. **File, Open Project** (<kbd>⌘O</kbd>) does the same, and <kbd>⇧⌘W</kbd> closes the project.

## What the window adds

| Feature | What it does |
| --- | --- |
| Folders | A folder dropped anywhere on the window opens Add references on it, and **Add a folder** is a native folder picker |
| Imports in the Dock | The Dock icon counts the imports running in every open project. A notification says when one finishes while you are in another app |
| Keys for the tab strip | <kbd>⌘</kbd> <kbd>[</kbd> and <kbd>⌘</kbd> <kbd>]</kbd> for back and forward, or a two-finger swipe, and <kbd>⌘Y</kbd> for Recently viewed |
| Downloads | Go to Downloads. Links to other sites open in your browser |
| Updates | The app installs a new version itself (below) |

The browser has its own versions of most of these: **Add a folder** opens your system's folder picker, the tab's title counts the imports that are running, a notification says when one finishes if you allow it, and the tab strip has the same back, forward and Recently viewed.

## Connect your AI

**Connect your AI**, in the Project menu or in Setup, is one sheet. It installs Spliced's skills for the agents that open the folder, and shows a box for each chat app it found on your Mac, ticked when already connected. See [Connect your AI](connect-your-ai.md).

## The command line tool

**Command line tool**, in the Spliced menu or in Settings, links `~/.local/bin/spliced` to the command inside the app, so the same Spliced works in a terminal.

## Updates

When a newer Spliced is out, the app shows **Update app** at the end of the tab strip, in the Spliced menu, in Settings and in the start window. It closes, updates and opens again with your projects.

## Build it yourself

```bash
mac/build.sh                         # build/Spliced.app, signed for this Mac
open mac/build/Spliced.app
open -a mac/build/Spliced.app ~/films/mine   # straight into a project
```

It needs the Swift toolchain (Xcode or the Command Line Tools) and uv. A copy built this way updates to the newest commits on its branch: **Update app** pulls them and builds the app again.
