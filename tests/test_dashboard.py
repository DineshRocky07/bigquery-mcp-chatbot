import unittest
from unittest.mock import patch, AsyncMock

from dashboard import Source, ask, history, read


class DashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source = Source("live", "test-project", "people", 5000)
        self.plan = dict(request=dict(table_name="employee", operation="count"),
                         sql="SELECT COUNT(*) AS value FROM sample", max_bytes_billed=5000,
                         estimated_bytes=50)

    async def test_v1_waits_and_only_reads_once(self):
        with patch("dashboard.get_reply", AsyncMock(return_value=dict(plan=self.plan, source=self.source))), \
                patch("dashboard.Warehouse") as db:
            turn = await ask(self.source, "V1", [], "Count employees")
            self.assertTrue(turn["pending"])
            db.assert_not_called()
            db.return_value.query.side_effect = [self.plan, {"rows": [{"value": 10}]}]
            read(self.source, turn)
            self.assertIn("10 rows", turn["text"])
            with self.assertRaises(ValueError):
                read(self.source, turn)

    async def test_v2_reads_but_demo_does_not(self):
        for mode in ("demo", "live"):
            source = Source(mode, "test-project", "people", 5000)
            with patch("dashboard.get_reply", AsyncMock(return_value=dict(plan=self.plan))), \
                    patch("dashboard.read") as execute:
                await ask(source, "V2", [], "Count employees")
                self.assertEqual(execute.call_count, int(mode == "live"))

    def test_reject_source_or_plan_change(self):
        turn = dict(plan=self.plan, source=self.source)
        with patch("dashboard.Warehouse") as db:
            with self.assertRaises(ValueError):
                read(Source("live", "test-project", "other", 5000), turn)
            db.assert_not_called()
            db.return_value.query.return_value = dict(self.plan, estimated_bytes=123)
            with self.assertRaises(ValueError):
                read(self.source, turn)
            db.return_value.query.assert_called_once_with(**self.plan["request"])

    def test_history_excludes_local_result(self):
        turns = [dict(question="list", summary="planned", text="private", result={"rows": ["private"]})]
        self.assertNotIn("private", str(history(turns)))
