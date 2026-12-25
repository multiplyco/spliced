"""Where Spliced goes when it opens a web address (webget.py), and what each thing that opens one does with it.

Every host here is made up: a stand-in look-up says which address it has, and a stand-in for the connection takes the
ones on the public internet to a small server on this machine, so nothing leaves it."""
import http.server, os, socket, subprocess, sys, threading, unittest
from unittest import mock

import support
import digest, uploads, webget, website  # noqa: E401,E402  (support puts the package on the path)

PUBLIC, PRIVATE = "93.184.215.14", "10.0.0.8"
HOSTS = {"acme.example": [PUBLIC], "cdn.acme.example": [PUBLIC], "inside.example": [PRIVATE], "both.example": [PUBLIC, PRIVATE]}


class Net:
    """The stand-ins: .looked is every name looked up, .dialled every address connected to, .asked every request."""
    def __init__(self, test, pages, hosts=None):
        self.looked, self.dialled, self.asked, self.hosts = [], [], [], {**HOSTS, **(hosts or {})}
        net = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                name = self.headers["Host"].split(":")[0] + self.path
                net.asked.append(name)
                code, kind, body = pages.get(name, (404, "text/plain", b""))
                self.send_response(code)
                self.send_header(*(("Location", kind) if code in (301, 302) else ("Content-Type", kind)))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        test.addCleanup(srv.server_close)
        test.addCleanup(srv.shutdown)
        port, connect = srv.server_address[1], socket.socket.connect

        def look(host, p, *a, **k):
            net.looked.append(host)
            if host not in net.hosts:
                raise socket.gaierror(8, "no such host")
            found = net.hosts[host]
            found = found.pop(0) if found and isinstance(found[0], list) else found
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, p or 0)) for a in found]

        def dial(sock, where):
            net.dialled.append(where[0])
            return connect(sock, ("127.0.0.1", port))
        for p in (mock.patch.object(webget.socket, "getaddrinfo", look), mock.patch.object(socket.socket, "connect", dial),
                  mock.patch.object(webget.urllib.request, "getproxies", dict)):
            p.start()
            test.addCleanup(p.stop)


def hosted(test, on="1"):
    p = mock.patch.dict(os.environ, {"SPLICED_HOSTED": on})
    p.start()
    test.addCleanup(p.stop)


OK = (200, "text/plain", b"hello")


class AnAddress(unittest.TestCase):
    def test_public_or_not(self):
        for a in ("127.0.0.1", "10.0.0.8", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1", "240.0.0.1",
                  "::1", "::", "fe80::1%en0", "fc00::1", "fec0::1", "ff02::1", "::ffff:10.0.0.8", "64:ff9b::a00:8", "2002:a00:8::1"):
            self.assertFalse(webget.public(a), a)
        for a in (PUBLIC, "8.8.8.8", "2606:2800:21f:cb07::1", "::ffff:8.8.8.8", "64:ff9b::808:808"):
            self.assertTrue(webget.public(a), a)


class ARequest(unittest.TestCase):
    def test_looked_up_once_and_opened_there(self):
        net = Net(self, {"acme.example/a": OK}, {"acme.example": [[PUBLIC], [PRIVATE]]})   # a second look would say otherwise
        with webget.open("http://acme.example/a", trip=webget.Trip(public=True)) as r:
            self.assertEqual(r.read(), b"hello")
        self.assertEqual((net.looked, net.dialled), (["acme.example"], [PUBLIC]))

    def test_https_goes_to_the_checked_address_too(self):
        net = Net(self, {})
        with self.assertRaises(OSError):   # (the server here speaks no https)
            webget.open("https://acme.example/a", timeout=3)
        self.assertEqual((net.looked, net.dialled), (["acme.example"], [PUBLIC]))

    def test_hosted_opens_the_public_internet_only(self):
        hosted(self)
        net = Net(self, {"acme.example/a": OK})
        for u in ("http://inside.example/a", "http://both.example/a"):
            with self.assertRaisesRegex(webget.Refused, "not on the public internet"):
                webget.open(u)
        self.assertEqual(net.dialled, [])
        webget.open("http://acme.example/a").close()

    def test_a_persons_own_computer_opens_what_they_give(self):
        Net(self, {"inside.example/a": OK})
        webget.open("http://inside.example/a").close()

    def test_a_redirect_from_the_public_internet_stays_there(self):
        net = Net(self, {"acme.example/a": (302, "http://inside.example/b", b""), "inside.example/b": OK,
                         "inside.example/c": (302, "http://acme.example/ok", b""), "acme.example/ok": OK,
                         "acme.example/f": (302, "ftp://acme.example/x", b"")})
        with self.assertRaises(webget.Refused):
            webget.open("http://acme.example/a")
        self.assertEqual(net.asked, ["acme.example/a"])
        webget.open("http://inside.example/c").close()
        with self.assertRaises(OSError):
            webget.open("http://acme.example/f")
        for u in ("file:///etc/hosts", "ftp://acme.example/x", "acme.example"):
            with self.assertRaises(webget.Refused):
                webget.open(u)

    def test_five_redirects_and_no_more(self):
        net = Net(self, {**{f"acme.example/{i}": (302, f"http://acme.example/{i + 1}", b"") for i in range(9)}, "acme.example/9": OK})
        webget.open("http://acme.example/4").close()
        net.asked.clear()
        with self.assertRaisesRegex(OSError, "too many redirects"):
            webget.open("http://acme.example/0")
        self.assertEqual(len(net.asked), 6)

    def test_a_proxy_is_kept_here_and_never_used_hosted(self):
        net = Net(self, {"acme.example/a": (302, "http://inside.example/b", b""), "far.example/a": OK}, {"proxy.example": [PRIVATE]})
        with mock.patch.object(webget.urllib.request, "getproxies", lambda: {"http": "http://proxy.example:3128"}), \
             mock.patch.object(webget.urllib.request, "proxy_bypass", lambda h: False):
            with mock.patch.object(socket, "create_connection", side_effect=OSError("the proxy")) as via:
                for u in ("http://acme.example/a", "http://far.example/a"):   # one only the proxy can look up
                    with self.assertRaisesRegex(OSError, "the proxy"):
                        webget.open(u)
                self.assertEqual([c.args[0][0] for c in via.call_args_list], ["proxy.example"] * 2)
                with self.assertRaises(webget.Refused):
                    webget.open("http://inside.example/b", trip=webget.Trip(public=True))
                hosted(self)
                with self.assertRaises(webget.Refused):
                    webget.open("http://acme.example/a")
                self.assertEqual(via.call_count, 2)
        self.assertEqual(net.asked, ["acme.example/a"])


