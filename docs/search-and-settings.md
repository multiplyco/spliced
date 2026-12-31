---
title: Search, tabs and settings
description: One search for everything, tabs for several places at once, and where the app's preferences live.
section: app
order: 7
---

## Search

<kbd>⌘K</kbd>, <kbd>/</kbd> or the Search field in the sidebar opens one search for everything: scenes, films, storyboards, a beat of a film in production, a named move, a look from Styles, a film word. Choosing a result opens the place it lives, already narrowed to it.

The same box runs every action in the app: New film, Filter this view, Copy notes prompt on a film. Paste a link into it to add a film.

Each view that lists things also has its own search bar, top right. It looks further than titles: films in production by a beat or by a note you left. Leaving the view empties its bar.

## Workspaces

A workspace has its own library and films: one per client, for instance, keeps their work apart. **Settings, Workspace** lists the one you are in and the others you have opened: **Switch** takes you to one. To make a new one, type its name and press **New workspace**: Spliced makes it and opens it. Its folder is Spliced's to keep, in `~/Spliced`; there is no folder to choose. Under the hood a workspace is a project folder, so `spliced projects` lists them and `spliced open` in a workspace's folder opens it. <kbd>⌘K</kbd>, **Switch workspace** goes to the same place.

## Tabs

The title row has Recently viewed, Back and Forward. With the sidebar hidden, two buttons come before them: one shows the sidebar again, and **Home** (the house) goes to the view the app opens on, the Library or a plug-in's start view. With the sidebar hidden, anywhere but on a film (or New film), pointing at the window's left edge also slides it out for a moment.

Several places can be open at once, each keeping its own route and scroll. <kbd>⌘</kbd>-click or middle-click a card or a link to open it in a new tab.

| Key | What it does |
| --- | --- |
| <kbd>Alt</kbd> <kbd>T</kbd> | New tab |
| <kbd>Alt</kbd> <kbd>W</kbd> | Close the tab |
| <kbd>Alt</kbd> <kbd>→</kbd> and <kbd>Alt</kbd> <kbd>←</kbd> | Next tab, previous tab |
| <kbd>⌘</kbd> <kbd>\</kbd> | Hide or show the sidebar |

## The app explains itself

- **Tooltips.** Every control has one. The first waits a moment, and moving from one control to the next they are instant.
- **Film words.** A word with a dotted underline shows its meaning when you point at it. The whole list is the [Glossary](glossary.md), which opens from Settings or <kbd>⌘K</kbd>.
- **View explainers.** The **?** in a view's heading (at the foot of the left list on a film) says what the view is for. It carries a dot until you have opened it, and <kbd>⌘K</kbd>, **About this view** opens it too. To have each one open by itself the first time, turn on **Settings**, **Help**, **Show explainers the first time I open a view**.
- **The welcome.** <kbd>⌘K</kbd>, **Welcome** opens it again.
- **What's new.** At the foot of the sidebar: the latest few changes worth knowing about, with a dot while there is one you have not seen. **See every update**, at its end, is the whole list, newest first; the arrow beside the title goes back to the latest few. With a plug-in that has a list of its own, its changes are in the same list, each entry says where it comes from, and a filter at the top shows one or both. A plug-in's own buttons, such as a status, sit beside it.
- **Share feedback.** Below What's new, in <kbd>⌘K</kbd>, in the Mac app's Help menu, and on a film's screen as **Report an issue**, the bug at the top right. Write what happened or what would make Spliced better, and add your email if you'd like an answer. Spliced adds where you are, its version, how it was installed and the page's recent errors. The Mac app also adds macOS, where the app is, the end of its logs and a picture of the window, which you can leave out. **What's included** shows every line before anything goes. Home folders are written `~`, and anything that looks like a key is blanked. **Send** sends it to the people who make Spliced, through spliced.video, and nothing else from your project goes with it. If it can't be sent (offline, say), **Copy the report** copies it instead. When an update fails, the message offers **Share feedback** too.

## Settings

The row at the foot of the sidebar, under What's new and Share feedback, is you (or, with no one signed in, the project). Its menu has **Settings** (<kbd>⌘</kbd> <kbd>,</kbd>), **Appearance** (Dark, Light or System), **Keyboard shortcuts** and **Welcome**. In the Mac app, <kbd>⌘</kbd> <kbd>,</kbd> opens the app's own settings instead.

Settings takes the whole window. Its left column has **Back to app**, a search (type a word and only the settings with it are listed) and the sections; the one you pick is a card in the middle. Each setting is a row: what it is, a line on what it does, and its control at the right. Switches turn a setting on or off.

| Section | What is in it |
| --- | --- |
| Workspace | The workspace you are in and the others you have opened, and a new one by its name. Above |
| Skills | The skills in this workspace, and the ways to bring one in: a file, GitHub, this computer, skills.sh, or made with your AI. See [Skills](skills.md) |
| Appearance | Theme (Dark, Light or System), film grain, playing clips when you hover them, card details, the soft sounds of the transport bar's controls, and **Reset sizes** for the panels |
| Keyboard shortcuts | Click a shortcut, then press the key you want. Stored in this browser. **Reset all shortcuts** puts them back |
| Service keys | Paste a key for voice-over, music and sound effects, pictures, or a footage library. See [Setup](setup.md) and [Generated media](make.md) |
| Trash | What was deleted in this workspace, with **Restore** for each and **Empty trash…**. See [The trash](trash.md) |
| AI models | What your AI may do when Spliced starts it for you. There only when Spliced starts one here, or when a plug-in adds a part of its own, such as the AIs you use. Below |
| Connected tools | The apps on this Mac your AI may use in this project. On a Mac only. Below |
| Links | Whether Spliced may use a browser's sign-in for links whose video only shows to a signed-in account. Off until you pick a browser |
| Usage analytics | Whether anonymous usage is shared with Spliced's makers. Off until you choose. Below |
| Help | Setup, the welcome, the [Glossary](glossary.md), whether explainers open by themselves, and the version: which Spliced is running, with **Check for updates** |

