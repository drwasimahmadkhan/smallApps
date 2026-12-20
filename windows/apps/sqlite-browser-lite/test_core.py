import sqlite3
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SCHEMA = """
CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT DEFAULT 'Lahore', photo BLOB);
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), amount REAL);
CREATE TABLE stock(code TEXT PRIMARY KEY, qty INTEGER) WITHOUT ROWID;
CREATE INDEX ix_city ON customers(city);
CREATE VIEW big_orders AS SELECT * FROM orders WHERE amount > 1000;
INSERT INTO customers(name, city, photo) VALUES ('Ali', 'Lahore', x'00010203'), ('Sara', 'Karachi', NULL),
  ('Bilal_1', 'Multan', NULL), ('100% Zain', 'Lahore', NULL), ('Hina', NULL, NULL);
INSERT INTO orders(customer_id, amount) VALUES (1, 1500), (2, 200.5), (1, 2500), (4, 999);
INSERT INTO stock VALUES ('B2', 5), ('A1', 7);
"""


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "shop data.sqlite"
    con = sqlite3.connect(p)
    con.executescript(SCHEMA)
    con.commit()
    con.close()
    return p


def form(path, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v["db"] = str(path)
    v.update(kw)
    return v


def test_list_tables_counts_rows_and_columns(db):
    r = app.compute(form(db))
    items = dict(r.items)
    assert items["Tables"] == "3" and items["Views"] == "1" and items["Indexes"] == "1"
    assert ["customers", "table", 5, 4, "id, name, city, photo"] in r.rows
    assert ["orders", "table", 4, 3, "id, customer_id, amount"] in r.rows
    assert ["big_orders", "view", "-", 3, "id, customer_id, amount"] in r.rows


def test_pages_search_and_sorting(db):
    r = app.compute(form(db, action=core.ROWS, table="CUSTOMERS", per_page="2", page="3"))
    # 5 rows, 2 per page: page 3 holds only row 5
    assert dict(r.items)["Page"] == "3 of 3"
    assert r.rows == [[5, "Hina", "NULL", "NULL"]]
    r = app.compute(form(db, action=core.ROWS, table="customers", per_page="1"))
    assert r.rows == [[1, "Ali", "Lahore", "<BLOB 4 bytes>"]]
    # _ and % are searched as plain characters, not LIKE wildcards
    assert app.compute(form(db, action=core.SEARCH, table="customers", search="_")).rows == [[3, "Bilal_1", "Multan", "NULL"]]
    assert [x[1] for x in app.compute(form(db, action=core.SEARCH, table="customers", search="LAHORE")).rows] == ["Ali", "100% Zain"]
    r = app.compute(form(db, action=core.ROWS, table="orders", order_by="Amount", direction="Descending"))
    assert [x[2] for x in r.rows] == ["2500.0", "1500.0", "999.0", "200.5"]
    # a WITHOUT ROWID table is paged by its primary key
    assert app.compute(form(db, action=core.ROWS, table="stock")).rows == [["A1", 7], ["B2", 5]]


def test_structure_and_select_query(db):
    r = app.compute(form(db, action=core.STRUCTURE, table="orders"))
    assert r.rows[1] == [2, "customer_id", "INTEGER", "", "", "", "customers(id)", ""]
    assert r.text.startswith("CREATE TABLE orders")
    # Ali's orders 1500 + 2500 = 4000
    q = "SELECT c.name, SUM(o.amount) AS total FROM customers c JOIN orders o ON o.customer_id = c.id " \
        "GROUP BY c.name ORDER BY total DESC;"
    r = app.compute(form(db, action=core.QUERY, query=q))
    assert r.columns == ["name", "total"]
    assert r.rows == [["Ali", "4000.0"], ["100% Zain", "999.0"], ["Sara", "200.5"]]


def test_the_file_is_never_changed(db):
    before = db.read_bytes()
    for q in ("DELETE FROM orders", "PRAGMA journal_mode=WAL", "PRAGMA query_only=0", "SELECT 1; DELETE FROM orders",
              "ATTACH 'other.db' AS o", "WITH x AS (SELECT 1) DELETE FROM orders", "PRAGMA user_version = 5"):
        with pytest.raises(InputError):
            app.compute(form(db, action=core.QUERY, query=q))
    assert db.read_bytes() == before
    assert not (db.parent / "other.db").exists()


def test_bad_input_is_refused_kindly(db, tmp_path):
    with pytest.raises(InputError, match="not an SQLite database"):
        notes = tmp_path / "notes.db"
        notes.write_text("hello", encoding="utf-8")
        app.compute(form(notes))
    with pytest.raises(InputError, match="Did you mean customers"):
        app.compute(form(db, action=core.ROWS, table="customer"))
    with pytest.raises(InputError, match="Page 9 is past the end"):
        app.compute(form(db, action=core.ROWS, table="orders", page="9"))
    with pytest.raises(InputError, match="Rows per page"):
        app.compute(form(db, action=core.ROWS, table="orders", per_page="abc"))
    with pytest.raises(InputError, match="File not found"):
        app.compute(form(tmp_path / "missing.db"))
