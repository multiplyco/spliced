# Spliced for Mac

A native Mac app around the same Spliced: each project opens in its own window, served by its own copy of the
server that `spliced open` runs. Everything inside the window is the app you know from the browser; the window adds
what a browser can't do.

- **Projects as windows.** A start window lists recent projects, opens one (a folder with a `spliced.json`) or makes
  a new one. Drop a project folder on Spliced in the Dock to open it. Projects open at quit open again at launch.
  The project's name sits at the top of the page's sidebar (`html.in-app`); clicking it opens a native menu of
  projects (`AppDelegate.projectMenu`): a recent one replaces this window, or open or make another in its place, or
  Close Project (⇧⌘W) for the start window.
- **No terminal needed.** The engine (the `spliced` package) and `uv` are inside the app. It runs with the
  person's own Python 3.10+ if there is one, and otherwise has uv fetch one, once.
- **Brings what renders films.** At launch the app asks the engine what is missing (`spliced runtime --json`); on
  the first run, or when something has gone, the "Getting Spliced ready" window (`Runtime.swift`) shows
  `spliced runtime install --json` as it fetches Node.js 22 (nodejs.org's darwin tarball for the Mac's chip, its
  SHA-256 checked against the pin in `spliced/runtime.py` and nodejs.org's SHASUMS256.txt), HyperFrames 0.10.0 and
  its Chrome, and a ready-built ffmpeg when the Mac has none, into `~/Library/Application Support/Spliced/runtime`.
  Its `bin/` is first on the engine's PATH (`Engine.swift`). A failed step says why, with Try Again; Not Now goes
  on without it; Spliced, Get Spliced Ready runs it again. Nothing global changes: no Homebrew, no shell profile.
  `SPLICED_SUPPORT_DIR` puts Spliced's folder elsewhere, for a check on a clean slate.
- **New projects are set up.** New Project runs `spliced init`, opens the window, and runs the rest of
  `spliced setup` (skills, AGENTS.md, MCP, HyperFrames warmed) in the background. Making an existing folder a project
  runs `init` only.
- **Folders.** "Add a folder…" in Add references is a real folder picker, and a folder dropped anywhere on the window
  opens Add references on it. Files dropped on the window still upload as before.
- **Connect your AI** (Project menu, or Setup in the window): one sheet for `spliced agents install` (agents that
  open the folder: Claude Code, Codex, Cursor) and `spliced connect` for each chat app found on the Mac (the
  Claude desktop app, Cursor, Codex), ticked when already connected. Entries point at the command inside the app.
- **Command line tool** (Spliced menu or Settings): links `~/.local/bin/spliced` to the command inside the app.
- **Imports in the Dock.** The Dock icon counts the imports running in every open project, and a notification says
  when one finishes while you are in another app (click it to go to the project).
- **No title bar.** The page runs to the top edge; the traffic lights sit over the sidebar's top strip, and the
  tab strip's empty space moves the window (the page reports where that is, `DragStrip` in `ProjectWindow.swift`).
  At the start of the tab strip: back, forward (⌘[ ⌘]) and Recently viewed (⌘Y), drawn by the page only in the app
  (`html.in-app`, `SP.native`).
- **Downloads** go to Downloads; links to other sites open in the browser; `prompt()` and file pickers are native.

## How it fits together

| File | What |
| --- | --- |
| `Sources/Spliced/AppDelegate.swift` | Launch, the menu bar, opening and making projects |
| `Sources/Spliced/Server.swift` | One project's server: starts `spliced --project <folder> open --no-open --port <n>`, or uses the one already running (`.cache/server.json`), and stops it with the window |
| `Sources/Spliced/ProjectWindow.swift` | The window: the web view, the bridge the page calls (`SP.native` in `web/core.js`), folder drops, downloads |
| `Sources/Spliced/Engine.swift` | Which `spliced` runs (built in, or the one on this Mac) and the environment it gets (Spliced's own runtime first, then the login shell's PATH: an app opened from the Dock gets a bare one) |
| `Sources/Spliced/Runtime.swift` | Getting ready: what Spliced needs to make films, fetched by `spliced runtime install`, shown in its own window |
| `Sources/Spliced/Projects.swift` | Recent projects, and each project's port, kept so the page's own memory (welcome seen, theme) survives |
| `Sources/Spliced/StartWindow.swift`, `Settings.swift` | The start window; Settings (engine, reopen, command line tool) |
| `Sources/Spliced/Debug.swift` | Screenshots and JavaScript for checks, only with `SPLICED_DEBUG=1` (`scripts/snap.swift`) |
| `Resources/spliced` | The command inside the app: finds a Python and runs the bundled engine (its compiled files go to `~/Library/Caches/Spliced`, so the signed app is never written to) |
| `Resources/Spliced.entitlements` | What the app asks of the hardened runtime: nothing, and why each exception isn't needed |
| `build.sh` | Builds `build/Spliced.app` (`--dmg` for a disk image, `--universal` for Intel too, `--sign` to sign and notarise) |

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
(working on Spliced itself), choose "The spliced command on this Mac" in Settings.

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
release copy says nothing. `SPLICED_RELEASES_URL` points a copy at a stand-in for checks.

**Updates and signing.** A signed, notarised release updates the same way: the new app comes off the release's
.dmg (downloaded by the app, so macOS doesn't quarantine it) with its signature and stapled ticket, and replaces this
one. A copy running from the disk image, or from Downloads before it was moved (macOS runs that from a read-only
place of its own), can't replace itself: Update app says to move it to Applications first. Sparkle isn't needed for
this.

## Signing

Without a signature from a Developer ID, the app runs only on the Mac that built it, and elsewhere only after the
person allows it under System Settings, Privacy & Security. Signing needs the company's Apple Developer account.

**On a Mac, once:**

1. In the Apple Developer account (Certificates, Identifiers & Profiles), make a **Developer ID Application**
   certificate, download it and double-click it, so it and its private key are in the login keychain.
   `security find-identity -v -p codesigning` lists it as `Developer ID Application: <Company> (<TEAMID>)`.
2. Store notarisation credentials in the keychain, under a profile name of your choosing. With an App Store Connect
   API key (App Store Connect, Users and Access, Integrations, a key with the Developer role; download the .p8 once):

   ```sh
   xcrun notarytool store-credentials spliced --key ~/Downloads/AuthKey_<KEYID>.p8 --key-id <KEYID> --issuer <ISSUER-ID>
   ```

   Or with an Apple ID and an app-specific password (appleid.apple.com, Sign-In and Security, App-Specific
   Passwords): `xcrun notarytool store-credentials spliced --apple-id <you@company> --team-id <TEAMID>`, which asks
   for the password. Either way the secret stays in your keychain; build.sh only names the profile.

**Each build:**

```sh
SPLICED_NOTARY_PROFILE=spliced mac/build.sh --universal --dmg --sign
```

`--sign` finds the Developer ID Application identity in the keychain (`SPLICED_SIGN_IDENTITY` picks one when there
are several), signs every binary inside the app (uv) and then the app, with the hardened runtime and
`Resources/Spliced.entitlements`, notarises the app and staples it, then signs, notarises and staples the dmg. With
no identity it says so and signs ad hoc. `SPLICED_SIGN_IDENTITY=-` signs ad hoc with the hardened runtime, to check
on this Mac that the app still runs under it.

The hardened runtime needs no exceptions here (the entitlements file says why for each): the page runs in WebKit's
own processes, and Python, Node, uv and Chrome are processes of their own with their own signatures, so the app's
restrictions don't reach them.

**In CI** (`.github/workflows/release.yml`, run by hand with a tag or without one): add these repository secrets,
and the dmg it builds is signed and notarised. It is kept as the run's artifact, and attached to the release when a
tag is given.

| Secret | What |
| --- | --- |
| `MAC_CERT_P12` | The Developer ID Application certificate and its private key, exported from Keychain Access as .p12, then `base64 -i cert.p12 \| pbcopy` |
| `MAC_CERT_PASSWORD` | The password the .p12 was exported with |
| `NOTARY_API_KEY` | The App Store Connect API key: the text of the .p8 file |
| `NOTARY_API_KEY_ID` | Its key ID |
| `NOTARY_API_ISSUER` | The issuer ID shown above the keys in App Store Connect |

The run puts them in a keychain of its own and deletes it at the end.

## Not done yet

- **ChatGPT.** It connects to tool servers by web address, not to one running on this Mac; Codex is OpenAI's way
  in for now.

## The icon

`Resources/AppIcon.icns` is made from the brand's app icon with `scripts/make-icon.sh` (Chrome draws it on Apple's
icon grid, `sips` and `iconutil` pack it):

```sh
mac/scripts/make-icon.sh spliced/web/brand/splice-appicon-ink.svg mac/Resources/AppIcon.icns
```
