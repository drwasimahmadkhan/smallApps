"""Webcam Snapshot — take one photo or a timed series with the webcam after a countdown, saved to a folder you pick."""
import core
from smallapps_win.spec import Input, Result


def settings(v: dict):
    return core.read_settings(v.get("folder", ""), v.get("camera", ""), v.get("countdown", ""), v.get("count", ""),
                              v.get("interval", ""), v.get("resolution", ""), v.get("format", ""),
                              bool(v.get("mirror")), bool(v.get("stamp")), v.get("prefix", ""))


def make_view(v: dict):
    return core.SnapshotView(settings(v))


def compute(v: dict) -> Result:
    return core.check_camera(v.get("camera", ""), v.get("resolution", ""))


SPEC = {
    "slug": "webcam-snapshot",
    "name": "Webcam Snapshot",
    "tagline": "Take timed webcam photos",
    "button": "Test camera",
    "inputs": [
        Input("folder", "Save photos in", "folder", help="Choose a folder, then press Open camera window and Start."),
        Input("countdown", "Countdown before the first photo (seconds)", "number", "5", help="0 to 60."),
        Input("count", "Number of photos", "number", "1", help=f"1 to {core.MAX_PHOTOS}. More than one makes a timed series."),
        Input("interval", "Seconds between photos (for a series)", "number", "10",
              help=f"From {core.KEEP_OPEN_BELOW} seconds up the camera is turned off between photos."),
        Input("camera", "Camera number", "number", "0", help="0 is the built-in camera; 1, 2… are extra cameras."),
        Input("resolution", "Picture size", "select", value=core.RESOLUTIONS[0], options=core.RESOLUTIONS,
              help="A size the camera does not offer gives its nearest size."),
        Input("format", "File type", "select", value=core.FORMATS[0], options=core.FORMATS),
        Input("mirror", "Mirror the photo (as you see yourself)", "check", value=True),
        Input("stamp", "Print the date and time on the photo", "check", value=False),
        Input("prefix", "File name starts with", "text", "Webcam",
              help="Like 'Webcam 2026-12-18 14-05-33.jpg'. No file is ever replaced."),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open camera window",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
