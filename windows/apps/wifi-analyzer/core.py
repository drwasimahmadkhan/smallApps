"""Wi-Fi Analyzer core: nearby Wi-Fi networks with signal strength, channel and band, and the least crowded
channel to set on your own router.

It reads Windows' `netsh wlan show networks mode=bssid`. The labels in that output are translated into the
Windows language, so lines are recognised by their shape where possible: "SSID n :" and "BSSID n :" are the
same in every language, the signal is the value ending in %, the radio type starts with 802.11, the band ends
in GHz, and the channel is the first whole number after the signal. Windows' signal quality is linear in
dBm: 0% = -100 dBm and 100% = -50 dBm (Microsoft's WLAN_ASSOCIATION_ATTRIBUTES documentation).
"""
from __future__ import annotations

import codecs
import re

from smallapps_win.spec import Result, fail, number

ALL, B24, B5, B6 = "All bands", "2.4 GHz only", "5 GHz only", "6 GHz only"
BANDS = [ALL, B24, B5, B6]
BY_SIGNAL, BY_CHANNEL, BY_NAME = "Signal (strongest first)", "Channel", "Name"
SORTS = [BY_SIGNAL, BY_CHANNEL, BY_NAME]
CHANNEL_LABELS = {"channel", "kanal", "canal", "canale", "kanaal", "канал", "kanava"}
CANDIDATES_24 = [1, 6, 11]
CANDIDATES_5 = [36, 40, 44, 48, 149, 153, 157, 161]

_PAIR = re.compile(r"^\s+(\S.*?)\s+:\s?(.*?)\s*$")
_SSID = re.compile(r"^SSID\s+\d+\s*:\s?(.*?)\s*$")
_BSSID = re.compile(r"^\s+BSSID\s+\d+\s*:\s*([0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5})\s*$")


def scan_args() -> list[str]:
    return ["netsh", "wlan", "show", "networks", "mode=bssid"]


