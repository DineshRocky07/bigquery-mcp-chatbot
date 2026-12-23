import asyncio

from shared.mcp_client import connect
from langchain_mcp_adapters.tools import load_mcp_tools

async def main():
    async with connect() as session:
        tools =await load_mcp_tools(session)
        print(tools)

        for tool in tools:
            print(tool.name)
            print(tool.description)
        
        lookup = {
            tool.name: tool
            for tool in tools
        }

        result = await lookup["list_tables"].ainvoke({})

        print(result)


if __name__ == "__main__":
    asyncio.run(main())

