import asyncio
import sys

from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    server_path = Path(__file__).with_name("server.py")
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(server_path)]
    )
    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            print("Connected to MCP server")

            tools = await session.list_tools()

            for tool in tools.tools:
                print("Tool:", tool.name)
                print("Schema:", tool.inputSchema)

            result = await session.call_tool(
                "add",
                {"a": 10, "b": 5}
            )

            print("Result:", result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
