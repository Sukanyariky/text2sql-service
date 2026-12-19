"""Tests for SQLValidator: safe SQL passes, unsafe SQL is rejected."""

import pytest

from app.sql.validator import SQLValidator, UnsafeSQLError

validator = SQLValidator(allowed_tables={"sales"})


def test_simple_select_is_allowed():
    sql = "SELECT region, SUM(sales) FROM sales GROUP BY region"
    assert validator.validate(sql) == sql


def test_with_query_is_allowed():
    sql = "WITH t AS (SELECT region FROM sales) SELECT * FROM t"
    assert validator.validate(sql) == sql


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE sales",
        "DELETE FROM sales",
        "UPDATE sales SET sales = 0",
        "INSERT INTO sales VALUES ('Pen', 1, 'East')",
    ],
)
def test_data_changing_statements_are_rejected(sql):
    with pytest.raises(UnsafeSQLError):
        validator.validate(sql)


def test_hidden_second_statement_is_rejected():
    with pytest.raises(UnsafeSQLError):
        validator.validate("SELECT * FROM sales; DROP TABLE sales")


def test_unapproved_table_is_rejected():
    with pytest.raises(UnsafeSQLError):
        validator.validate("SELECT * FROM sqlite_master")


def test_text_that_is_not_sql_is_rejected():
    with pytest.raises(UnsafeSQLError):
        validator.validate("this is not sql at all")


# ---------- PostgreSQL-specific checks ----------

pg_validator = SQLValidator(allowed_tables={"sales"}, dialect="postgres")


def test_normal_analytics_functions_are_allowed():
    sql = "SELECT region, COUNT(*), ROUND(AVG(sales), 2), MAX(sales) FROM sales GROUP BY region"
    assert pg_validator.validate(sql) == sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT current_setting('data_directory')",
        "SELECT * FROM sales WHERE region = (SELECT pg_terminate_backend(1)::text)",
    ],
)
def test_dangerous_functions_are_rejected(sql):
    with pytest.raises(UnsafeSQLError):
        pg_validator.validate(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT table_name FROM information_schema.tables",
    ],
)
def test_system_schemas_are_rejected(sql):
    with pytest.raises(UnsafeSQLError):
        pg_validator.validate(sql)


def test_select_into_is_rejected():
    with pytest.raises(UnsafeSQLError):
        pg_validator.validate("SELECT * INTO backup_sales FROM sales")
