"""The sizes a film exports at (film.export_sizes, the Export sheet and `film render --resolution`), and the smaller
HyperFrames export, which is the full render scaled down."""

import json
import os
import shutil
import subprocess
import sys
import unittest

import support


class Sizes(unittest.TestCase):
    def run_in(self, code):
        root = support.project(self)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, "-c", f"import sys, json; sys.path.insert(0, {support.TOOLS!r}); import film\n{code}"],
                           cwd=root, env={**env, "SPLICED_PROJECT": root, "SPLICED_OFFLINE": "1"}, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_by_the_films_shape_and_engine(self):
        got = self.run_in(
            "out = {}\n"
            "for engine in ('remotion', 'hyperframes'):\n"
            "    for f in ('1920x1080', '1080x1920', '1280x720', '1440x1080'):\n"
            "        out[engine + ' ' + f] = [f\"{x['id']} {x['width']}x{x['height']}\" for x in film.export_sizes({'engine': engine, 'format': f, 'slug': 'x'})]\n"
            "print(json.dumps(out))")
        self.assertEqual(got["remotion 1920x1080"], ["720p 1280x720", "1080p 1920x1080", "4k 3840x2160"])
        self.assertEqual(got["remotion 1080x1920"], ["720p 720x1280", "1080p 1080x1920", "4k 2160x3840"])
        self.assertEqual(got["hyperframes 1920x1080"], got["remotion 1920x1080"])
        self.assertEqual(got["hyperframes 1280x720"], ["720p 1280x720", "4k 3840x2160"], "larger only by a whole multiple")
        self.assertEqual(got["hyperframes 1440x1080"], ["720p 960x720", "1080p 1440x1080"], "no 4K name for 4:3")
        self.assertEqual(got["remotion 1440x1080"], ["720p 960x720", "1080p 1440x1080", "4k 2880x2160"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_a_smaller_hyperframes_export_is_scaled_to_size(self):
        got = self.run_in(
            "import subprocess\n"
            "subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=1920x1080:d=0.2', '-pix_fmt', 'yuv420p', 'a.mp4'], check=True)\n"
            "film._scaled_down('a.mp4', {'width': 1280, 'height': 720})\n"
            "print(json.dumps(film.video_size('a.mp4')))")
        self.assertEqual(got, [1280, 720])

    def test_the_sheets_facts(self):
        got = self.run_in("print(json.dumps([film.export_info('demo', 'remotion/out/demo-v1.mp4'), film.export_info('demo', '../../etc/passwd')['render']]))")
        info, outside = got
        self.assertEqual([x["id"] for x in info["sizes"] if x["own"]], ["180p"])
        self.assertEqual(info["duration"], 6)
        self.assertIsNone(outside, "only one of the film's own renders is looked at")


if __name__ == "__main__":
    unittest.main()
