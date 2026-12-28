# Spliced for Mac

A native Mac app around the same Spliced: each project opens in its own window, served by its own copy of the
server that `spliced open` runs. Everything inside the window is the app you know from the browser; the window adds
what a browser can't do.

- **Projects as windows.** A start window lists recent projects, opens one (a folder with a `spliced.json`) or makes
  a new one. Drop a project folder on Spliced in the Dock to open it. Projects open at quit open again at launch.
  The app calls a project a workspace. Settings, Workspace, Switch workspace in the page opens a native menu of
  workspaces (`AppDelegate.projectMenu`): a recent one replaces this window, New
  Workspace asks for a name and makes `~/Spliced/<name>`, or Close Workspace (⇧⌘W) for the start window.
- **No terminal needed.** The engine (the `spliced` package) and `uv` are inside the app. It runs with the
  person's own Python 3.12+ if there is one, and otherwise has uv fetch one, once.
- **Folders.** "Add a folder…" in Add references is a real folder picker, and a folder dropped anywhere on the window
  opens Add references on it. Files dropped on the window still upload as before.
- **Connect your AI** (Project menu, or Setup in the window): one sheet for `spliced agents install` (agents that
  open the folder: Claude Code, Codex, Cursor) and `spliced connect` for each chat app found on the Mac (the
  Claude desktop app, Cursor, Codex), ticked when already connected. Entries point at the command inside the app.
- **Command line tool** (Spliced menu or Settings): links `~/.local/bin/spliced` to the command inside the app.
- **Imports in the Dock.** The Dock icon counts the imports running in every open project, and a notification says
  when one finishes while you are in another app (click it to go to the project).
- **No title bar.** The page runs to the top edge; its title row (`web/shell.css`) runs across the whole window with
  the traffic lights at its start, centred on it (`placeLights` in `ProjectWindow.swift`), and its empty space moves
  the window (the page reports where that is, `DragStrip` in `ProjectWindow.swift`).
  At the start of the tab strip: back, forward (⌘[ ⌘]) and Recently viewed (⌘Y), drawn by the page only in the app
  (`html.in-app`, `SP.native`).
- **Downloads** go to Downloads; links to other sites open in the browser; `prompt()` and file pickers are native.

## How it fits together

