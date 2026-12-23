import asyncio

from langchain.agents import create_agent
from langchain_mcp_adapters.tools import load_mcp_tools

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
            system_prompt="""
            You are a BigQuery database assistant.
            Use available tools to answer questions.
            Never invent table names or column names.
            Explain answers in simple language.
            """
        )
        question = input("You: ")

        response = await agent.ainvoke(
        {
            "messages": [
                    {
                        "role": "user",
                        "content": question
                    }
                ]
             },
             config={"recursion_limit": 8})
        print(response["messages"][-1].text)


if __name__ == "__main__":
    asyncio.run(main())
