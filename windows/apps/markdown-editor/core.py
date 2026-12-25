"""Markdown Editor core: Markdown to a safe HTML preview, with an outline and a list of likely mistakes.

The window of this app is a form with a Run button, not a live text editor, so "live preview" works like
this: write in the box (or in any editor, saving the .md file), press Preview, and keep the preview page
open in the web browser. The preview page reloads itself every few seconds, so it shows each new version
after the next Preview. "Save" writes the box to the Markdown file.

Supported Markdown (CommonMark basics plus the common GitHub extras): # and underlined headings, paragraphs,
**bold**, *italic*, ~~strike~~, `code`, fenced and indented code blocks, > quotes, bullet, numbered and task
lists (nested by indenting), pipe tables with alignment, horizontal rules, [links](url), [reference][id]
links, <autolinks>, bare web addresses, ![images](path), backslash escapes and hard line breaks.

Safety: raw HTML in the Markdown is shown as text, never run. Links may only be web, mail, phone or relative
addresses (javascript:, data: and the like are removed and reported). The preview page also carries a
Content-Security-Policy that forbids every script, so nothing in it can run code.
"""
from __future__ import annotations

import html
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail, number

MAX_TEXT = 2 * 1024 * 1024
MARK = "<!-- made by smallApps Markdown Editor -->"
SAFE_SCHEMES = ("http", "https", "mailto", "tel", "ftp")

_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})[ \t]*([^`\s]*)[^`]*$")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
_HR = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_QUOTE = re.compile(r"^ {0,3}>[ ]?(.*)$")
_ITEM = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])(?:([ \t]+)(.*))?$")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_TABLE_SEP = re.compile(r"^ {0,3}\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
_REFDEF = re.compile(r"^ {0,3}\[([^\]]+)\]:[ \t]*<?(\S+?)>?(?:[ \t]+[\"'(](.*)[\"')])?[ \t]*$")
_CODE_INDENT = re.compile(r"^(?: {4}|\t)")
_LINK_TAIL = r"\(\s*<?([^\s<>()]*(?:\([^\s<>()]*\)[^\s<>()]*)*)>?(?:\s+\"([^\"]*)\")?\s*\)"
_BRACKET = r"\[((?:[^\[\]\\]|\\.|\[[^\[\]]*\])*)\]"


@dataclass
class Report:
    outline: list[tuple[int, str, int]] = field(default_factory=list)      # (level, text, line)
    problems: list[tuple[int, str]] = field(default_factory=list)          # (line, what)
    links: int = 0
    images: list[tuple[int, str]] = field(default_factory=list)            # (line, src)


def slug(text: str, used: dict) -> str:
    s = re.sub(r"<[^>]+>", "", text)
    s = html.unescape(s).lower().strip()
    s = re.sub(r"[^\w\- ]", "", s).replace(" ", "-") or "section"
    n = used.get(s, 0)
    used[s] = n + 1
    return s if n == 0 else f"{s}-{n}"


