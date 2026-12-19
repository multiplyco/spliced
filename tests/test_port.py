"""Where a project's app is served (toolbox.pick_port): always one of its ports, so what must keep away from the app
knows where it can be before it starts."""
import os, shutil, socket, tempfile, unittest
from unittest import mock

import support  # noqa: F401  (puts the package on the path)
import toolbox


class Port(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.file = os.path.join(self.dir, "port")

    def pick(self, last):
        with open(self.file, "w") as f:
            f.write(str(last))
        with mock.patch.object(toolbox, "PORT_FILE", self.file), mock.patch.object(toolbox.paths, "CACHE", self.dir):
            return toolbox.pick_port()

    def test_the_last_one_again_only_when_it_is_one_of_them(self):
        ours = range(toolbox.FIRST_PORT, toolbox.FIRST_PORT + toolbox.PORTS)
        with socket.socket() as k:
            k.bind(("127.0.0.1", 0))
            elsewhere = k.getsockname()[1]   # (free once this is closed)
        got = self.pick(elsewhere)
        self.assertIn(got, ours)
        with open(self.file) as f:
            self.assertEqual(f.read(), str(got), "and remembered for next time")
        last = next(p for p in reversed(ours) if toolbox.port_free(p))
        self.assertEqual(self.pick(last), last)


if __name__ == "__main__":
    unittest.main()
