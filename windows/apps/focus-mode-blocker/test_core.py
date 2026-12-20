from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 15, 30, 20)
SAMPLE = (b"# Copyright (c) 1993-2009 Microsoft Corp.\r\n#\r\n"
          b"127.0.0.1   myshop.local   # dev site\r\n")


def hosts(tmp_path, data=SAMPLE):
    p = tmp_path / "hosts"
    p.write_bytes(data)
    return p


def V(p, **kw):
    v = {"path": str(p), "action": core.STATUS, "sites": "", "preset": "(only the sites typed above)",
         "minutes": "60", "until": "", "auto": True}
    v.update(kw)
    return v


def test_block_then_unblock_gives_back_the_exact_file(tmp_path):
    p = hosts(tmp_path)
    res = core.run(V(p, action=core.BLOCK, sites="https://www.YouTube.com/watch?v=1"), NOW)
    items = dict(res.items)
    # 15:30:20 + 60 min = 16:30:20, rounded UP to the minute so the block is never shorter than asked
    assert items["Blocked until"] == "2026-12-17 16:31"
    assert items["Lines added"] == "9"           # start, until, 3 names x (0.0.0.0 and ::), end
    text = p.read_bytes().decode()
    assert text.startswith(SAMPLE.decode())        # the user's lines are untouched
    assert "\r\n\r\n" + core.START + "\r\n# blocked until 2026-12-17 16:31\r\n0.0.0.0 youtube.com\r\n" in text
    assert ":: m.youtube.com\r\n" + core.END + "\r\n" in text
    status = core.run(V(p), datetime(2026, 12, 17, 16, 0))
    assert dict(status.items)["Time"] == "31:00 left (until 16:31)"
    assert [r[0] for r in status.rows] == ["youtube.com", "www.youtube.com", "m.youtube.com"]
    core.run(V(p, action=core.UNBLOCK), datetime(2026, 12, 17, 17, 0))
    assert p.read_bytes() == SAMPLE
    assert len(list(tmp_path.glob("hosts.backup-*"))) == 2


def test_lines_it_did_not_write_and_damaged_marks_are_never_touched(tmp_path):
    p = hosts(tmp_path)
    core.run(V(p, action=core.BLOCK, sites="reddit.com"), NOW)
    edited = p.read_bytes().replace(b"0.0.0.0 reddit.com\r\n", b"0.0.0.0 reddit.com\r\n192.168.1.9 nas.lan\r\n")
    p.write_bytes(edited)
    with pytest.raises(InputError, match="was not written by this app"):
        core.run(V(p, action=core.UNBLOCK), NOW)
    assert p.read_bytes() == edited
    p.write_bytes(SAMPLE + (core.START + "\r\n0.0.0.0 x.com\r\n").encode())   # an end mark is missing
    with pytest.raises(InputError, match="damaged"):
        core.run(V(p, action=core.BLOCK, sites="x.com"), NOW)
    assert core.unblock(hosts(tmp_path), NOW) == (False, "No sites are blocked by this app.")


def test_site_names_lists_and_times(tmp_path):
    assert core.sites("https://www.Facebook.com/home\nm.youtube.com, facebook.com", "(only the sites typed above)") == \
        ["facebook.com", "youtube.com"]
    assert len(core.sites("", "Social media")) == 8
    assert core.names_for("daraz.com.pk") == ["daraz.com.pk", "www.daraz.com.pk", "m.daraz.com.pk"]
    assert core.names_for("web.whatsapp.com") == ["web.whatsapp.com"]
    assert core.until_time({"until": "5:30 pm"}, NOW) == datetime(2026, 12, 17, 17, 30)
    assert core.until_time({"minutes": "5"}, datetime(2026, 12, 17, 9, 0)) == datetime(2026, 12, 17, 9, 5)
    for bad, words in (("10.0.0.1", "IP address"), ("microsoft.com", "Windows needs it"), ("not a site", "not a site")):
        with pytest.raises(InputError, match=words):
            core.sites(bad, "(only the sites typed above)")
    with pytest.raises(InputError, match="at most 12 hours"):
        core.until_time({"until": "09:00"}, NOW)      # tomorrow morning is 17.5 hours away
    with pytest.raises(InputError, match="Block for"):
        core.until_time({"minutes": "2"}, NOW)


def test_preview_and_question_show_exactly_what_changes(tmp_path):
    p = hosts(tmp_path, SAMPLE + b"127.0.0.1 youtube.com\r\n")
    res = core.run(V(p, action=core.PREVIEW, sites="youtube.com", minutes="30"), NOW)
    assert p.read_bytes() == SAMPLE + b"127.0.0.1 youtube.com\r\n"
    assert res.text.splitlines()[1] == "# blocked until 2026-12-17 16:01"
    assert "youtube.com (line 4: 127.0.0.1 youtube.com)" in res.note
    q = core.confirm_text(V(p, action=core.BLOCK, sites="youtube.com", minutes="30"), NOW)
    assert "Add these 9 lines" in q and "0.0.0.0 www.youtube.com" in q and "until 16:01" in q
    assert core.confirm_text(V(p, action=core.UNBLOCK), NOW) is None     # nothing of ours to remove


def test_timer_counts_down_and_unblocks_once_when_time_is_up(tmp_path):
    p = hosts(tmp_path)
    core.run(V(p, action=core.BLOCK, sites="tiktok.com", minutes="30"), NOW)   # until 16:01
    flushed = []
    view = core.FocusView(p, auto=True, after_change=lambda: flushed.append(1))
    d = view.render(Tick.at(datetime(2026, 12, 17, 15, 45), mono=1))
    assert d.big == "16:00" and "tiktok.com" in d.sub
    d = view.render(Tick.at(datetime(2026, 12, 17, 16, 1), mono=10))
    assert d.big == "Done" and d.chime and flushed == [1]
    assert p.read_bytes() == SAMPLE
    d = view.render(Tick.at(datetime(2026, 12, 17, 16, 2), mono=20))
    assert d.big == "Not blocking" and not d.chime
