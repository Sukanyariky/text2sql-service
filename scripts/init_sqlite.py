"""Creates data/sales.db with a small sample sales table (synthetic data)."""

import sqlite3
from pathlib import Path

DB_PATH = Path("data/sales.db")

ROWS = [
    ("Laptop", 1000, "East"),
    ("Phone", 500, "West"),
    ("Tablet", 300, "East"),
    ("Laptop", 1200, "South"),
    ("Phone", 700, "North"),
    ("Tablet", 450, "West"),
    ("Monitor", 800, "North"),
    ("Monitor", 650, "South"),
]

DB_PATH.parent.mkdir(exist_ok=True)          # create the data/ folder if missing
with sqlite3.connect(DB_PATH) as conn:       # normal (writable) connection, setup only
    conn.execute("DROP TABLE IF EXISTS sales")
    conn.execute("CREATE TABLE sales (product TEXT, sales REAL, region TEXT)")
    conn.executemany("INSERT INTO sales VALUES (?, ?, ?)", ROWS)

print(f"Created {DB_PATH} with {len(ROWS)} rows.")