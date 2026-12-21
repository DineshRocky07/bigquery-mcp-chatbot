# BigQuery AI Chatbot

**In progress** · Python, LiteLLM and Gemini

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

## Next steps

1. Expose the sample function through an MCP server. Have a client discover the tool and call it directly so it can be tested independently of Gemini.
2. Connect the client to LiteLLM. Replace the sample function with read-only BigQuery schema lookup and test a missing table.
3. Add bounded row previews, error handling and tests before introducing generated SQL.

The next project will use LangChain to revisit tool definitions and orchestration. Compare how the framework handles the message history, tool calls and results you can see here.
