import json
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def tick(s):
    return Tick.at(datetime(2026, 12, 18, 16, 0), mono=s)


def test_lessons_only_use_keys_learnt_so_far():
    allowed = set(" ")
    for n in range(1, 9):
        allowed |= set(core.LESSONS[n - 1][1])
        lines = core.lesson_lines(n)
        assert len(lines) == 6 and all(len(ln) <= core.LINE_WIDTH for ln in lines)
        assert set("".join(lines)) <= allowed, n
        assert set(core.LESSONS[n - 1][1]) & set(lines[0])        # the first line drills the new keys
    assert core.lesson_lines(1) == core.lesson_lines(1)            # the same lines every time
    assert set("".join(core.lesson_lines(1))) <= set("asdf ")
    assert any(ch.isupper() for ch in "".join(core.lesson_lines(9)))
    assert any(ch.isdigit() for ch in "".join(core.lesson_lines(10)))
    words = " ".join(core.lesson_lines(4, 20)).split()
    assert "idea" in words and "side" in words                    # real words from e, i and the home row


def test_line_score_worked_by_hand():
    s = core.score_line("sad dad add", "sad dda add", 6)
    # sad: 3 right, space; dda for dad: d right, d/a and a/d wrong; space; add: 3 right -> 9 right, 2 wrong
    assert (s.right, s.wrong) == (9, 2)
    assert s.accuracy == pytest.approx(900 / 11)                  # 81.8%
    assert s.wpm == pytest.approx(11 / 5 / 0.1)                   # 11 keystrokes in 6 s = 22 WPM
    assert s.missed == {"a": 1, "d": 1}
    short = core.score_line("flask glass", "flas", 3)             # a missing letter and a missing word are wrong
    assert (short.right, short.wrong) == (4, 6)


def test_live_lesson_scores_lines_and_saves_progress():
    view = core.make_view({"lesson": core.LESSON_NAMES[0], "goal": "90", "count": "3"})
    view.restore(None, from_form=True)
    d = view.render(tick(0))
    assert d.big == view.lines[0] and d.sub.startswith("Lesson 1 of 12: Home row: left hand · line 1 of 3")
    assert view.press("next", tick(0)).startswith("Pass this lesson first")
    for i, line in enumerate(view.lines):
        view.text_changed(line[:2], tick(10 * i))
        typed = line if i else line[:-1] + ("s" if line[-1] != "s" else "a")   # one wrong key in the first line
        view.text_changed(typed + "\n", tick(10 * i + 6))
    d = view.render(tick(40))
    right = sum(len(ln.replace(" ", "")) + ln.count(" ") for ln in view.lines) - 1
    total = right + 1
    assert view.total().accuracy == pytest.approx(100 * right / total)
    assert d.big.startswith(f"{100 * right / total:.0f}%") and d.tone == "done"
    saved = view.state()
    assert saved["best"]["1"][0] == round(100 * right / total, 1)
    assert view.press("next", tick(41)) is None and view.n == 2
    saved = view.state()
    again = core.make_view({"lesson": core.LESSON_NAMES[0], "goal": "90", "count": "3"})
    again.restore(json.loads(json.dumps(saved)), from_form=False)
    assert again.n == 2 and again.unlocked() == 2


def test_progress_table(tmp_path):
    p = tmp_path / "progress.json"
    p.write_text(json.dumps({"lesson": 3, "best": {"1": [97.5, 21.0], "2": [88.0, 18.4], "99": [1, 1], "x": "bad"}}),
                 encoding="utf-8")
    r = core.overview({"show": core.SHOW[0], "goal": "92"}, p)
    assert r.rows[0] == [1, "Home row: left hand", "a s d f", "97.5%", "21", "yes"]
    assert r.rows[1][3:] == ["88.0%", "18", "not yet"]
    assert r.rows[8][2] == "A to Z" and r.rows[2][3:] == ["-", "-", "-"]
    assert dict(r.items)["Lessons passed"] == "1 of 12"
    assert dict(r.items)["Last lesson opened"] == core.LESSON_NAMES[2]
    sheet = core.overview({"show": core.SHOW[1], "lesson": core.LESSON_NAMES[3], "count": "4"}, p)
    assert sheet.text.splitlines() == core.lesson_lines(4, 4)


def test_bad_settings_are_refused(tmp_path):
    with pytest.raises(InputError, match="at least 50"):
        core.accuracy_goal("20")
    with pytest.raises(InputError, match="at most 12"):
        core.lesson_number("13")
    with pytest.raises(InputError, match="valid number for Lines per lesson"):
        app.SPEC["live"]({"lesson": core.LESSON_NAMES[0], "goal": "92", "count": "six"})
    broken = tmp_path / "progress.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(InputError, match="could not be read"):
        core.overview({"show": core.SHOW[0]}, broken)
