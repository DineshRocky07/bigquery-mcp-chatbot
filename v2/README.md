# V2 | LangChain and MCP study notes

[Project overview](../README.md) · [Run commands](../COMMANDS.md) · [Docker lab](../DOCKER.md)

Run commands from the repository root.

Review the earlier commits for [chat memory](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/6463ea4), [manual function calling](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/a26baf6), [MCP server](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/cf50f6f), [MCP client](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/c4bb15c) and [bounded tool loop](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/cd351bf). The original examples used a different response format.

Trace one question through the agent, MCP tools and local result formatter. Compare the automatic LangChain loop with the manual V1 implementation.

### V2 module 01 · LangChain and LiteLLM

Run these commands in the repository root with the existing virtual environment. The V2 requirements include the V1 pins so the two versions can share the same server.

```powershell
.\.venv\Scripts\python.exe -m pip install -r v2/requirements.txt
.\.venv\Scripts\python.exe -m pip check
$env:LITELLM_LOCAL_MODEL_COST_MAP = "True"
$env:LANGSMITH_TRACING = "false"
.\.venv\Scripts\python.exe v2/model.py
```

The last command calls Gemini and can use API quota. The environment settings affect the current terminal. The first selects bundled pricing data, which may lag provider updates. The second turns off LangSmith tracing for this exercise. Remove these overrides or open a new terminal to return to your previous settings.

| What to inspect in [model.py](../v2/model.py) | Why it matters |
| --- | --- |
| `load_dotenv()` and the key mapping | Read configuration locally and expose the Gemini key under LiteLLM's expected variable name. |
| `ChatLiteLLM` | Wrap a LiteLLM model in LangChain's chat interface. |
| `invoke()` | Submit one question and receive an AIMessage. There is no agent loop in this exercise. |
| `response.text` | Return full text. Indexing a string with `[0]` prints only its first character. |
| `response.usage_metadata` | Inspect token counts if the provider supplied them. |

**Debugging notes.** A timeout fetching model prices is separate from a model request. An offline test reproduced a Pydantic serialization warning with a local LangChain tracer. Temporarily disabling tracing isolates that path without hiding unrelated warnings.

**Dependency check.** The newer wrapper brought in MCP 2, while V1 imports FastMCP from MCP 1. This environment uses langchain-litellm 0.11.1 with MCP 1.30.0. Test adapter discovery as well as running pip check. Package metadata alone did not catch the incompatible import.

For revision, explain the difference between LangChain's AIMessage and LiteLLM's raw response. Then try switching from invoke to ainvoke inside an async function.

**Module 01 checkpoint.** The script now prints the complete answer with `response.text` and reports `response.usage_metadata`. A simulated LiteLLM response verified both fields. The example invocation and print statements now run under `if __name__ == "__main__":` so importing the model makes no extra request.

### V2 prompt chain and MCP adapters

Run these from the repository root with the virtual environment active.

| Command | What to trace |
| --- | --- |
| `python -m v2.chain` | [The prompt](../v2/prompts.py) turns a dictionary into messages. [The chain](../v2/chain.py) passes those messages to the model with `prompt \| llm`. This call uses Gemini quota. |
| `python -m v2.mcp_tools` | [The adapter exercise](../v2/mcp_tools.py) imports the shared MCP connection, converts the BigQuery server tools to LangChain tools and explicitly calls list_tables. Set `$env:BQ_MODE="demo"` in PowerShell first for sample data. |

The adapter makes tools callable. The exercise still chooses a tool by name. The next step is to let an agent choose between list_tables and get_table_info while the MCP session remains open. Keep SQL execution under local approval.

