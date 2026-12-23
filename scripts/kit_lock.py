#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""The lock file the film kit ships (spliced/kit/lock.json), made again from its package.json: every package a project gets, at
one version, with the hash of what it holds. Run it after a version in spliced/kit/project/package.json changes:

  python3 scripts/kit_lock.py

It asks npm's public registry, in a temporary folder, and runs no package's own scripts.
"""
import json, os, subprocess, tempfile

KIT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spliced", "kit")

if __name__ == "__main__":
    with open(os.path.join(KIT, "project", "package.json"), encoding="utf-8") as f:
        pkg = json.load(f)
    pkg.update(name="films")
    pkg.pop("scripts", None)
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "package.json"), "w", encoding="utf-8") as f:
            json.dump(pkg, f)
        subprocess.run(["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--registry=https://registry.npmjs.org/"],
                       cwd=d, check=True)
        with open(os.path.join(d, "package-lock.json"), encoding="utf-8") as f:
            lock = json.load(f)
    with open(os.path.join(KIT, "lock.json"), "w", encoding="utf-8") as f:
        json.dump(lock, f, indent=1)
        f.write("\n")
    print(f"spliced/kit/lock.json: {len(lock['packages']) - 1} packages")
