---
title: The Mac app
description: A native window per project, with the engine inside it. Nothing to install first, and no terminal.
section: app
order: 9
---

Spliced for Mac is a window around the same Spliced you know from the browser. Everything Spliced needs to run is inside the app: the engine and uv. It runs with your own Python 3.12 or newer if there is one, and otherwise has uv fetch one, once. Rendering films needs Node.js 22 or newer on the Mac: [Setup](setup.md) gives the command for it.

![The Spliced start window: New workspace, Open a folder and your recent workspaces](images/mac-app.jpg)

## Get it

Download `Spliced-<version>.dmg` from the [latest release](https://github.com/multiplyco/spliced/releases/latest) and drag Spliced to Applications. It runs on Apple silicon and Intel.

The app is not signed with a Developer ID or notarised, so macOS refuses it the first time you open it. Open it once, then in **System Settings, Privacy & Security** choose **Open Anyway** for Spliced. After that it opens like any app, and its updates don't ask again.

## Workspaces as windows

- The start window lists your recent workspaces, makes one (**New workspace…**), or opens a folder that is already one (**Open a folder…**). A new workspace starts empty: run `spliced setup` in its folder (see The command line tool, below) for your AI's skills and tools, the film kit and the example film.
- Each workspace opens in its own window, and the ones open when you quit open again at launch.
- Drop a workspace's folder on Spliced in the Dock to open it.
- The **View** menu goes to the Library (<kbd>⌘1</kbd>), Studio (<kbd>⌘2</kbd>) and Assets (<kbd>⌘3</kbd>).
- **Settings, Workspace, Switch workspace** opens the menu of workspaces: switch this window to another, make a new one (you give it a name; Spliced keeps its folder in `~/Spliced`) or close this one. **File, Open Folder** (<kbd>⌘O</kbd>) opens a workspace made elsewhere, and <kbd>⇧⌘W</kbd> closes the workspace.

## What the window adds

| Feature | What it does |
| --- | --- |
| Folders | A folder dropped anywhere on the window opens Add references on it, and **Add a folder** is a native folder picker |
| Imports in the Dock | The Dock icon counts the imports running in every open project. A notification says when one finishes while you are in another app |
| Keys for the tab strip | <kbd>⌘</kbd> <kbd>[</kbd> and <kbd>⌘</kbd> <kbd>]</kbd> for back and forward, or a two-finger swipe, and <kbd>⌘Y</kbd> for Recently viewed |
| Downloads | Go to Downloads, and are shown in Finder (a film's **Export**, say). If macOS hasn't let the app into Downloads (System Settings, Privacy & Security, Files and Folders), it says so, with **Open Privacy Settings**, **Save somewhere else…** and **Show the file**. Links to other sites open in your browser |
| Updates | The app installs a new version itself (below) |

The browser has its own versions of most of these: **Add a folder** opens your system's folder picker, the tab's title counts the imports that are running, a notification says when one finishes if you allow it, and the tab strip has the same back, forward and Recently viewed.

## Connect your AI

**Connect your AI**, in the Project menu or in Setup, is one sheet. It installs Spliced's skills for the agents that open the folder, and shows a box for each chat app it found on your Mac, ticked when already connected. See [Connect your AI](connect-your-ai.md).

## The command line tool

**Settings** (<kbd>⌘,</kbd>) opens the app's Settings, where **Mac app** holds which engine runs projects, whether they reopen at launch, and the command line tool. With no workspace open, a small window has the same.

**Command line tool**, in the Spliced menu or in Settings, Mac app, links `~/.local/bin/spliced` to the command inside the app, so the same Spliced works in a terminal.

## Updates

When a newer Spliced is out, the app shows **Update app** at the end of the tab strip, in the Spliced menu, in Settings and in the start window. It closes, updates and opens again with your projects.

**Check for Updates…** in the Spliced menu asks right away. When it gets no answer, as when you are offline, it says it couldn't check, not that you have the newest.

If your account on the Mac isn't an administrator, Applications is a folder it can't change: macOS asks for an administrator's name and password, and the update goes on once they are entered. Spliced can't update a copy opened straight from the disk image, or from Downloads before it was moved: drag it to Applications, open it from there, then update.

## Share feedback

**Help, Share Feedback…** (or **Share feedback** at the foot of the sidebar) opens a short form. Spliced adds the app's version, macOS, where the app is, the end of its logs and a picture of the window, shows you all of it first, and **Send** sends it to the people who make Spliced. When an update fails, its message offers **Share feedback** too. [Search and settings](search-and-settings.md) has what goes and what never does.

## Build it yourself

```bash
mac/build.sh                         # build/Spliced.app, signed for this Mac
open mac/build/Spliced.app
open -a mac/build/Spliced.app ~/films/mine   # straight into a project
```

It needs the Swift toolchain (Xcode or the Command Line Tools) and uv. A copy built this way updates to the newest commits on its branch: **Update app** pulls them and builds the app again.
