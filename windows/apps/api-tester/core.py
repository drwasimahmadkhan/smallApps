"""API Tester core: send one HTTP request and describe the response.

Uses http.client directly (no system proxy), so what you type is exactly what is sent. Redirects are followed
like a browser does (301/302/303 turn into GET without a body, 307/308 keep the method and body), at most
MAX_REDIRECTS times, and the Authorization and Cookie headers are dropped when a redirect leads to another host.
"""
from __future__ import annotations

import codecs
import http.client
import json
import re
import socket
import ssl
import time
import zlib
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from smallapps_win.spec import fail, number

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
MAX_REDIRECTS = 5
MAX_HEADERS = 100
MAX_BODY = 10 * 1024 * 1024        # request body
MAX_RESPONSE = 5 * 1024 * 1024     # bytes of response body kept
MAX_SHOW = 200_000                 # characters of body shown
_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
SENSITIVE = ("authorization", "cookie", "proxy-authorization")


@dataclass
class Response:
    status: int
    reason: str
    version: str
    headers: list[tuple[str, str]]
    body: bytes
    elapsed_ms: float
    url: str
    redirects: list[str] = field(default_factory=list)
    truncated: bool = False

    def header(self, name: str) -> str:
        for k, v in self.headers:
            if k.lower() == name.lower():
                return v
        return ""


def parse_url(url: str) -> tuple[str, str, int, str]:
    """(scheme, host, port, path?query). A URL without a scheme gets http://, so 'localhost:8000/api' works."""
    u = (url or "").strip()
    if not u:
        fail("Type the URL to send the request to, for example http://127.0.0.1:8000/api/items")
    if any(c.isspace() for c in u):
        fail("The URL has a space in it. Encode spaces as %20.")
    if "://" not in u:
        u = "http://" + u
    parts = urlsplit(u)
    if parts.scheme.lower() not in ("http", "https"):
        fail(f"Only http:// and https:// URLs can be sent (not {parts.scheme}://).")
    try:
        host, port = parts.hostname, parts.port
    except ValueError:
        fail("The port in the URL must be a number from 1 to 65535.")
    if not host:
        fail("The URL has no host name, for example example.com or 127.0.0.1.")
    if port is not None and not 1 <= port <= 65535:
        fail("The port in the URL must be a number from 1 to 65535.")
    if parts.username or parts.password:
        fail("Put the user name and password in an Authorization header, not in the URL.")
    scheme = parts.scheme.lower()
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    return scheme, host, port or (443 if scheme == "https" else 80), path


def parse_headers(text: str) -> list[tuple[str, str]]:
    """'Name: value' per line; empty lines and lines starting with # are skipped."""
    out = []
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.partition(":")
        name, value = name.strip(), value.strip()
        if not sep or not name:
            fail(f"Header line {n} needs the form Name: value (got {line[:40]!r}).")
        if not _TOKEN.fullmatch(name):
            fail(f"Header line {n}: {name[:40]!r} is not a valid header name (letters, digits and - only).")
        if any(ord(c) < 32 and c != "\t" for c in value):
            fail(f"Header line {n} has a control character in its value.")
        try:
            value.encode("latin-1")
        except UnicodeEncodeError:
            fail(f"Header line {n}: header values must be plain ASCII/Latin-1 text (encode other text first).")
        out.append((name, value))
    if len(out) > MAX_HEADERS:
        fail(f"At most {MAX_HEADERS} headers.")
    return out


def build_body(method: str, body: str, headers: list[tuple[str, str]]) -> tuple[bytes | None, list[tuple[str, str]]]:
    """Body bytes (UTF-8) and headers with a Content-Type added when none was given:
    application/json when the body is valid JSON, else text/plain."""
    if method not in METHODS:
        fail("Choose a method: " + ", ".join(METHODS) + ".")
    if not body:
        return None, headers
    if method in ("GET", "HEAD"):
        fail(f"A {method} request should not have a body. Clear the body or choose POST, PUT or PATCH.")
    data = body.encode("utf-8")
    if len(data) > MAX_BODY:
        fail(f"The body is too large (at most {MAX_BODY // 1024 // 1024} MB).")
    if not any(k.lower() == "content-type" for k, _ in headers):
        try:
            json.loads(body)
            ctype = "application/json"
        except ValueError:
            ctype = "text/plain; charset=utf-8"
        headers = headers + [("Content-Type", ctype)]
    return data, headers


def _one(method, scheme, host, port, path, headers, data, timeout, verify, max_bytes):
    if scheme == "https":
        ctx = ssl.create_default_context()
        if not verify:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection(host, port, timeout=timeout, context=ctx)
    else:
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.putrequest(method, path, skip_host=any(k.lower() == "host" for k, _ in headers),  # one Host only
                        skip_accept_encoding=any(k.lower() == "accept-encoding" for k, _ in headers))
        for k, v in headers:
            conn.putheader(k, v)
        if data is not None and not any(k.lower() == "content-length" for k, _ in headers):
            conn.putheader("Content-Length", str(len(data)))
        conn.endheaders(data)
        r = conn.getresponse()
        body = b"" if method == "HEAD" else r.read(max_bytes + 1)
        version = {10: "HTTP/1.0", 11: "HTTP/1.1"}.get(r.version, "HTTP")
        return r.status, r.reason, version, list(r.getheaders()), body
    finally:
        conn.close()


