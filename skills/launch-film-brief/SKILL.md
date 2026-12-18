---
name: launch-film-brief
description: Write the brief and the beat-by-beat board for a short launch film (a product, feature or model launch, 15 to 90 seconds), before anything is animated. Use when someone asks for a launch video, launch film, promo or feature video and there is no brief or storyboard yet, or asks to "plan", "script" or "storyboard" one. Produces BRIEF.md and BOARD.md. Works with any video tool; it makes no video itself.
---

# Launch film brief and board

A launch film is decided on paper. This skill gets from "we're launching X" to a one-page brief and a board (the
film's script, one row per beat) that anyone, or any video tool, can build from. It makes no video.

Write two files in the current folder: `BRIEF.md` and `BOARD.md`. Show the person each one when it is written.

## 1. Gather what they have

You need, in their words:

- **The product**, in one sentence.
- **What is new**: the feature or launch.
- **Who it is for.**
- **Where it will run**: their site, LinkedIn, X, Product Hunt.
- **The screens**: screenshots of the feature, or what you see, step by step.
- **Films they like**: two or three, and what they like about each, in words.

Read whatever they already gave you (a message, a README, a landing page, screenshots in the folder) before asking.
Then ask up to five questions about what is missing or vague, in one message, and wait for the answers. If they say to
go ahead without answers, go ahead, and list every assumption you made at the top of `BRIEF.md` under "Assumed".

## 2. Write the brief (BRIEF.md)

One page:

1. **The promise**: one sentence, under 12 words, that the film proves. ("Receipts match themselves.")
2. **The audience**, the one thing they should do after watching, and where (a URL or a button).
3. **Length** (30 to 45 seconds unless they asked otherwise) and **aspect** (16:9, plus 1:1, 4:5 or 9:16 cuts if
   needed for where it runs).
4. **Three to five product moments** the film must show, from their screens. Don't invent any.
5. **Sound**: music, a voice or none. It must work muted.
6. **Tone** in three words, and **three things the film must not do**.

Only claim what the product does today. If part of their input is weak (a vague promise, too many features), say so
plainly at the end of the brief, under "Weak spots", and suggest the fix. Three features where there should be one
promise is the most common weak spot.

## 3. Turn the brief into a board (BOARD.md)

A table, one row per beat, 6 to 9 beats for 30 to 45 seconds (about four to five seconds a beat; scale for other
lengths):

| # | Seconds (from-to) | On screen (words) | What we see | How it moves | Into the next beat |

Rules:

- At most 6 words on screen per beat. Text inside the product doesn't count, but the film never asks anyone to read
  it.
- Hold each line for at least 1 second, plus a third of a second per word.
- One idea per beat. If a beat needs two, split it.
- Open on the problem or the promise in the first 3 seconds. No logo first.
- In at least half the beats, show the product doing something, not just sitting on screen.
- End on the product name and the brief's call to action, held for at least 2 seconds.
- No claim, number or name that isn't in the brief.
- The seconds add up to the brief's length, with no gaps or overlaps.

After the table: list what from the brief you could not fit, and say which beat is weakest and why. If the brief asks
for other aspects, say what changes in each cut.

## 4. Check before you show it

Go through the board row by row and check, don't assume:

- Count the words on screen in every beat (6 or fewer).
- Each beat's length is at least 1 second plus a third of a second per word on screen.
- Beat 1 starts at 0 and opens on the problem or the promise; the last beat ends at the film's length and holds the
  name and the call to action for 2 seconds or more.
- The beats run on from each other with no gap or overlap.
- Half or more of the beats show the product doing something.
- Every claim, number and name appears in the brief.

Fix what fails, then show the person both files and say what you checked. Tell them to read the board out loud with a
stopwatch: if a beat feels long, it is; if a line has to be read twice, it has too many words.

## Building it

The board is the input to whatever makes the film: a person, an editor, or an AI writing it as code (Remotion,
HyperFrames). Keep the board as the source of truth: when the film changes, change the board first.