def decode_console(raw: bytes) -> str:
    if raw[:2] == codecs.BOM_UTF16_LE:
        return raw[2:].decode("utf-16-le", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    for enc in ("oem", "cp850"):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("cp437", errors="replace")


def band_of(channel: int | None, band_text: str = "") -> str:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*GHz", band_text or "")
    if m:
        return m[1].replace(",", ".") + " GHz"
    if channel is None:
        return "?"
    if 1 <= channel <= 14:
        return "2.4 GHz"
    if 32 <= channel <= 177:
        return "5 GHz"
    return "?"


def dbm(quality: int) -> int:
    return round(quality / 2 - 100)


def grade(quality: int) -> str:
    return "Excellent" if quality >= 80 else "Good" if quality >= 60 else "Fair" if quality >= 40 else "Weak"


def parse(text: str) -> list[dict]:
    """One dict per access point (BSSID): ssid, auth, cipher, bssid, signal, radio, band, channel."""
    aps: list[dict] = []
    net: dict | None = None
    ap: dict | None = None
    for line in str(text or "").splitlines():
        m = _SSID.match(line)
        if m:
            net = {"ssid": m[1], "pairs": []}
            ap = None
            continue
        if net is None:
            continue
        m = _BSSID.match(line)
        if m:
            ap = {"ssid": net["ssid"], "auth": net["pairs"][1] if len(net["pairs"]) > 1 else "",
                  "cipher": net["pairs"][2] if len(net["pairs"]) > 2 else "", "bssid": m[1].lower().replace("-", ":"),
                  "signal": None, "radio": "", "band_text": "", "channel": None}
            aps.append(ap)
            continue
        p = _PAIR.match(line)
        if not p:
            continue
        label, val = p[1].strip().lower(), p[2]
        if ap is None:
            net["pairs"].append(val)
            continue
        if ap["signal"] is None and re.fullmatch(r"\d{1,3}\s*%", val):
            ap["signal"] = min(100, int(val.rstrip("% ")))
        elif not ap["radio"] and val.startswith("802.11"):
            ap["radio"] = val
        elif not ap["band_text"] and re.fullmatch(r"\d+(?:[.,]\d+)?\s*GHz", val):
            ap["band_text"] = val
        elif ap["channel"] is None and re.fullmatch(r"\d{1,3}", val) and (
                label in CHANNEL_LABELS or (ap["signal"] is not None and "station" not in label)):
            ap["channel"] = int(val)
    for a in aps:
        a["band"] = band_of(a["channel"], a.pop("band_text"))
        if a["signal"] is None:
            a["signal"] = 0
    return aps


def interference(aps: list[dict], candidate: int, wide: bool) -> float:
    """How crowded `candidate` is: each other network counts by its signal (0-1); on 2.4 GHz a network
    d channels away overlaps by (5 - d) / 5 (20 MHz channels are 5 MHz apart, so they overlap up to 4 away)."""
    total = 0.0
    for a in aps:
        ch = a["channel"]
        if ch is None:
            continue
        d = abs(ch - candidate)
        if wide and d < 5:
            total += a["signal"] / 100 * (5 - d) / 5
        elif not wide and d == 0:
            total += a["signal"] / 100
    return total


def best_channel(aps: list[dict], band: str) -> str:
    on = [a for a in aps if a["band"] == band]
    cands = CANDIDATES_24 if band == "2.4 GHz" else CANDIDATES_5
    scores = [(interference(on, c, band == "2.4 GHz"), i, c) for i, c in enumerate(cands)]
    score, _, ch = min(scores)
    near = sum(1 for a in on if a["channel"] is not None and (abs(a["channel"] - ch) < 5 if band == "2.4 GHz"
                                                              else a["channel"] == ch))
    if near == 0:
        return f"{ch} (no other network on it)"
    return f"{ch} ({near} other network{'s' if near != 1 else ''} nearby on it)"


def analyse(text: str, v: dict) -> Result:
    band = v.get("band") or ALL
    if band not in BANDS:
        fail("Choose which band to show.")
    how = v.get("sort") or BY_SIGNAL
    if how not in SORTS:
        fail("Choose how to sort.")
    min_sig = number(str(v.get("min_signal") or "").strip() or "0", "Hide networks weaker than", minimum=0, maximum=100)
    mine = " ".join(str(v.get("mine") or "").split())
    if len(mine) > 32:
        fail("A Wi-Fi name has at most 32 characters.")
    aps = parse(text)
    if not aps:
        msg = " ".join(str(text or "").split())
        if "location" in msg.lower():
            fail("Windows needs location permission to list Wi-Fi networks: open Settings > Privacy & security > "
                 "Location, turn on Location services and 'Let desktop apps access your location', then try "
                 "again. Windows said: " + msg[:200])
        fail("No Wi-Fi networks were found. Check that Wi-Fi is turned on. " + (f"Windows said: {msg[:200]}" if msg else ""))
    others = [a for a in aps if not mine or a["ssid"] != mine]
    own = [a for a in aps if mine and a["ssid"] == mine]
    wanted = {B24: "2.4 GHz", B5: "5 GHz", B6: "6 GHz"}.get(band)
    shown = [a for a in aps if (wanted is None or a["band"] == wanted) and a["signal"] >= min_sig]
    if not v.get("per_ap"):
        best: dict[str, dict] = {}
        for a in shown:                              # strongest access point of each network
            k = a["ssid"] or a["bssid"]
            if k not in best or a["signal"] > best[k]["signal"]:
                best[k] = dict(a, count=0)
            best[k]["count"] += 1
        shown = list(best.values())
    key = {BY_SIGNAL: lambda a: (-a["signal"], a["ssid"].lower()),
           BY_CHANNEL: lambda a: (a["channel"] if a["channel"] is not None else 999, -a["signal"]),
           BY_NAME: lambda a: (a["ssid"] == "", a["ssid"].lower(), -a["signal"])}[how]
    shown.sort(key=key)
    rows = []
    for a in shown:
        name = a["ssid"] or "(hidden network)"
        if mine and a["ssid"] == mine:
            name += "  ← yours"
        sec = " / ".join(x for x in (a["auth"], a["cipher"]) if x)
        if re.search(r"open|offen|ouvert|abierta", a["auth"], re.I) or a["cipher"].lower() == "none":
            sec += " (no password)"
        elif "wep" in a["auth"].lower():
            sec += " (insecure)"
        rows.append([name, f"{a['signal']}%", f"{dbm(a['signal'])} dBm", grade(a["signal"]), a["band"],
                     str(a["channel"]) if a["channel"] is not None else "?", a["radio"] or "?", sec or "?",
                     a["bssid"] if v.get("per_ap") else str(a.get("count", 1))])
    strongest = max(aps, key=lambda a: a["signal"])
    items = [("Networks nearby", f"{len({a['ssid'] or a['bssid'] for a in aps})} ({len(aps)} access points)"),
             ("Strongest", f"{strongest['ssid'] or '(hidden network)'} at {strongest['signal']}% "
                           f"({dbm(strongest['signal'])} dBm)")]
    if mine:
        if own:
            o = max(own, key=lambda a: a["signal"])
            items.append(("Your network", f"{o['signal']}% ({grade(o['signal'])}), channel {o['channel']}, {o['band']}"))
        else:
            items.append(("Your network", f"\"{mine}\" was not found nearby (names are case-sensitive)"))
    items.append(("Best 2.4 GHz channel", best_channel(others, "2.4 GHz")))
    items.append(("Best 5 GHz channel", best_channel(others, "5 GHz")))
    note = ("Signal % is Windows' scale: 100% = -50 dBm, 0% = -100 dBm. Channel advice counts nearby networks "
            "weighted by signal; on 2.4 GHz use 1, 6 or 11 only. On 5 GHz it counts networks on the same 20 MHz "
            "channel, and check that your router allows the channel. Windows refreshes this list about once a "
            "minute; press Scan again for fresh readings.")
    if mine:
        note += " Your own network is left out of the channel advice."
    return Result(items=items, columns=["Network", "Signal", "dBm", "Quality", "Band", "Channel", "Radio",
                                        "Security", "BSSID" if v.get("per_ap") else "Access points"],
                  rows=rows, note=note)


def run(v: dict, runner) -> Result:
    """runner(args) -> (exit code, text output of netsh)."""
    number(str(v.get("min_signal") or "").strip() or "0", "Hide networks weaker than", minimum=0, maximum=100)
    code, text = runner(scan_args())
    return analyse(text, v)
