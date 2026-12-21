from mcp.server.fastmcp import FastMCP

mcp = FastMCP("BigQueryAssistant")

@mcp.tool()
def get_table_info(table_name: str) -> dict:
    """Get column information for a database table."""

    return {
        "table_name": table_name,
        "columns": ["id", "name", "department"]
    }


@mcp.tool()
def list_tables() -> list[str]:
    return ["employee", "department", "salary"]
if __name__ == "__main__":
    mcp.run(transport="stdio")