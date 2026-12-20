"""Local Web Server core: serve one folder over HTTP while the window is open.

Safety rules: by default only this computer can connect (127.0.0.1); sharing on the local network is a separate
choice. Nothing outside the chosen folder is ever sent, even through a shortcut, symlink or junction inside it
(paths are resolved and must stay in the folder), and hidden files (names starting with a dot, such as .git or
.env, or files Windows marks hidden) are not served unless asked. The server only reads files.
"""
from __future__ import annotations

import collections
import errno
import html
import io
import os
import socket
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from smallapps_win.files import need_folder
from smallapps_win.spec import fail, number

ACTIONS = ["Start serving", "Stop", "Show status and recent requests"]
LOG_SIZE = 200
# Windows takes file types from the registry, which sometimes says text/plain for .js and breaks web pages.
TYPES = {".html": "text/html", ".htm": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
         ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".wasm": "application/wasm",
         ".webp": "image/webp", ".txt": "text/plain", ".md": "text/markdown", ".csv": "text/csv",
         ".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".gif": "image/gif", ".ico": "image/x-icon", ".mp4": "video/mp4", ".webmanifest": "application/manifest+json"}
_WIN_IN_USE, _WIN_DENIED = 10048, 10013
_HIDDEN_ATTR = 0x2


def check_port(value) -> int:
    return int(number(value, "Port", minimum=0, maximum=65535, integer=True))


def _is_hidden(path: str) -> bool:
    try:
        return bool(getattr(os.stat(path), "st_file_attributes", 0) & _HIDDEN_ATTR)
    except OSError:
        return False


class Handler(SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler that stays inside the folder, can hide dot files and keeps its own log."""

    server_version = "smallAppsLocalWebServer/1.0"
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, **TYPES}

    def __init__(self, *a, root: str, listing: bool, hide: bool, log, **kw):
        self.root, self.listing, self.hide, self.log = root, listing, hide, log
        super().__init__(*a, directory=root, **kw)

    def _blocked(self, url_path: str, fs_path: str) -> str | None:
        parts = [p for p in unquote(urlsplit(url_path).path).split("/") if p]
        if self.hide and (any(p.startswith(".") for p in parts) or (parts and _is_hidden(fs_path))):
            return "hidden"
        real, root = os.path.normcase(os.path.realpath(fs_path)), os.path.normcase(self.root)
        try:
            inside = os.path.commonpath([real, root]) == root
        except ValueError:  # another drive on Windows
            inside = False
        return None if inside else "outside"

    def send_head(self):
        fs_path = self.translate_path(self.path)
        if self._blocked(self.path, fs_path):
            self.send_error(404, "File not found")
            return None
        if os.path.isdir(fs_path) and not self.listing:
            has_index = any(os.path.isfile(os.path.join(fs_path, n)) for n in ("index.html", "index.htm"))
            if not has_index and urlsplit(self.path).path.endswith("/"):
                self.send_error(403, "Folder listings are turned off")
                return None
        return super().send_head()

    def list_directory(self, path):
        """A plain listing page; hidden names are left out when hiding is on."""
        try:
            names = sorted(os.listdir(path), key=str.lower)
        except OSError:
            self.send_error(404, "No permission to list this folder")
            return None
        if self.hide:
            names = [n for n in names if not n.startswith(".") and not _is_hidden(os.path.join(path, n))]
        shown = html.escape(unquote(urlsplit(self.path).path), quote=False)
        rows = []
        for n in names:
            full = os.path.join(path, n)
            link = n + "/" if os.path.isdir(full) else n
            rows.append(f'<li><a href="{quote(link)}">{html.escape(link, quote=False)}</a></li>')
        body = (f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>{shown}</title></head><body>"
                f"<h1>{shown}</h1><ul>{''.join(rows)}</ul></body></html>").encode("utf-8")
        f = io.BytesIO(body)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return f

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # edits show on the next reload
        super().end_headers()

    def log_request(self, code="-", size="-"):
        code = getattr(code, "value", code)
        self.log.append([time.strftime("%H:%M:%S"), self.client_address[0], self.command or "-",
                         unquote(self.path or "")[:300], str(code)])

    def log_message(self, format, *args):  # windowed apps have no console: never write to stderr
        pass


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # on Windows SO_REUSEADDR would let two servers share a port
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass  # a browser that hangs up mid-file is normal


_lock = threading.Lock()
_running: dict = {}


def lan_addresses() -> list[str]:
    """This computer's IPv4 addresses other than 127.x (what a phone on the same Wi-Fi would type)."""
    try:
        addrs = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    return sorted({a for a in addrs if not a.startswith("127.")})


def start(folder: str, port, lan: bool = False, listing: bool = True, hide: bool = True) -> dict:
    root_path = need_folder(folder, "folder to serve")
    p = check_port(port)
    root = os.path.realpath(root_path)
    with _lock:
        if _running:
            info = _running["info"]
            fail(f"Already serving {info['folder']} at {info['url']}. Stop it first.")
        log = collections.deque(maxlen=LOG_SIZE)
        handler = partial(Handler, root=root, listing=listing, hide=hide, log=log)
        host = "0.0.0.0" if lan else "127.0.0.1"
        try:
            srv = Server((host, p), handler)
        except OSError as e:
            code = getattr(e, "winerror", None) or e.errno
            if code in (errno.EADDRINUSE, _WIN_IN_USE):
                fail(f"Port {p} is already used by another program. Choose another port, such as {p + 1 if p < 65535 else 8080}.")
            if code in (errno.EACCES, _WIN_DENIED):
                fail(f"Windows does not allow this app to use port {p}. Choose a port from 1024 to 65535, such as 8000.")
            fail(f"Could not start the server on port {p} ({e.strerror or e}).")
        real_port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True, name="local-web-server")
        thread.start()
        info = {"folder": str(root_path), "port": real_port, "url": f"http://127.0.0.1:{real_port}/",
                "lan": [f"http://{a}:{real_port}/" for a in lan_addresses()] if lan else [],
                "listing": listing, "hide": hide, "started": time.strftime("%H:%M:%S")}
        _running.update(server=srv, thread=thread, log=log, info=info)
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


def status() -> tuple[dict | None, list[list[str]]]:
    with _lock:
        if not _running:
            return None, []
        return dict(_running["info"]), list(_running["log"])


def folder_summary(folder: str, hide: bool = True, limit: int = 2000) -> tuple[int, bool]:
    """(number of files directly in the folder that will be served, whether it has an index.html)."""
    d = Path(folder)
    n = 0
    try:
        for e in os.scandir(d):
            if hide and (e.name.startswith(".") or _is_hidden(e.path)):
                continue
            if e.is_file():
                n += 1
                if n >= limit:
                    break
    except OSError:
        pass
    return n, (d / "index.html").is_file() or (d / "index.htm").is_file()
