"""Video Cutter — cut clips out of a video with FFmpeg, by copying (no re-encoding) or re-encoding for exact cuts."""
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

VIDEO_TYPES = [("Videos", "*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.flv *.3gp *.ts *.mts"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    src = str(v.get("video", "")).strip().strip('"')
    if not src:
        fail("Choose the video to cut.")
    if not Path(src).is_file():
        fail(f"Video not found: {src}")
    folder = need_folder(v.get("out", ""), "save folder") if str(v.get("out", "")).strip() else None
    ffmpeg = core.find_ffmpeg(v.get("ffmpeg", ""))
    return core.cut(ffmpeg, Path(src), v.get("clips", ""), v.get("mode", ""), folder, dry_run=bool(v.get("dry_run")))


SPEC = {
    "slug": "video-cutter",
    "name": "Video Cutter",
    "tagline": "Trim video clips without re-encoding",
    "button": "Cut",
    "inputs": [
        Input("video", "Video file", "file", filetypes=VIDEO_TYPES),
        Input("clips", "Parts to keep (start - end, one clip per line)", "multiline", "0:00 - 0:30",
              help="Times as 1:30, 01:02:03 or 90 (seconds). Leave the end empty or write 'end' to go to the end. "
                   "Add | name to choose the file name, e.g. 2:10 - 3:05 | Speech."),
        Input("mode", "How to cut", "select", value=core.MODES[0], options=core.MODES,
              help=core.COPY_NOTE),
        Input("out", "Save to folder (empty = next to the video)", "folder"),
        Input("ffmpeg", "FFmpeg program (ffmpeg.exe)", "file",
              filetypes=[("ffmpeg.exe", "ffmpeg.exe"), ("Programs", "*.exe")],
              help="Empty = look next to this app, on PATH, in C:\\ffmpeg\\bin and in winget, Chocolatey and Scoop "
                   "folders. FFmpeg is free from ffmpeg.org."),
        Input("dry_run", "Only show the FFmpeg commands (cut nothing)", "check", value=False),
    ],
    "compute": compute,
    "live": lambda v: core.ProgressView(core.JOB, "Press Cut in the main window; progress shows here."),
    "live_button": "Show progress",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
