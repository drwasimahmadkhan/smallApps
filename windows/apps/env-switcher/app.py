"""Env Switcher — switch a project's .env between profiles (.env.development, .env.production ...)."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result, fail


def confirm(v: dict):
    if v["action"] == core.ACTIONS[2]:
        name = core.profile_name(v["profile"])
        return (f"Replace .env in\n{v['folder']}\nwith the contents of .env.{name}?\n\n"
                "The current .env is saved as a .env.backup-... file first, unless a profile already holds it.")
    return None


def git_note(folder) -> str:
    g = core.git_ignored(folder)
    if g == "no":
        return " Warning: .gitignore does not list .env, so its secrets could be committed."
    return ""


def compute(v: dict) -> Result:
    folder = core.open_folder(v["folder"])
    hide = bool(v["hide"])
    action = v["action"]
    if action == core.ACTIONS[0]:
        found = core.profiles(folder)
        cur = core.active(folder)
        rows = []
        for name, p in found:
            vals, problems = core.parse(core.decode(core.read_bytes(p), p.name))
            rows.append([name, p.name, len(vals), "yes" if name == cur else "", "; ".join(problems[:3])])
        if not found:
            fail(f"No profiles here. Save the current .env as one, or add files named like .env.development to {folder}.")
        env = folder / core.ENV
        return Result(items=[("Profiles", str(len(found))),
                             ("Current .env", f"same as {cur}" if cur else ("its own content (not a saved profile)" if env.is_file() else "none")),
                             ("Backups kept", str(len(core.backups(folder)))),
                             (".env in .gitignore", core.git_ignored(folder))],
                      columns=["Profile", "File", "Variables", "Active now", "Problems"], rows=rows,
                      note="Switch copies a profile over .env." + git_note(folder))
    name = core.profile_name(v["profile"])
    if action == core.ACTIONS[1]:
        env, prof = folder / core.ENV, folder / f".env.{name}"
        if not prof.is_file():
            fail(f"There is no .env.{name} in this folder.")
        cur, p1 = core.parse(core.decode(core.read_bytes(env), ".env")) if env.is_file() else ({}, [])
        other, p2 = core.parse(core.decode(core.read_bytes(prof), prof.name))
        rows = core.compare(cur, other, hide)
        count = {s: sum(1 for r in rows if r[1] == s) for s in ("different", "only in .env", "only in profile", "same")}
        return Result(items=[("Different values", str(count["different"])), ("Only in .env", str(count["only in .env"])),
                             (f"Only in .env.{name}", str(count["only in profile"])), ("Same", str(count["same"]))],
                      columns=["Variable", "Status", "Current .env", f".env.{name}"], rows=rows,
                      note=("Values are hidden; untick Hide values to see them. " if hide else "") +
                           "; ".join(p1[:3] + p2[:3]))
    if action == core.ACTIONS[2]:
        r = core.switch(folder, name, datetime.now())
        vals, problems = core.parse(core.decode(core.read_bytes(folder / core.ENV), ".env"))
        return Result(items=[("Active profile", name),
                             ("Changed", "yes" if r["changed"] else "no, .env already had this content"),
                             ("Backup of old .env", (r["backup"] or "not needed (a profile already holds it)") if r["changed"] else "-"),
                             ("Variables now", str(len(vals)))],
                      columns=["Variable", "Value"], rows=[[k, core.mask(x, hide)] for k, x in vals.items()],
                      note="Restart your app or dev server so it reads the new .env." + git_note(folder) +
                           (" Problems: " + "; ".join(problems[:5]) if problems else ""))
    if action == core.ACTIONS[3]:
        p = core.save_profile(folder, name)
        vals, problems = core.parse(core.decode(core.read_bytes(p), p.name))
        return Result(items=[("Saved as", str(p)), ("Variables", str(len(vals))),
                             ("In .gitignore", core.git_ignored(folder, p.name))],
                      columns=["Variable", "Value"], rows=[[k, core.mask(x, hide)] for k, x in vals.items()],
                      note="Switch back to it any time with Switch .env to a profile." + git_note(folder))
    fail("Choose what to do.")


SPEC = {
    "slug": "env-switcher",
    "name": "Env Switcher",
    "tagline": "Switch .env profiles",
    "button": "Go",
    "inputs": [
        Input("folder", "Project folder (where .env lives)", "folder"),
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("profile", "Profile name", "text", value="production",
              help="production means the file .env.production"),
        Input("hide", "Hide values (they are often passwords and keys)", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
