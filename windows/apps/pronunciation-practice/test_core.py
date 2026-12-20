import base64
import json
import re
from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

VOICES = ('[{"Name":"Microsoft David Desktop","Culture":"en-US","Gender":"Male","Enabled":true},'
          '{"Name":"Microsoft Zira Desktop","Culture":"en-US","Gender":"Female","Enabled":true},'
          '{"Name":"Microsoft Hazel Desktop","Culture":"en-GB","Gender":"Female","Enabled":true}]')


def test_word_list_spelling_and_plan():
    assert core.words("  schedule \n\nSchedule\nWednesday\n  vegetable  ") == ["schedule", "Wednesday", "vegetable"]
    assert core.spelled("Wed-nesday") == "W, E, D, N, E, S, D, A, Y"
    assert core.plan(["cat", "dog"], True, 2) == ["C, A, T", "cat", "cat", "D, O, G", "dog", "dog"]
    assert core.plan(["cat"], False, 1) == ["cat"]
    # 'schedule' is 8 letters: said twice = 2 x (1 + 8/8) = 4 s, x 1.5 = 6, + 3 s pause + 30 s margin
    assert core.seconds_needed(["schedule"], False, 2, 3, 0) == 39


def test_voices_are_listed_and_picked_by_part_of_the_name():
    voices = core.parse_voices(VOICES)
    assert [x["name"] for x in voices] == ["Microsoft David Desktop", "Microsoft Zira Desktop", "Microsoft Hazel Desktop"]
    assert core.pick_voice(voices, "zira") == "Microsoft Zira Desktop"
    assert core.pick_voice(voices, "en-gb") == "Microsoft Hazel Desktop"
    assert core.pick_voice(voices, "") == ""
    single = core.parse_voices('{"Name":"Microsoft Hina","Culture":"ur-PK","Gender":"Female","Enabled":true}')
    assert single[0]["culture"] == "ur-PK"
    with pytest.raises(InputError, match="matches 3 voices"):
        core.pick_voice(voices, "Microsoft")
    with pytest.raises(InputError, match="No installed voice"):
        core.pick_voice(voices, "Siri")


def test_speech_script_carries_words_safely_and_reads_back():
    script = core.speak_script(["it's", "naïve"], True, 1, 2.5, -3, "Microsoft Zira Desktop")
    assert "naïve" not in script and "it's" not in script
    job = json.loads(base64.b64decode(re.search(r"FromBase64String\('([^']+)'\)", script).group(1)))
    assert job == {"voice": "Microsoft Zira Desktop", "rate": -3, "pause_ms": 2500,
                   "words": [{"say": ["I, T, S", "it's"]}, {"say": ["N, A, Ï, V, E", "naïve"]}]}
    assert core.parse_spoken("SAID\t0\r\nSAID\t1\r\n", 2) == 2
    with pytest.raises(InputError, match="voice"):
        core.parse_spoken("NOVOICE\r\n", 2)
    with pytest.raises(InputError, match="sound output"):
        core.parse_spoken("NOAUDIO", 2)


def test_log_two_rounds_then_progress_orders_what_to_practise(tmp_path):
    log = tmp_path / "log.csv"
    base = {"log": str(log), "action": core.LOG}
    core.run({**base, "words": "schedule\nWednesday\nthorough", "hard": "Schedule\nthorough"}, date(2026, 12, 15))
    res = core.run({**base, "words": "schedule\nthorough\ncomfortable", "hard": "thorough"}, date(2026, 12, 17))
    assert dict(res.items)["Hard this time"] == "1" and dict(res.items)["Said well"] == "2"
    assert log.read_text(encoding="utf-8-sig").splitlines()[:2] == ["Date,Word,Result", "2026-12-15,schedule,hard"]
    prog = core.run({"log": str(log), "action": core.PROGRESS}, date(2026, 12, 18))
    # thorough was hard last time (2 of 2); schedule was hard once in 2; Wednesday (3 days ago) before comfortable
    assert [r[0] for r in prog.rows] == ["thorough", "schedule", "Wednesday", "comfortable"]
    assert [r[3] for r in prog.rows] == ["0%", "50%", "100%", "100%"]
    assert prog.text == "thorough\nschedule"
    assert dict(prog.items)["Rounds logged"] == "2"


def test_bad_input_and_bad_logs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Type the words"):
        core.words("\n  \n")
    with pytest.raises(InputError, match="too long"):
        core.words("x" * 61)
    with pytest.raises(InputError, match="Speed"):
        core.rate("12")
    with pytest.raises(InputError, match="Speed"):
        core.rate("fast")
    log = tmp_path / "log.csv"
    with pytest.raises(InputError, match="not in the word list"):
        core.run({"log": str(log), "action": core.LOG, "words": "cat", "hard": "dgo"}, date(2026, 12, 18))
    assert not log.exists()
    other = tmp_path / "other.csv"
    other.write_text("Name,Amount\nAli,100\n", encoding="utf-8")
    with pytest.raises(InputError, match="not a practice log"):
        core.run({"log": str(other), "action": core.PROGRESS}, date(2026, 12, 18))
    # a word that looks like a spreadsheet formula is stored safely and read back as typed
    core.run({"log": str(log), "action": core.LOG, "words": "=cmd", "hard": ""}, date(2026, 12, 18))
    assert "'=cmd" in log.read_text(encoding="utf-8-sig")
    assert core.read_log(log) == [(date(2026, 12, 18), "=cmd", "good")]
