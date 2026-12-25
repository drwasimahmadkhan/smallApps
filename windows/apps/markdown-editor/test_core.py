from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 11, 5, 0)


def html_of(md):
    return core.to_html(md)[0]


def form(**kw):
    v = {"text": "", "file": "", "action": app.PREVIEW, "replace": False, "preview": "", "refresh": 3, "same": True,
         "open": False}
    v.update(kw)
    return v


def test_inline_and_headings_match_hand_written_html():
    assert html_of("# Hello *world*") == '<h1 id="hello-world" dir="auto">Hello <em>world</em></h1>\n'
    assert html_of("Some **bold**, _it_ and ~~old~~ with `a<b>`.") == (
        '<p dir="auto">Some <strong>bold</strong>, <em>it</em> and <del>old</del> with <code>a&lt;b&gt;</code>.</p>\n')
    assert html_of('[Daraz](https://daraz.pk/?q=a&b=1 "Shop")') == (
        '<p dir="auto"><a href="https://daraz.pk/?q=a&amp;b=1" title="Shop">Daraz</a></p>\n')
    assert html_of("snake_case_name stays") == '<p dir="auto">snake_case_name stays</p>\n'
    assert html_of("one  \ntwo") == '<p dir="auto">one<br>\ntwo</p>\n'
    assert html_of("Title\n=====\n\nSub\n---") == ('<h1 id="title" dir="auto">Title</h1>\n'
                                                  '<h2 id="sub" dir="auto">Sub</h2>\n')
    assert html_of("\\*not italic\\*") == '<p dir="auto">*not italic*</p>\n'


def test_blocks_lists_tables_code_and_quotes():
    assert html_of("- one\n- two\n  - nested\n- [x] done") == (
        '<ul dir="auto">\n<li>one</li>\n<li>two\n<ul dir="auto">\n<li>nested</li>\n</ul></li>\n'
        '<li class="task"><input type="checkbox" disabled checked> done</li>\n</ul>\n')
    assert html_of("3. three\n4. four") == '<ol start="3" dir="auto">\n<li>three</li>\n<li>four</li>\n</ol>\n'
    assert html_of("| Item | Rs |\n|:--|--:|\n| Chai | 50 |") == (
        '<table>\n<thead>\n<tr><th style="text-align:left">Item</th><th style="text-align:right">Rs</th></tr>\n'
        '</thead>\n<tbody>\n<tr><td style="text-align:left">Chai</td><td style="text-align:right">50</td></tr>\n'
        '</tbody>\n</table>\n')
    assert html_of('```python\nprint("<hi>")\n```') == (
        '<pre><code class="language-python">print(&quot;&lt;hi&gt;&quot;)\n</code></pre>\n')
    assert html_of("> quote **q**\n> more") == ('<blockquote>\n<p dir="auto">quote <strong>q</strong>\nmore</p>\n'
                                               '</blockquote>\n')
    assert html_of("a\n\n---\n\nb") == '<p dir="auto">a</p>\n<hr>\n<p dir="auto">b</p>\n'


def test_unsafe_input_is_neutralised_and_reported():
    out, rep = core.to_html("<script>alert(1)</script>\n\n[x](javascript:alert(1)) [y][nope]\n\n"
                            "![p](data:image/png;base64,AAA)\n\n# A\n### C\n\n```\nnever closed")
    assert "<script>" not in out and "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    assert "javascript" not in out and "data:image" not in out
    problems = [p for _, p in rep.problems]
    assert "Unsafe link removed (javascript:)" in problems and "Unsafe link removed (data:)" in problems
    assert "Link reference [nope] is not defined" in problems
    assert (8, "Heading jumps from level 1 to 3") in rep.problems       # line 8: "### C"
    assert (10, "Code block opened with ``` is never closed") in rep.problems


def test_save_preview_and_refresh(tmp_path):
    md = tmp_path / "notes.md"
    seen = []
    r = app.compute(form(text="# Shopping\n\n- [ ] Atta\n\n![pic](missing.png)", file=str(md), action=app.SAVE,
                         open=True), NOW, open_browser=seen.append)
    assert md.read_text(encoding="utf-8") == "# Shopping\n\n- [ ] Atta\n\n![pic](missing.png)"
    prev = tmp_path / "notes preview.html"
    page = prev.read_text(encoding="utf-8")
    assert core.MARK in page and "Content-Security-Policy" in page and 'content="3"' in page
    assert "<title>Shopping</title>" in page and "2026-12-17 11:05:00" in page
    assert seen == [prev.resolve().as_uri()]                       # opened in the browser once
    assert [1, "Heading 1", "Shopping"] in r.rows and [5, "Check", "Picture not found: missing.png"] in r.rows
    with pytest.raises(InputError, match="already exists"):
        app.compute(form(text="# New", file=str(md), action=app.SAVE), NOW)
    app.compute(form(text="# New", file=str(md), action=app.SAVE, replace=True, open=True), NOW,
                open_browser=seen.append)
    assert (tmp_path / "notes.md.bak").read_text(encoding="utf-8").startswith("# Shopping")
    assert "<title>New</title>" in prev.read_text(encoding="utf-8") and len(seen) == 1   # same page refreshed
    other = tmp_path / "mine.html"
    other.write_text("my own page", encoding="utf-8")
    r = app.compute(form(file=str(md), preview=str(other)), NOW)
    assert other.read_text(encoding="utf-8") == "my own page"            # someone else's page is never replaced
    assert dict(r.items)["Preview"].endswith("mine (2).html")
    r = app.compute(form(file=str(md), action=app.SHOW), NOW)
    assert r.text == "# New"


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="Type some Markdown"):
        app.compute(form(), NOW)
    with pytest.raises(InputError, match="not a Markdown file"):
        app.compute(form(text="x", file=str(tmp_path / "a.docx")), NOW)
    with pytest.raises(InputError, match="valid number"):
        app.compute(form(text="x", preview=str(tmp_path / "p.html"), refresh="soon"), NOW)
    with pytest.raises(InputError, match="nothing to save"):
        app.compute(form(file=str(tmp_path / "a.md"), action=app.SAVE), NOW)
    with pytest.raises(InputError, match="File not found"):
        app.compute(form(file=str(tmp_path / "missing.md")), NOW)
    assert app.confirm(form(action=app.SAVE, replace=True, file=str(tmp_path / "a.md"))) is None


def test_bold_italic_nests_properly():
    assert core.to_html("***both***")[0] == '<p dir="auto"><em><strong>both</strong></em></p>\n'
    assert core.to_html("a ___both___ b")[0] == '<p dir="auto">a <em><strong>both</strong></em> b</p>\n'


def test_double_underscores_inside_a_word_are_kept():
    assert core.to_html("my__long__name and __bold__")[0] == '<p dir="auto">my__long__name and <strong>bold</strong></p>\n'


def test_an_escaped_backtick_does_not_start_code():
    assert core.to_html(r"\`plain\` and `co\de`")[0] == '<p dir="auto">`plain` and <code>co\\de</code></p>\n'


def test_escaped_pipe_in_a_table_cell_is_a_plain_pipe_even_in_code():
    out = core.to_html("| a |\n|---|\n| `x\\|y` |\n| p\\|q |")[0]
    assert "<td><code>x|y</code></td>" in out and "<td>p|q</td>" in out
