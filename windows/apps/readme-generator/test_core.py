from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)


def form(folder, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(folder=str(folder), name="Dukaan POS", description="A tiny point-of-sale for corner shops.",
             author="Ayesha Malik")
    v.update(kw)
    return v


def test_full_readme_from_the_form(tmp_path):
    r = app.compute(form(tmp_path, features="- Bills in rupees\n* Urdu receipts\n\n3. Works offline",
                         install="pip install dukaan", usage='from dukaan import Bill\nprint(Bill(500).total)',
                         license="MIT", email="ayesha@example.pk", repo="https://github.com/ayesha/dukaan-pos.git"),
                    TODAY)
    md = r.text
    assert md.startswith("# Dukaan POS\n\nA tiny point-of-sale for corner shops.\n\n## Contents\n")
    assert "- [Features](#features)" in md
    assert "## Features\n\n- Bills in rupees\n- Urdu receipts\n- Works offline\n" in md
    assert "```bash\ngit clone https://github.com/ayesha/dukaan-pos.git\ncd dukaan-pos\n```" in md
    # Python code is not marked as a shell command
    assert "## Usage\n\n```\nfrom dukaan import Bill\n" in md
    assert "[MIT License](LICENSE) © 2026 Ayesha Malik" in md
    assert "https://github.com/ayesha/dukaan-pos/issues" in md
    assert md.endswith("Ayesha Malik — <ayesha@example.pk>\n")
    assert dict(r.items)["README"] == "preview only, not saved"
    assert not (tmp_path / "README.md").exists()


def test_guesses_from_the_project_folder(tmp_path):
    (tmp_path / "requirements.txt").write_text("flask\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('hi')\n", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("Apache License\nVersion 2.0, January 2004\n", encoding="utf-8")
    r = app.compute(form(tmp_path), TODAY)
    assert "```bash\npip install -r requirements.txt\n```" in r.text
    assert "```bash\npython app.py\n```" in r.text
    assert "[Apache License 2.0](LICENSE) © 2026 Ayesha Malik" in r.text
    assert "guessed from requirements.txt" in r.note
    # "No license yet" chosen on purpose: all rights reserved, said plainly
    r = app.compute(form(tmp_path, license=core.NONE), TODAY)
    assert "all rights are reserved" in r.text


def test_saving_never_loses_an_old_readme(tmp_path):
    r = app.compute(form(tmp_path, action=core.SAVE), TODAY)
    saved = tmp_path / "README.md"
    assert saved.read_text(encoding="utf-8") == r.text
    saved.write_text("my own notes\n", encoding="utf-8")
    with pytest.raises(InputError, match="already exists"):
        app.compute(form(tmp_path, action=core.SAVE, name="Other"), TODAY)
    assert saved.read_text(encoding="utf-8") == "my own notes\n"
    r = app.compute(form(tmp_path, action=core.REPLACE, name="Dukaan POS 2"), TODAY)
    assert saved.read_text(encoding="utf-8").startswith("# Dukaan POS 2\n")
    assert (tmp_path / "README.md.bak").read_text(encoding="utf-8") == "my own notes\n"
    assert dict(r.items)["Old README kept as"] == "README.md.bak"


def test_code_with_backticks_gets_a_longer_fence():
    assert core.fence(["echo ```"], "bash") == ["````bash", "echo ```", "````"]
    assert core.slug("Getting Started!") == "getting-started"
    assert core.detect_license("Permission is hereby granted, free of charge, to any person") == "MIT"


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="project name"):
        app.compute(form(tmp_path, name="  "), TODAY)
    with pytest.raises(InputError, match="not a web address"):
        app.compute(form(tmp_path, repo="github dot com/me"), TODAY)
    with pytest.raises(InputError, match="not an e-mail"):
        app.compute(form(tmp_path, email="ayesha at mail"), TODAY)
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(form(tmp_path / "missing"), TODAY)
    with pytest.raises(InputError, match="choose the project folder|Choose the project folder"):
        app.compute(form("", action=core.SAVE), TODAY)
