"""Manual check for DatabaseClient."""

from app.core.config import get_settings
from app.db.client import DatabaseClient, DatabaseError

settings = get_settings()
db = DatabaseClient(settings.database_url, max_rows=3)   # tiny limit, to see truncation

print("Tables:", db.table_names())
print("\nSchema:\n" + db.get_schema())

result = db.run_query("SELECT product, sales FROM sales ORDER BY sales DESC")
print("\nColumns:", result.columns)
print("Rows:", result.rows)
print("Truncated:", result.truncated)

try:
    db.run_query("INSERT INTO sales VALUES ('Pen', 5, 'East')")
except DatabaseError as error:
    print("\nWrite attempt blocked:", error)