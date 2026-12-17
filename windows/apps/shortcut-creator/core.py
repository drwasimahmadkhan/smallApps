"""Shortcut Creator core: plan many desktop shortcuts at once and build what makes them.

Each line is a file, a folder or a web address, optionally with a name: "Accounts | D:\\Shop\\accounts.xlsx".
- A web address (http or https) becomes an Internet shortcut (.url), a small text file this app writes itself.
- A file or folder becomes a Windows shortcut (.lnk). Windows makes .lnk files through its own ShellLink
  object; this app writes a short PowerShell script that calls it (the Unicode version, so names in Urdu or any
  language stay right) and runs it on Windows. The script never replaces an existing shortcut.
"Start in" is set to the target's folder, as Explorer does. Existing files are never replaced.
"""
from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

from smallapps_win.spec import fail

MAX_LINES = 300
BATCH = 15                       # shortcuts per PowerShell run (keeps the command line well under 32,767)
BAD_CHARS = set('<>:"/\\|?*') | {chr(i) for i in range(32)}
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
READY, MADE = "ready", "made"
PS_QUOTES = "'\u2018\u2019\u201a\u201b"   # PowerShell also ends a '...' string at typographic single quotes


@dataclass
class Plan:
    line: int
    name: str
    target: str
    kind: str = ""           # 'web', 'file' or 'folder'
    path: Path | None = None
    status: str = READY


def is_url(t: str) -> bool:
    return bool(re.match(r"(?i)https?://", t))


def parse_lines(text: str) -> list[tuple[int, str, str]]:
    out = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, target = "", line
        if "|" in line:
            name, target = (p.strip() for p in line.split("|", 1))
            if "|" in target:
                fail(f'Line {n}: use one "|" only, like  Accounts | D:\\Shop\\accounts.xlsx')
        out.append((n, name, target.strip().strip('"')))
    if not out:
        fail("Enter at least one file, folder or web address, one per line.")
    if len(out) > MAX_LINES:
        fail(f"Give at most {MAX_LINES} shortcuts at a time.")
    return out


def name_problem(name: str) -> str | None:
    if not name:
        return "no name: write it as  Name | target"
    if len(name) > 200:
        return "the name is longer than 200 characters"
    if any(c in BAD_CHARS for c in name):
        return 'the name has a character Windows does not allow (< > : " / \\ | ? *)'
    if name[-1] in ". ":
        return "the name cannot end with a dot or a space"
    if name.split(".")[0].strip().lower() in RESERVED:
        return f'"{name}" is a name Windows keeps for devices'
    return None


def url_problem(url: str) -> str | None:
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc or any(c.isspace() for c in url):
        return "not a web address (it should look like https://example.com)"
    if len(url) > 2000:
        return "the web address is too long"
    return None


def default_name(target: str) -> str:
    if is_url(target):
        host = urlsplit(target).hostname or "web page"
        return re.sub(r"^www\.", "", host)
    p = PureWindowsPath(target) if "\\" in target or re.match(r"[A-Za-z]:", target) else Path(target)
    if p.name:
        return p.name
    return f"Drive {p.drive.rstrip(':')}" if getattr(p, "drive", "") else "Shortcut"


def plan(text: str, place: Path) -> list[Plan]:
    plans, used = [], set()
    for n, name, target in parse_lines(text):
        p = Plan(n, name, target)
        plans.append(p)
        if not target:
            p.status = "no target given"
            continue
        if is_url(target):
            p.kind = "web"
            why = url_problem(target)
        elif not (Path(target).is_absolute() or PureWindowsPath(target).is_absolute()):
            why = "give the full path, like D:\\Shop\\accounts.xlsx, or a web address"
        elif not os.path.exists(target):
            why = "the file or folder was not found"
        else:
            p.kind = "folder" if os.path.isdir(target) else "file"
            why = None
        if why:
            p.status = why
            continue
        p.name = name or default_name(target)
        why = name_problem(p.name)
        if why:
            p.status = why
            continue
        p.path = place / (p.name + (".url" if p.kind == "web" else ".lnk"))
        key = p.path.name.casefold()
        if key in used:
            p.status = "another line makes a shortcut with this name"
            continue
        used.add(key)
        if os.path.lexists(p.path):
            p.status = "a shortcut with this name is already there; nothing was replaced"
    return plans


def url_file_text(url: str) -> str:
    return f"[InternetShortcut]\r\nURL={url}\r\n"


