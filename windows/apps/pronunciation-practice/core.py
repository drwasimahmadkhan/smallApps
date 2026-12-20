"""Pronunciation Practice core: the word list, the speech script, and a practice log you mark yourself.

The words are spoken by the voices installed in Windows (System.Speech, the SAPI voices listed in Settings >
Time & language > Speech), at the speed you choose, each one said a few times with a pause after it so you can
say it back. Spelling mode says the letters first, then the word.

The app does not record or score your voice: Windows has no honest way to grade pronunciation offline. You
mark yourself instead: after a round, type the words you found hard and log the round. The log is a CSV file
you choose (Date, Word, Result), only ever added to, and the progress view reads it back: how often you
practised each word, how often it was hard, and which words to practise next (hard last time first, then the
hardest overall, then the ones you have not practised for longest).

A voice speaks its own language: an English voice reads Urdu or Arabic letters badly or skips them. Install a
voice for that language in Windows settings first; "List voices" shows what is installed.
"""
from __future__ import annotations

import base64
import csv
import io
import json
import re
from datetime import date
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import InputError, Result, fail, number

SPEAK, SPELL, VOICES, LOG, PROGRESS = ("Speak the words", "Spell, then speak the words", "List installed voices",
                                       "Log this round (mark hard words)", "Show my progress")
ACTIONS = [SPEAK, SPELL, VOICES, LOG, PROGRESS]
COLUMNS = ["Date", "Word", "Result"]
GOOD, HARD = "good", "hard"
MAX_WORDS, MAX_LEN = 100, 60
MAX_FILE = 5 * 1024 * 1024
CSV_TYPES = [("CSV log", "*.csv"), ("All files", "*.*")]


# ---------- inputs ----------

def words(value) -> list[str]:
    """One word or short phrase per line; blank lines and repeats (any case) left out."""
    out, seen = [], set()
    for n, line in enumerate(str(value or "").splitlines(), 1):
        w = " ".join(line.split())
        if not w:
            continue
        if len(w) > MAX_LEN:
            fail(f"Line {n} is too long ({len(w)} characters). Put one word or short phrase per line "
                 f"(at most {MAX_LEN} characters).")
        if not re.search(r"\w", w):
            fail(f"Line {n} (\"{w}\") has no letters to say.")
        if w.casefold() not in seen:
            seen.add(w.casefold())
            out.append(w)
    if not out:
        fail("Type the words to practise, one per line.")
    if len(out) > MAX_WORDS:
        fail(f"That is {len(out)} words; practise at most {MAX_WORDS} in one round.")
    return out


def rate(value) -> int:
    return int(number(value, "Speed", integer=True, minimum=-10, maximum=10))


def repeats(value) -> int:
    return int(number(value, "Say each word (times)", integer=True, minimum=1, maximum=5))


def pause(value) -> float:
    return float(number(value, "Pause after each word (seconds)", minimum=0, maximum=10))


def spelled(word: str) -> str:
    """'Wednesday' -> 'W, E, D, N, E, S, D, A, Y' (letters only; a voice reads a lone capital as its name)."""
    letters = [c.upper() for c in word if c.isalpha()]
    return ", ".join(letters)


def plan(items: list[str], spell: bool, times: int) -> list[str]:
    """What is said for each word, in order (spelling first in spelling mode)."""
    out = []
    for w in items:
        if spell and spelled(w):
            out.append(spelled(w))
        out.extend([w] * times)
    return out


def seconds_needed(items: list[str], spell: bool, times: int, gap: float, speed: int) -> int:
    """A generous estimate of the seconds the speech takes (for the time limit): about a second per 8 letters
    at normal speed, up to 3 times as long at the slowest speed, plus the pauses."""
    slow = 1 + max(0, -speed) * 0.2
    said = sum(1 + len(s) / 8 for s in plan(items, spell, times))
    return int(said * slow * 1.5 + len(items) * gap + 30)


# ---------- voices ----------

LIST_SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
               "ConvertTo-Json -Compress -InputObject @($s.GetInstalledVoices() | ForEach-Object { [pscustomobject]@{ "
               "Name = $_.VoiceInfo.Name; Culture = [string]$_.VoiceInfo.Culture; Gender = [string]$_.VoiceInfo.Gender; "
               "Enabled = [bool]$_.Enabled } }); $s.Dispose()")


