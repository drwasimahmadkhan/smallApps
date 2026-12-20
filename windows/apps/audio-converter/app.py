"""Audio Converter — convert audio files, or the sound of videos, to MP3, M4A, WAV, FLAC, OGG or OPUS with FFmpeg."""
from pathlib import Path

import core
from smallapps_win.files import need_folder, split_paths
from smallapps_win.spec import Input, Result

AUDIO_TYPES = [("Audio and video", "*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.opus *.wma *.amr *.aiff *.mp4 *.mkv "
                "*.mov *.avi *.webm *.3gp"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    files = split_paths(v.get("files", ""), "audio or video files")
    st = core.read_settings(v.get("format", ""), v.get("bitrate", ""), v.get("rate", ""), v.get("channels", ""),
                            bool(v.get("keep_tags", True)))
    folder = need_folder(v.get("out", ""), "save folder") if str(v.get("out", "")).strip() else None
    ffmpeg = core.find_ffmpeg(v.get("ffmpeg", ""))
    return core.convert_all(ffmpeg, files, folder, st, dry_run=bool(v.get("dry_run")))


SPEC = {
    "slug": "audio-converter",
    "name": "Audio Converter",
    "tagline": "Convert audio formats with FFmpeg",
    "button": "Convert",
    "inputs": [
        Input("files", "Audio or video files", "files", filetypes=AUDIO_TYPES,
              help="Pick one or many (WhatsApp voice notes, recordings, songs, videos). From a video only the sound "
                   "is saved."),
        Input("format", "Convert to", "select", value="MP3", options=list(core.FORMATS)),
        Input("bitrate", "Bitrate (kbps)", "number", value="192",
              help="For MP3, M4A, OGG and OPUS: 64–96 is fine for speech, 128–192 for music, 320 is the MP3 "
                   "maximum, 256 the OPUS maximum. OGG uses the nearest Vorbis quality level. Not used for WAV and "
                   "FLAC."),
        Input("rate", "Sample rate", "select", value=core.RATES[0], options=core.RATES),
        Input("channels", "Channels", "select", value=core.CHANNELS[0], options=core.CHANNELS),
        Input("keep_tags", "Keep title, artist and other tags", "check", value=True),
        Input("out", "Save to folder (empty = next to each file)", "folder"),
        Input("ffmpeg", "FFmpeg program (ffmpeg.exe)", "file",
              filetypes=[("ffmpeg.exe", "ffmpeg.exe"), ("Programs", "*.exe")],
              help="Empty = look next to this app, on PATH, in C:\\ffmpeg\\bin and in winget, Chocolatey and Scoop "
                   "folders. FFmpeg is free from ffmpeg.org."),
        Input("dry_run", "Only show the FFmpeg commands (convert nothing)", "check", value=False),
    ],
    "compute": compute,
    "live": lambda v: core.ProgressView(core.JOB, "Press Convert in the main window; progress shows here."),
    "live_button": "Show progress",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
