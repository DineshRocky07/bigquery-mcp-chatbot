import asyncio

from langchain.agents import create_agent
from langchain_mcp_adapters.tools import load_mcp_tools

from langgraph.checkpoint.memory import InMemorySaver  ###memeroy

from mcp_client import connect
from v2.model import llm

import os
from bigquery_service import Warehouse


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

        if (
            req["operation"] != "count"
            or req.get("group_by")
            or req.get("last_month")
        ):
            return "Only total row counts are supported here."

        if plan.get("demo") or os.getenv("BQ_MODE") != "live":
            return "Demo mode has schemas only. No rows counted."

        db = Warehouse.configured()

        result = db.query(
            req["table_name"],
            operation="count",
            execute=True
        )

        count = result["rows"][0]["value"]

        return f"The {req['table_name']} table has {count:,} rows."

    return messages[-1].text



async def main():
    async with connect() as session:
        tools = await load_mcp_tools(session)
        print("Available tools:")
        for tool in tools:
            print(f"- {tool.name}: {tool.description}")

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
            You are a BigQuery database assistant.

                Rules:
                1. Use list_tables to discover available tables.
                2. Use get_table_info before planning a query.
                3. Use plan_query to generate SQL.
                4. Never invent table or column names.
                5. For total row counts, use plan_query with operation count.
                6. Do not display SQL unless explicitly requested.
                7. Never invent database results.
                        """
        )

        config = {
                "configurable": {"thread_id": "user_1"},
                "recursion_limit": 8
            }

        while True:
            question = input("You: ").strip()

            if question.lower() == "exit":
                break

            if not question:
                continue

            response = await agent.ainvoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": question
                        }
                    ]
                },
                config=config
            )
            print("Assistant:", answer(response["messages"]))


if __name__ == "__main__":
    asyncio.run(main())
