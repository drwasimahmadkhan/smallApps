"""Network Speed Test core: measure download and upload speed against addresses the user types.

There is no built-in or hidden test server: the app talks only to the http:// or https:// addresses typed in.
  Download: GET the address and count the bytes of the body as they arrive, until the file ends, the
            size limit or the time limit. Speed = bytes x 8 / seconds (from the first byte to the last) /
            1,000,000 = megabits per second (Mbps, the unit internet plans are sold in). 1 MB/s = 8 Mbps.
  Upload:   POST that many random bytes to the address and time it from the first byte sent until the
            server answers.
  Response time: from sending the request until the server's first answer arrives (includes connecting).
One connection is used, so a fast line on a far-away server can show less than the plan's speed; servers
close by, and a wired connection, give the fairest result. If Windows is set to use a proxy, the test goes
through it (except for this PC's own addresses, 127.x.x.x / localhost).
"""
from __future__ import annotations

import http.client
import ipaddress
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from smallapps_win.spec import fail, number

CHUNK = 64 * 1024
MAX_URL = 2000
MAX_SECONDS, MAX_DOWNLOAD_MB, MAX_UPLOAD_MB, MAX_PLAN = 120, 2000, 200, 100_000
MB = 1_000_000  # network sizes use decimal megabytes


@dataclass
class Measure:
    what: str
    bytes: int
    seconds: float
    first_answer_ms: float
    stopped: str = ""

    @property
    def mbps(self) -> float | None:
        return mbps(self.bytes, self.seconds)


def mbps(n_bytes: int, seconds: float) -> float | None:
    """Megabits per second; None when nothing could be timed. 12,500,000 bytes in 2 s = 50.0 Mbps."""
    if seconds <= 0 or n_bytes <= 0:
        return None
    return n_bytes * 8 / seconds / 1_000_000


def check_url(value: str, label: str, required: bool = False) -> str:
    u = str(value or "").strip()
    if not u:
        if required:
            fail(f"Type the {label}.")
        return ""
    if len(u) > MAX_URL:
        fail(f"The {label} is too long.")
    if any(c.isspace() for c in u):
        fail(f"The {label} has a space in it. Copy the address again.")
    p = urllib.parse.urlsplit(u)
    if p.scheme.lower() not in ("http", "https"):
        fail(f"The {label} must start with http:// or https:// (other kinds of address are not used).")
    if not p.hostname:
        fail(f"The {label} has no server name, like http://192.168.1.10:8000/test.bin.")
    if p.username or p.password:
        fail(f"Leave the user name and password out of the {label}.")
    try:
        p.port
    except ValueError:
        fail(f"The port in the {label} is not a number from 1 to 65535.")
    return u


