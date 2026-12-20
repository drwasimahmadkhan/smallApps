"""Secure Clipboard Clear core: when to empty the clipboard, and which copied text looks like a secret.

app.py watches Windows' clipboard sequence number (GetClipboardSequenceNumber goes up by one on every change)
and empties the clipboard with EmptyClipboard once the same contents have sat there for the chosen time. The
copied text is only looked at (in memory) when "only secrets" is ticked; it is never shown, saved or sent.

Limits, stated in the app: Windows' own clipboard history (Win+V) and cloud clipboard keep their own copies,
which no program can remove one by one; the app reads those two settings and warns when they are on.
"""
from __future__ import annotations

import re
from datetime import datetime

from smallapps_win.spec import Result, fail, number

WATCH, NOW, STOP, STATUS = "Watch and clear after a timeout", "Clear the clipboard now", "Stop", "Show status"
ACTIONS = [WATCH, NOW, STOP, STATUS]
MIN_S, MAX_S = 5, 3600

_KEY_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),                    # OpenAI-style and similar secret keys
    re.compile(r"(ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}"),   # GitHub tokens
    re.compile(r"AKIA[0-9A-Z]{16}"),                          # AWS access key id
    re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}"),               # Slack tokens
    re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"),   # JSON web token
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),        # a pasted private key (may be many lines)
]


def timeout(value) -> int:
    """'30', '30s', '2m', '1:30', '1m 30s' -> seconds (5 to 3600)."""
    t = str(value or "").strip().lower().replace(" ", "")
    if not t:
        fail("Type how long to keep copied things, e.g. 30 (seconds) or 2m.")
    m = re.fullmatch(r"(\d+):([0-5]\d)", t)
    if m:
        secs = int(m[1]) * 60 + int(m[2])
    else:
        m = re.fullmatch(r"(?:(\d+)m(?:in)?)?(?:(\d+)s(?:ec)?)?", t)
        if m and (m[1] or m[2]):
            secs = int(m[1] or 0) * 60 + int(m[2] or 0)
        else:
            secs = int(number(t, "Clear after", integer=True))
    if not MIN_S <= secs <= MAX_S:
        fail(f"Clear after must be {MIN_S} seconds to {MAX_S // 60} minutes.")
    return secs


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def secret_kind(text: str) -> str:
    """Why the copied text looks secret ('' when it does not). Deliberately cautious: a sentence, an address or
    a phone number is left alone."""
    t = (text or "").strip()
    if not t or len(t) > 20000:
        return ""
    if any(p.search(t) for p in _KEY_PATTERNS):
        return "an access key or token"
    if "\n" in t:
        return ""
    if re.fullmatch(r"\d{5}-\d{7}-\d", t):
        return "a CNIC number"
    compact = re.sub(r"[ -]", "", t)
    if re.fullmatch(r"\d{13,19}", compact) and luhn_ok(compact):
        return "a card number"
    if re.fullmatch(r"\d{6}|\d{8}", t):
        return "a one-time code"
    if " " in t or not 8 <= len(t) <= 128:
        return ""
    classes = sum(bool(re.search(p, t)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if re.fullmatch(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+", t):
        return ""                        # a link or an e-mail address
    if classes >= 3:
        return "a password-like text"
    if re.fullmatch(r"[A-Fa-f0-9]{32,}|[A-Za-z0-9+/_-]{32,}={0,2}", t) and classes >= 2:
        return "a long key"
    return ""


class Clearer:
    """step(sequence number, time, kind) -> True when the clipboard should be emptied now.

    kind is what is on the clipboard: '' for nothing to clear (e.g. it is not a secret when only secrets are
    cleared), else a short description. A change resets the timer; after the app empties the clipboard, call
    cleared(new sequence number) so its own change is not timed again."""

    def __init__(self, limit_s: int):
        self.limit = limit_s
        self.seq = None
        self.since = None
        self.kind = ""
        self.cleared_count = 0

    def step(self, seq: int, now: datetime, kind: str) -> bool:
        if seq != self.seq:
            self.seq, self.since, self.kind = seq, now, kind
            return False
        return bool(self.kind) and (now - self.since).total_seconds() >= self.limit

    def seconds_left(self, now: datetime) -> float | None:
        if not self.kind or self.since is None:
            return None
        return max(0.0, self.limit - (now - self.since).total_seconds())

    def cleared(self, seq: int, now: datetime) -> None:
        self.seq, self.since, self.kind = seq, now, ""
        self.cleared_count += 1


def history_warning(history_on: bool | None, cloud_on: bool | None) -> str:
    """Windows keeps its own copies when clipboard history (Win+V) or cloud clipboard (sync) is on."""
    parts = []
    if history_on:
        parts.append("clipboard history (Win+V) is on, so Windows keeps its own copy of what you copy")
    if cloud_on:
        parts.append("cloud clipboard is on, so copies may go to your other devices")
    if not parts:
        return ""
    return ("Windows " + " and ".join(parts) + ". Turn them off in Settings > System > Clipboard, or use Clear "
            "there; password managers mark their copies so history skips them.")


def registry_flag(value) -> bool | None:
    """A DWORD read from HKCU\\Software\\Microsoft\\Clipboard (None when the value is missing)."""
    if value is None:
        return None
    try:
        return int(value) != 0
    except (TypeError, ValueError):
        return None


def describe(limit_s: int, only_secrets: bool) -> str:
    what = "text that looks like a password, key, card number or code" if only_secrets else "anything"
    return (f"Empty the clipboard {nice(limit_s)} after {what} is copied, while this app is open? Paste it before "
            "then; copying something else starts the time again.")


def nice(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    if not m:
        return f"{s} seconds"
    return f"{m} min" + (f" {s} s" if s else "")


def status(state: dict, now: datetime, warning: str) -> Result:
    c = state.get("clearer")
    items = [("Watching", "yes" if state.get("running") else "no")]
    if state.get("running") and c is not None:
        items.append(("Clears after", nice(c.limit) + (" (secrets only)" if state.get("only_secrets") else "")))
        left = c.seconds_left(now)
        items.append(("On the clipboard", c.kind or "nothing to clear"))
        items.append(("Clears in", "—" if left is None else f"{int(left + 0.999)} s"))
        items.append(("Cleared so far", str(c.cleared_count)))
    if state.get("error"):
        items.append(("Problem", state["error"]))
    return Result(items=items, note=warning or "Windows clipboard history and cloud clipboard are off, so nothing "
                                               "else keeps a copy.")
