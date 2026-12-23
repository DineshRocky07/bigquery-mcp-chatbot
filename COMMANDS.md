# Run from the repository root

In PowerShell, start at the directory containing this file. Use Python 3.12. You can skip setup if this checkout already has a configured virtual environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-ui.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:BQ_MODE="demo"
```

For a terminal-only installation use `requirements.txt` for V1 or `v2/requirements.txt` for V2 instead of the UI package list.

| Task | Command |
|---|---|
| Check MCP discovery without Gemini | `python -m shared.mcp_client` |
| V1 manual Python tool loop | `python -m v1.agent` |
| V2 LangChain chat | `python -m v2.agent` |
| Optional V2 web chat | `.\run.ps1` |
| V2 web chat without PowerShell script | `python -m streamlit run app.py --server.address localhost` |
| Run tests | `python -m unittest discover -s tests -v` |

MCP starts automatically. Enter `exit` at the terminal chat prompt to return to PowerShell. The agents need GOOGLE_API_KEY and MODEL_NAME in your local .env even in demo mode. Never commit credentials.

## Live data

Set GCP_PROJECT_ID, BQ_DATASET_ID and the scan cap in .env first. Use a read-only dataset identity with permission to create query jobs. Only use data approved for Gemini metadata sharing. Live reads can incur charges.

```powershell
gcloud auth application-default login
$env:BQ_MODE="live"
python -m shared.mcp_client
```

Choose a chat command from the table. V1 asks for approval before a live read. V2 executes validated reads automatically. The UI uses live data only. Click **Connect Google Cloud** and select a project and dataset. The local Google login applies to the whole app.

To return the terminal to demo mode run `$env:BQ_MODE="demo"`. If an older Streamlit process is running after this folder change, stop it with Ctrl+C and relaunch from the repository root.
