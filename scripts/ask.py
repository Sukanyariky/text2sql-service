"""Ask the database a question from the command line.

Usage:  python -m scripts.ask "Which region has the highest total sales?"
"""

import sys 
import asyncio

from app.core.config import get_settings
from app.services.factory import build_text_to_sql_service

question = " ".join(sys.argv[1:]) or "Show total sales by region"   # words after the command
service = build_text_to_sql_service(get_settings())
answer = asyncio.run(service.ask(question))

print("Question:", answer.question)
print("SQL:     ", answer.sql)
print("Columns: ", answer.result.columns)
for row in answer.result.rows:
    print("         ", row)
if answer.result.truncated:
    print(f"(more rows exist; showing the first {len(answer.result.rows)})")