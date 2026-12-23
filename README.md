# BigQuery AI Chatbot

[Run commands](COMMANDS.md) | [V1 Core Python](v1/) | [V2 LangChain](v2/) | [Shared MCP and BigQuery](shared/)

Explore a BigQuery dataset in plain English. Both versions use the same local MCP server and read-only SQL builder. Start from the repository root.

| Folder | Contents | Terminal command |
|---|---|---|
| [v1/](v1/) | Manual Python tool loop with SQL approval and early exercises | `python -m v1.agent` |
| [v2/](v2/) | LangChain agent, usage monitoring, results and optional web chat | `python -m v2.agent` |
| [shared/](shared/) | MCP server and client, BigQuery access, instructions and practice data | `python -m shared.mcp_client` |
| [tests/](tests/) | Offline tests | `python -m unittest discover -s tests` |

## Optional V2 web chat

See [portfolio settings](COMMANDS.md#portfolio-recordings) to limit the UI to one dataset or [Docker Desktop](COMMANDS.md#docker-desktop) for container commands.

From the project root with a Python 3.12 virtual environment named `.venv`, use PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\run.ps1
```

You can also launch with `python -m streamlit run app.py --server.address localhost` inside the activated environment. The former `v2/ui.py` entry point opens the same app.

1. The dashboard is live-only. Each developer should run their own copy and sign in locally with `gcloud auth application-default login`. Keep the app on localhost. A shared deployment would need separate user authentication and credential isolation.
2. Click **Connect Google Cloud**. Select an accessible project and dataset or type an ID if listing permissions are limited. The explorer loads all visible tables and views for that dataset. Switching sources clears chat and sharing consent. Set `BQ_DATASET_LABEL` for a friendly name on the configured dataset.
3. **List tables** reuses the local catalog. **Show columns** caches schemas until refresh. **Count rows** runs a real, capped read on a supported native table. These buttons work without an AI key. Choose Refresh tables if the schema changes.
4. Free-text chat uses MCP and Gemini. Configure `GOOGLE_API_KEY` and `MODEL_NAME` in .env, then enable sharing. MCP table discovery for the model is still limited to 100 names. Use the explorer for the full list. V2 supports read-only queries. The V1 CLI offers SQL review.
5. Ask for a grouped total using actual column names. Review the table, chart, SQL, usage and cache status. Estimated model costs exclude BigQuery. Totals cover displayed turns. The model receives the last four conversational summaries plus your questions and tool metadata. Local row results stay out of chat history sent to Gemini.

[app.py](app.py) starts [the web interface](v2/ui.py). [The dashboard bridge](v2/dashboard.py) connects LangChain to the local MCP server and validated BigQuery reads.

## V2 local setup on Windows

From PowerShell with Git and Python 3.12 installed, start with a fresh clone.

```powershell
git clone https://github.com/DineshRocky07/bigquery-mcp-chatbot.git
cd bigquery-mcp-chatbot
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r v2/requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:BQ_MODE="demo"
.\.venv\Scripts\python.exe -m shared.mcp_client
```

This checks local tool discovery and sample schemas without Gemini or a Google login. The client starts the server automatically. Demo mode has no rows.

### Connect your own dataset

1. Follow [Connect a real dataset](#connect-a-real-dataset) steps 1–2 for Google Cloud CLI login and permissions. Put your own project and dataset IDs in the local `.env`. Keep credentials private.
2. Test the live MCP connection below. The server initializes the cached BigQuery client before listening on standard input. Authentication may take time. Check the table names and first table schema before starting chat.

```powershell
gcloud auth application-default login
$env:BQ_MODE="live"
.\.venv\Scripts\python.exe -m shared.mcp_client
```

3. For chat, set `GOOGLE_API_KEY` and a Gemini `MODEL_NAME` in `.env`. **V2 sends questions and schema metadata to Gemini and automatically runs eligible read queries.** Only use approved datasets. Model and query usage can incur charges. Set `BQ_MAX_BYTES_BILLED` to your per-query scan cap.

```powershell
.\.venv\Scripts\python.exe -m v2.agent
```

Ask "What tables are available?" and "How many rows are in <table>?" using a real table name. Type `exit` to quit. Restart after changing datasets. PowerShell environment variables override .env values. Use `$env:BQ_MODE="demo"` to switch back.

## V1 manual approval walkthrough

A terminal assistant for exploring one BigQuery dataset. Gemini selects tools through LiteLLM. A Python MCP server reads metadata and builds limited read-only SQL. You review the SQL before the application can fetch live rows.

**Start with [agent.py](v1/agent.py).** The older [main.py](v1/main.py) and [tools.py](v1/tools.py) are learning exercises with hardcoded sample data.

## High-level design

**Where does MCP connect?** The chatbot is the host. Its MCP client starts a second Python process on the same machine. The processes exchange JSON-RPC messages over standard input and output (stdio). Only the Python code contacts BigQuery. Gemini requests a named tool through LiteLLM.

```mermaid
flowchart TB
    U["You in PowerShell"]
    subgraph Host["Local process 1 - Python chatbot"]
        A["agent.py - question and history"]
        L["LiteLLM - model adapter"]
        C["mcp_client.py - ClientSession"]
        R["review - local approval"]
        E["Warehouse - recheck and execute"]
    end
    subgraph Server["Local process 2 - MCP server"]
        S["mcp_server.py - FastMCP"]
        D["Demo schemas"]
        W["Warehouse - metadata and dry run"]
    end
    G["Gemini API"]
    B[("Google BigQuery")]
    U -->|Question| A
    A <-->|Messages and tool requests| L
    L <-->|HTTPS| G
    A <-->|Discover and call tools| C
    C <-->|MCP over stdio| S
    S -->|Demo| D
    S -->|Live| W
    W <-->|Schema or scan estimate| B
    A -->|SQL plan| R
    U -->|RUN| R
    R -->|Approved plan| E
    E <-->|Capped query and rows| B
    E -->|Rows in terminal| U
```

Both copies of `Warehouse` use [bigquery_service.py](shared/bigquery_service.py). The server can inspect metadata and estimate a scan. Only the local agent's `review()` path calls `query(execute=True)`. The Gemini key authenticates model requests. Google Application Default Credentials authenticate BigQuery requests.

## MCP data flow

Trace the example **Show the five latest salary payments**. The table and column names below are illustrations. This sequence shows live mode after the user accepts metadata sharing with `SHARE`. The client and server are grouped into a single participant here so the model turns and approval step fit on screen.

```mermaid
sequenceDiagram
    actor U as You
    participant A as Agent
    participant G as Gemini
    participant M as MCP client and server
    participant B as BigQuery
    A->>M: Start subprocess and initialize session
    A->>M: tools/list
    M-->>A: Names, descriptions and input schemas
    U->>A: Show the five latest salary payments
    A->>G: Question and available functions
    G-->>A: Request get_table_info for salary
    A->>M: tools/call with table name
    M->>B: Fetch table metadata
    B-->>M: Column names and types
    M-->>A: Schema
    A->>G: Tool result with matching call ID
    G-->>A: Request plan_query ordered by paid_at
    A->>M: Preview selected columns, limit 5
    M->>B: Check schema and dry-run SELECT
    B-->>M: Estimated bytes
    M-->>A: Validated plan within budget
    A-->>U: Show SQL, scan estimate and cap
    alt User types RUN
        U->>A: RUN
        A->>B: Recheck plan and execute if unchanged
        B-->>A: Up to five rows
        A-->>U: Display rows locally
    else User declines
        A-->>U: Stop after dry run
    end
```

### Three checks for revision

1. **How does Gemini learn which tools exist?** [connect()](shared/mcp_client.py) starts the server and initializes the session. [get_tools()](v1/agent.py) converts MCP definitions into LiteLLM function schemas. Discovery alone reads no BigQuery data.
2. **Which messages reach Gemini?** The question, recent conversation, tool descriptions and requested metadata can reach the model. A schema question can finish here. The model can also ask for `list_tables` before choosing a table.
3. **Where do the rows go?** [plan_query()](shared/mcp_server.py) returns a plan to the agent. The agent prints query results locally and keeps only a status summary in history. Without `RUN`, there is no execution. Demo mode stops after showing SQL.

## Try it in PowerShell

Use Python 3.12 and run commands from this repository. On a fresh checkout, create a virtual environment and install the dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Copy [.env.example](.env.example) to `.env` only if it does not exist. Keep the local file private. To check the sample tools without a Gemini key, run the following commands.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m shared.mcp_client
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set `GOOGLE_API_KEY` and `MODEL_NAME` in `.env` for the interactive assistant. Use a Gemini model with tool support that your account can access. Leave `BQ_MODE=demo` for the first run. Demo chat consumes Gemini quota. The sample MCP tools themselves need no cloud account.

```powershell
.\.venv\Scripts\python.exe -m v1.agent
```

| Try typing | What to look for |
| --- | --- |
| Which tables are available? | The demo has employee, department and salary. |
| What are the columns of employee? | The server supplies id, name and department with types. |
| Show the latest five salary records with employee_id, amount and paid_at, ordered by paid_at. | A preview plan with descending order and a five-row limit. |
| Rank the top three employee_id values by total amount in salary last month using paid_at. | A grouped sum and a previous-calendar-month filter. |
| clear | Erase the local conversation history. |
| exit | Shut down the session and server process. |

The sample dataset contains schemas only. Demo mode prints a proposed statement without retrieving rows or validating the SQL against Google Cloud. Tool choices may vary across model runs.

## Practice with synthetic BigQuery data

The optional [seed_practice.py](shared/seed_practice.py) script creates a separate dataset called `mcp_practice` in the project selected by `GCP_PROJECT_ID`. It uses a real BigQuery account and stores synthetic records. The demo schemas and the live practice tables use different names.

| Live practice table | Rows | Columns |
| --- | ---: | --- |
| employees | 100 | employee_id, name, department_id, department |
| departments | 10 | department_id, department |
| salaries | 1,000 | employee_id, paid_at, amount |
| attendance | 2,000 | employee_id, work_date, status, hours_worked |

**If the tables already exist, skip creation.** To create them in a fresh project, authenticate first and set the project ID in the ignored `.env`. The default region is `asia-south2`. Set `PRACTICE_LOCATION` before creation to choose a different region. Review the project and region before typing `CREATE`. Creating the dataset and loading records requires write permissions. Normal chatbot use only requires read and query permissions.

```powershell
.\.venv\Scripts\python.exe -m shared.seed_practice
```

`fixtures()` builds fictional staff names, ten completed payroll months and twenty preceding weekdays. The data is a snapshot. Use the latest `paid_at` value as a reference when practicing after the calendar changes. `seed()` uses explicit field types, refuses an existing dataset, loads each table separately with `WRITE_EMPTY`, and checks the load count against table metadata. It does not delete, overwrite or refresh tables. If a load fails, check the partial dataset before proceeding. Check table expiration in BigQuery, as the dataset may apply a default lifetime.

### Test the live connection in PowerShell

These overrides apply only to the current terminal. Run the client first to check table discovery without Gemini. Start the agent to ask questions once you have reviewed the sharing prompt and the query controls below.

```powershell
$env:BQ_DATASET_ID = "mcp_practice"
$env:BQ_MODE = "live"
.\.venv\Scripts\python.exe -m shared.mcp_client
.\.venv\Scripts\python.exe -m v1.agent
```

Try these questions in order.

1. Which tables are available?
2. What are the columns and types in employees?
3. Count employees by department. Expect 10 groups of 10 after a fresh load.
4. Show the top three employee_id values by total amount in salaries last month using paid_at.

The first two requests use metadata. The last two require query execution to return actual results. Check the statement before typing `RUN`. To return to the built-in demo in this terminal, set `$env:BQ_MODE = "demo"`.

[Practice tests](tests/test_practice.py) cover dates across a year boundary, row counts, employee references, distinct attendance and payroll entries, and refusing to write to an existing dataset.

## Connect a real dataset

1. Install the [Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk) and restart the terminal. Use an authorized account. For local [Application Default Credentials](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment), run `gcloud auth application-default login`. This sign-in is separate from the Gemini API key.
2. Set `GCP_PROJECT_ID` to the project ID and `BQ_DATASET_ID` to the short dataset ID in `.env`. V1 uses the same project for data and jobs. Use a read-only identity scoped to the intended dataset, with permission to create query jobs in the project. See [BigQuery access controls](https://cloud.google.com/bigquery/docs/access-control).
3. Run `.\.venv\Scripts\python.exe -m shared.bigquery_service` to list actual tables locally. This diagnostic explicitly calls BigQuery even when demo mode is selected. It does not call Gemini or submit SQL. Do not post terminal output containing private metadata.
4. Switch to `BQ_MODE=live` and run `python -m v1.agent`. Only type `SHARE` if your data policy permits sending your questions, table names, column names and types to Gemini. To inspect metadata locally without Gemini, run `python -m shared.mcp_client` instead.
5. Review the SQL, target table, scan estimate and byte cap. Press Enter to decline. Only uppercase `RUN` authorizes execution. Read the rows in the terminal. The assistant receives a status summary in later history, not the row contents. Avoid pasting confidential values into questions.

### What the limits mean

- Only simple top-level identifiers in one configured dataset are supported. Schema lookup rejects views and external tables. The table list can include unsupported objects and is capped at 100 entries.
- The model selects options. Python generates a single SELECT using fixed fragments and schema-checked identifiers. There is no free-form SQL tool. Preview accepts 1–10 explicit scalar columns and an optional descending order. Aggregations cover row count and numeric sum, average, minimum or maximum, optionally grouped by one column.
- Limits range from 1 to 50 rows. Without an order, a preview has no guaranteed ordering. Last month means the previous calendar month in UTC. Joins, nested fields, arbitrary filters, and cross-dataset queries are outside V1.
- A [dry run](https://docs.cloud.google.com/bigquery/docs/running-queries#dry-run) estimates bytes. V1 rejects missing estimates and estimates above `BQ_MAX_BYTES_BILLED` (default 100,000,000 bytes per query). A live job also carries [maximum bytes billed](https://docs.cloud.google.com/bigquery/docs/best-practices-costs#restrict-costs). LIMIT controls output size. It does not guarantee a small scan. The cap is per job and does not cover Gemini usage.
- Model interpretations can be wrong. Check filters, units, columns and ranking before typing RUN. A query timeout does not guarantee cancellation of a submitted job. Check BigQuery job history before retrying.

## Follow a question through the code

### 1. Process and session · [mcp_client.py](shared/mcp_client.py)

- `connect()` is an asynchronous context manager. The Python executable in `sys.executable` starts the server in the same environment. Resolving the script path relative to the client keeps it independent of the shell's working directory.
- `stdio_client` opens the streams. The nested `ClientSession` initializes the protocol, then `yield` lends that session to the caller. Leaving the block closes both contexts, including when a request fails.
- `main()` is a diagnostic. It prints tool definitions, lists tables, and tries the first table's schema. An empty dataset skips the schema request. Server stdout carries protocol messages, so send diagnostic logs to stderr.

### 2. Tool registration · [mcp_server.py](shared/mcp_server.py)

| Function | Role |
| --- | --- |
| `warehouse` | Creates a client lazily in live mode and reuses it for this process. Restart after changing environment settings. |
| `schema` | Selects a demo schema or requests metadata through the live service. Unknown demo names fail. |
| `fail` | Keeps detailed provider exceptions out of ordinary model replies. |
| `list_tables` | Gives the model a list of names and a truncation indicator. |
| `get_table_info` | Accepts a short table name and returns a mapping of columns to types. |
| `plan_query` | Accepts a structured request and returns SQL plus the validated planning context. No MCP tool can submit a paid read. |

The `@mcp.tool()` decorator registers each function. Type annotations become input schema fields. The docstring tells the model when to use the function. The tool name alone is a weak description, so give every new tool a precise docstring.

### 3. The decision loop · [agent.py](v1/agent.py)

`get_tools()` converts each MCP tool into a LiteLLM function declaration. The tool name and description stay the same. The MCP field `inputSchema` becomes `function.parameters`. This is the adapter you can compare with LangChain in V2.

`answer()` follows one question through at most five model turns. It keeps up to four earlier question/answer pairs. This bounds the number of messages, not the number of tokens in an individual message.

1. Send the system instructions, recent conversation, user question and tool definitions through `acompletion`. Awaiting it lets Python suspend this task during network I/O.
2. Save the complete assistant response. A tool request can have empty text. Preserving the whole object keeps call IDs and Gemini metadata intact.
3. If no tool is requested, return the answer. Otherwise validate the name and decode the arguments with `json.loads`. The model requests actions. The Python client executes them.
4. For metadata, append a tool message with the matching `tool_call_id`. Use `json.dumps` to turn the Python data into text. The next model turn can answer or request another tool. A rejected plan may be corrected within the turn limit.
5. A successful plan leaves the loop immediately for `review()`. The model cannot type RUN in the terminal. When approved, the app reconstructs the plan, checks for changes and calls the service locally. Raw rows are printed locally and excluded from model history.

`main()` manages the demo/live boundary, interactive prompts and history. A single question can take one call for a greeting, two for a schema answer or several for discovery followed by a plan. The ceiling prevents an endless sequence of tool requests. Provider retries can add network attempts.

### 4. From intent to SQL · [bigquery_service.py](shared/bigquery_service.py)

Example request after schema discovery

```json
{
  "table_name": "salary",
  "operation": "sum",
  "metric": "amount",
  "group_by": "employee_id",
  "last_month": "paid_at",
  "limit": 3
}
```

Equivalent demo SQL, formatted for reading

```sql
SELECT `employee_id` AS category, SUM(`amount`) AS value
FROM `sample-project.demo.salary`
WHERE `paid_at` >= DATE_SUB(DATE_TRUNC(CURRENT_DATE(), MONTH), INTERVAL 1 MONTH)
  AND `paid_at` < DATE_TRUNC(CURRENT_DATE(), MONTH)
GROUP BY 1
ORDER BY 2 DESC, 1 ASC
LIMIT 3
```

- `identifier()` checks the shape of a name. `compile_query()` also checks column membership and type. A valid-looking name is insufficient if the column does not exist.
- `GROUP BY 1` groups on the first selected expression. Sorting on the second expression ranks totals. The first expression breaks ties. The date range includes the start of last month and excludes the start of this month.
- `Warehouse.configured()` reads project, dataset and budget from the environment. The constructor accepts a replacement client for testing. No key file belongs in the repository.
- `tables()` reads one extra item to detect truncation. `schema()` fetches table metadata, rejects unsupported sources and marks repeated columns. These operations do not require Gemini.
- `query()` builds SQL and requests a dry run. Execution defaults to false. The CLI rebuilds and compares the plan after approval. The execution path rechecks the byte ceiling before submitting a job and converts rows to dictionaries.

## Verification and troubleshooting

| File | What is checked |
| --- | --- |
| [tests/test_agent.py](tests/test_agent.py) | Simulated decisions, bad tool arguments, rejected plans, loop termination, approval and changed plans. |
| [tests/test_server.py](tests/test_server.py) | Real stdio process, discovery, schema lookup, SQL planning and invalid inputs with demo data. |
| [tests/test_bigquery.py](tests/test_bigquery.py) | Fake BigQuery client, metadata limits, SELECT generation, date boundaries, disallowed identifiers, estimates and billing cap. |

These tests require no Google credentials. Passing them does not establish access to a live dataset.

| Symptom | First check |
| --- | --- |
| Server waits without a prompt | Normal when started directly. Run the client or agent instead. |
| FastMCP import fails | Reinstall the pinned SDK with the same virtual environment interpreter. |
| DefaultCredentialsError | Run the local ADC login and confirm you used the correct Google account. |
| Forbidden or NotFound | Check the project, short dataset ID and IAM access. |
| Gemini quota or availability error | Check model access and quota. Test the local MCP client independently. |
| Plan rejected | Check the requested columns, metric type, date field and scan budget. Simplify the question before increasing any cap. |

## Learning checkpoints and V2

Review the earlier commits for [chat memory](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/6463ea4), [manual function calling](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/a26baf6), [MCP server](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/cf50f6f), [MCP client](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/c4bb15c) and [bounded tool loop](https://github.com/DineshRocky07/bigquery-mcp-chatbot/commit/cd351bf). The original examples used a different response format.

For V2, keep the server and BigQuery service as a comparison point. Try replacing the adapter and model loop with LangChain, then move conversation state into LangGraph. Keep the local approval boundary and run the same failure cases. A useful revision exercise is to draw the exact messages that cross the model boundary and explain which data stays local.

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

| What to inspect in [model.py](v2/model.py) | Why it matters |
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
| `python -m v2.chain` | [The prompt](v2/prompts.py) turns a dictionary into messages. [The chain](v2/chain.py) passes those messages to the model with `prompt \| llm`. This call uses Gemini quota. |
| `python -m v2.mcp_tools` | [The adapter exercise](v2/mcp_tools.py) imports the shared MCP connection, converts the BigQuery server tools to LangChain tools and explicitly calls list_tables. Set `$env:BQ_MODE="demo"` in PowerShell first for sample data. |

The adapter makes tools callable. The exercise still chooses a tool by name. The next step is to let an agent choose between list_tables and get_table_info while the MCP session remains open. Keep SQL execution under local approval.

For an independent calculator walkthrough, see [MCP Learning Lab](https://github.com/DineshRocky07/mcp-learning-lab).

### V2 metadata agent

Run `python -m v2.agent` from the repository root with `$env:BQ_MODE="demo"`. This exercise calls Gemini. Keep demo mode on for this version. It does not yet include V1's live metadata consent prompt or SQL review.

[The agent](v2/agent.py) discovers the available tools. Its allowlist now exposes `list_tables`, `get_table_info` and `plan_query` to the model.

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

1. [v2/agent.py](v2/agent.py) gives the model three tools. After schema lookup the model can request `plan_query(table_name="employee", operation="count")`.
2. [mcp_server.py](shared/mcp_server.py) resolves the table schema and forwards the options to the SQL builder. Live mode goes through `Warehouse.query` for a dry run and byte budget check.
3. [bigquery_service.py](shared/bigquery_service.py) uses `compile_query` to allow only supported operations and validated identifiers. It builds a SELECT from fixed SQL fragments.

```sql
SELECT COUNT(*) AS value FROM `sample-project.demo.employee` LIMIT 10
```

The limit applies to output rows. COUNT covers all input rows. For average salary, use `table_name="salary", operation="avg", metric="amount"`. The demo rejects `delete` and unknown columns.

The tool returns SQL, the validated request options and a scan estimate (null in demo). It returns no rows. For future approval, display the tool result directly and keep execution outside the model.

### V2 total row counts

In [v2/agent.py](v2/agent.py), read the last line of the loop as three steps.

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

Ask for a total, average, minimum, maximum, count, grouped breakdown or ordered preview. For example, try "Show total salary by department" if those columns exist. The agent passes the MCP request options to the same validated query builder as V1. [results.py](v2/results.py) formats the returned rows locally. The displayed values are kept out of the model history.

The CLI reuses a BigQuery client across reads and prints elapsed time per question. Its 60-second timeout covers agent planning. Startup and local BigQuery execution are separate. Use `exit` to finish. If a question stalls, test `python -m shared.mcp_client` separately to check MCP and metadata access without Gemini.

### V2 model usage per question

[monitoring.py](v2/monitoring.py) scans backward to the latest human message and adds the reported token counts from each AI reply, including tool requests. Previous turns are excluded, though history sent again in the current request contributes input tokens. LiteLLM estimates USD from the model name and input/output counts. This excludes BigQuery charges and may differ from provider billing. Missing usage or pricing is reported as unavailable.

Call `answer()` once per question because it can execute a database read. Pass the same message list to `usage_summary()` for local accounting.

### BigQuery job usage

The CLI waits for the read to finish before displaying processed MiB, billed MiB and cache status. The earlier dry-run estimate is separate. A cache hit can show zero processed and billed bytes even when the query returns an answer. Billed bytes measure data volume. They do not tell you the final invoice amount. Run the same aggregate twice to compare both jobs. Even the first run can use an existing cached result.
