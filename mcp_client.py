import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server.py"]
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            print("MCP Server Connected")

            tools = await session.list_tools()

            for tool in tools.tools:
                print("Tool Name:", tool.name)
                print("Description:", tool.description)
                print("Schema:", tool.inputSchema)
            tables = await session.call_tool(
                "list_tables", {}
            )

            if tables.isError:
                print(tables.content)
                return

            print("Tables:", [
                item.text for item in tables.content
            ])

            info = await session.call_tool(
                "get_table_info",
                {"table_name": "employee"}
            )

            if info.isError:
                print(info.content)
                return

            print("Schema result:", info.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())