def write_url(p: Plan) -> None:
    try:
        with open(p.path, "x", encoding="utf-8", newline="") as f:
            f.write(url_file_text(p.target))
        p.status = MADE
    except FileExistsError:
        p.status = "a shortcut with this name is already there; nothing was replaced"
    except OSError as e:
        p.status = f"could not be written ({e.strerror or e})"


# ---------- .lnk files through PowerShell and Windows' ShellLink object ----------

SHELL_LINK_CS = r"""
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
namespace SmallAppsShortcut {
  [ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink {}
  [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
  interface IShellLinkW {
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int cch, IntPtr fd, uint flags);
    void GetIDList(out IntPtr pidl);
    void SetIDList(IntPtr pidl);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder n, int cch);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string n);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder d, int cch);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string d);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder a, int cch);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string a);
    void GetHotkey(out short h);
    void SetHotkey(short h);
    void GetShowCmd(out int c);
    void SetShowCmd(int c);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder p, int cch, out int i);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string p, int i);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string p, uint r);
    void Resolve(IntPtr hwnd, uint flags);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string f);
  }
  public static class Lnk {
    public static void Make(string lnk, string target, string dir) {
      IShellLinkW l = (IShellLinkW)new ShellLink();
      l.SetPath(target);
      if (dir.Length > 0) l.SetWorkingDirectory(dir);
      ((IPersistFile)l).Save(lnk, true);
    }
  }
}
"""


def ps_quote(s: str) -> str:
    """A PowerShell single-quoted string: every kind of single quote inside is doubled, nothing is expanded."""
    return "'" + "".join(c * 2 if c in PS_QUOTES else c for c in str(s)) + "'"


def start_in(p: Plan) -> str:
    if p.kind == "folder":
        return ""
    parent = PureWindowsPath(p.target).parent if "\\" in p.target else Path(p.target).parent
    return str(parent)


def ps_scripts(plans: list[Plan]) -> list[tuple[str, list[int]]]:
    """(PowerShell script, plan positions) per batch of 15, making the .lnk shortcuts of the ready plans. Each
    script prints 'OK|n', 'EXISTS|n' or 'ERR|n|message' per shortcut, n being the plan's position."""
    todo = [(i, p) for i, p in enumerate(plans) if p.status == READY and p.kind in ("file", "folder")]
    head = ("$ErrorActionPreference = 'Stop'\n[Console]::OutputEncoding = [Text.Encoding]::UTF8\n"
            "Add-Type -TypeDefinition @'\n" + SHELL_LINK_CS.strip() + "\n'@\n")
    out = []
    for k in range(0, len(todo), BATCH):
        body = []
        for i, p in todo[k:k + BATCH]:
            lnk = ps_quote(str(p.path))
            body.append(f"try {{ if (Test-Path -LiteralPath {lnk}) {{ 'EXISTS|{i}' }} else {{ "
                        f"[SmallAppsShortcut.Lnk]::Make({lnk}, {ps_quote(p.target)}, {ps_quote(start_in(p))}); "
                        f"'OK|{i}' }} }} catch {{ 'ERR|{i}|' + $_.Exception.Message }}")
        out.append((head + "\n".join(body) + "\n", [i for i, _ in todo[k:k + BATCH]]))
    return out


def encoded(script: str) -> str:
    """For powershell -EncodedCommand: base64 of the UTF-16LE text (keeps every character exact)."""
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


def apply_output(plans: list[Plan], text: str, batch: list[int], why_all: str = "") -> None:
    """Set each plan's result from a script's output; plans of the batch it said nothing about were not made."""
    seen = set()
    for line in (text or "").splitlines():
        m = re.fullmatch(r"(OK|EXISTS|ERR)\|(\d+)(?:\|(.*))?", line.strip())
        if not m or int(m.group(2)) >= len(plans):
            continue
        seen.add(int(m.group(2)))
        p = plans[int(m.group(2))]
        if m.group(1) == "OK":
            p.status = MADE if p.path and p.path.exists() else "Windows reported success but the file is not there"
        elif m.group(1) == "EXISTS":
            p.status = "a shortcut with this name is already there; nothing was replaced"
        else:
            p.status = f"Windows could not make it: {(m.group(3) or 'no reason given').strip()[:200]}"
    for i in batch:
        if i not in seen:
            plans[i].status = "not made: PowerShell could not run" + (f" ({why_all})" if why_all else "")
