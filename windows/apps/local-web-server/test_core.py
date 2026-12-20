import http.client
import os
import socket
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.getheader("Content-Type"), r.read()
    finally:
        c.close()


def run(**kw):
    v = {"action": core.ACTIONS[0], "folder": "", "port": 0, "lan": False, "listing": True, "hide": True}
    v.update(kw)
    return app.compute(v)


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "site"
    (root / "js").mkdir(parents=True)
    (root / "index.html").write_text("<h1>Salaam</h1>", encoding="utf-8")
    (root / "js" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (root / "Urdu نام.txt").write_text("کتاب", encoding="utf-8")
    (root / ".env").write_text("DB_PASSWORD=secret", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("private", encoding="utf-8")
    yield root
    core.stop()


def port_of(res):
    return int(dict(res.items)["Serving at"].rsplit(":", 1)[1].strip("/"))


def test_serves_files_with_the_right_types(site):
    res = run(folder=str(site))
    items = dict(res.items)
    assert items["Start page"] == "index.html" and items["On your network"] == "no (only this computer)"
    assert items["Files at the top"] == "2"  # index.html and the Urdu file; .env is hidden
    port = port_of(res)
    assert get(port, "/") == (200, "text/html", b"<h1>Salaam</h1>")
    status, ctype, body = get(port, "/js/app.js")
    assert (status, ctype, body) == (200, "text/javascript", b"console.log(1)")
    status, _, body = get(port, "/Urdu%20%D9%86%D8%A7%D9%85.txt")  # percent-encoded UTF-8 name
    assert status == 200 and body.decode("utf-8") == "کتاب"
    info, log = core.status()
    assert [row[3] for row in log] == ["/", "/js/app.js", "/Urdu نام.txt"] and log[0][4] == "200"


def test_nothing_outside_or_hidden_is_served(site, tmp_path):
    port = port_of(run(folder=str(site)))
    assert get(port, "/.env")[0] == 404
    assert get(port, "/../outside.txt")[0] == 404 or b"private" not in get(port, "/../outside.txt")[2]
    assert get(port, "/%2e%2e/outside.txt")[2] != b"private"
    try:
        os.symlink(tmp_path / "outside.txt", site / "link.txt")
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make symlinks")
    assert get(port, "/link.txt")[0] == 404  # a link that leads out of the folder


def test_listing_can_be_turned_off_and_hides_dot_files(site):
    (site / "docs").mkdir()
    (site / "docs" / "a.pdf").write_bytes(b"%PDF-1.4")
    (site / "docs" / ".secret").write_text("x")
    port = port_of(run(folder=str(site)))
    status, ctype, body = get(port, "/docs/")
    assert status == 200 and b'href="a.pdf"' in body and b".secret" not in body
    core.stop()
    port = port_of(run(folder=str(site), listing=False))
    assert get(port, "/docs/")[0] == 403
    assert get(port, "/docs/a.pdf")[:2] == (200, "application/pdf")
    assert get(port, "/")[0] == 200  # index.html still opens


def test_start_stop_status_cycle(site):
    assert dict(app.compute({"action": core.ACTIONS[2]}).items)["Status"] == "not running"
    res = run(folder=str(site))
    port = port_of(res)
    with pytest.raises(InputError, match="Already serving"):
        run(folder=str(site))
    get(port, "/")
    st = app.compute({"action": core.ACTIONS[2]})
    assert dict(st.items)["Requests"].startswith("1 ") and st.rows[0][2] == "GET"
    stopped = app.compute({"action": core.ACTIONS[1]})
    assert dict(stopped.items)["Requests answered"] == "1"
    with pytest.raises(OSError):
        get(port, "/")
    with pytest.raises(InputError, match="not running"):
        app.compute({"action": core.ACTIONS[1]})


def test_bad_input_and_busy_ports(site, tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        run(folder="")
    with pytest.raises(InputError, match="Folder not found"):
        run(folder=str(tmp_path / "missing"))
    with pytest.raises(InputError, match="Port"):
        run(folder=str(site), port="80a")
    with pytest.raises(InputError, match="at most 65535"):
        run(folder=str(site), port=70000)
    busy = socket.socket()
    busy.bind(("127.0.0.1", 0))
    busy.listen(1)
    try:
        with pytest.raises(InputError, match="already used"):
            run(folder=str(site), port=busy.getsockname()[1])
    finally:
        busy.close()
    assert core.status() == (None, [])
    assert "network" in app.confirm({"action": core.ACTIONS[0], "lan": True, "folder": str(site)})
    assert app.confirm({"action": core.ACTIONS[0], "lan": False, "folder": str(site)}) is None
