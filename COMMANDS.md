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

## Portfolio recordings

Set `BQ_PORTFOLIO_ONLY=true` in the local .env alongside GCP_PROJECT_ID, BQ_DATASET_ID and an optional BQ_DATASET_LABEL. Restart Streamlit and connect. The dashboard skips project and dataset enumeration and uses only the configured dataset. The setting controls the UI, not Google permissions. Other users with access to the project may still see resources through Google Cloud. Keep private IDs, credentials, terminal logs and unrelated tabs out of screenshots. Switch the setting to false to restore discovery.

## Docker Desktop

[Open the Docker and Compose lab](DOCKER.md) for file explanations, exercises and troubleshooting.

Use Linux containers. Build from this directory. The image contains Python source and tests. Neither Google credentials nor .env belong in the image.

```powershell
docker compose config --quiet
docker compose build
docker run --rm -e BQ_MODE=demo bigquery-mcp-chatbot:local python -m unittest discover -s tests
```

For the local dashboard, configure .env and authenticate on the host with `gcloud auth application-default login`. Compose mounts those two files read-only. For a nonstandard ADC path, set `$env:ADC_FILE` to the absolute path of the authorized local JSON file. Do not paste credentials into the Dockerfile or commit them.

```powershell
docker compose up -d
docker compose ps
```

Open [the local dashboard](http://127.0.0.1:8502). Only the host loopback interface is published. Stop it with `docker compose down`. If Docker Desktop is unresponsive, check `docker info` before rebuilding. The regular Python launcher works without Docker.
