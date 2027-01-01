#!/bin/sh
# The evidence for a merge: Spliced's suites, run the same way here and on GitHub (.github/workflows/ and this file are the only places
# that say how), so a contributor's run, a reviewer's and GitHub's mean the same thing.
#   scripts/check.sh [unit] [browser] [mac]      (no part named: unit and browser; --browser and --mac work too)
# unit     the app's JavaScript parses, every Python file compiles on the oldest Python Spliced promises, the unit tests on it (four
#          classes at a time, tests/parallel.py), and that Spliced installs and runs: with uv, with `spliced setup`, and through npx.
# browser  the app in a real browser: Playwright's own Chromium, headless, never yours. browser:2 is only its second part (SECTIONS in
#          tests/smoke.py says what is in which): GitHub runs the parts at once, each on a machine of its own. The evidence is all of it.
# mac      on a Mac with Xcode's tools: how files are written there, the lock Blender is started in, which folders its app opens, and the Mac app builds and
#          its engine runs on its own. Opens no window.
# Needs uv, Node.js and ffmpeg. What it installs goes into a temporary folder, removed at the end; your own Spliced is left alone.
# Any failure ends it with an error, and so does a test that was expected to fail and passed. The last lines say what passed, on which
# commit, how many files were changed or untracked, and whether that commit has the current main in it: two pull requests that pass
# alone can break together, so run it on the branch with main merged in, right before the merge.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
parts=""
for a in "$@"; do case "$a" in unit|browser|browser:[1-9]|mac) parts="$parts $a" ;; --browser|--mac) parts="$parts ${a#--}" ;; *) echo "usage: $0 [unit] [browser] [mac]" >&2; exit 2 ;; esac; done
[ -n "$parts" ] || parts=" unit browser"
if [ "$parts" = " mac" ]; then tools="uv"; else tools="uv node npm ffmpeg ffprobe"; fi
for t in $tools; do command -v "$t" >/dev/null || { echo "$t isn't on PATH, and this needs it" >&2; exit 1; }; done

