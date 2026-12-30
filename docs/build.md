---
title: Studio
description: The films you are making. Open one to watch it large, beside the scene it borrows, and leave notes on the picture.
section: app
order: 4
clip: Build view
---

Studio holds your films. Open one to watch it, see it next to what it borrows from, leave notes and export it.

## Studio

![Studio: each film as a picture with its length, and a storyboard not built yet](images/studio.jpg)

**Studio**, at the top of the sidebar, shows every film you are making as a picture, newest first, with its length in the corner. Hover a film's picture and it plays a few seconds of three of its beats. Under its name is one line of what is going on in it:

- **Your AI is working**: it is building a scene. The picture says **Building** too.
- **New since you looked**: scenes that changed since you last watched them in the film.
- **Notes open**: notes no one has dealt with yet.
- A lock and a number: how many scenes you have locked.
- **Timing changed since the render**: the scenes' times moved since the newest render; the next render catches up.

With none of these, it says how many scenes the film has and when it was last rendered (hover the line for that, and the render's file, when there is more to say).

The heading has three controls:

- **Search Studio** finds a film by its name, a beat or a note.
- **Filter** shows only the films your AI is building, or the ones with notes open. When the project makes films with both engines, it can show one engine's films; when it has [folders](assets-and-folders.md), one folder's.
- **New film** opens an [empty film](boards.md) you lay out scene by scene, then build. A storyboard you haven't built shows here, marked **Not built**.

The **⋯** on a film's picture opens it, renames it, shows its render or its folder in Finder, or deletes it. Once the project has [folders](assets-and-folders.md), it also moves the film to one.

**Rename…**, there and in an open film's ⋯ menu (or a double-click on the film's tab at the top), changes the film's title: <kbd>Enter</kbd> saves, <kbd>Esc</kbd> keeps the old one. The film's folder keeps its name, so nothing that points at it breaks. `spliced film rename <film> "<title>"` does the same.

**Delete film…**, there and in an open film's ⋯ menu, asks first, then moves the film, its renders, its versions and its storyboard to the project's [trash](trash.md). Its scenes leave your collections and moments. **Undo** on the message that follows, or **Restore** in Settings, Trash, puts all of it back. A Remotion film's lines in `remotion/src/Root.tsx` are taken out and put back with it, and a film whose code another film uses is not deleted.

## A film, open

![A film open: the list on the left, the film beside the scene it borrows, the tracks below, Notes on the right and Export at the top](images/film.jpg)

Open a film and it plays large in the middle, and the sidebar folds away to give it the room (it comes back when you leave the film; the button at the start of the title row opens it meanwhile). Beside the film, at about half its size, is the scene it borrows from the Library, playing in step, so you see both at the same moment. Right under the film are play, the time and the version. A render is a video file made from the film as it stands, and each new one gets a version number, shown beside the time (**v4**).

