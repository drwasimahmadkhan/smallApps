"""Audio Recorder — record the microphone to WAV (Windows' own recorder) or MP3 (with FFmpeg), with a visible timer."""
import core
from smallapps_win.spec import Input, Result


def make_view(v: dict):
    st = core.read_settings(v.get("folder", ""), v.get("prefix", ""), v.get("quality", ""), v.get("format", ""),
                            v.get("mp3_rate", ""), v.get("max_minutes", ""), v.get("ffmpeg", ""),
                            bool(v.get("keep_wav")))
    return core.RecorderView(st)


def compute(v: dict) -> Result:
    return core.list_recordings(v.get("folder", ""))


SPEC = {
    "slug": "audio-recorder",
    "name": "Audio Recorder",
    "tagline": "Record microphone to WAV/MP3",
    "button": "List recordings",
    "inputs": [
        Input("folder", "Save recordings in", "folder", help="Choose a folder, then press Open recorder."),
        Input("prefix", "File name starts with", "text", "Recording",
              help="Files are named like 'Recording 2026-12-18 14-05-33.wav' and never replace another file."),
        Input("quality", "Quality", "select", value="Standard (mono, 44,100 Hz)", options=list(core.QUALITIES),
              help="Mono is right for one voice. A minute of Standard WAV is about 5 MB; MP3 at 64 kbps about 0.5 MB."),
        Input("format", "Save as", "select", value=core.FORMATS[0], options=core.FORMATS),
        Input("mp3_rate", "MP3 bitrate", "select", value=core.MP3_RATES[0], options=core.MP3_RATES),
        Input("keep_wav", "Keep the WAV as well when saving MP3", "check", value=False),
        Input("max_minutes", "Stop by itself after (minutes)", "number", "60",
              help=f"1 to {core.MAX_MINUTES}. A safety limit, so a forgotten recording does not fill the disk."),
        Input("ffmpeg", "FFmpeg program for MP3 (ffmpeg.exe)", "file",
              filetypes=[("ffmpeg.exe", "ffmpeg.exe"), ("Programs", "*.exe")],
              help="Only for MP3. Empty = look on PATH, in C:\\ffmpeg\\bin, winget, Chocolatey and Scoop folders."),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open recorder",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
