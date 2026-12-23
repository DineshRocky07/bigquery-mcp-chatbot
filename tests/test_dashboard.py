import unittest
from unittest.mock import patch, AsyncMock

from v2.dashboard import Source, ask, discover, history, read


class DashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.source = Source("live", "test-project", "people", 5000)
        self.plan = dict(request=dict(table_name="employee", operation="count"),
                         sql="SELECT COUNT(*) AS value FROM sample", max_bytes_billed=5000,
                         estimated_bytes=50)

    async def test_connect_uses_shared_client_with_session_settings(self):
        source = Source("demo", "", "", 5000)
        catalog = await discover(source)
        self.assertIn("employee", catalog["tables"])

    async def test_v2_reads_but_demo_does_not(self):
        for mode in ("demo", "live"):
            source = Source(mode, "test-project", "people", 5000)
            with patch("v2.dashboard.get_reply", AsyncMock(return_value=dict(plan=self.plan))), \
                    patch("v2.dashboard.read") as execute:
                await ask(source, [], "Count employees")
                self.assertEqual(execute.call_count, int(mode == "live"))

    def test_reject_source_or_plan_change(self):
        turn = dict(plan=self.plan, source=self.source)
        with patch("v2.dashboard.Warehouse") as db:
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
