"""Streamlit bridge. Keep data rows local and chat histories per browser session."""
import asyncio
import os
import time
from dataclasses import dataclass

import agent as manual
from bigquery_service import Warehouse
from mcp_client import connect


@dataclass(frozen=True)
class Source:
    mode: str
    project: str
    dataset: str
    cap: int

    def environment(self):
        return dict(BQ_MODE=self.mode, GCP_PROJECT_ID=self.project,
                    BQ_DATASET_ID=self.dataset, BQ_MAX_BYTES_BILLED=str(self.cap))


async def discover(source, table=None):
    async with connect(source.environment()) as session:
        result = (await session.call_tool("get_table_info", {"table_name": table})
                  if table else await session.call_tool("list_tables", {}))
        if result.isError or not result.structuredContent:
            raise ValueError("Metadata unavailable")
        return result.structuredContent


def history(turns):
    # Never include local query rows, approvals or UI errors in model context.
    messages = []
    for turn in turns[-4:]:
        if turn.get("summary"):
            messages.extend([{"role": "user", "content": turn["question"]},
                             {"role": "assistant", "content": turn["summary"]}])
    return messages


def model_stats(usages):
    from litellm import cost_per_token
    stats = {"calls": len(usages)}
    if not usages or not all(usages):
        return stats
    stats["tokens"] = sum(u["total_tokens"] for u in usages)
    try:
        stats["cost"] = sum(sum(cost_per_token(
            model=os.environ["MODEL_NAME"], prompt_tokens=u["input_tokens"],
            completion_tokens=u["output_tokens"])) for u in usages)
    except Exception:
        pass  # Unknown pricing must not hide the answer.
    return stats


async def get_reply(source, version, turns, question):
    from litellm import acompletion
    usages = []
    context = history(turns)
    plan = None
    async with connect(source.environment()) as session:
        if version == "V1":
            async def complete(**kwargs):
                response = await acompletion(**kwargs)
                usage = getattr(response, "usage", None)
                usages.append(dict(input_tokens=usage.prompt_tokens,
                                   output_tokens=usage.completion_tokens,
                                   total_tokens=usage.total_tokens) if usage else None)
                return response

            def hold(data):
                nonlocal plan
                plan = data
                return "Query prepared."

            text = await manual.answer(question, session, await manual.get_tools(session),
                                       complete, context, approve=hold)
        else:
            from langchain.agents import create_agent
            from langchain_mcp_adapters.tools import load_mcp_tools
            from v2.model import llm
            tools = [t for t in await load_mcp_tools(session)
                     if t.name in {"list_tables", "get_table_info", "plan_query"}]
            bot = create_agent(model=llm, tools=tools, system_prompt=manual.SYSTEM)
            response = await bot.ainvoke(
                {"messages": context + [{"role": "user", "content": question}]},
                config={"recursion_limit": 12})
            messages = response["messages"]
            text = messages[-1].text
            for msg in reversed(messages):
                if msg.type == "human":
                    break
                if msg.type == "ai":
                    usages.append(msg.usage_metadata)
                if msg.type == "tool" and msg.name == "plan_query" and plan is None:
                    plan = (msg.artifact or {}).get("structured_content") or {}
            if plan == {}:
                raise ValueError("Invalid plan")
    turn = dict(question=question, text=text, summary=text, **model_stats(usages))
    if plan:
        if bool(plan.get("demo")) != (source.mode == "demo"):
            raise ValueError("Source changed")
        turn.update(plan=plan, source=source, summary="Planned " + plan["sql"],
                    text="Demo plan only. No rows were read." if source.mode == "demo"
                    else "Review this read before running it.")
    return turn


def read(source, turn):
    if source.mode != "live" or source != turn["source"] or turn.get("result"):
        raise ValueError("Invalid or completed read")
    plan = turn["plan"]
    req = plan["request"]
    if "execute" in req or plan.get("demo"):
        raise ValueError("Invalid plan")
    db = Warehouse(source.project, source.dataset, cap=source.cap)
    checked = db.query(**req)
    if any(checked[k] != plan[k] for k in ("sql", "max_bytes_billed", "estimated_bytes")):
        raise ValueError("Plan changed")
    result = db.query(**req, execute=True)
    from v2.results import format_rows
    rows = result["rows"]
    table = req.get("group_by") or req["operation"] == "preview"
    turn.update(result=result, text=f"{len(rows)} rows returned" if table and rows
                else format_rows(req, rows))


async def ask(source, version, turns, question):
    start = time.perf_counter()
    turn = await asyncio.wait_for(get_reply(source, version, turns, question), timeout=90)
    if source.mode == "live" and turn.get("plan"):
        if version == "V1":
            turn["pending"] = True
        else:
            read(source, turn)
    turn["elapsed"] = time.perf_counter() - start
    return turn