def parse_voices(text: str) -> list[dict]:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave a list of voices the app could not read.")
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if isinstance(d, dict) and d.get("Name"):
            out.append({"name": str(d["Name"]), "culture": str(d.get("Culture") or ""),
                        "gender": str(d.get("Gender") or ""), "enabled": d.get("Enabled") is not False})
    return out


def pick_voice(voices: list[dict], wanted: str) -> str:
    """The installed voice whose name or language contains what was typed ('' = Windows' default voice)."""
    w = " ".join(str(wanted or "").split()).casefold()
    if not w:
        return ""
    usable = [v for v in voices if v["enabled"]]
    exact = [v for v in usable if v["name"].casefold() == w]
    hits = exact or [v for v in usable if w in v["name"].casefold() or w == v["culture"].casefold()]
    if not hits:
        names = ", ".join(v["name"] for v in usable) or "none"
        fail(f"No installed voice matches \"{wanted}\". Installed: {names}.")
    if len(hits) > 1:
        fail(f"\"{wanted}\" matches {len(hits)} voices ({', '.join(v['name'] for v in hits)}). Type more of the name.")
    return hits[0]["name"]


SPEAK_SCRIPT = r"""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$job = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__JOB__')))
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  if ([string]$job.voice) { try { $s.SelectVoice([string]$job.voice) } catch { Write-Output "NOVOICE"; exit 3 } }
  try { $s.SetOutputToDefaultAudioDevice() } catch { Write-Output "NOAUDIO"; exit 4 }
  $s.Rate = [int]$job.rate
  $i = 0
  foreach ($w in $job.words) {
    foreach ($line in $w.say) { $s.Speak([string]$line); Start-Sleep -Milliseconds 350 }
    Start-Sleep -Milliseconds ([int]$job.pause_ms)
    Write-Output ("SAID`t" + $i)
    $i++
  }
} finally { $s.Dispose() }
"""


def speak_script(items: list[str], spell: bool, times: int, gap: float, speed: int, voice: str) -> str:
    """PowerShell that says every word. Words and the voice name travel as base64 JSON, never as script text."""
    job = {"voice": voice, "rate": speed, "pause_ms": int(round(gap * 1000)),
           "words": [{"say": plan([w], spell, times)} for w in items]}
    data = base64.b64encode(json.dumps(job, ensure_ascii=True).encode("utf-8")).decode("ascii")
    return SPEAK_SCRIPT.replace("__JOB__", data)


def parse_spoken(text: str, count: int) -> int:
    """How many words were said, from the script output (a missing voice or sound output is refused plainly)."""
    lines = (text or "").replace("\r", "").split("\n")
    if "NOVOICE" in lines:
        fail("Windows could not use that voice. Choose another one (List installed voices).")
    if "NOAUDIO" in lines:
        fail("Windows has no sound output to speak through. Plug in speakers or headphones and try again.")
    return min(count, sum(1 for l in lines if l.startswith("SAID\t")))


# ---------- the practice log ----------

