"""Daily Planner (desktop) — plan your day in blocks: fixed times stay put, tasks fill the free time, and a live
window shows what to do now."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.plan_result(v)


SPEC = {
    "slug": "daily-planner-desktop",
    "name": "Daily Planner (desktop)",
    "tagline": "Plan your day in blocks",
    "button": "Plan my day",
    "inputs": [
        Input("plan", "Your day (one line each)", "multiline",
              "13:00-14:00 Lunch and Zuhr\n16:00-16:30 Team call\n! Call the supplier 15m\n"
              "Write the sales report 2h\nReply to emails 30m\nGo to the bank 45m",
              help="Fixed: a time range then what (13:00-14:00 Lunch). Task: what then how long (Report 2h, "
                   "Emails 30m). ! first = urgent, planned first. x first = done. Lines starting with # are ignored"),
        Input("start", "Start of the day", "text", "09:00"),
        Input("end", "End of the day", "text", "18:00", help="Same day, after the start"),
        Input("gap", "Gap after each task (minutes)", "number", "5", help="0 = tasks back to back"),
        Input("split", "Split long tasks over several gaps (pieces of 15 min or more)", "check", True),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Show today in a live window",
    "form_button": "Plan / settings…",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
