---
title: Profiles
description: The looks your films are made in. Keep your company's own, try others, and choose one, or none, each time you copy a brief.
section: app
order: 10
---

A profile is a look your films are made in: your company's own, or one you want to try. It holds a palette, typefaces, a motion, a few words in your own voice, the scenes that show the look, and the rules your AI learns while making films in it. Profiles is under **Make** in the sidebar.

## Make one

**New profile** sets one up in a click:

- Drop a brand book, a logo, screenshots, a film or a JSON or HTML export of a site on it, and your AI fills it in from them: palette, typefaces, motion, its own words and its rules.
- Or give it a website: type its address, or drag a link onto Profiles. Spliced reads what the site really uses, and your AI drafts the profile from that (see [From a website](#from-a-website)).
- Start from a film in your library, which brings its palette, type and moves. A reference film's page can start one from its look too.
- Or start blank.

On a profile's page, tell your AI what to change in your own words, and it does. The profile plays itself at the top of its page, in its palette and typefaces, with its motion.

## From a website

Type a website's address under **From files or a website** (or under **Drafted from** on a profile's page), drag a link from your browser onto Profiles, or paste one there. Spliced opens that one page and reads:

- **Colours**: the ones its CSS uses, counted, with the names the site gives them, and how much of the first screen each covers.
- **Typefaces**: the ones it sets and the ones it loads (Google Fonts, its own font files), and how its headlines, text and buttons are drawn: size, weight, spacing, corners.
- **Motion**: how long its transitions and animations take, the curves they move on (and whether they overshoot, a bounce), and the motion libraries it loads.
- **Words**: its title, description and headlines, for the voice.
- **Pictures**: its logo, icon and share picture, and two screenshots (the first screen and the whole page) when Chrome, Chromium, Edge or Brave is on your Mac. The screenshots are taken in a browser window of their own that nobody sees, with none of your logins or history.

All of it goes into the profile's `sources/`: a page of what was read (`acme.com.site.md`) and the pictures beside it. Your AI reads them like any other file and fills the profile in. A site's colours and typefaces come over exactly; its motion is a guide, since a website's buttons move faster than a film should, so your AI takes the curve and the feel rather than the seconds. Adding the same site again replaces what was read before.

Spliced only opens the page you give it, its stylesheets and its pictures, when you ask.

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

## Choosing one for a brief

One profile can be the default (the switch at the top of its page): a brief starts in it. A board, a scene's brief and a whole film's brief each have a profile beside the copy button: pick another, or **No profile** to recreate the reference as it is, in its own look.

A project that had one brand and house rules before profiles has them as its first profile.

## From the command line

```bash
spliced profile                                  # the profiles, the default marked
spliced profile show acme                        # what an agent reads before building in it
spliced profile new "Acme" --motion soft --default
spliced profile new "Study" --from-film launch-film   # from a film's look
spliced profile set acme --palette "#0B0B0C ink, #F4F4F1 chalk"
spliced profile motion acme --pace 1.2 --bounce 0 --transition "blur, whip"
spliced profile draft acme brand-book.pdf logo.svg    # your AI fills it in
spliced profile draft "Acme" acme.com               # from a website: its colours, type, motion and screenshots
spliced profile digest acme                      # its sources taken apart for your AI (digest/README.md)
spliced profile code                             # every profile as code in remotion/src/profiles.generated.ts
spliced profile learn acme "never bounce the logo"
spliced profile default none                     # briefs start in no profile
```

A profile is a folder in the project, `profiles/<name>/`: `profile.json`, its words in `PROFILE.md`, what it was drafted from in `sources/`, and those sources digested in `digest/`. Commit them like the rest of the project. Your AI reaches the same through the `profile` tool over [MCP](mcp.md).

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
