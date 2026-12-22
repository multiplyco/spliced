"""The browser the browser tests drive: Playwright's own, with a clipboard of its own."""


# A clipboard that lives in the page, so no test reads or writes the one on the computer running it
CLIPBOARD = """(() => {
  let held = '';
  const own = { writeText: async (t) => { held = String(t); }, readText: async () => held, write: async () => {}, read: async () => [] };
  Object.defineProperty(Navigator.prototype, 'clipboard', { configurable: true, get: () => own });
  const run = Document.prototype.execCommand;
  Document.prototype.execCommand = function (cmd, ...rest) {
    if (/^(copy|cut)$/i.test(cmd)) {
      const el = document.activeElement;
      held = el && 'value' in el ? el.value.slice(el.selectionStart, el.selectionEnd) : String(getSelection());
      return true;
    }
    return /^paste$/i.test(cmd) ? false : run.call(this, cmd, ...rest);
  };
})();"""


# Never the person's keychain or password store. Playwright passes both today; said here, it doesn't hang on that
NO_KEYCHAIN = ["--use-mock-keychain", "--password-store=basic"]


def own_browser(playwright, headless=True):
    """Playwright's own Chromium, never the person's Chrome, with every page's clipboard its own (CLIPBOARD)."""
    try:
        browser = playwright.chromium.launch(headless=headless, args=NO_KEYCHAIN)
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"{e}\n\nGet the tests' browser with: uv run --with playwright python -m playwright install chromium")
    new_context = browser.new_context

    def context(**kw):
        ctx = new_context(**kw)
        ctx.add_init_script(CLIPBOARD)
        return ctx

    def page(**kw):
        return context(**kw).new_page()

    browser.new_context, browser.new_page = context, page
    return browser
