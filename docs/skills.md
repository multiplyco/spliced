---
title: Skills
description: What your AI follows. Spliced's three, the ones you bring in from a file, GitHub, your computer or skills.sh, and the ones you make with your AI, all in Settings, Skills.
section: ai
order: 2
---

`spliced agents install` copies Spliced's skills into your project's `.claude/skills/`, and tells every agent where they are in the project's `AGENTS.md`. Running it again after you update Spliced (or running `spliced setup`) brings them up to the newest ones.

Spliced remembers what it put there, so a skill file you changed is yours: it is left alone and named. `spliced agents install --force` replaces it and keeps your version in `.cache/skills-kept/`. Files you add to a skill's folder are never touched.

## Settings, Skills

**Settings, Skills** (<kbd>⌘K</kbd>, **Skills**) shows every skill in the workspace as a card: what it does, where it came from, and whether it brings scripts. Click one to read what it tells your AI and see its files, with **Remove** and **Show in Finder**. A search box at the top finds one by a word.

| Tab | What is in it |
| --- | --- |
| Installed | The skills you brought in or made, each with where it came from |
| Discover | Skills others publish, to bring in. A plug-in can list a repository's skills here. **From skills.sh** searches [skills.sh](https://skills.sh), an open directory, with the box at the top |
| Built-in | Spliced's own three, below, and whether each is the newest. **Put it back** brings one you don't have back, as `spliced agents install` does |

A plug-in can add a tab of its own.

### Bring one in

**Import skill** has three ways:

- **Upload a .zip or .skill file.** One or more skill folders in an archive, or a `SKILL.md` on its own. Dropping the file on the section does the same.
- **Import from GitHub.** A repository (`owner/repo`), a link to one, a link to a folder in one, or a skills.sh page. Spliced downloads it and reads its skills; with several, you tick the ones you want.
- **Find skills on this computer.** The skills your agents keep (`~/.claude/skills`, `~/.agents/skills`, `~/.codex/skills`, `~/.cursor/skills`), Claude Code's plug-ins, and your other workspaces. Installing one copies it.

Nothing goes in straight away. First you see each skill's description, how many files it has, and every script it brings that your AI could run, with **Read it** to look first. You tick that you trust where it comes from, and only **Install** copies it into `.claude/skills/<name>/`. A skill of the same name that is already there is replaced, and the old one kept in `.cache/skills-removed/`. Spliced writes where each came from in `.claude/skills/.sources.json`, which the cards show.

Spliced goes online for this only when you ask: a GitHub download (kept ten minutes) and a skills.sh search.

### Make one with your AI

**Create skill** asks what the skill should do, in your words, and gives that to your AI (with no plug-in that takes it, **Copy for your AI** copies what to say). Your AI asks what it needs, writes the skill into `.claude/skills/` and shows it to you. You can also write one yourself: a folder there with a `SKILL.md` that starts with a `name` and a `description`. Either shows up under Installed.

### Remove one

**Remove**, on a card's **⋯** or in its sheet, takes it out of the workspace, to the [trash](trash.md), where you can put it back from. Spliced's own can't be removed: your films need them.

### Install safely

**Install safely**, beside the search, says this in short, and the install sheet says it again. A skill tells your AI what to do, and can bring code it runs with all the access it has on your computer. Nobody checks the skills you bring in: not Spliced, and not GitHub or skills.sh, which only list what people publish. skills.sh also lists copies of popular skills under other names. Look at who published a skill, read it, and look at its scripts before you install it, and install only skills from people you trust. You install them at your own risk (see [Safety and responsibility](responsibility.md)).

## add-reference

Adds reference films to the library and breaks them down scene by scene. Your AI uses it when you give it links or files you like: "add these references", "break down this launch film".

What it does, in order:

1. Downloads each film, registers it and runs the machine pass.
2. Writes the breakdown, scene by scene: what is on screen, how it moves, how to recreate it.
3. Validates the breakdowns and rebuilds the library.
4. Renames a film once it knows what it is.
5. Merges any new tags into the project's taxonomy.
6. Updates `library/STYLES.md`, the project's own notes on looks, pace and moves.
7. Tells you what it added.

## make-film

Builds a launch, feature, explainer or social film in Remotion with Spliced's [film kit](film-kit.md), from a board's build prompt or from a brief. Your AI uses it when you ask it to make, storyboard, animate or render a film, or when you leave notes on a film in Studio.

What it covers:

1. **Brief.** What the film says and who it is for.
2. **Storyboard.** One entry per beat. It goes on to build unless you asked to see the storyboard first.
3. **Screens.** Your product's interface, rebuilt from its real code if the project says where that is.
4. **Build.** The film, beat by beat, with motion from its motion profile.
5. **Sound.** Once the picture is close to locked.
6. **Check.** It says what it checked and what it could not.
7. **Deliver.** The render, and what changed.

It keeps sessions short: each one starts from `spliced film context <slug>`, a brief of the film, instead of its code, and a new round of notes gets a new session.

## make-film-hf

Makes a film with HyperFrames: a launch film, an explainer, a product video, a social cut, or one film made many times with variables. Your AI uses it when your project's films are made with HyperFrames, when you ask for a HyperFrames film, or when a film is in `videos/`.

What it covers:

1. **The profile.** It reads the look the film is made in once.
2. **The storyboard.** One frame per beat in `STORYBOARD.md`, the plan Studio shows beside the film, with the second each element arrives and settles.
3. **Beats in code.** Each beat written as code on Spliced's film kit: the profile's motion, its look and [3D](3d.md), and anything else code can draw (see [Render and review](rendering.md#a-hyperframes-film-in-code)). Checked and rendered beat by beat, in order.
4. **Or a plan.** For a quick draft, or one film made many times with variables: `film.json`, the film's scenes with their words and lengths, and Spliced writes the film from it. Every change is a small edit to the plan.
5. **Check and render.** HyperFrames' own check, cut to what to fix, before every render; a draft in the background, then each scene that changed compared with the one it borrows, and fixed.
6. **Your notes.** Each note fixed on its moment, one kind of change at a time (camera, pacing, light, material, type or sound), so what you approved stays as it is.

It reads one short section of help at a time (`spliced film guide <topic>`) instead of a manual.

## Your own house rules

House rules for your films are kept in a [profile](profiles.md): its palette and typefaces, how it moves and sounds, and the rules learned on earlier films. Your AI reads the profile the film is made in first, and it wins over the kit's defaults. Add a rule yourself on the profile's page, under **Rules learned**, or ask your AI to keep one.

A project from before profiles has its rules in `remotion/docs/HOUSE.md`. `spliced setup` makes them the project's first profile, if it has none yet, and leaves the file where it is. From then on, change them in the profile.

## Your app's real code

The best source for a film's interface is the code behind it. Say where it is in `spliced.json`, as a folder on your machine or a GitHub address:

```json
{ "app": { "code": "~/code/your-app" } }
```

`spliced agents install` then tells your AI to rebuild screens from the components, styles and words that ship there, never from memory. When it can't read them, it uses what is in your project, says what is missing, and tells you that you can put the code or screenshots in the project. Setup shows it under Make films.
