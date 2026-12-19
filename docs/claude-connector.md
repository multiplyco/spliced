---
title: Use Spliced from Claude
description: Add the Spliced connector to Claude with Spliced Pro, then play your team's films and ask for new ones in a chat.
section: ai
order: 4
---

With the Spliced connector, you can play your team's films in a Claude chat, send them on, and ask for new films or for changes. It comes with [Spliced Pro](https://spliced.pro), the paid Mac app built on Spliced, and goes through its online service, Spliced Cloud.

**Using the Claude desktop app on the Mac that has Spliced Pro? You don't need to add anything.** Once you are signed in to Spliced Pro, it adds Spliced to the Claude app by itself. If you don't see it there, quit the Claude app and open it again.

The address and steps on this page are for Claude everywhere else: in a browser, on your phone, on a computer without Spliced Pro, and in Claude Code. If you add the connector to the same Claude account, Spliced Pro takes its own entry out of the Claude app, so you don't have Spliced twice.

The address to add:

```text
https://app.spliced.pro/mcp
```

Claude calls this a custom connector; the technical name is a remote MCP server. It is not the server that comes with Spliced itself and runs on your own computer: that one is on [its own page](mcp.md), and needs no Spliced Pro.

## What you need

- **An invite to Spliced Pro.** It is by invite today. If your team uses it, ask the team's owner to invite you.
- **Any role but viewer, to make or change films.** Viewers can list, play and send them.
- **Your Mac, to make or change films.** Spliced on your own Mac makes the film with your Claude Code, then shares it with your team. If Spliced isn't open, the film waits, with no time limit, and starts when you open Spliced on one of that team's projects. Listing, playing and sending shared films works with the Mac closed.

## Add it to Claude

Find your Claude plan below. You add the connector once, on claude.ai. After that it works on your phone and in the Claude desktop app too.

### Claude Pro or Max

These steps also work on Claude Free, which allows one custom connector.

1. Select **Customize** in the sidebar, then **Connectors**. If you see **Plugins** instead, select that. Or open [claude.ai/customize/connectors](https://claude.ai/customize/connectors).
2. Click **Add**, then **Add custom connector**.
3. Paste `https://app.spliced.pro/mcp` and click **Continue**.
4. Check that the name is Spliced and the sign-in is **OAuth**, then click **Add**.
5. If you see **Connect**, click it. Sign in to Spliced Pro and click **Allow**.

### Claude Team or Enterprise

An Owner of your Claude organization adds it once, for everyone. On Enterprise, someone whose custom role includes "Manage access to Libraries" can too.

1. Open **Organization settings**, then **Connectors**.
2. Click **Add**, then **Custom**, then **Web**. Some see **Add custom connector** instead.
3. Paste `https://app.spliced.pro/mcp` and click **Continue**.
4. Check that the name is Spliced and the sign-in is **OAuth**, then click **Add**.

Then each person connects their own account:

1. Select **Customize**, then **Connectors**, and find Spliced. It usually has a "Custom" label.
2. Click **Connect**, sign in to Spliced Pro and click **Allow**.

### Claude Code

1. Run this in your terminal:

   ```bash
   claude mcp add --transport http --scope user spliced-pro https://app.spliced.pro/mcp
   ```

2. Type `/mcp` in Claude Code, choose `spliced-pro` and sign in in the browser.

Keep the name `spliced-pro`. In a project folder, `spliced` is already the name of Spliced's own server, and Claude Code would use that one instead.

## Try it

In a new chat, click **+**, then **Connectors**, and turn Spliced on. Then ask:

```text
Show my team's latest film
```

The film plays in the chat. If your team hasn't shared a film yet, Claude says so.

## What you can ask for

- "Which films has my team shared this month?"
- "Play the launch film."
- "Help me email the launch film to Robin." Claude gets the film's link, a card for the email and the video file. It needs a mail connector of yours to send it.
- "Make a 20 second film about our new search, for people who already use the product."
- "Make the logo bigger in the launch film, and the ending calmer."
- "How is my film going?"
- "Cancel that film."
- "Search my library for scenes with a logo reveal." This works on the project open in Spliced on your Mac, so Spliced has to be open.

A new film usually takes a few minutes. The chat shows how it is going and plays the film when it is done. You can have three films waiting or being made at a time.

A film is changed in the project it was made in. Before you ask for a change, open that project in Spliced on the Mac that has it.

To delete something, use Spliced itself, not the connector. It can't delete your films, boards, collections or reference films. It can edit them.

## If it doesn't work

- **"Spliced Pro is by invite"**: that email address has no invite yet. Ask your team's owner for one, then sign in with the address they invited.
- **Claude doesn't use Spliced**: click **+** in the chat, then **Connectors**, and turn Spliced on.
- **"Waiting for your Mac"**: open Spliced on your Mac. The film starts by itself.
- **"Spliced is open on a [team] project"**: Spliced is open on another team's project. Open one that belongs to the team you asked for the film in.
- **"Your Mac stopped answering while it made this film"**: your Mac stopped partway, and nothing had moved for 45 minutes. Open Spliced and ask again.
- **"You're a viewer in [team]"**: ask the team's owner to make you an editor.
- **Claude says you're in more than one team**: say which team you mean.
