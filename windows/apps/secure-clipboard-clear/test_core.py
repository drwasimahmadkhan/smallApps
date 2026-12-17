from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
T0 = datetime(2026, 12, 17, 9, 0, 0)


def s(n):
    return T0 + timedelta(seconds=n)


def test_timeout_forms():
    assert core.timeout("30") == 30
    assert core.timeout("2m") == 120
    assert core.timeout("1:30") == 90
    assert core.timeout("1m 30s") == 90
    assert core.nice(90) == "1 min 30 s" and core.nice(30) == "30 seconds"


def test_clears_after_the_time_and_restarts_on_a_new_copy():
    c = core.Clearer(30)
    assert c.step(5, s(0), "text") is False        # something was copied at 0 s
    assert c.step(5, s(29), "text") is False
    assert c.seconds_left(s(29)) == 1.0
    assert c.step(5, s(30), "text") is True        # 30 s with the same contents: clear
    c.cleared(6, s(30))                            # the app's own EmptyClipboard is change no. 6
    assert c.step(6, s(100), "") is False and c.cleared_count == 1
    assert c.step(7, s(110), "text") is False      # copied again at 110 s
    assert c.step(8, s(130), "text") is False      # and again at 130 s: the time starts over
    assert c.step(8, s(159), "text") is False
    assert c.step(8, s(160), "text") is True


def test_only_things_that_look_secret():
    assert core.secret_kind("Tr0ub4dor&3") == "a password-like text"
    assert core.secret_kind("sk-" + "a1B2" * 6) == "an access key or token"
    assert core.secret_kind("ghp_" + "x" * 36) == "an access key or token"
    assert core.secret_kind("-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk=\n") == "an access key or token"
    assert core.secret_kind("42201-1234567-1") == "a CNIC number"
    assert core.secret_kind("4111 1111 1111 1111") == "a card number"     # the standard Visa test number
    assert core.secret_kind("483920") == "a one-time code"
    # left alone: ordinary words, a sentence, a phone number, a link, an e-mail, a failed card checksum
    for text in ("correcthorsebatterystaple", "See you at 5 pm", "03001234567", "https://Example.com/a1",
                 "Ahmed.Khan@gmail.com", "4111 1111 1111 1112", ""):
        assert core.secret_kind(text) == "", text
    assert core.luhn_ok("79927398713") and not core.luhn_ok("79927398710")   # textbook Luhn example


def test_windows_copies_are_warned_about():
    assert core.registry_flag(1) is True and core.registry_flag(0) is False and core.registry_flag(None) is None
    w = core.history_warning(True, None)
    assert w.startswith("Windows clipboard history (Win+V) is on")
    assert "cloud clipboard is on" in core.history_warning(False, True)
    assert core.history_warning(False, False) == ""
    st = core.status({"running": True, "clearer": core.Clearer(60), "only_secrets": True}, T0, "")
    assert dict(st.items)["Clears after"] == "1 min (secrets only)"


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="5 seconds to 60 minutes"):
        core.timeout("3")
    with pytest.raises(InputError, match="5 seconds to 60 minutes"):
        core.timeout("90m")
    with pytest.raises(InputError, match="valid number"):
        core.timeout("soon")
    with pytest.raises(InputError, match="valid number"):
        core.timeout("2h")
    with pytest.raises(InputError, match="Type how long"):
        core.timeout("  ")
