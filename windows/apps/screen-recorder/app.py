"""Screen Recorder — record the whole screen, all screens or a part of it to an MP4 video (picture only, no sound)."""
import core
from smallapps_win.spec import Input, Result


def settings(v: dict):
    return core.read_settings(v.get("folder", ""), v.get("area", ""), v.get("region", ""), v.get("size", ""),
                              v.get("fps", ""), v.get("minutes", ""), bool(v.get("cursor")), v.get("prefix", ""))


def make_view(v: dict):
    return core.RecordView(settings(v))


def compute(v: dict) -> Result:
    return core.plan(settings(v))


SPEC = {
    "slug": "screen-recorder",
    "name": "Screen Recorder",
    "tagline": "Record screen to MP4",
    "button": "Check settings",
    "inputs": [
        Input("folder", "Save recordings in", "folder", help="Choose a folder, then press Open recorder."),
        Input("area", "Record", "select", value=core.AREAS[0], options=core.AREAS),
        Input("region", "Part of the screen: left, top, width, height", "text", "0, 0, 1280, 720",
              help="Only for 'Part of the screen'. In real screen pixels; the main screen starts at 0, 0."),
        Input("size", "Video size", "select", value=core.SIZES[0], options=core.SIZES,
              help="A bigger screen is scaled down to fit; never up."),
        Input("fps", "Frames per second", "number", "10",
              help=f"1 to {core.MAX_FPS}. 10 is smooth enough for slides and how-to videos and keeps files small."),
        Input("minutes", "Stop by itself after (minutes)", "number", "30", help=f"1 to {core.MAX_MINUTES}."),
        Input("cursor", "Show the mouse pointer (drawn as a ring)", "check", value=True),
        Input("prefix", "File name starts with", "text", "Screen",
              help="Like 'Screen 2026-12-18 14-05-33.mp4'. No file is ever replaced. " + core.NO_SOUND),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open recorder",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
