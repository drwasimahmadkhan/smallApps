"""Database Backup Helper — dump a MySQL/MariaDB or PostgreSQL database to dated .sql files now, keep the
newest N, and make a script plus a daily Windows Task Scheduler entry for automatic backups."""
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size


def settings(v: dict) -> dict:
    engine = core.check_engine(v["engine"])
    return dict(engine=engine, host=core.check_host(v["host"]), port=core.check_port(v["port"], engine),
                user=core.check_user(v["user"]), db=core.check_db(v["db"]), password=core.check_password(v["password"]),
                keep=core.check_keep(v["keep"]), folder=need_folder(v["folder"], "backup folder"))


def confirm(v: dict):
    if v["action"] == core.ACTIONS[0]:
        s = settings(v)
        have = [p for p in s["folder"].iterdir() if core.backup_pattern(s["db"]).fullmatch(p.name)]
        extra = len(have) + 1 - s["keep"]
        if s["keep"] and extra > 0:
            return (f"After a good backup, the {extra} oldest backup file(s) of {s['db']} in this folder will be "
                    f"deleted so that the newest {s['keep']} are kept. Continue?")
        return None
    if v["action"] == core.ACTIONS[1] and v.get("task"):
        return (f"Add a daily Windows scheduled task at {core.check_time(v['at'])} that backs up "
                f"{core.check_db(v['db'])}" + (" and deletes backups older than the newest "
                                               f"{core.check_keep(v['keep'])}" if core.check_keep(v["keep"]) else "")
                + "? You can remove it later in Task Scheduler.")
    return None


def run_quiet(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=60,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def compute(v: dict) -> Result:
    s = settings(v)
    action = v["action"]
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    if action == core.ACTIONS[2]:
        try:
            tool = core.find_tool(s["engine"], v["tool"])
        except core.InputError:  # a preview still helps before the tools are installed
            tool = core.Path(core.TOOLS[s["engine"]][0] + ".exe")
    else:
        tool = core.find_tool(s["engine"], v["tool"])
    now = datetime.now()
    if action == core.ACTIONS[0]:
        out = core.backup_now(s["engine"], [str(tool)], s["host"], s["port"], s["user"], s["password"], s["db"],
                              s["folder"], now)
        gone = core.rotate(s["folder"], s["db"], s["keep"])
        kept = [p for p in s["folder"].iterdir() if core.backup_pattern(s["db"]).fullmatch(p.name)]
        return Result(items=[("Backup saved", str(out)), ("Size", human_size(out.stat().st_size)),
                             ("Old backups deleted", str(len(gone))), ("Backups of this database now", str(len(kept)))],
                      columns=["Deleted old backup"], rows=[[p.name] for p in gone],
                      note="The dump finished completely (its last line says so). Copy backups to another disk or "
                           "the cloud too: a backup on the same disk is lost with the disk.")
    cred = ""
    notes = []
    if action == core.ACTIONS[1]:
        if v.get("save_pw") and s["password"]:
            cred_path = core.write_credentials(s["engine"], s["folder"], s["host"], s["port"], s["user"], s["db"],
                                               s["password"])
            cred = str(cred_path)
            if os.name == "nt":
                r = run_quiet(core.lock_down_command(cred_path, os.environ.get("USERNAME", "")))
                notes.append("The password file can be read only by you." if r.returncode == 0 else
                             "Could not limit who can read the password file; protect it yourself.")
        elif s["password"]:
            notes.append("The password was NOT saved, so the script works only if the server needs no password "
                         "for this user or you set up a pgpass / option file yourself.")
    text = core.script_text(s["engine"], tool, s["host"], s["port"], s["user"], s["db"], s["folder"], s["keep"],
                            cred or ("<password file>" if action == core.ACTIONS[2] and s["password"] else ""), now)
    items = [("Dump tool", str(tool)), ("Database", f"{s['db']} on {s['host']}:{s['port']}"),
             ("Keeps", f"newest {s['keep']}" if s["keep"] else "all backups")]
    if action == core.ACTIONS[2]:
        return Result(items=items, text=text, note="Nothing was run or saved. The script above is what "
                                                   "'Make a backup script' would save.")
    script = core.write_script(s["folder"], s["db"], text)
    items.append(("Script saved", str(script)))
    if cred:
        items.append(("Password file", cred))
    args = core.schtasks_args(f"smallApps backup {s['db']}", script, v["at"])
    if v.get("task"):
        if os.name != "nt":
            notes.append("Task Scheduler exists only on Windows; the task was not added.")
        else:
            r = run_quiet(args)
            if r.returncode == 0:
                items.append(("Scheduled", f"daily at {core.check_time(v['at'])}"))
            else:
                notes.append("Task Scheduler refused the task: " + (r.stderr or r.stdout).strip()[:200] +
                             " (a task with this name may already exist).")
    else:
        notes.append("To run it daily, add it in Task Scheduler or run: " + subprocess.list2cmdline(args))
    notes.append("Each run appends OK or FAILED to backup-log.txt in the backup folder. Run the script once by "
                 "double-clicking it to check it works.")
    return Result(items=items, text=text, note=" ".join(notes))


SPEC = {
    "slug": "database-backup-helper",
    "name": "Database Backup Helper",
    "tagline": "Dump MySQL or Postgres on schedule",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("engine", "Database", "select", value=core.ENGINES[0], options=core.ENGINES),
        Input("host", "Server", "text", value="localhost"),
        Input("port", "Port (empty = 3306 / 5432)", "text"),
        Input("user", "User", "text", value="root"),
        Input("password", "Password", "password", help="Never put on the command line"),
        Input("db", "Database name", "text"),
        Input("folder", "Backup folder", "folder", help="Files are named database-YYYYMMDD-HHMMSS.sql"),
        Input("keep", "Backups to keep (0 = keep all)", "number", value=14,
              help="Older backups of this database in the folder are deleted after a good backup"),
        Input("tool", "mysqldump / pg_dump program (empty = find it)", "file",
              filetypes=[("Programs", "*.exe"), ("All files", "*.*")]),
        Input("at", "Daily time for the scheduled backup (HH:MM)", "text", value="02:00"),
        Input("save_pw", "Save the password in a private file for scheduled runs", "check", value=False),
        Input("task", "Also add a daily task to Windows Task Scheduler", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
