"""A stand-in for the person's AI, for the browser tests: no model, no network. It prints the steps an agent would, one a
line as JSON ({"film", "says"}: the film the step names, and the line for the screen), and does them with Spliced's own code.

    ai_standin.py <looks at> [<makes>]     # asks where the first film is, then makes the second under its own name (one
                                           # that is there already is changed), or nothing at all (it ends with 1, as an
                                           # agent that failed)
"""
import json, os, subprocess, sys

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spliced")


def step(film, says):
    print(json.dumps({"film": film, "says": says}), flush=True)


def main(looks, makes=None):
    step(looks, "Reading where the film is")
    subprocess.run([sys.executable, os.path.join(TOOLS, "film.py"), "status", looks], capture_output=True, timeout=60)   # (there is none)
    if not makes:
        return 1
    step(makes, "Starting the film")
    sys.path.insert(0, TOOLS)
    import film, hfkit
    d = os.path.join(film.VIDEOS_DIR, makes)
    if not os.path.isdir(d):
        os.makedirs(d)
        hfkit.write(d, {}, fmt="1280x720")
    with open(os.path.join(d, "compositions", "open.html"), "a") as f:
        f.write("<!-- written -->")   # (its one scene is written: the film plays)
    step(makes, "Checking the film")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
