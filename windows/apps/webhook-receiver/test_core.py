import base64
import http.client
import json
import socket
import time
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# RFC 4231, test case 2: HMAC-SHA-256 with key "Jefe" over "what do ya want for nothing?"
RFC_KEY, RFC_DATA = "Jefe", b"what do ya want for nothing?"
RFC_MAC = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"


def form(**kw):
    v = {"action": core.START, "port": 0, "path": "/webhook", "status": 200, "reply": core.DEFAULT_REPLY,
         "limit": 1, "secret": "", "header": "X-Hub-Signature-256", "strict": False, "lan": False, "number": 1,
         "save_to": ""}
    v.update(kw)
    return v


def send(port, method, path, body=b"", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        return r.status, (json.loads(data) if data else None)
    finally:
        c.close()


def started(**kw):
    res = app.compute(form(**kw))
    return int(dict(res.items)["Receiving at"].split(":")[2].split("/")[0])


@pytest.fixture(autouse=True)
def stop_after():
    yield
    core.stop()


def test_signature_matches_the_rfc_4231_example():
    assert core.signature_of(RFC_KEY, RFC_DATA) == RFC_MAC
    assert core.check_signature(RFC_KEY, RFC_DATA, "sha256=" + RFC_MAC) == "valid"         # GitHub style
    assert core.check_signature(RFC_KEY, RFC_DATA, RFC_MAC.upper()) == "valid"              # bare hex
    b64 = base64.b64encode(bytes.fromhex(RFC_MAC)).decode()
    assert core.check_signature(RFC_KEY, RFC_DATA, b64) == "valid"                          # Shopify style
    assert core.check_signature(RFC_KEY, RFC_DATA + b" ", "sha256=" + RFC_MAC) == "wrong"   # one changed byte
    assert core.check_signature(RFC_KEY, RFC_DATA, "not a signature") == "wrong"
    assert core.check_signature(RFC_KEY, RFC_DATA, None) == "missing"


def test_webhooks_are_captured_with_body_and_signature():
    port = started(secret=RFC_KEY, reply='{"ok": 1}', status=202)
    body = json.dumps({"event": "payment.paid", "amount": 2500, "customer": "Ayesha"}).encode()
    sig = "sha256=" + core.signature_of(RFC_KEY, body)
    assert send(port, "POST", "/webhook?try=1", body, {"Content-Type": "application/json",
                                                         "X-Hub-Signature-256": sig}) == (202, {"ok": 1})
    assert send(port, "POST", "/webhook/", b"a=1&name=Ali+Raza",
                {"Content-Type": "application/x-www-form-urlencoded", "X-Hub-Signature-256": "sha256=00"})[0] == 202
    assert send(port, "GET", "/other")[0] == 404                       # wrong path: refused but listed
    res = app.compute(form(action=core.LIST))
    items = dict(res.items)
    assert items["Captured"].startswith("3 ") and items["Wrong or missing signature"] == "1"
    assert items["Refused (too large or wrong path)"] == "1"
    assert [r[0] for r in res.rows] == [3, 2, 1]                       # newest first
    assert res.rows[2][2:7] == ["POST", "/webhook?try=1", 202, len(body), "valid"]
    assert res.rows[1][6] == "wrong" and res.rows[0][4] == 404
    full = app.compute(form(action=core.SHOW, number=2))
    assert "a = 1\nname = Ali Raza" in full.text and dict(full.items)["Signature"] == "wrong"
    one = app.compute(form(action=core.SHOW, number=1))
    assert '"amount": 2500' in one.text and "X-Hub-Signature-256: " + sig in one.text


def test_strict_mode_size_limit_and_chunked_bodies():
    port = started(secret="s3cret", strict=True, path="")
    assert send(port, "POST", "/any/path", b"{}")[0] == 401           # no signature: refused
    good = core.signature_of("s3cret", b"{}")
    assert send(port, "POST", "/x", b"{}", {"X-Hub-Signature-256": good})[0] == 200
    assert send(port, "POST", "/x", b"x" * 2048, {"X-Hub-Signature-256": good})[0] == 413   # over 1 KB
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    sig = core.signature_of("s3cret", b'{"qty": 3}')
    c.request("POST", "/x", body=iter([b'{"qty":', b" 3}"]), encode_chunked=True, headers={"X-Hub-Signature-256": sig})
    assert c.getresponse().status == 200
    c.close()
    caps = core.captures()
    assert [c["status"] for c in caps] == [401, 200, 413, 200]
    assert caps[2]["size"] == 2048 and caps[2]["body"] == b""        # too large: not kept
    assert caps[3]["body"] == b'{"qty": 3}' and caps[3]["signature"] == "valid"


def test_a_stuck_sender_is_dropped_after_the_timeout(monkeypatch):
    monkeypatch.setattr(core.Handler, "timeout", 0.5)
    port = started()
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall(b"POST /webhook HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\nonly part")
    t = time.perf_counter()
    assert s.recv(100) == b""                                          # server closed the connection
    assert time.perf_counter() - t < 4
    s.close()
    assert send(port, "POST", "/webhook", b"{}")[0] == 200             # and still serves others


def test_memory_is_capped_by_letting_the_oldest_bodies_go(monkeypatch):
    monkeypatch.setattr(core, "MAX_KEPT_BYTES", 2500)
    store = core.Store()
    for i in range(4):
        store.add({"body": b"x" * 1000, "n": 0})
    assert [c["n"] for c in store.all()] == [3, 4] and store.total == 4    # 2,000 bytes kept of 4,000


def test_save_never_replaces_a_file(tmp_path):
    port = started()
    send(port, "POST", "/webhook", b"\xff\x00binary", {"Content-Type": "application/octet-stream"})
    target = tmp_path / "hooks.json"
    target.write_text("keep me", encoding="utf-8")
    res = app.compute(form(action=core.SAVE, save_to=str(target)))
    out = Path(dict(res.items)["Saved"])
    assert out.name == "hooks (2).json" and target.read_text(encoding="utf-8") == "keep me"
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved[0]["body_encoding"] == "base64" and base64.b64decode(saved[0]["body"]) == b"\xff\x00binary"
    assert "binary data" in core.body_text(b"\xff\x00", "")[1]


def test_bad_settings_are_refused_with_a_reason():
    with pytest.raises(InputError, match="Port"):
        app.compute(form(port="70000"))
    with pytest.raises(InputError, match="start with /"):
        app.compute(form(path="webhook"))
    with pytest.raises(InputError, match="not valid JSON"):
        app.compute(form(reply="{ok: true}"))
    with pytest.raises(InputError, match="Reply status"):
        app.compute(form(status="99"))
    with pytest.raises(InputError, match="Largest body"):
        app.compute(form(limit="abc"))
    with pytest.raises(InputError, match="shared secret"):
        app.compute(form(strict=True))
    with pytest.raises(InputError, match="not a header name"):
        app.compute(form(header="X Sig: 1"))
    with pytest.raises(InputError, match="not running"):
        app.compute(form(action=core.STOP))
    started()
    with pytest.raises(InputError, match="Already receiving"):
        app.compute(form())
    with pytest.raises(InputError, match="Nothing has been received"):
        app.compute(form(action=core.SHOW, number=1))
