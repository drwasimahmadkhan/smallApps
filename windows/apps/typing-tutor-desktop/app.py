"""Typing Tutor (desktop) — typing lessons offline: twelve graded touch-typing lessons, practised line by line
in a live window that scores each line and saves your progress."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.overview(v)


SPEC = {
    "slug": "typing-tutor-desktop",
    "name": "Typing Tutor (desktop)",
    "tagline": "Typing lessons offline",
    "button": "Show",
    "inputs": [
        Input("lesson", "Lesson", "select", core.LESSON_NAMES[0], core.LESSON_NAMES),
        Input("goal", "Accuracy goal to pass a lesson (%)", "number", "92", help="50 to 100; 90 to 95 is usual"),
        Input("count", "Lines per lesson", "number", "6", help="3 to 20"),
        Input("show", "Show", "select", core.SHOW[0], core.SHOW),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Practise this lesson",
    "form_button": "Lessons / settings…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
