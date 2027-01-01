# What's new in Spliced

The newest change first. Each entry: a `## ` title, the date on the next line, one line in *italics* that says
it in a sentence, then a paragraph or two, and a picture if it helps (`![what it shows](changelog/name.jpg)`).
Written for the person using Spliced, not the person building it. The app shows this file under What's new, at the
foot of the sidebar.

The entries What's new opens with are named here by title, newest first: the new features and changes a person would
notice and want to know about. Not a fix, not a detail, not something only for who writes a plug-in: those are in the
whole list, one click away. An entry that is one of them adds its title at the top.

<!-- highlights
Your AI asks for Blender with a switch
Add references from inside a collection
The Library's bar is on every view
Add files to Assets without picking a film
Spliced asks you before your AI gets more freedom
Export a film as a GIF
Export one film in several shapes
Update a project's packages from the app
What your AI may do is your choice
Change a film's colours and typefaces yourself
Change words and lengths in films written as code
Change words and scene lengths yourself
A note names what you clicked
Your AI sees how a scene moves
Your AI asks before it deletes
Deleted things go to the trash, and come back
What's new is short, and tips wait a moment
One way to make voice, music, sound, pictures and 3D
Films made of clips and frames
References beside every scene of a new film
Skills, in Settings
Storyboards with timings, and fixes one at a time
Your own music and sound effects
New profile in one step
Watch a film being made
Export asks the size
A simpler film screen
Your films is now Studio
A calmer Library, Films and Studio
A brand from a website: its real logo, type and pictures
Export a film from Studio
3D in your films
Workspaces, in Settings
Collections: gather scenes into mood boards
-->

## A film's sound script runs locked in on a Mac
2027-01-01
*The `sound_events.py` of a film now reads your project only, and can't change anything in it by itself.*

`spliced soundkit sfx` asks that script which sound plays when, and Spliced makes the sounds. On a Mac the script now reads this project and nothing else of yours, uses the Python packages Spliced brings and no others, and has no web. If yours reads a file from another folder, put the file in the project. If it needs a package or a file it can't have, Spliced names it; if it stops on anything else, you get the error's own words. Either way nothing is changed.

When the command itself runs inside an AI's own sandbox, the script runs there, with that sandbox's limits, and the command says so.

## Test frames of a Blender scene go through the app too
2026-12-30
*Your AI can try a scene before it renders all of it, also from inside its own sandbox.*

While Spliced is open, the app does the renders of Blender scenes your AI asks for with `--background`, and now also those
with `--test`, `--beat` or `--no-assemble`. The same switch, lock and queue apply. A note your AI writes with a render, and the
notes that render closes, now come along when the app does it.

The `spliced` command from npm now starts Python clean: Python settings of your own, such as `PYTHONPATH`, and packages in your own site folder (`pip install --user`) stay outside it. If you name a Python with `SPLICED_PYTHON`, it has to be a whole path, outside the folder you run the command in. A name alone, such as `python3.13`, is passed over.

## Your AI asks for Blender with a switch
2026-12-29
*On a Mac, your AI renders Blender scenes only when you have turned Blender on, and Blender sees only your project.*

**Settings**, **Connected tools** has a switch for Blender, off until you turn it on, for one project at a time. If your AI rendered Blender scenes before, it stops once and tells you where the switch is. Your own **Export** works without it. If you let your AI run any program in a project, it can use Blender there too, and the row says so.

Blender now runs inside a lock on a Mac, for your renders too: it reads this project and none of your other files, saves in the scene's take, and has no web. A scene that uses a texture or another file from outside the project isn't rendered until the file is in the project or packed into the `.blend`; Spliced names the files. The Blender in your Applications folder has to be the one from blender.org.

These choices, and the limits under AI models, are now always kept in your account's own `~/.config/spliced`. If you set `XDG_CONFIG_HOME`, the rest of your Spliced settings stay there, and you turn off any limit once more in Settings.

## Connected tools, in Settings
2026-12-29
*A page for the apps on your Mac that your AI may use. Blender is the first.*

**Settings**, **Connected tools** has a switch for Blender, off until you turn it on, for one project at a time. With Blender not on your Mac, **Get it** opens Blender's own download page.

<!-- release 1.21.0 2026-12-31 -->

## On Linux, your own delete is no longer refused now and then
2026-12-30
*Spliced sometimes couldn't tell that the click came from your browser, and asked you to try again.*

It could happen when the browser was busy at that moment, also with other clicks only you may make. Nothing was lost, and a second try worked. Macs weren't touched by it.

## A film's screen stops waiting when your AI is done
2026-12-30
*If your AI went on with another film, or stopped with nothing made, the film's screen now says so.*

It used to go on saying **Waiting for your AI to start**, also after a reload. Now, if your AI works on another film instead, a button opens that one. If nothing came, you can ask your AI again or start a new film. A film left half made says that too, instead of a spinner that never ends.

## Your AI looks at its Blender test frames
2026-12-30
*Before it asks for a long Blender render, your AI sees its test frames as a picture and fixes what is wrong.*

A test renders the first, middle and last frame of a scene. Your AI got only the time they took. Now it gets the frames too, under the scene you want it to borrow from, and Spliced's guide asks it to fix the worst thing it sees and test again. The guide also has a short part on light, materials and what the eye lands on. Your brief and your profile still come first. To see the frames yourself: `spliced film sheet <film> --beat <scene>`.

## A plug-in can say which renders are used again
2026-12-29
*A plug-in is asked before a finished render is used for a GIF, a shape or an export, and can have the film rendered instead.*

With Spliced by itself nothing changes. The docs page for plug-ins has the details.

## Blender scenes save only in your project
2026-12-29
*Before a Blender scene renders, Spliced looks at where its file would save things.*

A `.blend` with a File Output node that saves outside the scene's own take, or with a simulation cache outside the project, is no longer rendered. Spliced says which node or object it is and what to change. A cache beside the `.blend` works as before. Freestyle's Python scripting mode isn't rendered; use the Parameter Editor.

## Add references from inside a collection
2026-12-29
*A picture, a GIF or a clip you add with a collection open goes into that collection, and into the Library.*

A collection now has **Add reference** too, and you can drop files on it. They go in as soon as they are uploaded, even if you have moved on by then. A film or a folder goes to the Library only, and Spliced says so: add a film's scenes to the collection once it is in. Beside an open scene, a collection's search, **Filter** and **Sort** now stay in sight.

## The Library's bar is on every view
2026-12-29
*Films, Moves, Styles and Moments keep the Library's bar: search, filter, sort and Add reference.*

**Films**, **Moves** and **Moments** can now be filtered and sorted like the Library, with the same **Filter** and **Sort** buttons: a filter keeps the films, moves or moments with a scene that matches. Moments has a search. **Add reference** is on all of them, and on **Styles**. What you search for, filter by and sort by goes along as you click from one view to the next in the sidebar.

## Add files to Assets without picking a film
2026-12-29
*Drop a picture, a clip or a sound on Assets and it is in your project. There is no film to pick.*

**Add files** and a drop on **Assets** now keep the file with the project, in `assets/uploads/`, and show you where it landed. Use it in a film when you want to: an open film lists your pictures and clips under **Project assets** in its Assets foldout, and your sounds in Music. Assets says which films use each one. Dropping a file on an open film still adds it to that film, and files already in your films stay where they are.

## Check for Updates says when it couldn't check
2026-12-28
*In the Mac app, a check that got no answer said "Spliced is up to date". Now it says it couldn't check.*

When you are offline, or the place new versions come from doesn't answer, **Check for Updates** in the Spliced menu and in **Settings** says so and why. "Up to date" now means it really asked. What is offered, and when Spliced looks by itself, is as before.

## Stopping Spliced no longer says that Python quit
2026-12-28
*With Spliced started from a terminal, a Mac now and then said "Python quit unexpectedly" when you stopped it. It doesn't any more.*

This is about `spliced open`, with or without `--background`. When you stop Spliced, it now also finishes what you just asked for, a save for example, for up to two seconds before it goes. A render, an import or an update of a project's packages goes on by itself, as before.

## A plug-in can add to Settings, AI models
2026-12-27
*A plug-in can show the AIs you use, and rows of its own beside the limits, in Settings, AI models.*

With Spliced by itself nothing changes. With such a plug-in the section opens with **Your AIs**, then **What your AI may
do** with Spliced's own switches first. The docs page for plug-ins has the details.

## Spliced asks you before your AI gets more freedom
2026-12-26
*Turning off a limit on what your AI may do now takes your yes in a window of Spliced's own.*

The switches in **Settings**, **AI models** used to ask in the page. Now Spliced opens a small window of its own that names the limit and the project's folder, with **Keep the limit** chosen already. Closing it, or not answering for two minutes, changes nothing. Bringing a limit back asks nothing. On a computer without a screen, or on Linux without the program `zenity`, the limits stay on.

## Export a film as a GIF
2026-12-26
*Export has a new choice, Format: MP4, or a GIF that plays by itself.*

Pick GIF in the Export window for a page, a chat or an email. It loops without sound, in three sizes, and each says about how large the file will be, with a warning when it is too large for many places. A film that is already rendered becomes a GIF in seconds. It works for every shape you tick, and the files are under Versions.

## Adding a film without uv says what to install
2026-12-26
*When uv isn't on your computer, the import says so and how to get it.*

Spliced runs its imports with a small program called uv. Without it, adding a film showed an error code and left the film at "Waiting to start". Now the film says that uv is missing and what to run (`brew install uv` on a Mac with Homebrew, a link otherwise). Install it, then press **Retry**. Uploads, folders and profiles say the same.

## Chat apps start Spliced the same way every time
2026-12-26
*A chat app you connect starts Spliced's tools the same way, whichever folder it starts them in.*

What `spliced connect` and Connect your AI write into a chat app no longer depends on the folder the app starts it in. An app you connected before keeps its entry as it is: run `spliced connect <app>` again to renew it, then quit and reopen the app. If you run Spliced through `npx`, installing it once with `npm install -g spliced-app` makes a connected app start faster. An import read by a background session now runs its commands with the Spliced that started it.

## Films and stems run with the tools Spliced names
2026-12-26
*Checks, looks, renders and stems use the packages Spliced asks for, whatever a project's folders hold.*

A film made with HyperFrames is checked, looked at and rendered with the HyperFrames version this Spliced was tested with, and a song is split into stems with Demucs in an environment of its own. A copy of either in the project or in a film's folder is not used, and neither are the npm settings there. If you installed HyperFrames yourself for your whole computer, or point `HYPERFRAMES_CLI` at a copy, that one is still used, as before.

Spliced's own tools now use the programs installed on your computer, not ones inside a project. If you have `ffmpeg`, `yt-dlp` or `uv` only in a project's own Python environment, install it for the whole computer: `spliced doctor` says how.

## Background imports load only your own Claude Code settings
2026-12-25
*An import read by a background session no longer loads the settings, hooks, skills or servers a project brings.*

If you let Claude read your imports in the background, each session now starts with your own Claude Code settings only. The project's hooks, skills, commands, agents and MCP servers stay out of it. Your own skills, commands and MCP servers aren't loaded there either; your settings and the hooks in them are. What the project's settings deny, or would ask you about, is refused, and if those rules can't be read or passed on, the import says so and no session starts. The session is asked to read the project's AGENTS.md or CLAUDE.md first. Your own sessions in the project work as before.

## The Profile panel's names keep clear of their boxes
2026-12-25
*In a narrow window, a colour's or a typeface's name no longer runs into the box beside it.*

When the window was small, names like Headlines and Background ran up against their boxes in a film's Profile panel. The boxes are a little narrower there now, so every name has its room.

## Your AI can finish the film it wrote
2026-12-25
*A new tool renders a film made from a plan, and says how far it is.*

Once a film from a plan looks right, your AI can render it with `film_finish`. The video appears in Studio like any other render. Asking twice for the same version gives the same video, so nothing is rendered again for no reason.

## Your AI can look at a film before it is rendered
2026-12-25
*A new tool shows your AI a frame of each scene, and what is wrong, without a render.*

When your AI writes a film from a plan, `film_look` gives it a picture of each scene and a short list of what to fix: words that run over, colours too close to read, a line that goes by too fast. It takes seconds for a short film, so it can put things right before you wait for a render.

## Your AI can write a film from a plan
2026-12-25
*An AI connected to Spliced can start a film from ready-made scenes, change it and read it back.*

Three new tools, `film_start`, `film_write` and `film_plan`, let your AI put a film together from titles, lists, numbers, charts and pictures from your library, with no code. If you change the film while it works, its next change is refused until it has read yours, and a scene you locked stays as it is. It can also start from a copy of a film you have, and leave that one alone. Films you have work as before.

## Export shapes with scenes kept in another folder
2026-12-25
*A film with a scene linked in from somewhere else exports tall, square and portrait like any other.*

If a film uses a scene you keep in another folder and linked in, Export used to say the film was made for one shape only, even when the scene fits them all. It reads the scene now. And when a shape can't be saved, nothing of it is left under **Versions**.

## Typing never replaces words your AI just wrote
2026-12-25
*Your AI changing the same words or length as you type no longer goes unseen.*

When your AI changed a scene's words at the very moment you were typing over them, your typing could take their place without a word. Your AI's words stay in the film now, and the box says they have changed, for as long as you stay in it. Click outside the box, look, and change them again if you still want to. The same goes for a scene's length. **Esc** now always puts back what the film has.

## A click Spliced can't trace deletes nothing
2026-12-25
*It leaves everything as it is and says so, instead of taking the click as yours.*

Deleting, answering what your AI asked to delete, and changing a film by hand are yours alone. Spliced looks at which program a click comes from to know that. When it couldn't find out, it took the click as yours. Now it changes nothing and tells you. On Linux it has a second way to look, so a computer without the `ps` command works as before. A limit on what your AI may do can still be turned back on.

## A limit you turn back on stops what ran without it
2026-12-25
*An AI session that doesn't end when it is asked to is ended for good a few seconds later.*

When you turn a limit on what your AI may do back on, or cancel an import, Spliced asks the session to stop. One that takes no notice is now ended after five seconds, with everything it started. A Cancel that came at the very moment an import wrote down where it was could be lost; it holds now. If one import can't be marked as cancelled, on a full disk for example, the others are still stopped, and Settings says what happened. It also says when a session couldn't be stopped, and that restarting your computer ends it. A cancelled session that was still running when Spliced closed is ended the next time Spliced starts.

## A file that failed stays said while the others are saved
2026-12-25
*Exporting several files no longer hides that one of them went wrong.*

When one file of an export couldn't be finished, "Downloading" for the next one took the message away before it could be read. It now stays, and the files after it are saved all the same.

## The Music track says when it can't read the sound
2026-12-25
*If a film's sound can't be analysed, you see why and can try again.*

