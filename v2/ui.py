"""Run with python -m streamlit run app.py from the project root."""
import asyncio
import os
from html import escape

import streamlit as st
from dotenv import dotenv_values
from pathlib import Path

from google.auth.exceptions import DefaultCredentialsError, RefreshError
from v2.dashboard import Source, ask
from v2.catalog import Catalog, shortcut

st.set_page_config(page_title="Query Studio · BigQuery", page_icon=":material/query_stats:",
                   layout="wide", initial_sidebar_state="expanded")
st.html("""<style>
.block-container {max-width:1100px;padding-top:3.5rem}
[data-testid="stSidebar"] h2 {letter-spacing:-.04em}
.hero {position:relative;overflow:hidden;background:radial-gradient(circle at 92% 100%,#126d78,transparent 51%),#10273e;
color:white;padding:1.65rem 1.9rem;border-radius:20px;margin:0 0 12px}
.hero:after {content:'';position:absolute;right:-28px;top:-40px;width:220px;height:220px;
border:1px solid #74ebce55;border-radius:50%;box-shadow:0 0 0 22px #8ef9da15,0 0 0 48px #8ef9da10,0 0 0 76px #8ef9da0c}
.hero small {letter-spacing:.17em;color:#8bf2d6;font-size:.72rem;font-weight:700}
.hero h1 {padding:.5rem 0;color:white;font-size:clamp(1.65rem,3vw,2.35rem);letter-spacing:-.04em}
.hero p {color:#d7ebf6;margin:0;max-width:82%}
[data-testid="stMetric"] {border:1px solid #8496aa40;border-radius:14px;padding:12px 16px}
[data-testid="stMetricValue"] {font-size:1.32rem;font-weight:650}
[data-testid="stChatMessage"] {border-radius:16px;padding:1rem}
.st-key-gemini_access {
  border: 1px solid #92b3c5; border-left: 5px solid #14766e; border-radius: 16px;
  background: linear-gradient(105deg,#f0faf8,#f5f9ff);
  padding: 1rem 1.2rem; margin-bottom: .4rem;
}
.st-key-gemini_access [data-testid="stWidgetLabel"] p,
.st-key-gemini_access label p {
  color:#102c43 !important;font-size:1.06rem !important;font-weight:700 !important;
  opacity:1 !important;line-height:1.4
}
.sharing-info {color:#203f54;font-size:1rem;line-height:1.55}
.sharing-info strong {color:#102c43}
.share-status {display:inline-flex;align-items:center;gap:.45rem;font-size:.82rem;
  border:1px solid #b2c6d7;border-radius:2rem;background:#e2edf7;
  color:#1d405e;font-weight:700;padding:.27rem .76rem}
.share-status.on {background:#cdf4e4;border-color:#76c5ad;color:#075241}
.share-status:before {content:"";width:.52rem;height:.52rem;border-radius:100%;background:currentColor}
.sharing-help {color:#304f65;font-size:.95rem;margin-top:.48rem;line-height:1.45}
.st-key-gemini_access label:focus-within {outline:3px solid #126d78;outline-offset:4px;border-radius:4px}
@media(max-width:650px){.st-key-gemini_access {padding:.9rem}.hero {padding:1.2rem}}
</style>""")
state = st.session_state
# A running Streamlit process may still have earlier dotenv values in os.environ.
local = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
restricted = str(local.get("BQ_PORTFOLIO_ONLY", os.getenv("BQ_PORTFOLIO_ONLY", "false"))).lower() == "true"
pinned = (local.get("GCP_PROJECT_ID"), local.get("BQ_DATASET_ID")) if restricted else None
if restricted and not all(pinned):
    st.error("Set GCP_PROJECT_ID and BQ_DATASET_ID for portfolio mode.")
    st.stop()



def clear_data():
    state.turns = []
    state.consent = False
    state.objects = {}
    state.loaded = False
    state.active = None
    state.pop("chosen_table", None)


def failure(error, step="Chat"):
    if isinstance(error, TimeoutError):
        st.error(f"{step} timed out. Check your connection and retry.")
    elif isinstance(error, (DefaultCredentialsError, RefreshError)):
        st.error("Sign in with Google Cloud on this computer, then reconnect.")
        st.code("gcloud auth application-default login")
    else:
        st.error(f"{step} failed ({type(error).__name__}). Check permissions, table type and scan limit.")


def dataset_label(name):
    if restricted:
        return local.get("BQ_DATASET_LABEL") or name
    if project == os.getenv("GCP_PROJECT_ID") and name == os.getenv("BQ_DATASET_ID"):
        return os.getenv("BQ_DATASET_LABEL") or name
    return name


def preferred(names, default):
    return names.index(default) if default in names else (0 if names else None)


