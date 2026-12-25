# BigQuery AI Assistant

[![Test and build](https://github.com/DineshRocky07/bigquery-mcp-chatbot/actions/workflows/ci.yml/badge.svg)](https://github.com/DineshRocky07/bigquery-mcp-chatbot/actions/workflows/ci.yml)

**Ask BigQuery questions in plain English.** See the answer, the SQL behind it and how much data the query scanned.

> “Show me the employee count by department.”

Gemini proposes a grouped count. Python checks the column names, estimates the scan and runs a read-only query. Query Studio displays the breakdown as a table and chart.

[Quick start](#quick-start-on-windows) · [Architecture](#how-the-agent-works) · [Docker setup](DOCKER.md) · [Commands](COMMANDS.md)

![Query Studio dashboard with Gemini sharing turned off and zero model tokens used](docs/images/Dashboard.jpg)

## Two ways to explore your data

- **AI chat** handles questions like “Which department has the highest total salary?” LangChain calls Gemini through LiteLLM and uses Model Context Protocol (MCP) tools to inspect the schema and plan the query.
- **Quick actions** list tables, show columns and count rows with Gemini switched off. The example below shows a live BigQuery table with 10 synthetic employee records. Both checks used zero model tokens.

<details>
<summary>View the employee schema and row count</summary>

![Five employee columns and a cached count of 10 rows](docs/images/QueryStudio.jpg)

</details>

## Tech stack

| Component | What it does |
|---|---|
| Streamlit | Displays chat, tables, charts and query statistics |
| LangChain, LiteLLM and Gemini | Interpret questions and request tools |
| Python and MCP | Expose schema tools and validate structured query plans |
| BigQuery | Estimates scan size and executes capped reads |
| Docker and GitHub Actions | Package the app, run offline tests and check the Streamlit endpoint |

Compare [V1's manual Python tool loop](v1/README.md) with [V2's LangChain agent](v2/README.md). V1 asks for approval before running SQL. V2 runs validated reads automatically.

<details>
<summary>See an example query plan and more questions to try</summary>

> Which department has the highest total salary?

For an employee table with numeric `salary` and a `department` column, the agent can request this plan through MCP.

```json
{"table_name":"employee","operation":"sum","metric":"salary","group_by":"department","limit":1}
```

Python validates the requested fields and builds a read-only query. For the synthetic employee example, the top result is **IT with 290,000**. Your results depend on your data. To compare all departments in a chart, ask for the total salary by department.

| Try asking | What to inspect |
|---|---|
| What tables are available? | MCP table discovery |
| What are the columns in employee? | Names and types from the schema |
| What is the average salary? | A single numeric result |
| Show the five highest salaries with employee names | An ordered preview with explicit columns |
| Show total salary by department | A grouped table and chart in Query Studio |

</details>

## Quick start on Windows

Use Python 3.12 and PowerShell. The first check uses local sample schemas and needs no cloud account.

```powershell
git clone https://github.com/DineshRocky07/bigquery-mcp-chatbot.git
cd bigquery-mcp-chatbot
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-ui.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:BQ_MODE = "demo"
python -m shared.mcp_client
```

Look for `list_tables`, `get_table_info` and `plan_query` in the output. The client starts the MCP server automatically. Demo mode contains schemas only. It cannot return live rows.

### Start the LangChain agent

Set `GOOGLE_API_KEY` and a supported Gemini `MODEL_NAME` in your local [environment file](.env.example). Keep secrets out of Git. Even in CLI demo mode, AI chat uses Gemini and may consume quota.

```powershell
python -m v2.agent
```

Ask **What tables are available?** and then **What columns does the first table have?** Type `exit` to finish.

### Connect live BigQuery

Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install-sdk) and sign in on your machine. Use an identity with read access to the intended dataset and permission to run jobs in the project.

```powershell
gcloud auth application-default login
```

**V2 runs validated reads automatically.** Questions and schema metadata go to Gemini when using AI chat. Local query rows are formatted in Python. Use only data approved for sharing and review the scan cap before connecting.

| Interface | Start it | Choose data |
|---|---|---|
| Query Studio | `python -m streamlit run app.py --server.address localhost` | Select **Connect Google Cloud**, a project and a dataset. The dashboard is live-only. |
| LangChain CLI | `python -m v2.agent` | Set `GCP_PROJECT_ID` and `BQ_DATASET_ID` in .env and run `$env:BQ_MODE="live"` in this shell first. |
| Manual approval CLI | `python -m v1.agent` | Same live settings. Review the proposed SQL before typing `RUN`. |

In Query Studio, **List tables**, **Show columns** and **Count rows** work without Gemini. Count rows runs a capped BigQuery read. Use **Allow sharing with Gemini** below the dashboard title for free-text chat. It starts off and resets when the dataset changes. [Portfolio mode](COMMANDS.md#portfolio-recordings) limits the UI to a single configured dataset for recordings.

## How the agent works

```mermaid
flowchart TD
    UI["Streamlit or CLI"] --> A["LangChain agent"]
    A <-->|"Questions and tool messages"| L["LiteLLM / Gemini"]
    A <-->|"Tool calls"| C["MCP client"]
    C <-->|"Local stdio"| S["MCP server"]
    S -->|"Schema and dry run"| B[("BigQuery")]
    S -->|"Validated plan"| P["Python read executor"]
    P -->|"Rebuild SELECT and enforce byte cap"| B
    B -->|"Rows and job statistics"| R["Local formatter"]
    R --> UI
    UI -->|"Dashboard quick actions"| Q["Local catalog and capped count"]
    Q --> B
```

1. [LangChain](v2/agent.py) calls the model, routes tool requests and collects the replies. The CLI uses in-memory checkpoints. The dashboard keeps separate browser-session history.
2. [MCP](shared/mcp_server.py) lists tables, reads schema and prepares a plan. The model receives no raw SQL execution tool.
3. [The BigQuery service](shared/bigquery_service.py) validates identifiers and operations, checks the dry-run estimate and enforces `maximum_bytes_billed` at execution.
4. [The dashboard](v2/dashboard.py) or [CLI formatter](v2/results.py) displays the result locally. Model cost is an estimate. BigQuery processed bytes, billed bytes and cache status are separate job metrics.

## Docker and Compose

[Dockerfile](Dockerfile) builds the app image. [compose.yaml](compose.yaml) sets the local port and read-only credential mounts. Follow the [hands-on Docker lab](DOCKER.md) for the prerequisites, file explanations and expected checks.

```powershell
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

Open [Query Studio on port 8502](http://127.0.0.1:8502) after the container is healthy. Run `docker compose down` when finished.

## Scope and checks

- Supported reads include previews, counts, sum, average, minimum, maximum, grouping and a previous-calendar-month option. Previews return up to 50 rows. A row limit alone does not limit bytes scanned.
- The table explorer lists visible objects. The model's discovery tool returns up to 100 table names. The query builder supports native tables and simple scalar fields in one dataset. Joins, arbitrary filters and writes are outside this assistant.
- The default scan cap is 100,000,000 bytes per query. It does not cover model usage. Check the generated SQL before relying on an interpretation.
- This is a local app using the host's credentials. A shared deployment needs separate authentication and authorization for each user.

Run the [offline tests](tests/) from the repository root.

```powershell
python -m unittest discover -s tests -v
```

For debugging, isolate the layers in order. Check `python -m shared.mcp_client`, then `python -m v2.agent`, then the dashboard. See the [commands guide](COMMANDS.md) for setup and the [V2 study notes](v2/README.md) for the message flow.
