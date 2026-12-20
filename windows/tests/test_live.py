"""Tests for smallapps_win.live, the base of the apps whose window updates by itself."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import (Display, LiveView, Stopwatch, Tick, app_data_dir, check_display, chime, clock,
                                countdown, crossed, load_json, make_view, parse_date_time, parse_time_of_day,
                                save_json)
from smallapps_win.spec import InputError, defaults

ROOT = Path(__file__).resolve().parents[2]
LIVE_APPS = [p for p in sorted((ROOT / "windows" / "apps").iterdir())
             if p.is_dir() and loader.load(p / "app.py").SPEC.get("live")]


def test_stopwatch_pauses_and_resumes():
    sw = Stopwatch()
    assert sw.elapsed(100) == 0 and not sw.running
    sw.start(100)
    sw.start(150)                       # a second Start does not restart the count
    assert sw.elapsed(160) == 60
    sw.pause(160)
    assert sw.elapsed(1000) == 60 and not sw.running
    sw.start(1000)
    assert sw.elapsed(1030.5) == 90.5
    assert sw.elapsed(900) == 60        # a clock reading from before the start never counts backwards
    sw.reset()
    assert sw.elapsed(2000) == 0


def test_clock_and_countdown_text():
    assert clock(0) == "00:00"
    assert clock(59.9) == "00:59"
    assert clock(3600) == "1:00:00"
    assert clock(-75) == "-01:15"
    assert clock(100 * 3600 + 61) == "100:01:01"
    assert countdown(0.4) == "00:01"    # rounds up: 00:00 only when the time is really up
    assert countdown(60) == "01:00"
    assert countdown(0) == "00:00" and countdown(-0.5) == "00:00"
    assert countdown(-61) == "+01:01"
    assert crossed(61, 60, 60) and not crossed(60, 59, 60) and not crossed(59, 58, 60)


def test_typed_times_and_dates():
    assert parse_time_of_day("7:05 pm", "x") == (19, 5)
    assert parse_time_of_day("12 am", "x") == (0, 0)
    assert parse_time_of_day("23.30", "x") == (23, 30)
    assert parse_date_time("31-12-2026 6:00 pm", "x") == datetime(2026, 12, 31, 18, 0)
    assert parse_date_time("2026-01-05 07:00", "x") == datetime(2026, 1, 5, 7, 0)
    assert parse_date_time("5 Jan 2026", "x", need_time=False) == datetime(2026, 1, 5)
    for bad in ("", "7", "13 pm", "24:00", "7:60"):
        with pytest.raises(InputError):
            parse_time_of_day(bad, "Start")
    for bad in ("2026-02-30 10:00", "31-12-2026", "next week", "1800-01-01 10:00"):
        with pytest.raises(InputError):
            parse_date_time(bad, "Event")


def test_app_data_folder_per_platform(tmp_path):
    assert app_data_dir("sticky-notes", env={"APPDATA": r"C:\Users\a\AppData\Roaming"}, platform="win32") == \
        Path(r"C:\Users\a\AppData\Roaming") / "smallApps" / "sticky-notes"
    assert app_data_dir("alarm-clock", env={}, platform="linux", home=tmp_path) == \
        tmp_path / ".local" / "share" / "smallApps" / "alarm-clock"
    assert app_data_dir("alarm-clock", env={"XDG_DATA_HOME": str(tmp_path)}, platform="linux") == \
        tmp_path / "smallApps" / "alarm-clock"
    assert app_data_dir("x", env={}, platform="darwin", home=tmp_path).parent.parent.name == "Application Support"
    with pytest.raises(ValueError):
        app_data_dir("../evil", env={}, platform="linux", home=tmp_path)


def test_state_is_saved_atomically_and_broken_files_are_kept(tmp_path):
    p = tmp_path / "app" / "notes.json"
    assert load_json(p, {"empty": True}) == ({"empty": True}, "")
    save_json(p, {"notes": ["Chai at 4", "ﺳﻼﻡ"]})
    save_json(p, {"notes": ["Chai at 5"]})
    assert load_json(p) == ({"notes": ["Chai at 5"]}, "")
    assert sorted(f.name for f in p.parent.iterdir()) == ["notes.json"]      # no temporary file left behind
    p.write_text("{half a file", encoding="utf-8")
    data, warning = load_json(p, [])
    assert data == [] and "notes.broken.json" in warning
    assert (p.parent / "notes.broken.json").read_text(encoding="utf-8") == "{half a file"
    assert not p.exists()
    blocker = tmp_path / "file-not-folder"
    blocker.write_text("x")
    with pytest.raises(InputError, match="Cannot write"):
        save_json(blocker / "state.json", {})


def test_chime_is_silent_off_windows_and_displays_are_checked():
    assert chime("alert", platform="linux") is False
    assert check_display(Display(big="05:00", tone="warn")).tone == "warn"
    with pytest.raises(ValueError):
        check_display(Display(tone="purple"))
    with pytest.raises(ValueError):
        make_view({"slug": "x", "live": lambda v: "not a view"}, {})
    t = Tick.at(datetime(2026, 12, 17, 14, 0))
    assert t.utc.hour == 9 and t.local.hour == 14


@pytest.mark.parametrize("app_dir", LIVE_APPS, ids=[p.name for p in LIVE_APPS])
def test_live_apps_make_a_view_or_a_friendly_message(app_dir):
    spec = loader.load(app_dir / "app.py").SPEC
    try:
        view = make_view(spec, defaults(spec))
    except InputError as e:
        assert spec.get("start") != "live", "an app that opens in its live window must work with its defaults"
        assert str(e)
        return
    assert isinstance(view, LiveView)
    view.restore(None, from_form=False)
    t = Tick.at(datetime(2026, 12, 17, 14, 0), mono=10.0)
    for bid, _ in view.buttons:
        if not view.confirm(bid):
            view.press(bid, t)
    d = check_display(view.render(t))
    assert d.big
    json.dumps(view.state())


def test_live_windows_build_and_close(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from smallapps_win.live import LiveWindow
    try:
        root.withdraw()
        for app_dir in LIVE_APPS:
            spec = loader.load(app_dir / "app.py").SPEC
            try:
                view = make_view(spec, defaults(spec))
            except InputError:
                continue
            top = tk.Toplevel(root)
            w = LiveWindow(top, spec, view, from_form=False)
            root.update_idletasks()
            w.close()
    finally:
        root.destroy()
