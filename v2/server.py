from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CalculatorServer")

@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integer numbers."""
    return a + b


if __name__ == "__main__":
    mcp.run(transport="stdio")