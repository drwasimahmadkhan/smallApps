from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
FILES = {
    "tool.py": b"#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\nprint('hi')\n",
    "web/app.js": b"const a = 1;\r\nexport default a;\r\n",
    "web/style.css": b"\xef\xbb\xbfbody { margin: 0; }\n",
    "web/index.html": b"<!DOCTYPE html>\n<html></html>\n",
    "old.py": b"# Copyright 2019 Someone Else\nx = 1\n",
    "empty.py": b"",
    "latin.py": b"name = '\xe9'\n",
    "api/util.php": b"<?php\necho 1;\n",
    "node_modules/lib/lib.js": b"var x;\n",
}


@pytest.fixture
def project(tmp_path):
    for rel, data in FILES.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return tmp_path


def form(folder, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(folder=str(folder), holder="Ayesha Malik", year="2026")
    v.update(kw)
    return v


def result(r, name):
    return next(row[1] for row in r.rows if row[0] == name)


def test_preview_changes_nothing(project):
    r = app.compute(form(project), TODAY)
    assert dict(r.items)["Files to change"] == "6"  # all but old.py and latin.py; node_modules is skipped
    assert result(r, "old.py") == "skipped: already has a copyright or license notice"
    assert result(r, "latin.py") == "skipped: not UTF-8 text"
    assert not any(row[0].startswith("node_modules") for row in r.rows)
    assert all((project / rel).read_bytes() == data for rel, data in FILES.items())


def test_headers_go_after_lines_that_must_stay_first(project):
    r = app.compute(form(project, action=core.ADD), TODAY)
    assert dict(r.items)["Headers added"] == "6"
    assert (project / "tool.py").read_bytes() == (b"#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n"
                                                  b"# Copyright (c) 2026 Ayesha Malik\n# SPDX-License-Identifier: MIT\n\n"
                                                  b"print('hi')\n")
    # CRLF file keeps CRLF
    assert (project / "web/app.js").read_bytes() == (b"// Copyright (c) 2026 Ayesha Malik\r\n"
                                                     b"// SPDX-License-Identifier: MIT\r\n\r\nconst a = 1;\r\n"
                                                     b"export default a;\r\n")
    # the byte-order mark stays in front, CSS gets a block comment
    assert (project / "web/style.css").read_bytes() == (b"\xef\xbb\xbf/*\n * Copyright (c) 2026 Ayesha Malik\n"
                                                        b" * SPDX-License-Identifier: MIT\n */\n\nbody { margin: 0; }\n")
    assert (project / "web/index.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>\n<!--\n  Copyright")
    assert (project / "api/util.php").read_text(encoding="utf-8").startswith("<?php\n// Copyright (c) 2026")
    assert (project / "empty.py").read_text(encoding="utf-8") == "# Copyright (c) 2026 Ayesha Malik\n# SPDX-License-Identifier: MIT\n"


def test_running_twice_adds_nothing_and_remove_undoes(project):
    app.compute(form(project, action=core.ADD), TODAY)
    r = app.compute(form(project, action=core.ADD), TODAY)
    assert dict(r.items)["Headers added"] == "0"
    r = app.compute(form(project, action=core.REMOVE), TODAY)
    assert dict(r.items)["Headers removed"] == "6"
    assert result(r, "old.py") == "skipped: no matching header"
    assert all((project / rel).read_bytes() == data for rel, data in FILES.items())


def test_own_text_and_other_licenses(project):
    r = app.compute(form(project, types="py", license=core.CUSTOM, custom="Part of Dukaan POS.\n(c) {year} {holder}",
                         year="2020-2026", action=core.ADD), TODAY)
    assert (project / "tool.py").read_text(encoding="utf-8").splitlines()[2:4] == [
        "# Part of Dukaan POS.", "# (c) 2020-2026 Ayesha Malik"]
    assert core.header_lines(core.PROPRIETARY, "Dukaan Ltd", "2026", "") == ["Copyright (c) 2026 Dukaan Ltd. All rights reserved."]
    assert core.comment("sql", ["x"]) == ["-- x"]


def test_bad_input_is_refused(project):
    with pytest.raises(InputError, match="no known comment style"):
        app.compute(form(project, types="py, xyz"), TODAY)
    with pytest.raises(InputError, match="like 2026 or 2020-2026"):
        app.compute(form(project, year="20266"), TODAY)
    with pytest.raises(InputError, match="copyright holder"):
        app.compute(form(project, holder=""), TODAY)
    with pytest.raises(InputError, match="cannot contain"):
        app.compute(form(project, license=core.CUSTOM, custom="end */ here"), TODAY)
    with pytest.raises(InputError, match="No .rs files"):
        app.compute(form(project, types="rs"), TODAY)
