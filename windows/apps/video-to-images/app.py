"""Video to Images — save every distinct picture (slide) from a video."""
import os
from pathlib import Path

import core
from smallapps_win.files import write_error_message
from smallapps_win.spec import Input, Result, fail, number

MODES = ["Distinct pictures (slides)", "One image every N seconds"]
VIDEO_TYPES = [("Videos", "*.mp4 *.mkv *.avi *.mov *.wmv *.webm *.m4v *.flv"), ("All files", "*.*")]


def output_folder(video: Path, chosen: str) -> Path:
    """Use the chosen folder, or '<video name> images' next to the video.

    Never mix results with an earlier run: if the folder already holds images,
    a new numbered folder is used instead, so nothing is overwritten.
    """
    base = Path(chosen.strip().strip('"')) if chosen.strip() else video.with_name(f"{video.stem} images")
    if base.exists() and not base.is_dir():
        fail(f"The save folder is a file, not a folder: {base}")
    target, n = base, 2
    while target.exists() and any(p.name.startswith("image_") for p in target.iterdir()):
        target = base.with_name(f"{base.name} ({n})")
        n += 1
    return target


def compute(v: dict) -> Result:
    src = v["video"].strip()
    if not src:
        fail("Choose a video file.")
    video = Path(src)
    if not video.is_file():
        fail(f"Video not found: {video}")
    mode = v.get("mode") or MODES[0]
    if mode not in MODES:
        fail("Choose what to extract.")
    fmt = "jpg" if v["format"].startswith("JPG") else "png"
    if mode == MODES[1]:
        every = number(v.get("every", "1"), "Interval (seconds)", minimum=0.05, maximum=86400)
    else:
        settings = core.Settings(
            sensitivity=int(number(v["sensitivity"], "Sensitivity", integer=True, minimum=1, maximum=10)),
            min_seconds=number(v["min_seconds"], "Minimum time on screen (seconds)", minimum=0.1, maximum=600),
            remove_duplicates=bool(v["dedupe"]),
            skip_blank=bool(v["skip_blank"]),
            image_format=fmt,
        )
    out = output_folder(video, v["out"])
    try:
        if mode == MODES[1]:
            r = core.extract_every(str(video), str(out), every, fmt)
        else:
            r = core.extract_images(str(video), str(out), settings)
    except core.Cancelled:
        fail("Cancelled.")
    except core.WriteError as e:
        fail(write_error_message(Path(e.path), e.error))
    except (OSError, RuntimeError, ValueError, cv2_error()) as e:
        fail(f"Could not read the video: {e}")
    rows = []
    for p in r.saved_files:
        n = int(Path(p).name.split("_")[1])          # image_<n>_at_...
        c = r.candidates[n - 1]
        rows.append([n, core.clock(c.start_s),
                     f"{c.duration:.1f}s" if mode == MODES[0] else "—", Path(p).name])
    dropped = ", ".join(f"{k}: {n}" for k, n in r.dropped.items() if n) or "none"
    hint = ("Try a higher sensitivity or a shorter minimum time." if mode == MODES[0]
            else "The video may be empty or unreadable.")
    return Result(
        items=[("Images saved", str(len(r.saved_files))), ("Folder", str(out) if r.saved_files else "— (nothing saved)"),
               ("Video length", f"{int(r.video_seconds // 60)}m {int(r.video_seconds % 60)}s"),
               ("Skipped", dropped)],
        columns=["#", "Appears at", "On screen", "File"], rows=rows,
        note="" if r.saved_files else f"No images found. {hint}")


def cv2_error():
    import cv2
    return cv2.error


SPEC = {
    "slug": "video-to-images",
    "name": "Video to Images",
    "tagline": "Extract frames or slides from videos",
    "button": "Extract images",
    "inputs": [
        Input("video", "Video file", "file", filetypes=VIDEO_TYPES),
        Input("out", "Save to folder (empty = next to the video)", "folder"),
        Input("mode", "What to save", "select", value=MODES[0], options=MODES),
        Input("every", "Interval for 'every N seconds' (seconds)", value="1"),
        Input("sensitivity", "Sensitivity (1 = only big changes, 10 = tiny changes)", value="5"),
        Input("min_seconds", "Minimum time on screen (seconds)", value="0.3"),
        Input("dedupe", "Remove pictures that appear again later", "check", value=True),
        Input("skip_blank", "Skip blank black or white screens", "check", value=True),
        Input("format", "Image format", "select", value="PNG (lossless)", options=["PNG (lossless)", "JPG (smaller files)"]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
