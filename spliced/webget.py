"""One request to a web address somebody gave: how Spliced opens a link (uploads.py, website.py, digest.py, stock.py).

A host name is looked up once and the connection goes to an address from that look-up. Each redirect is a new request
under the same rules, and there are at most five. What may be opened:

  on a hosted workspace, or with public=True   the public internet only
  on a person's own computer                   any address they give, their own dev server too; but once a request has
                                               been on the public internet, nothing there leads it to a private address

A computer that goes online through a proxy keeps doing so (hosted: never). The proxy then does the look-up that
counts, so a name is checked here only as far as this computer knows it. Standard library only.
"""
import http.client, ipaddress, os, socket, sys, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hosted

REDIRECTS = 5
NAT64 = ipaddress.ip_network("64:ff9b::/96")


class Refused(OSError):
    """An address Spliced doesn't open, in a sentence."""


def public(address):
    """Whether an IP address (its text) is on the public internet: not this machine, a local or shared network, a
    link-local address or anything reserved. An IPv6 address that stands for an IPv4 one is judged as that one."""
    ip = ipaddress.ip_address(address.split("%")[0])
    if ip.version == 6:
        inner = ip.ipv4_mapped or ip.sixtofour or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in NAT64 else None)
        if inner:
            return public(str(inner))
        if ip.is_site_local:
            return False
    return ip.is_global and not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified)


class Trip:
    """Where a request has been. public: only the public internet from here on. What a page names is asked for with a
    new Trip(page's trip.public)."""
    def __init__(self, public=False):
        self.public = bool(public) or hosted.on()

    def look(self, host, port=None):
        """The host's addresses, as socket.getaddrinfo gives them, when every one may be opened. Refused otherwise."""
        try:
            found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except UnicodeError:
            raise OSError(f"{host} is not a host name") from None
        fine = [public(x[4][0]) for x in found]
        if self.public and not (fine and all(fine)):
            raise Refused(f"{host} is not on the public internet, so Spliced doesn't open it from here")
        self.public = self.public or any(fine)
        return found

    def dial(self, host, port, timeout):
        """A socket to the host, at an address that was checked."""
        error = None
        for family, kind, proto, _, where in self.look(host, port):
            s = None
            try:
                s = socket.socket(family, kind, proto)
                if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                    s.settimeout(timeout)
                s.connect(where)
                return s
            except OSError as e:
                error = e
                if s:
                    s.close()
        raise error or OSError(f"{host} has no address")


def _through(trip, secure):
    """The connection class for this trip."""
    class Connection(http.client.HTTPSConnection if secure else http.client.HTTPConnection):
        def connect(self):
            self.sock = trip.dial(self.host, self.port, self.timeout)
            if secure:   # the certificate is still checked against the name
                try:
                    self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)
                except BaseException:
                    self.sock.close()
                    raise
    return Connection


def _proxied(trip, req):
    """Whether a proxy was put in front of this request. What this computer knows of the host is checked then."""
    asked = urllib.parse.urlsplit(req.full_url)
    if req.host == asked.netloc:
        return False
    try:
        trip.look(asked.hostname)
    except socket.gaierror:   # only the proxy can look it up
        trip.public = True
    return True


class _Http(urllib.request.HTTPHandler):
    def __init__(self, trip):
        super().__init__()
        self.trip = trip

    def http_open(self, req):
        return super().http_open(req) if _proxied(self.trip, req) else self.do_open(_through(self.trip, False), req)


class _Https(urllib.request.HTTPSHandler):
    def __init__(self, trip):
        super().__init__()
        self.trip = trip

    def https_open(self, req):
        return super().https_open(req) if _proxied(self.trip, req) else self.do_open(_through(self.trip, True), req, context=self._context)


class _Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = max_repeats = REDIRECTS
    inf_msg = "too many redirects: "


def open(url, headers=None, timeout=20, trip=None):   # noqa: A001  (webget.open, as urllib.request.urlopen)
    """The reply to one GET, as urllib.request.urlopen gives it, and its errors; Refused for an address that isn't
    opened. trip says where the request may go and remembers where it has been."""
    trip = trip or Trip()
    if urllib.parse.urlsplit(url).scheme.lower() not in ("http", "https"):
        raise Refused("that isn't a web link (it should start with http:// or https://)")
    opener = urllib.request.OpenerDirector()   # only the web: no file: or ftp:, whatever a redirect says
    for h in (urllib.request.ProxyHandler({} if hosted.on() else None), _Http(trip), _Https(trip), _Redirects(),
              urllib.request.HTTPDefaultErrorHandler(), urllib.request.HTTPErrorProcessor(), urllib.request.UnknownHandler()):
        opener.add_handler(h)
    try:
        return opener.open(urllib.request.Request(url, headers=headers or {}), timeout=timeout)
    except urllib.error.URLError as e:
        if isinstance(e.reason, Refused):
            raise e.reason from None
        raise


def check(url):
    """A first look at an address another program will open by itself (yt-dlp): Refused when it isn't public. That
    program looks the name up again and follows redirects its own way, so this says no early and holds nothing."""
    host = urllib.parse.urlsplit(url).hostname
    if not host:
        raise Refused("that link has no host name")
    Trip(public=True).look(host)
