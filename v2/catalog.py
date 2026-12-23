"""Local credentials and live BigQuery explorer. One catalog per Streamlit session."""
import time

import google.auth
from google.auth.transport.requests import AuthorizedSession
from google.cloud import bigquery

from shared.bigquery_service import Warehouse
from v2.results import format_rows


class Catalog:
    def __init__(self):
        self.credentials, self.default = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"])
        self.clients = {}
        self.schemas = {}

    def projects(self):
        # The projects endpoint also works before a default project has been set.
        ids = set()
        params = {"maxResults": 100}
        with AuthorizedSession(self.credentials) as session:
            while True:
                response = session.get("https://bigquery.googleapis.com/bigquery/v2/projects",
                                       params=params, timeout=12)
                response.raise_for_status()
                page = response.json()
                ids.update(p["projectReference"]["projectId"] for p in page.get("projects", []))
                if not page.get("nextPageToken"):
                    return sorted(ids)
                params["pageToken"] = page["nextPageToken"]

    def client(self, project):
        if project not in self.clients:
            self.clients[project] = bigquery.Client(project=project, credentials=self.credentials)
        return self.clients[project]

    def datasets(self, project):
        return sorted(d.dataset_id for d in self.client(project).list_datasets(
            project=project, timeout=12, retry=None))

    def tables(self, source):
        client = self.client(source.project)
        items = client.list_tables(f"{source.project}.{source.dataset}", timeout=12, retry=None)
        return dict(sorted((item.table_id, item.table_type) for item in items))

    def columns(self, source, name):
        key = (source.project, source.dataset, name)
        if key not in self.schemas:
            table = self.client(source.project).get_table(".".join(key), timeout=12, retry=None)
            self.schemas[key] = [{"Column": f.name, "Type": f.field_type, "Mode": f.mode}
                                 for f in table.schema]
        return self.schemas[key]


def shortcut(action, source, catalog, tables, table):
    """Direct actions don't need model calls, MCP startup or metadata sharing."""
    started = time.perf_counter()
    turn = dict(question=action, calls=0, tokens=0, cost=0.0)
    if action == "List tables":
        turn.update(text="Tables and views",
                    grid=[{"Table": name, "Type": kind} for name, kind in tables.items()])
    elif action == "Show columns" and table in tables:
        turn.update(text=f"Columns in {table}", grid=catalog.columns(source, table))
    elif action == "Count rows" and tables.get(table) == "TABLE" and source.mode == "live":
        db = Warehouse(source.project, source.dataset, client=catalog.client(source.project), cap=source.cap)
        req = dict(table_name=table, operation="count")
        result = db.query(**req, execute=True)
        plan = {key: result[key] for key in ("sql", "estimated_bytes", "max_bytes_billed")}
        plan["request"] = req
        turn.update(text=format_rows(req, result["rows"]), plan=plan, result=result)
    else:
        raise ValueError("Select a native table for this action.")
    if action != "List tables":
        turn["question"] += f" · {table}"
    turn["elapsed"] = time.perf_counter() - started
    return turn