def is_local(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _OnlyHttp(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to http:// and https:// addresses (urllib would also follow ftp://)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme.lower() not in ("http", "https"):
            raise urllib.error.HTTPError(newurl, code, "redirect to a non-web address refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def opener_for(url: str):
    handlers = [_OnlyHttp()]
    if is_local(url):
        handlers.append(urllib.request.ProxyHandler({}))  # this PC's own server: never through a proxy
    return urllib.request.build_opener(*handlers)


def _friendly(e: Exception, url: str) -> str:
    host = urllib.parse.urlsplit(url).netloc
    if isinstance(e, urllib.error.HTTPError):
        return f"The server at {host} answered {e.code} {e.reason}. Check the address."
    if isinstance(e, http.client.HTTPException) and not isinstance(e, OSError):
        return f"{host} did not answer like a web server. Check the address and the port."
    reason = getattr(e, "reason", e)
    if isinstance(reason, (socket.timeout, TimeoutError)) or isinstance(e, (socket.timeout, TimeoutError)):
        return f"{host} did not answer in time. Check the address and your connection."
    if isinstance(reason, socket.gaierror):
        return f"{host} could not be found. Check the address, or whether you are online."
    if isinstance(reason, ConnectionRefusedError):
        return f"{host} refused the connection (nothing is listening there)."
    return f"Could not reach {host} ({reason})."


def download(url: str, max_bytes: int, max_seconds: float, timeout: float = 15, clock=time.perf_counter) -> Measure:
    req = urllib.request.Request(url, headers={"User-Agent": "smallApps-NetworkSpeedTest/1",
                                               "Cache-Control": "no-cache", "Accept-Encoding": "identity"})
    t0 = clock()
    try:
        resp = opener_for(url).open(req, timeout=timeout)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        fail("Download: " + _friendly(e, url))
    got, stopped = 0, ""
    with resp:
        t1 = clock()
        first = None
        try:
            while True:
                part = resp.read(min(CHUNK, max_bytes - got))
                now = clock()
                if not part:
                    if resp.length:            # the server promised more bytes than it sent
                        stopped = "the connection broke off"
                    break
                if first is None:
                    first = now
                got += len(part)
                if got >= max_bytes:
                    stopped = "size limit reached"
                    break
                if now - t1 >= max_seconds:
                    stopped = "time limit reached"
                    break
        except (http.client.HTTPException, OSError, ValueError) as e:
            if got == 0:
                fail("Download: " + _friendly(e, url))
            stopped = "the connection broke off"
        t2 = clock()
    return Measure("Download", got, max(0.0, t2 - t1), (t1 - t0) * 1000, stopped)


def upload(url: str, size: int, timeout: float = 15, clock=time.perf_counter) -> Measure:
    block = os.urandom(CHUNK)  # random, so nothing on the way can compress it

    def body():
        left = size
        while left:
            n = min(CHUNK, left)
            yield block[:n]
            left -= n

    req = urllib.request.Request(url, data=body(), method="POST",
                                 headers={"Content-Type": "application/octet-stream", "Content-Length": str(size),
                                          "User-Agent": "smallApps-NetworkSpeedTest/1"})
    t0 = clock()
    try:
        with opener_for(url).open(req, timeout=timeout) as resp:
            t1 = clock()
            resp.read(64 * 1024)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        fail("Upload: " + _friendly(e, url) + " (the server must accept uploads, e.g. an HTTP POST endpoint).")
    return Measure("Upload", size, max(0.0, t1 - t0), (t1 - t0) * 1000)


def read_settings(v: dict) -> dict:
    down = check_url(v.get("download_url"), "download address")
    up = check_url(v.get("upload_url"), "upload address")
    if not down and not up:
        fail("Type a download address (a large file on a server you choose), an upload address, or both.")
    s = str(v.get("plan", "")).strip()
    return dict(
        down=down, up=up,
        seconds=number(v.get("seconds", "15"), "Time limit (seconds)", minimum=1, maximum=MAX_SECONDS),
        max_mb=number(v.get("max_mb", "100"), "Largest download (MB)", minimum=1, maximum=MAX_DOWNLOAD_MB),
        up_mb=number(v.get("upload_mb", "10"), "Upload size (MB)", minimum=0.1, maximum=MAX_UPLOAD_MB),
        plan=number(s, "Your plan's speed (Mbps)", positive=True, maximum=MAX_PLAN) if s else None,
    )


def fmt_speed(m: float | None) -> str:
    if m is None:
        return "not measured"
    return f"{m:,.2f} Mbps ({m / 8:,.2f} MB/s)"


def time_for_gb(m: float | None) -> str:
    """How long 1 GB (1,000 MB) takes at this speed: 8,000 megabits / Mbps seconds."""
    if not m:
        return "—"
    s = 8000 / m
    if s < 60:
        return f"{s:.0f} seconds"
    if s < 3600:
        return f"{s / 60:.1f} minutes"
    return f"{s / 3600:.1f} hours"


def of_plan(m: float | None, plan: float | None) -> str:
    if m is None or not plan:
        return ""
    return f"{m / plan * 100:.0f}% of your {plan:g} Mbps plan"
