import asyncio

from langchain.agents import create_agent
from langchain_mcp_adapters.tools import load_mcp_tools

from langgraph.checkpoint.memory import InMemorySaver  ###memeroy

from mcp_client import connect
from v2.model import llm



async def main():
    async with connect() as session:
        tools = await load_mcp_tools(session)
        print("Available tools:")
        for tool in tools:
            print(f"- {tool.name}: {tool.description}")

        metadata_tools = [
            tool for tool in tools
            if tool.name in {"list_tables", "get_table_info"}
        ]

        agent = create_agent(
            model=llm,
            tools=metadata_tools,
            checkpointer=InMemorySaver(),
            system_prompt="""
            You are a BigQuery database assistant.
            Use available tools to answer questions.
            Never invent table names or column names.
            Explain answers in simple language.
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
            print(response["messages"][-1].text)


if __name__ == "__main__":
    asyncio.run(main())
