# Docker and Compose lab

[Project overview](README.md) · [Dockerfile](Dockerfile) · [Compose file](compose.yaml) · [Build exclusions](.dockerignore)

**Goal** — Build the image, test it without cloud access, then start Query Studio on your own computer. Run commands from the repository root in PowerShell. Docker Desktop should be using Linux containers.

**Verified in [GitHub Actions](https://github.com/DineshRocky07/bigquery-mcp-chatbot/actions/runs/51735486184)** - The Linux runner validated Compose, built the image, passed all 32 tests inside the container with networking disabled and checked the Streamlit health endpoint. No cloud credentials were mounted. Use the steps below to verify your own local mounts, Google login and data access.

## 1. Understand the three files

| File | Question it answers | Example from this project |
|---|---|---|
| `Dockerfile` | What goes into the image? | Python 3.12, dependencies, source and tests |
| `.dockerignore` | Which files can the build see? | Source and package lists are included. Local .env, keys and virtual environments are excluded. |
| `compose.yaml` | How should the container run? | One chatbot service, a local port and two read-only file mounts |

An **image** is a packaged application. A **container** is an instance created from that image. You can start several containers from the same image if their host ports are available.

### Read the Dockerfile from top to bottom

| Instruction | What it does here |
|---|---|
| `FROM python:3.12-slim` | Starts with Python installed on a small Linux base. |
| `ENV` | Configures Python logging, bundled LiteLLM prices and Streamlit telemetry. The image does not contain a Gemini key. |
| `WORKDIR /app` | Makes /app the working directory for later steps. |
| First two `COPY` instructions | Copy the three requirements files before application code. Code changes can reuse the dependency layer. |
| `RUN python -m pip install ...` | Installs packages during the build. The following pip check catches incompatible requirements. |
| `RUN useradd` and `USER chat` | Create a user and run the app without root privileges. |
| Remaining `COPY` instructions | Add both agent versions, shared MCP code and tests. |
| `EXPOSE 8501` | Documents the internal Streamlit port. Compose publishes the host port. |
| `HEALTHCHECK` | Checks the Streamlit health endpoint. A healthy response alone cannot verify BigQuery or Gemini. |
| `CMD` | Starts Streamlit when the container runs, unless another command is supplied. |

### Read the Compose file

- **build** uses the current directory. **image** names the resulting local image `bigquery-mcp-chatbot:local`.
- **init** helps forward shutdown signals and clean up child processes. The MCP server is a Python subprocess in this container.
- **ports** maps `127.0.0.1:8502` on your computer to `8501` in the container. The application listens on all interfaces inside the container. The host mapping limits access to loopback.
- **volumes** expose your local .env as `/app/.env` and the Google credentials file as `/run/secrets/google-adc.json`. Both are read-only. Missing source files cause startup to fail.
- **environment** sets `GOOGLE_APPLICATION_CREDENTIALS` to the path inside the container. Read-only mounts still allow application code to read credentials. Use only a trusted image.

## 2. Check the engine first

```powershell
docker --version
docker compose version
docker info
docker compose config --quiet
```

Look for a **Server** section in `docker info`. A successful config check normally prints nothing. It verifies the Compose configuration without building an image.

If the client works but the server times out, open Docker Desktop and check its engine status. Wait for the engine to start and rerun `docker info`. Before restarting Docker Desktop, check whether other projects have active containers. A restart can interrupt them.

## 3. Build and test without credentials

```powershell
docker compose build
docker image ls bigquery-mcp-chatbot
docker run --rm -e BQ_MODE=demo bigquery-mcp-chatbot:local python -m unittest discover -s tests -v
```

The last command starts a temporary container and replaces the default Streamlit command with the test runner. It uses no host credential mounts. Look for `OK` at the end. The container is removed after it exits. The image remains.

## 4. Start the live dashboard

Create the local settings file only if needed. Configure it using [.env.example](.env.example). For Gemini chat, set GOOGLE_API_KEY and MODEL_NAME. Sign in once on the host if you have not already done so.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
gcloud auth application-default login
Test-Path "$env:APPDATA\gcloud\application_default_credentials.json"
```

The last check should return `True` for the default Windows path. If the file lives elsewhere, set `$env:ADC_FILE` to its absolute path. Never paste the JSON or key into the Dockerfile, logs or a public issue.

```powershell
docker compose up -d
docker compose ps
docker compose logs --tail 30 chatbot
```

Open [Query Studio](http://127.0.0.1:8502). Connect Google Cloud and try **List tables** and **Show columns** first. **Count rows** submits a capped read. Use **Allow sharing with Gemini** only for approved data. Live reads and AI chat can consume quota.

| Symptom | First check |
|---|---|
| Port 8502 is occupied | Set `$env:CHAT_PORT="8503"`, rerun `docker compose up -d` and open port 8503. |
| A bind mount is missing | Verify .env and the ADC file on your computer. |
| Permission denied on credentials | Verify the container user can read the mounted files. Keep credentials private. |
| Page opens but Connect fails | Check the host login and dataset permissions. |
| Source edits are missing | Run `docker compose up -d --build` because source files are copied during the build. |

## 5. Stop and review

```powershell
docker compose down
docker compose ps
```

The project service and its Compose network should be gone. The local image and host files remain.

**Practice question:** Why can the same image run tests without credentials and still connect to BigQuery when launched with Compose?

<details>
<summary>Check your answer</summary>

The test command overrides CMD and uses simulated data. Compose starts the normal Streamlit command and attaches credentials at runtime. The same built image supports both workflows.

</details>

## How CI works

The [workflow](.github/workflows/ci.yml) checks pull requests and pushes to main. It runs the image without credentials, then starts a disposable dashboard and retries its health check while Streamlit initializes. The runner removes that container when the job ends. This is continuous integration. A passing workflow alone does not publish a running service.

## Local release checklist

1. Confirm the engine responds, build the image, and run the tests above.
2. Start Compose. Confirm a healthy service, open the dashboard and connect your synthetic dataset.
3. Verify the known row count and grouped totals. Check that sharing starts off. Only send synthetic, approved questions to Gemini.
4. Review SQL, usage and cache metadata. Keep keys, personal IDs and unrelated datasets out of screenshots.
5. Shut down the service after the demo or leave it running on loopback for local use.

A future private Cloud Run deployment should use a separate project with its own restricted service identity, authenticated access and managed secrets. Keep personal Google credentials and local file mounts off the remote host.
