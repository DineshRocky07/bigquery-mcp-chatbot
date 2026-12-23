"""MCP metadata and planning tools. There is deliberately no execution tool."""
import os
from functools import lru_cache
from typing import Any

from mcp.server.fastmcp import FastMCP

from shared.bigquery_service import Warehouse, compile_query

mcp = FastMCP("BigQueryAssistant")
SAMPLES = {
    "employee": {"id": "INTEGER", "name": "STRING", "department": "STRING"},
    "department": {"id": "INTEGER", "name": "STRING"},
    "salary": {"employee_id": "INTEGER", "amount": "NUMERIC", "paid_at": "DATE"},
}


@lru_cache(maxsize=1)
def warehouse():
    mode = os.getenv("BQ_MODE", "demo")
    if mode == "demo":
        return None
    if mode != "live":
        raise ValueError("BQ_MODE must be demo or live.")
    return Warehouse.configured()


def schema(db, name):
    if db is not None:
        return db.schema(name)
    if name not in SAMPLES:
        raise ValueError("Unknown demo table. Call list_tables.")
    return SAMPLES[name]


def fail(exc):
    # Avoid returning provider messages, SQL, or local paths to the model.
    if isinstance(exc, ValueError) and type(exc) is ValueError:
        raise ValueError("Check the dataset, table, column types and byte budget.") from None
    raise RuntimeError(f"{type(exc).__name__}: check credentials, access and configuration.") from None


@mcp.tool()
def list_tables() -> dict[str, Any]:
    """List the available tables in the single configured dataset."""
    try:
        db = warehouse()
        return db.tables() if db is not None else {"tables": list(SAMPLES), "truncated": False}
    except Exception as exc:
        fail(exc)


@mcp.tool()
def get_table_info(table_name: str) -> dict[str, Any]:
    """Read the top-level column names and types for one table by short name."""
    try:
        return {"table_name": table_name, "columns": schema(warehouse(), table_name)}
    except Exception as exc:
        fail(exc)


@mcp.tool()
def plan_query(table_name: str, operation: str, columns: list[str] | None = None,
               metric: str | None = None, group_by: str | None = None,
               order_by: str | None = None, limit: int = 10,
               last_month: str | None = None) -> dict[str, Any]:
    """Plan a read after inspecting the schema. Never fetch rows here.

    Use preview with 1-10 column names and optional descending order_by.
    Use count for rows or sum/avg/min/max with a numeric metric. Optional
    group_by ranks aggregates descending. last_month is a date column name
    for the previous calendar month in UTC. Use limit from 1 to 50.
    """
    try:
        db = warehouse()
        options = dict(operation=operation, columns=columns, metric=metric,
                       group_by=group_by, order_by=order_by, limit=limit, last_month=last_month)
        if db is None:
            sql = compile_query(f"sample-project.demo.{table_name}", schema(db, table_name), **options)
            result = {"sql": sql, "estimated_bytes": None, "demo": True}
        else:
            result = db.query(table_name, **options)
        result["request"] = dict(table_name=table_name, **options)
        return result
    except Exception as exc:
        fail(exc)


if __name__ == "__main__":
    warehouse()
    mcp.run(transport="stdio")
