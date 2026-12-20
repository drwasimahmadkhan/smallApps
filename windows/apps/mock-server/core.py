"""Mock Server core: answer HTTP requests with fixed JSON, one reply per "METHOD /path [status]".

Routes are a JSON object, for example
  {"GET /api/users": [{"id": 1, "name": "Ayesha"}],
   "POST /api/users 201": {"id": 2},
   "GET /api/users/{id}": {"id": "{id}", "name": "User {id}"},
   "DELETE /api/users/{id} 204": null}
{name} in a path matches one part of the address, and "{name}" in any text of the reply is replaced by it.
Exact paths win over paths with {name}; the query string (?page=2) is ignored. A path that exists with another
method gets 405, anything else gets 404 with the list of routes. Only this computer can connect unless the
network option is chosen.
"""
from __future__ import annotations

import collections
import errno
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from smallapps_win.spec import fail, number

ACTIONS = ["Start", "Stop", "Show status and recent requests", "Check routes only"]
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
MAX_ROUTES, MAX_TEXT, MAX_REQUEST_BODY, LOG_SIZE = 500, 5 * 1024 * 1024, 1024 * 1024, 200
REQUEST_TIMEOUT = 10  # seconds a client may stay silent while sending a request before it is cut off
NO_BODY = (204, 304)
_KEY = re.compile(r"\s*([A-Za-z]+)\s+(\S+)(?:\s+(\d{3}))?\s*")
_PARAM = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_WIN_IN_USE, _WIN_DENIED = 10048, 10013
EXAMPLE = """{
  "GET /api/products": [
    {"id": 1, "name": "Basmati rice 5 kg", "price": 1850},
    {"id": 2, "name": "Cooking oil 1 L", "price": 560}
  ],
  "GET /api/products/{id}": {"id": "{id}", "name": "Product {id}", "price": 999},
  "POST /api/orders 201": {"orderId": "A-1001", "status": "received"},
  "DELETE /api/orders/{id} 204": null
}"""


@dataclass
class Route:
    method: str
    path: str
    status: int
    body: object
    pattern: re.Pattern
    params: list[str]

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"


def _norm(path: str) -> str:
    return "/" + path.strip("/") if path.strip("/") else "/"


