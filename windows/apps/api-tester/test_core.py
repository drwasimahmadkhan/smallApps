import gzip
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, status, body: bytes, ctype="application/json", extra=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def handle_any(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode("utf-8")
        if self.path == "/go-302":
            return self.reply(302, b"", extra=[("Location", "/echo")])
        if self.path == "/go-307":
            return self.reply(307, b"", extra=[("Location", "/echo")])
        if self.path == "/go-other":  # same server, but another host name
            port = self.server.server_address[1]
            return self.reply(302, b"", extra=[("Location", f"http://localhost:{port}/echo")])
        if self.path == "/loop":
            return self.reply(302, b"", extra=[("Location", "/loop")])
        if self.path == "/slow":
            time.sleep(1.5)
        if self.path == "/gzip":
            return self.reply(200, gzip.compress(b'{"city": "Lahore"}'), extra=[("Content-Encoding", "gzip")])
        if self.path == "/bomb":  # 20 MB of zeros packed into about 20 KB
            return self.reply(200, gzip.compress(b"0" * (20 * 1024 * 1024)), "text/plain",
                              extra=[("Content-Encoding", "gzip")])
        if self.path == "/host":
            return self.reply(200, json.dumps(self.headers.get_all("Host")).encode())
        if self.path == "/bin":
            return self.reply(200, b"\x89PNG\r\n\x1a\n\x00\x00", "image/png")
        if self.path == "/urdu":
            return self.reply(200, "سلام دنیا".encode("utf-16"), "text/plain; charset=utf-16")
        out = {"method": self.command, "path": self.path, "body": body,
               "ctype": self.headers.get("Content-Type"), "auth": self.headers.get("Authorization")}
        self.reply(201 if self.command == "POST" else 200, json.dumps(out).encode())

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_PATCH = handle_any


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # the timeout test hangs up before /slow answers


@pytest.fixture(scope="module")
def base():
    srv = QuietServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def run(**kw):
    v = {"method": "GET", "url": "", "headers": "", "body": "", "timeout": 10, "follow": True, "verify": True,
         "pretty": True}
    v.update(kw)
    return app.compute(v)


def test_post_json_body_gets_json_content_type(base):
    r = run(method="POST", url=base + "/echo?x=1", body='{"a": 1}', headers="Authorization: Bearer t0k\n# skipped")
    items = dict(r.items)
    assert items["Status"] == "201 Created"
    echo = json.loads(r.text)
    assert echo == {"method": "POST", "path": "/echo?x=1", "body": '{"a": 1}', "ctype": "application/json",
                    "auth": "Bearer t0k"}
    assert r.text.startswith('{\n  "method": "POST"')  # indented 2 spaces
    assert ["Content-Type", "application/json"] in r.rows


def test_redirects_follow_browser_rules(base):
    r = run(method="POST", url=base + "/go-302", body="hello")
    echo = json.loads(r.text)
    assert echo["method"] == "GET" and echo["body"] == ""  # 302 after POST becomes GET without a body
    assert dict(r.items)["Redirects"] == f"302 -> {base}/echo"
    r = run(method="POST", url=base + "/go-307", body="hello")
    echo = json.loads(r.text)
    assert echo["method"] == "POST" and echo["body"] == "hello" and echo["ctype"] == "text/plain; charset=utf-8"
    r = run(url=base + "/go-302", follow=False)
    assert dict(r.items)["Status"] == "302 Found" and ["Location", "/echo"] in r.rows
    r = run(url=base + "/go-other", headers="Authorization: Bearer secret\nX-Trace: 7")
    assert json.loads(r.text)["auth"] is None  # not passed on to another host
    with pytest.raises(InputError, match="More than 5"):
        run(url=base + "/loop")


def test_encodings_binary_and_head(base):
    r = run(url=base + "/gzip")
    assert json.loads(r.text) == {"city": "Lahore"}
    r = run(url=base + "/bin")
    assert r.text.startswith("(binary data, 10 bytes; first bytes: 89 50 4e 47")
    r = run(url=base + "/urdu")
    assert r.text == "سلام دنیا"
    r = run(method="HEAD", url=base.replace("http://", "") + "/echo")  # http:// added
    assert dict(r.items)["Status"] == "200 OK" and r.text == ""


def test_timeouts_and_refused_connections_are_explained(base):
    with pytest.raises(InputError, match="within 1 seconds"):
        run(url=base + "/slow", timeout=1)
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # nothing listens on this port now
    with pytest.raises(InputError, match="nothing is listening"):
        run(url=f"http://127.0.0.1:{port}/")


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="Type the URL"):
        run(url="  ")
    with pytest.raises(InputError, match="Only http"):
        run(url="ftp://files.example.com/a")
    with pytest.raises(InputError, match="port"):
        run(url="http://localhost:99999/")
    with pytest.raises(InputError, match="Name: value"):
        core.parse_headers("Accept application/json")
    with pytest.raises(InputError, match="not a valid header name"):
        core.parse_headers("Bad Name: x")
    with pytest.raises(InputError, match="should not have a body"):
        run(url="http://127.0.0.1:1/", body="x")
    with pytest.raises(InputError, match="Timeout"):
        run(url="http://127.0.0.1:1/", timeout="abc")
    with pytest.raises(InputError, match="at most 300"):
        run(url="http://127.0.0.1:1/", timeout=1000)
    assert core.parse_url("localhost:3000/api?q=1") == ("http", "localhost", 3000, "/api?q=1")
    assert core.parse_url("https://example.com") == ("https", "example.com", 443, "/")


def test_packed_replies_are_cut_and_host_header_is_sent_once(base):
    r = run(url=base + "/bomb")
    assert dict(r.items)["Size"].startswith("5.0 MB (5,242,880 bytes")  # 20 MB packed: cut at 5 * 1024 * 1024
    assert "larger than 5 MB" in r.note
    assert r.text.endswith("(5,042,880 more characters not shown)")  # 5,242,880 kept - 200,000 shown
    port = base.rsplit(":", 1)[1]
    assert json.loads(run(url=base + "/host").text) == [f"127.0.0.1:{port}"]
    assert json.loads(run(url=base + "/host", headers="Host: shop.test").text) == ["shop.test"]  # not two Hosts
