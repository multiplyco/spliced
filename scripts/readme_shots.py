# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright", "pillow"]
# ///
"""The docs' pictures of an empty project: the welcome and the glossary, as someone new sees them.

  uv run scripts/readme_shots.py               # writes docs/images/welcome.jpg and glossary.jpg

The other pictures of the app, in docs/readme/ and docs/images/, show a demo project of films for made-up brands, which is
kept outside this repository. This script can't take those, and never writes them. (3d.jpg is a render, mac-app.jpg the Mac
app's own window.)

Needs ffmpeg and uv (the welcome says what this machine lacks). Uses Playwright's own Chromium, headless
(`playwright install chromium`).
"""
import os, shutil, socket, subprocess, sys, tempfile, time, urllib.request

from PIL import Image
from playwright.sync_api import sync_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(REPO, "docs", "images")
DOCS_W = 1440
ELSEWHERE = ("The other pictures of the app, in docs/readme/ and docs/images/, are taken on a demo project of films for made-up brands, "
             "which is kept outside this repository. This script takes only welcome.jpg and glossary.jpg, and leaves the others as they are.")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def save(png, name, to):
    img = Image.open(png).convert("RGB")
    wide = min(img.width, DOCS_W)
    img = img.resize((wide, round(img.height * wide / img.width)), Image.LANCZOS)
    out = os.path.join(to, name)
    img.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    print(f"  {os.path.relpath(out, REPO)}  {os.path.getsize(out) // 1024} KB")


def launch(p):
    # Playwright's own Chromium, never the installed browser: nothing here can reach the screen, the clipboard or the keychain
    return p.chromium.launch(args=["--use-mock-keychain", "--password-store=basic"])


def first_run(browser, tmp):
    """The welcome and the glossary, as someone with a new, empty project sees them."""
    root, port = os.path.join(tmp, "new"), free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith("SPLICED_")}
    env.update({"SPLICED_NO_UPDATE_CHECK": "1", "SPLICED_NO_ANALYTICS": "1", "SPLICED_PICKER": "false", "XDG_CONFIG_HOME": os.path.join(tmp, "config-new")})
    subprocess.run([sys.executable, os.path.join(REPO, "spliced", "cli.py"), "init", root], env=env, check=True, capture_output=True)
    server = subprocess.Popen([sys.executable, os.path.join(REPO, "spliced", "toolbox.py"), "--port", str(port), "--no-open"],
                              env={**env, "SPLICED_PROJECT": root}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        wait_for(base)
        page = browser.new_context(viewport={"width": 1200, "height": 760}, device_scale_factor=1, color_scheme="dark").new_page()
        shot = os.path.join(tmp, "shot.png")
        page.goto(f"{base}/app/")
        page.wait_for_selector(".wl-steps button", timeout=15000)
        time.sleep(2.5)
        page.screenshot(path=shot)
        save(shot, "welcome.jpg", DOCS)
        page.click('[data-a="words"]')
        page.wait_for_selector(".gl-sheet", timeout=5000)
        time.sleep(1.0)
        page.screenshot(path=shot)
        save(shot, "glossary.jpg", DOCS)
    finally:
        server.terminate()
        server.wait()


def wait_for(base):
    for _ in range(100):
        try:
            urllib.request.urlopen(base + "/api/info", timeout=1)
            return
        except Exception:
            time.sleep(0.2)
    sys.exit(f"the server at {base} didn't start")


def main():
    if sys.argv[1:]:   # (it once took a folder for a made-up project, and every picture)
        sys.exit(ELSEWHERE)
    if not shutil.which("ffmpeg") or not shutil.which("uv"):
        sys.exit("ffmpeg and uv are needed")
    tmp = tempfile.mkdtemp(prefix="spliced-readme-")
    with sync_playwright() as p:
        browser = launch(p)
        first_run(browser, tmp)
        browser.close()
    shutil.rmtree(tmp, ignore_errors=True)
    print(ELSEWHERE)


if __name__ == "__main__":
    main()
