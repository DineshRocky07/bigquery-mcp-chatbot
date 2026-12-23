import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from v2.catalog import Catalog, shortcut
from v2.dashboard import Source


class TestCatalog(unittest.TestCase):
    def setUp(self):
        self.source = Source("live", "sample-project", "people", 10000)
        with patch("v2.catalog.google.auth.default", return_value=(Mock(), None)):
            self.catalog = Catalog()
        self.client = Mock()
        self.catalog.clients[self.source.project] = self.client

    def test_projects_paginate_without_default(self):
        with patch("v2.catalog.AuthorizedSession") as http:
            first, last = Mock(), Mock()
            first.json.return_value = dict(projects=[dict(projectReference=dict(projectId="b"))], nextPageToken="next")
            last.json.return_value = dict(projects=[dict(projectReference=dict(projectId="a"))])
            http.return_value.__enter__.return_value.get.side_effect = [first, last]
            self.assertEqual(self.catalog.projects(), ["a", "b"])

    def test_uncapped_catalog_and_zero_model_calls(self):
        self.client.list_tables.return_value = [SimpleNamespace(table_id=str(i), table_type="TABLE")
                                                for i in range(151)]
        tables = self.catalog.tables(self.source)
        turn = shortcut("List tables", self.source, self.catalog, tables, "0")
        self.assertEqual(len(turn["grid"]), 151)
        self.assertEqual(turn["calls"], 0)
        self.client.query.assert_not_called()

    def test_columns_cached_and_view_read_rejected(self):
        self.client.get_table.return_value.schema = [SimpleNamespace(name="id", field_type="INT64", mode="NULLABLE")]
        for _ in range(2):
            shortcut("Show columns", self.source, self.catalog, {"v":"VIEW"}, "v")
        self.client.get_table.assert_called_once()
        with self.assertRaises(ValueError):
            shortcut("Count rows", self.source, self.catalog, {"v":"VIEW"}, "v")
        self.client.query.assert_not_called()

    def test_count_uses_cap_and_executes_once(self):
        with patch("v2.catalog.Warehouse") as db:
            db.return_value.query.return_value = dict(rows=[dict(value=10)], sql="SELECT",
                                                       estimated_bytes=10, max_bytes_billed=10000)
            turn = shortcut("Count rows", self.source, self.catalog, {"staff":"TABLE"}, "staff")
            db.return_value.query.assert_called_once_with(table_name="staff", operation="count", execute=True)
            self.assertEqual(db.call_args.kwargs["cap"], self.source.cap)
            self.assertIn("10 rows", turn["text"])
