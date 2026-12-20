"""Subtitle Converter — convert subtitles between SRT and WebVTT (VTT)."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.spec import Input, InputError, Result, fail

FILETYPES = [("Subtitles", "*.srt *.vtt"), ("All files", "*.*")]
MAX_BYTES = 20 * 1024 * 1024


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "subtitle files", suffixes=(".srt", ".vtt"))
    target = v.get("target") or core.TARGETS[0]
    if target not in core.TARGETS:
        fail("Choose what to convert to.")
    enc_label = v.get("encoding") or next(iter(core.ENCODINGS))
    if enc_label not in core.ENCODINGS:
        fail("Choose the text encoding for old subtitle files.")
    folder = (v.get("out") or "").strip().strip('"')
    out_dir = Path(folder) if folder else None
    if out_dir is not None:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(f"Cannot use the folder {out_dir}: {e.strerror or e}.")
    rows, ok = [], 0
    for p in paths:
        src = p.suffix.lower().lstrip(".")
        dst = {core.TARGETS[1]: "vtt", core.TARGETS[2]: "srt"}.get(target, "srt" if src == "vtt" else "vtt")
        try:
            if p.stat().st_size > MAX_BYTES:
                raise ValueError("file is larger than 20 MB, which is too big for a subtitle file")
            text, used = core.decode(p.read_bytes(), core.ENCODINGS[enc_label])
            new, n = core.convert(text, src, dst)
        except (OSError, ValueError, InputError) as e:
            rows.append([p.name, f"Skipped: {e}", "", ""])
            continue
        dest = unique_path((out_dir or p.parent) / f"{p.stem}.{dst}")
        tmp = dest.with_name(dest.name + ".part")
        try:
            # SRT gets a UTF-8 BOM so older Windows players and TVs read Urdu and accents correctly.
            tmp.write_bytes(new.encode("utf-8-sig" if dst == "srt" else "utf-8"))
            tmp.replace(dest)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            rows.append([p.name, f"Could not save: {e.strerror or e}", "", ""])
            continue
        ok += 1
        rows.append([p.name, dest.name, n, f"{used} → UTF-8"])
    return Result(items=[("Files converted", f"{ok} of {len(paths)}"), ("Skipped", str(len(paths) - ok)),
                         ("Saved in", str(out_dir) if out_dir else "next to each file")],
                  columns=["File", "Saved as", "Subtitles", "Text encoding"], rows=rows,
                  note="Your original files are unchanged. Colours, fonts and screen positions are dropped "
                       "where the other format cannot show them; bold, italic and underline are kept.")


SPEC = {
    "slug": "subtitle-converter",
    "name": "Subtitle Converter",
    "tagline": "Convert SRT and VTT",
    "button": "Convert",
    "inputs": [
        Input("files", "Subtitle files (.srt or .vtt)", "files", filetypes=FILETYPES),
        Input("target", "Convert to", "select", value=core.TARGETS[0], options=core.TARGETS),
        Input("encoding", "Text encoding of old files that are not UTF-8", "select",
              value=next(iter(core.ENCODINGS)), options=list(core.ENCODINGS),
              help="Only used when a file is not UTF-8; pick the language the subtitles are written in"),
        Input("out", "Save into folder (empty = next to each file)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
