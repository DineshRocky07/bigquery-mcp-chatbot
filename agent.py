import asyncio
import sys
import os
import json

from dotenv import load_dotenv
from litellm import acompletion

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

model_name = os.getenv("MODEL_NAME")

async def get_tools(session):

    response = await session.list_tools()

    tools = []

    for tool in response.tools:

        tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or tool.name,
                "parameters": tool.inputSchema
            }
        })

    return tools

async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server.py"]
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            tools = await get_tools(session)

            print("Available tools:", tools)

            question = input("You: ")

            messages = [
                {
                    "role": "user",
                    "content": question
                }
            ]

            for _ in range(4):

                response = await acompletion(
                    model=model_name,
                    api_key=os.getenv("GOOGLE_API_KEY"),
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    num_retries=2
                )

                reply = response.choices[0].message

                messages.append(reply)

                if not reply.tool_calls:
                    print("Assistant:", reply.content)
                    return

                for call in reply.tool_calls:

                    name = call.function.name
                    args = json.loads(call.function.arguments)

                    print("Calling:", name)

                    result = await session.call_tool(
                        name, args
                    )

                    data = [
                        item.text for item in result.content
                    ]

                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": json.dumps({
                            "error": result.isError,
                            "data": data
                        })
                    })

            print("Stopped after four model calls.")

if __name__ == "__main__":
    asyncio.run(main())