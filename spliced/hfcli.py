"""The HyperFrames command line, as Spliced runs it: one pinned version, nothing sent home.

HyperFrames (npm `hyperframes`, Apache-2.0) checks, snapshots and renders HTML films. Spliced runs it:
  - from HYPERFRAMES_CLI when that names a binary (the hosted image, the tests),
  - else a `hyperframes` on the PATH,
  - else `npx --yes hyperframes@<VERSION>`, so every machine runs the same version without installing anything.
Every run has its telemetry, update check and skill installs switched off.
"""
import os
import shutil

VERSION = "0.10.0"
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}


def argv(*args):
    """The command to run `hyperframes <args>`."""
    own = os.environ.get("HYPERFRAMES_CLI")
    if own and os.path.isfile(own) and os.access(own, os.X_OK):
        return [own, *map(str, args)]
    found = shutil.which("hyperframes")
    if found:
        return [found, *map(str, args)]
    return ["npx", "--yes", f"hyperframes@{VERSION}", *map(str, args)]


def env(base=None):
    """The environment it runs in: the caller's, with HyperFrames kept quiet."""
    return {**(os.environ if base is None else base), **QUIET}


def available():
    """Can HyperFrames run here (its own binary, or npx to fetch it)?"""
    own = os.environ.get("HYPERFRAMES_CLI")
    return bool(own and os.path.isfile(own)) or bool(shutil.which("hyperframes")) or bool(shutil.which("npx"))
