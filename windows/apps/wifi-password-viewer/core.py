"""Wi-Fi Password Viewer core: the Wi-Fi networks this PC remembers, their security type and, for the PC's own
user, their saved passwords, with plain advice on weak ones.

Windows' own netsh tool is used:
  netsh wlan show profiles                       the remembered networks
  netsh wlan show profile name=NAME              one network's settings
  netsh wlan show profile name=NAME key=clear    the same, plus one line with the saved password
netsh's labels are translated into the Windows language, so the password line is found without reading its
label: it is the one line that the key=clear output has and the plain output lacks. The security type is the
first line of the third section (Security settings), which is in the same place in every language.
Passwords stay on screen; they are written to a file only when the user picks one.
"""
from __future__ import annotations

import codecs
import csv
import re
from collections import Counter
from pathlib import Path

from smallapps_win.files import csv_safe_cell, output_file, write_error_message
from smallapps_win.spec import Result, fail

MAX_PROFILES = 500
COMMON = {"12345678", "123456789", "1234567890", "87654321", "11111111", "00000000", "password", "password1",
          "password123", "qwerty123", "admin123", "iloveyou", "abcd1234", "pakistan", "pakistan123", "internet",
          "wifi1234", "welcome1", "88888888", "asdf1234"}


def list_args() -> list[str]:
    return ["netsh", "wlan", "show", "profiles"]


def profile_args(name: str, clear: bool) -> list[str]:
    return ["netsh", "wlan", "show", "profile", f"name={name}"] + (["key=clear"] if clear else [])


def decode_console(raw: bytes) -> str:
    """Console tool output as text: UTF-16 if it has a byte-order mark, else UTF-8, else the console (OEM)
    code page."""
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


_PAIR = re.compile(r"^\s+(\S.*?)\s+:\s?(.*?)\s*$")


def parse_profiles(text: str) -> list[str]:
    """Profile names from 'netsh wlan show profiles' (any language): every indented 'label : name' line."""
    names = []
    for line in str(text or "").splitlines():
        m = _PAIR.match(line)
        if m and m[2] and m[2] not in names:
            names.append(m[2])
    return names


def sections(text: str) -> list[list[tuple[str, str]]]:
    """The 'label : value' lines of each section; a section starts at a title underlined with dashes."""
    lines = str(text or "").splitlines()
    out: list[list[tuple[str, str]]] = []
    for i, line in enumerate(lines):
        if i + 1 < len(lines) and re.fullmatch(r"\s*-{3,}\s*", lines[i + 1]) and line.strip():
            out.append([])
        elif out:
            m = _PAIR.match(line)
            if m:
                out[-1].append((m[1], m[2]))
    return out


def find_key(plain: str, clear: str) -> str | None:
    """The saved password: the value on the one line key=clear adds. None when Windows did not reveal it."""
    extra = Counter(l.rstrip() for l in clear.splitlines()) - Counter(l.rstrip() for l in plain.splitlines())
    pairs = [m for m in (_PAIR.match(l) for l in extra.elements()) if m]
    if len(pairs) == 1:
        return pairs[0][2]
    for m in pairs:                       # more than one changed line (rare): trust the English label
        if m[1].lower() == "key content":
            return m[2]
    return None


def parse_profile(plain: str, clear: str) -> dict:
    secs = sections(clear)
    ssid = ""
    for sec in secs[1:2] or secs:
        for _, val in sec:
            q = re.fullmatch(r'"(.*)"', val)
            if q:
                ssid = q[1]
                break
    sec = secs[2] if len(secs) > 2 else []
    auth = sec[0][1] if sec else ""
    cipher = sec[1][1] if len(sec) > 1 else ""
    return {"ssid": ssid, "auth": auth, "cipher": cipher, "key": find_key(plain, clear)}


def advice(auth: str, cipher: str, key: str | None) -> str:
    a, c = auth.lower(), cipher.lower()
    if not a:
        return "Security type unknown"
    if is_open(auth, key):
        return "No password: anyone nearby can join and see unencrypted traffic"
    if "wep" in a or "wep" in c:
        return "WEP can be cracked in minutes: switch the router to WPA2 or WPA3"
    tips = []
    if "tkip" in c or re.fullmatch(r"wpa-\w+", a):
        tips.append("old WPA/TKIP security: switch the router to WPA2-AES or WPA3")
    if key is not None:
        k = key.strip()
        if k.lower() in COMMON:
            tips.append("a very common password: change it")
        elif re.fullmatch(r"(?:\+?92|0)3\d{9}", k) or re.fullmatch(r"\d{10,11}", k):
            tips.append("looks like a phone number, which neighbours can guess")
        elif k.isdigit():
            tips.append("only digits: easy to guess")
        elif len(k) < 12:
            tips.append("short: 12 or more characters is safer")
    text = "; ".join(tips)
    return text[:1].upper() + text[1:] if text else "OK"


