from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 17, 9, 30, 5)
DEV = b"DB_HOST=localhost\nDB_PASS=dev123\nDEBUG=true\n"
PROD = b"# live\nDB_HOST=db.example.pk\nDB_PASS='p@ss #1'\nAPI_URL=https://api.example.pk # main\n"


@pytest.fixture
def proj(tmp_path):
    (tmp_path / ".env.development").write_bytes(DEV)
    (tmp_path / ".env.production").write_bytes(PROD)
    (tmp_path / ".gitignore").write_text("node_modules/\n.env*\n!.env.example\n")
    return tmp_path


def run(folder, action, profile="production", hide=True):
    return app.compute({"folder": str(folder), "action": core.ACTIONS[action], "profile": profile, "hide": hide})


def test_parse_follows_dotenv_rules():
    text = ('# comment\nexport A=1\nB = two words  # note\nC="line1\\nline2"\nD=\'keep \\n # as is\'\n'
            'E="multi\nline"\nF=\nbad line\n2X=3\nA=again\n')
    vals, problems = core.parse(text)
    assert vals == {"A": "again", "B": "two words", "C": "line1\nline2", "D": "keep \\n # as is",
                    "E": "multi\nline", "F": ""}
    assert problems == ["line 9: no = sign", "line 10: '2X' is not a valid name",
                        "line 11: A is set again (the later value is used)"]


class FixedClock:
    @staticmethod
    def now():
        return NOW


def test_switch_backs_up_the_old_env_once(proj, monkeypatch):
    monkeypatch.setattr(app, "datetime", FixedClock)
    (proj / ".env").write_bytes(b"DB_HOST=my-laptop\n")  # hand-edited, kept in no profile
    res = run(proj, 2)
    assert (proj / ".env").read_bytes() == PROD
    backup = proj / ".env.backup-20261217-093005"
    assert backup.read_bytes() == b"DB_HOST=my-laptop\n" and dict(res.items)["Backup of old .env"] == str(backup)
    # db.example.pk is 13 characters, p@ss #1 is 7, https://api.example.pk is 8 + 14 = 22
    assert res.rows == [["DB_HOST", "•" * 8 + " (13 characters)"], ["DB_PASS", "•" * 7 + " (7 characters)"],
                        ["API_URL", "•" * 8 + " (22 characters)"]]
    # production -> development: the old content is in .env.production, so no new backup
    res = run(proj, 2, "development")
    assert (proj / ".env").read_bytes() == DEV and len(core.backups(proj)) == 1
    assert dict(run(proj, 2, ".env.development").items)["Changed"] == "no, .env already had this content"
    assert not list(proj.glob("*.part"))


def test_list_and_compare(proj):
    core.switch(proj, "development", NOW)
    res = run(proj, 0)
    items = dict(res.items)
    assert items == {"Profiles": "2", "Current .env": "same as development", "Backups kept": "0",
                     ".env in .gitignore": "yes"}
    assert res.rows == [["development", ".env.development", 3, "yes", ""], ["production", ".env.production", 3, "", ""]]
    res = run(proj, 1, hide=False)
    assert dict(res.items) == {"Different values": "2", "Only in .env": "1", "Only in .env.production": "1", "Same": "0"}
    assert res.rows == [["DB_HOST", "different", "localhost", "db.example.pk"],
                        ["DB_PASS", "different", "dev123", "p@ss #1"],
                        ["DEBUG", "only in .env", "true", ""],
                        ["API_URL", "only in profile", "", "https://api.example.pk"]]


def test_save_profile_never_replaces(proj):
    (proj / ".env").write_bytes(b"X=1\n")
    run(proj, 3, "staging")
    assert (proj / ".env.staging").read_bytes() == b"X=1\n"
    with pytest.raises(InputError, match="already exists"):
        run(proj, 3, "staging")
    with pytest.raises(InputError, match="already exists"):
        run(proj, 3, "production")
    assert (proj / ".env.production").read_bytes() == PROD


def test_gitignore_check(tmp_path):
    assert core.git_ignored(tmp_path) == "no .gitignore"
    (tmp_path / ".gitignore").write_text("dist\n")
    assert core.git_ignored(tmp_path) == "no"
    (tmp_path / ".gitignore").write_text("/.env\n")
    assert core.git_ignored(tmp_path) == "yes"
    (tmp_path / ".gitignore").write_text("*.env\n!.env\n")
    assert core.git_ignored(tmp_path) == "no"


def test_bad_input_is_refused(proj, tmp_path):
    with pytest.raises(InputError, match="no .env.staging"):
        run(proj, 2, "staging")
    with pytest.raises(InputError, match="not a usable profile name"):
        run(proj, 2, "../secrets")
    with pytest.raises(InputError, match="backup-"):
        run(proj, 3, "backup-old")
    with pytest.raises(InputError, match="Type the profile name"):
        run(proj, 1, " ")
    with pytest.raises(InputError, match="Choose a project folder"):
        run("", 0)
    (proj / ".env.binary").write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(InputError, match="not UTF-8"):
        run(proj, 2, "binary")
    (proj / "empty").mkdir()
    with pytest.raises(InputError, match="No profiles"):
        run(proj / "empty", 0)
    assert "backup" in app.confirm({"action": core.ACTIONS[2], "profile": "production", "folder": "x"})
