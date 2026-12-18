# Free skills

Skills for an AI agent (Claude Code, Codex, Cursor and others that read `SKILL.md` folders) that help plan and make
films. Each one stands on its own: it doesn't need Spliced. They are free under the same licence as Spliced
(Apache 2.0).

These are not the skills Spliced gives a project. Those are in `spliced/skills/` and need Spliced; `spliced setup`
puts them in a project.

| Skill | What it does |
| --- | --- |
| [`launch-film-brief`](launch-film-brief/SKILL.md) | Writes the brief and the beat-by-beat board for a short launch film, before anything is animated |

## Install one

Copy its folder into your project's `.claude/skills/` (Claude Code reads skills there, and from `~/.claude/skills/`
for every project). From a checkout of this repository:

```bash
cp -r skills/launch-film-brief ~/my-project/.claude/skills/
```

Other agents read skills from their own folders; see your agent's docs. As with any skill, read it before you install
it.

## Adding one

A skill goes in here only once it has been run, start to finish, and did what its `SKILL.md` says. Keep it standing
alone: no `spliced` command, nothing from `spliced/`.
