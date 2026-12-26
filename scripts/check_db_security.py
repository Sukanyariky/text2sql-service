"""Checks a database URL behaves as a read-only, time-limited app user.

Usage (URL is read from an environment variable, never written in a file):
    set DB_CHECK_URL=postgresql+psycopg://app_reader:...@.../supply_chain?sslmode=require
    python -m scripts.check_db_security
"""

import os

from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

engine = create_engine(os.environ["DB_CHECK_URL"])

with engine.connect() as connection:
    count = connection.execute(text("SELECT COUNT(*) FROM shipments")).scalar()
    print(f"1. Shipments visible: {count}")

for label, sql in [
    ("2. DELETE attempt", "DELETE FROM shipments"),
    ("3. 10-second query", "SELECT pg_sleep(10)"),
]:
    try:
        with engine.connect() as connection:
            connection.execute(text(sql))
        print(f"{label}: ALLOWED  <-- this should not happen")
    except DBAPIError as exc:
        print(f"{label}: blocked -> {str(exc.orig).splitlines()[0]}")