class WhatOpensOne(unittest.TestCase):
    PAGE = b"""<html><head><title>Acme</title><link rel=stylesheet href="http://inside.example/in.css"><link rel=stylesheet href="/a.css">
<link rel=icon href="http://inside.example/i.png"><meta property="og:image" content="http://inside.example/s.png"></head><body>
<header><a href="/"><img class="logo" src="http://inside.example/logo.png"></a></header><img src="http://inside.example/p.png"></body></html>"""

    def site(self, host):
        return {f"{host}/": (200, "text/html", self.PAGE), f"{host}/a.css": (200, "text/css", b"@import url(http://inside.example/more.css); h1 { color: #FF5A1F }"),
                "inside.example/in.css": (200, "text/css", b"h2 { color: #0E3B43 }"), "inside.example/more.css": (200, "text/css", b"h3 { color: #123456 }")}

    def read(self, url):
        with mock.patch.dict(os.environ, {"SPLICED_BROWSER": "none"}):
            return website.read(url)

    def test_a_public_page_names_nothing_private(self):
        net = Net(self, self.site("acme.example"))
        r = self.read("http://acme.example/")
        self.assertEqual(r["stylesheets"], 1)
        self.assertEqual({a.split("/")[0] for a in net.asked}, {"acme.example"})

    def test_a_page_of_ones_own_is_read_whole(self):
        net = Net(self, self.site("inside.example"))
        self.assertEqual(self.read("http://inside.example/")["stylesheets"], 3)
        self.assertIn("inside.example/logo.png", net.asked)

    def test_a_refused_page_is_not_handed_to_the_browser(self):
        Net(self, {"acme.example/": (302, "http://inside.example/", b"")})
        with mock.patch.object(website, "browser", lambda: "/a/browser"), mock.patch.object(website, "visit") as visit:
            with self.assertRaisesRegex(ValueError, "not on the public internet"):
                website.read("http://acme.example/")
        visit.assert_not_called()

    def test_hosted_no_browser_looks(self):
        with mock.patch.dict(os.environ, {"SPLICED_BROWSER": sys.executable}):
            self.assertEqual(website.browser(), sys.executable)
            hosted(self)
            self.assertIsNone(website.browser())

    def test_uploads_and_digest_open_links_this_way(self):
        net = Net(self, {"inside.example/a.png": (200, "image/png", b"\x89PNG"), "acme.example/a.png": (200, "image/png", b"\x89PNG")})
        self.assertIsNone(digest._get("http://inside.example/a.png", 9e12))
        self.assertEqual(digest._get("http://acme.example/a.png", 9e12), (b"\x89PNG", "image/png"))
        hosted(self)
        net.asked.clear()
        with mock.patch.object(uploads, "add_bytes") as add:
            with self.assertRaises(webget.Refused):
                uploads.add_url("http://inside.example/a.png")
            add.assert_not_called()
            uploads.add_url("http://acme.example/a.png")
            add.assert_called_once()
        self.assertEqual(net.asked, ["acme.example/a.png"])

    def test_stock_downloads_go_this_way(self):
        import stock
        src = open(stock.__file__, encoding="utf-8").read()
        self.assertIn('webget.open(safe_url(it["download"])', src)

    def test_hosted_a_film_link_is_looked_at_first(self):
        root = support.project(self)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SPLICED_", "CUTTING_ROOM_"))}
        r = subprocess.run([sys.executable, os.path.join(support.TOOLS, "add_reference.py"), "add", "http://127.0.0.1:9/film"],
                           env={**env, "SPLICED_PROJECT": root, "SPLICED_HOSTED": "1"}, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("127.0.0.1 is not on the public internet", r.stderr)


if __name__ == "__main__":
    unittest.main()
