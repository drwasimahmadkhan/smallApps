from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def ap(n, bssid, signal, radio, channel, band=None):
    band_line = f"         Band               : {band}\n" if band else ""
    return (f"    BSSID {n}                 : {bssid}\n         Signal             : {signal}%\n"
            f"         Radio type         : {radio}\n{band_line}         Channel            : {channel}\n"
            "         Bss Load:\n             Connected Stations:        3\n"
            "         Basic rates (Mbps) : 1 2 5.5 11\n         Other rates (Mbps) : 6 9 12 18 24 36 48 54\n")


def net(n, ssid, auth, cipher, *aps):
    return (f"SSID {n} : {ssid}\n    Network type            : Infrastructure\n"
            f"    Authentication          : {auth}\n    Encryption              : {cipher}\n" + "".join(aps) + "\n")


ENGLISH = ("\nInterface name : Wi-Fi\nThere are 5 networks currently visible.\n\n"
           + net(1, "PTCL-BB", "WPA2-Personal", "CCMP", ap(1, "34:6b:5b:11:22:33", 88, "802.11n", 6, "2.4 GHz"),
                 ap(2, "34:6b:5b:11:22:34", 70, "802.11ac", 44, "5 GHz"))
           + net(2, "Nayatel-Home", "WPA3-Personal", "CCMP", ap(1, "aa:bb:cc:00:00:01", 60, "802.11ax", 1, "2.4 GHz"))
           + net(3, "", "Open", "None", ap(1, "aa:bb:cc:00:00:02", 30, "802.11n", 11))
           + net(4, "Zong 4G MiFi", "WPA2-Personal", "CCMP", ap(1, "aa:bb:cc:00:00:03", 40, "802.11n", 3))
           + net(5, "StormFiber", "WPA2-Personal", "CCMP", ap(1, "aa:bb:cc:00:00:04", 50, "802.11ac", 36)))

GERMAN = """
Schnittstellenname : WLAN
Momentan sind 1 Netzwerke sichtbar.

SSID 1 : FRITZ!Box 7590
    Netzwerktyp             : Infrastruktur
    Authentifizierung       : WPA2-Personal
    Verschlüsselung         : CCMP
    BSSID 1                 : 3c:a6:2f:01:02:03
         Signal             : 76%
         Funktyp            : 802.11ac
         Kanal              : 100
         Basisraten (MBit/s) : 6 12 24
         Andere Raten (MBit/s) : 9 18 36 48 54
"""


def fake(text):
    calls = []

    def runner(args):
        calls.append(args)
        return 0, text
    runner.calls = calls
    return runner


def test_nearby_networks_and_channel_advice_by_hand():
    r = fake(ENGLISH)
    res = core.run({"mine": "PTCL-BB"}, r)
    assert r.calls == [["netsh", "wlan", "show", "networks", "mode=bssid"]]
    items = dict(res.items)
    assert items["Networks nearby"] == "5 (6 access points)"
    assert items["Strongest"] == "PTCL-BB at 88% (-56 dBm)"                 # 88 / 2 - 100
    assert items["Your network"] == "88% (Excellent), channel 6, 2.4 GHz"
    # others on 2.4 GHz: ch1 60%, ch3 40%, ch11 30%. Channel 1 = 0.6 + 0.4*3/5 = 0.84,
    # channel 6 = 0.4*2/5 = 0.16, channel 11 = 0.3 -> 6, where only the ch3 network overlaps
    assert items["Best 2.4 GHz channel"] == "6 (1 other network nearby on it)"
    assert items["Best 5 GHz channel"] == "40 (no other network on it)"     # 36 is taken by StormFiber
    assert res.rows[0] == ["PTCL-BB  ← yours", "88%", "-56 dBm", "Excellent", "2.4 GHz", "6", "802.11n",
                           "WPA2-Personal / CCMP", "2"]
    assert res.rows[-1] == ["(hidden network)", "30%", "-85 dBm", "Weak", "2.4 GHz", "11", "802.11n",
                            "Open / None (no password)", "1"]
    assert [r[0] for r in res.rows] == ["PTCL-BB  ← yours", "Nayatel-Home", "StormFiber", "Zong 4G MiFi",
                                        "(hidden network)"]


def test_without_own_name_filters_and_each_access_point():
    res = core.run({}, fake(ENGLISH))
    # now PTCL-BB on channel 6 (88%) counts too: 6 = 0.16 + 0.88 = 1.04, 1 = 0.84, 11 = 0.30 -> 11
    assert dict(res.items)["Best 2.4 GHz channel"] == "11 (1 other network nearby on it)"
    five = core.run({"band": core.B5, "min_signal": "55"}, fake(ENGLISH))
    assert [(r[0], r[1], r[5]) for r in five.rows] == [("PTCL-BB", "70%", "44")]
    each = core.run({"per_ap": True, "sort": core.BY_CHANNEL}, fake(ENGLISH))
    assert [r[5] for r in each.rows] == ["1", "3", "6", "11", "36", "44"]
    assert each.columns[-1] == "BSSID" and each.rows[-1][-1] == "34:6b:5b:11:22:34"
    assert core.dbm(100) == -50 and core.dbm(0) == -100


def test_german_windows_without_band_lines():
    res = core.run({"mine": "Not Here"}, fake(GERMAN))
    assert res.rows == [["FRITZ!Box 7590", "76%", "-62 dBm", "Good", "5 GHz", "100", "802.11ac",
                         "WPA2-Personal / CCMP", "1"]]
    assert dict(res.items)["Your network"] == '"Not Here" was not found nearby (names are case-sensitive)'
    assert dict(res.items)["Best 2.4 GHz channel"] == "1 (no other network on it)"
    assert core.band_of(13) == "2.4 GHz" and core.band_of(None) == "?" and core.band_of(5, "6 GHz") == "6 GHz"


def test_problems_are_explained_kindly():
    with pytest.raises(InputError, match="location permission"):
        core.run({}, fake("Network shell commands need location permission to access WLAN information. "
                          "ms-settings:privacy-location"))
    with pytest.raises(InputError, match="No Wi-Fi networks were found"):
        core.run({}, fake("The wireless local area network interface is powered down and doesn't support the "
                          "requested operation."))
    r = fake(ENGLISH)
    with pytest.raises(InputError, match="valid number"):
        core.run({"min_signal": "strong"}, r)
    with pytest.raises(InputError, match="at most 100"):
        core.run({"min_signal": "150"}, r)
    assert r.calls == []
    with pytest.raises(InputError, match="at most 32 characters"):
        core.run({"mine": "x" * 40}, r)
    with pytest.raises(InputError, match="band"):
        core.run({"band": "60 GHz"}, r)
