import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


class Handler(BaseHTTPRequestHandler):
    received = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/file/"):
            n = int(self.path.rsplit("/", 1)[1])
            self.send_response(200)
            self.send_header("Content-Length", str(n))
            self.end_headers()
            try:
                for i in range(0, n, 50_000):
                    self.wfile.write(b"x" * min(50_000, n - i))
            except (BrokenPipeError, ConnectionResetError):
                pass  # the test stopped reading early (size limit), as a real client does
        elif self.path == "/ftp":
            self.send_response(302)
            self.send_header("Location", "ftp://127.0.0.1/secret")
            self.end_headers()
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        left, got = n, 0
        while left:
            part = self.rfile.read(min(65536, left))
            if not part:
                break
            got += len(part)
            left -= len(part)
        Handler.received.append(got)
        body = f"got {got}".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.handle_error = lambda request, address: None  # a client that hangs up early is not an error here
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def ticking(step=0.5):
    t = [-step]

    def clock():
        t[0] += step
        return t[0]
    return clock


def test_speed_arithmetic_by_hand():
    assert core.mbps(12_500_000, 2) == 50.0          # 100 megabits in 2 s
    assert core.mbps(1_000_000, 8) == 1.0
    assert core.mbps(0, 3) is None and core.mbps(10, 0) is None
    assert core.fmt_speed(20.0) == "20.00 Mbps (2.50 MB/s)"
    assert core.time_for_gb(20.0) == "6.7 minutes"    # 8,000 megabits / 20 Mbps = 400 s
    assert core.time_for_gb(400.0) == "20 seconds" and core.time_for_gb(None) == "—"
    assert core.of_plan(15.0, 20) == "75% of your 20 Mbps plan"


def test_download_counts_every_byte(server):
    # clock ticks 0.5 s per reading: t0=0, headers at 0.5, then one reading per chunk read (65,536 + 65,536 +
    # the empty end read) and one at the end: 0.5 + 0.5 x 4 = 2.5 -> 2.0 s for 131,072 bytes
    m = core.download(server + "/file/131072", 10**9, 60, clock=ticking())
    assert m.bytes == 131072 and m.seconds == 2.0 and m.first_answer_ms == 500
    assert m.mbps == pytest.approx(131072 * 8 / 2 / 1e6)   # 0.524288 Mbps
    m = core.download(server + "/file/300000", 100_000, 60)
    assert m.bytes == 100_000 and m.stopped == "size limit reached"


def test_upload_sends_exactly_the_size(server):
    Handler.received.clear()
    m = core.upload(server + "/up", 2_000_000, clock=ticking())
    assert Handler.received == [2_000_000]
    assert m.seconds == 0.5 and m.mbps == 32.0     # 16 megabits in 0.5 s


def test_whole_app_against_a_local_server(server):
    Handler.received.clear()
    r = app.compute({"download_url": server + "/file/3000000", "upload_url": server + "/up", "max_mb": "100",
                     "seconds": "15", "upload_mb": "1.5", "plan": "20"})
    items = dict(r.items)
    assert items["Download speed"].endswith("MB/s)") and items["Upload speed"].endswith("MB/s)")
    assert items["Downloaded"].startswith("2.9 MB in")          # 3,000,000 bytes = 2.86 MiB
    assert Handler.received == [1_500_000]
    assert [row[0] for row in r.rows] == ["Download", "Upload"] and r.rows[0][1] == "3,000,000"
    assert "download " in items["Compared with your plan"]
    r = app.compute({"download_url": server + "/file/1000", "upload_url": "", "upload_mb": "10"})
    assert "too small to measure" in r.note and dict(r.items)["Upload speed"] == "not measured"


def test_bad_addresses_and_settings_are_refused(server):
    for bad, msg in [("ftp://example.com/big.bin", "http:// or https://"), ("file:///C:/Windows/win.ini", "http://"),
                     ("example.com/file", "http://"), ("http://", "no server name"),
                     ("http://user:pass@10.0.0.1/x", "user name and password"), ("http://a b.com/", "space")]:
        with pytest.raises(InputError, match=msg):
            app.compute({"download_url": bad})
    with pytest.raises(InputError, match="Type a download address"):
        app.compute({"download_url": " ", "upload_url": ""})
    with pytest.raises(InputError, match="at most 120"):
        app.compute({"download_url": server + "/file/10", "seconds": "999"})
    with pytest.raises(InputError, match="valid number"):
        app.compute({"download_url": server + "/file/10", "plan": "fast"})
    with pytest.raises(InputError, match="404"):
        app.compute({"download_url": server + "/nothing-here"})
    with pytest.raises(InputError, match="redirect|302"):
        app.compute({"download_url": server + "/ftp"})
    port = server.rsplit(":", 1)[1]
    with pytest.raises(InputError, match="refused|Could not reach"):
        core.download("http://127.0.0.1:1/x" if port != "1" else "http://127.0.0.1:2/x", 1000, 5, timeout=5)


@pytest.fixture()
def raw_server():
    """A server that answers every connection with the bytes set in `reply`, then hangs up."""
    import socket
    s = socket.create_server(("127.0.0.1", 0))
    box = {"reply": b"", "url": f"http://127.0.0.1:{s.getsockname()[1]}/x"}

    def serve():
        while True:
            try:
                c, _ = s.accept()
            except OSError:
                return
            with c:
                c.recv(65536)
                c.sendall(box["reply"])
                c.shutdown(socket.SHUT_WR)
                c.settimeout(5)
                try:
                    while c.recv(65536):
                        pass
                except OSError:
                    pass
    threading.Thread(target=serve, daemon=True).start()
    yield box
    s.close()


def test_a_server_that_does_not_speak_http_gets_a_friendly_message(raw_server):
    raw_server["reply"] = b"SSH-2.0-OpenSSH_9.6\r\n"
    with pytest.raises(InputError, match="did not answer like a web server"):
        core.download(raw_server["url"], 10**6, 10)
    with pytest.raises(InputError, match="did not answer like a web server"):
        core.upload(raw_server["url"], 1000)


def test_a_download_cut_short_is_reported(raw_server):
    # 1,000 bytes are promised and 400 arrive before the server hangs up
    raw_server["reply"] = b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n" + b"x" * 400
    m = core.download(raw_server["url"], 10**6, 10)
    assert (m.bytes, m.stopped) == (400, "the connection broke off")
    raw_server["reply"] = b"HTTP/1.1 200 OK\r\nContent-Length: 400\r\n\r\n" + b"x" * 400
    assert core.download(raw_server["url"], 10**6, 10).stopped == ""
