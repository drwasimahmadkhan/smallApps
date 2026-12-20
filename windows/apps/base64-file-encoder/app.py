"""Base64 File Encoder — encode files to Base64."""
from pathlib import Path

import core
from smallapps_win.files import (is_write_error, move_no_replace, remove_partial, split_paths, unique_path,
                                 write_error_message)
from smallapps_win.spec import Input, Result, fail, human_size

MODES = ["Encode files to Base64", "Decode Base64 back to files"]
SHOW_LIMIT = 1_000_000  # characters of Base64 shown in the window; bigger results are saved to a file


def _out_dir(v: dict, src: Path) -> Path:
    d = (v["out_dir"] or "").strip().strip('"')
    if not d:
        return src.parent
    p = Path(d)
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    return p


def save_new(out: Path, data: bytes, done_before: str = "") -> None:
    """Write through a temporary .part file, so a failed save (disk full) leaves no half file, and never
    replace a file that appeared at `out` meanwhile."""
    tmp = unique_path(out.with_name(out.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared while it was being saved, so it was left as it is. Run again."
             + done_before)
    except OSError as e:
        remove_partial(tmp)
        fail((write_error_message(out, e) if is_write_error(e) else f"Could not save {out.name} ({e}).") + done_before)


def compute(v: dict) -> Result:
    if v["mode"] not in MODES:
        fail("Choose Encode or Decode.")
    encode = v["mode"] == MODES[0]
    pasted = (v["pasted"] or "").strip()
    has_files = bool((v["files"] or "").strip())
    if not has_files and not (pasted and not encode):
        fail("Choose the files to encode." if encode else "Choose Base64 text files, or paste Base64 text.")
    paths = split_paths(v["files"], "files") if has_files else []
    if len(paths) > 1000:
        fail("Choose at most 1,000 files at a time.")
    if sum(p.stat().st_size for p in paths) > 4 * core.MAX_MB * 1024 * 1024:
        fail(f"Together the files are over {4 * core.MAX_MB} MB. Convert them in smaller groups.")
    save = bool(v["save"]) or not encode  # decoding always writes the original file back
    rows, text_out, total_in, total_out, notes = [], None, 0, 0, []
    if encode:
        if v["format"] not in core.FORMATS:
            fail("Choose a Base64 format.")
        many = len(paths) > 1
        for p in paths:
            data = core.read_limited(p)
            b64 = core.encode(data, v["format"], p.name)
            saved = ""
            if save or many or len(b64) > SHOW_LIMIT:
                out = unique_path(_out_dir(v, p) / (p.name + ".b64.txt"))
                save_new(out, b64.encode("ascii"), " Files before it in the list were done." if rows else "")
                saved = str(out)
            if not many and len(b64) <= SHOW_LIMIT:
                text_out = b64
            rows.append([p.name, human_size(len(data)), f"{len(b64):,} characters", saved or "(shown below)"])
            total_in += len(data)
            total_out += len(b64)
        if many:
            notes.append("Several files were chosen, so each result was saved as a .b64.txt file.")
        elif text_out is None:
            notes.append(f"The result is over {SHOW_LIMIT:,} characters, so it was saved to a file instead of shown.")
    else:
        jobs = [(p.name, p, core.as_text(core.read_limited(p))) for p in paths]
        if pasted:
            jobs.append(("(pasted text)", None, pasted))
        decoded = [(label, p, *core.decode(t, label if p is None else p.name)) for label, p, t in jobs]
        for label, p, data, mime in decoded:
            if p is None:
                if not (v["out_dir"] or "").strip().strip('"'):
                    fail("Choose an output folder for the decoded pasted text.")
                out = unique_path(_out_dir(v, Path()) / ("decoded" + core.guess_ext(data, mime)))
            else:
                out = unique_path(_out_dir(v, p) / core.decoded_name(p, data, mime))
            save_new(out, data, " Files before it in the list were done." if rows else "")
            rows.append([label, human_size(len(data)), mime or "-", str(out)])
            total_in += len(data)
            total_out += len(data)
        notes.append("Existing files are never replaced: a new name like 'photo (2).jpg' is used instead.")
    items = [("Files done", str(len(rows))), ("Original size", human_size(total_in))]
    if encode:
        items.append(("Base64 size", f"{total_out:,} characters"))
        items.append(("Growth", f"{total_out / total_in * 100 - 100:.1f}% bigger" if total_in else "-"))
    else:
        items.append(("Type found", ", ".join(sorted({r[2] for r in rows if r[2] != '-'})) or "from file signature"))
    cols = ["File", "Size", "Base64 length", "Saved as"] if encode else ["Source", "Decoded size", "Data URI type", "Saved as"]
    return Result(items=items, columns=cols, rows=rows, text=text_out, note=" ".join(n for n in notes if n))


SPEC = {
    "slug": "base64-file-encoder",
    "name": "Base64 File Encoder",
    "tagline": "Encode files to Base64",
    "button": "Convert",
    "inputs": [
        Input("files", "Files", "files", help=f"Any files up to {core.MAX_MB} MB each. To decode, pick .b64.txt files"),
        Input("mode", "Direction", "select", MODES[0], options=MODES),
        Input("format", "Base64 format (when encoding)", "select", core.FORMATS[0], options=core.FORMATS),
        Input("save", "Also save the Base64 as a .b64.txt file", "check", False),
        Input("out_dir", "Output folder (optional)", "folder", help="Blank = next to each file"),
        Input("pasted", "Or paste Base64 to decode", "multiline", value="",
              help="A data:image/png;base64,... text also works"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
