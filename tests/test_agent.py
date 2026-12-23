import os
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, Mock, patch

from v1 import agent


def response(tool=None, arguments="{}"):
    calls = [] if tool is None else [Obj(id="x", function=Obj(name=tool, arguments=arguments))]
    return Obj(choices=[Obj(message=Obj(content="done", tool_calls=calls))])


@patch.dict(os.environ, MODEL_NAME="offline", GOOGLE_API_KEY="offline", BQ_MODE="demo")
class TestAgent(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = AsyncMock()
        self.tools = [{"function": {"name": n}} for n in ("list_tables", "plan_query")]
        self.session.call_tool.return_value = Obj(isError=False, structuredContent={"tables": ["employee"]})

    async def run_question(self, complete, approve=agent.review):
        return await agent.answer("question", self.session, self.tools, complete, [], approve)

    async def test_loop(self):
        complete = AsyncMock(side_effect=[response("list_tables"), response()])
        self.assertEqual(await self.run_question(complete), "done")
        self.assertEqual(complete.call_args.kwargs["messages"][-1]["tool_call_id"], "x")

    async def test_failures(self):
        for name, args in [("execute", "{}"), ("list_tables", "["), ("list_tables", "[]")]:
            await self.run_question(AsyncMock(return_value=response(name, args)))
        self.session.call_tool.assert_not_called()
        self.session.call_tool.return_value = Obj(isError=True)
        self.assertIn("failed", await self.run_question(AsyncMock(return_value=response("list_tables"))))

    async def test_rejected_plan(self):
        self.session.call_tool.return_value = Obj(isError=True)
        approve = Mock()
        complete = AsyncMock(return_value=response("plan_query"))
        self.assertIn("failed", await self.run_question(complete, approve))
        approve.assert_not_called()

    async def test_limit(self):
        complete = AsyncMock(return_value=response("list_tables"))
        self.assertIn("limit", await self.run_question(complete))
        self.assertEqual(complete.await_count, agent.MAX_TURNS)

    async def test_plan_stays_local(self):
        complete = AsyncMock(return_value=response("plan_query"))
        self.assertEqual(await self.run_question(complete, Mock(return_value="local")), "local")
        self.assertEqual(complete.await_count, 1)

    @patch.dict(os.environ, BQ_MODE="live")
    @patch("v1.agent.Warehouse.configured")
    def test_approval(self, configured):
        plan = dict(sql="SELECT 1", estimated_bytes=0, max_bytes_billed=100, request={"table_name": "orders"})
        agent.review(plan, lambda _: "no")
        configured.assert_not_called()
        query = configured.return_value.query
        query.return_value = dict(plan, sql="changed")
        self.assertIn("changed", agent.review(plan, lambda _: "RUN"))
        self.assertEqual(query.call_count, 1)
        query.side_effect = [plan, {"rows": [{"id": 32}]}]
        summary = agent.review(plan, lambda _: "RUN")
        self.assertNotIn("32", summary)
        self.assertTrue(query.call_args.kwargs["execute"])