The first time Spliced looks at a film's sound, it fetches the tool that does it. Without a connection that failed quietly, and the **Music** track stayed empty for as long as the film was open. The track now says what went wrong, with **Try again** beside it. The **Music** foldout says the same.

## A cancelled import says it was cancelled
2026-12-25
*Cancelling an import no longer shows up as a failure now and then.*

When you cancelled an import while your AI was reading a film, or turned a limit on what your AI may do back on, the import could say it had failed. It says **Cancelled** now. An import cancelled just as your AI starts on it is stopped as well.

## A colour you type never replaces one your AI just changed
2026-12-25
*The colour boxes in Profile now hold to what you saw when you began.*

If your AI changes a colour while you are typing another over it, the AI's stays, and you are told it has changed since you opened it. Type yours again to put it there after all. Clicking into a colour box and out again changes nothing. And a scene whose length has many digits can be changed by hand the first time you try.

## An SVG brought in keeps to itself
2026-12-25
*Every SVG Spliced cleans is now checked the same, stricter way.*

An illustration in a film, a logo from a website and a logo among a profile's files are all cleaned before they are used. All three now go through one check, and nothing in the cleaned drawing asks for anything outside it: only its own parts, or, in a profile's logos, a picture held in the file. A logo that can't be read well enough to be checked is left out. Names, colours and typefaces in a film's plan are checked to their last character.

## Clearer words when a hosted render can't be saved
2026-12-25
*It says what to do, not what the machine said.*

When Spliced runs on a machine that isn't yours and a render has nowhere to go, it now says so plainly and tells you who to ask. On your own computer it still names the folder to look at. And a storyboard command that runs just as the app closes carries on, instead of stopping with an error.

## New film stays empty when you leave a film early
2026-12-24
*A film you just opened no longer draws its tracks on New film.*

Go from a film to **New film** while the film's music is still being read, and that film's music and time ruler used to turn up under "Untitled film", where **Add a scene** should be. They stay with their own film now.

## The smallest window has room for everything
2026-12-24
*At 900 by 600, Export's button is always there and nothing runs over its neighbour.*

In the smallest window, the Export button stays in place while the choices above it scroll, the Live button under a film keeps to its own room, and "No reference yet" on a new film is said whole. The rows in Export fade at an edge that has more past it, and the time under a film says in its tip how long the film is. In light, the warning that a line doesn't fit a shape is dark enough to read.

## A batch says which rows made no video
2026-12-24
*When some rows of a batch fail, the render ends as failed and names them.*

`spliced film render <film> --batch rows.json` used to end as if all was well when a row failed, a missing picture for one. Now it says how many rows made no video and which. The videos of the other rows are kept, and the batch's `manifest.json` has the reason for each.

## Links are opened with more care
2026-12-24
*A link you add is checked each time it leads somewhere else.*

When you upload a picture by its link or read a website into a profile, a page on the public web can no longer send Spliced on to an address on your own network. An address you give yourself still works, your own `localhost` too. A link that is passed on more than five times is given up on. On hosted workspaces only public web addresses are opened, and a website is read without screenshots.

On hosted workspaces a film's scenes and sounds are the files in its own folder. On your own computer nothing changes: a folder of sounds or pictures you have linked into a film works as before.

## Export one film in several shapes
2026-12-24
*Tick wide, tall, square or portrait, and get a file of each from the same film.*

![The Export sheet with three shapes ticked](changelog/export-shapes.jpg)

**Export** now asks which shapes you want. It stays one film: each shape is laid out from it and rendered when you ask, with no AI
and nothing to keep in step. When you tick a shape, Spliced checks that the words fit, names a line that doesn't, and gives you a
request for your AI. You can export it all the same. The files are listed under **Versions**, marked **Out of date** when the
film changes.

It works for films made from a plan and for films written as code to fit every shape. An older film written as code gets a request that
has your AI make it fit, once. Remotion films and films made of clips keep their own shape for now.

## Hosted workspaces take references as links and files
2026-12-23
*On hosted workspaces, importing from a folder on the machine is off.*

A workspace that runs on a server takes references as web links, or as files you choose or drop. Bringing in a whole folder, or a file by
its path, is for Spliced on your own computer, where nothing changes.

That holds wherever an import starts: in the app, with **Retry** on an earlier one, or when your AI asks for it.

## The Mac app keeps answering while it makes a workspace
2026-12-23
*New Workspace no longer freezes the app when it takes a while.*

The first workspace on a new Mac can take a few minutes, because Spliced may have to fetch Python first. The app used to stand still
until that was done. Now its windows go on working, and a small panel says what it is making. If it can't be made, the app says why
and leaves no empty folder behind.

## See whether a film's words fit every shape
2026-12-23
*One check lays a film out wide, square, portrait and tall, and names the words that don't fit.*

`spliced film check <film> --shapes` is for films written as code whose scenes are made to fit every shape. It looks at
each line where it last stands in full, in all four, and says which words are outside the clear area, off the frame or too small to read on a phone,
in which scene and shape, and by how much. Nothing is rendered, and the film isn't changed. Your AI can run it too.

## Update a project's packages from the app
2026-12-23
*When a new Spliced brings a newer Remotion, your project gets it with one click.*

A project made with Remotion used to stay on the version it started with, with a command to run if you wanted the newer one. Now the
app asks once, and **Update packages** does it, together with the film kit's own files. The button stays in **Setup** if you
say **Not now**. The new packages go in only when your films build with them; if anything fails, the project is as it was, with
the reason and **Try again**. Versions you chose yourself are left alone, and Setup says so.

Opening a project is safer too: installing its packages no longer uses the npm settings that came with the project, and runs none
of the packages' own install scripts. A project that needs its own package registry says so in Setup, with the command to run.

## New films written as code are made to fit every shape
2026-12-23
*Your AI measures a new film from its frame, so the same code can be wide, tall, square or portrait.*

Until now your AI sized a film written as code in pixels, for the one shape you asked for. Now it is asked to measure from the
frame, and to say in each scene what has to move, such as two columns that stack in a tall film. For another shape it then
changes the frame's size, not the layout. Nothing extra is made or rendered. The film check names a scene that still has sizes
for one shape, and the films you have stay as they are.

The scene a new film starts from looks a little different in wide: its words begin closer to the left edge, and its second line
is slightly larger, because it was below the smallest size that reads well.

## Tall films use more of their frame
2026-12-23
*In a tall film made from a plan, words, cards and charts are larger, and scenes that fit are centred in the clear area.*

A 9:16 film keeps its words out of the bottom third, where TikTok, Reels and Shorts put their own text and buttons. In
the area above it, scenes used to start at the top at one size, which left many of them small. Now a scene of words,
cards or bars is drawn larger, up to 1.6 times, as long as all of it fits, and scenes that fit are centred there. A tall film
you already have changes the next time it is compiled: when you or your AI change something in it. Wide, square and
portrait films stay as they are.

## What your AI may do is your choice
2026-12-23
*A project's `spliced.json` can no longer give your AI more freedom. You can, in Settings, AI models.*

When Spliced starts your AI for you, it is limited to Spliced's own commands and this project's files. Code in the project can
still do more, so open only projects you trust. Letting your AI run any program used to be a line in `spliced.json`. Now it is a
switch in **Settings**, **AI models**, kept on your computer for each project, and a project's `spliced.json` can't turn it on. If a project had that line, its limits are back until you turn it on.

A session Spliced starts in the background no longer edits a `library` or `profiles` folder you keep on another disk and link in.

## Tall, square and portrait films fit their frame
2026-12-23
*A film made from a plan keeps its words readable and its pictures inside the frame in every shape.*

In a tall, square or portrait film, a long word could break in the middle, a phone could push its heading off the frame, and a
chart could be squeezed flat. Now a headline is set as large as its longest word allows, though never smaller than the text
under it: a word or a web address too long even for that goes over two lines. Words and a picture stack where there isn't
room side by side, and a phone or a laptop takes the room its words leave. A film you already have in one of these shapes
changes the next time it is edited. Wide films stay exactly as they were.

## What a plug-in replaces can be put back
2026-12-23
*A plug-in that replaces a file or settings of yours can keep yours in the trash first.*

**Restore**, in Settings, Trash, swaps the two: yours goes back, and what was there goes to the trash. **Undo** swaps them again. The
list calls them a replaced file and replaced settings, and says who replaced them and how big they are.

## A film not built yet knows which scene you chose
2026-12-23
*Before a film has anything to play, a note goes to the scene you chose, not to the first one.*

In a film just made from a storyboard, a note, a copied time and the arrow keys all acted as if you were on scene 1, whichever scene you
had chosen. They now go by the scene you chose, and so does what a chat beside the film is told.

## Undo stays after you delete something in a shared Spliced
2026-12-23
*The message that says it is in the trash keeps its Undo, when your team's Spliced runs on a server.*

There, a storyboard you let your AI delete, or a film you deleted yourself, was told to you a moment later as somebody else's change, and
that message took the place of the one with **Undo**. Now your own click is yours, and so is **Undo**: it says what is back. What other people delete is still said, with their name.

## Files are saved more carefully
2026-12-23
*A save that can't finish leaves the file as it was, and a file that leads outside your project is left alone.*

Spliced now saves its files in a project through a fresh temporary file, which takes the old one's place in one step. Renders and
films added from a link are made apart, then put in their place in the same way. What a render that was cut short left behind is
no longer listed as a render, and is cleared away after a day. If Spliced's own cache folder is locked, a render
stops and says so. If one of a project's files is really a link to
somewhere else on your computer, Spliced leaves it alone and tells you which one. Folders you keep on another disk and link into a
project work as before.

## Messages keep off the box you write in
2026-12-23
*What the app says while a film is open no longer covers the column beside it.*

The message after a change, and the one that says a file can't be read, now sit under the film's tracks instead of over the right column, so the box you write in there stays free, in a small window too. In Words, a scene's name that doesn't fit ends in dots, with the time beside it whole and the full name in its tooltip. The edge you drag to change how long a scene lasts now has a name screen readers say.

## Spliced needs Python 3.12
2026-12-23
*With an older Python on your computer, Spliced now gets its own instead of failing.*

If the newest Python on your computer was 3.10 or 3.11, Spliced used it and the app didn't start. It now asks for 3.12 or newer, and has
uv fetch one when you don't have it. Without uv, it says in a sentence how to install it. Your own Python stays as it is. On a Mac, a Python from pyenv or conda counts too.

## Change a film's colours and typefaces yourself
2026-12-23
*Pick another background, text or accent colour in Studio, see it at once, and undo it.*

In a HyperFrames film, the **Profile** panel now starts with **In this film**: its background, text, accent and quiet text colours, and the
typefaces of its headlines and other text. Pick one and the live preview shows it: no AI, no render. It is this film's alone, so its profile
stays as it is, and **Reset** gives you the profile's own back.