if "live_catalog" not in state or state.get("pinned") != pinned:
    state.pinned = pinned
    state.live_catalog = None
    state.projects = []
    state.datasets = []
    state.loaded_project = None
    clear_data()

with st.sidebar:
    st.header("Query Studio", anchor=False)
    st.caption("BIGQUERY   /   LIVE   /   READ ONLY")
    if st.button("New chat", icon=":material/add:", width="stretch"):
        state.turns = []
    st.divider()
    st.subheader("Google Cloud", anchor=False)
    st.caption("Uses the Google credentials on this computer. For local use only.")
    if st.button("Connect Google Cloud" if not state.live_catalog else "Reconnect",
                 type="primary", width="stretch"):
        clear_data()
        state.live_catalog = None
        state.loaded_project = None
        state.projects = []
        state.datasets = []
        for key in ("selected_project", "selected_dataset"):
            state.pop(key, None)
        try:
            with st.spinner("Connecting to Google Cloud…"):
                state.live_catalog = Catalog()
                if not restricted:
                    state.projects = state.live_catalog.projects()
        except Exception as error:
            if state.live_catalog:
                st.warning("Project listing unavailable. Enter your project ID below.")
            else:
                failure(error, "Google sign-in")

    catalog = state.live_catalog
    project = dataset = None
    if catalog and restricted:
        project, dataset = pinned
        st.subheader(dataset_label(dataset), anchor=False)
    elif catalog:
        default = os.getenv("GCP_PROJECT_ID") or catalog.default
        projects = state.projects or ([default] if default else [])
        project = st.selectbox("Project", projects, index=preferred(projects, default),
                               key="selected_project", accept_new_options=True,
                               placeholder="Enter a project ID")
        if project != state.loaded_project:
            clear_data()
            state.datasets = []
            state.loaded_project = project
            state.pop("selected_dataset", None)
            if project:
                try:
                    with st.spinner("Finding datasets…"):
                        state.datasets = catalog.datasets(project)
                except Exception:
                    st.warning("Dataset listing unavailable. Enter the dataset ID below.")
        if project:
            default = os.getenv("BQ_DATASET_ID") if project == os.getenv("GCP_PROJECT_ID") else None
            datasets = state.datasets or ([default] if default else [])
            dataset = st.selectbox("Dataset", datasets, index=preferred(datasets, default),
                                   format_func=dataset_label, key="selected_dataset",
                                   accept_new_options=True, placeholder="Enter a dataset ID")

    cap = st.number_input("Scan cap per query (bytes)", min_value=1,
                          value=int(os.getenv("BQ_MAX_BYTES_BILLED") or 100000000))
    source = Source("live", project, dataset, cap) if project and dataset else None
    refresh = st.button("Refresh tables", width="stretch", disabled=not source)
    if source != state.active or refresh:
        clear_data()
        if source:
            try:
                with st.spinner("Loading table names…"):
                    catalog.schemas.clear()
                    state.objects = catalog.tables(source)
                    state.active = source
                    state.loaded = True
            except Exception as error:
                failure(error, "Table discovery")
    connected = state.loaded and source is not None
    if connected:
        st.success("Connected to BigQuery")
        if not restricted:
            st.caption(f"Dataset ID · {source.project}.{source.dataset}")

turns = state.turns
tables = state.objects
description = "Explore your data with read-only queries and a per-query scan cap."
label = dataset_label(source.dataset) if connected else "Live BigQuery"
st.html(f"""<div class="hero"><small>QUERY STUDIO &nbsp; · &nbsp; {escape(label)}</small>
<h1>BigQuery Assistant</h1><p>{description}</p></div>""")

with st.container(key="gemini_access"):
    control, details = st.columns([2, 3], vertical_alignment="center")
    with control:
        consent = st.toggle("Allow sharing with Gemini", key="consent", disabled=not connected)
        status = "Sharing on" if consent else "Sharing off"
        hint = ("Connect Google Cloud to enable AI chat." if not connected else
                "Turn off to pause AI chat." if consent else "Quick actions work without Gemini.")
        st.html(f'<span class="share-status {"on" if consent else "off"}">{status}</span>'
                f'<div class="sharing-help">{hint}</div>')
    with details:
        st.html("""<div class="sharing-info">
        <strong>What gets shared?</strong><br>
        AI chat sends questions, recent chat context, table and column details, and query plans to Gemini.
        Query results stay local.<br>
        <strong>Costs</strong> &nbsp; Model calls and live BigQuery reads may incur charges.
        </div>""")

