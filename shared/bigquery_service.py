"""Read-only BigQuery access. The model can request a plan, never raw SQL."""
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,299}")
NUMERIC = {"INT64", "INTEGER", "FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"}


def identifier(name):
    if not isinstance(name, str) or not IDENTIFIER.fullmatch(name):
        raise ValueError("Use a simple table or column name.")
    return name


def compile_query(table, fields, operation="preview", columns=None, metric=None,
                  group_by=None, order_by=None, limit=10, last_month=None):
    """Build one SELECT from validated identifiers and fixed SQL fragments."""
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Limit must be 1 to 50.")
    if operation not in ("preview", "count", "sum", "avg", "min", "max"):
        raise ValueError("Unsupported operation.")

    def column(name):
        if identifier(name) not in fields or fields[name] in ("RECORD", "STRUCT", "REPEATED"):
            raise ValueError("Choose a scalar column from the schema.")
        return f"`{name}`"

    order = group = where = ""
    if last_month is not None:
        date = column(last_month)
        kind = fields[last_month]
        if kind not in ("DATE", "DATETIME", "TIMESTAMP"):
            raise ValueError("Last month needs a date or timestamp column.")
        day = date if kind == "DATE" else f"DATE({date})"
        start = "DATE_TRUNC(CURRENT_DATE(), MONTH)"
        where = f" WHERE {day} >= DATE_SUB({start}, INTERVAL 1 MONTH) AND {day} < {start}"

    if operation == "preview":
        if metric is not None or group_by is not None or not isinstance(columns, list) or not 1 <= len(columns) <= 10:
            raise ValueError("Preview requires 1 to 10 explicit columns and no aggregation.")
        select = ", ".join(column(c) for c in columns)
        if len(set(columns)) != len(columns):
            raise ValueError("Choose distinct columns.")
        if order_by is not None:
            order = f" ORDER BY {column(order_by)} DESC"
    else:
        # Accept only a redundant request for the existing descending aggregate sort.
        # Never interpolate a model-supplied ordering expression into SQL.
        if order_by is not None:
            allowed = {"value", "value desc"}
            if isinstance(metric, str):
                allowed.update({metric.lower(), metric.lower() + " desc"})
            if not group_by or not isinstance(order_by, str) or order_by.strip().lower() not in allowed:
                raise ValueError("Grouped results always rank by aggregate descending.")
        if columns:
            raise ValueError("Aggregates use metric and group_by only.")
        if operation == "count":
            if metric is not None:
                raise ValueError("Count counts rows. Omit metric.")
            expression = "COUNT(*)"
        else:
            field = column(metric)
            if fields[metric] not in NUMERIC:
                raise ValueError("Choose a numeric metric.")
            expression = f"{operation.upper()}({field})"
        select = expression + " AS value"
        if group_by is not None:
            key = column(group_by)
            select = f"{key} AS category, " + select
            group = " GROUP BY 1"
            order = " ORDER BY 2 DESC, 1 ASC"
    if not re.fullmatch(r"[a-z0-9-]+\.[A-Za-z_0-9]+\.[A-Za-z_0-9]+", table):
        raise ValueError("Invalid fully qualified table.")
    return f"SELECT {select} FROM `{table}`{where}{group}{order} LIMIT {limit}"


class Warehouse:
    def __init__(self, project, dataset, client=None, cap=100_000_000):
        if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project or ""):
            raise ValueError("Set GCP_PROJECT_ID in .env.")
        if not re.fullmatch(r"[A-Za-z_0-9]{1,1024}", dataset or ""):
            raise ValueError("Set BQ_DATASET_ID in .env.")
        if not 1 <= cap < 2**63:
            raise ValueError("Invalid byte budget.")
        self.dataset = f"{project}.{dataset}"
        self.cap = cap
        self.client = client if client is not None else bigquery.Client(project=project)

    @classmethod
    def configured(cls):
        return cls(os.getenv("GCP_PROJECT_ID"), os.getenv("BQ_DATASET_ID"),
                   cap=int(os.getenv("BQ_MAX_BYTES_BILLED", "100000000")))

    def tables(self):
        items = self.client.list_tables(self.dataset, max_results=101, timeout=20)
        names = [t.table_id for t in items]
        return {"tables": names[:100], "truncated": len(names) > 100}

    def schema(self, table_name):
        table = self.client.get_table(f"{self.dataset}.{identifier(table_name)}", timeout=20)
        if table.table_type != "TABLE" or getattr(table, "external_data_configuration", None):
            raise ValueError("Only native BigQuery tables are supported.")
        return {f.name: "REPEATED" if f.mode == "REPEATED" else f.field_type for f in table.schema}

    def query(self, table_name, *, execute=False, **options):
        fields = self.schema(table_name)
        sql = compile_query(f"{self.dataset}.{table_name}", fields, **options)
        dry = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False, use_legacy_sql=False)
        estimate = self.client.query(sql, job_config=dry, timeout=20).total_bytes_processed
        if estimate is None or not 0 <= estimate <= self.cap:
            raise ValueError("Scan estimate unavailable or over the byte budget.")
        result = {"sql": sql, "estimated_bytes": estimate, "max_bytes_billed": self.cap}
        if execute:
            config = bigquery.QueryJobConfig(maximum_bytes_billed=self.cap, use_legacy_sql=False)
            job = self.client.query(sql, job_config=config, timeout=20)
            result["rows"] = [dict(row.items()) for row in job.result(timeout=60, max_results=50)]
            result["bytes_processed"] = job.total_bytes_processed
            result["bytes_billed"] = job.total_bytes_billed
            result["cache_hit"] = job.cache_hit
        return result


if __name__ == "__main__":
    try:
        print(json.dumps(Warehouse.configured().tables(), indent=2))
    except Exception as exc:
        print("Metadata check failed.", type(exc).__name__, "Check .env, ADC and dataset access.")
        raise SystemExit(1)
