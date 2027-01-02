---
title: Profiles
description: The looks your films are made in. Keep your company's own, try others, and choose one, or none, each time you copy a brief.
section: app
order: 10
---

A profile is a look your films are made in: your company's own, or one you want to try. It holds a palette, typefaces, a motion, a few words in your own voice, the scenes that show the look, and the rules your AI learns while making films in it. **Profiles** is in the sidebar.

Each card shows the profile's logo, when what it was drafted from holds one (a file with `logo` in its name), or else its name in its own typeface on its own colours; then its palette, its typeface and how many rules it has learned. Point at a card and the look plays, with its motion. Drop files or a link anywhere on Profiles to draft a new one from them.

## Make one

**New profile**, on Profiles or in <kbd>⌘K</kbd>, opens one sheet. Pick the way in at the top of it:

- **From a site or files**: drop a brand book, a logo, screenshots, a film or a JSON or HTML export of a site on it, and your AI fills it in from them: palette, typefaces, motion, its own words and its rules. Or give it a website: type its address, or drag a link onto Profiles. Spliced reads what the site really uses, and your AI drafts the profile from that (see [From a website](#from-a-website)).
- **From a film in the Library**, which brings its palette, type and moves.
- **Blank**, to choose everything yourself.

A film's page in the Library has **Make a profile from this film**: a short sheet with a name, the film's colours (click one to drop it), its type and its moves as Spliced read them. **Save profile** makes it and you stay on the film; the profile is in Profiles and in every profile picker from then on.

## A profile's page

At the top, the profile's name (click it to change it), **Default** beside it when it is the default, and one line about the look. **Copy for your AI** copies the line that tells your AI to read it; **⋯** makes it the default, or stops it being the default, and removes it. Below, its **Look** sits beside what it is:

- **Look**: the profile playing itself in its palette and typefaces, with its motion. Under it the palette (click a colour to change it, its name to rename it, **+** to add one; point at one for its **×** and to copy its hex), then the typefaces, each in its own face: click one to choose another.
- **In its own words**: the profile in prose, which your AI reads first. When it is a few lines with an **Always** and a **Never** list, it reads as those two lists side by side; click them to write.
- **Rules learned**: one rule a line, with where it came from and when. Point at a rule for **Forget this rule**; type a new one in **Add a rule** and press <kbd>Return</kbd>.

Then tell your AI what to change in your own words, and it does; then **Scenes pinned to its look**, which your AI looks at before it builds in the profile, its motion, and what it was drafted from.

## From a website

Type a website's address under **From a site or files** (or under **Drafted from** on a profile's page), drag a link from your browser onto Profiles, or paste one there. Spliced opens that one page and reads:

- **Colours**: the ones its CSS uses, counted, with the names the site gives them, and how much of the first screen each covers.
- **Typefaces**: the ones it sets and the ones it loads (Google Fonts, its own font files), and how its headlines, text and buttons are drawn: size, weight, spacing, corners. A typeface that isn't on Google Fonts is licensed, so a film can't load it: the read names the nearest free font for each (Inter for a Helvetica, Jost for a Futura, by its build or its fallbacks), and your AI sets that one and says which typeface it stands in for.
- **Motion**: how long its transitions and animations take, the curves they move on (and whether they overshoot, a bounce), and the motion libraries it loads.
- **Words**: its title, description and headlines, for the voice.
- **Logo**: the site's own mark, the one at the top of the page that links home, as an SVG in its own colours when the page draws it that way, else the largest picture of it. Never a favicon: when Spliced finds no logo it says so, and you drop one on the profile.
- **Pictures**: up to twelve product and lifestyle pictures the page shows large, each once at its largest, with what the site says each shows. Your films can use them, so your AI needs no web access of its own. Also its icon and share picture.
- **Screenshots**: the first screen and the whole page, when Chrome, Chromium, Edge or Brave is on your Mac. They are taken in a browser window of their own that nobody sees, with none of your logins or history. A cookie banner or sign-up box covering the page is hidden in that window, never clicked or agreed to. On a hosted workspace a website is read without them.

All of it goes into the profile's `sources/`: a page of what was read (`acme.com.site.md`) and the pictures beside it. Your AI reads them like any other file and fills the profile in. A site's colours and typefaces come over exactly; its motion is a guide, since a website's buttons move faster than a film should, so your AI takes the curve and the feel rather than the seconds. Adding the same site again replaces what was read before.

Some big shops turn away anything they take for a robot. The browser says it is the Chrome it is, so most show it the page a person sees. One that still shows its gate gets one more look a moment later; if it is turned away again, Spliced says so instead of reading the gate, and asks for what to drop in by hand: the logo (an SVG or a large PNG), a screenshot of the home page and a few product pictures, or the brand book.

Spliced only opens the page you give it, its stylesheets and its pictures, when you ask.

## From a deck

Drop a deck or brand book (a PDF) on the profile, beside a website or on its own. Spliced takes every picture out of it and its words page by page (see [The digest](#the-digest)), so your AI can use a deck's product shots and lines in a film as it would a site's.

## The digest

Your AI never has to open a brand book page by page. Spliced takes a profile's sources apart once, into its `digest/` folder, and keeps it current: when you add a source, before your AI drafts the profile, and with `spliced profile digest`.

- **A PDF**: the text of every page, every page on one small numbered sheet, and every picture in it taken out once (the same picture on ten pages is one file), with transparent ones kept transparent.
- **Every picture**: its size; whether it is a cut-out (a product on white or on transparency), a photo or a blurred backdrop; where the subject sits inside it, so a film can frame it; for a device on a cut-out, where its screen is; and its main colours.
- **Logos**: SVG files, and SVGs written inside JSON or HTML, saved as clean SVG files.
- **JSON and HTML**, of any shape: the colours with the names that hold them, typefaces, products (a name, a price and a picture's address) and picture addresses.
- **A film**: twelve frames on one sheet.

`digest/README.md` lists all of it in a few lines per item, and `spliced profile show` points your AI there. Nothing is downloaded: `spliced profile digest acme --fetch` fetches the picture addresses the sources list, once each and from the public web only (never your Mac or your local network), and is the only time the digest goes online. The digest is made from the sources, so you can delete it and make it again.

## What a profile holds

| Part | What it is |
| --- | --- |
| Palette | Its colours. Take them from the scenes that show the look in one click |
| Typefaces | One for headlines and one for text, from the ones on your Mac or from Google Fonts, each shown in its own face |
| Motion | A starting motion (one of the built-in ones, or one you saved), then its pace, bounce, stagger and float, the scene changes and the ways words arrive that fit the look, the first leading |
| Its words | The profile in prose: the voice, the stage, the type, what its films always and never do. Your AI reads it before building a film in it |
| Scenes | The scenes from your library that show the look, picked with the closest palettes first |
| Rules | What your AI learned while making films in it, each with where it came from |

A motion's settings each have a small picture of what they do, hovering a style plays it, and **Reset** takes you back. **New** makes a motion of your own that any profile can use.

## In a film's code

Your AI builds nothing by hand to use a profile in a film: Spliced keeps every profile as code in `remotion/src/profiles.generated.ts`, so a film made in `acme` moves with `motion('acme')` and takes its colours, typefaces and logo from `profileTokens('acme')`. Change the profile and the film follows on its next render. See [The film kit](film-kit.md#motion-profiles).

## Motion as data

A profile can have a motion of its own, written out role by role: `profiles/acme/motion.json`. It is then a motion profile like the built-in ones, named `acme`, and any profile can start from it. Remotion films and HyperFrames films both read this one file with the same formulas, so a film made in `acme` moves on the same curves and springs whichever [engine](film-kit.md#two-engines) draws it. Spliced writes it into the film kit for Remotion; a HyperFrames film reads it when it is compiled.

A motion you tuned as Remotion code in `remotion/src/profiles.ts` comes across once:

```bash
spliced profile motion import acme --dry-run     # what it would bring, and what it can't
spliced profile motion import acme               # writes profiles/acme/motion.json
spliced profile motion import acme --entry house --from remotion/src/profiles.ts
```

It reads the file without running it, takes the entry with the profile's motion name (or `--entry`), and writes every role, the stagger, the scene change, the float and how words arrive. It says exactly what it couldn't carry over, such as a curve written as a function or a spread of another profile, and writes nothing when a role can't be read. It never replaces a profile's motion data unless you add `--force`. The profile then moves on its own data, the name is added to `spliced.json`, and the entry in `profiles.ts` is no longer used: delete it when you're ready.

Each role is a tween (a curve and its seconds) or a spring. A curve is one of the kit's by name, or any cubic-bezier as four numbers. A spring is written in whichever form it was tuned in: Apple's duration and bounce, Remotion's stiffness, damping and mass, a Material 3 token, or its natural frequency and damping ratio. The roles are `enter`, `exit`, `move`, `ui`, `emphasis`, `camera` and `textReveal`.

```json
{
  "name": "acme",
  "feel": "Calm: blur-ins, slow pushes, no bounce.",
  "roles": {
    "enter": {"curve": "emphasizedDecelerate", "seconds": 0.7},
    "exit": {"curve": [0.3, 0, 0.8, 0.15], "seconds": 0.35},
    "move": {"curve": "emphasized", "seconds": 0.9},
    "ui": {"spring": {"duration": 0.55, "bounce": 0}},
    "emphasis": {"spring": {"stiffness": 200, "damping": 20}},
    "camera": {"curve": "glide", "seconds": 1},
    "textReveal": {"curve": "emphasizedDecelerate", "seconds": 0.45}
  },
  "stagger": 0.11,
  "viewChange": {"kind": "blurThrough", "seconds": 0.7},
  "idle": 0.4,
  "text": {"style": "greyToInk", "grey": "#C9C9CE"}
}
```

The whole shape, as a JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "A motion profile, as data (profiles/<name>/motion.json)",
  "type": "object",
  "required": ["roles", "stagger", "viewChange", "idle"],
  "additionalProperties": false,
  "properties": {
    "name": {"type": "string"},
    "feel": {"type": "string", "description": "How it feels, in a line"},
    "roles": {
      "type": "object",
      "required": ["enter", "exit", "move", "ui", "emphasis", "camera", "textReveal"],
      "additionalProperties": false,
      "properties": {
        "enter": {"$ref": "#/$defs/role"},
        "exit": {"$ref": "#/$defs/role"},
        "move": {"$ref": "#/$defs/role"},
        "ui": {"$ref": "#/$defs/role"},
        "emphasis": {"$ref": "#/$defs/role"},
        "camera": {"$ref": "#/$defs/role"},
        "textReveal": {"$ref": "#/$defs/role"}
      }
    },
    "stagger": {
      "type": "number",
      "minimum": 0,
      "maximum": 5,
      "description": "Seconds between grouped items: words, cards, rows"
    },
    "viewChange": {
      "type": "object",
      "required": ["kind", "seconds"],
      "additionalProperties": false,
      "properties": {
        "kind": {"enum": ["cut", "sharedAxisX", "sharedAxisY", "sharedAxisZ", "fadeThrough", "blurThrough"]},
        "seconds": {"type": "number", "minimum": 0}
      }
    },
    "idle": {"type": "number", "minimum": 0, "description": "How much held things float (0 = still)"},
    "text": {
      "type": "object",
      "required": ["style"],
      "additionalProperties": false,
      "properties": {
        "style": {"enum": ["sharpen", "greyToInk"]},
        "grey": {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
      }
    },
    "imported": {"type": "object", "description": "Where `spliced profile motion import` brought it from, and when"}
  },
  "$defs": {
    "role": {"oneOf": [{"$ref": "#/$defs/tween"}, {"$ref": "#/$defs/spring"}]},
    "tween": {
      "type": "object",
      "required": ["curve", "seconds"],
      "additionalProperties": false,
      "properties": {
        "curve": {
          "oneOf": [
            {
              "enum": [
                "standard",
                "standardAccelerate",
                "standardDecelerate",
                "emphasizedAccelerate",
                "emphasizedDecelerate",
                "legacy",
                "legacyAccelerate",
                "legacyDecelerate",
                "linear",
                "glide",
                "spliceOut",
                "spliceInOut",
                "spliceUi",
                "spliceSink",
                "emphasized",
                "land"
              ]
            },
            {
              "type": "array",
              "items": {"type": "number"},
              "minItems": 4,
              "maxItems": 4,
              "description": "A cubic-bezier: x1, y1, x2, y2"
            }
          ]
        },
        "seconds": {"type": "number", "exclusiveMinimum": 0},
        "source": {"type": "string"}
      }
    },
    "spring": {
      "type": "object",
      "required": ["spring"],
      "additionalProperties": false,
      "properties": {
        "spring": {
          "oneOf": [
            {
              "type": "object",
              "required": ["duration"],
              "additionalProperties": false,
              "description": "Apple's: damping ratio 1 - bounce",
              "properties": {
                "duration": {"type": "number", "exclusiveMinimum": 0},
                "bounce": {"type": "number", "minimum": -0.9, "maximum": 0.9}
              }
            },
            {
              "type": "object",
              "required": ["stiffness", "damping"],
              "additionalProperties": false,
              "description": "Remotion's spring config",
              "properties": {
                "stiffness": {"type": "number", "exclusiveMinimum": 0},
                "damping": {"type": "number", "exclusiveMinimum": 0},
                "mass": {"type": "number", "exclusiveMinimum": 0}
              }
            },
            {
              "type": "object",
              "required": ["stiffness", "dampingRatio"],
              "additionalProperties": false,
              "description": "A Material 3 token as published, mass 1",
              "properties": {
                "stiffness": {"type": "number", "exclusiveMinimum": 0},
                "dampingRatio": {"type": "number", "exclusiveMinimum": 0}
              }
            },
            {
              "type": "object",
              "required": ["m3"],
              "additionalProperties": false,
              "description": "A Material 3 token by name, slowed for film",
              "properties": {
                "m3": {
                  "enum": [
                    "fastSpatial",
                    "defaultSpatial",
                    "slowSpatial",
                    "fastEffects",
                    "defaultEffects",
                    "slowEffects"
                  ]
                },
                "scheme": {"enum": ["expressive", "standard"]}
              }
            },
            {
              "type": "object",
              "required": ["omega", "zeta"],
              "additionalProperties": false,
              "description": "Natural frequency (radians a second) and damping ratio",
              "properties": {
                "omega": {"type": "number", "exclusiveMinimum": 0},
                "zeta": {"type": "number", "exclusiveMinimum": 0}
              }
            }
          ]
        },
        "source": {"type": "string"}
      }
    }
  }
}
```

## Choosing one for a brief

One profile can be the default (**Make it the default** in the **⋯** at the top of its page): a brief starts in it. A scene's brief and a whole film's brief each have a profile beside the copy button: pick another, or **No profile** to recreate the reference as it is, in its own look. A [new film](boards.md) has **Profile** in its left list.

A project that had one brand and house rules before profiles has them as its first profile.

## From the command line

```bash
spliced profile                                  # the profiles, the default marked
spliced profile show acme                        # what an agent reads before building in it
spliced profile new "Acme" --motion soft --default
spliced profile new "Study" --from-film launch-film   # from a film's look
spliced profile set acme --palette "#0B0B0C ink, #F4F4F1 chalk"
spliced profile motion acme --pace 1.2 --bounce 0 --transition "blur, whip"
spliced profile motion import acme               # a motion tuned as Remotion code, as data both engines read
spliced profile draft acme brand-book.pdf logo.svg    # your AI fills it in
spliced profile draft "Acme" acme.com               # from a website: its colours, type, motion, logo, pictures and screenshots
spliced profile digest acme                      # its sources taken apart for your AI (digest/README.md)
spliced profile code                             # every profile as code in remotion/src/profiles.generated.ts
spliced profile learn acme "never bounce the logo"
spliced profile default none                     # briefs start in no profile
```

Your AI can draft from files that are in the project. For a brand book somewhere else, put it in the project, drop it on **Profiles** in the app, or run `spliced profile draft` yourself in a terminal.

A profile is a folder in the project, `profiles/<name>/`: `profile.json`, its own motion in `motion.json` if it has one, its words in `PROFILE.md`, what it was drafted from in `sources/`, and those sources digested in `digest/`. Commit them like the rest of the project. Your AI reaches the same through the `profile` tool over [MCP](mcp.md).

## Git worktrees

A project in git can have several checkouts: your main project folder and its git worktrees (each Conductor workspace is one). Each keeps its own profiles in its own `profiles/`, so a profile made or changed in a workspace travels with that workspace's branch and reaches your main project when the branch is merged, like code.

Every checkout also shows the profiles the others keep. **Profiles** lists them under **In other workspaces**, each marked with the workspace that keeps it, and `spliced profile` lists them the same way. A film here can be made in one of them.

Change one (in the app, or with any `spliced profile` command) and a copy comes into this workspace first: the change goes with this branch, and the other workspace's copy stays as it is. When another workspace has changed its copy of a profile you have too, it is marked **newer in** that workspace, and you can take its copy:

```bash
spliced profile bring acme                              # copy another workspace's profile here now
spliced profile bring acme --from lisbon --replace      # take that workspace's copy over this one's
```

A workspace that has no profiles of its own uses the default of the others.

To have every worktree read and write the main checkout's `profiles/` instead, one store with its edits left uncommitted there:

```json
{ "worktree_profiles": "main" }
```

With that setting, a profile a worktree made in its own `profiles/` is marked **Local**, and `spliced profile move-home acme` moves it to the main checkout.