## AI models

When Spliced starts your AI for you, to break down an import in the background for instance, it works within limits: Spliced keeps it to its own commands and this project's files. Code in the project can still do more, so open only projects you trust. **Settings**, **AI models** has a switch for each, off until you turn it on and say yes:

- **Let your AI run any program in this project.** Turn it on only if you trust everything it reads here.
- **Let your AI use the web in this project.** Shown only when something here can use it, such as a plug-in. While your AI may run any program it is included, since a program can reach the web.

Turning the first one off also stops an import's background session that was started while it was on. Start that import again to go on. If Spliced can't stop one, because it can't be sure the process is still that session's, the page says so and leaves it alone: restarting your computer ends it.

When you turn one on, Spliced asks you in a window of its own, outside the page. It names the limit and the project's folder, and **Keep the limit** is the button that is chosen already. Press **Turn the limit off** to go on. Closing the window, or leaving it for two minutes, keeps the limit, and Spliced then waits half a minute before it asks again. After two in a row without a yes it stops asking until you close Spliced and open it again (`spliced open --stop`, then `spliced open`, if you started it from a terminal). It asks one question at a time. Turning a switch off again asks nothing.

The window needs a computer with a screen, and on Linux the program `zenity`. Without them the limits stay on, and the page says so. The app must be open in a browser on this computer, or in the Mac app: when Spliced can't tell where the click came from, nothing changes. A project's `spliced.json` can't turn a switch on. The choice is kept on this computer, for the project in the folder the page names: move or copy the project, or put another in its place later, and it starts off again there. If your settings folder is a link, the choice isn't kept and the limits stay on. These choices, and those under Connected tools, are always kept in your account's own `~/.config/spliced`; with `XDG_CONFIG_HOME` set, the rest of your Spliced settings are under that. If `spliced.json` asks for more, as it once could, the page says so and nothing changes. A Spliced that is hosted for a team has no switches: the limits are always on.

## Connected tools

**Settings**, **Connected tools** lists the apps on this Mac your AI may use in this project, each with a switch that is off until you turn it on. The first is Blender. With Blender not on this Mac, the row has **Get it** instead, which opens Blender's own download page. It says the same when the copy here isn't signed by the Blender Foundation, one you built yourself for instance: Spliced can't start that one.

**On**, your AI can render the Blender scenes of this project's films. Blender then sees this project only, and has no web ([Scenes rendered in Blender](rendering.md#scenes-rendered-in-blender)). **Off**, your AI is told so and carries on without it. Your own **Export** works either way.

This page lets one app in while the limits stay on. The wider choice is under **AI models**: with **Let your AI run any program in this project** on, your AI can use every app already, so Blender shows as on and can't be switched here. Blender still runs inside its lock. Turn that limit back on and the row is what you last chose. The switch for the web changes nothing here.

The choice is kept on this computer, for the project in the folder the page names. It isn't shared with a team, and nothing in the project can change it. It counts only in your account's own `~/.config`, as the limits do. Move or copy the project and it starts off again there. There is no such page on Linux, or in a Spliced that is hosted for a team.

## Usage analytics

Spliced can tell its makers which parts of it are used, so they know what to improve. It is off until you choose:
once, after the welcome, a small card asks, and **Share usage** or **No thanks** is your answer. Settings, Usage
analytics, changes it any time, and so does `spliced analytics on` or `off` in your terminal. The choice is yours on
this machine, for every project.

What is shared: the name of each view you open (Library, Studio, Settings), the name of each command you or your AI run
(`film`, `reference`) and whether an agent ran it, the commands you pick from ⌘K, and with each the version of
Spliced, how it was installed, your system and the project's engine. Never your films, files, boards, words, links or
keys, and nothing that names you or your project. Your machine is one random id, made when you start sharing and
forgotten when you stop. It goes to PostHog, on its servers in the EU, a few events at a time.

It stays off, whatever was chosen, with `DO_NOT_TRACK=1`, `SPLICED_NO_ANALYTICS=1` or `SPLICED_OFFLINE=1`, and for
everyone who opens a project whose `spliced.json` says `"analytics": false`. A plug-in can word the question its own
way. An edition sold with analytics on (its plug-in says so) shares until you turn it off: instead of the question,
a small card says so once, with **Settings** to turn it off. A **No thanks** you gave before stays.

Apart from usage, the daily check for a newer version asks spliced.video, which counts how many copies of Spliced are
in use: the version, how it was installed, your system and whether this machine has asked before. No id, and nothing
about you or your project. `spliced analytics off --all` leaves your machine out of the count too, and
`spliced setup --no-analytics` sets Spliced up with no analytics at all. The same switches as above turn it off.
