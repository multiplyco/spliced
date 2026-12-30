"""Run one of Spliced's scripts as if a person had started it, for the tests: python asperson.py <pid of the test run> <script> [args].

The tests may themselves be run by an AI (an agent's shell, a person's Claude Code), and Spliced then rightly takes every
delete in them for the AI's. Here what is above the test run doesn't count, and only that: an AI program the test itself puts
between (a stand-in called claude) is still found. This is a file of the tests, never of the package: nothing a person or an AI
sets makes Spliced itself do this (spliced/person.py)."""
import os, runpy, sys

run, script = int(sys.argv[1]), sys.argv[2]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
import askperson, person  # noqa: E402

# No test opens a window on anyone's screen: the question is answered by a stand-in, and it says no unless the test says otherwise.
askperson.command = lambda *words: (["/bin/sh", "-c", os.environ.get("TESTS_DIALOG") or "echo no", "dialog", *words], lambda r: r.stdout.strip())

os.environ["TESTS_RUN"] = str(run)
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_on_top", "sitecustomize.py"))   # (the test run is the top)
if os.environ.get("TESTS_PS"):   # (a stand-in for ps: person.PS)
    person.PS = (os.environ["TESTS_PS"],)
if os.environ.get("TESTS_NO_PROC"):   # (a machine with no /proc to list the programs from: person.PROC)
    person.PROC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-proc")
sys.argv = sys.argv[2:]
runpy.run_path(script, run_name="__main__")
