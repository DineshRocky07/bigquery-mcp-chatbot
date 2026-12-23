import unittest
from decimal import Decimal
from v2.results import format_rows


class TestResults(unittest.TestCase):
    def test_count_and_null(self):
        req = dict(table_name="employee", operation="count")
        self.assertIn("10 rows", format_rows(req, [{"value": 10}]))
        self.assertEqual("No matching rows.", format_rows(req, []))
        self.assertEqual("No matching values.", format_rows(req, [{"value": None}]))

    def test_grouped(self):
        req = dict(operation="sum", group_by="department", metric="salary")
        out = format_rows(req, [dict(category="IT", value=Decimal("290000"))])
        self.assertIn("Total salary", out)
        self.assertIn("290,000.00", out)
        self.assertNotIn("category:", out)

    def test_preview(self):
        req = dict(operation="preview", columns=["employee_id", "name"])
        out = format_rows(req, [dict(name="Sam", employee_id=1234)])
        self.assertIn("Employee id", out)
        self.assertIn("1234", out)
        self.assertLess(out.index("1234"), out.index("Sam"))
