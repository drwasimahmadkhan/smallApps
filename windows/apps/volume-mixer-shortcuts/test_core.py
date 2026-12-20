import base64
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError, Result

core = loader.load(Path(__file__).with_name("core.py"))
Op = core.Op

# what the helper prints: master 50 %, two Chrome tabs at 20 %, Spotify muted and quiet, Windows' own sounds
OUTPUT = ("A\tchrome\t2\r\nA\tspotify\t1\r\nA\tzoom\t0\r\n"
          "M\t0.5\t0\r\nS\t4120\tchrome\t0.2\t0\t1\t0\r\nS\t4188\tchrome\t0.2\t0\t1\t0\r\n"
          "S\t9000\tSpotify\t0.8\t1\t0\t0\r\nS\t0\tSystem sounds\t1\t0\t0\t1\r\n")


def test_changes_are_read_from_plain_words():
    assert core.parse_op("Chrome.exe = 30%") == Op("chrome", set=0.3)
    assert core.parse_op("spotify=mute") == Op("spotify", mute=1)
    assert core.parse_op("Teams = Unmute") == Op("teams", mute=0)
    assert core.parse_op("master = +10") == Op("*master*", delta=0.1)
    assert core.parse_op("vlc = - 5") == Op("vlc", delta=-0.05)
    assert core.parse_op("vlc=toggle").text() == "vlc = toggle mute"
    assert [o.text() for o in core.parse_mix("zoom = 100, chrome = 20\nspotify = mute")] == \
        ["zoom = 100%", "chrome = 20%", "spotify = mute"]
    for bad, words in (("chrome = 150", "at most 100"), ("chrome", "should look like"), ("chrome = +0", "1 to 100"),
                       ("chrome = loud", "valid number"), ("rm -rf / = 5", "not a program name")):
        with pytest.raises(InputError, match=words):
            core.parse_op(bad)


def test_shortcut_lines():
    from smallapps_win import loader as ld
    app = ld.load(Path(__file__).with_name("app.py"))
    keys = core.parse_shortcuts(app.SHORTCUTS)
    assert [k for k, _ in keys] == ["Ctrl+Alt+F9", "Ctrl+Alt+F10", "Ctrl+Alt+F11", "Ctrl+Alt+F12"]
    assert keys[3][1] == [Op("zoom", set=1.0), Op("chrome", set=0.2), Op("spotify", mute=1)]
    with pytest.raises(InputError, match="line 1 and line 2"):
        core.parse_shortcuts("Ctrl+Alt+1: chrome = 10\nalt+ctrl+1: chrome = 20")
    with pytest.raises(InputError, match="Shortcut line 2"):
        core.parse_shortcuts("Ctrl+Alt+1: chrome = 10\nCtrl+C: chrome = 20")
    with pytest.raises(InputError, match="should look like"):
        core.parse_shortcuts("Ctrl+Alt+1 chrome = 10")


def test_script_carries_names_as_data_and_uses_core_audio():
    s = core.script([Op("chrome", set=0.2), Op("*master*", mute=2)])
    blobs = re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)", s)
    job = json.loads(base64.b64decode(blobs[0]))
    assert job == {"ops": [{"app": "chrome", "set": 0.2, "delta": 0.0, "mute": -1},
                           {"app": "*master*", "set": -1.0, "delta": 0.0, "mute": 2}]}
    cs = base64.b64decode(blobs[1]).decode()
    # interface ids from Microsoft's audiopolicy.h / endpointvolume.h / mmdeviceapi.h
    for iid in ("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F", "87CE5498-68D6-44E5-9215-6DA47EF883D8",
                "5CDF2C82-841E-4546-9722-0CF74078229A", "BCDE0395-E52F-467C-8E3D-C4579291692E"):
        assert iid in cs
    assert "InvariantCulture" in cs        # 0.5, never 0,5 on a PC set to another language
    assert "chrome" not in s


def test_report_groups_apps_and_says_what_was_not_found():
    ops = [Op("chrome", set=0.2), Op("spotify", mute=1), Op("zoom", set=1.0)]
    res = core.report(ops, OUTPUT)
    assert res.rows == [["chrome", "20%", "", "playing", 2, "≈10%"],       # 20 % of a 50 % master
                        ["Spotify", "80%", "muted", "quiet", 1, "0% (muted)"],
                        ["System sounds", "100%", "", "quiet", 1, "≈50%"]]
    items = dict(res.items)
    assert items["Changed"] == "2 of 3: chrome = 20%; spotify = mute"
    assert items["Master volume"] == "50%"
    assert "Not playing sound now (or not that name): zoom" in res.note
    with pytest.raises(InputError, match="no playback device"):
        core.parse_output("NODEVICE\r\n")
    with pytest.raises(InputError, match="could not build"):
        core.parse_output("NOCOMPILE\tcsc.exe missing")
    with pytest.raises(InputError, match="did not report"):
        core.parse_output("")


def test_form_inputs_and_shortcuts_window():
    assert core.ops_for({"action": core.SHOW}) == []
    assert core.ops_for({"action": core.MASTER, "level": "40"}) == [Op("*master*", set=0.4)]
    with pytest.raises(InputError, match="Volume"):
        core.ops_for({"action": core.SET, "app": "chrome", "level": "-5"})
    with pytest.raises(InputError, match="program name"):
        core.ops_for({"action": core.MUTE, "app": "  "})

    class Fake:
        def __init__(self, hotkeys):
            self.presses = []

        def start(self):
            return {"Ctrl+Alt+F10": "Ctrl+Alt+F10 is already taken by Windows or another program."}

        def poll(self):
            out, self.presses = self.presses, []
            return out

        def stop(self):
            pass

    applied = []

    def apply(ops):
        applied.append(ops)
        return Result(items=[("Changed", "1 of 1: master = -10%")])
    view = core.ShortcutsView(core.parse_shortcuts("Ctrl+Alt+F9: master = -10\nCtrl+Alt+F10: master = +10"),
                              listener_factory=Fake, apply=apply, threaded=False)
    t = Tick.at(datetime(2026, 12, 17, 20, 0, 5))
    d = view.render(t)
    assert d.big == "1 shortcut ready" and "✗ Ctrl+Alt+F10 is already taken" in d.lines[1]
    view.listener.presses = ["Ctrl+Alt+F9"]
    d = view.render(t)
    assert applied == [[Op("*master*", delta=-0.1)]]
    assert d.lines[-1] == "20:00:05  Ctrl+Alt+F9: 1 of 1: master = -10%"
