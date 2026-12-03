"""A new workspace's folder (projects.place_for): ~/Spliced/<name>, never outside it, whatever the name holds."""
import os, tempfile, unittest
from unittest import mock

import support  # noqa: F401  (puts the tools on the path)
import projects


class WorkspaceFolder(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.env = mock.patch.dict(os.environ, {"SPLICED_WORKSPACES": self.home})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_a_name_becomes_a_folder_in_the_workspaces_folder(self):
        self.assertEqual(projects.place_for("Acme launch"), os.path.join(self.home, "Acme launch"))

    def test_a_taken_name_gets_a_number(self):
        os.makedirs(os.path.join(self.home, "Acme"))
        self.assertEqual(projects.place_for("Acme"), os.path.join(self.home, "Acme 2"))

    def test_a_name_that_tries_to_leave_stays_inside(self):
        for name in ("../escape", "/etc/passwd", "..", "../../x", "a/../../b"):
            try:
                root = projects.place_for(name)
            except ValueError:
                continue
            self.assertTrue(root.startswith(self.home + os.sep), f"{name!r} -> {root}")


if __name__ == "__main__":
    unittest.main()
