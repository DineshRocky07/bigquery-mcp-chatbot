import asyncio
import os
import time
from functools import lru_cache

from langchain.agents import create_agent
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.checkpoint.memory import InMemorySaver

from shared.bigquery_service import Warehouse
from shared.mcp_client import connect
from v2.model import llm
from v2.results import format_rows
from v2.monitoring import usage_summary


@lru_cache(maxsize=1)
def connection():
    return Warehouse.configured()


def answer(messages):
    for msg in reversed(messages):
        if msg.type == "human":
            break

        if msg.type != "tool" or msg.name != "plan_query":
            continue

        plan = (msg.artifact or {}).get("structured_content")

        if not plan:
            return "Could not prepare the query."

        req = plan["request"]
        if plan.get("demo") or os.getenv("BQ_MODE") != "live":
            return "Demo mode only. No data was read."

        try:
            db = connection()

            result = db.query(
                **req,
                execute=True
            )
            rows = result["rows"]
            processed = result.get("bytes_processed")
            billed = result.get("bytes_billed")
            cached = result.get("cache_hit")

            if processed is not None:
                print(f"BigQuery scanned: {processed / 1024**2:.4f} MiB")

            if billed is not None:
                print(f"BigQuery billed: {billed / 1024**2:.4f} MiB")

            print(f"Cache hit: {cached}")
        except Exception as exc:
            return f"Query failed ({type(exc).__name__}). Check access and query limits."

        return format_rows(req, rows)

    return messages[-1].text



async def main():
    async with connect() as session:
        tools = await load_mcp_tools(session)
        agent_tools = [
                tool for tool in tools
                if tool.name in {
                    "list_tables",
                    "get_table_info",
                    "plan_query"
                }
            ]

        agent = create_agent(
            model=llm,
            tools=agent_tools,
            checkpointer=InMemorySaver(),
            system_prompt="""
                    You are an intelligent BigQuery data analyst.

                    1. Discover available tables using list_tables.
                    2. Inspect schema using get_table_info before querying.
                    3. Use plan_query for data retrieval.
                    4. Support count, avg, sum, min, max and preview.
                    5. Use group_by for category-wise analysis.
                    6. Use order_by and limit for top record requests.
                    7. Understand spelling mistakes and natural language.
                    8. Never invent tables, columns or results.
                    9. Do not display SQL unless requested.
                    10. Explain unsupported requests honestly.
                    """)

        config = {
                "configurable": {"thread_id": "user_1"},
                "recursion_limit": 8
            }

        mode = os.getenv("BQ_MODE", "demo")
        print(f"BigQuery Assistant  |  {mode.upper()}  |  Type exit to quit")
        if mode == "live":
            print("Questions and schema metadata go to Gemini. Reads may incur charges.")

        while True:
            try:
                question = input("\nYou: ").strip()
            except EOFError:
                break
            if question.lower() == "exit":
                break
            if not question:
                continue

            started = time.perf_counter()
            print("Checking your question...", flush=True)
            try:
                response = await asyncio.wait_for(
                    agent.ainvoke(
                        {"messages": [{"role": "user", "content": question}]},
                        config=config,
                    ),
                    timeout=60,
                )
            except TimeoutError:
                print("The agent timed out after 60 seconds. Please try again.")
                continue
            except Exception as exc:
                print(f"Request failed ({type(exc).__name__}). Please retry.")
                continue

            reply = answer(response["messages"])

            usage = usage_summary(
                response["messages"],
                llm.model
            )

            print(f"\nAssistant: {reply}")
            print("-" * 55)
            print(usage)
            print(f"Elapsed: {time.perf_counter() - started:.1f}s")
            print("-" * 55)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped.")
