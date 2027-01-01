#!/bin/sh
# Which parts a run checks, as name=yes/no lines for $GITHUB_OUTPUT (tests/test_ci.py tries it on made-up histories).
#   what-runs.sh pull-request   mac. HEAD is GitHub's merge of the pull request into its base. FULL=true (a fork's or a bot's
#                               pull request) looks at every file that can act differently on a Mac, else at the app's own.
#   what-runs.sh nightly        unit, browser, mac: nothing when main is where the last green nightly run was ($LAST_GREEN);
#                               mac only when one of its files changed since then.
#   what-runs.sh swift          swift: only when mac/ changed since the last green scan of main ($LAST_GREEN).
#   what-runs.sh asked          unit, browser, mac: the ones named in $WANT (a run-* label, or the boxes ticked by hand).
# "yes" whenever it can't be told. Git is asked about the paths themselves, never for a list of names to read.
set -eu
# The Mac app, and what its check runs
APP="mac .github/workflows/ci.yml .github/scripts/what-runs.sh scripts/check.sh"
# What else can act differently on a Mac: what starts the engine in the app, how files are written there, and the locks Blender and a film's
# own sound script are started in
# (tests/test_ci.py holds this list to what those import)
MAC="$APP
  spliced/__init__.py spliced/__main__.py spliced/askperson.py spliced/blenderlock.py spliced/blender/render.sb spliced/bounds.py spliced/cli.py spliced/locate.py spliced/maclock.py spliced/paths.py spliced/person.py spliced/plugins.py
  spliced/projects.py spliced/readfile.py spliced/soundevents.py spliced/soundevents.sb spliced/starts.py spliced/writefile.py
  tests/support.py tests/test_askperson.py tests/test_blenderlock.py tests/test_writefile.py tests/test_opening.py tests/test_soundevents.py tests/test_mac_updates.py tests/test_mac_window.py tests/mac_window.swift"

changed() {   # <since> <path>...
  since="$1"; shift
  if [ -n "$since" ] && git rev-parse -q --verify "$since^{commit}" >/dev/null && git diff --quiet "$since" HEAD -- "$@"; then echo no; else echo yes; fi
}

case "${1:-}" in
  pull-request)
    if [ "${FULL:-true}" = false ]; then list="$APP"; else list="$MAC"; fi
    base=""; if git rev-parse -q --verify HEAD^2 >/dev/null; then base="HEAD^1"; fi   # (no merge: it can't be told)
    echo "mac=$(changed "$base" $list)" ;;
  nightly)
    if [ -n "${LAST_GREEN:-}" ] && [ "$LAST_GREEN" = "$(git rev-parse HEAD)" ]; then
      echo "main hasn't moved since the last green nightly run: nothing to check" >&2
      printf 'unit=no\nbrowser=no\nmac=no\n'
    else
      printf 'unit=yes\nbrowser=yes\nmac=%s\n' "$(changed "${LAST_GREEN:-}" $MAC)"
    fi ;;
  swift)
    echo "swift=$(changed "${LAST_GREEN:-}" mac .github/workflows/codeql-swift.yml)" ;;
  asked)
    for part in unit browser mac; do
      case " $(printf '%s' "${WANT:-}" | tr '\n' ' ') " in *" run-$part "*|*" run-all "*) echo "$part=yes" ;; *) echo "$part=no" ;; esac
    done ;;
  *) echo "usage: $0 pull-request|nightly|swift|asked" >&2; exit 2 ;;
esac
