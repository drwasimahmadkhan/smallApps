"""Pronunciation Practice — hear words spoken by Windows voices, say them back, and log how you did."""
import base64
import os
import subprocess
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def _powershell(script: str, timeout: int) -> tuple[int, str]:
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"Speaking took longer than {timeout} seconds and was stopped. Practise fewer words at a time.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    return done.returncode, (done.stdout or b"").decode("utf-8", errors="replace")


def _voices() -> list:
    code, out = _powershell(core.LIST_SCRIPT, 60)
    return core.parse_voices(out) if code == 0 else []


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    if action in (core.LOG, core.PROGRESS):
        return core.run(v, date.today())
    if os.name != "nt":
        fail("Speaking uses the voices built into Windows, so it works on Windows only.")
    voices = _voices()
    if action == core.VOICES:
        if not voices:
            fail("Windows lists no speech voices. Add one in Settings > Time & language > Speech.")
        rows = [[x["name"], x["culture"], x["gender"], "yes" if x["enabled"] else "no"] for x in voices]
        return Result(items=[("Voices installed", str(len(voices))),
                             ("Languages", ", ".join(sorted({x["culture"] for x in voices if x["culture"]}))),
                             ("Default", "the voice chosen in Windows speech settings")],
                      columns=["Voice", "Language", "Gender", "Usable"], rows=rows,
                      note="Type part of a name (like Zira or Hazel) in Voice to use it.")
    items = core.words(v.get("words"))
    speed, times, gap = core.rate(v.get("rate")), core.repeats(v.get("times")), core.pause(v.get("pause"))
    voice = core.pick_voice(voices, v.get("voice"))
    spell = action == core.SPELL
    limit = core.seconds_needed(items, spell, times, gap, speed)
    _, out = _powershell(core.speak_script(items, spell, times, gap, speed, voice), limit)
    said = core.parse_spoken(out, len(items))
    rows = [[i, w, core.spelled(w) if spell else "", "said" if i <= said else "not said"]
            for i, w in enumerate(items, 1)]
    return Result(items=[("Words said", f"{said} of {len(items)}"), ("Voice", voice or "Windows default"),
                         ("Speed", f"{speed:+d} (0 = normal)"), ("Each word", f"{times} time(s), then {gap:g} s pause")],
                  columns=["#", "Word", "Spelled", "Status"], rows=rows,
                  note="Say each word back in the pause. Then type the ones you found hard under 'Words I found "
                       "hard' and choose 'Log this round'.")


SPEC = {
    "slug": "pronunciation-practice",
    "name": "Pronunciation Practice",
    "tagline": "Hear and repeat words",
    "button": "Go",
    "inputs": [
        Input("words", "Words to practise (one per line)", "multiline",
              value="schedule\nWednesday\ncomfortable\nvegetable\nthorough",
              help="Words or short phrases, up to 100"),
        Input("action", "What to do", "select", value=core.SPEAK, options=core.ACTIONS),
        Input("rate", "Speed (-10 slowest, 0 normal, 10 fastest)", "number", value="-2"),
        Input("times", "Say each word (times)", "number", value="2", help="1 to 5"),
        Input("pause", "Pause after each word (seconds)", "number", value="3", help="Time to say it back, 0 to 10"),
        Input("voice", "Voice (optional)", help="Part of a voice name, like Zira or Hazel; empty = Windows default. "
                                               "Use a voice of the word's language"),
        Input("hard", "Words I found hard (for the log)", "multiline",
              help="One per line, spelled as in the list. The others are logged as said well"),
        Input("log", "Practice log (.csv)", "file", value=str(Path.home() / "Documents" / "Pronunciation log.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Rounds are added to the end of this file. Type a new name to start a new log"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
