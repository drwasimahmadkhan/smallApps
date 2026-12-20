import csv
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = datetime(2026, 12, 17, 21, 5)


def setup(tmp_path):
    src = tmp_path / "Docs"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_text("alpha")
    (src / "sub" / "b.txt").write_text("bravo!")
    dest = tmp_path / "Backups"
    dest.mkdir()
    return src, dest


def v(src, dest, **kw):
    d = {"action": core.BACKUP, "source": str(src), "dest": str(dest), "format": core.FOLDER, "keep": "0",
         "delete_old": False, "schedule": core.DAILY, "at": "21:00", "day": "Friday", "task": ""}
    d.update(kw)
    return d


def test_folder_backup_copies_everything_and_logs(tmp_path):
    src, dest = setup(tmp_path)
    r = app.compute(v(src, dest), T)
    b = dest / "Docs 2026-12-17 2105"
    assert r.items[:3] == [("Backup made", "Docs 2026-12-17 2105"), ("Files copied", "2"), ("Size", "11 B")]
    assert (b / "a.txt").read_text() == "alpha" and (b / "sub" / "b.txt").read_text() == "bravo!"
    assert not list(dest.glob("*.part"))
    with open(dest / core.LOG, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows == [core.LOG_COLUMNS, ["2026-12-17 21:05", str(src), "Docs 2026-12-17 2105", "2", "11", ""]]


def test_zip_backup_and_same_minute_gets_a_new_name(tmp_path):
    src, dest = setup(tmp_path)
    app.compute(v(src, dest, format=core.ZIP), T)
    app.compute(v(src, dest, format=core.ZIP), T)
    with zipfile.ZipFile(dest / "Docs 2026-12-17 2105.zip") as z:
        assert sorted(z.namelist()) == ["a.txt", "sub/b.txt"]
        assert z.read("sub/b.txt") == b"bravo!"
    assert (dest / "Docs 2026-12-17 2105 (2).zip").exists()     # the first backup is never replaced


def test_keep_newest_deletes_only_own_older_backups(tmp_path):
    src, dest = setup(tmp_path)
    (dest / "Docs old").mkdir()
    (dest / "Photos 2026-12-01 1200").mkdir()
    for d in range(3):
        app.compute(v(src, dest), T + timedelta(days=d))
    plan = app.compute(v(src, dest, action=core.PREVIEW, keep="2"), T)
    assert ("Backups already there", "3") in plan.items and "1 backup(s) are older" in plan.note
    app.compute(v(src, dest, keep="2", delete_old=True), T + timedelta(days=3))
    assert sorted(p.name for p in dest.iterdir()) == ["Docs 2026-12-19 2105", "Docs 2026-12-20 2105", "Docs old",
                                                      "Photos 2026-12-01 1200", "backup log.csv"]


def test_schedule_command_and_task_file(tmp_path):
    src, dest = setup(tmp_path)
    assert core.schedule_args(core.WEEKLY, "9.30", "Friday") == ["/SC", "WEEKLY", "/D", "FRI", "/ST", "09:30"]
    assert core.schedule_args(core.LOGON, "", "") == ["/SC", "ONLOGON"]
    text = core.runner_text(["C:\\Apps\\Backup Scheduler.exe"],
                            core.run_args(Path("D:\\100% Docs"), Path("E:\\B"), core.ZIP, 7))
    assert text.splitlines()[2] == ('"C:\\Apps\\Backup Scheduler.exe" --run --source "D:\\100%% Docs" --dest "E:\\B" '
                                    '--format "zip" --keep "7"')
    calls = []
    r = app.compute(v(src, dest, action=core.CREATE_TASK, keep="5", delete_old=True), T,
                    run_task=lambda args: (calls.append(args), (0, "SUCCESS"))[1])
    task_file = dest / "smallApps backup - Docs.cmd"
    assert calls == [["schtasks", "/Create", "/TN", "smallApps backup - Docs", "/TR", f'"{task_file}"',
                      "/SC", "DAILY", "/ST", "21:00"]]
    assert '--keep "5"' in task_file.read_text(encoding="utf-8")
    assert ("Task name", "smallApps backup - Docs") in r.items
    with pytest.raises(InputError, match="did not create the task"):
        app.compute(v(src, dest, action=core.CREATE_TASK), T, run_task=lambda a: (1, "ERROR: already exists"))


def test_scheduled_run_from_the_command_line(tmp_path):
    src, dest = setup(tmp_path)
    code, msg = core.cli(["--run", "--source", str(src), "--dest", str(dest), "--format", "zip", "--keep", "1"], T)
    assert code == 0 and msg == "Docs 2026-12-17 2105.zip: 2 files, 0 problems"
    code, msg = core.cli(["--run", "--source", str(tmp_path / "gone"), "--dest", str(dest)], T)
    assert code == 1 and msg.startswith("Folder not found")


def test_links_inside_the_source_are_not_backed_up(tmp_path):
    src, dest = setup(tmp_path)
    big = tmp_path / "elsewhere"
    big.mkdir()
    (big / "huge.bin").write_bytes(b"z" * 1000)
    try:
        (src / "link").symlink_to(big, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(v(src, dest), T)
    assert r.items[1] == ("Files copied", "2")


def test_bad_input_is_refused(tmp_path):
    src, dest = setup(tmp_path)
    with pytest.raises(InputError, match="cannot be inside the folder being backed up"):
        app.compute(v(src, src / "sub"), T)
    with pytest.raises(InputError, match="cannot be inside the folder being backed up"):
        app.compute(v(src, src), T)
    with pytest.raises(InputError, match="Backup folder not found"):
        app.compute(v(src, tmp_path / "USB"), T)
    with pytest.raises(InputError, match="24-hour clock"):
        app.compute(v(src, dest, action=core.SHOW_TASK, at="25:00"), T)
    with pytest.raises(InputError, match="at least 0"):
        app.compute(v(src, dest, keep="-1"), T)
    with pytest.raises(InputError, match="task name cannot contain"):
        app.compute(v(src, dest, action=core.SHOW_TASK, task="Daily: docs"), T)
    with pytest.raises(InputError, match="Choose the folder to back up"):
        app.compute(v("", dest), T)


def test_same_named_sources_never_delete_each_others_backups(tmp_path):
    src, dest = setup(tmp_path)                       # tmp/Docs
    other = tmp_path / "laptop" / "Docs"              # another folder that is also called Docs
    other.mkdir(parents=True)
    (other / "c.txt").write_text("charlie")
    for d in range(2):
        app.compute(v(other, dest), T + timedelta(days=d))          # 17 and 18 Dec, from laptop/Docs
    for d in range(2, 5):
        app.compute(v(src, dest), T + timedelta(days=d))            # 19, 20, 21 Dec, from Docs
    plan = app.compute(v(src, dest, action=core.PREVIEW, keep="2", delete_old=True), T)
    assert "1 backup(s) are older than the newest 2" in plan.note and "2 backup(s) with this folder's name" in plan.note
    r = app.compute(v(src, dest, keep="2", delete_old=True), T + timedelta(days=5))
    assert "Deleted 2 older backup(s)" in r.note       # 19 and 20 Dec of Docs; 21 and 22 Dec are kept
    assert sorted(p.name for p in dest.iterdir() if p.is_dir()) == [
        "Docs 2026-12-17 2105", "Docs 2026-12-18 2105", "Docs 2026-12-21 2105", "Docs 2026-12-22 2105"]
    assert (dest / "Docs 2026-12-17 2105" / "c.txt").read_text() == "charlie"   # laptop/Docs backups untouched


def test_read_only_files_are_deleted_and_half_copies_are_not_kept(tmp_path, monkeypatch):
    import errno
    import os
    import stat

    src, dest = setup(tmp_path)
    os.chmod(src / "a.txt", stat.S_IREAD)              # copy2 copies the read-only flag into the backup
    for d in range(2):
        app.compute(v(src, dest), T + timedelta(days=d))
    real_unlink = os.unlink

    def windows_unlink(path, *, dir_fd=None):           # Windows refuses to delete a read-only file
        if not os.stat(path, dir_fd=dir_fd, follow_symlinks=False).st_mode & stat.S_IWRITE:
            raise PermissionError(errno.EACCES, "Access is denied", str(path))
        return real_unlink(path, dir_fd=dir_fd)

    monkeypatch.setattr(os, "unlink", windows_unlink)
    r = app.compute(v(src, dest, keep="1", delete_old=True), T + timedelta(days=2))
    assert "Deleted 2 older backup(s)" in r.note and "could not be deleted" not in r.note
    assert sorted(p.name for p in dest.iterdir()) == ["Docs 2026-12-19 2105", "backup log.csv"]
    monkeypatch.undo()
    os.chmod(src / "a.txt", stat.S_IREAD | stat.S_IWRITE)
    real_copy = core.shutil.copy2

    def fails_halfway(a, b, *args, **kw):
        if Path(a).name == "b.txt":
            Path(b).write_text("bra")                    # part of the file is written, then the read fails
            raise OSError(errno.EIO, "I/O error")
        return real_copy(a, b, *args, **kw)

    monkeypatch.setattr(core.shutil, "copy2", fails_halfway)
    r = app.compute(v(src, dest), T + timedelta(days=3))
    b = dest / "Docs 2026-12-20 2105"
    assert r.rows == [[str(Path("sub") / "b.txt"), "I/O error"]] and dict(r.items)["Files copied"] == "1"
    assert (b / "a.txt").read_text() == "alpha" and not (b / "sub" / "b.txt").exists()