def send(method: str, url: str, headers: list[tuple[str, str]], data: bytes | None, timeout: float = 30,
         follow: bool = True, verify: bool = True, max_bytes: int = MAX_RESPONSE) -> Response:
    scheme, host, port, path = parse_url(url)
    redirects: list[str] = []
    u = (url or "").strip()
    current = u if "://" in u else "http://" + u
    start = time.perf_counter()
    while True:
        try:
            status, reason, version, rheaders, body = _one(method, scheme, host, port, path, headers, data,
                                                          timeout, verify, max_bytes)
        except ssl.SSLCertVerificationError as e:
            fail(f"The HTTPS certificate of {host} is not trusted ({e.verify_message or e.reason}). Untick "
                 "'Check HTTPS certificate' only for your own test server.")
        except ssl.SSLError as e:
            fail(f"The secure (HTTPS) connection to {host} failed ({e.reason or e}). Is it really an https:// address?")
        except socket.gaierror:
            fail(f"Could not find the host {host}. Check the spelling and your internet connection.")
        except ConnectionRefusedError:
            fail(f"Could not connect to {host}:{port}: nothing is listening there (is the server running?).")
        except (socket.timeout, TimeoutError):
            fail(f"No response from {host}:{port} within {timeout:g} seconds.")
        except (http.client.HTTPException, ConnectionError) as e:
            fail(f"The server at {host}:{port} closed the connection or sent a broken reply ({e.__class__.__name__}).")
        except OSError as e:
            fail(f"Could not reach {host}:{port} ({e.strerror or e}).")
        location = next((v for k, v in rheaders if k.lower() == "location"), "")
        if not (follow and status in (301, 302, 303, 307, 308) and location):
            break
        if len(redirects) >= MAX_REDIRECTS:
            fail(f"More than {MAX_REDIRECTS} redirects (last to {location}). The server may be redirecting in a loop.")
        nxt = urljoin(current, location)
        redirects.append(f"{status} -> {nxt}")
        new_scheme, new_host, new_port, new_path = parse_url(nxt)
        if (new_host.lower(), new_port) != (host.lower(), port):
            headers = [(k, v) for k, v in headers if k.lower() not in SENSITIVE]
        if status == 303 or (status in (301, 302) and method not in ("GET", "HEAD")):
            method = "GET" if method != "HEAD" else "HEAD"
            data = None
            headers = [(k, v) for k, v in headers if k.lower() not in ("content-type", "content-length")]
        scheme, host, port, path, current = new_scheme, new_host, new_port, new_path, nxt
    elapsed = (time.perf_counter() - start) * 1000
    truncated = len(body) > max_bytes
    resp = Response(status, reason, version, rheaders, body[:max_bytes], elapsed, current, redirects, truncated)
    resp.body, cut = decode_transfer(resp, max_bytes)
    resp.truncated = resp.truncated or cut
    return resp


def _inflate(data: bytes, wbits: int, limit: int) -> tuple[bytes, bool]:
    """Decompress at most `limit` bytes (a few MB of gzip can unpack to gigabytes: never unpack it all)."""
    d = zlib.decompressobj(wbits)
    out = d.decompress(data, limit + 1)
    return out[:limit], len(out) > limit


def decode_transfer(resp: Response, limit: int = MAX_RESPONSE) -> tuple[bytes, bool]:
    """Undo gzip/deflate Content-Encoding (the request asks for none, but some servers send it anyway).
    Returns (body, cut) where cut says the unpacked body was longer than `limit` and was cut there."""
    enc = resp.header("Content-Encoding").lower().strip()
    if not resp.body or resp.truncated or enc not in ("gzip", "x-gzip", "deflate"):
        return resp.body, False
    try:
        if enc in ("gzip", "x-gzip"):
            return _inflate(resp.body, 16 + zlib.MAX_WBITS, limit)
        try:
            return _inflate(resp.body, zlib.MAX_WBITS, limit)
        except zlib.error:
            return _inflate(resp.body, -zlib.MAX_WBITS, limit)
    except zlib.error:
        return resp.body, False


def charset(content_type: str) -> str:
    m = re.search(r"charset\s*=\s*\"?([\w.:-]+)", content_type or "", re.I)
    if m:
        try:
            return codecs.lookup(m.group(1)).name
        except LookupError:
            pass
    return "utf-8"


def body_text(resp: Response, pretty: bool = True) -> tuple[str, str]:
    """(text to show, what kind it is). JSON is indented when `pretty`; binary is shown as a short hex dump."""
    b = resp.body
    if not b:
        return "", "empty"
    ctype = resp.header("Content-Type").lower()
    wide = charset(ctype).startswith(("utf-16", "utf-32"))  # these have zero bytes in ordinary text
    if (b"\x00" in b[:4096] and not wide) or ctype.startswith(("image/", "audio/", "video/", "application/octet-stream",
                                                  "application/pdf", "application/zip")):
        head = " ".join(f"{x:02x}" for x in b[:64])
        return f"(binary data, {len(b):,} bytes; first bytes: {head})", "binary"
    text = b.decode(charset(ctype), errors="replace")
    if pretty and not resp.truncated:
        try:
            return json.dumps(json.loads(text), indent=2, ensure_ascii=False), "JSON"
        except ValueError:
            pass
    kind = "JSON (not valid)" if "json" in ctype else "text"
    if len(text) > MAX_SHOW:
        return text[:MAX_SHOW] + f"\n... ({len(text) - MAX_SHOW:,} more characters not shown)", kind
    return text, kind


def check_timeout(value) -> float:
    return number(value, "Timeout (seconds)", minimum=1, maximum=300)