def log_path(value, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the practice log (a .csv file; type a new name to start a new log).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the practice log a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a practice log.")
    if must_exist and not p.is_file():
        fail(f"There is no practice log at {p} yet. Log a round first.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def read_log(path: Path) -> list[tuple[date, str, str]]:
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a practice log.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is really an Excel file. In Excel use Save As, CSV UTF-8.")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("cp1252", errors="replace")
    rows = [r for r in csv.reader(io.StringIO(body, newline="")) if any(c.strip() for c in r)]
    if not rows:
        return []
    head = [c.strip().lower() for c in rows[0]]
    if head[:3] != [c.lower() for c in COLUMNS]:
        fail(f"{path.name} is not a practice log: its first row should be {', '.join(COLUMNS)}.")
    out = []
    for n, r in enumerate(rows[1:], 2):
        r = (r + ["", "", ""])[:3]
        try:
            d = date.fromisoformat(r[0].strip())
        except ValueError:
            fail(f"Row {n} of {path.name}: \"{r[0]}\" is not a date like 2026-12-17.")
        w = " ".join(r[1].lstrip("'").split())
        res = r[2].strip().lower()
        if not w or res not in (GOOD, HARD):
            fail(f"Row {n} of {path.name}: it needs a word and a result of {GOOD} or {HARD}.")
        out.append((d, w, res))
    return out


def append_rows(path: Path, rows: list[list[str]]) -> None:
    """Add rows at the end (a new log gets the header), then read the log back; if it cannot be read the
    file is put back exactly as it was."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed:
        w.writerow(COLUMNS)
    w.writerows([[csv_safe_cell(c) for c in r] for r in rows])
    try:
        if existed:
            with open(path, "rb") as f:
                f.seek(max(0, size - 1))
                last = f.read(1)
            data = ("\r\n" if size and last not in (b"\n", b"\r") else "") + buf.getvalue()
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
        else:
            with open(path, "x", encoding="utf-8-sig", newline="") as f:
                f.write(buf.getvalue())
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:
        read_log(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            else:
                path.unlink()
        except OSError:
            pass
        fail(f"The round was not logged, because the log would then be unreadable: {e}")


def round_rows(items: list[str], hard_text, day: date) -> list[list[str]]:
    """A row per word of the round: hard if it is in the hard list, else good. A hard word that is not in the
    round is refused (usually a typo)."""
    hard = {" ".join(l.split()).casefold() for l in str(hard_text or "").splitlines() if l.strip()}
    known = {w.casefold() for w in items}
    stray = sorted(h for h in hard if h not in known)
    if stray:
        fail(f"\"{stray[0]}\" is marked hard but is not in the word list. Check the spelling.")
    return [[day.isoformat(), w, HARD if w.casefold() in hard else GOOD] for w in items]


def progress(entries: list[tuple[date, str, str]], today: date) -> list[dict]:
    """Per word: practised, hard, last date, last result, ordered by what to practise next."""
    by: dict[str, dict] = {}
    for d, w, res in sorted(entries, key=lambda e: e[0]):
        k = w.casefold()
        s = by.setdefault(k, {"word": w, "times": 0, "hard": 0, "last": d, "last_result": res})
        s["times"] += 1
        s["hard"] += res == HARD
        if d >= s["last"]:
            s["last"], s["last_result"] = d, res
    out = list(by.values())
    for s in out:
        s["days"] = max(0, (today - s["last"]).days)
    out.sort(key=lambda s: (s["last_result"] != HARD, -s["hard"] / s["times"], -s["days"], s["word"].casefold()))
    return out


# ---------- the whole job ----------

def run(v: dict, today: date) -> Result:
    """Everything that does not speak: logging and progress (speaking is done in app.py with speak_script)."""
    action = v.get("action")
    if action == LOG:
        items = words(v.get("words"))
        path = log_path(v.get("log"), must_exist=False)
        rows = round_rows(items, v.get("hard"), today)
        append_rows(path, rows)
        hard = sum(1 for r in rows if r[2] == HARD)
        return Result(items=[("Logged", f"{len(rows)} words"), ("Hard this time", str(hard)),
                             ("Said well", str(len(rows) - hard)), ("Log", str(path))],
                      columns=["Date", "Word", "Result"], rows=rows,
                      note="Practise the hard words again tomorrow: Show my progress lists them first.")
    if action == PROGRESS:
        path = log_path(v.get("log"), must_exist=True)
        stats = progress(read_log(path), today)
        if not stats:
            fail(f"{path.name} has no practice logged yet.")
        rows = [[s["word"], s["times"], s["hard"], f"{round(100 * (s['times'] - s['hard']) / s['times'])}%",
                 s["last"].isoformat(), s["last_result"]] for s in stats]
        nxt = [s["word"] for s in stats if s["last_result"] == HARD or s["hard"]][:20]
        mastered = sum(1 for s in stats if s["times"] >= 3 and s["hard"] == 0)
        return Result(items=[("Words practised", str(len(stats))),
                             ("Rounds logged", str(len({d for d, _, _ in read_log(path)}))),
                             ("Hard last time", str(sum(1 for s in stats if s["last_result"] == HARD))),
                             ("Said well 3+ times, never hard", str(mastered))],
                      columns=["Word", "Practised", "Hard", "Said well", "Last practised", "Last time"], rows=rows,
                      text="\n".join(nxt) if nxt else None,
                      note=("The words above the table (hard ones first) can be pasted into the word list for the "
                            "next round." if nxt else "No word was hard: add new words to practise."))
    fail("Choose what to do.")
