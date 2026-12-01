---
title: Share with your team
description: Keep a project's profiles, templates, skills and settings on a Spliced Cloud, so every teammate's Spliced starts with them.
section: start
order: 5
---

A project holds what makes its films yours: profiles with the rules you taught them, film templates, the skills
you wrote for your AI, settings, music and the reference library. A Spliced Cloud keeps a copy for a team, so a
teammate who connects gets all of it and makes films in the same house style.

Films are still made on each person's own machine: the agent and every render stay there. The cloud only holds what
the team shares.

## Sign in

Your team gives you its Spliced Cloud address. In your project:

```bash
spliced cloud login https://<your team's Spliced Cloud>
```

Spliced prints an address and a code, and opens the address in your browser. Sign in there, check that it shows the
same code, and approve. This machine is now signed in. The sign-in is kept in your own settings
(`~/.config/spliced/cloud.json`), never in the project, and never printed. `spliced cloud logout` signs this
machine out, and you can sign out any machine from the cloud's own page.

Then pick the team whose library this project syncs with:

```bash
spliced cloud teams          # the teams you are in
spliced cloud link <team>
```

This writes `"cloud": {"url": ..., "team": ...}` into `spliced.json`. `spliced cloud unlink` stops syncing; the files
stay as they are.

## Push and pull

| Command | What it does |
| --- | --- |
| `spliced cloud status` | Who you are signed in as, the team, and what is out of step: changes to push, the team's changes to pull, files where both copies were kept |
| `spliced push` | Send this project's changes to the team. It lists them and asks first. `--dry-run` only lists them |
| `spliced pull` | Bring the team's changes here. `--dry-run` only lists them |
| `spliced pull <path>` | Only that file or folder, say `profiles/acme` |

A push changes what every teammate gets, so it is yours to run: your AI can look at what a push would send, and
pull, but never push. A viewer in a team can pull and not push; an owner or editor can do both.

## What is shared

| What | Where in the project |
| --- | --- |
| Profiles, with their rules, sources and digest | `profiles/` |
| Film templates | `templates/` |
| Your own skills (Spliced's own come with Spliced) | `.claude/skills/` |
| The team's settings: brand, default profile, profiles, voice, folders, where the product's code is | `spliced.json` |
| Music and uploads | `music/`, `library/uploads/` |
| The reference library's breakdowns | `library/references/`, `library/TAXONOMY.md`, `library/STYLES.md` |
| The reference films themselves | `reference/` |

Reference films are big, so they are only listed until someone asks: `spliced push --references` uploads yours, and
`spliced pull --references` (or `spliced pull reference/<file>`) downloads them.

To share a folder of your own as well, name it in `spliced.json`: `"cloud": {"include": ["brand-assets"]}`.

Never shared: `.env` and your service keys, `.cache/`, renders, exports, `node_modules`, anything whose name starts
with a dot (but the skills), and the settings that belong to this machine: the project's name, its layout and
`"agent"` (what Spliced starts on this machine). A file over 500 MB is skipped and named.

## When you both changed a file

A pull never writes over a change of yours. When you and a teammate both changed the same file, Spliced keeps yours
as it is, puts the team's beside it as `<file>.theirs`, and says so. Look at both, then pick:

```bash
spliced cloud resolve profiles/acme/PROFILE.md mine      # keep yours; the next push sends it
spliced cloud resolve profiles/acme/PROFILE.md theirs    # take the team's
```

Settings are merged one at a time: if you changed the voice and a teammate changed the default profile, you get
both. Only a setting you both changed is kept both ways, in `spliced.json.theirs`.

A push works the same way round: a file a teammate changed since your last pull isn't sent until you pull it.

## Your own Spliced Cloud

The client talks to any server that answers the Spliced Cloud API, set in `spliced.json` or with
`SPLICED_CLOUD_URL`. It signs in only over https (or to this machine), and the sign-in never goes to another
address: files come and go through the short-lived links the server hands out.
