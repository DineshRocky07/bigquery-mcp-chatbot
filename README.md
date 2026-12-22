# BigQuery AI Chatbot

**In progress** · Python, LiteLLM, Gemini and MCP

Ask "What are the columns in the employee table?" to see Gemini request a Python tool and use its result in an answer. The current tool returns the same sample columns for every table name. It has no connection to Google Cloud and cannot verify whether a table exists.

## Run locally

In PowerShell with Python 3.12 installed, run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a local `.env` file with the two settings below. Fill in your own key and choose a model available to your account. The model shown here was used in a successful test. Live requests use your Gemini quota.

```dotenv
GOOGLE_API_KEY=
MODEL_NAME=gemini/gemini-3.5-flash-lite
```

Keep the key in `.env`, which Git ignores. Start the chatbot with the same Python interpreter you used to install the packages.

```powershell
.\.venv\Scripts\python.exe main.py
```

Try a greeting, then ask about the employee table. Look for the tool name, arguments and result before the final answer. Type `exit` to stop. Restart to clear the conversation.

## Why one question can take two model calls

| Step | Who acts | What happens |
| --- | --- | --- |
| 1 | Gemini | Receives the question and tool schema. It can request `get_table_info` with `{"table_name":"employee"}`. At this point the text content can be empty. |
| 2 | Python | Saves the complete assistant message, decodes the arguments and calls the local function. The sample result contains `id`, `name` and `department`. |
| 3 | Python | Appends the JSON result with role `tool`. The `tool_call_id` connects the result to the original request. |
| 4 | Gemini | Receives the updated conversation and turns the result into a readable answer. |

A greeting can finish in one model call. A tool request needs a second call when you want Gemini to explain the result. Printing the Python result directly would skip that call. Retries can increase the number of network requests.

## Code review notes

| File | What to revisit |
| --- | --- |
| [main.py](main.py) | Loads settings, keeps messages in memory, calls Gemini, dispatches the tool and prints the final answer. |
| [tools.py](tools.py) | Defines the JSON schema the model sees and the Python function that runs locally. The function name and argument names must match the schema. |
| [requirements.txt](requirements.txt) | Lists the pinned Python packages for this checkpoint. |
| [.gitignore](.gitignore) | Keeps the local environment and Python cache out of Git. |

- Read `ai_message.tool_calls` and then `tool_call.function.name`. Keep the full assistant message so the next request includes the tool metadata.
- Use `json.loads()` to turn argument text into a Python dictionary. Use `json.dumps()` to send the result back as JSON text.
- Append the result inside the loop for every requested tool. Make the second model call after the loop so all results are available.
- Long conversations increase input tokens. A future `clear` command should run before the first model call and use `del message[1:]` to preserve the system instruction.

## Checkpoints and verification

| Checkpoint | Evidence |
| --- | --- |
| [Conversation history](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/6463ea4) | Tested the chat loop with simulated replies. |
| [Tool selection](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/5ca7a90) | Gemini requested the employee schema tool with a table name. |
| [Tool execution](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/a26baf6) | Offline and live Gemini checks returned all three sample columns. |

The current loop handles one round of tool requests per user question. It has no automated test suite yet. A successful Gemini call verifies the chat flow only.

## Module 04 - Local MCP server

[mcp_server.py](mcp_server.py) runs separately from the Gemini chatbot. Both tools return sample data. The SDK is pinned to 1.30.0 because this code uses the v1 FastMCP import.

- `@mcp.tool()` registers each function. Type hints describe inputs and the docstring supplies a description.
- The client starts the server over standard input and output (stdio). Run `python mcp_server.py` alone only to check startup. It waits for a client. Use Ctrl+C to stop it.
- After initialization, `list_tools()` discovers the available functions. Calling `list_tables` returns employee, department and salary. Calling `get_table_info` with employee returns id, name and department.
- In this version, read the list from `structuredContent["result"]` and the schema from `json.loads(result.content[0].text)`. Check `isError` first.

A local client verified discovery, both sample results and rejection of a missing table_name. No Gemini or BigQuery credentials were needed. For revision, explain why discovering a tool does not execute it.

## Module 05 - Discover tools from Python

From the project root run `.\.venv\Scripts\python.exe mcp_client.py`. The [client](mcp_client.py) starts its server with the same Python interpreter. No separate server terminal or Gemini credentials are needed.

1. The outer `async with` opens the subprocess streams. The inner one manages the MCP session.
2. `await session.initialize()` performs the handshake.
3. `await session.list_tools()` returns tool descriptions and input schemas. Look for `get_table_info` with a required `table_name` and `list_tables` with no required arguments.

4. After discovery, the client calls both tools. It checks isError before reading each reply. The list arrives as text items, while the schema arrives as JSON text in a single item.

Verified locally with the saved client. The three sample tables are employee, department and salary. The employee columns are id, name and department. For revision, explain why a tool name can appear in the output even when its function has never run.

## Module 06 - Let Gemini select MCP tools

Run `.\.venv\Scripts\python.exe agent.py` from the project root with Gemini configured. Each run accepts one question. The [agent](agent.py) runs up to four model turns. A text answer ends the loop. Otherwise, the agent calls each requested MCP tool, matches its result to the call ID and sends the updated history back to Gemini. Retries may add network requests.

The adapter maps each MCP tool to a LiteLLM function. It copies the name and description, uses the name if the description is empty, and maps `inputSchema` to `parameters`. A newly registered server tool becomes visible on the next discovery run.

| Live prompt | Observed first response |
| --- | --- |
| What tables are available? | Requested `list_tables` |
| What are the columns in the employee table? | Requested `list_tables` first |
| Hello, how are you? | Answered directly |

Tool selection can vary. A separate in-memory experiment let Gemini see each result and choose again. It listed tables, requested the employee schema and answered with id, name and department. These are mock columns. No BigQuery query ran.

For revision, explain why the model needs the tool definitions again after seeing a list of tables, and how the tool call ID connects each reply to its request.

### Agent loop checks

The saved agent passed four local checks using the real MCP server and simulated model replies. A greeting took one turn, table discovery followed by schema lookup took three, a missing argument returned a tool error, and repeated requests stopped after four turns.

## Next steps

1. Test a standalone read-only BigQuery connection by listing tables in one configured dataset.
2. Replace the sample function with read-only BigQuery schema lookup and test a missing table.
3. Add bounded row previews, error handling and tests before introducing generated SQL.

Version 2 of this chatbot will use LangChain to revisit tool definitions and orchestration. Compare how the framework handles the message history, tool calls and results you can see here.
