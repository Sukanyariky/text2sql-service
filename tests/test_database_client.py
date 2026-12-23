"""Tests for DatabaseClient's schema description."""

import sqlite3

from app.db.client import DatabaseClient


def make_client(tmp_path) -> DatabaseClient:
    """A throwaway database: 'status' has 3 values, 'note' has 20 different values."""
    db_file = tmp_path / "test.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE shipments (id INTEGER PRIMARY KEY, status TEXT, note TEXT)")
        conn.executemany(
            "INSERT INTO shipments VALUES (?, ?, ?)",
            [(i, ["delivered", "delayed", "in_transit"][i % 3], f"note {i}") for i in range(20)],
        )
    return DatabaseClient(f"sqlite:///{db_file.as_posix()}")


def test_short_text_columns_list_their_values(tmp_path):
    schema = make_client(tmp_path).get_schema()
    assert "status (TEXT) values: 'delayed', 'delivered', 'in_transit'" in schema


def test_columns_with_many_values_are_not_listed(tmp_path):
    schema = make_client(tmp_path).get_schema()
    note_line = next(line for line in schema.splitlines() if "note" in line)
    assert "values:" not in note_line
