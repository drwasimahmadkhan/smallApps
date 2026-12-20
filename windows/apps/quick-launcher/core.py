"""Quick Launcher core: collect what can be started (Start menu shortcuts, installed apps, a folder of your own),
rank them against a few typed letters, and say what will be launched.

Matching, best first: the whole name; an alias you set; the start of the name; the start of any word ("code"
finds "Visual Studio Code"); the first letters of the words ("vsc"); anywhere in the name; the letters in order
("ntpd" finds Notepad). Uninstallers, read-me files and web links are ranked last and an uninstaller is never
started without a question, so "zoom" opens Zoom and not "Uninstall Zoom".

app.py reads the Start menu folders (%ProgramData% and %AppData%\\Microsoft\\Windows\\Start Menu\\Programs, walked
without following links or junctions) and PowerShell's Get-StartApps (which also lists Microsoft Store apps), then
starts a shortcut with os.startfile or a Store app with explorer.exe shell:AppsFolder\\<AppID>.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from smallapps_win.spec import Result, fail, number

LAUNCH, SEARCH, LIST_ALL = "Launch the best match", "Only show matches", "List everything that can be launched"
ACTIONS = [LAUNCH, SEARCH, LIST_ALL]
SHORTCUT_EXT = (".lnk", ".url", ".appref-ms")
OWN_EXT = SHORTCUT_EXT + (".exe", ".bat", ".cmd")
_REMOVER = r"uninstall\w*|uninst\w*|unins\d*|remove"
EXTRA = re.compile(rf"\b(?:{_REMOVER}|readme|read me|release notes|help|website|documentation|licen[cs]e|manual)\b")
REMOVER = re.compile(rf"\b(?:{_REMOVER})\b")
SHOWN = 15
MAX_ENTRIES = 20000
SCORES = {"exact": 100, "alias": 95, "start": 90, "word": 80, "initials": 75, "inside": 60, "letters": 30}


def _norm(s: str) -> str:
    return " ".join(str(s or "").casefold().split())


def from_files(paths: list[Path], where: str) -> list[dict]:
    out = []
    for p in paths:
        if p.suffix.lower() not in OWN_EXT or p.name.lower() == "desktop.ini":
            continue
        out.append({"name": p.stem, "kind": "shortcut", "target": str(p), "where": where})
    return out


def parse_start_apps(text: str) -> list[dict]:
    """ConvertTo-Json output of Get-StartApps (one app is a bare object, several a list)."""
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave a list of apps the app could not read.")
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if not isinstance(d, dict):
            continue
        name, app_id = str(d.get("Name") or "").strip(), str(d.get("AppID") or "").strip()
        if name and safe_app_id(app_id):
            out.append({"name": name, "kind": "app", "target": app_id, "where": "Start menu"})
    return out


def safe_app_id(app_id: str) -> bool:
    """An AppID that can go after shell:AppsFolder\\ as one argument: no quotes, control characters or
    switches, and not a web address."""
    return (0 < len(app_id) <= 512 and not re.search(r'["\x00-\x1f]', app_id) and not app_id.startswith(("-", "/"))
            and not re.match(r"[a-z][a-z0-9+.-]*:(?!\\)", app_id, re.I))


def launch_command(entry: dict) -> list[str]:
    """The command for an installed (Store or Start menu) app; shortcuts are opened with os.startfile instead."""
    if entry["kind"] != "app" or not safe_app_id(entry["target"]):
        raise ValueError("not an app id")
    return ["explorer.exe", "shell:AppsFolder\\" + entry["target"]]


def merge(*groups: list[dict]) -> list[dict]:
    """One entry per name; a shortcut file wins over the same name from Get-StartApps (it opens directly)."""
    seen: dict[str, dict] = {}
    for g in groups:
        for e in g:
            k = _norm(e["name"])
            if k and (k not in seen or (seen[k]["kind"] == "app" and e["kind"] == "shortcut")):
                seen[k] = e
    out = sorted(seen.values(), key=lambda e: _norm(e["name"]))
    if len(out) > MAX_ENTRIES:
        fail(f"More than {MAX_ENTRIES:,} things to launch were found; choose a smaller folder of your own.")
    return out


def aliases(text) -> dict[str, str]:
    """'ch = Google Chrome' lines -> {'ch': 'google chrome'}."""
    out = {}
    for i, line in enumerate(str(text or "").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "=" not in s:
            fail(f'Alias line {i} "{s}" needs an equals sign, like: ch = Google Chrome')
        a, name = (_norm(x) for x in s.split("=", 1))
        if not a or not name:
            fail(f"Alias line {i} needs a short word before = and an app name after it.")
        if " " in a:
            fail(f'Alias "{a}" on line {i} must be one word.')
        out[a] = name
    return out


def is_extra(name: str) -> bool:
    return bool(EXTRA.search(_norm(name)))


def match(name: str, query: str, alias_target: str | None = None) -> tuple[int, str]:
    """(score, how) for one name; (0, '') when it does not match."""
    n, q = _norm(name), _norm(query)
    if not q:
        return 0, ""
    words = re.findall(r"[^\W_]+", n)
    if n == q:
        return SCORES["exact"], "whole name"
    if alias_target and n == alias_target:
        return SCORES["alias"], "your alias"
    if n.startswith(q):
        return SCORES["start"], "start of name"
    if any(w.startswith(q) for w in words) and " " not in q:
        return SCORES["word"], "start of a word"
    if " " not in q and len(q) >= 2 and "".join(w[0] for w in words).startswith(q):
        return SCORES["initials"], "first letters"
    if q in n:
        return SCORES["inside"], "inside the name"
    it = iter(n.replace(" ", ""))
    if len(q.replace(" ", "")) >= 2 and all(ch in it for ch in q.replace(" ", "")):
        return SCORES["letters"], "letters in order"
    return 0, ""


def rank(entries: list[dict], query, alias_map: dict[str, str] | None = None) -> list[dict]:
    q = _norm(query)
    if not q:
        fail("Type a few letters of the app's name, e.g. calc, word or vsc.")
    if len(q) > 100:
        fail("Type a shorter name (up to 100 letters).")
    target = (alias_map or {}).get(q)
    wants_extra = is_extra(q)
    hits = []
    for e in entries:
        score, how = match(e["name"], q, target)
        if not score:
            continue
        if is_extra(e["name"]) and not wants_extra:
            score -= 50          # uninstallers, help files and web links go below every real app
        hits.append(dict(e, score=score, how=how))
    hits.sort(key=lambda e: (-e["score"], len(e["name"]), _norm(e["name"])))
    for i, e in enumerate(hits, 1):
        e["n"] = i
    return hits


def best(hits: list[dict]) -> dict | None:
    """The match to launch, or None when the typing is not clear enough.

    Two equally good matches of the same length are not guessed between. A loose "letters in order" match is
    only taken when it is the only one, or the others just add to its name (Notepad before Notepad++)."""
    if not hits or hits[0]["score"] <= 0:
        return None
    top = hits[0]
    same = [h for h in hits[1:] if h["score"] == top["score"]]
    if top["score"] < SCORES["inside"]:
        if same and not all(_norm(h["name"]).startswith(_norm(top["name"])) for h in same):
            return None
        return top
    if same and len(same[0]["name"]) == len(top["name"]):
        return None
    return top


def pick(hits: list[dict], value) -> dict | None:
    """The result chosen by number (None when no number was typed)."""
    t = str(value or "").strip()
    if not t:
        return None
    n = int(number(t, "Result number", integer=True, minimum=1))
    if n > len(hits):
        fail(f"There are only {len(hits)} matches; choose a number from the list.")
    return hits[n - 1]


def needs_question(entry: dict) -> str | None:
    """A question to ask before launching, for uninstallers (which remove software)."""
    if REMOVER.search(_norm(entry["name"])) or REMOVER.search(_norm(Path(entry["target"]).stem)):
        return f'"{entry["name"]}" looks like an uninstaller: starting it may remove software. Start it?'
    return None


def table(hits: list[dict], items: list[tuple[str, str]], note: str = "") -> Result:
    rows = [[e["n"], e["name"], e["how"], "installed app" if e["kind"] == "app" else e["where"]]
            for e in hits[:SHOWN]]
    more = len(hits) - SHOWN
    extra = f" {more} weaker match{'es' if more != 1 else ''} not shown; type more letters." if more > 0 else ""
    return Result(items=items, columns=["#", "Name", "Matched by", "From"], rows=rows, note=(note + extra).strip())


def everything(entries: list[dict]) -> Result:
    rows = [[i, e["name"], "", "installed app" if e["kind"] == "app" else e["where"]] for i, e in enumerate(entries, 1)]
    return Result(items=[("Can be launched", str(len(entries)))], columns=["#", "Name", "Matched by", "From"],
                  rows=rows)
