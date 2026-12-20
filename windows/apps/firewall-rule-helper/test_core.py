import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

GAME = r"C:\Program Files\Game Studio\game.exe"


class FakeFirewall:
    def __init__(self, rules=None, profiles=None, code=0, err=""):
        self.rules = rules or []
        self.profiles = profiles or {"Domain": "True", "Private": "True", "Public": "True"}
        self.scripts = []
        self.code, self.err = code, err
        self.files = {GAME.lower(), r"c:\windows\system32\notepad.exe", r"c:\users\ali\o'brien’s app\x.exe"}

    def state_json(self):
        return json.dumps({"Rules": self.rules if len(self.rules) != 1 else self.rules[0],
                           "Profiles": [{"Profile": k, "Enabled": v} for k, v in self.profiles.items()]})

    def powershell(self, script):
        self.scripts.append(script)
        if self.code:
            return self.code, self.err
        if "New-NetFirewallRule" in script:
            for d in ("Outbound", "Inbound"):
                if f"-Direction {d}" in script:
                    self.rules.append({"Name": f"{{id-{len(self.rules)}}}", "DisplayName": f"Block {d}",
                                       "Direction": d, "Action": "Block", "Enabled": "True", "Program": GAME})
        if "Remove-NetFirewallRule" in script:
            self.rules = [r for r in self.rules if f"'{r['Name']}'" not in script]
        return 0, ""

    def exists(self, p):
        return p.lower() in self.files


def test_block_both_ways_builds_quoted_script_and_reads_back():
    fw = FakeFirewall()
    res = core.run({"action": core.BLOCK, "program": f'"{GAME}"', "direction": core.BOTH}, fw, "2026-12-17")
    script = fw.scripts[0]
    assert script.count("New-NetFirewallRule") == 2
    assert "-Direction Outbound -Program 'C:\\Program Files\\Game Studio\\game.exe' -Action Block -Profile Any" in script
    assert "-Group 'smallApps Firewall Rule Helper'" in script
    items = dict(res.items)
    assert items["Blocked"] == "Inbound, Outbound"
    assert items["Rules for it"] == "2"


def test_every_powershell_quote_is_doubled_so_a_path_cannot_break_out():
    assert core.ps_quote("O'Brien") == "'O''Brien'"
    assert core.ps_quote("a\u2019b") == "'a\u2019\u2019b'"       # PowerShell also ends strings at ’
    script = core.block_script(r"C:\Users\Ali\O'Brien’s App\x.exe", ["Outbound"], "2026-12-17")
    assert "-Program 'C:\\Users\\Ali\\O''Brien’’s App\\x.exe'" in script


def test_already_blocked_adds_nothing_and_unblock_removes_only_its_rules():
    rules = [{"Name": "{aaa-1}", "DisplayName": "Block game.exe (outgoing) - smallApps", "Direction": "Outbound",
              "Action": "Block", "Enabled": "True", "Program": GAME},
             {"Name": "{bbb-2}", "DisplayName": "Block other.exe (outgoing) - smallApps", "Direction": "Outbound",
              "Action": "Block", "Enabled": "True", "Program": r"C:\Other\other.exe"}]
    fw = FakeFirewall(rules=rules)
    res = core.run({"action": core.BLOCK, "program": GAME.upper(), "direction": core.OUT}, fw, "2026-12-17")
    assert fw.scripts == [] and dict(res.items)["Blocked"] == "already, nothing added"
    res = core.run({"action": core.UNBLOCK, "program": GAME}, fw, "2026-12-17")
    assert fw.scripts == ["$ErrorActionPreference = 'Stop'; Remove-NetFirewallRule -Name '{aaa-1}'"]
    assert dict(res.items)["Removed"] == "1 rule(s)"
    assert [r["Name"] for r in fw.rules] == ["{bbb-2}"]


def test_list_dry_run_and_firewall_off_warning():
    fw = FakeFirewall(profiles={"Domain": "True", "Private": "True", "Public": "False"})
    res = core.run({"action": core.LIST}, fw, "2026-12-17")
    assert dict(res.items)["Firewall"] == "OFF for some networks"
    assert "OFF for the Public network profile" in res.note
    res = core.run({"action": core.BLOCK, "program": GAME, "direction": core.IN, "dry_run": True}, fw, "2026-12-17")
    assert fw.scripts == [] and dict(res.items)["Would"] == "add inbound block rule(s)"
    q = core.describe({"action": core.BLOCK, "program": r"C:\Windows\System32\notepad.exe", "direction": core.OUT},
                      [], fw.exists)
    assert "part of Windows" in q and "administrator" in q


@pytest.mark.parametrize("bad", ["", "game.exe", r"C:\Program Files\Game Studio\*.exe", r"C:\Games\setup.lnk",
                                 r"C:\Windows\System32\svchost.exe", r"C:\Missing\app.exe", "\\\\?",
                                 r"C:\Program Files\WindowsApps\Spotify_1.2\Spotify.exe"])
def test_bad_programs_are_refused(bad):
    with pytest.raises(InputError):
        core.run({"action": core.BLOCK, "program": bad, "direction": core.BOTH}, FakeFirewall(), "2026-12-17")


def test_store_apps_and_admin_error_are_explained():
    store = r"C:\Program Files\WindowsApps\Spotify_1.2\Spotify.exe"
    with pytest.raises(InputError, match="Microsoft Store app"):
        core.check_program(store, lambda p: True)
    fw = FakeFirewall(code=1, err="New-NetFirewallRule : Access is denied.\n CategoryInfo : PermissionDenied")
    with pytest.raises(InputError, match="administrator"):
        core.run({"action": core.BLOCK, "program": GAME, "direction": core.BOTH}, fw, "2026-12-17")
