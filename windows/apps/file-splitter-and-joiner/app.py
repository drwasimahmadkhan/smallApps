"""File Splitter & Joiner — split big files into parts and join them back."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail, human_size, number

MODES = ["Split a file into parts", "Join parts back into one file"]
UNITS = list(core.UNITS)


def _out_dir(value: str, default: Path) -> Path:
    v = (value or "").strip().strip('"')
    p = Path(v) if v else default
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    return p


def compute(v: dict) -> Result:
    if v["mode"] not in MODES:
        fail("Choose split or join.")
    src = split_paths(v["file"], "file")[0]
    out = _out_dir(v["out"], src.parent)
    if v["mode"] == MODES[0]:
        if v["unit"] not in core.UNITS:
            fail("Choose KB, MB or GB for the part size.")
        size = number(v["size"], "Part size", positive=True, maximum=1024 ** 4 / core.UNITS[v["unit"]])
        part_bytes = int(size * core.UNITS[v["unit"]])
        if part_bytes < 1024:
            fail("Part size must be at least 1 KB.")
        parts, digest = core.split(src, part_bytes, out)
        rows = [[i, p.name, human_size(n), f"{n:,}"] for i, (p, n) in enumerate(parts, 1)]
        return Result(items=[("Parts made", str(len(parts))), ("Original size", human_size(src.stat().st_size)),
                             ("Part size", human_size(part_bytes)), ("Saved in", str(out)),
                             ("SHA-256 of the original", digest)],
                      columns=["#", "Part", "Size", "Bytes"], rows=rows,
                      note=f"The original file was not changed. Keep {src.name}.sha256 with the parts so joining "
                           "can check the result. To join, choose the .001 file.")
    res = core.join(src, out)
    rows = [[i, p.name, human_size(n), f"{n:,}"] for i, (p, n) in enumerate(res["parts"], 1)]
    return Result(items=[("Joined file", str(res["dest"])), ("Size", human_size(res["size"])),
                         ("Parts joined", str(len(res["parts"]))), ("Check", res["check"])],
                  columns=["#", "Part", "Size", "Bytes"], rows=rows,
                  note="The parts were not changed or deleted."
                       + ("" if res["ok"] else " The joined file " + res["check"] + "."))


SPEC = {
    "slug": "file-splitter-and-joiner",
    "name": "File Splitter & Joiner",
    "tagline": "Split big files into parts and join them back",
    "button": "Run",
    "inputs": [
        Input("mode", "What to do", "select", value=MODES[0], options=MODES),
        Input("file", "File (to join, pick the part ending in .001)", "file"),
        Input("size", "Part size (for splitting)", value="25",
              help="Email: use 18 MB for a 25 MB limit (attachments grow about a third when sent). "
                   "FAT32 USB stick: use 4095 MB (it cannot hold a 4 GB file)."),
        Input("unit", "Part size unit", "select", value="MB", options=UNITS),
        Input("out", "Save into folder (empty = same folder as the file)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