def _no_duplicates(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            fail(f'The route "{k}" is written twice; keep one.')
        seen[k] = v
    return seen


def parse_routes(text: str) -> list[Route]:
    t = (text or "").strip()
    if not t:
        fail("Type the routes as JSON, for example {\"GET /api/items\": [{\"id\": 1}]}.")
    if len(t) > MAX_TEXT:
        fail("The routes are too large (at most 5 MB).")
    try:
        data = json.loads(t, object_pairs_hook=_no_duplicates)
    except json.JSONDecodeError as e:
        fail(f"The routes are not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}.")
    if not isinstance(data, dict) or not data:
        fail('The routes must be a JSON object of "METHOD /path": reply pairs.')
    if len(data) > MAX_ROUTES:
        fail(f"At most {MAX_ROUTES} routes.")
    routes, seen = [], set()
    for key, body in data.items():
        m = _KEY.fullmatch(key)
        if not m:
            fail(f'"{key}" should look like "GET /api/items" or "POST /api/items 201".')
        method, path, status = m.group(1).upper(), m.group(2), int(m.group(3) or 200)
        if method not in METHODS:
            fail(f'"{key}": the method must be one of {", ".join(METHODS)}.')
        if not path.startswith("/"):
            fail(f'"{key}": the path must start with /.')
        if "?" in path or "#" in path:
            fail(f'"{key}": leave the ?query out of the path; it is ignored when matching.')
        if not 100 <= status <= 599:
            fail(f'"{key}": the status must be from 100 to 599.')
        if status in NO_BODY and body is not None:
            fail(f'"{key}": a {status} reply has no body, so its value must be null.')
        path = _norm(path)
        if (method, path) in seen:
            fail(f'The route "{method} {path}" is written twice; keep one.')
        seen.add((method, path))
        params = _PARAM.findall(path)
        if len(params) != len(set(params)):
            fail(f'"{key}": each {{name}} may appear once in a path.')
        regex = "".join(f"(?P<{p.group(1)}>[^/]+)" if p.group(1) else re.escape(p.group(0))
                        for p in re.finditer(r"\{([A-Za-z_][A-Za-z0-9_]*)\}|[^{]+|\{", path))
        routes.append(Route(method, path, status, body, re.compile(regex), params))
    return routes


def fill(body, values: dict):
    """Replace {name} inside every text of the reply."""
    if isinstance(body, str):
        return _PARAM.sub(lambda m: values.get(m.group(1), m.group(0)), body)
    if isinstance(body, list):
        return [fill(x, values) for x in body]
    if isinstance(body, dict):
        return {k: fill(x, values) for k, x in body.items()}
    return body


def match(routes: list[Route], method: str, raw_path: str):
    """(route, captured values, allowed methods). route is None when nothing fits."""
    path = _norm(unquote(urlsplit(raw_path).path))
    look = "GET" if method == "HEAD" else method
    allowed: list[str] = []
    for exact in (True, False):
        for r in routes:
            if bool(r.params) == exact:
                continue
            m = r.pattern.fullmatch(path)
            if not m:
                continue
            if r.method == look or r.method == method:
                return r, m.groupdict(), []
            allowed.append(r.method)
    return None, {}, sorted(set(allowed))


class Handler(BaseHTTPRequestHandler):
    server_version = "smallAppsMockServer/1.0"
    protocol_version = "HTTP/1.1"
    # Socket timeout for each connection: a client that stops sending halfway (or keeps an idle keep-alive
    # connection open) is dropped after this many seconds instead of holding a server thread forever.
    timeout = REQUEST_TIMEOUT

    def __init__(self, *a, routes, delay, cors, log, **kw):
        self.routes, self.delay, self.cors, self.log = routes, delay, cors, log
        super().__init__(*a, **kw)

    def _send(self, status: int, body, extra=()):
        data = b"" if status in NO_BODY or body is None else \
            (json.dumps(body, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        self.send_response(status)
        if data:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if self.cors:
            self.send_header("Access-Control-Allow-Origin", "*")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD" and data:
            self.wfile.write(data)

    def _answer(self, status: int, route: str, body, extra=()):
        """Log first, then reply, so the log already holds a request once its caller has the answer."""
        self._log(status, route)
        self._send(status, body, extra)

    def _read_chunked(self) -> bool:
        """Read a chunked request body (up to MAX_REQUEST_BODY); False if it is too large or broken."""
        total = 0
        while True:
            line = self.rfile.readline(1024)
            try:
                size = int(line.split(b";", 1)[0].strip() or b"x", 16)
            except ValueError:
                return False
            if size == 0:
                while self.rfile.readline(1024) not in (b"\r\n", b"\n", b""):
                    pass  # trailer lines
                return True
            total += size
            if total > MAX_REQUEST_BODY:
                return False
            self.rfile.read(size)
            self.rfile.readline(1024)  # the CRLF after each chunk

    def _handle(self):
        n = self.headers.get("Content-Length") or "0"
        size = int(n) if n.isdigit() else 0
        if size > MAX_REQUEST_BODY:
            self.close_connection = True
            return self._answer(413, "-", {"error": "Request body larger than 1 MB"})
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            if not self._read_chunked():
                self.close_connection = True
                return self._answer(413, "-", {"error": "Request body larger than 1 MB or badly chunked"})
        elif size:
            self.rfile.read(size)
        if self.delay:
            time.sleep(self.delay / 1000)
        if self.command == "OPTIONS" and self.cors:
            route, _, allowed = match(self.routes, "OPTIONS", self.path)
            if route is None:
                return self._answer(204, "CORS preflight", None, [
                    ("Access-Control-Allow-Methods", ", ".join(METHODS)),
                    ("Access-Control-Allow-Headers", self.headers.get("Access-Control-Request-Headers") or "*"),
                    ("Access-Control-Max-Age", "600")])
        route, values, allowed = match(self.routes, self.command, self.path)
        if route:
            return self._answer(route.status, route.key, fill(route.body, values))
        if allowed:
            return self._answer(405, "-", {"error": f"{self.command} is not mocked for this path",
                                           "allowed": allowed}, [("Allow", ", ".join(allowed))])
        path = _norm(unquote(urlsplit(self.path).path))
        self._answer(404, "-", {"error": f"No mock for {self.command} {path}",
                                "routes": [r.key for r in self.routes]})

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _handle

    def _log(self, status, route):
        self.log.append([time.strftime("%H:%M:%S"), self.command, unquote(self.path)[:300], str(status), route])

    def log_message(self, format, *args):  # windowed apps have no console
        pass


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows SO_REUSEADDR would let two servers share a port
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


_lock = threading.Lock()
_running: dict = {}


def check_options(port, delay) -> tuple[int, int]:
    p = int(number(port, "Port", minimum=0, maximum=65535, integer=True))
    d = int(number(delay, "Delay (ms)", minimum=0, maximum=30000, integer=True))
    return p, d


def load_text(text: str, file: str) -> str:
    f = (file or "").strip().strip('"')
    if not f:
        return text
    p = Path(f)
    if not p.is_file():
        fail(f"File not found: {p}")
    if p.stat().st_size > MAX_TEXT:
        fail("The routes file is too large (at most 5 MB).")
    try:
        return p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        fail(f"{p.name} is not UTF-8 text. Save it as UTF-8 and try again.")


def start(routes: list[Route], port: int, delay: int = 0, cors: bool = True, lan: bool = False) -> dict:
    with _lock:
        if _running:
            fail(f"Already running at {_running['info']['url']}. Stop it first (or Stop and Start to load new routes).")
        log = collections.deque(maxlen=LOG_SIZE)
        handler = partial(Handler, routes=routes, delay=delay, cors=cors, log=log)
        try:
            srv = Server(("0.0.0.0" if lan else "127.0.0.1", port), handler)
        except OSError as e:
            code = getattr(e, "winerror", None) or e.errno
            if code in (errno.EADDRINUSE, _WIN_IN_USE):
                fail(f"Port {port} is already used by another program. Choose another port.")
            if code in (errno.EACCES, _WIN_DENIED):
                fail(f"Windows does not allow this app to use port {port}. Choose a port from 1024 to 65535.")
            fail(f"Could not start on port {port} ({e.strerror or e}).")
        real = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True, name="mock-server").start()
        info = {"url": f"http://127.0.0.1:{real}", "port": real, "routes": len(routes), "lan": lan,
                "started": time.strftime("%H:%M:%S")}
        _running.update(server=srv, log=log, info=info, routes=routes)
        return dict(info)


def stop() -> dict | None:
    with _lock:
        if not _running:
            return None
        srv, info, log = _running["server"], _running["info"], _running["log"]
        _running.clear()
    srv.shutdown()
    srv.server_close()
    return {**info, "requests": len(log)}


def status():
    with _lock:
        if not _running:
            return None, [], []
        return dict(_running["info"]), list(_running["log"]), list(_running["routes"])


def route_rows(routes: list[Route], base: str = "") -> list[list[str]]:
    return [[r.method, r.path, str(r.status), base + r.path if base else r.path,
             ", ".join(r.params) or "-"] for r in routes]
