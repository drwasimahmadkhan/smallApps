"""SQLite Browser (lite) core: look inside an SQLite database file without changing it.

The file is always opened READ-ONLY (SQLite's mode=ro, plus PRAGMA query_only), so nothing here can
change, lock for writing or roll back the database, even a typed query. Every query runs with a time
limit so a huge table cannot freeze the window.
"""
from __future__ import annotations

import difflib
import re
import sqlite3
import time
from pathlib import Path

from smallapps_win.spec import fail, number

HEADER = b"SQLite format 3\x00"
TIME_LIMIT = 15.0          # seconds a single query may run
MAX_PAGE_ROWS = 1000
MAX_CELL = 300             # characters of a value shown in the table
DB_TYPES = [("SQLite database", "*.db *.sqlite *.sqlite3 *.db3 *.s3db"), ("All files", "*.*")]

LIST, ROWS, SEARCH, STRUCTURE, QUERY = ("List tables", "Show table rows", "Search in a table",
                                        "Table structure", "Run a SELECT query")
ACTIONS = [LIST, ROWS, SEARCH, STRUCTURE, QUERY]
LOCKED_PRAGMAS = {"query_only", "writable_schema", "locking_mode", "journal_mode", "trusted_schema"}
READ_WORDS = ("select", "with", "values", "explain", "pragma")


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class Db:
    def __init__(self, value):
        t = str(value or "").strip().strip('"')
        if not t:
            fail("Choose the database file.")
        p = Path(t)
        if p.is_dir():
            fail(f"{p} is a folder. Choose the database file inside it.")
        if not p.is_file():
            fail(f"File not found: {p}")
        try:
            with open(p, "rb") as f:
                head = f.read(100)
        except PermissionError:
            fail(f"{p.name} cannot be read: it is locked or you do not have permission.")
        except OSError as e:
            fail(f"{p.name} could not be read ({e.strerror or e}).")
        if not head:
            fail(f"{p.name} is empty (0 bytes), so it has no tables.")
        if not head.startswith(HEADER):
            fail(f"{p.name} is not an SQLite database (it may be encrypted, or another kind of file).")
        self.path = p
        self.page_size = int.from_bytes(head[16:18], "big")
        self.page_size = 65536 if self.page_size == 1 else self.page_size
        self.encoding = {1: "UTF-8", 2: "UTF-16le", 3: "UTF-16be"}.get(int.from_bytes(head[56:60], "big"), "UTF-8")
        uri = p.resolve().as_uri()
        try:
            if uri.startswith("file:///"):
                self.con = sqlite3.connect(uri + "?mode=ro", uri=True, timeout=2)
            else:  # network path (\\server\share): plain open, still read-only through query_only
                self.con = sqlite3.connect(str(p), timeout=2)
            self.con.execute("PRAGMA query_only = 1")
        except sqlite3.Error as e:
            fail(self.message(e))
        self.con.text_factory = lambda b: b.decode("utf-8", "replace")
        self.con.set_authorizer(self._authorize)
        self._deadline = 0.0
        self.con.set_progress_handler(self._tick, 2000)

    # ---------- safety ----------
    @staticmethod
    def _authorize(action, *args):
        if action == sqlite3.SQLITE_ATTACH:
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA and args[1] is not None and str(args[0]).lower() in LOCKED_PRAGMAS:
            return sqlite3.SQLITE_DENY  # these settings could lift the read-only guard
        return sqlite3.SQLITE_OK

    def _tick(self) -> int:
        return 1 if self._deadline and time.monotonic() > self._deadline else 0

    def message(self, e: Exception) -> str:
        s = str(e)
        low = s.lower()
        if "interrupted" in low:
            return f"The query took longer than {TIME_LIMIT:g} seconds and was stopped. Ask for fewer rows or add a WHERE."
        if "locked" in low or "busy" in low:
            return f"{self.path.name if hasattr(self, 'path') else 'The database'} is locked by another program. Close it and try again."
        if "not authorized" in low:
            return ("That is not allowed here: this app only reads the one file you chose "
                    "(no ATTACH, no PRAGMA settings).")
        if "one statement" in low:
            return "Run one statement at a time (remove everything after the first ;)."
        if "readonly" in low or "read-only" in low or "query_only" in low or "attempt to write" in low:
            return "This app only reads databases; queries that change data are not run."
        if "malformed" in low or "not a database" in low:
            return "The database file is damaged (malformed) and cannot be read."
        if "unable to open" in low:
            return ("The database could not be opened. If another program is using it, close that program "
                    "(its -wal file may be needed), or copy the file and open the copy.")
        return f"SQLite says: {s}"

    def run(self, sql: str, params=(), limit: int | None = None):
        """(column names, rows) with a time limit; rows capped at `limit` + 1 so the caller can tell there are more."""
        self._deadline = time.monotonic() + TIME_LIMIT
        try:
            cur = self.con.execute(sql, params)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchall() if limit is None else cur.fetchmany(limit + 1)
            return cols, rows
        except (sqlite3.Error, sqlite3.Warning) as e:
            fail(self.message(e))
        finally:
            self._deadline = 0.0

    def close(self) -> None:
        self.con.close()

    # ---------- what is inside ----------
    def objects(self) -> list[tuple[str, str, str, str]]:
        """(type, name, table it belongs to, sql) for every table, view, index and trigger."""
        if not hasattr(self, "_objects"):
            _, rows = self.run("SELECT type, name, tbl_name, COALESCE(sql, '') FROM sqlite_master ORDER BY type, name")
            self._objects = [tuple(r) for r in rows]
        return self._objects

    def tables(self) -> dict[str, str]:
        """lower name -> real name, for tables and views (not SQLite's own sqlite_ tables)."""
        return {n.casefold(): n for t, n, _, _ in self.objects() if t in ("table", "view")}

    def find_table(self, wanted) -> str:
        w = str(wanted or "").strip().strip('"[]`')
        names = self.tables()
        if not w:
            fail("Type the table name (List tables shows them).")
        if w.casefold() in names:
            return names[w.casefold()]
        if w.casefold() == "sqlite_master" or w.casefold() == "sqlite_schema":
            return "sqlite_master"
        close = difflib.get_close_matches(w.casefold(), list(names), n=3, cutoff=0.5)
        hint = f" Did you mean {', '.join(names[c] for c in close)}?" if close else ""
        fail(f'There is no table or view called "{w}".{hint}')

    def columns(self, table: str) -> list[dict]:
        _, rows = self.run(f"PRAGMA table_xinfo({quote_ident(table)})")
        out = []
        for cid, name, typ, notnull, default, pk, hidden in rows:
            if hidden in (1,):  # hidden columns of virtual tables
                continue
            out.append({"name": name, "type": typ or "", "notnull": bool(notnull), "default": default, "pk": pk,
                        "generated": hidden in (2, 3)})
        return out

    def is_view(self, table: str) -> bool:
        return any(t == "view" and n == table for t, n, _, _ in self.objects())

    def has_rowid(self, table: str) -> bool:
        if self.is_view(table):
            return False
        try:
            self.con.execute(f"SELECT rowid FROM {quote_ident(table)} LIMIT 0")
            return True
        except sqlite3.Error:
            return False

    def count(self, table: str) -> int | None:
        try:
            _, rows = self.run(f"SELECT COUNT(*) FROM {quote_ident(table)}")
            return rows[0][0]
        except Exception:
            return None


