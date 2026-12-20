import random
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T0 = datetime(2026, 12, 18, 10, 0)


def tick(s):
    return Tick.at(T0 + timedelta(seconds=s), mono=s)


def test_scoring_worked_by_hand():
    target = "the cat sat on the mat".split()
    s = core.score(target, "the cat sta on the mat", 30)
    # 22 keystrokes (17 letters + 5 spaces) in half a minute: 22 / 5 / 0.5 = 8.8 gross WPM
    assert (s.typed_chars, s.right, s.wrong) == (22, 20, 2)
    assert s.gross == pytest.approx(8.8)
    assert s.net == pytest.approx(6.8)                 # 8.8 - 1 wrong word / 0.5 min
    assert s.accuracy == pytest.approx(100 * 20 / 22)  # 90.9%
    assert s.wrong_words == [("sta", "sat")] and s.words_done == 6
    # 250 right keystrokes in one minute: 50 WPM, as the standard 5-keystroke word gives
    fifty = core.score(["abcd"] * 50, "abcd " * 50, 60)
    assert (fifty.gross, fifty.net, fifty.accuracy) == (50.0, 50.0, 100.0)


def test_time_up_in_the_middle_of_a_word():
    target = "good morning class".split()
    on_track = core.score(target, "good mor", 6)
    assert (on_track.typed_chars, on_track.wrong_words, on_track.words_done) == (8, [], 1)
    off = core.score(target, "good mxr", 6)
    assert off.wrong_words == [("mxr", "morning")] and off.wrong == 1
    skipped = core.score(target, "good class ", 6)           # a skipped word makes the next one wrong
    assert skipped.wrong_words == [("class", "morning")]
    sample = core.run({"show": core.SHOW[1], "own": "good morning class", "typed": "good mornin class",
                       "sample_seconds": "12"})
    it = dict(sample.items)
    assert (it["Wrong words"], it["Accuracy"], it["Gross speed"]) == ("1", "94.4%", "17.0 WPM")
    assert sample.rows == [["mornin", "morning"]]


def test_live_test_runs_and_saves(tmp_path):
    log = tmp_path / "results.csv"
    view = core.make_view({"seconds": "30", "source": core.SOURCES[0], "log": str(log)}, rng=random.Random(7))
    target = view.target
    assert len(target) == 110 and all(w in core.WORDS for w in target)   # 30 s at 200 WPM, plus 10
    d = view.render(tick(0))
    assert d.big == "00:30" and d.lines[0].startswith(f"[{target[0]}]")
    first_ten = " ".join(target[:10]) + " "
    view.text_changed(first_ten[:3], tick(1))                           # the clock starts here
    view.text_changed(first_ten, tick(11))
    d = view.render(tick(11))
    assert d.big == "00:20" and f"[{target[10]}]" in " ".join(d.lines)
    d = view.render(tick(31))                                            # 30 s after the first key
    assert d.tone == "done"
    r = view.result
    expect = len(first_ten) / 5 / 0.5
    assert r.gross == pytest.approx(expect) and d.big == f"{expect:.0f} WPM"
    view.text_changed(first_ten + "more", tick(32))                      # typing after the end is ignored
    assert view.result is r
    row = log.read_text(encoding="utf-8-sig").splitlines()[1].split(",")
    assert row[:3] == ["2026-12-18", "10:00", "30.0"] and row[4] == f"{expect:.1f}"
    view.press("again", tick(40))
    assert view.target == target and view.result is None and view.render(tick(40)).big == "00:30"


def test_results_history(tmp_path):
    log = tmp_path / "results.csv"
    log.write_text("Date,Time,Seconds,Gross WPM,Net WPM,Accuracy %,Wrong words,Text\n"
                   "2026-12-10,09:00,60,32.0,30.0,95.0,2,Common words\n2026-12-12,09:00,60,38.0,36.0,96.0,2,Common words\n"
                   "2026-12-14,09:00,60,44.0,42.0,97.0,2,Common words\nbad,09:00,60,x,1,1,1,x\n", encoding="utf-8")
    r = core.run({"show": core.SHOW[0], "log": str(log)})
    it = dict(r.items)
    assert it["Tests"] == "3"
    assert it["Best net speed"] == "42 WPM on 14 Dec 2026"
    assert it["Average of the last 5"] == "36.0 WPM, accuracy 96.0%"      # (30 + 36 + 42) / 3
    assert r.rows[0][:5] == ["2026-12-14", "09:00", "60", "44.0", "42.0"]
    assert "spreadsheet row 5" in r.note


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="at least 15"):
        core.test_seconds("5")
    with pytest.raises(InputError, match="at least 5 words"):
        app.SPEC["live"]({"seconds": "60", "source": core.SOURCES[2], "own": "too short"})
    with pytest.raises(InputError, match="valid number"):
        core.run({"show": core.SHOW[1], "own": "a b c", "typed": "a b c", "sample_seconds": "1m"})
    with pytest.raises(InputError, match="no results file"):
        core.run({"show": core.SHOW[0], "log": str(tmp_path / "none.csv")})
