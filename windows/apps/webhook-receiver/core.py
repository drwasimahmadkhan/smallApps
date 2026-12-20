"""Webhook Receiver core: a small local HTTP endpoint that records every request sent to it.

Point a payment gateway, a form service, GitHub or your own code at http://127.0.0.1:PORT/PATH and each call is
kept in memory (newest 500) with its method, path, headers and body, ready to read, check and save. The reply is
fixed (status and JSON body chosen by the user), so the sender's retry behaviour can be tried with a 500 too.

Safety: only this computer can connect unless the network option is chosen; every connection has a read timeout
(a slow or stuck sender cannot hold the server); bodies above the chosen size are refused with 413 and not kept.
If a shared secret is given, the HMAC-SHA256 signature of the body is checked (hex or base64, with or without
a "sha256=" prefix, as GitHub, Shopify and many others send it) using a constant-time compare.

A service on the internet cannot reach 127.0.0.1 on this PC by itself: it needs a tunnel (such as ngrok or
cloudflared) pointed at this port, which this app does not set up.
"""
from __future__ import annotations

import base64
import binascii
import collections
import errno
import hashlib
import hmac
import itertools
import json
import os
import re
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from smallapps_win.files import output_file, write_error_message
from smallapps_win.spec import fail, number

START, STOP, LIST, SHOW, SAVE = ("Start receiving", "Stop", "List captured webhooks", "Show one webhook in full",
                                 "Save captured webhooks to a file")
ACTIONS = [START, STOP, LIST, SHOW, SAVE]
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
MAX_CAPTURES = 500
MAX_KEPT_BYTES = 200 * 1024 * 1024   # bodies kept in memory at most; the oldest are let go first
MAX_BODY_KB = 10 * 1024          # the user may allow up to 10 MB per request
MAX_REPLY = 64 * 1024
READ_TIMEOUT = 10                # seconds a connection may sit idle while sending
DEFAULT_REPLY = '{"received": true}'
_WIN_IN_USE, _WIN_DENIED = 10048, 10013
_HEADER = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


# ---------- checking what the user typed ----------

def check_port(value) -> int:
    return int(number(value, "Port", minimum=0, maximum=65535, integer=True))


def check_path(value) -> str:
    """'' (any path) or a path such as /webhook. The ?query part is not part of a path."""
    p = str(value or "").strip()
    if not p:
        return ""
    if not p.startswith("/"):
        fail("The path must start with /, for example /webhook (or leave it empty to accept any path).")
    if any(c in p for c in "?# ") or len(p) > 200:
        fail("Write only the path, like /webhook/orders, without spaces, ?query or #.")
    return "/" + p.strip("/") if p.strip("/") else "/"


def check_status(value) -> int:
    return int(number(value, "Reply status", minimum=200, maximum=599, integer=True))


def check_reply(text) -> bytes:
    """The reply body: empty, or valid JSON (so the sender can always read it)."""
    t = str(text or "").strip()
    if not t:
        return b""
    if len(t) > MAX_REPLY:
        fail("The reply is too long (at most 64 KB).")
    try:
        json.loads(t)
    except json.JSONDecodeError as e:
        fail(f"The reply is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}. "
             "Leave it empty to send no body.")
    return t.encode("utf-8")


def check_limit(value) -> int:
    return int(number(value, "Largest body (KB)", minimum=1, maximum=MAX_BODY_KB, integer=True)) * 1024


def check_header_name(value) -> str:
    h = str(value or "").strip() or "X-Hub-Signature-256"
    if not _HEADER.fullmatch(h) or len(h) > 100:
        fail(f"\"{h}\" is not a header name. It looks like X-Hub-Signature-256 (letters, digits and -).")
    return h


# ---------- signatures ----------

def signature_of(secret: str, body: bytes) -> str:
    """HMAC-SHA256 of the body with the secret, as lower-case hex."""
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def check_signature(secret: str, body: bytes, sent: str | None) -> str:
    """'valid', 'wrong' or 'missing'. Accepts hex or base64, with an optional 'sha256=' prefix."""
    if sent is None or not sent.strip():
        return "missing"
    s = sent.strip()
    if s.lower().startswith("sha256="):
        s = s[7:].strip()
    want = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    got = None
    if re.fullmatch(r"[0-9a-fA-F]{64}", s):
        got = bytes.fromhex(s)
    else:
        try:
            got = base64.b64decode(s, validate=True)
        except (binascii.Error, ValueError):
            got = None
    return "valid" if got is not None and hmac.compare_digest(got, want) else "wrong"


# ---------- reading a captured body ----------

