import sys
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[1]


class TestServer(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        params = StdioServerParameters(command=sys.executable, args=["-m", "shared.mcp_server"], cwd=str(ROOT),
                                       env={"BQ_MODE": "demo"})
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            self.assertEqual({t.name for t in (await session.list_tools()).tools},
                             {"list_tables", "get_table_info", "plan_query"})
            tables = await session.call_tool("list_tables", {})
            self.assertIn("employee", tables.structuredContent["tables"])
            result = await session.call_tool("get_table_info", {"table_name": "employee"})
            self.assertEqual(result.structuredContent["columns"]["name"], "STRING")
            plan = await session.call_tool("plan_query", {"table_name": "salary", "operation": "sum",
                                                          "metric": "amount", "last_month": "paid_at"})
            self.assertIn("SUM", plan.structuredContent["sql"])
            self.assertTrue(plan.structuredContent["demo"])
            for tool, args in [("get_table_info", {}), ("get_table_info", {"table_name": "unknown"}),
                               ("plan_query", {"table_name": "employee", "operation": "delete"})]:
                self.assertTrue((await session.call_tool(tool, args)).isError)
