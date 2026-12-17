"""Permission Auditor core: find files and folders that a broad group (Everyone, Users, Authenticated Users,
Guests...) may open or change, from the permission lists Windows' own icacls tool prints.

icacls "C:\\Shop\\*" prints, for each file and folder, its path followed by one permission entry per line:
    C:\\Shop\\prices.xlsx Everyone:(M)
                         BUILTIN\\Administrators:(I)(F)
                         NT AUTHORITY\\SYSTEM:(I)(F)
    Successfully processed 1 files; Failed processing 0 files
An entry is "account:(flags)(rights)". Flags: (I) inherited from the folder above, (OI)/(CI) passed on to files
and folders inside, (IO) passed on only (it does not apply to the item itself), (NP) passed on one level,
(DENY) a refusal. Rights: F full control, M modify (change and delete), W write, D delete, RX read and run,
R read, N no access, or a list of detailed rights such as (RD,WD,AD).
The app walks the folder itself (never following links or junctions), asks icacls about each folder's
contents, and matches every line to a path it already knows, so names with spaces are read correctly.
Group names are printed in the Windows language (Everyone is "Jeder" in German), so the list of broad groups
can be edited; well-known groups printed as ids (*S-1-1-0) are recognised in any language.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from smallapps_win.spec import fail

DEFAULT_BROAD = ("Everyone; Authenticated Users; Users; Guests; ANONYMOUS LOGON; Domain Users; "
                 "Jeder; Tout le monde; Todos; Iedereen")
WELL_KNOWN = {"S-1-1-0": "Everyone", "S-1-5-11": "Authenticated Users", "S-1-5-32-545": "Users",
              "S-1-5-32-546": "Guests", "S-1-5-7": "ANONYMOUS LOGON", "S-1-5-2": "Network"}
FULL, CHANGE, WRITE, READ, NONE = "Full control", "Change and delete", "Write", "Read", "No access"
RANK = {NONE: 0, READ: 1, WRITE: 2, CHANGE: 3, FULL: 4}
SIMPLE = {"F": FULL, "M": CHANGE, "W": WRITE, "D": WRITE, "RX": READ, "R": READ, "N": NONE}
DETAILED = {"GA": FULL, "WDAC": FULL, "WO": FULL, "GW": WRITE, "WD": WRITE, "AD": WRITE, "WEA": WRITE,
            "WA": WRITE, "DE": WRITE, "DC": WRITE, "GR": READ, "GE": READ, "RD": READ, "REA": READ, "X": READ,
            "RA": READ, "RC": READ, "S": READ, "AS": READ, "MA": READ}
INHERIT_FLAGS = {"I", "OI", "CI", "IO", "NP"}
MAX_ITEMS = 100_000


@dataclass
class Ace:
    account: str
    level: str
    inherited: bool = False
    deny: bool = False
    inherit_only: bool = False


@dataclass
class Entry:
    path: str
    aces: list[Ace] = field(default_factory=list)
    error: str = ""


def parse_ace(text: str) -> Ace | None:
    """'BUILTIN\\Users:(I)(OI)(CI)(RX)' -> Ace('BUILTIN\\Users', 'Read', inherited=True)."""
    m = re.fullmatch(r"(.+?):((?:\([^()]*\))+)\s*", text.strip())
    if not m:
        return None
    groups = re.findall(r"\(([^()]*)\)", m.group(2))
    ace = Ace(m.group(1).strip(), NONE)
    level = None
    for g in groups:
        g = g.strip().upper()
        if g == "I":
            ace.inherited = True
        elif g == "IO":
            ace.inherit_only = True
        elif g == "DENY":
            ace.deny = True
        elif g in INHERIT_FLAGS:
            continue
        elif g in SIMPLE:
            level = max(level or NONE, SIMPLE[g], key=RANK.get)
        else:
            parts = [p.strip() for p in g.split(",") if p.strip()]
            if parts and all(p in DETAILED for p in parts):
                for p in parts:
                    level = max(level or NONE, DETAILED[p], key=RANK.get)
    if level is None:
        return None
    ace.level = level
    return ace


def broad_names(text: str) -> set[str]:
    names = {n.strip().casefold() for n in re.split(r"[;\n]+", str(text or "")) if n.strip()}
    if not names:
        fail("List at least one group to look for, like Everyone.")
    if len(names) > 50:
        fail("List at most 50 groups to look for.")
    return names


def who(account: str) -> str:
    """'*S-1-1-0' -> 'Everyone'; other names as printed."""
    a = account.strip()
    if a.startswith("*") and a[1:] in WELL_KNOWN:
        return WELL_KNOWN[a[1:]]
    return a


def is_broad(account: str, names: set[str]) -> bool:
    a = who(account)
    if account.strip().lstrip("*") in WELL_KNOWN and WELL_KNOWN[account.strip().lstrip("*")].casefold() in names:
        return True
    short = a.rsplit("\\", 1)[-1]
    return a.casefold() in names or short.casefold() in names


def parse_icacls(text: str, known: dict[str, str]) -> dict[str, Entry]:
    """Entries by real path. `known` maps each path as icacls prints it to the real path (they differ only when
    the console's code page cannot show a character). Lines for paths not in `known` are skipped."""
    by_len = sorted(known, key=len, reverse=True)
    out: dict[str, Entry] = {}
    cur: Entry | None = None
    for raw in (text or "").splitlines():
        line = raw.rstrip("\r\n")
        if not line.strip() or re.match(r"\s*(Successfully processed|Failed processing)", line):
            continue
        if line[:1].isspace():
            if cur is not None:
                ace = parse_ace(line)
                if ace:
                    cur.aces.append(ace)
            continue
        cur = None
        for shown in by_len:
            if line.startswith(shown) and (len(line) == len(shown) or line[len(shown)] in " :"):
                real = known[shown]
                cur = out.setdefault(real, Entry(real))
                rest = line[len(shown):]
                if rest.startswith(":"):         # "C:\x\y: Access is denied."
                    cur.error = rest[1:].strip() or "could not be read"
                    cur = None
                else:
                    ace = parse_ace(rest)
                    if ace:
                        cur.aces.append(ace)
                break
    return out


def exposure(entry: Entry, names: set[str]) -> list[Ace]:
    """Broad-group permissions that apply to the item itself and allow something (refusals are not exposure;
    a refusal for the same group takes away what it refuses)."""
    allowed = [a for a in entry.aces if not a.deny and not a.inherit_only and a.level != NONE
               and is_broad(a.account, names)]
    denied = {who(a.account).casefold() for a in entry.aces if a.deny and not a.inherit_only
              and a.level in (FULL, CHANGE) and is_broad(a.account, names)}
    return [a for a in allowed if who(a.account).casefold() not in denied]


def can_change(aces: list[Ace]) -> bool:
    return any(RANK[a.level] >= RANK[WRITE] for a in aces)