class Converter:
    def __init__(self):
        self.refs: dict[str, tuple[str, str]] = {}
        self.report = Report()
        self.ids: dict[str, int] = {}
        self.last_level = 0

    # ---------- inline ----------
    def safe_url(self, url: str, line: int) -> str | None:
        u = html.unescape(url.strip())
        m = re.match(r"^([A-Za-z][A-Za-z0-9+.\-]*):", u)
        if m and m.group(1).lower() not in SAFE_SCHEMES and not re.match(r"^[A-Za-z]:[\\/]", u):
            self.report.problems.append((line, f"Unsafe link removed ({m.group(1).lower()}:)"))
            return None
        return u

    def inline(self, text: str, line: int, store: list | None = None) -> str:
        top = store is None
        store = [] if top else store

        def keep(h: str) -> str:
            store.append(h)
            return f"\x00{len(store) - 1}\x00"

        def link(href: str, title: str, inner: str) -> str:
            u = self.safe_url(href, line)
            self.report.links += 1
            if not href.strip():
                self.report.problems.append((line, "A link has no address"))
            if u is None:
                return keep(inner)
            t = f' title="{html.escape(title, quote=True)}"' if title else ""
            return keep(f'<a href="{html.escape(u, quote=True)}"{t}>' + inner + "</a>")

        def code_or_escape(m):
            if m.group(1):
                return keep(html.escape(m.group(1)))
            body = m.group(3)
            if body.startswith(" ") and body.endswith(" ") and body.strip():
                body = body[1:-1]
            return keep("<code>" + html.escape(body.replace("\n", " ")) + "</code>")

        def image(m):
            alt, src, title = m.group(1), m.group(2), m.group(3) or ""
            u = self.safe_url(src, line)
            if not src.strip():
                self.report.problems.append((line, "An image has no address"))
            if u is None or not src.strip():
                return keep(html.escape(alt))
            self.report.images.append((line, u))
            t = f' title="{html.escape(title, quote=True)}"' if title else ""
            return keep(f'<img src="{html.escape(u, quote=True)}" alt="{html.escape(re.sub(r"[*_`]", "", alt), quote=True)}"{t}>')

        def ref(m):
            label = (m.group(2) or m.group(1)).strip().casefold()
            label = " ".join(label.split())
            if label not in self.refs:
                self.report.problems.append((line, f"Link reference [{m.group(2) or m.group(1)}] is not defined"))
                return m.group(0)
            href, title = self.refs[label]
            return link(href, title, self.inline(m.group(1), line, store))

        def short_ref(m):
            label = " ".join(m.group(1).strip().casefold().split())
            if label not in self.refs:
                return m.group(0)
            href, title = self.refs[label]
            return link(href, title, self.inline(m.group(1), line, store))

        text = text.replace("\x00", "")
        # one pass from the left, so \\` does not start code and a backslash inside code stays as typed
        text = re.sub(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])|(?<!`)(`+)(?!`)(.+?)(?<!`)\2(?!`)", code_or_escape,
                      text, flags=re.S)
        text = re.sub(r"<((?:https?|mailto|ftp|tel):[^\s<>]+)>", lambda m: link(m.group(1), "", html.escape(m.group(1))),
                      text)
        text = re.sub(r"<([^\s@<>]+@[^\s@<>]+\.[A-Za-z]{2,})>",
                      lambda m: link("mailto:" + m.group(1), "", html.escape(m.group(1))), text)
        text = re.sub(r"!" + _BRACKET + _LINK_TAIL, image, text)
        text = re.sub(_BRACKET + _LINK_TAIL,
                      lambda m: link(m.group(2), m.group(3) or "", self.inline(m.group(1), line, store)), text)
        text = re.sub(_BRACKET + r"\[([^\]]*)\]", ref, text)
        text = re.sub(r"\[([^\[\]\x00]+)\](?![(\[:])", short_ref, text)
        text = re.sub(r"(?<![\w/\"'=@])(https?://[^\s<>\x00]*[^\s<>\x00.,:;\"')\]!?*_~])",
                      lambda m: link(m.group(1), "", html.escape(m.group(1))), text)
        text = html.escape(text, quote=False)
        text = re.sub(r"(?<!\*)\*\*\*(?=[^\s*])(.+?)(?<=[^\s*])\*\*\*(?!\*)", r"<em><strong>\1</strong></em>", text, flags=re.S)
        text = re.sub(r"(?<!\w)___(?=[^\s_])(.+?)(?<=[^\s_])___(?!\w)", r"<em><strong>\1</strong></em>", text, flags=re.S)
        text = re.sub(r"\*\*(?=[^\s*])(.+?)(?<=\S)\*\*(?!\*)", r"<strong>\1</strong>", text, flags=re.S)
        text = re.sub(r"(?<![^\W_])__(?=[^\s_])(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text, flags=re.S)
        text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![*\w])", r"<em>\1</em>", text, flags=re.S)
        text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![_\w])", r"<em>\1</em>", text, flags=re.S)
        text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", text, flags=re.S)
        text = text.replace("\x01", "<br>")
        if top:
            for _ in range(50):           # placeholders can hold placeholders (a link around code)
                if "\x00" not in text:
                    break
                text = re.sub(r"\x00(\d+)\x00", lambda m: store[int(m.group(1))], text)
        return text

    def para_text(self, lines: list[str]) -> str:
        out = []
        for i, ln in enumerate(lines):
            last = i == len(lines) - 1
            s = ln.strip() if last else ln.lstrip()
            if not last and (ln.endswith("  ") or ln.rstrip(" ").endswith("\\") and not ln.rstrip(" ").endswith("\\\\")):
                s = s.rstrip(" ")
                if s.endswith("\\"):
                    s = s[:-1]
                s += "\x01"
            else:
                s = s.rstrip(" ")
            out.append(s)
        return "\n".join(out)

    # ---------- blocks ----------
    def collect_refs(self, lines: list[str]) -> list[str]:
        out, fence = [], None
        for ln in lines:
            m = _FENCE.match(ln)
            if fence:
                if re.match(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$", ln):
                    fence = None
                out.append(ln)
                continue
            if m:
                fence = m.group(2)
                out.append(ln)
                continue
            r = _REFDEF.match(ln)
            if r and not ln.startswith("    "):
                key = " ".join(r.group(1).strip().casefold().split())
                self.refs.setdefault(key, (r.group(2), r.group(3) or ""))
                out.append("")
            else:
                out.append(ln)
        return out

    def starts_block(self, ln: str) -> bool:
        if _FENCE.match(ln) or _ATX.match(ln) or _HR.match(ln) or _QUOTE.match(ln):
            return True
        m = _ITEM.match(ln)
        return bool(m and m.group(4) and m.group(4).strip() and (not m.group(2)[0].isdigit() or m.group(2)[:-1] == "1"))

    def blocks(self, lines: list[str], first: int, tight: bool = False) -> list[str]:
        out: list[str] = []
        i, n = 0, len(lines)
        while i < n:
            ln = lines[i]
            no = first + i
            if not ln.strip():
                i += 1
                continue
            m = _FENCE.match(ln)
            if m:
                indent, fence, lang = len(m.group(1)), m.group(2), m.group(3)
                if fence[0] == "`" and "`" in ln[len(m.group(1)) + len(fence):]:
                    pass  # not a fence: a code span on a line of its own
                else:
                    body, i = [], i + 1
                    closed = False
                    while i < n:
                        if re.match(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$", lines[i]):
                            closed = True
                            i += 1
                            break
                        body.append(lines[i][indent:] if lines[i][:indent].strip() == "" else lines[i].lstrip())
                        i += 1
                    if not closed:
                        self.report.problems.append((no, f"Code block opened with {fence} is never closed"))
                    cls = f' class="language-{html.escape(lang, quote=True)}"' if lang else ""
                    out.append(f"<pre><code{cls}>" + html.escape("\n".join(body)) + ("\n" if body else "")
                               + "</code></pre>")
                    continue
            m = _ATX.match(ln)
            if m:
                out.append(self.heading(len(m.group(1)), (m.group(2) or "").strip(), no))
                i += 1
                continue
            if _HR.match(ln):
                out.append("<hr>")
                i += 1
                continue
            if _QUOTE.match(ln):
                inner, start = [], i
                while i < n and lines[i].strip():
                    q = _QUOTE.match(lines[i])
                    if q:
                        inner.append(q.group(1))
                    elif self.starts_block(lines[i]):
                        break
                    else:
                        inner.append(lines[i])          # a lazy line continues the quote's paragraph
                    i += 1
                out.append("<blockquote>\n" + "\n".join(self.blocks(inner, first + start)) + "\n</blockquote>")
                continue
            m = _ITEM.match(ln)
            if m and (m.group(4) or "").strip():
                html_list, i = self.list_block(lines, i, first)
                out.append(html_list)
                continue
            if "|" in ln and i + 1 < n and _TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
                table, i = self.table(lines, i, first)
                if table:
                    out.append(table)
                    continue
            if _CODE_INDENT.match(ln):
                body = []
                while i < n and (_CODE_INDENT.match(lines[i]) or not lines[i].strip()):
                    body.append(lines[i][4:] if lines[i].startswith("    ") else lines[i][1:] if lines[i].startswith("\t")
                                else "")
                    i += 1
                while body and not body[-1].strip():
                    body.pop()
                out.append("<pre><code>" + html.escape("\n".join(body)) + "\n</code></pre>")
                continue
            # paragraph (or an underlined heading)
            para, start = [ln], i
            i += 1
            while i < n and lines[i].strip():
                s = _SETEXT.match(lines[i])
                if s:
                    level = 1 if s.group(1)[0] == "=" else 2
                    out.append(self.heading(level, " ".join(p.strip() for p in para), first + start))
                    para = []
                    i += 1
                    break
                if self.starts_block(lines[i]) or ("|" in lines[i] and i + 1 < n and _TABLE_SEP.match(lines[i + 1])):
                    break
                para.append(lines[i])
                i += 1
            if para:
                body = self.inline(self.para_text(para), first + start)
                out.append(body if tight else f'<p dir="auto">{body}</p>')
        return out

    def heading(self, level: int, text: str, line: int) -> str:
        if not text:
            self.report.problems.append((line, "Empty heading"))
        if self.last_level and level > self.last_level + 1:
            self.report.problems.append((line, f"Heading jumps from level {self.last_level} to {level}"))
        self.last_level = level
        body = self.inline(text, line)
        hid = slug(body, self.ids)
        plain = html.unescape(re.sub(r"<[^>]+>", "", body))
        self.report.outline.append((level, plain, line))
        return f'<h{level} id="{html.escape(hid, quote=True)}" dir="auto">{body}</h{level}>'

    def list_block(self, lines: list[str], i: int, first: int) -> tuple[str, int]:
        m = _ITEM.match(lines[i])
        indent, ordered = len(m.group(1)), m.group(2)[0].isdigit()
        delim = m.group(2)[-1]
        start = int(m.group(2)[:-1]) if ordered else 1
        items, loose, n = [], False, len(lines)
        while i < n:
            m = _ITEM.match(lines[i])
            if not m or len(m.group(1)) > indent + 1 or m.group(2)[0].isdigit() != ordered \
                    or m.group(2)[-1] != delim or not (m.group(4) or "").strip():
                break
            content = len(m.group(1)) + len(m.group(2)) + len(m.group(3) or " ")
            body, item_line = [m.group(4)], first + i
            i += 1
            while i < n:
                ln = lines[i]
                if not ln.strip():
                    nxt = next((x for x in lines[i + 1:] if x.strip()), None)
                    if nxt is not None and len(nxt.expandtabs(4)) - len(nxt.expandtabs(4).lstrip()) >= content:
                        body.append("")
                        i += 1
                        continue
                    break
                exp = ln.expandtabs(4)
                lead = len(exp) - len(exp.lstrip())
                if lead >= content:
                    body.append(exp[content:])
                elif _ITEM.match(ln) or self.starts_block(ln):
                    break
                elif body[-1].strip():
                    body.append(ln.strip())            # a lazy continuation line
                else:
                    break
                i += 1
            if any(not b.strip() for b in body[:-1]):
                loose = True
            j = i
            while j < n and not lines[j].strip():
                j += 1
            nxt = _ITEM.match(lines[j]) if j < n else None
            if j > i and nxt and len(nxt.group(1)) <= indent + 1 and nxt.group(2)[-1] == delim:
                loose = True
                i = j
            items.append((body, item_line))
        out = []
        for body, line in items:
            mark = ""
            t = re.match(r"^\[([ xX])\][ \t]+(.*)$", body[0])
            if t:
                mark = '<input type="checkbox" disabled' + (" checked" if t.group(1) in "xX" else "") + "> "
                body = [t.group(2)] + body[1:]
            inner = self.blocks(body, line, tight=not loose)
            out.append(("<li class=\"task\">" if mark else "<li>") + mark + "\n".join(inner) + "</li>")
        tag = "ol" if ordered else "ul"
        attr = f' start="{start}"' if ordered and start != 1 else ""
        return f"<{tag}{attr} dir=\"auto\">\n" + "\n".join(out) + f"\n</{tag}>", i

    def cells(self, line: str) -> list[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|") and not s.endswith("\\|"):
            s = s[:-1]
        return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]

    def table(self, lines: list[str], i: int, first: int) -> tuple[str | None, int]:
        head = self.cells(lines[i])
        aligns = []
        for c in self.cells(lines[i + 1]):
            aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":")
                          else "left" if c.startswith(":") else "")
        if len(aligns) != len(head):
            return None, i
        start, i = i, i + 2
        rows = []
        while i < len(lines) and lines[i].strip() and "|" in lines[i]:
            rows.append(self.cells(lines[i]))
            i += 1

        def tr(cells, tag, line):
            cells = (cells + [""] * len(head))[:len(head)]
            parts = []
            for c, a in zip(cells, aligns):
                style = ' style="text-align:%s"' % a if a else ""
                parts.append(f"<{tag}{style}>{self.inline(c, line)}</{tag}>")
            return "<tr>" + "".join(parts) + "</tr>"

        body = "\n".join(tr(r, "td", first + start + 2 + k) for k, r in enumerate(rows))
        return ("<table>\n<thead>\n" + tr(head, "th", first + start) + "\n</thead>\n<tbody>\n" + body
                + "\n</tbody>\n</table>"), i

    def convert(self, text: str) -> str:
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        lines = self.collect_refs(lines)
        return "\n".join(self.blocks(lines, 1)) + "\n"


def to_html(markdown: str) -> tuple[str, Report]:
    c = Converter()
    return c.convert(markdown), c.report


CSS = """body{margin:0;background:#f6f7fb;color:#1d2433;font:16px/1.6 "Segoe UI",Arial,sans-serif}
article{max-width:860px;margin:24px auto;background:#fff;padding:32px 40px;border-radius:10px;box-shadow:0 1px 4px #0001}
h1,h2{border-bottom:1px solid #e3e7ef;padding-bottom:.3em}h1,h2,h3,h4{line-height:1.25;margin:1.4em 0 .6em}
code{background:#f0f2f6;padding:.1em .35em;border-radius:4px;font:0.9em Consolas,monospace}
pre{background:#0f172a;color:#e2e8f0;padding:14px;border-radius:8px;overflow:auto}pre code{background:none;padding:0;color:inherit}
blockquote{margin:0;padding:0 1em;color:#5d6679;border-left:4px solid #d0d7e2}
table{border-collapse:collapse}th,td{border:1px solid #d0d7e2;padding:6px 12px}th{background:#f6f7fb}
img{max-width:100%}a{color:#3554d1}li.task{list-style:none;margin-left:-1.3em}hr{border:0;border-top:1px solid #e3e7ef}
.stamp{max-width:860px;margin:0 auto;color:#5d6679;font-size:12px;padding:0 8px}"""


def page(body: str, title: str, refresh: int, stamp: str) -> str:
    meta = f'<meta http-equiv="refresh" content="{refresh}">\n' if refresh else ""
    return ("<!DOCTYPE html>\n" + MARK + "\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src * data: file:; "
            "style-src 'unsafe-inline'\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            + meta + f"<title>{html.escape(title)}</title>\n<style>\n{CSS}\n</style>\n</head>\n<body>\n"
            f"<article>\n{body}</article>\n<p class=\"stamp\">Preview made {html.escape(stamp)}"
            + (f" - this page reloads every {refresh} seconds" if refresh else "") + "</p>\n</body>\n</html>\n")


# ---------- files ----------

def read_markdown(path: Path) -> str:
    if not path.is_file():
        fail(f"File not found: {path}")
    if path.stat().st_size > MAX_TEXT:
        fail(f"{path.name} is larger than 2 MB, which is more than a Markdown document should be.")
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16") if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("cp1252", "replace")


def md_path(value) -> Path | None:
    t = str(value or "").strip().strip('"')
    if not t:
        return None
    p = Path(t)
    if p.suffix.lower() not in (".md", ".markdown", ".txt"):
        fail(f"{p.name} is not a Markdown file. Use a name ending in .md.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder.")
    return p


def save_markdown(path: Path, text: str, replace: bool) -> str:
    """Write the box to the Markdown file. An existing file is replaced only with `replace`, after its old
    text is kept as name.md.bak."""
    if not path.parent.is_dir():
        fail(f"Folder not found: {path.parent}")
    data = text.replace("\r\n", "\n").encode("utf-8")
    existed = path.exists()
    if existed and not replace:
        fail(f"{path.name} already exists. Tick \"Replace the Markdown file\" to save over it (the old text is "
             f"kept as {path.name}.bak), or type a new file name.")
    tmp = unique_path(path.with_name(path.name + ".part"))
    try:
        tmp.write_bytes(data)
        if existed:
            path.with_name(path.name + ".bak").write_bytes(path.read_bytes())
            os.replace(tmp, path)
        else:
            move_no_replace(tmp, path)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {path.name} appeared while saving. Run again.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(path, e))
        raise
    return f"Replaced {path.name} (old text kept as {path.name}.bak)" if existed else f"Saved {path.name}"


def write_preview(path: Path, data: str, refresh_same: bool) -> Path:
    """The preview page. The same file is refreshed only when it is a preview this app made, so the
    browser tab stays up to date; any other file of that name is never replaced."""
    if not path.parent.is_dir():
        fail(f"Folder not found: {path.parent}")
    target = path
    if path.exists():
        try:
            ours = MARK in path.read_text(encoding="utf-8", errors="replace")[:400]
        except OSError:
            ours = False
        if not (refresh_same and ours):
            target = unique_path(path)
    tmp = unique_path(target.with_name(target.name + ".part"))
    try:
        tmp.write_text(data, encoding="utf-8")
        if target.exists():
            os.replace(tmp, target)
        else:
            move_no_replace(tmp, target)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {target.name} appeared while saving. Run again.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(target, e))
        raise
    return target


def words(md: str) -> int:
    text = re.sub(r"```.*?```|~~~.*?~~~", " ", md, flags=re.S)
    return sum(1 for w in re.split(r"\s+", text) if any(ch.isalnum() for ch in w))


def refresh_seconds(v) -> int:
    return int(number(v, "Reload every (seconds)", minimum=0, maximum=600, integer=True))
