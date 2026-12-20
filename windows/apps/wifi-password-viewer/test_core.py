import csv
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

LIST_EN = """
Profiles on interface Wi-Fi:

Group policy profiles (read only)
---------------------------------
    <None>

User profiles
-------------
    All User Profile     : HomeWiFi
    All User Profile     : Cafe Guest
    All User Profile     : Office
    All User Profile     : OldRouter
    All User Profile     : Neighbour
    Current User Profile : Lahore@Home
"""


def profile_en(name, auth, cipher, key_line):
    return f"""
Profile {name} on interface Wi-Fi:
=======================================================================

Applied: All User Profile

Profile information
-------------------
    Version                : 1
    Type                   : Wireless LAN
    Name                   : {name}
    Control options        :
        Connection mode    : Connect automatically
        Network broadcast  : Connect only if this network is broadcasting

Connectivity settings
---------------------
    Number of SSIDs        : 1
    SSID name              : "{name}"
    Network type           : Infrastructure
    Radio type             : [ Any Radio Type ]

Security settings
-----------------
    Authentication         : {auth}
    Cipher                 : {cipher}
    Security key           : {'Present' if key_line is not None else 'Absent'}
{key_line or ''}
Cost settings
-------------
    Cost                   : Unrestricted
    Congested              : No
"""


EN = {  # name: (auth, cipher, password or None, Windows reveals it)
    "HomeWiFi": ("WPA2-Personal", "CCMP", "03001234567", True),
    "Cafe Guest": ("Open", "None", None, True),
    "Office": ("WPA2-Enterprise", "CCMP", None, True),
    "OldRouter": ("WEP", "WEP", "12345", True),
    "Neighbour": ("WPA-Personal", "TKIP", "x", False),          # Windows did not reveal it (not administrator)
    "Lahore@Home": ("WPA3-Personal", "GCMP-256", "Lahore@2024", True),
}

LIST_DE = """
Profile auf Schnittstelle WLAN:

Gruppenrichtlinienprofile (schreibgeschützt)
---------------------------------
    <Kein>

Benutzerprofile
---------------
    Profil für alle Benutzer : FRITZ!Box 7530
"""
DE_PLAIN = """
Profil FRITZ!Box 7530 auf Schnittstelle WLAN:
=======================================================================

Angewendet: Profil für alle Benutzer

Profilinformationen
-------------------
    Version                : 1
    Typ                    : Drahtlos-LAN
    Name                   : FRITZ!Box 7530

Konnektivitätseinstellungen
---------------------
    Anzahl von SSIDs       : 1
    SSID-Name              : "FRITZ!Box 7530"
    Netzwerktyp            : Infrastruktur

Sicherheitseinstellungen
-----------------
    Authentifizierung      : WPA2-Personal
    Verschlüsselung        : CCMP
    Sicherheitsschlüssel   : Vorhanden

Kosteneinstellungen
-------------
    Kosten                 : Uneingeschränkt
"""
DE_CLEAR = DE_PLAIN.replace("Vorhanden\n", "Vorhanden\n    Schlüsselinhalt        : sehrGeheim2024!\n")


class FakeNetsh:
    def __init__(self, listing, profiles):
        self.listing, self.profiles, self.calls = listing, profiles, []

    def __call__(self, args):
        self.calls.append(args)
        if args == core.list_args():
            return 0, self.listing
        name = args[4][len("name="):]
        if name not in self.profiles:
            return 1, f'Profile "{name}" is not found on the system.'
        plain, clear = self.profiles[name]
        return 0, clear if args[-1] == "key=clear" else plain


def english():
    profiles = {}
    for name, (auth, cipher, key, revealed) in EN.items():
        if key is None:
            plain = clear = profile_en(name, auth, cipher, None)
        else:
            plain = profile_en(name, auth, cipher, "")
            clear = profile_en(name, auth, cipher, f"    Key Content            : {key}") if revealed else plain
        profiles[name] = (plain, clear)
    return FakeNetsh(LIST_EN, profiles)


def by_name(res):
    return {r[0]: r for r in res.rows}


