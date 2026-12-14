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