"""Render validated BigQuery results locally without sending rows to Gemini."""
from decimal import Decimal

LABELS = {"avg": "Average", "sum": "Total", "min": "Minimum", "max": "Maximum"}


def display(value):
    if value is None:
        return "N/A"
    if isinstance(value, (float, Decimal)):
        return f"{value:,.2f}"
    return " ".join(str(value).split())


def format_rows(req, rows):
    if not rows:
        return "No matching rows."

    op = req["operation"]
    group = req.get("group_by")
    metric = req.get("metric")
    title = "Row count" if op == "count" else f"{LABELS.get(op, '')} {metric}"

    if op != "preview" and not group:
        value = rows[0]["value"]
        if value is None:
            return "No matching values."
        if op == "count":
            return f"The {req['table_name']} table has {value:,} rows."
        return f"{title}: {value:,.2f}"

    if group:
        headers = [group.replace("_", " ").capitalize(), title]
        body = [[display(row["category"]), display(row["value"])] for row in rows]
    else:
        keys = req["columns"]
        headers = [key.replace("_", " ").capitalize() for key in keys]
        body = [[display(row[key]) for key in keys] for row in rows]

    widths = [max(map(len, col)) for col in zip(headers, *body)]

    def line(cells):
        return "  |  ".join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()

    divider = "--+--".join("-" * w for w in widths)
    return "\n".join([f"{len(body)} rows returned", line(headers), divider, *map(line, body)])