def test_english_networks_security_and_advice():
    fake = english()
    res = core.run({"show": False}, fake)
    rows = by_name(res)
    assert list(rows) == ["HomeWiFi", "Cafe Guest", "Office", "OldRouter", "Neighbour", "Lahore@Home"]
    assert rows["HomeWiFi"][1:] == ["WPA2-Personal / CCMP", "hidden (11 characters) - tick 'Show passwords'",
                                    "Looks like a phone number, which neighbours can guess"]
    assert rows["Cafe Guest"][2:] == ["none (open network)",
                                      "No password: anyone nearby can join and see unencrypted traffic"]
    assert rows["Office"][2].startswith("none: this network signs in with a username") and rows["Office"][3] == "OK"
    assert rows["OldRouter"][3] == "WEP can be cracked in minutes: switch the router to WPA2 or WPA3"
    assert rows["Neighbour"][2] == "not shown by Windows: run the app as administrator"
    assert rows["Neighbour"][3] == "Old WPA/TKIP security: switch the router to WPA2-AES or WPA3"
    assert rows["Lahore@Home"][3] == "Short: 12 or more characters is safer"        # 11 characters
    items = dict(res.items)
    assert items["Saved networks"] == "6" and items["Needing attention"] == "5" and items["Passwords"] == "hidden"
    assert "1 password(s) need administrator rights" in res.note
    assert ["netsh", "wlan", "show", "profile", "name=Cafe Guest", "key=clear"] in fake.calls


def test_german_windows_and_shown_passwords():
    fake = FakeNetsh(LIST_DE, {"FRITZ!Box 7530": (DE_PLAIN, DE_CLEAR)})
    res = core.run({"show": True}, fake)
    assert res.rows == [["FRITZ!Box 7530", "WPA2-Personal / CCMP", "sehrGeheim2024!", "OK"]]
    assert core.parse_profiles(LIST_DE) == ["FRITZ!Box 7530"]
    # the console code page (cp850 here) is decoded so umlauts survive
    assert core.decode_console("Profil für alle Benutzer".encode("cp850")) == "Profil für alle Benutzer"
    assert core.decode_console(b"\xff\xfe" + "WLAN".encode("utf-16-le")) == "WLAN"


def test_filter_and_save_never_replace(tmp_path):
    out = tmp_path / "wifi.csv"
    out.write_text("keep me", encoding="utf-8")
    res = core.run({"filter": "  home ", "save": str(out)}, english())
    assert [r[0] for r in res.rows] == ["HomeWiFi", "Lahore@Home"]
    saved = tmp_path / "wifi (2).csv"
    assert dict(res.items)["Saved to"] == f"{saved} (passwords hidden)"
    assert out.read_text(encoding="utf-8") == "keep me"
    rows = list(csv.reader(saved.read_text(encoding="utf-8-sig").splitlines()))
    assert rows[1][2].startswith("hidden (11 characters)")           # not shown, so not written either
    shown = core.run({"filter": "lahore", "show": True, "save": str(tmp_path / "shown.csv")}, english())
    assert list(csv.reader((tmp_path / "shown.csv").read_text(encoding="utf-8-sig").splitlines()))[1][2] == "Lahore@2024"
    assert dict(shown.items)["Saved to"] == str(tmp_path / "shown.csv")


def test_problems_are_explained_kindly(tmp_path):
    none = FakeNetsh("There is no wireless interface on the system.\n", {})
    with pytest.raises(InputError, match="no saved Wi-Fi networks.*no wireless interface"):
        core.run({}, none)
    with pytest.raises(InputError, match='No saved Wi-Fi network has "starbucks"'):
        core.run({"filter": "Starbucks"}, english())
    with pytest.raises(InputError, match="Folder not found"):
        core.run({"save": str(tmp_path / "nope" / "x.csv")}, english())
    with pytest.raises(InputError, match="too long"):
        core.run({"filter": "x" * 80}, english())
    broken = FakeNetsh(LIST_DE, {})                                  # the profile cannot be read back
    res = core.run({}, broken)
    assert res.rows[0][2] == "could not be read"