| File | What |
| --- | --- |
| `Sources/Spliced/AppDelegate.swift` | Launch, the menu bar, opening and making projects |
| `Sources/Spliced/Gate.swift` | Which folders this copy opens: any, or what the engine lets in when its Info.plist says `SplicedKeepsProjects` |
| `Sources/Spliced/Work.swift`, `Waiting.swift` | What the engine takes a moment for (that question, making a workspace), done beside the app's main thread with a limit, and the small panel that says so when it takes more than half a second |
| `Sources/Spliced/Server.swift` | One project's server: starts `spliced --project <folder> open --no-open --port <n>`, or uses the one already running (`.cache/server.json`), and stops it with the window |
| `Sources/Spliced/ProjectWindow.swift` | The window: the web view, the bridge the page calls (`SP.native` in `web/core.js`), folder drops, downloads |
| `Sources/Spliced/Engine.swift` | Which `spliced` runs (built in, or the one on this Mac) and the environment it gets (the login shell's PATH: an app opened from the Dock gets a bare one) |
| `Sources/Spliced/Projects.swift` | Recent projects, and each project's port, kept so the page's own memory (welcome seen, theme) survives |
| `Sources/Spliced/StartWindow.swift`, `Settings.swift` | The start window; Settings (engine, reopen, command line tool) |
| `Sources/Spliced/Debug.swift` | Screenshots and JavaScript for checks, only with `SPLICED_DEBUG=1` (`scripts/snap.swift`) |
| `Resources/spliced` | The command inside the app: finds a Python and runs the bundled engine (its compiled files go to `~/Library/Caches/Spliced`, so the signed app is never written to) |
| `Resources/Spliced.entitlements` | What the app asks of the hardened runtime when someone signs a build with a Developer ID: nothing, and why each exception isn't needed |
| `build.sh` | Builds `build/Spliced.app` (`--dmg` for a disk image, `--universal` for Intel too), signed ad hoc |

Each project keeps its own port (8766 and up; 8765 is the terminal's). The server writes `.cache/server.json`, so
`spliced board` and other commands find the window's server, and a `spliced open` in a terminal opens the running
one instead of starting a second.

## Build and run

Needs the Swift toolchain (Xcode or the Command Line Tools, `xcode-select --install`) and `uv`.

```sh
mac/build.sh                         # build/Spliced.app, signed ad hoc for this Mac
open mac/build/Spliced.app
open -a mac/build/Spliced.app ~/films/my-project   # straight into a project
```

The app carries a copy of `spliced/` from the checkout it was built from. To run your checkout's live code instead
(working on Spliced itself), choose "This Mac's command" in Settings, Mac app (⌘,).

For checks and pictures: start it with `open --env SPLICED_DEBUG=1 -a mac/build/Spliced.app`, then
`swift mac/scripts/snap.swift out.png` writes the front window (or the page, while part of it is in full screen),
`out.txt` its words and buttons and the web view's size, `--menu "<item>"` runs an item of its menu of projects,
`--window fullscreen` puts the window in or out of full screen, `--js "..."` runs JavaScript in its pages and
`--eval out.txt "..."` writes what that JavaScript returns.

## Releases

`scripts/release.py publish` makes the GitHub release (private, like the repo). Running `.github/workflows/release.yml`
by hand (Actions, "mac app for a release", with the tag) then builds the app for both chips (`build.sh --universal --dmg`, with uv for both, downloaded at the version of the uv that built it) and attaches
`Spliced-<version>.dmg` to that release.

**Updates** (`Updates.swift`): checked at launch, every four hours, when the app comes to the front after half an hour
or more, and with Spliced, Check for Updates. A copy installed from a release asks for the latest release of Info.plist's
`SplicedReleases`; Update app downloads its .dmg, puts the new app where this one is and opens it. A copy built from a
checkout (`mac/build/Spliced.app` inside a clone, or a copy of it moved elsewhere, such as Applications: `build.sh`
writes the clone's path into its Info.plist as `SplicedCheckout`, except for a .dmg) asks git whether its branch's
upstream has new commits; Update app pulls them (`--ff-only`), runs `build.sh`, puts the new build where this copy is
and opens it. Either way the project windows come back. The page shows Update app at the end of the tab strip and under
Settings; the log is `~/Library/Logs/Spliced/update.log`. While the release repo is private or has no release, a
release copy says nothing by itself, and Check for Updates says it couldn't check. `SPLICED_RELEASES_URL` points a copy at a stand-in for checks.

**Updates of an app that isn't notarised.** The new app comes off the release's .dmg, downloaded by the app itself,
so macOS doesn't quarantine it and it opens without asking again. A copy running from the disk image, or from
Downloads before it was moved (macOS runs that from a read-only place of its own), can't replace itself: Update app
says to move it to Applications first. A copy in a folder this account can't write to (Applications, for an account that
isn't an administrator) asks for an administrator with macOS's own password prompt and swaps the app with their rights
before quitting. Every swap moves the old app aside first and puts it back if the new one can't go in. The log says
where the app was and whether the account could write there. Sparkle isn't needed for this.

## Opening it the first time

`build.sh` signs the app ad hoc, not with a Developer ID, and it isn't notarised. It runs on the Mac that built it. On
another Mac, macOS refuses it the first time it is opened from a downloaded .dmg: open it once, then in **System
Settings, Privacy & Security** choose **Open Anyway** for Spliced and confirm. After that it opens like any app, and
its updates (above) don't ask again.

## Signing your own build

Someone with an Apple Developer account can sign a build with their own Developer ID Application identity after
`build.sh` has made it: every binary inside first (uv), then the app, with the hardened runtime and
`Resources/Spliced.entitlements`. Notarising it (`xcrun notarytool submit`, then `xcrun stapler staple`) is up to
them too.

```sh
ID="Developer ID Application: <Name> (<TEAMID>)"
codesign --force --options runtime --timestamp --sign "$ID" mac/build/Spliced.app/Contents/Resources/tools/uv
codesign --force --options runtime --timestamp --entitlements mac/Resources/Spliced.entitlements --sign "$ID" mac/build/Spliced.app
```

The hardened runtime needs no exceptions here (the entitlements file says why for each): the page runs in WebKit's
own processes, and Python, Node, uv and Chrome are processes of their own with their own signatures, so the app's
restrictions don't reach them.

## Not done yet

- **ChatGPT.** It connects to tool servers by web address, not to one running on this Mac; Codex is OpenAI's way
  in for now.

## The icon

`Resources/AppIcon.icns` is made from the brand's app icon with `scripts/make-icon.sh` (Playwright's own
Chromium, or the browser `CHROME` names, draws it on Apple's icon grid, `sips` and `iconutil` pack it):

```sh
mac/scripts/make-icon.sh spliced/web/brand/splice-appicon-ink.svg mac/Resources/AppIcon.icns
```
