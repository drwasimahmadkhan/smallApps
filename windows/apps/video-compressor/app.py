"""Video Compressor — make videos smaller for sharing (H.264 + AAC MP4) with FFmpeg, by quality or to fit a size."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

VIDEO_TYPES = [("Videos", "*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.flv *.3gp *.ts *.mts"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    src = str(v.get("video", "")).strip().strip('"')
    if not src:
        fail("Choose the video to compress.")
    if not Path(src).is_file():
        fail(f"Video not found: {src}")
    ffmpeg = core.find_ffmpeg(v.get("ffmpeg", ""))
    return core.compress(ffmpeg, Path(src), v.get("quality", ""), v.get("target_mb", ""), v.get("size", ""),
                         v.get("audio", ""), v.get("speed", ""), v.get("out", ""), dry_run=bool(v.get("dry_run")))


SPEC = {
    "slug": "video-compressor",
    "name": "Video Compressor",
    "tagline": "Shrink videos for sharing",
    "button": "Compress",
    "inputs": [
        Input("video", "Video file", "file", filetypes=VIDEO_TYPES),
        Input("quality", "How much smaller", "select", value=core.QUALITIES[0], options=core.QUALITIES,
              help="CRF is H.264's quality scale: a higher number gives a smaller file and a softer picture."),
        Input("target_mb", "Target size in MB (for 'Fit a size')", "number", value="16",
              help="Set it a little under your chat or email app's own limit (check the app; limits change)."),
        Input("size", "Largest picture size", "select", value=core.SIZES[2], options=core.SIZES,
              help="720p is plenty for phones and chats; the picture is never made bigger."),
        Input("audio", "Sound", "select", value=core.AUDIO[0], options=core.AUDIO),
        Input("speed", "Speed", "select", value=core.SPEEDS[0], options=core.SPEEDS),
        Input("out", "Save as (empty = '<name> small.mp4' next to the video)", "savefile",
              filetypes=[("MP4 video", "*.mp4")]),
        Input("ffmpeg", "FFmpeg program (ffmpeg.exe)", "file",
              filetypes=[("ffmpeg.exe", "ffmpeg.exe"), ("Programs", "*.exe")],
              help="Empty = look next to this app, on PATH, in C:\\ffmpeg\\bin and in winget, Chocolatey and Scoop "
                   "folders. FFmpeg is free from ffmpeg.org."),
        Input("dry_run", "Only show the FFmpeg commands (compress nothing)", "check", value=False),
    ],
    "compute": compute,
    "live": lambda v: core.ProgressView(core.JOB, "Press Compress in the main window; progress shows here."),
    "live_button": "Show progress",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
