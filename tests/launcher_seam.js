// Loaded before bin/spliced.js in every test that starts it (support.py). The launcher starts Python clean, so that Python would not load
// run_on_top/ and would know the real account. Here its first line does: the account is the test's own and the real settings are closed, for
// that Python and for what it starts. A Python started any other way is refused. A file of the tests, never of the package.
"use strict";
const child_process = require("node:child_process");
const path = require("node:path");
const SEAM = path.join(__dirname, "run_on_top");
const FIRST = `import runpy, os; os.environ['TESTS_ACCOUNT']; runpy.run_path(${JSON.stringify(path.join(SEAM, "sitecustomize.py"))}); os.environ['PYTHONPATH'] = ${JSON.stringify(SEAM)}; `;
delete process.env.NODE_OPTIONS;   // (for the launcher alone)

const spawn = child_process.spawn;
child_process.spawn = (cmd, args, ...more) => {
  const at = args.indexOf("-c");
  if (at < 0) throw new Error("the launcher starts Python in a way the tests can't keep from the real settings (tests/launcher_seam.js)");
  return spawn(cmd, [...args.slice(0, at + 1), FIRST + args[at + 1], ...args.slice(at + 2)], ...more);
};
