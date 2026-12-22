import unittest
from types import SimpleNamespace as Obj
from unittest.mock import Mock

from bigquery_service import Warehouse, compile_query

TABLE = "sample-proj.sales.orders"
FIELDS = {"product": "STRING", "price": "FLOAT", "created": "TIMESTAMP", "tags": "REPEATED"}


class TestWarehouse(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.db = Warehouse("sample-proj", "sales", self.client)
        self.client.get_table.return_value = Obj(
            table_type="TABLE", schema=[Obj(name=n, field_type=t, mode="NULLABLE") for n, t in FIELDS.items()])
        self.client.query.return_value.total_bytes_processed = 500

    def test_list(self):
        self.client.list_tables.return_value = [Obj(table_id=str(i)) for i in range(101)]
        result = self.db.tables()
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["tables"]), 100)

    def test_preview(self):
        plan = self.db.query("orders", columns=["price"], order_by="created")
        self.assertEqual(plan["sql"], f"SELECT `price` FROM `{TABLE}` ORDER BY `created` DESC LIMIT 10")
        self.assertTrue(self.client.query.call_args.kwargs["job_config"].dry_run)
        self.assertNotIn("rows", plan)

    def test_aggregate(self):
        sql = compile_query(TABLE, FIELDS, "sum", metric="price", group_by="product", last_month="created")
        self.assertIn("SUM(`price`)", sql)
        self.assertIn("INTERVAL 1 MONTH", sql)
        self.assertIn("GROUP BY 1 ORDER BY 2 DESC", sql)

    def test_ranked_sum(self):
        options = dict(operation="sum", group_by="product", metric="price")
        expected = compile_query(TABLE, FIELDS, **options)
        self.assertEqual(compile_query(TABLE, FIELDS, order_by="price DESC", **options), expected)
        for order in ["price ASC", "price DESC; DROP", "product"]:
            with self.assertRaises(ValueError):
                compile_query(TABLE, FIELDS, order_by=order, **options)

    def test_block_bad_names(self):
        for name in ["other.orders", "orders;DROP TABLE", "o`", "x*", "../orders"]:
            with self.assertRaises(ValueError):
                self.db.schema(name)
        self.client.get_table.assert_not_called()

    def test_bad_options(self):
        for options in [dict(columns=["price"], limit=51), dict(columns=["price"], limit=0),
                        dict(columns=["*"]), dict(columns=["tags"]), dict(columns=["price;"]),
                        dict(operation="delete"), dict(operation="sum", metric="product"),
                        dict(operation="count", last_month="product")]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.db.query("orders", **options)
        self.client.query.assert_not_called()

    def test_budget(self):
        for estimate in [None, 100000001]:
            self.client.query.reset_mock()
            self.client.query.return_value.total_bytes_processed = estimate
            with self.assertRaises(ValueError):
                self.db.query("orders", operation="count", execute=True)
            self.assertEqual(self.client.query.call_count, 1)

    def test_execution_cap(self):
        self.client.query.return_value.result.return_value = [{"value": 4}]
        result = self.db.query("orders", operation="count", execute=True)
        self.assertEqual(result["rows"], [{"value": 4}])
        self.assertEqual(self.client.query.call_args.kwargs["job_config"].maximum_bytes_billed, self.db.cap)

    def test_views(self):
        self.client.get_table.return_value.table_type = "VIEW"
        with self.assertRaises(ValueError):
            self.db.schema("orders")

    def test_missing_config(self):
        with self.assertRaises(ValueError):
            Warehouse("", "", self.client)
