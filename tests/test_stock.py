"""The free libraries that need a key (spliced/stock.py): asked with the person's key as ever, or through a plug-in that
answers for one (plugins.stock_libraries) when there is none. No library is ever called."""
import os, sys, unittest
from unittest import mock

import support

sys.path.insert(0, support.TOOLS)
import plugins  # noqa: E402
import stock  # noqa: E402

PHOTO = {"photos": [{"id": 7, "alt": "A kite", "photographer": "Ada", "photographer_url": "u", "url": "p", "width": 3, "height": 2,
                     "src": {"medium": "m", "original": "o"}}]}
HITS = {"hits": [{"id": 8, "tags": "kite", "user": "Grace", "user_id": 1, "pageURL": "p", "webformatURL": "w", "largeImageURL": "l"}]}
SPLASH = {"id": "x9", "user": {"name": "Alan", "links": {"html": "h"}}, "links": {"html": "h", "download_location": "https://api.unsplash.com/photos/x9/download?ixid=abc"},
          "urls": {"small": "s", "raw": "https://images.example/r?x=1"}}


class Libraries(unittest.TestCase):
    def setUp(self):
        self.keys, self.sent, self.asked = {}, [], []
        self.served = []
        for p in (mock.patch.object(stock, "env", lambda name: self.keys.get(name, "")),
                  mock.patch.object(stock, "get_json", self.get_json),
                  mock.patch.object(plugins, "hooks", lambda what: self.served if what == "stock_libraries" else [])):
            p.start()
            self.addCleanup(p.stop)

    def get_json(self, url, headers=None):
        self.sent.append((url, headers))
        return PHOTO["photos"][0] if "/v1/photos/" in url else PHOTO if "pexels" in url else {"results": [SPLASH]} if "unsplash" in url else HITS

    def plugin(self, **more):
        def answers(name, got):
            return lambda path, params: self.asked.append((name, path, params)) or got
        self.served = [("acme", lambda: {"pexels": answers("pexels", PHOTO), "pixabay": answers("pixabay", HITS), **more})]

    def ready(self):
        return [s["id"] for s in stock.sources() if s["ready"]]

    def test_with_a_key_each_is_asked_as_ever(self):
        self.keys = {"PEXELS_API_KEY": "k1", "PIXABAY_API_KEY": "k2", "UNSPLASH_ACCESS_KEY": "k3"}
        self.assertEqual(self.ready(), ["pexels", "pixabay", "unsplash", "nasa", "openverse"])
        stock.pexels("red kite", "photo", 5)
        stock.pixabay("red kite", "photo", 5)
        stock.unsplash("red kite", "photo", 5)
        stock.resolve("pexels:photo:7")
        stock.resolve("pixabay:photo:8")
        self.assertEqual(self.sent, [
            ("https://api.pexels.com/v1/search?query=red+kite&per_page=5", {"Authorization": "k1"}),
            ("https://pixabay.com/api/?key=k2&q=red+kite&per_page=5&safesearch=true&image_type=photo", None),
            ("https://api.unsplash.com/search/photos?query=red+kite&per_page=5", {"Authorization": "Client-ID k3", "Accept-Version": "v1"}),
            ("https://api.pexels.com/v1/photos/7", {"Authorization": "k1"}),
            ("https://pixabay.com/api/?key=k2&id=8", None)])

    def test_with_no_key_and_no_plugin_they_are_not_ready(self):
        self.assertEqual(self.ready(), ["nasa", "openverse"])
        r = stock.search("red kite", "photo", ["pexels", "pixabay", "unsplash"])
        self.assertEqual((r["results"], r["missing"], self.sent), ([], ["pexels", "pixabay", "unsplash"], []))

    def test_a_plugin_answers_for_the_libraries_it_names(self):
        self.plugin()
        self.assertEqual(self.ready(), ["pexels", "pixabay", "nasa", "openverse"])
        r = stock.search("red kite", "photo", ["pexels", "pixabay", "unsplash"], 5)
        self.assertEqual([(x["id"], x["author"], x["license"]) for x in r["results"]],
                         [("pexels:photo:7", "Ada", "Pexels License"), ("pixabay:photo:8", "Grace", "Pixabay Content License")])
        self.assertEqual(r["missing"], ["unsplash"])
        self.assertEqual(stock.resolve("pixabay:photo:8")["download"], "l")
        self.assertEqual(sorted(self.asked[:2]) + self.asked[2:], [
            ("pexels", "/v1/search", {"query": "red kite", "per_page": 5}),
            ("pixabay", "/api/", {"q": "red kite", "per_page": 5, "safesearch": "true", "image_type": "photo"}),
            ("pixabay", "/api/", {"id": "8"})])
        self.assertEqual(self.sent, [], "nothing went out from here")

    def test_the_persons_own_key_comes_first(self):
        self.plugin()
        self.keys = {"PEXELS_API_KEY": "k1"}
        stock.pexels("red kite", "photo", 5)
        self.assertEqual((len(self.sent), self.asked), (1, []))

    def test_a_plugins_refusal_is_said_beside_the_others_results(self):
        def no(path, params):
            raise RuntimeError("Not today.")
        self.plugin(pexels=no)
        r = stock.search("red kite", "photo", ["pexels", "pixabay"], 5)
        self.assertEqual((r["errors"], len(r["results"])), ({"pexels": "Not today."}, 1))

    def test_a_plugin_that_names_a_library_there_is_not_is_left_out(self):
        self.plugin(acme=lambda path, params: {})
        with mock.patch.object(plugins, "_FAILED", []) as failed:
            self.assertEqual(self.ready(), ["nasa", "openverse"])
            self.assertEqual(len(failed), 1)

    def test_the_names_are_the_same_in_both_places(self):
        self.assertEqual(list(plugins.LIBRARIES), list(stock.KEYS))
        self.assertEqual(set(stock.APIS), set(stock.KEYS))


if __name__ == "__main__":
    unittest.main()
