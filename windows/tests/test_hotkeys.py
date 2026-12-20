"""Tests for smallapps_win.hotkeys (global hotkeys): parsing by hand-checked virtual-key codes, and the listener
thread with a fake Windows backend, so they run on any system."""
import queue

import pytest

from smallapps_win.hotkeys import (ERROR_HOTKEY_ALREADY_REGISTERED, MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, MOD_SHIFT,
                                   MOD_WIN, WM_HOTKEY, HotkeyListener, parse_hotkey, registration_message)
from smallapps_win.spec import InputError


def test_parse_hotkey_gives_windows_codes():
    hk = parse_hotkey(" ctrl + alt + n ")
    assert (hk.mods, hk.vk, hk.text) == (MOD_CONTROL | MOD_ALT, 0x4E, "Ctrl+Alt+N")   # 'N' is VK 0x4E
    hk = parse_hotkey("Shift+Win+F5")
    assert (hk.mods, hk.vk, hk.text) == (MOD_SHIFT | MOD_WIN, 0x74, "Win+Shift+F5")    # F5 is VK 0x74
    assert parse_hotkey("Ctrl+Alt+Num1").vk == 0x61                                     # VK_NUMPAD1
    assert parse_hotkey("Win+Alt+Up").vk == 0x26                                        # VK_UP
    assert parse_hotkey("F13").mods == 0                                                # no program uses F13
    assert parse_hotkey("Ctrl+F5").text == "Ctrl+F5"


def test_parse_hotkey_refuses_with_friendly_messages():
    for bad, words in (("", "Type"), ("Ctrl+Alt", "one main key"), ("Ctrl+Alt+N+M", "one main key"),
                       ("Ctrl+Alt+Banana", "not a key"), ("Ctrl+C", "already used"), ("Alt+F", "already used"),
                       ("N", "on its own"), ("Win+L", "locks"), ("Ctrl+Alt+Delete", "Windows"),
                       ("Ctrl+Ctrl+N", "twice"), ("Ctrl+Alt++", "empty part")):
        with pytest.raises(InputError) as e:
            parse_hotkey(bad)
        assert words in str(e.value), bad


class FakeBackend:
    """Stands in for user32: 'taken' hotkeys fail like Windows does; messages come from a queue."""

    def __init__(self, taken=()):
        self.taken, self.msgs, self.registered = set(taken), queue.Queue(), {}

    def thread_id(self):
        return 7

    def make_queue(self):
        pass

    def register(self, hid, hk):
        if hk.text in self.taken:
            return ERROR_HOTKEY_ALREADY_REGISTERED
        self.registered[hid] = hk.mods | MOD_NOREPEAT
        return 0

    def unregister(self, hid):
        self.registered.pop(hid, None)

    def next_message(self):
        return self.msgs.get(timeout=5)

    def quit(self, tid):
        self.msgs.put(None)


def test_listener_queues_presses_and_reports_taken_hotkeys():
    be = FakeBackend(taken={"Ctrl+Alt+M"})
    keys = [parse_hotkey("Ctrl+Alt+N"), parse_hotkey("Ctrl+Alt+M"), parse_hotkey("Win+Shift+F2")]
    lis = HotkeyListener(keys, backend=be)
    problems = lis.start()
    assert problems == {"Ctrl+Alt+M": "Ctrl+Alt+M is already taken by Windows or another program. "
                                      "Choose another combination."}
    assert lis.registered == ["Ctrl+Alt+N", "Win+Shift+F2"]
    assert be.registered == {1: MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 3: MOD_WIN | MOD_SHIFT | MOD_NOREPEAT}
    for wparam in (3, 1, 2, 99):              # id 2 failed and 99 is not ours: both ignored
        be.msgs.put((WM_HOTKEY, wparam))
    be.msgs.put((0x0100, 1))                  # another message (WM_KEYDOWN) is not a press
    lis.stop()
    assert lis.poll() == ["Win+Shift+F2", "Ctrl+Alt+N"]
    assert lis.poll() == []
    assert be.registered == {} and not lis.running


def test_listener_refuses_duplicates_and_says_windows_only_elsewhere():
    with pytest.raises(InputError):
        HotkeyListener([parse_hotkey("Ctrl+Alt+N"), parse_hotkey("alt+CTRL+n")])
    lis = HotkeyListener([parse_hotkey("Ctrl+Alt+N")], platform="linux")
    assert lis.start() == {"Ctrl+Alt+N": "Global hotkeys work on Windows only."}
    assert not lis.running
    assert "error 5" in registration_message(parse_hotkey("Ctrl+Alt+N"), 5)