def body_text(body: bytes, content_type: str) -> tuple[str, str]:
    """(kind, readable text) for a body: pretty JSON, form fields one per line, plain text or a hex preview."""
    if not body:
        return "empty", ""
    ct = (content_type or "").lower()
    try:
        s = body.decode("utf-8")
    except UnicodeDecodeError:
        s = None
    if s is not None:
        try:
            return "JSON", json.dumps(json.loads(s), indent=2, ensure_ascii=False)
        except ValueError:
            pass
        if "x-www-form-urlencoded" in ct:
            fields = parse_qsl(s, keep_blank_values=True)
            if fields:
                return "form", "\n".join(f"{k} = {v}" for k, v in fields)
        if all(c.isprintable() or c in "\r\n\t" for c in s):
            return "text", s
    preview = " ".join(f"{b:02x}" for b in body[:256])
    return "binary", f"{len(body):,} bytes of binary data. First bytes (hex):\n{preview}" + (" ..." if len(body) > 256 else "")


def one_line(text: str, width: int = 80) -> str:
    t = " ".join(text.split())
    return t if len(t) <= width else t[:width - 1] + "\u2026"


# ---------- the server ----------

class Handler(BaseHTTPRequestHandler):
    server_version = "smallAppsWebhookReceiver/1.0"
    protocol_version = "HTTP/1.1"
    timeout = READ_TIMEOUT   # socket timeout: a sender that stops sending is dropped

    def __init__(self, *a, cfg, store, **kw):
        self.cfg, self.store = cfg, store
        super().__init__(*a, **kw)

    def _reply(self, status: int, body: bytes, extra=()):
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _read_body(self) -> bytes | None:
        """The request body, or None when it is larger than the limit or badly framed."""
        limit = self.cfg["limit"]
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            parts, total = [], 0
            while True:
                line = self.rfile.readline(1024)
                try:
                    size = int(line.split(b";", 1)[0].strip() or b"x", 16)
                except ValueError:
                    return None
                if size == 0:
                    while self.rfile.readline(1024) not in (b"\r\n", b"\n", b""):
                        pass
                    return b"".join(parts)
                total += size
                if total > limit:
                    return None
                parts.append(self.rfile.read(size))
                self.rfile.readline(1024)
        n = (self.headers.get("Content-Length") or "0").strip()
        if not n.isdigit():
            return None
        size = int(n)
        if size > limit:
            return None
        return self.rfile.read(size) if size else b""

    def _handle(self):
        try:
            body = self._read_body()
        except OSError:      # timed out or the sender hung up
            self.close_connection = True
            return
        path = unquote(urlsplit(self.path).path)
        path_ok = not self.cfg["path"] or ("/" + path.strip("/") if path.strip("/") else "/") == self.cfg["path"]
        declared = (self.headers.get("Content-Length") or "").strip()
        size = len(body) if body is not None else int(declared) if declared.isdigit() else 0
        cap = {"n": 0, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "method": self.command, "path": self.path[:2000],
               "client": self.client_address[0], "headers": [[k, v] for k, v in self.headers.items()][:100],
               "body": body or b"", "size": size, "signature": "-", "status": 0}
        if body is None:
            self.close_connection = True
            cap.update(status=413, body=b"")
            self.store.add(cap)
            limit_kb = self.cfg["limit"] // 1024
            return self._reply(413, json.dumps({"error": f"Body larger than {limit_kb} KB or badly framed"}).encode())
        if not path_ok:
            cap["status"] = 404
            self.store.add(cap)
            return self._reply(404, json.dumps({"error": f"This receiver listens on {self.cfg['path']}"}).encode())
        if self.cfg["secret"]:
            cap["signature"] = check_signature(self.cfg["secret"], body, self.headers.get(self.cfg["header"]))
        status, reply = self.cfg["status"], self.cfg["reply"]
        if self.cfg["strict"] and cap["signature"] in ("wrong", "missing"):
            status, reply = 401, json.dumps({"error": f"Signature {cap['signature']}"}).encode()
        cap["status"] = status
        self.store.add(cap)   # kept before replying, so a caller that has the answer finds it in the list
        self._reply(status, reply)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def do_HEAD(self):
        self._reply(200, b"")

    def do_OPTIONS(self):
        self._reply(204, b"", [("Allow", ", ".join(METHODS + ("HEAD", "OPTIONS")))])

    def log_message(self, format, *args):  # windowed apps have no console
        pass


class Store:
    """The captured requests, newest kept, numbered from 1 in arrival order."""

    def __init__(self, size: int = MAX_CAPTURES):
        self.items = collections.deque(maxlen=size)
        self.count = itertools.count(1)
        self.lock = threading.Lock()
        self.total = 0

    def add(self, cap: dict) -> None:
        with self.lock:
            cap["n"] = next(self.count)
            self.total += 1
            self.items.append(cap)
            kept = sum(len(c["body"]) for c in self.items)
            while kept > MAX_KEPT_BYTES and len(self.items) > 1:
                kept -= len(self.items.popleft()["body"])

    def all(self) -> list[dict]:
        with self.lock:
            return list(self.items)


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows SO_REUSEADDR would let two servers share a port
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