def show(value) -> object:
    """A cell as shown in the window: NULL, <BLOB n bytes>, long text cut short, line breaks as ⏎."""
    if value is None:
        return "NULL"
    if isinstance(value, bytes):
        return f"<BLOB {len(value):,} bytes>"
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return value
    s = str(value).replace("\r\n", "\n").replace("\n", " ⏎ ").replace("\t", " ")
    return s if len(s) <= MAX_CELL else s[:MAX_CELL] + f"… ({len(s):,} characters)"


def paging(page, per_page) -> tuple[int, int]:
    p = int(number(page or "1", "Page", integer=True, minimum=1, maximum=10_000_000))
    n = int(number(per_page or "100", "Rows per page", integer=True, minimum=1, maximum=MAX_PAGE_ROWS))
    return p, n


def order_clause(db: Db, table: str, cols: list[dict], order_by, descending: bool) -> tuple[str, str]:
    """ORDER BY part and the words for it. Without a chosen column, rowid (insertion order) or the primary key
    keeps pages stable."""
    o = str(order_by or "").strip().strip('"[]`')
    d = " DESC" if descending else ""
    if o:
        names = {c["name"].casefold(): c["name"] for c in cols}
        if o.casefold() not in names:
            close = difflib.get_close_matches(o.casefold(), list(names), n=3, cutoff=0.5)
            hint = f" Did you mean {', '.join(names[c] for c in close)}?" if close else ""
            fail(f'{table} has no column called "{o}".{hint} Columns: {", ".join(c["name"] for c in cols)}.')
        real = names[o.casefold()]
        tie = ", rowid" if db.has_rowid(table) else ""
        return f" ORDER BY {quote_ident(real)}{d}{tie}", f"sorted by {real}{' (descending)' if d else ''}"
    if db.has_rowid(table):
        return f" ORDER BY rowid{d}", "in stored (rowid) order" + (", newest first" if d else "")
    pks = [c["name"] for c in sorted(cols, key=lambda c: c["pk"]) if c["pk"]]
    if pks:
        return " ORDER BY " + ", ".join(quote_ident(p) + d for p in pks), "sorted by the primary key"
    return "", "in the order SQLite returns them"


def like_pattern(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def check_query(sql) -> str:
    q = str(sql or "").strip()
    if not q:
        fail("Type a query, for example: SELECT * FROM customers WHERE city = 'Lahore'")
    if len(q) > 20000:
        fail("The query is too long (at most 20,000 characters).")
    body = re.sub(r"^(\s*(--[^\n]*\n|/\*.*?\*/))*", "", q, flags=re.S).strip()
    first = re.match(r"[A-Za-z]+", body)
    if not first or first.group(0).lower() not in READ_WORDS:
        fail("Only reading queries are run (SELECT, WITH, VALUES, EXPLAIN or PRAGMA). "
             "This app never changes the database.")
    return q.rstrip().rstrip(";")
