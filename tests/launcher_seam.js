// Loaded first by every node a test starts, however it is started (NODE_OPTIONS, support.py), and does nothing unless that node runs the
// launcher, bin/spliced.js, by whatever name, link or copy. The launcher starts Python clean, so that Python would not load run_on_top/ and
// would know the real account. Here its first line does: the account is the test's own and the real settings are closed, for that Python and
// for what it starts. A Python started any other way is refused. A file of the tests, never of the package.
"use strict";
const child_process = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const LAUNCHER = fs.realpathSync(path.join(__dirname, "..", "bin", "spliced.js"));
const SEAM = path.join(__dirname, "run_on_top");
const FIRST = `import runpy, os; os.environ['TESTS_ACCOUNT']; runpy.run_path(${JSON.stringify(path.join(SEAM, "sitecustomize.py"))}); os.environ['PYTHONPATH'] = ${JSON.stringify(SEAM)}; `;

function launches() {
  try {
    const p = fs.realpathSync(require.resolve(path.resolve(process.argv[1])));   // (node adds the .js to a name without it)
    return p === LAUNCHER || fs.statSync(p).size === fs.statSync(LAUNCHER).size && fs.readFileSync(p).equals(fs.readFileSync(LAUNCHER));
  } catch { return false; }   // (no file: a line of code, or none)
}

const spawn = child_process.spawn;
if (launches()) child_process.spawn = (cmd, args, ...more) => {
  const at = args.indexOf("-c");
  if (at < 0) throw new Error("the launcher starts Python in a way the tests can't keep from the real settings (tests/launcher_seam.js)");
  return spawn(cmd, [...args.slice(0, at + 1), FIRST + args[at + 1], ...args.slice(at + 2)], ...more);
};