_lock = threading.Lock()
_state: dict = {"store": Store()}


def start(port: int, path: str = "", status: int = 200, reply: bytes = DEFAULT_REPLY.encode(),
          limit: int = 1024 * 1024, secret: str = "", header: str = "X-Hub-Signature-256", strict: bool = False,
          lan: bool = False) -> dict:
    with _lock:
        if "server" in _state:
            fail(f"Already receiving at {_state['info']['url']}. Stop it first.")
        store = Store()
        cfg = {"path": path, "status": status, "reply": reply, "limit": limit, "secret": secret, "header": header,
               "strict": strict}
        try:
            srv = Server(("0.0.0.0" if lan else "127.0.0.1", port), partial(Handler, cfg=cfg, store=store))
        except OSError as e:
            code = getattr(e, "winerror", None) or e.errno
            if code in (errno.EADDRINUSE, _WIN_IN_USE):
                fail(f"Port {port} is already used by another program. Choose another port.")
            if code in (errno.EACCES, _WIN_DENIED):
                fail(f"Windows does not allow this app to use port {port}. Choose a port from 1024 to 65535.")
            fail(f"Could not start on port {port} ({e.strerror or e}).")
        real = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True, name="webhook-receiver").start()
        info = {"url": f"http://127.0.0.1:{real}{path or '/'}", "port": real, "lan": lan,
                "started": time.strftime("%H:%M:%S"), "path": path}
        _state.update(server=srv, store=store, info=info)
        return dict(info)


def stop() -> dict | None:
    """Stop listening. The captured webhooks stay readable until the next start."""
    with _lock:
        if "server" not in _state:
            return None
        srv, info = _state.pop("server"), _state.pop("info")
        store = _state["store"]
    srv.shutdown()
    srv.server_close()
    return {**info, "received": store.total}


def running() -> dict | None:
    with _lock:
        return dict(_state["info"]) if "server" in _state else None


def captures() -> list[dict]:
    return _state["store"].all()


def header(cap: dict, name: str) -> str:
    return next((v for k, v in cap["headers"] if k.lower() == name.lower()), "")


def rows(caps: list[dict]) -> list[list]:
    out = []
    for c in reversed(caps):
        kind, txt = body_text(c["body"], header(c, "Content-Type"))
        out.append([c["n"], c["time"][11:], c["method"], unquote(c["path"])[:200], c["status"], c["size"],
                    c["signature"], kind + (": " + one_line(txt, 60) if txt and kind != "binary" else "")])
    return out


def full_text(c: dict) -> str:
    kind, txt = body_text(c["body"], header(c, "Content-Type"))
    lines = [f"{c['method']} {c['path']}"] + [f"{k}: {v}" for k, v in c["headers"]] + ["", f"[{kind} body]", txt]
    return "\n".join(lines).rstrip() + "\n"


def find(caps: list[dict], value) -> dict:
    if not caps:
        fail("Nothing has been received yet.")
    n = int(number(value, "Webhook number", minimum=1, integer=True))
    hit = next((c for c in caps if c["n"] == n), None)
    if hit is None:
        lo, hi = caps[0]["n"], caps[-1]["n"]
        fail(f"There is no webhook number {n}. The list holds numbers {lo} to {hi}.")
    return hit


def to_json(caps: list[dict]) -> str:
    out = []
    for c in caps:
        try:
            body, enc = c["body"].decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            body, enc = base64.b64encode(c["body"]).decode("ascii"), "base64"
        out.append({"number": c["n"], "time": c["time"], "method": c["method"], "path": c["path"],
                    "from": c["client"], "reply_status": c["status"], "signature": c["signature"],
                    "headers": c["headers"], "body_encoding": enc, "body": body})
    return json.dumps(out, indent=2, ensure_ascii=False) + "\n"


def save(caps: list[dict], target: str, default_folder: Path) -> Path:
    if not caps:
        fail("Nothing has been received yet, so there is nothing to save.")
    out = output_file(target, default_folder / f"webhooks {time.strftime('%Y-%m-%d %H%M')}.json", ".json")
    try:
        with open(out, "x", encoding="utf-8", newline="\n") as f:   # "x": never replaces a file
            f.write(to_json(caps))
    except FileExistsError:
        fail(f"{out.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(write_error_message(out, e))
    return out


def test_command(url: str) -> str:
    """A curl line for Command Prompt (curl.exe comes with Windows 10 and 11)."""
    return f'curl -X POST "{url}" -H "Content-Type: application/json" -d "{{\\"test\\": 1}}"'