A HyperFrames film plays live from its code, as it is now, and **Live** shows beside the time. Pick a render in Versions to play that instead; the film opens on your last choice. See [Watch it live before it is rendered](rendering.md#watch-it-live-before-it-is-rendered).

Across the foot of the screen are its tracks: a ruler, the notes, the **Scenes**, the **Words** on screen, and the **Music**, drawn as its waveform, with a mark at every cut (amber when the cut misses the beat). An **Effects** line shows when the film has sound effects. A scene too narrow for its name shows its number; point at it for the whole name and its times. Click or drag anywhere on the tracks to move through the film. On the left is a rail of foldouts, with [Controls](#controls) at its foot, and on the right is the **Notes** column. The button at the right end of the title row, beside **Export**, hides that column (<kbd>⌘J</kbd>).

## While it is being made

A film your AI is still making opens like any other, also before there is anything of it. While there is nothing to look at, the picture is a spinner with how far it has come: **Waiting for your AI to start**, **Planning the film**, **Building scene 2 of 5**, **Rendering a first preview**. Its scenes show on the tracks as they are planned and written. As soon as there is something to see (a HyperFrames film's first written scene, or a first render) the picture is the film, and a **Building** pill in its top-right corner says where your AI is; point at it for the whole line. The pill goes when the film is complete, or when nothing has changed for a few minutes. **Export** shows once the film is complete.

If your AI stops and nothing has come, the spinner goes and the picture says so. It says so too when a film has begun but nothing has changed for a few minutes. If your AI is on another film instead, or made or changed one while this one was waited for, **Open** with its name takes you to it. If not, ask your AI again, or start a new film with **New film**.

A HyperFrames film is complete once all its scenes are written, a Remotion film once it has a render.

## The scene it borrows

Under the reference is its film and scene, **Breakdown** (what the scene does, shot by shot), **Swap** (pick another scene from the Library), **Remove** (stop borrowing it), a pin and a button to hide it (<kbd>H</kbd>). Point at the reference's picture for a moment and it grows to the film's size until the pointer leaves it; the pin keeps the film and the reference the same size, side by side, on every film until you unpin it. A scene that borrows from more than one has a tab for each; the x on a tab stops borrowing it. A scene's **⋯** has **Stop borrowing** too. A scene that borrows nothing says so and offers **Borrow a scene**.

**Before** (<kbd>B</kbd>) plays the same moment of the scene in the last version, in step, in the same place. **Pick a version** chooses an older one.

## Leave a note

Click the picture: a note at that spot and that moment. Write it and press <kbd>Enter</kbd>; it is saved on the film at once, with its scene, frame, version and spot, so your AI knows exactly where you mean. Its number sits on the picture while that moment plays, and as a dot above the scene. On a HyperFrames film playing live, the note also says what is under your click, such as **On scene 3's heading "One place for every client"**, and outlines it on the picture, so you can see that it picked the right thing. The x beside it drops the name and keeps the spot. A rendered video and a Remotion film give the spot alone. <kbd>N</kbd> leaves one at the playhead. Drag across the ruler to leave one on a stretch of time.

Drag a picture from the Assets foldout onto the film to leave a note that uses it there.

The **Notes** tab lists the open notes. **Copy notes prompt** copies every note you have left (on the picture, on a scene, words you changed and sound notes) as one prompt to paste into a chat with your AI, and marks them sent. At the top, a dot says whether an AI is listening, and who, when it gave its name (`spliced film watch <slug> --by "Claude Code in Terminal"`); the gear sets **Auto** (an AI picks notes up as you add them, while `spliced film watch` runs) or **Manual** (you send them). Your AI's answer shows under the note, and **Reply** answers it. The **Notes** foldout on the left has Open and Done; done notes are grouped by the version that fixed them, and **Reopen** puts one back.

## Change words, lengths and colours by hand

In a HyperFrames film you can change a scene's words, how long it lasts, and the film's colours and typefaces yourself, whether it is made from a [plan](rendering.md#a-hyperframes-film-as-a-plan) or [written as code](rendering.md#a-hyperframes-film-in-code). The change is in the film at once and the live preview shows it: no AI, no render.

- **Words**: open the **Words** foldout. The scene you are on has a box for each of its words: the heading, the line below, each point of a list, a number. Type, and it is saved when you pause. Text goes in as plain text. Words between `*stars*` are in the accent colour and words in `[brackets]` sit in a box: you can reword or remove those, and your AI can add new ones. If your AI changes the same words while you are typing, its words stay in the film and the box says they have changed: click outside the box, look at the film, then change them again.
- **Length**: drag a scene's right edge on the **Scenes** track, or type the seconds under its words. <kbd>Esc</kbd> while you drag leaves it as it was. The scenes after it move along, and so do the sounds that start there and your open notes on the live film. A sound that starts earlier, like music under the whole film, stays where it is: Spliced never cuts it, and tells you what no longer lines up, at once and under the scene's length.
- **Colours and typefaces**: open the **Profile** foldout. **In this film** has the background, the text, the accent and the quiet text, and the typefaces of the headlines and of the other text, for the whole film. Click a colour to pick another, or type one such as `#FF5500`. A typeface is one of the profile's own or your system's. The change is this film's alone: its [profile](profiles.md) stays as it is, and **Reset** gives you the profile's own back. If a colour makes text hard to read on the background, Spliced says so and leaves the choice to you: it asks for the contrast WCAG 2 does at level AA, 4.5 to 1 for text and 3 to 1 for the accent.
- **Undo**: <kbd>⌘Z</kbd> takes back your last change, whichever of these it was, and <kbd>⇧⌘Z</kbd> does it again; the two arrows beside the ruler do the same. It works after you close the film and open it again. If the last thing you typed before closing couldn't be saved, Spliced says so the next time you open the film. It only takes back your own changes: when your AI has changed the same thing since, that stays, and Spliced says so.

Your AI is told what you changed, so it keeps it. If it replaces something of yours, it is told that too. A locked scene has to be unlocked before you change its words or length. A colour or a typeface is the whole film's, so it changes locked scenes too, and the foldout names them.

A scene with colours of its own keeps them, and so does a scene written as code inside a plan. The foldout says which.

In a film written as code, some of this depends on the code:

- **Words** have a box when the code asks Spliced's kit for them, which is how your AI is told to write plain lines. Other words, like a line with one word in another colour, a list or a counting number, are a note for your AI, and the scene says so. A box can't be left empty, holds up to 200 characters, and `<` can't be typed. If your AI later writes another line there, its line shows.
- **Lengths** can be changed when the film's page only puts its scenes one after another, as the kit writes it. A page with timing of its own keeps its lengths in its code, and the scene says so.
- **Colours and typefaces** can be changed when the code takes them from the profile, which is how your AI is told to write. One the code never asks for can't be, and colours typed straight into a scene's code stay as they are. The foldout says so for each.

Films made before this have boxes once your AI has moved their words to the kit; ask it to.

Spoken words are still a note, because the voice has to be recorded again. So are the words of a scene written as code inside a plan, and of a Remotion film.

## Lock a scene

Right-click a scene on the track, or its ⋯, for its menu: leave a note, loop it, borrow or swap a scene, see its versions, copy its time, and **Lock**. A locked scene has a lock on the track: your AI reads LOCKED on it in `spliced film status` and `spliced film context`, and asks you before changing it. Locking is yours: your AI's Spliced tools refuse to lock or unlock a scene.

The track also says what is going on: a moving line on a scene your AI is building, and a dot on a scene that changed since you last watched it (play it to clear the dot).

Underneath, a scene still has one of five statuses, which `spliced film status` shows: `todo`, `wip` (being built), `review` (rendered, waiting for you), `changes` (you left notes) and `approved`, which is a locked scene. Your AI sets the first three as it works.

## The foldouts

| Foldout | What is in it |
| --- | --- |
| Words | Every scene's words on screen, one line each; the scene you are on opens with its words, and what is spoken when the film has a voice. Click another to open it. Edit them here: in a film made from a plan the change is [in the film at once](#change-words-lengths-and-colours-by-hand), in any other it is saved for your AI to pick up |
| Assets | This film's pictures and clips, the ones you added in [Assets](assets-and-folders.md) (**Project assets**), its profile's, the house ones, and your uploads. Search, filter, **Add** a file, or drag one onto the picture |
| Music | The film's music with its tempo, which cuts miss the beat, and your project's other music to play from the playhead; **Use** leaves a note. |
| Profile | The [profile](profiles.md) the film is made in: its colours, type and latest rules. Type a rule and press <kbd>Enter</kbd> to teach it one |
| Notes | Open and done notes |
| Versions | Every render of the film, and for the scene you are on, that moment in each version |
| Controls | Speed, loop, steps, the reference and what you hear ([below](#controls)) |

## Controls

**Controls**, at the foot of the list on the left, holds what you set while you watch: the speed (0.25, 0.5, 1 or 2), looping the scene, stepping a frame or a second, the exact time with **Copy**, the reference **In step** with the film or at its **Own pace**, the film's and the reference's volume, and the main keys, with **Change them in Settings** (hover the line for every key).

<kbd>T</kbd>, or <kbd>Shift</kbd>-click on the time or the tracks, copies the exact time in a form any AI can find: `demo / scene 2 "Demo" @ 0:07.20 (f216, 1.20s into the scene) in v4`.

## Export

**Export**, at the right end of the title row while a film is open, or <kbd>⌘E</kbd>, asks which shapes you want, which format (**MP4** or **GIF**) and which size: for a video **720p**, **1080p** or **4K** where the film's size allows, and the film's own. The film's own shape and size are picked, as an MP4. Under them is how many files you get and how long the film is.

Press **Export** in the sheet to save the video. If the render on screen is already that size it is saved as it is; otherwise the whole film is rendered first, and the button in the title row shows how far it has come while you keep working. In the Mac app the file goes into your Downloads folder and is shown in Finder; in a browser it downloads. <kbd>Esc</kbd> closes the sheet.

### One film, several shapes

Tick **Wide** (1920x1080), **Tall** (1080x1920), **Square** (1080x1080) or **Portrait** (1080x1350), as many as you need. It stays one film: each shape is laid out from it when you export, with no AI, and saved as a file of its own.

- **A line that doesn't fit**: when you tick a shape, Spliced lays the film out in it and checks its words. If one falls outside the clear area, the sheet names it, with **Ask your AI to fix it** to copy a request for that shape. You can export it all the same. If you press **Export** before the check is over, you are told when the film has been exported. The line also stays under that shape in **Versions**, until the film changes.
- **Which films**: films made from a plan, and films written as code whose scenes are made to fit every shape, which is how new ones start. An older film written as code has its own shape only, with **Ask your AI to make it fit every shape** to have that done once. Remotion films and films made of clips export in their own shape.
- **Where they are**: under **Versions**, below the version each was made from, with **Save**. When the film changes they say **Out of date**; export again to bring them up to date. They are in the film's `renders/shapes/` folder.

Portrait has no 4K: it is made in its own size.

### A GIF

Pick **GIF** under **Format** for a file that plays by itself, over and over, in a page, a chat or an email. It has no sound, and it is the whole film at 15 frames a second.

- **Sizes**: **360p**, **480p** (picked for you) or **720p**, counted on the film's shorter side and never larger than the film. Each card says about how large the file will be, once Spliced has tried a few seconds of the film.
- **Large files**: a GIF is far larger than a video of the same film. From about 15 MB the sheet warns you, because many places won't take one that large, and says whether a smaller size helps or MP4 is the way. You can export it all the same.
- **How it is made**: from a finished render, so it takes seconds when the film has one that is up to date. Otherwise the film is rendered first. Other shapes are rendered in turn, then made into GIFs.
- **Where they are**: under **Versions**, below the version each was made from, with **Save**, and in the film's `renders/shapes/` folder.

### Sizes

Remotion films render at any of these sizes. A HyperFrames film renders larger only by a whole multiple, so one made at 720p has no 1080p, and a shape other than 16:9, 9:16 or square has no larger size; a smaller size is the full render scaled down.

## Keys on a film

| Key | What it does |
| --- | --- |
| <kbd>Space</kbd> | Play or pause |
| <kbd>←</kbd> and <kbd>→</kbd> | Previous scene, next scene |
| <kbd>Shift</kbd> <kbd>←</kbd> and <kbd>Shift</kbd> <kbd>→</kbd>, or <kbd>,</kbd> and <kbd>.</kbd> | Back and forward one frame |
| <kbd>↑</kbd> and <kbd>↓</kbd> | Faster, slower |
| <kbd>L</kbd> | Loop this scene |
| <kbd>H</kbd> | Show or hide the reference |
| <kbd>S</kbd> | The reference in step with the scene, or at its own pace |
| <kbd>B</kbd> | Before: the last version of this scene |
| <kbd>V</kbd> | With Before open, swap it with the picture |
| <kbd>N</kbd> | A note at this moment |
| <kbd>T</kbd> | Copy the exact time |
| <kbd>M</kbd> | Sound on or off |
| <kbd>F</kbd> | Full screen |
| <kbd>⌘E</kbd> | Export: save the film as a video or a GIF |
| <kbd>⌘J</kbd> | Show or hide the right column |
| <kbd>=</kbd>, <kbd>-</kbd> and <kbd>0</kbd> | Zoom the tracks in, out, and back to the whole film |

Every key can be changed in Settings.

## More on the film screen

- **The film's ⋯ menu**, under the picture, says what the film is made with and where it is, and lists any warnings (a version that is out of date, a scene with no window). It has **Rename…**, **Copy notes for another AI**, **Copy the exact time**, **Move to folder…**, **Open the film's folder**, the render on screen in Finder and **Delete film…**.
- A version whose chip says **out of date** was rendered before the plan's timing or the code changed; its title says which.
- **A scene's ⋯ menu** has **Copy a prompt for this scene**.
- **The tracks zoom** with <kbd>⌘</kbd>-scroll or a pinch, or <kbd>=</kbd> and <kbd>-</kbd>; **Fit** (or <kbd>0</kbd>) brings back the whole film. A scene the version on screen lacks plays the newest version that has it.
- **A cut or a sound effect** on the tracks opens a menu: **Note on this cut**, **Put it on the beat**, **Copy the exact time**. Sound notes are listed under Notes. A film with voice has a **Voice** row under Music.
- **Drag across the ruler** to note a stretch; **Loop this stretch** plays it over and over.
- **Listen to one track**: Controls, under **Listen**, has a mute and a level for **Music**, **Voice** and **Effects** when the film keeps them as separate tracks. <kbd>Alt</kbd>-click a speaker to hear only that one; **Back to the film's mix** plays the render as it was mixed. A film whose sound is one mix says so. It changes only what you hear.
- **Restore this version** in Versions, for the whole film or the scene under the playhead, leaves a note asking your AI to make it like that version again. No file is swapped.

## Folders and workspaces

Studio groups films by [folder](assets-and-folders.md), and **Filter** shows one folder or everything. A film being made in another git worktree (a Conductor workspace, say) or in your main project folder is listed under **In other workspaces** until its branch is merged; its open button takes you there. See [Render and review](rendering.md).
