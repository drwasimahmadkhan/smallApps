"""SQLite Browser (lite) — browse SQLite tables (read-only)."""
import core
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    action = v.get("action") or core.LIST
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    db = core.Db(v.get("db"))
    try:
        if action == core.LIST:
            return list_tables(db)
        if action == core.QUERY:
            return query(db, v)
        table = db.find_table(v.get("table"))
        if action == core.STRUCTURE:
            return structure(db, table)
        return browse(db, table, v, search=action == core.SEARCH)
    finally:
        db.close()


def list_tables(db) -> Result:
    objs = db.objects()
    kinds = {k: [o for o in objs if o[0] == k] for k in ("table", "view", "index", "trigger")}
    rows = []
    for t, name, _, sql in objs:
        if t not in ("table", "view") or name.startswith("sqlite_"):
            continue
        cols = db.columns(name)
        n = db.count(name) if t == "table" else None
        kind = "view" if t == "view" else ("virtual table" if sql.upper().startswith("CREATE VIRTUAL") else "table")
        rows.append([name, kind, n if n is not None else ("-" if t == "view" else "too slow to count"), len(cols),
                     ", ".join(c["name"] for c in cols[:8]) + (" …" if len(cols) > 8 else "")])
    user_tables = [r for r in rows if r[1] != "view"]
    return Result(items=[("Tables", str(len(user_tables))), ("Views", str(len(kinds["view"]))),
                         ("Indexes", str(len([o for o in kinds["index"] if not o[1].startswith("sqlite_")]))),
                         ("Triggers", str(len(kinds["trigger"]))),
                         ("File", f"{db.path.name} ({human_size(db.path.stat().st_size)}, {db.encoding}, "
                                  f"{db.page_size:,}-byte pages)")],
                  columns=["Table", "Kind", "Rows", "Columns", "Column names"], rows=rows,
                  note="Opened read-only: nothing in the file is changed. Type a table name and choose Show "
                       "table rows, Search or Table structure." if rows else "This database has no tables yet.")


def structure(db, table: str) -> Result:
    cols = db.columns(table)
    objs = db.objects()
    sql = next((s for t, n, _, s in objs if n == table and t in ("table", "view")), "")
    idx = [n for t, n, tbl, _ in objs if t == "index" and tbl == table]
    trg = [n for t, n, tbl, _ in objs if t == "trigger" and tbl == table]
    _, fks = db.run(f"PRAGMA foreign_key_list({core.quote_ident(table)})")
    fk_by_col = {f[3]: f"{f[2]}({f[4]})" if f[4] else f[2] for f in fks}
    rows = [[i + 1, c["name"], c["type"] or "(any)", "yes" if c["notnull"] else "", core.show(c["default"]) if c["default"] is not None else "",
             c["pk"] or "", fk_by_col.get(c["name"], ""), "generated" if c["generated"] else ""]
            for i, c in enumerate(cols)]
    n = db.count(table) if not db.is_view(table) else None
    return Result(items=[("Table", table), ("Columns", str(len(cols))),
                         ("Rows", f"{n:,}" if n is not None else "-"),
                         ("Indexes", ", ".join(idx) or "none"), ("Triggers", ", ".join(trg) or "none")],
                  text=sql or None,
                  columns=["#", "Column", "Type", "Not null", "Default", "Primary key", "References", "Note"], rows=rows)


def browse(db, table: str, v: dict, search: bool) -> Result:
    page, per = core.paging(v.get("page"), v.get("per_page"))
    cols = db.columns(table)
    if not cols:
        fail(f"{table} has no columns that can be read.")
    order, order_words = core.order_clause(db, table, cols, v.get("order_by"), v.get("direction") == "Descending")
    where, params, what = "", [], ""
    if search:
        text = str(v.get("search") or "").strip()
        if not text:
            fail("Type the text to search for.")
        if len(text) > 500:
            fail("The search text is too long (at most 500 characters).")
        where = " WHERE " + " OR ".join(f"CAST({core.quote_ident(c['name'])} AS TEXT) LIKE ? ESCAPE '\\'" for c in cols)
        params = [core.like_pattern(text)] * len(cols)
        what = f' containing "{text}"'
    src = core.quote_ident(table)
    _, cnt = db.run(f"SELECT COUNT(*) FROM {src}{where}", params)
    total = cnt[0][0]
    pages = max(1, -(-total // per))
    if page > pages:
        fail(f"Page {page} is past the end: {total:,} row(s){what} fill {pages} page(s) of {per}.")
    names, rows = db.run(f"SELECT * FROM {src}{where}{order} LIMIT ? OFFSET ?", params + [per, (page - 1) * per], limit=per)
    first = (page - 1) * per + 1 if total else 0
    shown = [[core.show(x) for x in r] for r in rows[:per]]
    note = (f"Rows {first:,} to {first + len(shown) - 1:,} of {total:,}, {order_words}. "
            f"Long text is cut to {core.MAX_CELL} characters and pictures/files show as <BLOB>. "
            "Opened read-only.") if total else f"No rows{what}."
    if search:
        note += " Search ignores upper/lower case for English letters only."
    return Result(items=[("Table", table), ("Rows" + (" found" if search else ""), f"{total:,}"),
                         ("Page", f"{page} of {pages}"), ("Columns", str(len(names)))],
                  columns=names, rows=shown, note=note)


def query(db, v: dict) -> Result:
    sql = core.check_query(v.get("query"))
    _, per = core.paging("1", v.get("per_page"))
    names, rows = db.run(sql, limit=per)
    more = len(rows) > per
    shown = [[core.show(x) for x in r] for r in rows[:per]]
    if not names:
        names, shown = ["Result"], [["(the statement returned no columns)"]]
    note = (f"Showing the first {per:,} rows; there are more. Raise Rows per page (up to {core.MAX_PAGE_ROWS:,}) "
            "or add LIMIT/OFFSET to see others." if more else f"{len(shown):,} row(s).")
    return Result(items=[("Rows shown", f"{len(shown):,}" + ("+" if more else "")), ("Columns", str(len(names))),
                         ("Database", db.path.name)],
                  columns=names, rows=shown, note=note + " Opened read-only: queries cannot change the file.")


SPEC = {
    "slug": "sqlite-browser-lite",
    "name": "SQLite Browser (lite)",
    "tagline": "Browse SQLite tables",
    "button": "Show",
    "inputs": [
        Input("db", "Database file", "file", filetypes=core.DB_TYPES,
              help="Opened read-only; the file is never changed"),
        Input("action", "What to show", "select", value=core.LIST, options=core.ACTIONS),
        Input("table", "Table", help="Name from List tables (upper/lower case does not matter)"),
        Input("search", "Search for (Search in a table)", help="Text found anywhere in a row, e.g. Lahore or 0300"),
        Input("order_by", "Sort by column", help="Optional. Empty = the order rows were added"),
        Input("direction", "Sort direction", "select", value="Ascending", options=["Ascending", "Descending"]),
        Input("page", "Page", value="1"),
        Input("per_page", "Rows per page", value="100", help=f"1 to {core.MAX_PAGE_ROWS}"),
        Input("query", "SELECT query (Run a SELECT query)", "multiline",
              help="Only reading queries: SELECT, WITH, VALUES, EXPLAIN or PRAGMA"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
