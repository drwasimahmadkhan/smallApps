"""Audio Normalizer — bring WAV files to the same loudness (LUFS) or peak level, never overwriting."""
import core
from smallapps_win.spec import Input, Result

WAV = [("WAV audio", "*.wav *.wave"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    r = core.run(v)
    cols = ["File", "Loudness before", "Peak before", "Gain", "Loudness after", "Peak after", "Result"]
    if r["measure_only"]:
        items = [("Files measured", str(r["files"] - r["failed"])), ("Could not be read", str(r["failed"])),
                 ("Written", "nothing (measure only)")]
        cols[-1] = "Details"
    else:
        after = [a for a in r["after"] if a != float("-inf")]
        spread = f"{max(after) - min(after):.1f} LU" if len(after) > 1 else "-"
        items = [("Files normalized", str(r["done"])), ("Skipped", str(r["failed"])),
                 ("Loudness spread after", spread), ("Saved in", r["out"] or "-")]
    note = ("Loudness in LUFS per ITU-R BS.1770 (K-weighted, gated). Peaks are sample peaks, not true peaks. "
            "WAV files only; originals are never changed.")
    if r["links"]:
        note += f" {r['links']} linked folder(s) or file(s) were not followed."
    return Result(items=items, columns=cols, rows=r["rows"], note=note)


SPEC = {
    "slug": "audio-normalizer",
    "name": "Audio Normalizer",
    "tagline": "Even out loudness of audio files",
    "button": "Normalize",
    "inputs": [
        Input("files", "WAV files (separated by ;)", "files", filetypes=WAV,
              help="WAV only: MP3 and other compressed files cannot be read by this app"),
        Input("folder", "Or a folder of WAV files", "folder"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("mode", "Make them equal by", "select", value=core.LOUDNESS, options=core.MODES),
        Input("target", "Target loudness (LUFS)", "number", value=-16,
              help="-16 suits podcasts and voice, -14 music for streaming, -23 broadcast (EBU R128)"),
        Input("ceiling", "Highest peak allowed (dBFS)", "number", value=-1,
              help="In peak mode every file's loudest sample is set to this level"),
        Input("measure_only", "Only measure (write nothing)", "check", value=False),
        Input("out", "Save in folder (empty = a 'Normalized' folder next to the first file)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