cards = st.columns(4)
cards[0].metric("Tables found", len(tables) if connected else "—")
cards[1].metric("Questions", len(turns))
tokens = sum(t["tokens"] for t in turns) if turns and all("tokens" in t for t in turns) else None
cards[2].metric("Model tokens", f"{tokens:,}" if tokens is not None else "—")
cost = sum(t["cost"] for t in turns) if turns and all("cost" in t for t in turns) else None
cards[3].metric("Est. model cost", f"${cost:.6f}" if cost is not None else "—")

chat, explorer, guide = st.tabs(["Conversation", "Table explorer", "Setup & costs"])
with guide:
    st.subheader("Connect your Google Cloud account")
    st.write("Run this once on your own computer, then choose Connect Google Cloud. Select a project and dataset or enter their IDs.")
    st.code("gcloud auth application-default login", language="powershell")
    st.caption("Use an account with dataset read access and permission to run BigQuery jobs. For AI chat set GOOGLE_API_KEY and MODEL_NAME in .env and restart.")
    st.subheader("What can this app do?")
    st.write("Browse tables and columns locally. Count rows runs a capped SELECT on a native table. AI chat can also read previews and aggregates. This app cannot create, update or delete data.")
    st.write("The BigQuery sandbox blocks SQL INSERT, UPDATE and DELETE. A billing account is required for those statements. Actual charges depend on usage and pricing. Gemini usage is separate.")
    st.markdown("[BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox) · [Pricing](https://cloud.google.com/bigquery/pricing)")
with explorer:
    if tables:
        st.dataframe([{"Table": name, "Type": kind} for name, kind in tables.items()],
                     hide_index=True, width="stretch")
    else:
        st.info("This dataset has no visible tables." if connected else "Connect Google Cloud to load the catalog.")

with chat:
    ready = connected and consent and all(os.getenv(k) for k in ("GOOGLE_API_KEY", "MODEL_NAME"))
    if not connected:
        st.info("Select Connect Google Cloud in the sidebar. New here? Open Setup & costs for sign-in instructions.")
    elif consent and not ready:
        st.warning("Add GOOGLE_API_KEY and MODEL_NAME to .env and restart for AI chat.")

    if tables:
        st.subheader("What would you like to explore?", anchor=False)
        table = st.selectbox("Table or view", list(tables), key="chosen_table")
        st.caption("No Gemini calls. Count rows runs a live query within your scan cap.")
        for col, action in zip(st.columns(3), ("List tables", "Show columns", "Count rows")):
            disabled = action == "Count rows" and tables[table] != "TABLE"
            if col.button(action, disabled=disabled, width="stretch"):
                try:
                    with st.spinner(f"{action}…"):
                        turns.append(shortcut(action, source, catalog, tables, table))
                    st.rerun()
                except Exception as error:
                    failure(error, action)
    elif connected:
        st.info("No tables in this dataset. Choose another dataset in the sidebar.")

    for i, turn in enumerate(turns):
        with st.chat_message("user"):
            st.text(turn["question"])
        with st.chat_message("assistant"):
            st.text(turn["text"].replace(source.project + ".", "") if restricted else turn["text"])
            if "grid" in turn:
                st.dataframe(turn["grid"], hide_index=True, width="stretch")
            plan = turn.get("plan")
            if plan:
                with st.expander("SQL and scan estimate", expanded=False):
                    st.code(plan["sql"].replace(source.project + ".", "") if restricted else plan["sql"], language="sql")
                    st.caption(f"Estimate {plan['estimated_bytes']:,} bytes · Cap {plan['max_bytes_billed']:,} bytes")
            result = turn.get("result")
            if result:
                rows = result["rows"]
                req = plan["request"]
                if rows and req.get("group_by"):
                    import pandas as pd
                    frame = pd.DataFrame(rows)
                    frame.columns = [req["group_by"], "Aggregate"]
                    st.dataframe(frame, hide_index=True, width="stretch")
                    chart = pd.DataFrame({"Group": [str(r["category"]) for r in rows],
                                          "Result": [float(r["value"]) if r["value"] is not None else None for r in rows]})
                    st.bar_chart(chart, x="Group", y="Result", color="#12857C")
                elif rows and req["operation"] == "preview":
                    st.dataframe(rows, hide_index=True, width="stretch")
                st.caption(f"Processed {result.get('bytes_processed')} bytes · Billed {result.get('bytes_billed')} bytes · Cache hit {result.get('cache_hit')}")
            st.caption(f"{turn['elapsed']:.1f}s · {turn['calls']} model calls · {turn.get('tokens', 'N/A')} tokens")
    typed = st.chat_input("Ask about your data…", disabled=not ready)
    if typed and ready:
        try:
            with st.spinner("Checking your question with MCP…"):
                turns.append(asyncio.run(ask(source, turns, typed)))
            st.rerun()
        except Exception as error:
            failure(error)
