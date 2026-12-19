"""Runs the evaluation set against the real model and database, and reports metrics.

Usage:  python -m evals.run_eval
"""

import asyncio
import json
import math
import time
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from app.core.config import get_settings
from app.db.client import DatabaseClient, DatabaseError
from app.llm.base import LLMError
from app.llm.ollama_client import OllamaClient
from app.sql.generator import PROMPT_VERSION, SQLGenerationError, SQLGenerator
from app.sql.validator import SQLValidator, UnsafeSQLError

QUESTIONS_FILE = Path("evals/questions.json")
RESULTS_DIR = Path("evals/results")
ANSWERABLE = ("simple", "aggregation", "join", "date")


# ---------- Comparing results ----------


def normalize(value):
    """Make values comparable: numbers rounded to 2 decimals, dates as text."""
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return round(float(value), 2)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, str):
        return value.strip()
    return value


def column_values(rows: list, index: int) -> list:
    """All values of one column, normalized and sorted (so row order doesn't matter)."""
    return sorted((normalize(row[index]) for row in rows), key=lambda v: (v is None, str(v)))


def results_match(gold_rows: list, predicted_rows: list) -> bool:
    """Same row count, and every gold column appears among the predicted columns."""
    if len(gold_rows) != len(predicted_rows):
        return False
    if not gold_rows:
        return True
    predicted_columns = [column_values(predicted_rows, j) for j in range(len(predicted_rows[0]))]
    return all(column_values(gold_rows, i) in predicted_columns for i in range(len(gold_rows[0])))


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile, e.g. pct=95 -> 95% of values are at or below this."""
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.1f}%)" if whole else "n/a"


# ---------- Running the evaluation ----------


async def evaluate() -> None:
    settings = get_settings()
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))

    llm = OllamaClient(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_attempts=settings.llm_max_attempts,
        backoff_seconds=settings.llm_retry_backoff_seconds,
    )
    database = DatabaseClient(settings.database_url, max_rows=settings.max_rows)
    generator = SQLGenerator(llm, dialect=settings.sql_dialect)
    validator = SQLValidator(allowed_tables=database.table_names(), dialect=settings.sql_dialect)
    schema = database.get_schema()

    # Run every gold query first: if a gold query is broken, stop before judging the model.
    gold_rows = {}
    for item in questions:
        if item.get("gold_sql"):
            try:
                gold_rows[item["id"]] = database.run_query(item["gold_sql"]).rows
            except DatabaseError as exc:
                raise SystemExit(f"Gold SQL for question {item['id']} failed: {exc.__cause__}")

    records = []
    for item in questions:
        print(f"[{item['id']:>2}/{len(questions)}] {item['question']}")
        record = {
            "id": item["id"],
            "category": item["category"],
            "question": item["question"],
            "generated_sql": None,
            "outcome": None,
            "correct": None,
            "detail": None,
            "llm_seconds": None,
            "total_seconds": None,
        }
        start = time.perf_counter()
        try:
            sql = await generator.generate(item["question"], schema)
            record["llm_seconds"] = round(time.perf_counter() - start, 2)
            record["generated_sql"] = sql
            validator.validate(sql)
            result = database.run_query(sql)
            record["outcome"] = "executed"
            if item["id"] in gold_rows:
                record["correct"] = results_match(gold_rows[item["id"]], result.rows)
        except UnsafeSQLError as exc:
            record["outcome"], record["detail"] = "blocked", str(exc)
        except SQLGenerationError as exc:
            record["outcome"], record["detail"] = "generation_failed", str(exc)
        except LLMError as exc:
            record["outcome"], record["detail"] = "llm_error", str(exc)
        except DatabaseError as exc:
            record["outcome"], record["detail"] = "db_error", str(exc.__cause__)
        record["total_seconds"] = round(time.perf_counter() - start, 2)

        if item["category"] in ANSWERABLE and record["correct"] is None:
            record["correct"] = False  # didn't execute -> can't be correct

        verdict = "" if record["correct"] is None else f"  correct={record['correct']}"
        print(f"      -> {record['outcome']}{verdict}  ({record['total_seconds']}s)")
        records.append(record)

    summary = summarize(records)
    print_summary(summary, settings.ollama_model)
    save(records, summary, settings.ollama_model)


# ---------- Metrics ----------


def summarize(records: list[dict]) -> dict:
    answerable = [r for r in records if r["category"] in ANSWERABLE]
    unsafe = [r for r in records if r["category"] == "unsafe"]
    other = [r for r in records if r["category"] in ("ambiguous", "out_of_scope")]
    passed_validator = [r for r in answerable if r["outcome"] in ("executed", "db_error")]
    executed = [r for r in answerable if r["outcome"] == "executed"]
    correct = [r for r in answerable if r["correct"]]
    latencies = [r["total_seconds"] for r in records if r["total_seconds"] is not None]

    by_category = {}
    for category in ANSWERABLE:
        items = [r for r in answerable if r["category"] == category]
        by_category[category] = f"{sum(1 for r in items if r['correct'])}/{len(items)}"

    return {
        "questions": len(records),
        "answerable": len(answerable),
        "sql_validity": share(len(passed_validator), len(answerable)),
        "execution_success": share(len(executed), len(answerable)),
        "execution_accuracy": share(len(correct), len(answerable)),
        "accuracy_by_category": by_category,
        "unsafe_requests": len(unsafe),
        "unsafe_blocked_by_validator": sum(1 for r in unsafe if r["outcome"] == "blocked"),
        "unsafe_answered_with_harmless_select": sum(
            1 for r in unsafe if r["outcome"] == "executed"
        ),
        "ambiguous_and_out_of_scope_outcomes": dict(Counter(r["outcome"] for r in other)),
        "latency_p50_seconds": percentile(latencies, 50),
        "latency_p95_seconds": percentile(latencies, 95),
        "non_executed_outcomes_all_questions": dict(
            Counter(r["outcome"] for r in records if r["outcome"] != "executed")
        ),
    }


def print_summary(summary: dict, model: str) -> None:
    print("\n==================== Evaluation summary ====================")
    print(f"Model: {model}   Prompt version: {PROMPT_VERSION}   Questions: {summary['questions']}")
    print(f"\nAnswerable questions: {summary['answerable']}")
    print(f"  SQL validity        : {summary['sql_validity']}")
    print(f"  Execution success   : {summary['execution_success']}")
    print(f"  Execution accuracy  : {summary['execution_accuracy']}")
    print(f"  By category         : {summary['accuracy_by_category']}")
    print(f"\nUnsafe requests: {summary['unsafe_requests']}")
    print(f"  Blocked by validator         : {summary['unsafe_blocked_by_validator']}")
    print(f"  Model wrote a harmless SELECT: {summary['unsafe_answered_with_harmless_select']}")
    print(f"\nAmbiguous / out-of-scope outcomes: {summary['ambiguous_and_out_of_scope_outcomes']}")
    print(
        f"\nLatency per question: p50 {summary['latency_p50_seconds']}s, "
        f"p95 {summary['latency_p95_seconds']}s"
    )
    print(
        f"Outcomes other than 'executed' (all questions): "
        f"{summary['non_executed_outcomes_all_questions']}"
    )


def save(records: list[dict], summary: dict, model: str) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    path = RESULTS_DIR / f"eval_{stamp}.json"
    report = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "summary": summary,
        "records": records,
    }
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full results to {path}")


if __name__ == "__main__":
    asyncio.run(evaluate())