def is_open(auth: str, key: str | None) -> bool:
    """No WPA/WEP/802.1X in the security type (whatever the language calls 'Open') and no saved key."""
    return bool(auth) and key is None and not re.search(r"wpa|wep|802\.1x|enterprise", auth.lower())


def is_enterprise(auth: str) -> bool:
    return bool(re.search(r"enterprise|802\.1x", auth.lower()))


def collect(runner, flt: str) -> list[dict]:
    """runner(args) -> (exit code, text). One row per remembered network."""
    code, text = runner(list_args())
    names = parse_profiles(text)
    if not names:
        msg = " ".join(str(text or "").split())[:240]
        fail("Windows lists no saved Wi-Fi networks on this PC. " + (f"netsh said: {msg}" if msg else
             "This PC may have no Wi-Fi adapter, or the WLAN AutoConfig service is off."))
    if flt:
        names = [n for n in names if flt in n.lower()]
    out = []
    for name in names[:MAX_PROFILES]:
        c1, plain = runner(profile_args(name, False))
        c2, clear = runner(profile_args(name, True))
        if c1 != 0 or c2 != 0 or not sections(clear):
            out.append({"name": name, "ssid": "", "auth": "", "cipher": "", "key": None, "error": True})
            continue
        p = parse_profile(plain, clear)
        p.update(name=name, error=False)
        out.append(p)
    return out


def build(profiles: list[dict], v: dict) -> Result:
    show = bool(v.get("show"))
    rows, weak, hidden_keys = [], 0, 0
    for p in profiles:
        if p["error"]:
            rows.append([p["name"], "—", "could not be read", "Windows did not return this network's settings "
                         "(names with unusual characters may not be readable)"])
            continue
        key = p["key"]
        if key is None:
            if is_open(p["auth"], None):
                pw = "none (open network)"
            elif is_enterprise(p["auth"]):
                pw = "none: this network signs in with a username (work or university Wi-Fi)"
            else:
                pw = "not shown by Windows: run the app as administrator"
                hidden_keys += 1
        else:
            pw = key if show else f"hidden ({len(key)} characters) - tick 'Show passwords'"
        tip = advice(p["auth"], p["cipher"], key)
        weak += tip != "OK"
        sec = " / ".join(x for x in (p["auth"], p["cipher"]) if x) or "unknown"
        rows.append([p["name"] if not p["ssid"] or p["ssid"] == p["name"] else f"{p['name']} (network {p['ssid']})",
                     sec, pw, tip])
    items = [("Saved networks", str(len(rows))), ("Needing attention", str(weak)),
             ("Passwords", "shown" if show else "hidden")]
    return Result(items=items, columns=["Wi-Fi name", "Security", "Password", "Advice"], rows=rows,
                  note=("Only networks saved on this PC are shown. Passwords are shown only here; they are saved "
                        "to a file only if you choose one. " +
                        (f"{hidden_keys} password(s) need administrator rights to view." if hidden_keys else "")).strip())


def save(path_text: str, res: Result) -> str:
    path = output_file(path_text, Path("wifi-networks.csv"), ".csv", allowed=(".txt",))
    try:
        with open(path, "x", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(res.columns)
            w.writerows([[csv_safe_cell(c) for c in r] for r in res.rows])
    except FileExistsError:
        fail(f"{path} already exists; it was not replaced. Choose another name.")
    except OSError as e:
        fail(write_error_message(path, e))
    return str(path)


def run(v: dict, runner) -> Result:
    flt = " ".join(str(v.get("filter") or "").split()).lower()
    if len(flt) > 64:
        fail("The name filter is too long (Wi-Fi names have at most 32 characters).")
    target = str(v.get("save") or "").strip().strip('"')
    if target and not Path(target).parent.is_dir():
        fail(f"Folder not found: {Path(target).parent}")
    profiles = collect(runner, flt)
    if not profiles:
        fail(f"No saved Wi-Fi network has \"{flt}\" in its name.")
    res = build(profiles, v)
    if target:
        where = save(target, res)
        res.items.append(("Saved to", where + ("" if v.get("show") else " (passwords hidden)")))
    return res