![A film's colours changed by hand, with a word on an accent that is hard to read](changelog/look-by-hand.jpg)

⌘Z takes back colours, words and lengths in the order you changed them, and your AI is told what to keep. Spliced tells you when text gets
hard to read on its background, and which scenes keep colours of their own.

## Small fixes in Studio and small windows
2026-12-22
*Watching a film being made no longer slows Spliced down, and a small window shows everything.*

While a film was being made, its page asked how it was going more and more often, until Spliced answered slowly. Now it
asks about once a second, and stops when you leave the film. In a Spliced your team shares, a note you leave on the
picture waits to be sent to your AI, as it should; before, it counted as sent already. Escape closes the menu under your
name. In a small window the sidebar's rows keep their height, a storyboard scene's words and Add a reference are whole,
the version stays inside its box with a sign when it is out of date, and the top rows of Assets and the Library are inside
the window, with Add files and the "?".

## Change words and lengths in films written as code
2026-12-22
*The Words boxes and the scene edges now work in most new HyperFrames films too.*

New HyperFrames films are usually written as code, and until now their words were a note for your AI. Your AI now writes plain lines
so that each has a box in the **Words** panel: type, and the live preview shows it. Drag a scene's right edge to change its length.
⌘Z takes either back, and your AI is told what to keep.

Words your AI wrote straight into the code, like a line with one word in another colour, are still a note, and so are lengths in a film that keeps its own timing: the scene says so.
For a film you already have, ask your AI to move its words to the kit.

## Change words and scene lengths yourself
2026-12-22
*Fix a word or trim a scene in Studio, see it at once, and undo it.*

In a HyperFrames film made from a plan, the **Words** panel now has a box for each of a scene's words. Type, and the live preview shows
it: no AI, no render. Drag a scene's right edge on the track to make it longer or shorter. The scenes and sounds after it move along,
music under the whole film stays where it is, and Spliced tells you what no longer lines up.

![A scene made longer by hand, with what that means for the music](changelog/by-hand.jpg)

⌘Z takes back your own changes one at a time, also after you close the film, and never a change your AI made. Your AI is told what you
changed, so it keeps it.

## A file that can't be read no longer stops a film, or the app
2026-12-22
*The app opens, your AI starts and a film renders when one of the project's files can't be read.*

A settings file, a film's plan or a list that couldn't be read could keep the app, your AI's session or a render from starting.
Spliced now goes on without that file. When it is the one with your storyboards or your uploads, the app names it at the foot of the
window for as long as it can't be read, a change to them is refused, and the file stays as it is. The same goes for the file
with a film's notes and scenes, and the one with its takes: a change says which file can't be read, and nothing is written over it.

## A note names what you clicked
2026-12-22
*Click a HyperFrames film while it plays live, and the note says which thing you mean.*

A note used to give your AI a spot, and it had to work out what was there. It now also says what is under your click, such as
**On scene 3's heading "One place for every client"**. You see the name in the note and an outline on the picture before you save. If it
picked the wrong thing, the x drops the name and keeps the spot. A rendered video and a Remotion film give the spot, as before.

## Your AI sees how a scene moves
2026-12-22
*It gets each reference scene as frames in order with their times, and compares every scene it makes with the one it borrows.*

An AI can't watch a film, so until now it knew your references mostly from words and a few stills. It now gets one picture per scene:
12 to 16 frames in order, each with its time, and a line that says when things move and when they stand still.

![A reference scene in motion, and the AI's own scene under it](changelog/motion-strip.jpg)

After every render it gets the same picture of each scene that changed, under the one or two it borrows. It says what still differs and
fixes it, and can call a scene ready for you once it has compared it since its last change. The first version takes longer to arrive because of it.

Your AI also goes from the storyboard straight to building now, unless you asked to see the storyboard first. And when you ask it to
match a reference, the reference wins over the profile. When it can't read your product's code, it uses what is
in your project, says what is missing, and tells you that you can add the code or screenshots there.

<!-- release 1.20.2 2026-12-28 -->

## Voice, sound and new films work again on a new install
2026-12-28
*A new install can again add films to the library, take a film's sound apart and make voice-over.*

Spliced fetches the sound packages these tools need the first time you use them. Two of those packages no longer worked together after one of them was updated on 28 December, and the tools stopped with an error. Spliced now asks for versions that do. If you saw an error that mentions `numpy` or `numba`, update Spliced and try again.

A script in your own project that uses `librosa` can stop the same way, also the example film's `score.py` and `sfx.py` if you added that film earlier. Add `"numba>=0.68"` to the `dependencies` line at the top of the script, and run it again.

<!-- release 1.20.1 2026-12-22 -->

## A security fix: update Spliced
2026-12-21
*This update closes a security gap in how Spliced reads and shows a project's files.*

Please update Spliced wherever you use it: every earlier version has the gap. A film or upload whose file is damaged is now left out
of the Library, instead of stopping Spliced from opening. And a film or scene whose name has a space, or a letter like å, ä or ö,
now opens when you click it.

## Help says which app and version you have
2026-12-21
*An app built on Spliced with a plug-in can now show its own name and version.*

**Settings**, **Help** and the top of **What's new** then start with them, with Spliced's version after. With no such plug-in they
say Spliced's version, as before.

## Back to app leaves Settings again
2026-12-21
*In Settings, Back to app could open a scene on top of Settings, and closing it led back there.*

**Back to app** now goes to the view you were in: the Library, Home or a film. The **Back** arrow in the top row opens the scene over
that view, and closing the scene leaves you there.

## The card your AI asks on goes away when you answer
2026-12-20
*After you answered, the card that asks before a delete could stay on screen until you reloaded.*

What you chose was done, but the card could stay, also beside other films. It now goes as soon as there is nothing left to
answer: when you answer it, when you answer it in another tab, and when its hour is up. If Spliced can't tell whether a
delete went through, it says so instead of saying that nothing was deleted.

<!-- release 1.20.0 2026-12-20 -->

## Your AI asks before it deletes
2026-12-20
*Nothing your AI wants to delete goes before you say yes, on a card that lists all of it.*

Ask your AI to delete a film, or everything, and Spliced now asks you first. A card lists every thing that would go, in one
question. **Move to trash** does it, and you can still put things back. **Keep them** leaves everything as it is, and your AI
is told you said no. Each thing says when your AI asked, and a question you leave for an hour goes away. It works the same for every AI you use with Spliced. Your own Delete buttons work as before.

If an edit empties the file your storyboards and collections are in, or the list of your uploads, Spliced keeps what was
lost in the trash, and **Restore** puts it back.

If you have scripts that delete with `spliced film delete`, `spliced board delete`, `spliced reference remove --yes` or the
like: they now leave a question for you in Spliced instead of deleting, and end without an error. The same command typed in
your own terminal asks you there. New: `spliced delete` takes several things at once.

![A card that lists eight things an AI wants to delete, with Keep them and Move to trash](changelog/asks-first.jpg)

## Deleted things go to the trash, and come back
2026-12-20
*Delete a film, a storyboard, a collection, an upload, a reference film, a profile or a skill, and you can put it back.*

Whatever you delete now goes to your workspace's own trash. **Undo** on the message that follows puts it back, and so
does **Restore** in **Settings**, **Trash**, whenever you like: nothing leaves the trash by itself. A film comes back
with its storyboard and its places in your collections. If you have made something of the same name since, Spliced
never writes over it: a storyboard or a collection comes back beside it as "(restored)", and anything else waits in
the trash until you have moved the new one.

The trash says how big it is, and **Empty trash…** there deletes it all for good, after asking you. Before, a deleted
storyboard, collection or upload was gone, and a deleted film had to be put back by hand from the Mac's Trash. Films you
deleted before this update are still there. What earlier versions set aside inside the project moves to the new
trash by itself.

In a terminal: `spliced trash`, and `spliced trash restore` with a name. Your AI can look in the trash and put things
back.

![Settings, Trash: three deleted things, each with Restore, and Empty trash](changelog/trash.jpg)

<!-- release 1.19.0 2026-12-20 -->

## Films render on a newer Chrome
2026-12-19
*Both engines render with a newer Chrome; an existing Remotion project moves when you upgrade it.*

HyperFrames films now render with Chrome 158.0.8127.107, through HyperFrames 0.10.52. The first HyperFrames render
after updating Spliced downloads that Chrome once, about 100 MB, and every render after uses it. A new project's
Remotion is now 4.0.550, which renders with Chrome 158 instead of 149.

A project that already exists keeps its own Remotion until you upgrade it, and Setup and `spliced kit` say so when it
is older than the kit's. To upgrade it, run this in the project folder:
`cd remotion && npx remotion upgrade --version=4.0.550 --skip-skills`. Its next render then downloads Remotion's
newer Chrome once.

<!-- release 1.18.0 2026-12-19 -->

## What's new is short, and tips wait a moment
2026-12-19
*What's new opens with the latest few changes worth knowing about, and a control's tip waits until you rest on it.*

What's new now shows the latest few changes that matter. See every update, at the foot, opens the whole list, and the
arrow beside the title goes back. What's new in the sidebar is marked only for the bigger changes.

A tip shows after a second on a control, then at once as you move to the next, and at once with the keyboard. On a
film's screen, the bug at the top right is Share feedback: point at it and it reads **Report an issue**.

## Borrow a scene shows the scenes
2026-12-19
*Picking what a scene borrows shows each scene's whole picture again, however many the Library has.*

With more scenes than fit, the cards in the sheet were squeezed into thin strips on top of each other. Now each keeps its
shape and its name, and the list scrolls. In the menu at the foot of the sidebar, the letters are whole and the shortcuts
have no thin line around them.

## A plug-in can turn off every command that deletes
2026-12-19
*When a plug-in says nothing may be deleted, the commands for boards, collections, reference films, uploads and profiles refuse too.*

Before, only deleting a film was turned off. Now `board delete`, `board apply` and the AI's board tool with an operation
that deletes, `board bring --replace`, `reference remove`, `uploads rm` and `profile remove` stop before they change
anything, and say why. The docs page for plug-ins has the details.

## Rename stays open, and a film stays where it was
2026-12-19
*What your AI does in the background no longer closes Rename or Delete, or sends the film you are watching back to its start.*

In Studio, Rename and Delete could close by themselves as your AI finished, and the new title you were typing was lost. On
a film's screen, a change to the project stopped the film and put it back at 0:00. Now the sheets stay open, and the film
stays where it was and keeps playing.

## A note you are writing stays
2026-12-19
*A note you are writing on a film no longer closes when something in the project changes.*

Your AI making a board, or any other change to the project, used to close the box and lose what you had typed. Now the
change waits until you save or close the note.

<!-- release 1.17.1 2026-12-19 -->

## A plug-in can answer for a stock library
2026-12-19
*Search on Pexels, Pixabay and Unsplash can now go through a plug-in, for someone with no key of their own.*

With Spliced by itself nothing changes: add a free key in Settings and Spliced searches with it. The docs page for plug-ins
has the details.

## A plug-in's voice can read a film's lines
2026-12-19
*`spliced voice record` can now read through a voice service a plug-in brings, for someone with no ElevenLabs key.*

With Spliced by itself nothing changes: `record` reads through ElevenLabs with your key, or hands the lines to your AI. The
docs page for plug-ins has the details.

## A plug-in can make media with no prices shown
2026-12-19
*A company that runs its own service for voice, music and pictures can now leave prices out of `spliced make`.*

With Spliced by itself nothing changes: you bring your own keys, each call shows its estimate, and the limits for one
call and for a day still stop it. A plug-in whose own service counts what is used can now turn those off, so the people
making films aren't asked about money. The docs page for plug-ins has the details.

## A plug-in can turn off your own service keys
2026-12-19
*A copy of Spliced that comes with its own services never asks you for a key. Without such a plug-in, nothing changes.*

Spliced by itself works as before: add a key in Settings, Service keys, or with `spliced keys set`, and Spliced uses it
for voice, music, sound effects, pictures and footage. A plug-in may now say that keys of your own aren't used. Then
nothing in the app, the help or what your AI is told asks for one, and a key already saved stays in the project's
`.env`, unread.

<!-- release 1.17.0 2026-12-18 -->

## One way to make voice, music, sound, pictures and 3D
2026-12-17
*`spliced make` gets generated media from whichever provider you have, and files it in the film with what made it and what it cost.*

Ask for a voice-over line, a music bed, a sound effect, a picture, a video clip or a 3D model, and say which film it
is for. Spliced uses the first service this project has a key for (ElevenLabs for voice, music and sound effects;
Vercel AI Gateway for pictures), or says plainly what else you can do: make it with your AI's own connector, use a
tool on this machine, or bring a file. Either way the file lands in the film's folder, and the film's Assets list
says what made it: the provider, the model, the prompt, the licence and the estimated cost. No service is required.

A call that costs money shows its estimate first. One above $0.50 waits for your yes, and the day stops at $5; both
are yours to change in `spliced.json`. Your AI gets the same as three tools, and is told to ask you before spending
more. The docs page Generated media has the details.

<!-- release 1.16.0 2026-12-17 -->

## Export says where your film went, or why it couldn't save it
2026-12-17
*In the Mac app, a film that can't be saved into Downloads is said at once, with the way to fix it, never left at "Saving".*

macOS asks before an app may save into your Downloads folder. The Mac app now asks the moment you press **Export**,
so the question comes while you're there, not minutes later when the render is done. If the app isn't allowed in,
it says so and offers **Open Privacy Settings**. If a save fails anyway, the message says why, with **Save somewhere
else…** to pick a folder yourself and **Show the file** to find the film where it already is, in your project. When
it works, it says **Saved** and the folder.

## Share and the film screen stay up while a film plays Live
2026-12-17
*Share no longer says "Load failed", and the film screen no longer loses its film, while Live preview or your AI is busy in the film's folder.*

The film screen asks Spliced about the film every few seconds. Spliced used to look through every file in the
film's folder to answer, hidden ones included, and failed when one disappeared as it looked: Live preview's own
working files come and go all the time. Now it looks only at the film's own files, so Share, the tracks and the
Chat get their answer.

<!-- release 1.15.0 2026-12-16 -->

## Remove a scene's reference
2026-12-16
*A scene that borrows from the Library can stop borrowing it, without picking another or deleting the scene.*

**Remove** sits beside the reference: next to Change on a new film, and next to Swap on a built film. The scene's
**⋯** has it too. The scene stays as it is, with nothing borrowed, and its place beside the film asks for a reference
again.

## Films made of clips and frames
2026-12-16
*A film can now be a cut of finished clips or rendered frames, which Studio plays as it is now, and renders scene by scene in Blender.*

Not every film is code. A cut is a film of scenes rendered in Blender, filmed or generated: each scene plays the
take you chose, a clip or a folder of frames, from where it starts to where it ends. Every new version of a scene
is another take, kept with the brief and the model that made it. Changing the cut needs no render: Studio plays it
at once, and a scene with no take yet shows as a gap with what should go there.

A scene made in Blender renders from Spliced, on the GPU, with the Mac kept awake. While it renders, the film
screen shows how far it has come and the time left, under the picture and on the scene itself. A render that
stopped goes on where it stopped, and a scene that hasn't changed is never rendered again. The film is put together
straight from the frames, with no editing by hand.

![A Blender scene rendering, with its progress and the time left](changelog/cut-rendering.jpg)

<!-- release 1.14.0 2026-12-16 -->

## References beside every scene of a new film
2026-12-16
*A new film has a place for a reference beside each scene, and the Library to borrow from fills the window.*

On a new film, the reference button under the picture always works: with no reference yet, it opens the Library to
pick one. Beside each scene is a place for its reference, so you can storyboard a film scene by scene, what happens
on the left and how it should look on the right. A scene that borrows one shows its picture on the Scenes track.

The Library opens as large as the window, with every scene to scroll through, each playing when you hover it. Search
finds every word you type in what is on screen, how it moves, the film and its brand, and the chips narrow it to
hooks, end cards, any other part of a film, or the scenes you saved.

![Borrowing from the Library on a new film](changelog/borrow-library.jpg)

<!-- release 1.13.0 2026-12-16 -->

## Skills, in Settings
2026-12-16
*See the skills your AI follows, bring one in from a file, GitHub, your computer or skills.sh, or make one with your AI.*

**Settings, Skills** shows every skill in the workspace as a card: what it does, where it came from, and whether it
brings scripts. **Import skill** takes a .zip or .skill file, a GitHub repository, or a skill already on your
computer, and **Discover** searches skills.sh. Before anything is installed you see what it is, its files and every
script your AI could run, and you say you trust where it comes from: nobody checks these skills, so install only
ones from people you trust. **Create skill** asks what it should do and has your AI write it with you.

![Settings, Skills, with four skills installed](changelog/skills.jpg)

## No tips over the menu at the foot of the sidebar
2026-12-16
*Hovering a row in the menu with Settings, Appearance and Keyboard shortcuts no longer covers the rows around it.*

Each row in the menu showed a long tip when you hovered it, and the tip hid most of the other rows. The rows say
what they do, so the tips are gone. The keyboard shortcuts still show beside Settings and Keyboard shortcuts.

## Films made of clips pass their check
2026-12-15
*A HyperFrames film whose scenes play video clips now passes its check and renders, each clip from its first frame.*

A media scene that plays a clip (a Blender render, footage, a generated shot) used to fail the film's check, so a
film made of rendered clips couldn't be checked or rendered in Spliced. Each clip now starts at the top of its
scene. A full-frame picture or clip smaller than the film also fills the frame now, instead of sitting small in the
middle.

## Storyboards with timings, and fixes one at a time
2026-12-13
*Your AI now times every beat to the second, shows you a still before animating, and fixes your notes one kind at a time.*

In a HyperFrames film, each frame of the storyboard now says when every element arrives and settles, and how long
the beat holds, so beats no longer linger. Your AI shows you a still of each beat before animating it, and checks
that a hard part (a 3D model, a product screen) can be made before the storyboard promises it. When it fixes
your notes, it changes one thing at a time (camera, pacing, light, material, type or sound) and leaves what you
approved as it is.

## The profile menu opens over Make one like this
2026-12-13
*In Make one like this, the list of profiles opens over the sheet, where you can read it and pick one.*

The profile button in Make one like this opened its list behind the sheet, so it was dimmed and half hidden. Menus
now always open on top. The sheet's title is now just Make one like this, and Esc closes an open menu before it
closes the sheet. The ⌘K beside Search in the sidebar no longer has a cramped outline around it.

## One Home icon
2026-12-13
*The Home button at the top uses the same house as Home in the sidebar.*

The Home button beside the history arrows showed an older house than the sidebar's Home. Both are the same now.

## Fewer approvals in ChatGPT and Codex
2026-12-13
*Spliced's tools now say which ones only read, so ChatGPT and Codex stop asking before every search.*

Apps that ask before your AI uses a tool asked before every Spliced call, even a search of the library, and a long
request could stall on approvals that expired while you waited. Each tool now says what it does: the ones that only
read (searching the library, reading a scene, a board or a film's notes) can run without asking, and the app needs
to ask only before a change, a deletion, or anything that goes online.

<!-- release 1.12.0 2026-12-13 -->

## Clearer sidebar icons, and Studio and Films apart
2026-12-12
*The sidebar's icons are a little larger and easier to read, and Studio and Films no longer share one.*

The sidebar's icons are two pixels larger, so their fine lines read clearly beside the names. Studio, where your own
films are made, and Films, the reference films in your library, both showed the same film strip: Studio now has a
clapper slate and Films a playlist, in the sidebar and on their tabs. Share feedback has a speech bubble with a question mark.

<!-- release 1.11.0 2026-12-11 -->

## New icons, and Setup in one column
2026-12-11
*Every icon in the app is now from Hugeicons, and Setup reads top to bottom again.*

The app's icons are redrawn from Hugeicons: lighter lines with rounded ends, the same in the sidebar, the menus, the
player and every button. Setup, opened from Settings or the sidebar, had split its rows into two columns that ran
into each other; it is one column again, under its heading, with each row's state beside it.

<!-- release 1.10.0 2026-12-11 -->

## One Spliced in the Claude app, when a plug-in gives it
2026-12-11
*A plug-in can give the Claude app its own Spliced, in place of one per project.*

When a plug-in offers its own Spliced for a chat app, **Connect your AI** and `spliced connect` add that one and take
out the entries each project added before, so the Claude desktop app (or Cursor, or Codex) has one Spliced to pick.
Without such a plug-in, nothing changes: each project still adds its own.

<!-- release 1.9.0 2026-12-10 -->

## Your own music and sound effects
2026-12-10
*Drop a track or a sound on a film, and it is there to use.*

Drag audio files (mp3, wav, m4a, aac or ogg) onto a film's screen, or click **Add** in its Music foldout. Long ones
land in **Your music** and short ones in the new **Your sound effects**, marked **New**. Play one to hear it, then
**Use** asks your AI to make a track the film's music, and **Use here** asks it to put an effect where the playhead
is. Dropped anywhere else, the app says where sounds go instead of turning them away as pictures.

## Name a whole film with @, and a steadier @ menu
2026-12-10
*Type @ and a film's name to point your AI at all of it, not one scene.*

Wherever you type @, the films in your library are there beside their scenes: pick one and your AI reads the whole
film. The menu no longer flickers while a chat beside it is writing, or as you move over it.

The panel at the bottom right closes again while a profile waits for your AI: its × puts the row away, and the
profile still says when it is drafted. Share feedback no longer stays on Sending: if it gets no answer, it says so
and offers Send again and Copy the report.

## Scene names you can read on the track
2026-12-08
*A narrow scene no longer shows one letter of its name.*

On a film's Scenes track the name now comes first: the mark for a borrowed scene makes way for it, and a scene too
narrow for even a few letters shows its number alone. Point at any scene for its whole name and times. The film's ⋯
button also says what is really in its menu, and the Mac app's start window calls a workspace's contents its library
and films.

## A profile's name shows whole
2026-12-08
*The last letter is no longer cut off.*

On a profile's page, a name with wide letters, such as an m or a w, lost the end of its last one. The name now has the room it needs, and a long one can use the whole width of the page before it is cut.

<!-- release 1.8.0 2026-12-08 -->

## New profile in one step
2026-12-08
*The sheet opens at once.*

**New profile** no longer asks which way in before it opens: the sheet comes up directly, with **From a site or files**, **From a film** and **Blank** at its top. It is in ⌘K too.

## Watch a film being made
2026-12-08
*Open it while your AI is still on it.*

A film that isn't there yet, or has nothing to play, now opens on the film screen and says how far it has come: waiting, planning, building scene by scene, rendering the first preview. The scenes appear on the tracks as they are written. As soon as one is written (HyperFrames) the film plays from its code, with a small **Building** pill in the corner until it is done.

## Rename a film
2026-12-08
*Give a film the title it should have.*

**Rename…** in a film's ⋯ menu, on its card in Studio or on its screen, or a double-click on its tab at the top. The new title shows everywhere; the film's folder keeps its name, so nothing that points at it breaks.

## HyperFrames films play properly
2026-12-08
*The whole picture, unbroken sound, and the words and music on the tracks.*

A HyperFrames film playing live now fills the stage instead of showing a corner of itself, and its sound plays straight through while a heavy picture keeps up as well as it can. 3D scenes no longer go missing, the **Words** and **Music** tracks show what the film holds, and when your machine can't keep up the screen offers the render.

## Export asks the size
2026-12-08
*Pick 720p, 1080p or 4K before a film is exported.*

**Export** (or ⌘E) now opens a sheet with the sizes your film can be saved at, each with its pixels, and how long it is. A render that is already that size is saved at once; otherwise the film is rendered first while you keep working.

## Delete a film
2026-12-08
*A film you no longer want goes to the Trash, from its ⋯ menu.*

**Delete film…** is at the bottom of the ⋯ menu on a film in Studio and on the film itself. It asks first, then moves the film's folder, renders and versions to the Mac's Trash, so you can take it back.

## A bigger look at the reference
2026-12-07
*Point at the reference and it grows to the film's size; pin it to keep the two side by side.*

The reference beside a film is small until you point at it. The pin under it keeps the film and the reference the same size, and Spliced remembers which you chose.

## Swap works again
2026-12-07
*Picking what a scene borrows lists the Library, and the sheet closes.*

On a film, **Swap** opened a sheet with no scenes in it that couldn't be closed. It shows the Library's scenes again, and closes with ×, Cancel, Escape or a click outside.

## Settings fills the window
2026-12-07
*One column to pick from, one card of settings, and a search.*

Settings takes the whole window now. The sections are listed at the left, with **Back to app** and a search above them, and the section you pick is one card in the middle.

## A Home button, and a quieter left edge
2026-12-07
*With the sidebar closed, a house in the title row goes to where the app opens.*

On a film, the sidebar no longer slides out when the pointer reaches the left edge: the button at the start of the title row opens it. **Export** is just the word now, with its shortcut in the tooltip. The list of keyboard shortcuts closes with a click anywhere. The note you write on a film keeps its shape in a narrow window.

## ⌘K for a collection and for work that waits
2026-12-07
*Hand a collection or a waiting import to your AI from ⌘K.*

With a collection open, ⌘K offers **Copy this collection**. While an import or an upload waits for your AI, ⌘K offers the line that tells it to pick the work up. In the Mac app's View menu, Boards is gone, and ⌘1 to ⌘3 are Library, Studio and Assets.

## Every note counts as waiting
2026-12-07
*Scene notes, words you changed and sound notes are handed to your AI along with the notes on the picture.*

The count under Notes, and **Copy notes prompt**, now cover everything you have left for your AI, and each is marked as handed over once it has gone. Change one afterwards and it waits again.

## New film starts empty
2026-12-07
*Lay a film out scene by scene, then press Build the film. Boards are folded into it.*

**New film** in Studio opens a film with nothing in it yet. Add a scene, say what happens and the words on screen, and borrow a scene or a whole film from the Library. Or describe it to your AI and the scenes appear. There is no timing until it is built. **Build the film** makes it, opens it and hands the scenes to your AI. Your boards are still here: the ones not made into a film show in Studio as **Not built**.

![An empty film, ready for its first scene](changelog/new-film.jpg)

## A simpler film screen
2026-12-07
*Less on the screen; ask your AI for the rest.*

Gone from the film screen: the hatching on partial renders, stills when you hover a scene, section names, About this scene, copying the whole plan, and the music's sections, takes and analysis buttons. Your AI still has all of it, so ask in a note or a chat.

## Classic Build is gone
2026-12-07
*A film has one screen now.*

The older film page and its menu entries are removed, with its separate sound lanes, timeline keys and control sounds. Old links to it open the film.

## A "?" instead of cards
2026-12-07
*What a view is for is behind the "?" in its heading, and nothing opens by itself.*

The "?" has a dot until you have opened it. If you would rather have each one open the first time, there is a switch in Settings, Help.

## Controls moved to the left
2026-12-07
*Speed, loop, the reference and what you hear are in the film's left list, below Versions.*

The right side of a film is now only its notes. Open Controls on the left when you want them, and close it to give the film the room back.

## Your films is now Studio
2026-12-07
*The place your films are made in has a new name.*

The sidebar, search and the Library's Show filter say Studio. Old links still open the right film.

## See who is listening for your notes
2026-12-07
*A film's Notes name the AI that is watching it, when it says who it is.*

Your AI can give its name when it starts watching a film, so the line reads, say, "Claude Code in Terminal is listening". Spliced also keeps track of which scenes you have watched, so what is new since you last looked is known for each film.

Also fixed: copied notes carry replies, script changes and sound notes; any open note can be edited; words edited on a HyperFrames film stay; full screen names the scene and shows messages; V swaps Before with the picture; and turning hover play off now covers uploads and your own scenes.

## The film screen has what classic Build had
2026-12-06
*Zoom, sound notes and listening to one track are on the film screen.*

The tracks zoom with a pinch or ⌘-scroll, and Fit brings the whole film back. A scene's ⋯ menu has a prompt to copy; the film's ⋯ menu has its warnings and Move to folder. A version that is out of date says so on its chip. Cuts and effects on the music track open a menu to leave a sound note. In Controls, under Listen, you can mute the music, voice or effects, or Alt-click to hear one alone. Versions has Restore this version, which asks your AI to make a scene or the film like that version again. On a Mac, ⌘, now opens Settings in the window, with the app's own settings as a section.

## A film gets the whole window, and Settings by section
2026-12-06
*A film opens large, with what it borrows beside it, the transport under it and its tracks across the foot.*

The tabs are taller and show each film's picture, and the sidebar ends with What's new, Share feedback and you, with
your menu. Opening a film folds the sidebar away: the film is large, the reference beside it at about half its size,
the play controls right under the film, and the tracks in one block across the bottom (scenes, words and the music's
own waveform). **Export** and the button for the right column sit at the end of the title row; ⌘J shows or
hides the column.

Settings has a list of sections at its left: Workspace, Appearance, Keyboard shortcuts, Service keys, Links, Usage
analytics and Help. Each setting is a card with its control at the right, and switches turn things on or off.

## A calmer Library, Films and Studio
2026-12-06
*The Library's heading is a search and three quiet buttons, and a film's page plays the film beside what it is.*

The Library opens on its scenes with **Search the library**, **Filter**, **Sort** and **Add reference** at the top.
Filter holds everything you can narrow by: Show (All, Favourites, With notes, Studio), Media, Steal-worthy and
every tag, as chips; what you chose sits under the heading. Sort holds the orders, the grid or the list, and the
card size. On a card, the pictures button saves it to a collection, the copy button copies its brief, and **⋯** has
the rest: favourite, open its film, add it to your board, save the frame as a moment, copy its time.

Films shows each film's length on its picture and its colours as dots. A film's page plays the film at the left
(click the picture), with its scenes as a bar to scrub, and at the right its palette, look, pace and moves, then
Make one like this. Studio has its own search, a Filter, and **New film**, which copies a prompt to start one.

## Assets by where they come from, and rules beside a look
2026-12-06
*Assets groups your stills and clips by where they come from, and a profile's page puts the rules your AI learned beside its look.*

Assets now shows each profile's files, each film's own files, then Uploads, Made for the films and Stock footage,
each group two rows deep until you ask for the rest, and folded when you fold it. Every tile keeps its own shape
and says what it is when you point at it. One row picks All, Stills, Clips or Sound, and **From** narrows it to a
profile, a film or what made it; drafts are at the foot of that menu. **Add files** is where Upload was.

Profiles shows each one in its own colours and typeface, and plays the look when you point at it. A profile's page
puts its look (the preview, palette and typefaces) beside the rules it learned, each with where it came from and
**Forget**, and its own words. A film's page in the Library makes a profile from that film in one short sheet:
name it, drop a colour you don't want, and save.

## Studio, and a calmer screen for each one
2026-12-05
*Build is now Studio: open a film to watch it large, beside the scene it borrows, and click the picture to leave a note right there.*

The sidebar is shorter: Studio, the Library with its views under it, Assets and Profiles, with no counts.
Settings, the light or dark look, the keyboard shortcuts and Welcome are in the menu under your project's name at
the foot. Boards are still there with ⌘K.

Opening a film shows it large in the middle. When a scene borrows from a film in the Library, that scene plays
beside it, in step, and stays there so the film never jumps in size; tabs pick between several, **Swap** picks
another and **Before** shows the version before this one. Under the film, one slim row of controls and the
film's scenes, words and music, with a mark on every cut that misses the beat. Click the picture to leave a
note on that spot: it is saved on the film at once, with its scene, frame and version, so your AI knows exactly
where you mean. On the left are the film's words, assets, music, profile, notes and versions; on the right your
notes and the controls (speed, loop, what you hear, the keys). Lock a scene from its menu and your AI asks before
changing it. Today's Build page is still one click away, in the film's menu, while you get used to it.

Studio says what is going on in each film instead of a strip of statuses: building, new since you looked,
notes open, and how many scenes you locked. In the Library, a reference film's page has three things to do with
it: **Make one like this** asks whether to rebuild it in one of your profiles (the same scenes, order and lengths,
your look) or as it is, as a study, then copies the prompt for your AI; **Copy prompt** copies it straight away;
**Make a profile from this film** starts a profile from its look. Every scene's card has a copy button for its
brief, and Boards sit at the top of Films.

![A film open on its screen: a note being left on the picture, the scene it borrows beside it, the scenes, words and music under it, and the notes on the right](changelog/film-screen.jpg)

## A brand from a website: its real logo, type and pictures
2026-12-04
*Give a profile a shop's website and Spliced now brings its own logo, the pictures it shows and a free stand-in for a licensed typeface, and gets past more of the big sites that turn robots away.*

Spliced reads a website for a profile the way a person sees it: the browser says it is the Chrome it is, so most big
shops show it their page instead of a gate, and a cookie banner covering it is hidden, never agreed to. It takes the
logo at the top of the page as an SVG in its own colours (never a favicon), and up to twelve product and lifestyle
pictures the page shows large, so your films can use them without your AI going online. A typeface that isn't on
Google Fonts gets the nearest free one, named in the read, and your AI says which it stands in for. A site that still
turns Spliced away says so, and asks for its logo, a screenshot and a few pictures instead.

## Export a film from Studio
2026-12-04
*Export, at the right of a film's header in Build (⌘E), saves the render on screen as a file, and renders the film first when there is none.*

Until now a render was a file you found in Finder. **Export** saves the render you are looking at: in the Mac app it
goes into your Downloads folder and is shown in Finder; in a browser it downloads. When the film has no render yet,
or you are watching it live, Export renders the whole film at full size and the button says how far it has come
while you keep working. A message that says something went wrong now has a red dot, so it doesn't look like one
that says something is done.

![Build's header: Copy notes prompt, then Export, saving the render on screen as a file](changelog/export.jpg)

## A reference rebuilt in a HyperFrames project
2026-12-04
*Copy build brief on a reference film now asks for the right kind of film in a project whose films are made with HyperFrames.*

The build brief asks your AI to rebuild a reference film beat by beat, as a study or in one of your profiles. In a
HyperFrames project it used to ask for a Remotion film. It now asks for a HyperFrames film written as code, started
with `spliced film kit <film> --board "<board>"`: one beat per scene of the reference, each named in the storyboard
with the scene it borrows, so Build plays every beat beside its scene, as it does for a Remotion film.

## More a plug-in can do
2026-12-04
*An installed plug-in can now choose the view Spliced opens on, keep the Welcome sheet away, turn stock and generated voice off, and finish each render.*

For people who build on Spliced: a plug-in's own view can be the one the app opens on, at the top of the sidebar,
with its own name and icon on its tab. It can keep the first-run Welcome sheet from opening by itself, turn off
pictures and footage from the free libraries or a voice made by a service (the commands, the Assets search and the
keys in Settings follow), and change each render as it finishes. With no plug-in installed, nothing changes. See
Plug-ins in the docs.

## HyperFrames films in code
2026-12-04
*A HyperFrames film can now be written as code, beat by beat, on Spliced's film kit, and do anything a Remotion film can.*

Until now a HyperFrames film in Spliced was a short plan of fixed kinds of scene. Your AI can now write it as code,
the way it builds a Remotion film: each beat its own composition, built on the film kit in the film's `kit/` folder,
with your profile's motion, colours, typefaces and logo, and the 3D. Your product's screens rebuilt in code, kinetic
type, charts, a whole film in 3D with one camera travelling through it: anything code can draw. `spliced film kit
<slug>` starts one, with a first beat and a storyboard Build shows beside the render, and keeps its kit current.
Plans still work, for a quick draft or one film made many times.

![A film written as code: one 3D world, the camera pushing in, a label pinned to the mark](changelog/hf-code.jpg)

## 3D in your films
2026-12-03
*Films can now show real 3D with three.js, in Remotion and HyperFrames alike: models you make in Blender, your logo made solid, finishes and camera moves, on the film's own clock.*

Export a model from Blender as a `.glb`, put it in your project, and your AI can show it in a film: it plays the
model's own animation at the film's time, puts a picture or a clip on any part you named (a phone's `Screen`), and
moves the camera round it on your motion profile. Your profile's SVG logo can be made solid for an opener or an end
card, and shapes made in code come in eight finishes, from clay to glass, in your profile's colours. `spliced model`
says what a model holds (its parts, animations and size) and what to fix in Blender before it renders. The kit's
composition `Specimen-3D` shows all of it. `spliced kit update` adds the 3D packages to a project made before.

A HyperFrames film's plan has a `model` scene for the same thing: a model or an SVG, a camera shot, a finish, words
beside it. It plays in Build's live preview as well as in the render.

![The kit's 3D specimen](changelog/3d.jpg)

## Share feedback
2026-12-03
*Tell us what went wrong from the app itself: Spliced fills in where you were, the versions and the end of the logs, and sends it.*

**Share feedback** is at the foot of the sidebar, in ⌘K and in the Mac app's Help menu. Write what happened, add your
email if you'd like an answer, and press **Send**. Spliced adds where you were, its version and the page's recent
errors. The Mac app also adds macOS, where the app is, the end of its logs and a picture of the window. **What's
included** shows every line before anything goes: home folders are written `~` and anything that looks like a key is
blanked. When an update fails, its message offers **Share feedback** beside **Try again**.

## Updates on any account, and swiping without a white flash
2026-12-03
*In the Mac app a two-finger swipe no longer slides a blank white page across, and Update app works for accounts that aren't administrators.*

**Swiping.** A two-finger swipe sideways still takes the tab back or forward, but the page now does it itself: a
small arrow comes in from the edge as your fingers move, and the place changes once it is far enough. It used to slide
in a picture of the page it was going to, and where it had none, a plain white one. A swipe over something that
scrolls sideways (a strip of beats, the timeline when zoomed in) scrolls it, as before.

**Updates.** On a Mac where your account isn't an administrator, Update app used to stop with "Spliced can't update
itself where it is now", even from Applications. It now asks for an administrator's name and password, the way an
installer does, and goes on. A copy opened straight from the disk image, or from Downloads before it was moved, still
asks you to drag it to Applications first, and now says which of the two it is.

## A film whose video isn't here says so
2026-12-03
*When a film's video isn't on this Mac, the player says that, where the file belongs and what to do, instead of asking you to start the app.*

A film in the library is its notes, its stills and its video, and the video can be missing: moved, deleted, or never
copied to this Mac. The player used to say it couldn't play the film and that you should open Spliced, which was
already open. Now it asks the app whether the file is there. When it isn't, it says **The video of this film isn't on
this Mac** and where it belongs, so you can put it back. When the file is there but the browser can't read it, it
says that. A plug-in that keeps the video elsewhere can bring it while you wait, with how far it has come in the
player.

<!-- release 1.7.0 2026-12-03 -->

## Workspaces, in Settings
2026-12-03
*The project switcher left the bottom of the sidebar: Settings, Workspace switches between workspaces, and a new one needs only a name.*

Each project is now called a workspace: one per client, say, keeps their libraries, boards and films apart. The
project's name and its menu at the bottom of the sidebar are gone. **Settings, Workspace** lists the one you are in
and the others you have opened, with **Switch** beside each. To make a new one, type its name and press **New
workspace**: Spliced keeps its folder for you, in `~/Spliced`, with no folder to choose. In the Mac app, **File, Open
Folder** still opens a workspace made somewhere else.

## A quieter foot of the sidebar
2026-12-03
*The Live label and the follow button are gone from the bottom of the sidebar; the connection is said only when it drops.*

The bottom of the sidebar used to say **Live** all the time, beside a button that turned following your AI on and
off. Now it holds just Settings, the keyboard shortcuts and the theme, lined up on the left. It says **Reconnecting**
or **Browser only** there only when the app loses its server, which is the one time you need to know. And the app
always follows your AI: when it shows you a board or a scene, the app opens it, as it did before by default.

## What's new moves to the sidebar
2026-12-03
*What's new is at the foot of the sidebar now, and says there how much is new, instead of a dot on Settings.*

The list of what changed in Spliced used to sit inside Settings, with a small dot on the Settings icon when there was
something you hadn't read. It is now its own item at the bottom of the sidebar, above the settings, and shows "New"
or how many entries are new until you open it. Settings still says which version is running and checks for updates.

## Your own motion profile moves HyperFrames films too
2026-12-03
*A motion profile of your own is now data both engines read, so a Remotion film and a HyperFrames film made in it move the same.*

A profile can have a motion of its own, every role's curve or spring written out in `profiles/<name>/motion.json`.
Remotion films and HyperFrames films read that one file with the same formulas, so the arrivals, the springs and the
scene changes are the same whichever engine draws the film, and there is nothing to translate by hand. The built-in
motions (soft, material, apple, splice) are data in the same shape.

If you tuned a motion as Remotion code in `remotion/src/profiles.ts`, bring it across once with
`spliced profile motion import <profile>`. It reads the file without running it, says exactly what it couldn't carry
over (a curve written as a function, say), and writes nothing when a role can't be read. From then on you change the
motion in `motion.json`, and Profiles, Motion as data in the docs has its shape.

## Collections: gather scenes into mood boards
2026-12-03
*Save the scenes that share a look into collections of your own, and hand one to your AI as the look to aim for.*

A collection is a set of scenes you gather because they share a look, a client or a mood, like a board on a mood-board
site. Collections fold out under Library in the sidebar. Save a scene to one with the pictures button on its card, by
dragging the card onto a collection in the sidebar, or with S in an open scene; a moment can be saved too, at its exact
frame. A collection opens as the Library with only its scenes, newest first, and its menu copies it for your AI, which
reads it with `spliced board collection`.

Library in the sidebar is now a foldout: Films, Moves, Styles, Moments and Collections sit under it. The film kit's own
moves, once their own view called Systems, are under Moves, **From the film kit**. Styles shows the looks only as pictures
now, with no Visual and Text switch, and the Library sorts by **Newest first** and **Oldest first**, by when a film or
an upload came in.

![A collection, with the menu that saves a scene to one](changelog/collections.jpg)

## Choose whether to share how you use Spliced
2026-12-03
*Spliced asks once whether you want to share anonymous usage, and nothing is shared unless you say yes.*

To learn which parts of Spliced people use, the app now asks once, after the welcome, whether you want to share
anonymous usage: which views you open and which commands you and your AI run, with the version and your system. Never
your films, files, boards, words, links or keys. **No thanks** shares nothing. Change your answer any time in
Settings, Usage analytics, or with `spliced analytics on` or `off`. `DO_NOT_TRACK=1` keeps it off.

Apart from that, the daily check for a newer version now asks spliced.video, which counts how many copies are in use:
the version, how it was installed and your system, with no id. `spliced analytics off --all` leaves your machine out
of that too, and `spliced setup --no-analytics` sets Spliced up with no analytics at all.

## A HyperFrames render never keeps a picture that didn't load
2026-12-03
*If a picture or sound hasn't loaded when HyperFrames captures a frame, the render stops and runs once more instead of keeping a broken frame.*

HyperFrames renders a film on several workers at once, each its own browser. Now and then one of them couldn't load a
picture (a logo, say) and rendered without it, so a third of the frames showed a broken-image icon where the logo
belonged: a flicker you only noticed watching the render. `spliced film render` now has HyperFrames stop when that
happens, and runs the render once more; if it stops again, it says the render failed rather than hand you a broken one.

## Build works in a workspace beside the main checkout's films
2026-12-03
*Build, and `spliced film list`, now work in a Conductor workspace while the project's main checkout has a film the workspace doesn't.*

A workspace lists the films being made in the project's main checkout beside its own. When the main checkout had a
film the workspace's branch didn't yet (one started there and not committed, say), Build in the workspace showed no
films at all and `spliced film list` stopped with an error. Now that film is listed like the others, marked with the
checkout it is in.

## A HyperFrames film says when it can't move like its profile
2026-12-03
*A HyperFrames film made in a profile whose motion is the project's own now says it moves as soft, instead of doing so silently.*

A project can hand-tune a motion profile of its own in its Remotion code (`remotion/src/profiles.ts`), and a profile
in Spliced can name it as its motion base. A HyperFrames film can't read Remotion code, so a film made in that profile
quietly moved on the soft base. Now compiling the film, and the motion guide your AI reads, say which base it asked for,
that it moves as soft, and to give the film the nearest base it has (soft, material, apple or splice) in its film.json.

<!-- release 1.6.0 2026-12-02 -->

## A settings change no longer cuts what the app was doing
2026-12-02
*When Spliced restarts for new settings, it finishes what it was working on first, so nothing in the app fails.*

Spliced restarts itself when the project's settings in `spliced.json` change: when you make a folder, for one, or edit
the file by hand. Anything it was working on at that moment used to be cut off: most often the Sound panel in Build,
which takes a few seconds to read a film's tracks, then said it couldn't analyse the sound, and for a moment after,
the app's requests were refused. Now Spliced answers what it has in hand before it restarts, and what you ask for
while it restarts waits for it instead of failing.

## A link on a Mac without yt-dlp says what to do
2026-12-02
*Adding a film from a link on a Mac that lacks yt-dlp or ffmpeg now says so in one sentence, with the command to run.*

Adding a film from a link needs two programs on your Mac, yt-dlp (it downloads the film) and ffmpeg (it joins picture
and sound). On a Mac that had neither, the Add references sheet showed a page of Python error instead. Now the import
stops before it starts and says which one is missing and the command that gets it on this Mac (`brew install yt-dlp`
with Homebrew, `uv tool install yt-dlp` without). Run it, then press Retry. Setup offers the same command.

## Clicks over the Mac app's top row reach what is there
2026-12-02
*In the Mac app, a panel, sheet or menu drawn over the tab strip gets your click instead of moving the window.*

The empty part of the Mac app's top row moves the window when you drag it. Anything the page draws over that row,
like a panel that opens on the right, used to count as empty too, so its buttons there moved the window instead of
working. Now only the row itself does that. For plug-in developers, the app also says where you are (the view, and
the scene, film, board or beat on screen) and takes a button at the right end of the top row (the docs' Plug-ins page).

## Remove a film from the library
2026-12-02
*A reference film you no longer want can go, with all its scenes, and come back if that was a slip.*

In **Films**, the **⋯** beside a film's title has **Remove from library…**. Before anything happens, a sheet says
what goes (the film's file, its scenes with their stills, its breakdown and notes) and where its scenes are still used:
boards, films in Build, your moments and notes, profiles. Press **Remove film** and its scenes leave the Library at
once, in every open tab, with no reload. Boards and films that borrowed them are not changed: they show the scenes as
missing.

Nothing is deleted for good. Spliced keeps the film in `.cache/removed/`, and **Undo**, or
`spliced reference restore <film>`, puts it back where it was. From a terminal, `spliced reference remove <film>`
says the same and asks first; your AI's tool for it only looks until the person says yes.

![The sheet that says what goes and where the film is still used](changelog/remove-film.jpg)

## A new icon for the Mac app
2026-12-01
*Spliced's Mac app now has the white mark on black.*

The app's icon in the Dock and in Applications is the Spliced mark in white on near-black. Nothing else about the
app changes.

## A project names its engine: Remotion or HyperFrames
2026-12-01
*A project says what its films are made with, Remotion or HyperFrames, and Setup says, for each, what works on this machine.*

A project now says what its films are made with: `"engine"` in `spliced.json`, written when the project is made.
A new project uses Remotion, with the film kit and its example film, as before. Remotion is free for individuals and
small teams and needs a company licence above that (remotion.dev/license), and Setup and `spliced setup` say so.
HyperFrames is the open-source alternative: `spliced setup my-films --engine hyperframes` starts a project with it,
and `spliced kit engine hyperframes` switches one. On a HyperFrames project, `spliced setup` gets its command line
and Chrome ready instead of installing Remotion. A project that names no engine uses Remotion, unless all it has is
HyperFrames films. `spliced kit` and Setup say, for each engine, what works on this machine and how to fix what
doesn't. For plug-in developers, a plug-in can name the engine a new project starts with (the docs' Plug-ins page).

## Films from a plan look designed
2026-11-30
*A film your AI makes from a plan now has drawings, screens, bold type and a stage, not only words on a colour.*

The plan has new parts. `*words*` set in the accent colour and `[words]` on an accent box make a line hit harder,
and a scene's `style` sets its type in heavy capitals, stacked one word a line, or quiet. Every scene has a backdrop:
a soft glow with grain by default, or a grid, drifting shapes or nothing, and it moves from scene to scene. A device
can show a screen drawn from a few lines of the plan (an invoice on a phone with a notification on top, a dashboard
in a browser with tiles and a chart), so a film can show a product without a screenshot. An illustration scene shows
a drawing your AI makes: its lines draw in and its parts arrive one by one, in the film's colours. Scenes now
dissolve into each other instead of passing through black, a scene starts arriving at once, numbers land fast, and
vertical films keep their words where TikTok, Reels and Shorts leave the screen clear.

## Links that need a sign-in
2026-11-30
*A link that won't download says why, and you can let Spliced use your browser's sign-in for sites like Reddit.*

A link whose video can't be downloaded used to fail with a page of Python. Now the import says what happened: the
site only shows the video to a signed-in account, there is no video at the link, or the site turned the download
away. It then says what to do instead. What the downloader said comes on the line below.

Some sites, Reddit among them, only show a video to a signed-in account. A new setting, **Settings**, **Links**, lets
Spliced use the sign-in of a browser on this machine for those links. It is off until you pick a browser and confirm.
A link is always tried without it first, and the browser's cookies are read here and never sent to Spliced. Pick
**Off** to stop, or run `spliced reference cookies off`.

## A skill for films made from a plan
2026-11-30
*Your AI has a short skill for HyperFrames films, and reads help one section at a time instead of a manual.*

A third skill, make-film-hf, comes with Spliced: how to make a film from a plan, in a profile, change it in small
edits, check it and render it,. When your AI needs more, `spliced film guide`
gives it one short section (a kind of scene with an example, the edits, the motion, variables, what a check finding
means and how to fix it, the kit's craft). It no longer needs HyperFrames' own skills, which ask an agent to read far
more before it starts.

## Watch HyperFrames films live, and render them
2026-11-30
*A HyperFrames film plays live in Build from its code, sealed off from the app, and `spliced film render` renders it.*

Open a HyperFrames film in Build and it plays at once, straight from its code: no render needed. The transport, the
beat bar, loops and notes work on it as on a render, and when your AI changes the film the live view picks the change
up. **Live** in the render picker brings it back once the film has renders. The film's page is code your AI wrote, so
it runs from an address of its own in a sealed frame: its scripts can't reach the app, read what it keeps in your
browser, or connect anywhere. `spliced film render` now renders HyperFrames films too, beat by beat or whole, as a quick
draft or the final, with values for the film's variables or one video per row (`--batch`), compiling `film.json`
first when it changed. `spliced doctor` says whether this machine can: HyperFrames needs Node.js 22 or newer.

![A HyperFrames film playing live in Build, with no render yet](changelog/live-preview.jpg)

## Change a HyperFrames film in small steps
2026-11-30
*Your AI changes a film one scene at a time and hears back in a line, instead of rewriting it.*

`spliced film edit` changes a film's plan in small steps: a scene's words, picture or number, how long it lasts,
where it sits, a scene added or taken out, or the film's profile and motion. Several edits go together, and either all
of them are made or none is, and the film is rewritten from the plan each time. `spliced film check` runs HyperFrames'
own check of the film and lists what to fix in a few lines, each with the scene it is in. Both answer in a sentence or
two, so making a film costs your AI far fewer tokens.

## A kit of scenes for HyperFrames films, in your profile
2026-11-30
*A HyperFrames film made from a plan now looks and moves like your profile, and one film can be rendered for many people.*

The plan in `film.json` has twelve kinds of scene: a title, a heading and paragraph, a number that counts up, a list,
a quote, a picture, words beside a picture, a screenshot in a laptop, phone or browser window, a logo, two columns, a
bar chart and an end card. The film takes its colours, typefaces, logo and motion from the profile it is made in, with
the same moves as the film kit. A variable such as `{{merchant}}` can stand in any text, picture, colour or number,
so one film renders as many videos, each with its own name, numbers and colours. `spliced film specimen` makes a film
of every scene and move, to see the kit in a profile.

## Full screen in Build works in the Mac app
2026-11-30
*The player's full screen button (or F) in Build now fills the screen with the film in the Mac app, instead of a black screen.*

In the Mac app, putting Build's player in full screen showed nothing but black, while the same button worked in a
browser. The film, the beat bar and the transport now fill the screen as they should, and leaving full screen puts
everything back where it was.

## HyperFrames films from a short plan
2026-11-30
*Your AI can describe a HyperFrames film scene by scene in a few lines, and Spliced writes the film.*

A HyperFrames film can now start as `film.json` in its folder: a list of scenes (a title, a number that counts up, a
list, a quote, a picture, an end card), each with its words, its length and how it comes in and goes out. `spliced film
compile` writes the whole film from it, ready to preview and render, and Build shows the plan as the film's
storyboard. Your AI writes a few hundred words instead of thousands of lines of code, so a film costs far fewer tokens
to make and change. A scene can still be written by hand when it needs to be, and Spliced never writes over it.

## Every workspace's boards and profiles, in one place
2026-11-30
*Spliced opened on any copy of your project shows what the others made, and anything you change stays with the branch you are on.*

With your project in git and several workspaces on it (git worktrees, which is what a Conductor workspace is), each
one keeps the boards, profiles and films it makes, and its branch brings them home when it is merged. Until now you had
to open the right workspace to see them. Now **Boards**, **Profiles** and **Build** list what the other workspaces made
under **In other workspaces**, each marked with where it is. Open a board kept elsewhere to read its script; **Edit
here** copies it into this workspace, and **Open in** takes you to the one that keeps it (in the Mac app, its own
window). A profile from another workspace can be used for a film here as it is; change it and a copy comes here first,
so the other workspace's stays untouched. Something you have that another workspace has changed since is marked
**newer in** that workspace, with a way to take its copy. Your AI gets the same with `spliced board bring` and
`spliced profile bring`, and `spliced film new --board` finds a board in another workspace and brings it beside the
film. Profiles now live in each workspace by default, like boards: `"worktree_profiles": "main"` in `spliced.json` keeps
the old single store.

A film that has only had one beat rendered so far shows that beat on its Build card, marked as such, instead of
"Not rendered yet".

![A board another workspace keeps, read here, with Edit here and Open in](changelog/other-workspaces.jpg)

<!-- release 1.5.0 2026-11-26 -->

## Safer with files from anywhere
2026-11-26
*An SVG or a brand book you drop into Spliced can only ever be a picture, and a website is read without reaching into your machine.*

A logo or picture you add as an SVG is now always shown as a picture, whatever address it is opened at; before, one
written in an unusual way could run script in the app. A profile's digest takes out a huge picture hidden in a small
PDF by name instead of filling your Mac's memory, stops after twenty minutes, and fetches pictures (with `--fetch`)
from the public web only, never from your Mac or your local network. The logo a profile gives your films is only
ever one the digest cleaned itself. `spliced film context` reads only the film's own files, and `agents install
--lean` never writes outside your project.

## A profile is code your films use as it is
2026-11-26
*A film made in a profile moves and colours itself from the profile, with nothing copied by hand.*

Spliced now keeps every profile as code in your film kit (`remotion/src/profiles.generated.ts`): its motion, palette,
typefaces and the logo its sources hold. A film made in the profile `acme` says `motion('acme')` and gets the profile's
pace, bounce, stagger, scene changes, word style and float, worked out from the motion it starts from, and
`profileTokens('acme')` for its colours by name, typefaces and logo. Your AI no longer rebuilds a profile by hand, and
the film can't drift from it: change the profile and the next render follows. The file is rewritten whenever a profile
changes, on `spliced kit update` and before a render; to fine-tune one by hand, add a motion profile with the same name
to `remotion/src/profiles.ts`, and yours wins.

## Your AI reads a brand book without opening it
2026-11-26
*Spliced takes a profile's sources apart once, so your AI works from a short list instead of reading every page.*

A brand book used to cost your AI a page-by-page read, and then the same handwork every time. Now Spliced digests a
profile's sources into its `digest/` folder when you add one and before your AI drafts the profile: a PDF's text, all
its pages on one small sheet, every picture in it taken out once (transparent ones kept transparent), and each picture
measured: its size, whether it is a cut-out, a photo or a blurred backdrop, where the product sits in it, where a
device's screen is, and its colours. SVG logos come out as clean files, and a JSON or HTML export gives its colours,
typefaces, products and picture addresses. Your AI reads one short list instead. Run it yourself with
`spliced profile digest <profile>`; `--fetch` also downloads the pictures a JSON file lists, once.

## One set of profiles in every workspace
2026-11-26
*A profile drafted in one git worktree is the one every other worktree, and the app, sees.*

In a git worktree (a Conductor workspace, say), Spliced now reads and writes the main checkout's profiles, the way
renders already go there. Draft a profile in one workspace and build a film in it from another, with no copying;
edits made from a worktree land in the main checkout, ready to commit there. A profile a worktree made in its own
folder before this is still listed, marked Local, and left as it is: `spliced profile move-home <profile>` moves it
to the main checkout. To keep profiles with each branch instead, set `"worktree_profiles": "worktree"` in spliced.json.

## Lighter Claude Code sessions for film work
2026-11-26
*`spliced agents context` shows what a Claude Code session in your project loads, and `agents install --lean` trims it to Spliced's own tools.*

Every tool a Claude Code session can reach is read again on every step: the MCP servers you added for other work,
your claude.ai connectors, plugins and skills. `spliced agents context` lists them by where they come from, with the
instruction files read on every call and, when Claude Code recorded it, what the last session here read, then says
how to slim it. It only counts and names, and never shows a value from your settings. `spliced agents install --lean`
is the opt-in: sessions in this folder then load only Spliced's own MCP server, plus a generator you name with
`--keep <server>`, and your claude.ai connectors with `--keep-connectors`. It writes your settings for this folder
(`.claude/settings.local.json`, kept out of git), never your own Claude Code config, and `--lean off` undoes it. The
make-film skill now starts each session from `spliced film context` and starts a new one for each round of notes.

## A short brief for each new AI session
2026-11-26
*`spliced film context <slug>` gives your AI a film in about 3,000 tokens, so a new conversation starts without reading the code.*

When your AI picks a film up in a new conversation, it now reads one short brief instead of the film's code: the
message, format and profile, the latest render and whether the code changed since, each beat in a line with its
words, its cues and the open notes on it (with their ids), every file in the film's folder with what it holds and
what it exports, the assets and the sound in a line or two, and the commands to render a beat and close notes. It
then opens only the files a note touches. A long conversation is read again on every step, so a fresh one that
starts from the brief costs a fraction. For agents without a shell it is the MCP tool `film_context`.

<!-- release 1.4.0 2026-11-26 -->

## A profile from your website
2026-11-26
*Give a new profile a website and your AI drafts it from the colours, typefaces and motion the site really uses.*

New profile now reads **From files or a website**. Type an address (acme.com, or a page on it), drag a link from your
browser onto Profiles, or paste one there, and Spliced reads that page: the colours its CSS uses, counted and with
the names the site gives them, the typefaces it sets and loads, how big and heavy its headlines and buttons are, how
long its transitions take and the curves they move on, its headlines for the voice, and its logo and icon. When
Chrome, Chromium, Edge or Brave is on your Mac, it also takes two screenshots, the first screen and the whole page,
in a browser window of its own with none of your logins. Your AI then fills in the palette, typefaces, motion and
rules from all of it, the way it does from a brand book. On a profile's page, add a website under Drafted from; it
shows as one tile with its first screen. Adding the same site again replaces what was read before.

![New profile, with a website's address typed in](changelog/profile-from-a-website.jpg)

<!-- release 1.3.0 2026-11-25 -->

## Your own films in the Library
2026-11-25
*The films you made in Build have their own place in the Library, beat by beat, and the search box finds them.*

The films you made have a place in the Library: Your films, beside Favourites and With notes. Each film with a render
of the whole film shows its beats as scenes, marked Yours, playing their stretch of that render. They stay out of All,
so work in progress never crowds your inspiration. Search them there, or from anywhere with the search box (/), by
what is on screen, the copy and the voice-over. Open a beat to read its words and go straight to it in Build.
## The corner panel really closes
2026-11-25
*Closing the last finished import now takes the panel away, and folding works after it.*

When you closed the last row, or the whole panel, it stayed on screen with the old row in it, so the ×, the fold and
the panel's own × seemed to do nothing. It now goes away when you close it. The same fix keeps anything else the app
hides from staying on screen.

## Every change you ask for is kept
2026-11-25
*Several requests to your AI about a profile, sent close together, now all reach it.*

A second request sent while your AI was still picking up the first could be lost. Requests now wait in a list of their
own: your AI gets every one waiting when it starts, and one you send while it works gets a round of its own after.

<!-- release 1.2.0 2026-11-25 -->

## Closing the corner panel works again
2026-11-25
*A finished, failed or cancelled import closes with its ×, and the panel folds small again.*

In 1.1.0 a cancelled or failed import came straight back a moment after you closed it, so the ×, the panel's own ×
and the fold seemed to do nothing. Now what you close stays closed, also after a reload, and folding the panel hides
its rows.

## Profiles: the looks your films are made in
2026-11-25
*Keep the looks your films are made in, and choose one, or none, each time you copy a brief.*

Profiles, under Make, holds the looks your films are made in: your company's own, or one you want to try. New profile
sets one up in a click: drop a brand book, logo, screenshots or a film and your AI fills it in, start from a film in
your library, or start blank. On its page, tell your AI what to change in your own words, and it does. Each one
plays itself at the top of its page, in its palette and typefaces, with its motion. Choose the typefaces from the ones
on your Mac or from Google Fonts, each shown in its own face. Start the motion from one of the built-in motions, then
change the pace, bounce, stagger and float, and pick as many scene changes (sixteen, from a cut on the beat to a whip
pan or an iris) and ways for words to arrive (eleven, from typewriter to scramble) as fit the look, the first leading.
Each setting has a small picture of what it does, hovering a style plays it, and Reset takes you back. New makes a motion of your own that any profile can use. Colours and typefaces its
words already name are offered in one click. Add the scenes that show the
look from a picker that puts the closest palettes first, and take the palette from them in one click.

Drop a brand book, a logo, screenshots or a film on Profiles and your AI drafts a profile from them: palette,
typefaces, motion, its own words and its rules. Your AI keeps adding the rules it learns on every film.

Briefs start in the default profile (the switch at the top of a profile's page). A board, a scene's brief and a whole
film's brief each have a profile beside the copy button: pick another, or No profile to copy the reference as it is.
A reference film's page can start a profile from its look. A project that had one brand and house rules now has them
as its first profile, and the scene page says Recreate instead of Recreate for your brand.

<!-- release 1.1.0 2026-11-25 -->

## Recreate a whole film
2026-11-24
*A reference film's page has Copy build brief: one prompt for your AI to rebuild the film as closely as it can.*

The brief holds the whole breakdown: every scene with its timing, what is on screen, how it moves and how to recreate
it, and the film's palette, type, tempo and signature moves. It asks for a study, not a restyle: the same scenes in the
same order and length, in the film's own look rather than your project's house style. Your AI starts it as a board of
every scene (`board new "<name>" --from-film <film>`) and a film from that board, so Build plays each beat beside the
scene it recreates.

## What came in stays in the corner
2026-11-24
*When a film or an upload finishes, the panel in the bottom corner keeps saying so until you close it.*

It used to fold away after a few seconds, so a film that finished while you looked elsewhere went by unseen. Now each
finished import or analysis stays, with Open to go straight to it, also after you reload the page. Close one with its
own ×, or all of them with the panel's.

<!-- release 1.0.0 2026-11-24 -->

## Spliced is on npm
2026-11-24
*One line sets Spliced up: `npx -y spliced-app setup`. Nothing to clone.*

Spliced is published as `spliced-app`. Paste the setup message from the README to your AI, or run
`npx -y spliced-app setup my-films` yourself: about a minute later you have a project, the example film rendered and
the app open. `npm install -g spliced-app` gives you a `spliced` command instead. A running Spliced now tells you when
a newer version is out; turn that off with `"updates": false` in `spliced.json`.

<!-- release 0.1.0 2026-11-24 -->

## The example film shows only made-up material
2026-11-24
*The introduction film and the example film no longer show frames of a real brand film: the film they study is made up.*

The example needed a film to study, and used to borrow one company's own brand film for it. Now the library, the
board and the strip in the example show a film that doesn't exist ("Plan it together", for a product called Acme),
drawn in code by `demo_frames.py` beside the example. The film kit's specimens and the skills' examples use made-up
names too, and the UI sound kit's record keeps each sound's prompt but no link to the account that made it. Nothing
changes in your own project: a breakdown that still carries the old `takeaways_for_...` field is read as before.

## No more crackles in Build's playback
2026-11-24
*The reference beside the film no longer jumps around while it plays, which could break up the film's sound.*

To keep the reference in step with each beat, Build used to jump it back into place every time it drifted, as often as
twice a second in a fast montage. Every jump made the Mac decode a fresh burst of video, and on a busy Mac the film's
own sound could crackle, mostly near cuts and never the same way twice. The reference now keeps in step by running a
little faster or slower, and only jumps when a new beat starts or you scrub. The render itself was never affected.

## Removing one sound effect leaves the rest alone
2026-11-24
*Taking an effect out of a film no longer changes how its other effects sound.*

Each effect hit picks one of the kit's takes of its kind and a small level variation. They used to be dealt out in
order through the whole film, so removing one pop moved every later hit onto a different take and level. Now each hit's
take and level come from that hit alone: remove or add an effect, and only that effect changes. Films get one new
shuffle the first time their effects are built again.

## Sound notes in the Notes tab
2026-11-24
*Notes on an effect, the music or the voice now sit in the Notes tab with the frame notes.*

A note left on the sound used to show only in the Sound panel, and the Notes tab just said one was open. Now every
sound note is listed with the frame notes, in film order, marked SFX, Music, Voice or Mix with the sound it's about.
Its time plays the moment, and you can mark it done, delete it or open it in the Sound panel from there.

## Build plays through, with the render's own sound
2026-11-24
*Build now starts on Play through and Render, and a changed mix is picked up without reloading.*

Build used to start on Stems: it muted the render and played the film's tracks itself, from a list read when the film
was opened. After the sound was changed, the open page kept playing the old list, so a removed effect could still be
heard on a render that didn't have it. Build now plays the render's own sound unless you choose Stems, and when the
film's sound is written again (new effects, a new take) the Sound panel reads it again by itself. It also plays the
film through by default, the beats following the playhead; Loop beat (L) is one click away.

## Zoom in on the timeline
2026-11-24
*In Build, the beat bar and the sound lanes zoom in together, down to single frames, with the time written along them.*

The beat bar always showed the whole film, so on a long one the beats were slivers, the notes sat on top of each other
and a time could only be read by hovering. Now there is a ruler under it with the time marked, and you can zoom: the
magnifying glasses under the bar, the = and - keys (0 shows the whole film again), or a pinch or ⌘-scroll on the bar,
which zooms where the pointer is. Scroll sideways to move along, or drag the thin strip under the ruler, which shows
where you are in the film. The closer you go, the finer the ruler: seconds, half seconds, then frames with their
numbers. While the film plays, the view follows the playhead.

The Sound tab shares the same view. Its lanes have the same ruler along the top, zoom the same way, and name each
effect once you are close enough to read it. Beat still jumps to the selected beat.

![The beat bar zoomed in, with a ruler in frames under it](changelog/timeline-zoom.jpg)

## A note on any scene, one key away
2026-11-24
*Open a scene and press N to write what you would steal from it and what you would change.*

Scenes could always carry a note of your own, but the field looked like a caption and was easy to miss. It is now
a box you can see, with a button beside the heart at the top of the scene (it lights up once the scene has a note),
and N puts the caret in it. The note is saved as you type. It shows as a mark on the scene's card, the Library's
With notes finds it, and it goes into the brief you copy, so your AI reads your take along with the breakdown.

![A scene open in the Library, with a note typed under its title](changelog/scene-note.jpg)

## The browser does what the Mac app does
2026-11-23
*Connect your AI, a real folder picker, a note when an import finishes, Recently viewed and New project now work in a browser too.*

Five things used to need the Mac app. In a browser, Setup now has Connect your AI: tick the agents and chat apps
that should get Spliced's tools, and it writes their settings. Add a folder opens your system's own folder picker
instead of asking you to type a path. When an import finishes while you are in another tab, the browser tells you
(it asks once whether it may), and the tab's title counts the imports still running. The tab strip has Back,
Forward and Recently viewed. And the project menu at the bottom of the sidebar has New project: choose a new or
empty folder, and Spliced makes the project and opens it. Dropping a folder on the window is the one thing still
only the Mac app can do, because a browser is never told where a dropped folder is.

## Your changes to a skill are kept
2026-11-23
*Spliced now remembers what it put in your project's skills, and never writes over a file you changed.*

`spliced agents install` used to replace Spliced's skills whole, your edits included. Now a skill file you have not
touched is updated quietly when Spliced is, and one you changed is left alone and named, in the command's output
and in Setup. `spliced agents install --force` replaces it anyway and keeps your version in `.cache/skills-kept/`.
Files you add to a skill's folder are never touched. Rules of your own are still better kept outside the skills, in
your project's `AGENTS.md` or `remotion/docs/HOUSE.md`, which the skills read first.

## Switch projects from the browser
2026-11-23
*The sidebar now names your project in the browser too, and its menu takes you to any other project you have opened.*

This used to be the Mac app's alone. In a browser nothing said which project you were looking at, and reaching
another one meant a terminal. Now the project's name sits at the bottom of the sidebar; click it for the projects you
have opened on this machine, newest first. Choosing one starts its app if it isn't running and takes the tab there.
The menu also makes a new project, and `spliced projects` lists them from a terminal.

## One command sets everything up
2026-11-23
*`spliced setup` goes from an empty folder to a rendered film: the project, your AI's skills, the film kit and the app.*

Starting used to be five commands in the right order. Now it is one, and it is what you paste to your AI: "Set up
Spliced in this folder: run `npx -y spliced-app setup`". About a minute later the example film is rendered and the app
is open. Run it again whenever you like: it only does what is still missing, and after an update of Spliced it brings
your project's skills and film kit up to date. It never turns a folder that already holds your files into a project;
name a new folder instead (`spliced setup my-films`).

## A film needs no service: voice and music from anywhere
2026-11-23
*Voice-over and music can come from any service your AI is connected to, from your own files, or be left out.*

Nothing outside your machine is needed to make a film: the motion library, the UI sounds and free footage come with
Spliced. Voice and music used to assume ElevenLabs. Now a voice is any voice service your AI can reach (name it in
`spliced.json` under `"voice"`, with `"provider"`), or your own recording, filed with `spliced voice file ... --plain
--source recording`. A music take is an audio file from a generator, from a track you have the rights to, or nothing
at all: the kit's sound recipe says how each is filed, and the arranging to your cuts is the same for all of them.
Setup now says plainly that these are extras.

## Spliced tells you when a newer version is out
2026-11-23
*In the browser, an Update button appears in the tab strip when a newer Spliced is out, with the command that gets it.*

The Mac app already updated itself; the browser version said nothing. Now a running Spliced asks once a day for the
newest version number (the request carries nothing about you or your project) and shows Update when there is one.
Settings has Check for updates, `spliced update` asks from a terminal, and Setup shows it as its second line. Turn it
off with `"updates": false` in `spliced.json`. When Spliced itself has been updated, your project's copy of its
skills is refreshed the next time you open it (a skill you changed is left alone).

## Two projects open side by side, and an app your AI can open
2026-11-23
*Each project now gets its own free port and keeps it, and `spliced open --background` starts the app and returns.*

Opening a second project, or having anything else on port 8765, used to stop Spliced with an error. Now a project
takes the port it had last time, or the next free one, and says where it is. For an agent, or a terminal you want
back, `spliced open --background` starts the app, opens it in your browser and returns with its address;
`spliced open --stop` stops it.

## Setup works on more machines
2026-11-23
*No Homebrew? ffmpeg now installs with one command and no password. Cursor and Gemini CLI count as your AI.*

On a Mac without Homebrew, Setup used to say only "install ffmpeg". It now gives a command that works there:
`uv tool install static-ffmpeg`, a ready-built ffmpeg that Spliced finds on its own. Setup also recognises Cursor and
Gemini CLI as your AI (it used to look only for Claude Code and Codex), every fix that is a command has a copy button
however Spliced is installed, and the hints Spliced prints name the command as you run it, `npx -y spliced-app`
included.

## The project's name moved to the bottom of the sidebar
2026-11-23
*In the Mac app, the project's name now sits quietly above the toolbar, out of the way of your work.*

With folders inside one project, and renders from a workspace landing in your project, there is little reason to
switch projects day to day. The name still opens the menu of projects when you need it (switch, open, make or close
one), and File, Open Project (⌘O) does the same.

## Gemini CLI works in your project too
2026-11-23
*Setup's Connect your AI (or `spliced agents install`) now gets Gemini CLI ready, next to Claude Code, Codex and Cursor.*

Gemini CLI opened in your project reads the same instructions as the others (a `GEMINI.md` that points at
`AGENTS.md`) and gets Spliced's tools (in `.gemini/settings.json`, beside any settings you already have there). The
first time, Gemini asks whether to trust the folder: say yes and the tools switch on. Its file tools are told to skip
your keys (`.geminiignore`). Several agents can now work on one film in the same folder, each reading the same plan.

## Renders from a workspace land in your project
2026-11-23
*A film rendered in a Conductor workspace (or any git worktree) now lands in your main project folder, where Spliced shows it.*

Each workspace is its own copy of your project, so a render made in one used to stay there: invisible when you opened
Spliced on your project, and gone when the workspace was archived. Now `spliced film render` in a workspace writes the
video into your main project's folder (the film's folder's `renders/`, or `remotion/out/`). The workspace still plays
it, and Spliced opened on your project lists the film under In other workspaces, with the workspace's name and branch,
until its branch is merged. Click it to play the render.

If you'd rather share finished videos through GitHub, set `"worktree_renders": "worktree"` in `spliced.json`: renders
then stay in the workspace and travel with its branch when you commit them.

## Folders for your films, boards and assets
2026-11-23
*Sort your work into folders, one per kind of video or one per client, and Build, Boards and Assets show it folder by folder.*

Make a folder with the + beside the folder filter, or `spliced folders add branding-videos`. It is a real folder inside
your project. Then open a film's menu or a board's menu and choose Move to folder. A film's renders go into its
folder's `renders/`, so you find them in Finder where you expect them; a HyperFrames film moves into the folder whole.
Pictures, clips and sounds you put straight into a folder show under it in Assets.

Build, Boards and Assets group by folder, and the filter above them shows one folder or everything; it stays the same
as you move between the three. A new board made while a folder is picked goes into it, and a film started from a board
goes where the board is. Everything not in a folder is Shared, and the Library is never sorted: every folder borrows
from all of it. Your AI follows the same folders: opened inside one, it starts its films and boards there.

![Build, sorted into folders](changelog/folders.jpg)

## Notes say when they were added; done ones can hide
2026-11-23
*Every note in Build shows its date and time, and one click takes the done notes off the bar under the film.*

A note in the Notes tab now says when it was added, a reply says when it came, and a done note says when it was
closed. Hover a time for the full date, or hover a marker on the beat bar to read the same there.

Done notes used to stay on the beat bar for good, so a film with a long history ended up with a row of green markers
around the few that still needed work. Hide done notes, at the right under the bar beside the film's length, takes
them off and leaves the open ones; the same button brings them back. Nothing is deleted: done notes are still in the
Notes tab, folded under the open ones as before. The choice is remembered, and it is in ⌘K too.

![The beat bar with its markers and the Hide done notes button, and notes below with the date and time each was added](changelog/note-times.jpg)

## Build no longer slows the Mac app down while it sits
2026-11-23
*A paused film in Build stopped redrawing itself, so the Mac app stays quick.*

Build rewrote its timecodes on every frame, even with the film paused, and each rewrite made the Mac app redraw the
transport's knobs. Left open on a film, it kept the Mac busy and everything felt laggy. The timecodes now change only
when the time does.

## Sound on is never silent
2026-11-23
*Turning a film's sound on in Build brings the volume knob back up if it was all the way down.*

The volume knob in Build's transport is remembered for each window, so a knob turned down to zero on another day
kept the film silent even with the sound key lit, and nothing said why. Now the sound key (or M) turns the level back
to full when it finds the knob at zero. Turn it down again from there as you like.

## Update app finds new changes from Applications too
2026-11-23
*A Mac app you built yourself and moved to Applications now offers Update app when there are new changes.*

A copy of Spliced built from a checkout used to know where its updates came from only while it stayed in that
checkout's `mac/build` folder: once moved to Applications it looked for a release instead, found none and said
nothing. It now remembers its checkout wherever it lives. Update app gets the new changes, builds the app again,
puts the new one where yours is and opens it with your projects. The app also looks again whenever you come back to it
after half an hour away, so new changes show up sooner. A copy made before this change has to be replaced by hand
once: build it again and move the new one to Applications.

## Switch projects in the Mac app
2026-11-22
*The Mac app now names the project you are in, and switches to another one from the same place.*

Under the logo, the sidebar shows this window's project. Click it for your recent projects: choosing one opens it in
this window in place of the one you are in. The same menu opens another project or makes a new one, shows the folder
in Finder, and closes the project to go back to the start window. File, Close Project (⇧⌘W) does that too. In the
command palette (⌘K) it is Switch project.

![The project's name at the top of the sidebar](changelog/project-switcher.jpg)

## Back and forward, service keys, and Update app
2026-11-22
*Each tab in the Mac app has its own back and forward, keys are pasted in the app, and the app updates itself.*

**Back and forward.** In the Mac app the arrows at the start of the tab strip, ⌘[ and ⌘], and a two-finger swipe
now take you back to the page you were on, and forward again, the way a browser tab does. Each tab keeps its own
history, and it survives the page reloading (it used to switch the buttons off).

**Service keys.** Settings has a Service keys section, and Setup offers it where a key is missing: paste your
ElevenLabs key (or a Pexels, Pixabay or Unsplash one) and it goes straight into this project's `.env`, readable only
by you and ignored by git. Spliced never shows it again: the app and `spliced keys` only say whether a key is set.
Your AI is told not to open `.env`, and Claude Code is set to refuse to read it. In a terminal, `spliced keys set
elevenlabs` asks for the key without showing what you paste.

**Update app.** When a newer Spliced is out, the Mac app shows Update app at the end of the tab strip (and in the
Spliced menu, Settings and the start window). It closes, updates and opens again with your projects. A copy built
from a checkout updates to the newest commits on its branch: it pulls them and builds the app again.

## Remotion installs itself
2026-11-22
*You no longer run `npm install` before you can render: Spliced installs Remotion when a project needs it.*

`spliced kit install` now puts the kit's packages in as well (Remotion and React, with npm). A project you clone,
a new worktree or a teammate's machine has the project's `remotion/` folder but not its packages: opening it in
Spliced starts installing them in the background, at exactly the versions the project's lock file names, and Setup
shows them as being installed until they are in. A render started before then installs them first instead of failing.
`spliced kit packages` does it by hand. Remotion is free for individuals and small teams and needs a company licence
above that; Spliced says so each time it installs it.

## Voice-over read by your AI, no key needed
2026-11-22
*If your AI is connected to ElevenLabs, it can now record a film's voice-over without a key in the project.*

`spliced voice record <film> --agent` gives your AI each changed line as a ready prompt, with the voice and model
from your project. Your AI reads it with its own ElevenLabs connector. Then `spliced voice file <film> <line> <files>`
takes the reads in exactly as Spliced's own recordings are: the line before it, read first so the tone carries
over, is cut away, every read is levelled to the same loudness, and each becomes a take you can pick in the
Sound panel. Setup now says this, so a missing key no longer looks like the end of the road.

Two smaller things. `spliced connect` run in a git worktree (a Conductor workspace, for one) now sends you to the
main checkout, since an app pointed at a worktree breaks when it is removed. `spliced film render` stops at once
with the fix when Remotion's packages aren't installed, and in a worktree it says that Spliced opened on the main
checkout won't list the render.

## Back, forward and recently viewed in the Mac app
2026-11-22
*The app's window gets the back and forward a browser has, a list of where you've been, and no title bar.*

At the start of the tab strip, the Mac app now has back and forward buttons (⌘[ and ⌘], or swipe with two fingers)
and a clock that opens **Recently viewed**: the boards, films, scenes and views you opened in this project, newest
first. Choose one to go there, or ⌘-click to open it in a new tab; ⌘Y opens the list from anywhere. In a browser
nothing changes, since it has its own back and forward.

The window no longer shows the project's name and folder across the top. The page runs to the top edge, the window's
buttons sit over the sidebar, and the empty part of the tab strip moves the window, as in other apps.

## A film kit, and an example film to start from
2026-11-22
*Spliced now comes with everything you need to make films, and a finished one to learn from.*

`spliced kit install` puts Spliced's film kit in your project: a motion library where a film asks for a role (an
entrance, a move, the camera) and a motion profile decides how it moves, every move as a specimen you can browse in
Systems, the recipes for craft and sound, and a set of crisp UI sounds. `spliced kit starter` adds an example film,
Spliced's own introduction, with its storyboard, its code and its sound, so you can open it in Build, render it and
borrow from it. Your own films and your own motion profiles stay yours: `spliced kit update` only replaces the
kit's files, and leaves any you changed by hand alone.

Ask your AI to make a film and it follows the new `make-film` skill, which reads your project's own house rules
first.

## Start without cloning anything
2026-11-22
*Spliced is an npm package now: one command and you are in.*

You no longer need to download Spliced's code to use it. `npx spliced-app init my-films` makes a project,
and `npx spliced-app open` opens the app on it. Or install it once with `npm install -g spliced-app`
and type `spliced` from then on. It uses the Python already on your computer, and if there isn't one, uv fetches it.

When you connect your AI to a project that you started this way, Spliced tells it to use the same npx command, so
it keeps working after npx has tidied up.

## Your library in the Claude app
2026-11-22
*Connect the Claude desktop app, Cursor or Codex to a project, and ask about it from any chat.*

Until now your AI reached Spliced by opening the project's folder. Chat apps don't open folders, so they keep a
list of tools of their own. Spliced can now add a project to that list: in the Mac app, **Connect your AI** in the
Project menu (or in Setup) shows the apps it found on your Mac with a box for each; from a terminal it is
`spliced connect claude-desktop`, `cursor` or `codex`. Then, in any chat, the app can search your library, read a
scene, and read or change a board, the same as an AI working in the folder.

Each project is added under its own name, so you can connect several. Everything else in the app's settings is
kept, and so is the file as it was before Spliced first changed it. Untick the box, or add `--remove`, to take a
project out again. Setup says which apps are connected.

## Spliced for Mac
2026-11-22
*A Mac app that opens each project in its own window, with nothing to install first.*

Spliced now comes as a Mac app too. Its start window lists your recent projects, opens a folder that is already a
project, or makes a new one, and you can drop a project folder on Spliced in the Dock. Each project opens in its own
window, and the projects you had open come back the next time you start it. Inside the window is the same Spliced
you know from the browser.

The window adds a few things a browser can't. **Add a folder** opens a real folder picker, and a folder dropped
anywhere on the window opens Add references on it. Downloads land in Downloads, and links to other sites open in
your browser. While films and folders come in, the Dock icon counts them, and a notification tells you when one is
done if you are working in another app. **Connect your AI** in the Project menu gives the AI you open in the project folder (Claude Code,
Codex, Cursor) Spliced's skills and its tools in one step. Everything Spliced needs to run is inside the app, so
there is no terminal and nothing to install before you start.

Your AI and the app see the same project: when the app is open, a change your AI makes to a board appears in its
window at once, whichever project it is. When a newer Spliced is out, the app says so in its Spliced menu and its
start window.

![The Spliced start window: recent projects, New project and Open a project](changelog/mac-app.jpg)

## Bring in a folder you already have
2026-11-21
*Point Spliced at a folder of pictures, clips and films, and it sorts them into the library.*

Most people arrive with a folder of things they have saved over the years. In Add references, **Add a folder**
takes its path, looks inside and tells you what is there before anything happens: how many pictures and GIFs, how
many videos. Then one button brings it in. Pictures and GIFs become uploaded references. Videos are sorted by
length: up to 15 seconds is a clip, one moment to borrow; anything longer is a film, cut into scenes like a link
you paste. Files are copied into the project, so nothing breaks when the folder moves, and your own folder is left
exactly as it was.

Each thing comes in once. Spliced tells files apart by what they hold, not by their names, so the same picture
saved twice is one reference, and running it again on the same folder only takes what is new. Looking, copying and
cutting films into shots happen on your machine and cost nothing; describing and tagging them is your AI's work,
and waits until you ask for it.

Your AI can do the same from the chat: "import my folder of references" (`spliced import <folder>`).

![The Add references sheet looking inside a folder: 212 pictures and GIFs, 8 videos, and a button to bring them in](changelog/folder.jpg)

## Assets opens at once
2026-11-21
*The list of every still, clip and sound no longer makes you wait.*

Opening Assets used to mean reading every film's code again to see which files it uses, each time. Spliced now
keeps that answer and makes it again only when a file changes. On a project with 1,200 files, Assets appears in
a twentieth of a second instead of a fifth.

## The Library stays fast, however large
2026-11-21
*Thousands of scenes now open as quickly as a few hundred.*

The Library used to build a card for every scene before showing anything, and build them all again whenever
something changed. It now makes only the cards near the window; every other scene holds its place, so the page
is as long as before and the scrollbar still tells the truth. On a library of 5,000 scenes the first cards appear
in about a quarter of a second instead of a second and a half, a filter takes a blink instead of a third of a
second, and searching everything went from half a second to instant.

## Stacks: a render's frames as one card
2026-11-21
*A hundred frames of one render are one card in Assets, not a hundred.*

When a Blender or code render lands as numbered frames (`f_0001.png`, `f_0002.png` and so on), Assets now shows
them as one stack: the middle frame, how many there are, and the frames running under your pointer as you move
across it. Click a stack to see every frame; each is still its own file, opens on its own, and the arrow keys
step from one to the next. "Copy the path" gives the frames' path with `#` for the number, to hand to your AI.
Build's Assets tab and the global search show stacks the same way, and `spliced film assets` prints one line
per stack (`--frames` lists every frame).

The app also loads reliably on a busy machine now: it could come up without some of its scripts when many
requests arrived at once.

![A stack opened to its frames](changelog/stacks.jpg)

## A film to start with
2026-11-21
*The welcome now opens with a short film of how Spliced works.*

The first time Spliced opens, the welcome plays a 36-second film beside its three steps: paste a link, see it cut
into scenes, find a move, borrow it for your board, and build your own film next to what it borrows from. It
starts without sound; turn the sound on in the player. Open the welcome again with ⌘K, Welcome.

## Each view says what it is for
2026-11-21
*The first time you open Library, Boards, Build, Sound or Assets, a few lines explain it.*

Under the heading of each main view, a short note says what the view is for and the two or three things to try,
in plain words, with the film words explained on hover. "Got it" puts that one away for good. If you already know
your way around, "Hide all of these" puts every one away at once. They come back from Settings (View explainers),
and ⌘K, "About this view", shows the one for the view you are in.

![The Library explaining itself](changelog/explain.jpg)

## Put the import history away
2026-11-20
*The Add reference sheet can hide what has finished, and keep only what is under way.*

Under the box where you paste a link, Add reference lists your recent imports. "Hide history" puts the finished
ones out of sight and leaves what is still downloading, being read, or waiting for your AI. It stays that way
until you choose "Show history".

## Search in every view, and one search for everything
2026-11-20
*Films, Moves, Boards, Styles, Build and every film's page have a search bar. ⌘K now finds the rest too.*

Each view that lists things has its own search bar, top right: type and what doesn't match steps aside. It
looks further than the titles. Boards are found by a line of their script, films in production by a beat or by
the note you left on one, films by their look or a named move. Leaving the view empties its bar, so you never
come back to a list that is quietly still filtered.

The global search (⌘K, or the Search field in the sidebar) now reaches everything: a single line on a board, a
beat of a film in production, a named move, a look from Styles, a film word. Choosing a result opens the place it
lives, already narrowed to it; a beat opens Build on that beat. Results are also stricter than before: a few
letters scattered across a long description no longer count as a match.

![The global search finding a scene and a named move for one word](changelog/search.jpg)

## The version you are running, and what changed
2026-11-20
*Settings shows which Spliced this is. This list opens from there.*

Settings now names the version of Spliced that is running, and the exact build when it runs from a checkout.
"What's new" opens this list, newest first. A dot on the Settings icon says there is something here you have
not seen yet.

## Your app's real code
2026-11-20
*Tell Spliced where your product's code is, and your AI rebuilds its screens from what really ships.*

The best source for a film's interface is the code behind it. A project can now say where that is, with
`"app": {"code": "~/code/your-app"}` in `spliced.json`: a folder on your machine or a GitHub address. Setup
shows it under Make films, and `spliced agents install` tells your AI to rebuild screens from the components,
styles and words that ship there, never from memory or a screenshot. GitHub now leads the list of what your AI
can be connected to.

![Setup showing where your app's real code is, and GitHub among the connections](changelog/app-code.jpg)

## The app explains itself
2026-11-20
*Faster tooltips everywhere, and a glossary for the film words.*

Every control now explains itself with the app's own tooltip: the first waits a moment, and moving from one
control to the next they are instant. Film-making has its own words, so the ones you meet here (beat, board,
take, bed, stem and a dozen more) are explained in plain terms. A word with a dotted underline shows its meaning
when you point at it, and the whole list opens from Settings or with ⌘K, Glossary. Each item in the sidebar
says what it is.

![The glossary of film words](changelog/glossary.jpg)

## It calls your AI by its name
2026-11-20
*The app no longer assumes you work with Claude.*

Where the app used to say "paste it into Claude" or "Claude is listening", it now names the AI your project
uses: "Claude" if your project has Claude read its imports, your own name for it if you set one with
`"agent": {"name": "..."}`, and "your AI" otherwise.

## A welcome for someone new
2026-11-20
*Three steps, shown once: collect films you love, connect your AI, make your own.*

The first time Spliced opens it says what it is and where to start. Each step leads to a real place and knows
whether you have already done it, so in a project that is under way it reads as a map. An empty library, an
empty board and an empty Build view now say what they are for and how to begin. Open the welcome again with
⌘K, Welcome.

![The welcome on a new project](changelog/welcome.jpg)

## Setup: what this machine can do
2026-11-20
*One screen that says what is ready, and the single step that unlocks the next thing.*

Setup lists what Spliced can do here, level by level: browse, collect, analyse, make films, generate. Nothing
beyond browsing is required. Every line says what it unlocks and how to add it, with the command to copy, and
"Copy for your AI" hands the whole job to your own AI, one step at a time. `spliced doctor` gives the same
answer in a terminal.

## Your AI gets Spliced's tools
2026-11-20
*Search the library, edit boards, read a film's notes and start a render, from any AI that speaks MCP.*

`spliced agents install` gives your project's AI what it needs: Spliced's skills, a section in the project's
`AGENTS.md`, and Spliced's own MCP server. With it, an AI that has no terminal can still search scenes, read
and change boards, file and close notes on a film, and render a beat in the background. It has been run with
Claude Code and with Codex.

## Imports wait for your AI
2026-11-20
*Adding a film no longer starts an AI in the background unless your project asks for that.*

When you add a reference, Spliced downloads it and cuts it into shots. The breakdown is your AI's work, and
by default it now waits for you to hand it over ("needs your AI", with the line to give it). A project that
prefers a background session says so in `spliced.json`, and that session is fenced in: it may read, edit
files in the project and run Spliced's own commands.

## Spliced is its own tool
2026-11-20
*One command, `spliced`, working on any folder you make a project.*

Spliced no longer lives inside the films it was built for. Install it once, then `spliced init` makes any
folder a project with its own library, boards and films, and `spliced open` starts the app on it. With no
arguments, `spliced` lists everything it can do.

## Safer, and quicker to load
2026-11-20
*The app only answers its own page, and reloads cost almost nothing.*

The app's server now refuses requests from any other website open in your browser, and serves only pictures,
clips and sounds from your project: never its code, its settings or your keys. The library loads compressed
and is fetched again only when it has changed.
