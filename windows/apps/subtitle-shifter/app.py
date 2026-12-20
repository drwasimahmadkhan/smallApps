"""Subtitle Shifter — move SRT subtitles earlier or later, or fix a frame-rate mismatch."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.spec import Input, InputError, Result, fail, number

FILETYPES = [("SRT subtitles", "*.srt"), ("All files", "*.*")]
MAX_BYTES = 20 * 1024 * 1024


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "SRT files", suffixes=(".srt",))
    shift = core.parse_shift(v["shift"])
    start_at = int(number(v.get("from_number") or "1", "Start from subtitle number", integer=True,
                          minimum=1, maximum=1_000_000))
    rate = v.get("fps") or next(iter(core.FPS))
    if rate not in core.FPS:
        fail("Choose a frame rate change.")
    pair = core.FPS[rate]
    ratio = pair[0] / pair[1] if pair else 1.0
    if shift == 0 and ratio == 1.0:
        fail("Enter a shift other than 0, or choose a frame rate change.")
    folder = (v.get("out") or "").strip().strip('"')
    out_dir = Path(folder) if folder else None
    if out_dir is not None:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(f"Cannot use the folder {out_dir}: {e.strerror or e}.")
    rows, ok = [], 0
    for p in paths:
        try:
            if p.stat().st_size > MAX_BYTES:
                raise ValueError("file is larger than 20 MB, which is too big for a subtitle file")
            text, enc = core.decode(p.read_bytes())
            new, rep = core.shift_srt(text, shift, start_at, ratio)
        except (OSError, ValueError, InputError) as e:
            rows.append([p.name, f"Skipped: {e}", "", "", ""])
            continue
        dest = unique_path((out_dir / p.name) if out_dir else p.with_name(f"{p.stem} (shifted).srt"))
        tmp = dest.with_name(dest.name + ".part")
        try:
            tmp.write_bytes(core.encode(new, enc))
            tmp.replace(dest)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            rows.append([p.name, f"Could not save: {e.strerror or e}", "", "", ""])
            continue
        ok += 1
        notes = []
        if rep["removed"]:
            notes.append(f"{rep['removed']} removed (before 0:00)")
        if rep["clipped"]:
            notes.append(f"{rep['clipped']} now start at 0:00")
        first = core.fmt(rep["first"]) if rep["first"] is not None else "—"
        rows.append([p.name, dest.name, f"{rep['shifted']} of {rep['cues']}", first, "; ".join(notes) or "—"])
    sign = "later" if shift > 0 else "earlier"
    return Result(items=[("Files saved", f"{ok} of {len(paths)}"),
                         ("Shift", f"{abs(shift) / 1000:g} s {sign}" if shift else "none"),
                         ("Frame rate", rate), ("Starting at subtitle", str(start_at))],
                  columns=["File", "Saved as", "Subtitles shifted", "First subtitle now at", "Notes"],
                  rows=rows, note="Your original subtitle files are unchanged.")


SPEC = {
    "slug": "subtitle-shifter",
    "name": "Subtitle Shifter",
    "tagline": "Shift SRT subtitle timing",
    "button": "Shift subtitles",
    "inputs": [
        Input("files", "SRT subtitle files", "files", filetypes=FILETYPES),
        Input("shift", "Shift by (seconds; minus = earlier)", value="0",
              help="Positive shows subtitles later, negative earlier. 2.5, -1.2 or -1:30 all work"),
        Input("from_number", "Start from subtitle number", value="1",
              help="Leave 1 to shift all; use a later number if only the part after an ad break is off"),
        Input("fps", "Frame rate change", "select", value=next(iter(core.FPS)), options=list(core.FPS)),
        Input("out", "Save into folder (empty = next to each file as '<name> (shifted).srt')", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
