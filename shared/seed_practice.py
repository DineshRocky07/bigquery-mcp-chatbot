"""One-time synthetic data generator. This script is never exposed to MCP."""
from datetime import date, timedelta
from os import environ
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import bigquery

DATASET = "mcp_practice"
DEPARTMENTS = ("Engineering", "Sales", "Operations", "Finance", "Design",
               "Support", "Research", "Marketing", "Training", "Quality")


def fixtures(today):
    """Build ten completed payroll months and twenty recent weekdays."""
    months = []
    first = today.replace(day=1)
    for _ in range(10):
        end = first - timedelta(days=1)
        months.append(end.isoformat())
        first = end.replace(day=1)
    days = []
    day = today
    while len(days) < 20:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            days.append(day.isoformat())
    return {
        "departments": (
            "department_id:INTEGER department:STRING",
            [dict(department_id=i, department=name) for i, name in enumerate(DEPARTMENTS, 1)]),
        "employees": (
            "employee_id:INTEGER name:STRING department_id:INTEGER department:STRING",
            [dict(employee_id=i, name=f"Practice Employee {i:03d}",
                  department_id=(i - 1) % 10 + 1, department=DEPARTMENTS[(i - 1) % 10])
             for i in range(1, 101)]),
        "salaries": (
            "employee_id:INTEGER paid_at:DATE amount:INTEGER",
            [dict(employee_id=i, paid_at=month, amount=30000 + (i * 1511) % 65000 + (9 - j) * 300)
             for i in range(1, 101) for j, month in enumerate(months)]),
        "attendance": (
            "employee_id:INTEGER work_date:DATE status:STRING hours_worked:INTEGER",
            [dict(employee_id=i, work_date=day, status="Absent" if (i + j) % 13 == 0 else "Present",
                  hours_worked=0 if (i + j) % 13 == 0 else 7 + (i + j) % 3)
             for i in range(1, 101) for j, day in enumerate(days)]),
    }


def seed(client, location, today):
    target = f"{client.project}.{DATASET}"
    dataset = bigquery.Dataset(target)
    dataset.location = location
    dataset.description = "Synthetic employee data for MCP practice. No real personnel records."
    dataset.labels = {"purpose": "mcp_practice"}
    # Fail on a name collision, even if a pre-existing dataset is empty.
    created = client.create_dataset(dataset, exists_ok=False, timeout=30)
    print("Created", created.dataset_id, created.location, "default expiry ms", created.default_table_expiration_ms, flush=True)
    for name, (spec, rows) in fixtures(today).items():
        schema = [bigquery.SchemaField(*item.split(":"), mode="REQUIRED") for item in spec.split()]
        config = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_EMPTY")
        table_id = f"{target}.{name}"
        job = client.load_table_from_json(rows, table_id, job_config=config, location=location)
        job.result(timeout=120)
        table = client.get_table(table_id)
        if table.num_rows != len(rows) or job.output_rows != len(rows):
            raise RuntimeError(f"Unexpected row count for {name}")
        print(name, table.num_rows, "expires", table.expires, flush=True)


if __name__ == "__main__":
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    project = environ["GCP_PROJECT_ID"]
    location = environ.get("PRACTICE_LOCATION", "asia-south2")
    if input(f"Type CREATE to add {project}.{DATASET} in {location}: ") == "CREATE":
        seed(bigquery.Client(project=project), location, date.today())