For an independent calculator walkthrough, see [MCP Learning Lab](https://github.com/DineshRocky07/mcp-learning-lab).

### V2 metadata agent

Run `python -m v2.agent` from the repository root with `$env:BQ_MODE="demo"`. This exercise calls Gemini. V2 automatically executes supported live reads. Use demo mode while studying message flow.

[The agent](../v2/agent.py) discovers the available tools. Its allowlist now exposes `list_tables`, `get_table_info` and `plan_query` to the model.

Follow "What tables are available?" through four messages.

1. **Human** supplies the question.
2. **AI** requests the list_tables tool.
3. **Tool** carries the MCP server's reply and matching call ID.
4. **AI** explains the available tables.

`create_agent()` builds the workflow. `ainvoke()` runs it. LangChain routes calls and keeps messages together during that run. The adapter forwards the selected tool to the MCP session. The CLI keeps the MCP connection open across questions.

A local check used simulated model replies and the real demo MCP server to verify tool discovery, schema lookup and SQL planning.

### V2 conversation memory

Run the demo above. Ask "What tables are available?", then "What are the columns in the first one?" and type `exit` to quit.

- Create `InMemorySaver()` once when building the agent. The loop sends only the latest message. LangChain restores earlier messages for the configured thread.
- The CLI uses `user_1` for one local conversation. Restarting the process clears memory. In a shared service, assign a separate thread per conversation and verify ownership before loading it.
- Offline exercise with simulated model replies and no tools: two turns on thread A produced 2 then 4 messages. The first turn on thread B produced 2. Tool calls add more messages.

### V2 query planning

Ask "How many employees are there?" in demo mode. Follow the request through these files.

1. [v2/agent.py](../v2/agent.py) gives the model three tools. After schema lookup the model can request `plan_query(table_name="employee", operation="count")`.
2. [mcp_server.py](../shared/mcp_server.py) resolves the table schema and forwards the options to the SQL builder. Live mode goes through `Warehouse.query` for a dry run and byte budget check.
3. [bigquery_service.py](../shared/bigquery_service.py) uses `compile_query` to allow only supported operations and validated identifiers. It builds a SELECT from fixed SQL fragments.

```sql
SELECT COUNT(*) AS value FROM `sample-project.demo.employee` LIMIT 10
```

The limit applies to output rows. COUNT covers all input rows. For average salary, use `table_name="salary", operation="avg", metric="amount"`. The demo rejects `delete` and unknown columns.

The tool returns SQL, the validated request options and a scan estimate (null in demo). It returns no rows. For future approval, display the tool result directly and keep execution outside the model.

### V2 total row counts

In [v2/agent.py](../v2/agent.py), read the last line of the loop as three steps.

```python
messages = response["messages"]
reply = answer(messages)
print("Assistant:", reply)
```

For "How many rows are in employee?", the messages contain the question, tool requests, tool replies and the model's final text. The count comes later.

1. Search backwards for the latest `plan_query` reply. Stop at the latest user question so an old plan cannot run again. Without a plan, return the model's final text.
2. Read the original request from `msg.artifact["structured_content"]["request"]`. The BigQuery service validates the requested operation and schema.
3. Demo mode stops here. In live mode the CLI automatically calls `Warehouse.query` with the structured request and execution enabled. The service rebuilds SQL, checks the estimated scan and applies the billing cap. Reads may incur charges. V2 sends questions and schema metadata to Gemini without the V1 consent prompt.
4. A simulated result `{"rows": [{"value": 56}]}` gives `rows[0]["value"] == 56`. Python formats the answer locally. This counts rows, which can include duplicate employees.

Use a development dataset with read-only data permissions. The CLI runs the latest plan for each turn. Unsupported filters omitted by the model cannot be detected by this helper.


### V2 results and troubleshooting

Ask for a total, average, minimum, maximum, count, grouped breakdown or ordered preview. For example, try "Show total salary by department" if those columns exist. The agent passes the MCP request options to the same validated query builder as V1. [results.py](../v2/results.py) formats the returned rows locally. The displayed values are kept out of the model history.

The CLI reuses a BigQuery client across reads and prints elapsed time per question. Its 60-second timeout covers agent planning. Startup and local BigQuery execution are separate. Use `exit` to finish. If a question stalls, test `python -m shared.mcp_client` separately to check MCP and metadata access without Gemini.

### V2 model usage per question

[monitoring.py](../v2/monitoring.py) scans backward to the latest human message and adds the reported token counts from each AI reply, including tool requests. Previous turns are excluded, though history sent again in the current request contributes input tokens. LiteLLM estimates USD from the model name and input/output counts. This excludes BigQuery charges and may differ from provider billing. Missing usage or pricing is reported as unavailable.

Call `answer()` once per question because it can execute a database read. Pass the same message list to `usage_summary()` for local accounting.

### BigQuery job usage

The CLI waits for the read to finish before displaying processed MiB, billed MiB and cache status. The earlier dry-run estimate is separate. A cache hit can show zero processed and billed bytes even when the query returns an answer. Billed bytes measure data volume. They do not tell you the final invoice amount. Run the same aggregate twice to compare both jobs. Even the first run can use an existing cached result.

## Future design exercise · BigQuery as a specialist agent

This is a proposed extension. The current V2 app runs a single LangChain agent.

Imagine a user asks, "Compare salary totals by department and prepare a chart."

1. A coordinator passes the question and a session-scoped dataset reference to the BigQuery specialist. The application controls credentials, consent, permissions and the scan limit.
2. The specialist uses the existing MCP tools to validate the columns and plan a grouped sum. The local Python service executes the validated read.
3. A local chart function plots the grouped rows. A reporting agent can draft a summary if the user separately approves sharing those aggregates with its model.

Keep the chart step deterministic. Add a second agent when a separate task requires reasoning, such as explaining differences or drafting an audience-specific report. A shared Python package can serve one application. For separate projects, expose a narrow tool interface and keep authentication and query execution behind it.

**Boundary to remember:** the current Gemini toggle covers chat questions, recent context, schema metadata and plans. It does not authorize sending database rows or aggregates to other agents. Never put credentials or unrestricted SQL into coordinator messages.
