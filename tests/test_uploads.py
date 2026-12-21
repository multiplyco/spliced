"""Uploaded references (spliced/uploads.py): the list as it is read from uploads.json, whoever wrote it."""
import json, os, subprocess, sys, unittest

import support


class Read(unittest.TestCase):
    def setUp(self):
        self.root = support.project(self)
        self.index = os.path.join(self.root, "library", "uploads", "uploads.json")

    def items(self, change):
        with open(self.index) as f:
            d = json.load(f)
        change(d["items"])
        raw = json.dumps(d)
        with open(self.index, "w") as f:
            f.write(raw)
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import uploads; print(json.dumps(uploads.items()))", support.TOOLS],
                           capture_output=True, text=True, cwd=self.root, env={**os.environ, "SPLICED_PROJECT": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.index) as f:
            self.assertEqual(f.read(), raw, "reading changes nothing in the file")
        return json.loads(r.stdout)

    def test_an_upload_is_read_as_it_is(self):
        with open(self.index) as f:
            kept = json.load(f)["items"]
        self.assertEqual(self.items(lambda xs: None), kept)
        got = self.items(lambda xs: xs[0].update(duration=2.5, width=None))[0]
        self.assertEqual((got["duration"], got["width"], got["height"]), (2.5, None, 64))

    def test_a_size_or_a_length_that_is_no_number_is_none(self):
        for bad in ("96", "<b>96</b>", {"length": 1}, [96], True):
            got = self.items(lambda xs: xs[0].update(width=bad, height=bad, duration=bad))[0]
            self.assertEqual((got["width"], got["height"], got["duration"]), (None, None, None), repr(bad))

    def test_an_upload_whose_id_is_no_id_is_left_out(self):
        got = self.items(lambda xs: xs.extend([{**xs[0], "id": x} for x in ("a<b>", 'a"b', "../x", "a b", "", None, {"a": 1})] + ["not an upload", None]))
        self.assertEqual([x["id"] for x in got], ["f1x7u0", "a b"], "a name with a space is one a person may give")


if __name__ == "__main__":
    unittest.main()