MAIN=""
if [ "${GITHUB_ACTIONS:-}" != true ]; then   # (GitHub checks out one commit, and its own rules hold a merge to the current main)
  # main as it is now, from the address in package.json: `origin` can be a fork
  git fetch -q "$(sed -n 's/.*"git+\(https:[^"]*\)".*/\1/p' package.json)" main
  MAIN="$(git rev-parse FETCH_HEAD)"
fi
TMP="$(mktemp -d "${TMPDIR:-/tmp}/spliced-check.XXXXXX")"
TMP="$(cd "$TMP" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
trap 'exit 1' INT TERM
# The tests make their projects in here too. When it lies inside a checkout, they aren't part of it: git looks no further up, what
# reads git's files itself (projects.py) stops at an empty .git, and npm at this package.json (else it writes a lock file into the checkout)
GIT_CEILING_DIRECTORIES="$TMP"; TMPDIR="$TMP/t"; export GIT_CEILING_DIRECTORIES TMPDIR
mkdir "$TMPDIR" "$TMP/.git"
echo '{}' > "$TMP/package.json"
step() { printf '\n== %s\n' "$*"; }
python() { uv run -q --no-project --python 3.12 python -W error "$@"; }

# Runs Spliced as someone new to it: settings, tools and home of its own. What uv and npm have downloaded is still used.
as_new() (
  UV_CACHE_DIR="$(uv cache dir)"; UV_PYTHON_INSTALL_DIR="$(uv python dir)"; npm_config_cache="$(npm config get cache)"
  mkdir -p "$TMP/home"
  export UV_CACHE_DIR UV_PYTHON_INSTALL_DIR npm_config_cache HOME="$TMP/home" XDG_CONFIG_HOME="$TMP/home/.config" XDG_CACHE_HOME="$TMP/home/.cache" \
    XDG_DATA_HOME="$TMP/home/.local/share" UV_TOOL_DIR="$TMP/tools" UV_TOOL_BIN_DIR="$TMP/bin" DO_NOT_TRACK=1
  "$@"
)

# (One command a line in these: `set -e` doesn't see a failure in the middle of `a && b && c`)
installed() {   # with uv: a new project, then one command that sets a project up, and the app in the background
  uv tool install -q --python 3.12 "$ROOT"
  PATH="$TMP/bin:$PATH"; export PATH
  mkdir "$TMP/one" "$TMP/two"
  cd "$TMP/one"
  spliced init films
  cd films
  spliced library --check
  spliced board boards
  cd "$TMP/two"
  spliced setup films --no-render --no-open
  cd films
  test -f remotion/src/films/splice-explainer/storyboard.json
  test -f .claude/skills/make-film/SKILL.md
  trap 'spliced open --stop >/dev/null 2>&1 || true' EXIT
  spliced open --background --no-open
  spliced projects
  spliced open --stop
}
npx_only() {   # the npm package, without the repo or an installed `spliced`
  mkdir "$TMP/npm"
  npm pack --silent --pack-destination "$TMP/npm" >/dev/null
  cd "$TMP/npm"
  bare=""; IFS=:; for d in $PATH; do [ -x "$d/spliced" ] || bare="$bare${bare:+:}$d"; done; unset IFS
  S() { PATH="$bare" npx -y --package "$TMP"/npm/*.tgz spliced "$@"; }
  S --version
  S init films
  cd films
  S agents install
  S board boards
  grep -q '"npx"' .mcp.json
}

unit() {
  step "the app's JavaScript parses"
  for f in spliced/web/*.js; do node --check "$f"; done
  step "every Python file compiles on Python 3.12"
  PYTHONPYCACHEPREFIX="$TMP/pycache" python -m compileall -q -f spliced starter scripts tests
  step "unit tests"
  python tests/parallel.py
  step "it installs, one command sets a project up, and the app starts and stops"
  as_new installed
  step "the npm package works through npx"
  as_new npx_only
}
browser() {
  step "the app in a real browser"
  uv run -q --no-project --with playwright python -m playwright install chromium
  PYTHONUNBUFFERED=1 uv run tests/smoke.py ${1:+--part "$1"}   # (each line as it comes, also into a file)
}
mac() {
  [ "$(uname)" = Darwin ] || { echo "The mac part runs on a Mac" >&2; return 1; }
  step "how files are written, with a Mac's own locks and sandbox"
  python -m unittest discover tests -p test_writefile.py
  step "what the lock Blender is started in lets a program do (Blender itself is never started)"
  python -m unittest discover tests -p test_blenderlock.py -k Places -k Profile
  step "what the lock a film's sound_events.py is started in lets it do"
  python -m unittest discover tests -p test_soundevents.py
  step "which folders open as projects, with the Mac app's own code"
  python -m unittest discover tests -p test_opening.py
  step "what Check for Updates says, with the Mac app's own code"
  python -m unittest discover tests -p test_mac_updates.py
  step "a click in the Mac app's kind of window is the person's (on GitHub's Mac only)"
  python -m unittest discover tests -p test_mac_window.py
  step "the question in the Mac's own window: its script, with no window opened"
  python -m unittest discover tests -p test_askperson.py
  step "the Mac app builds"
  mac/build.sh --dmg
  step "the engine inside it runs on its own"
  B="$ROOT/mac/build/Spliced.app/Contents/Resources/bin/spliced"
  mkdir "$TMP/mac" "$TMP/machome"
  S() { env -i HOME="$TMP/machome" PATH=/usr/bin:/bin GIT_CEILING_DIRECTORIES="$GIT_CEILING_DIRECTORIES" "$B" "$@"; }
  S --version
  cd "$TMP/mac"
  S init films
  S --project films board boards
  cd "$ROOT"
}

for p in $parts; do case "$p" in browser:*) browser "${p#*:}" ;; *) "$p" ;; esac; done
printf '\nscripts/check.sh: passed:%s on %s, %s file(s) changed or untracked\n' "$parts" "$(git rev-parse --short HEAD)" "$(git status --porcelain --untracked-files=all | grep -c . || true)"
if [ -n "$MAIN" ]; then
  short="$(git rev-parse --short "$MAIN")"
  if git merge-base --is-ancestor "$MAIN" HEAD; then echo "scripts/check.sh: HEAD contains origin/main ($short)"
  else echo "scripts/check.sh: HEAD does NOT contain origin/main ($short): bring main in and run this again before merging"; fi
fi
