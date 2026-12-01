---
title: Ask your AI in the app
description: Ask your own Claude or Codex for a film from inside Spliced, and follow each step it takes.
section: ai
order: 5
---

Spliced does no AI work itself. It can start your own AI for you, in the project, and show you what it does. You
ask in plain words ("Create a new feature video for the dashboard's new search"); your AI reads the profile, writes
the plan, renders a draft and checks it, and the film appears in Build as it is made.

![The AI drawer beside Build, a request and the steps it took](images/ask-your-ai.jpg)

## Open it

Press **Ask your AI** at the foot of the sidebar's Make group, or <kbd>⌘J</kbd>. The drawer opens on the right, beside
whatever you are looking at, and stays open as you move around the app. <kbd>⌘J</kbd> or <kbd>Esc</kbd> closes it.

## Ask

Type what the film is for and press <kbd>Enter</kbd> (<kbd>Shift</kbd> <kbd>Enter</kbd> starts a new line). Under the
box, pick which AI does the work: **Claude** (Claude Code, on your Claude plan) or **Codex** (on your ChatGPT plan).
Only the ones signed in on this machine can be picked.

What your AI does shows as plain steps: Reading the profile, Writing the plan, Building the film from the plan,
Rendering a draft, Checking the film. Hover a step to see the command or file behind it. Its messages to you show
between the steps. When it starts a film, the drawer names it with **Open in Build**.

**Stop** stops it where it is. What it made so far stays.

## Carry on

Every request is a session: your request, each step, and what you asked next. Type again in the same session and
your AI carries on from where it was. The plus starts a new session, and the clock lists the earlier ones in this
project.

In Build, **Send notes to your AI** sends every open note on the film (the notes at a moment, the beat notes, the
script and sound changes) to the session that has been making that film. With none, the notes wait in the drawer's
box: pick the AI and send them. See [Leave a note](build.md#leave-a-note).

## Sign in first

The drawer uses the AI you are already signed in to. If none is, it says so, with the command:

| Your AI | Sign in |
| --- | --- |
| Claude Code | Run `claude` in a terminal, then type `/login` |
| Codex | Run `codex login` in a terminal |

Then press **Check again**. Spliced asks each program whether you are signed in (`claude auth status`,
`codex login status`) and keeps only the yes or no. It never reads a password or a token.

**Connect your AI…** in the drawer gives the agents that open the folder Spliced's skills and tools, the same as
`spliced agents install` (see [Connect your AI](connect-your-ai.md)). A session in the drawer works with those skills
and the project's `AGENTS.md`.

## What it may do

Nobody is there to say yes to each step, so a session is fenced in:

- **Claude** may read, search and edit the project's files, run Spliced's own commands about the project's films,
  boards, profiles and library, and the film kit's `npm run` and `npx remotion`. Reading `.env` is refused, and so is
  `spliced keys`, any other program, and the web.
- **Codex** runs in a permission profile of Spliced's: its commands may read the machine (programs and caches) but
  not the project's `.env`, may write only in the project, the temporary folders and the caches Spliced's commands
  fill, and can't reach the network. Spliced's commands that need the network (a voice, footage, a package fetched
  the first time) don't work in a Codex session: run them yourself, or use Claude.

Your service keys never pass through it: they are not in its environment, and it can't read `.env`.

A project that trusts every prompt and source it reads can lift the fence with `"agent": {"permissions": "bypass"}`
in `spliced.json`. `"agent": {"network": true}` lets a Codex session's commands reach the network and nothing else.

## Where it is kept

Each session is kept in the project, under `.cache/agent/<id>/`: what you asked and everything your AI printed, turn
by turn. It is for you; Spliced sends it nowhere. Spliced starts an agent only when you ask in the drawer, and it uses
your own plan with Claude or ChatGPT.
