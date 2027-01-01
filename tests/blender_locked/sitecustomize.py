"""Put on a test's PYTHONPATH, so that no test ever finds, checks or starts the Blender on the machine it runs on (blenderlock.py).

STANDIN_LOCK unset: as off a Mac, no lock and no gate. STANDIN_LOCK=<folder>: as on a Mac, whatever this is, with that folder's Blender.app
(made by the test) for the only one here, and the folder's own `sandbox-exec` and `codesign` in place of macOS's."""
import os, runpy, sys

if os.environ.get("TESTS_ACCOUNT"):   # (only one sitecustomize is loaded)
    runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "run_on_top", "sitecustomize.py"))
given = list(getattr(sys, "argv", []))
# (What is put in place below is blenderlock's own copy of maclock's names: changing maclock.here or maclock.SANDBOX wouldn't reach it.)
import blenderlock  # noqa: E402  (Spliced's modules take --project out of the arguments, which the stand-in for Blender is to be given)
if given:
    sys.argv[:] = given

at = os.environ.get("STANDIN_LOCK")
blenderlock.here = lambda: bool(at)
blenderlock._apps = lambda person: [os.path.join(at, "Blender.app")] if at else []
if at:
    blenderlock.SANDBOX, blenderlock.CODESIGN = os.path.join(at, "sandbox-exec"), os.path.join(at, "codesign")
    blenderlock.cache = lambda: os.path.join(at, "gpu")
    blenderlock.spelled = os.path.realpath
    import connected
    connected.offered = lambda: True
    if os.environ.get("STANDIN_SWITCH"):   # (the person's own switch, which test_connected.py tries for real)
        connected.on = lambda tool, root=None: os.environ["STANDIN_SWITCH"] == tool
