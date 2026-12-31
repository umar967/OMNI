"""Hosted Chromium has no network. Fulfill read-only requests from pinned public origins."""
import http.client
import ipaddress
import os
from pathlib import Path
import re
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

slot = threading.BoundedSemaphore(1)
INVALID = 'Use a direct public HTTP or HTTPS address on its default port. For localhost, use OMNI on your own computer.'


def enabled():
    return os.getenv('OMNI_CONTAINER_PILOT') == '1' and os.getenv('OMNI_PUBLIC_BROWSER') == '1'


def launch():
    return dict(headless=True, chromium_sandbox=True,
                executable_path=str(Path(__file__).with_name('isolated-chrome')),
                env={'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C.UTF-8'})


def origin(url):
    u = urlsplit(url)
    host = u.hostname or ''
    if (len(url) > 8192 or not url.isascii() or '\\' in url or any(ord(c) <= 32 or ord(c) == 127 for c in url)
            or u.scheme not in ('https', 'http') or u.username is not None or u.password is not None
            or not re.fullmatch(r'[a-z0-9.-]+', host) or '.' not in host or host.endswith('.')
            or host.endswith(('.local', '.internal', '.localhost', '.home.arpa'))
            or u.port not in (None, 443 if u.scheme == 'https' else 80)):
        raise ValueError(INVALID)
    return u.scheme, host, u.port or (443 if u.scheme == 'https' else 80)


def resolve(host, port):
    try:
        results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise ValueError('Website DNS lookup failed. Check the hostname.') from None
    candidates = []
    for _, _, _, _, addr in results:
        ip = ipaddress.ip_address(addr[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                or ip.is_link_local or str(ip) == os.getenv('OMNI_HOST_IPV4')
                or (ip.version == 4 and (ip in ipaddress.ip_network('192.0.0.0/24')
                    or ip in ipaddress.ip_network('192.88.99.0/24')))):
            raise ValueError(INVALID)
        if ip.version == 4:
            candidates.append(str(ip))
    if not candidates:
        raise ValueError(INVALID)
    return candidates[0]


ASSETS = {'stylesheet': ('text/css',), 'image': ('image/',),
          'font': ('font/', 'application/font-woff', 'application/vnd.ms-fontobject')}


class Reader:
    def __init__(self, url, seconds=600):
        self.site = origin(url)
        self.pins = {self.site: resolve(*self.site[1:])}
        self.remaining = 48 * 1024 * 1024
        self.requests = 360
        self.deadline = time.monotonic() + seconds
        self.lock = threading.Lock()

    def request(self, req):
        if origin(req.url) == self.site:
            return self.fetch(req.url, req.method)
        if req.is_navigation_request() or req.resource_type not in ASSETS:
            raise ValueError(INVALID)
        return self.fetch(req.url, req.method, req.resource_type)

    def fetch(self, url, method, asset=None):
        with self.lock:
            return self._fetch(url, method, asset)

    def _fetch(self, url, method, asset):
        site = origin(url)
        external = site != self.site
        if method not in ('GET', 'HEAD') or self.requests <= 0 or (
                external and (asset not in ASSETS or site[0] != 'https')):
            raise ValueError('Outside the authorized visit.')
        self.requests -= 1
        scheme, host, port = site
        if site not in self.pins:
            if len(self.pins) >= 13 or time.monotonic() >= self.deadline:
                raise ValueError(INVALID)
            self.pins[site] = resolve(host, port)
        path = urlsplit(url)
        target = (path.path or '/') + ('?' + path.query if path.query else '')
        if target.startswith('//'):
            raise ValueError(INVALID)
        end = min(self.deadline, time.monotonic() + 10)
        limit = min(self.remaining, 6 * 1024 * 1024)
        if limit <= 0 or end <= time.monotonic():
            raise ValueError('Page resource limit reached.')
        # Only the numeric address goes to connect. TLS and Host use the original DNS name.
        conn = http.client.HTTPConnection(host, port)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        timer = None
        try:
            sock.settimeout(6)
            sock.connect((self.pins[site], port))
            conn.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host) if scheme == 'https' else sock
            timer = threading.Timer(max(0, end-time.monotonic()), self._interrupt, (conn.sock,))
            timer.start()
            conn.request(method, target, headers={'User-Agent':'OMNI/1.0', 'Connection':'close'})
            response = conn.getresponse()
            with response:
                if response.status < 200 or 300 <= response.status < 400 or response.getheader('Content-Encoding','identity') != 'identity':
                    raise ValueError('Use a direct page URL without redirects.')
                if external:
                    mime = response.getheader('Content-Type', '').split(';')[0].strip().lower()
                    if not any(mime.startswith(t) if t.endswith('/') else mime == t for t in ASSETS[asset]):
                        raise ValueError(INVALID)
                body = response.read(limit+1)
                self.remaining -= len(body)
                if len(body) > limit or time.monotonic() > end:
                    raise ValueError('Page resource limit reached.')
                headers = {k:v for k,v in response.getheaders() if k.lower() in
                           ('content-type','access-control-allow-origin','content-security-policy','x-content-type-options','x-frame-options')}
                return dict(status=response.status, headers=headers, body=body)
        finally:
            if timer:
                timer.cancel()
            conn.close()
            sock.close()

    @staticmethod
    def _interrupt(sock):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
