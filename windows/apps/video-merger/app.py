"""Video Merger — join video clips end to end with FFmpeg: a fast join when they match, or a re-encode for any clips."""
import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result

VIDEO_TYPES = [("Videos", "*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.flv *.3gp *.ts *.mts"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    files = split_paths(v.get("files", ""), "clips to join")
    ffmpeg = core.find_ffmpeg(v.get("ffmpeg", ""))
    return core.merge(ffmpeg, files, v.get("mode", ""), v.get("size", ""), v.get("out", ""),
                      dry_run=bool(v.get("dry_run")))


SPEC = {
    "slug": "video-merger",
    "name": "Video Merger",
    "tagline": "Join video clips",
    "button": "Join",
    "inputs": [
        Input("files", "Clips, in the order they should play", "files", filetypes=VIDEO_TYPES,
              help="Pick two or more. To change the order, edit the list: one path per line or separated by ;"),
        Input("mode", "How to join", "select", value=core.MODES[0], options=core.MODES,
              help="A fast join copies the clips as they are (seconds, no quality loss) but needs clips from the "
                   "same camera or app: same picture size, frame rate and sound. Re-encode works with any clips."),
        Input("size", "Picture size when re-encoding", "select", value=core.SIZES[0], options=core.SIZES),
        Input("out", "Save as (empty = '<first clip> joined' next to it)", "savefile",
              filetypes=[("MP4 video", "*.mp4"), ("MKV video", "*.mkv"), ("All files", "*.*")]),
        Input("ffmpeg", "FFmpeg program (ffmpeg.exe)", "file",
              filetypes=[("ffmpeg.exe", "ffmpeg.exe"), ("Programs", "*.exe")],
              help="Empty = look next to this app, on PATH, in C:\\ffmpeg\\bin and in winget, Chocolatey and Scoop "
                   "folders. FFmpeg is free from ffmpeg.org."),
        Input("dry_run", "Only check the clips and show the FFmpeg command (join nothing)", "check", value=False),
    ],
    "compute": compute,
    "live": lambda v: core.ProgressView(core.JOB, "Press Join in the main window; progress shows here."),
    "live_button": "Show progress",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
