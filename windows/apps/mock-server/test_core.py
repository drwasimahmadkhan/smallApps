import http.client
import json
import time
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def call(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        return r.status, dict(r.getheaders()), (json.loads(data) if data else None)
    finally:
        c.close()


def run(**kw):
    v = {"action": core.ACTIONS[0], "routes": core.EXAMPLE, "file": "", "port": 0, "delay": 0, "cors": True,
         "lan": False}
    v.update(kw)
    return app.compute(v)


@pytest.fixture
def port():
    res = run()
    yield int(dict(res.items)["Running at"].rsplit(":", 1)[1])
    core.stop()


def test_fixed_replies_and_path_values(port):
    status, headers, body = call(port, "GET", "/api/products?page=2")  # query ignored
    assert status == 200 and [p["price"] for p in body] == [1850, 560]
    assert headers["Content-Type"] == "application/json; charset=utf-8"
    assert headers["Access-Control-Allow-Origin"] == "*"
    assert call(port, "GET", "/api/products/42/")[2] == {"id": "42", "name": "Product 42", "price": 999}
    assert call(port, "POST", "/api/orders", body=b'{"qty": 3}')[:3:2] == (201, {"orderId": "A-1001", "status": "received"})
    status, headers, body = call(port, "DELETE", "/api/orders/7")
    assert (status, body, headers["Content-Length"]) == (204, None, "0")
    assert call(port, "HEAD", "/api/products")[0] == 200
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)  # a chunked body must not break the reply
    c.request("POST", "/api/orders", body=iter([b'{"qty":', b' 1}']), encode_chunked=True)
    r = c.getresponse()
    assert r.status == 201 and json.loads(r.read())["orderId"] == "A-1001"
    c.request("GET", "/api/products/7")  # the chunked body was read, so the connection can be reused
    assert json.loads(c.getresponse().read())["id"] == "7"
    c.close()


def test_unknown_paths_and_methods_are_explained(port):
    status, _, body = call(port, "GET", "/api/customers")
    assert status == 404 and body["error"] == "No mock for GET /api/customers"
    assert "POST /api/orders" in body["routes"]
    status, headers, body = call(port, "PUT", "/api/products")
    assert status == 405 and headers["Allow"] == "GET" and body["allowed"] == ["GET"]
    status, headers, _ = call(port, "OPTIONS", "/api/orders", headers={"Access-Control-Request-Headers": "content-type"})
    assert status == 204 and headers["Access-Control-Allow-Headers"] == "content-type"
    st = app.compute({"action": core.ACTIONS[2]})
    items = dict(st.items)
    assert items["Requests"].startswith("3 ") and items["Not mocked (404/405)"] == "2"
    assert st.rows[0][1] == "OPTIONS" and st.rows[-1][3] == "404"


def test_exact_paths_win_and_delay_is_applied():
    routes = core.parse_routes('{"GET /u/{id}": {"who": "{id}"}, "GET /u/me": {"who": "self"}}')
    port = core.start(routes, 0, delay=300)["port"]
    try:
        t = time.perf_counter()
        assert call(port, "GET", "/u/me")[2] == {"who": "self"}
        assert time.perf_counter() - t >= 0.29
        assert call(port, "GET", "/u/%D8%B9%D9%84%DB%8C")[2] == {"who": "علی"}
    finally:
        core.stop()
    assert core.status() == (None, [], [])


def test_check_routes_and_file_loading(tmp_path):
    f = tmp_path / "routes.json"
    f.write_text('\ufeff{"get /health": {"ok": true}, "PATCH /items/{sku} 202": {"sku": "{sku}"}}', encoding="utf-8")
    res = run(action=core.ACTIONS[3], file=str(f))
    assert dict(res.items) == {"Routes": "2", "Methods": "GET, PATCH", "With {name} parts": "1"}
    assert res.rows == [["GET", "/health", "200", "/health", "-"], ["PATCH", "/items/{sku}", "202", "/items/{sku}", "sku"]]


def test_bad_routes_are_refused_with_the_reason():
    with pytest.raises(InputError, match="line 1, column"):
        core.parse_routes('{"GET /a": [1, 2,]}')
    with pytest.raises(InputError, match="written twice"):
        core.parse_routes('{"GET /a": 1, "GET /a": 2}')
    with pytest.raises(InputError, match="written twice"):
        core.parse_routes('{"GET /a": 1, "GET /a/": 2}')
    with pytest.raises(InputError, match="method must be"):
        core.parse_routes('{"FETCH /a": 1}')
    with pytest.raises(InputError, match="start with /"):
        core.parse_routes('{"GET api": 1}')
    with pytest.raises(InputError, match="100 to 599"):
        core.parse_routes('{"GET /a 700": 1}')
    with pytest.raises(InputError, match="must be null"):
        core.parse_routes('{"DELETE /a 204": {"x": 1}}')
    with pytest.raises(InputError, match="JSON object"):
        core.parse_routes("[1, 2]")
    with pytest.raises(InputError, match="Delay"):
        run(delay="-5")
    with pytest.raises(InputError, match="not running"):
        app.compute({"action": core.ACTIONS[1]})


def test_stuck_client_is_cut_off_after_the_timeout(monkeypatch):
    import socket

    assert core.Handler.timeout == core.REQUEST_TIMEOUT == 10
    monkeypatch.setattr(core.Handler, "timeout", 0.5)
    port = core.start(core.parse_routes('{"GET /a": {"ok": true}}'), 0)["port"]
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
        s.sendall(b"GET /a HTTP/1.1\r\nHost: x\r\n")  # headers never finished: a stuck client
        t = time.perf_counter()
        assert s.recv(100) == b""  # the server closed the connection
        assert time.perf_counter() - t < 4
        s.close()
        assert call(port, "GET", "/a")[:3:2] == (200, {"ok": True})  # the server still answers others
    finally:
        core.stop()
