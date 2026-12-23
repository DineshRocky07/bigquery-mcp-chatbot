"""Shared MCP session and a standalone discovery check."""
import asyncio
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@asynccontextmanager
async def connect(settings=None):
    # MCP forwards a limited environment. The child also reads the project .env.
    keys = ("BQ_MODE", "GCP_PROJECT_ID", "BQ_DATASET_ID", "BQ_MAX_BYTES_BILLED",
            "GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_CONFIG", "APPDATA", "LOCALAPPDATA")
    env = {k: os.environ[k] for k in keys if k in os.environ}
    if settings:
        env.update({k: settings[k] for k in keys[:4] if k in settings})
    params = StdioServerParameters(command=sys.executable, args=["-m", "shared.mcp_server"], cwd=str(ROOT),
                                   env=env)
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        yield session


async def main():
    async with connect() as session:
        for tool in (await session.list_tools()).tools:
            print(tool.name, tool.description, tool.inputSchema)
        result = await session.call_tool("list_tables", {})
        if result.isError:
            print("Table discovery failed. Check configuration and permissions.")
            return
        names = result.structuredContent["tables"]
        print("Tables:", names)
        if names:
            info = await session.call_tool("get_table_info", {"table_name": names[0]})
            print("First table:", "unavailable" if info.isError else info.structuredContent)


if __name__ == "__main__":
    asyncio.run(main())
