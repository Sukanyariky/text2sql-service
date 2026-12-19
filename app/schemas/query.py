"""The shapes of the JSON going in and out of the query endpoint."""

from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """What the caller sends."""

    question: str = Field(
        min_length=3,
        max_length=500,
        description="A question about the data, in plain English.",
        examples=["Which region has the highest total sales?"],
    )


class QueryResponse(BaseModel):
    """What we send back on success."""

    question: str
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool
