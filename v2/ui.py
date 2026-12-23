"""Run with python -m streamlit run app.py from the project root."""
import asyncio
import os
from html import escape

import streamlit as st

from v2.dashboard import Source, ask, discover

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
</style>""")
state = st.session_state
if "turns" not in state:
    state.source = Source("demo", os.getenv("GCP_PROJECT_ID", ""),
                          os.getenv("BQ_DATASET_ID", ""), int(os.getenv("BQ_MAX_BYTES_BILLED") or 100000000))
    state.catalog = None
    state.turns = []
    state.consent = False


def failure(error, step="Chat"):
    if isinstance(error, TimeoutError):
        st.error("Planning timed out. Check your connection and try a shorter question.")
    else:
        st.error(f"{step} failed ({type(error).__name__}). Check the active project, dataset and local credentials.")


with st.sidebar:
    st.header("Query Studio", anchor=False)
    st.caption("BIGQUERY   /   MCP")
    if st.button("New chat", icon=":material/add:", width="stretch"):
        state.turns = []
        st.rerun()
    st.divider()
    with st.form("settings"):
        st.subheader("Connection", anchor=False)
        mode = st.selectbox("Source", ["demo", "live"], format_func=str.title)
        project = st.text_input("GCP project ID", state.source.project)
        dataset = st.text_input("Dataset ID", state.source.dataset)
        cap = st.number_input("Scan cap per query (bytes)", min_value=1, value=state.source.cap)
        st.caption("Live uses your local Google login. Switching sources clears the chat.")
        apply = st.form_submit_button("Connect", type="primary", width="stretch")
    if apply:
        target = Source(mode, project.strip(), dataset.strip(), cap)
        try:
            if mode == "live" and not (target.project and target.dataset):
                raise ValueError("Missing configuration")
            with st.spinner("Checking MCP…"):
                catalog = asyncio.run(discover(target))
            if target != state.source:
                state.turns = []
                state.consent = False
            state.source, state.catalog = target, catalog
        except Exception as error:
            state.catalog = None
            failure(error, "MCP connection")

    source = state.source
    connected = state.catalog is not None
    if connected:
        st.success("MCP connected · " + source.mode.title())
    else:
        st.caption("Click Connect to discover tables.")
    st.caption("Chat sends questions and schema metadata to Gemini. Model calls and live reads may incur charges.")
    consent = st.checkbox("Allow sharing with Gemini", key="consent")

turns = state.turns
tables = state.catalog["tables"] if connected else []
description = "Validated reads run automatically within your scan cap."
label = "Demo schemas" if source.mode == "demo" else source.project + "." + source.dataset
st.html(f"""<div class="hero"><small>QUERY STUDIO &nbsp; · &nbsp; {escape(label)}</small>
<h1>BigQuery Assistant</h1><p>{description}</p></div>""")

cards = st.columns(4)
cards[0].metric("Tables found", len(tables) if connected else "—")
cards[1].metric("Questions", len(turns))
tokens = sum(t["tokens"] for t in turns) if turns and all("tokens" in t for t in turns) else None
cards[2].metric("Model tokens", f"{tokens:,}" if tokens is not None else "—")
cost = sum(t["cost"] for t in turns) if turns and all("cost" in t for t in turns) else None
cards[3].metric("Est. model cost", f"${cost:.6f}" if cost is not None else "—")

chat, explorer, guide = st.tabs(["Conversation", "Table explorer", "Run locally"])
with explorer:
    if tables:
        table = st.selectbox("Choose a table", tables)
        if state.catalog.get("truncated"):
            st.caption("Showing the first 100 tables.")
        if st.button("Inspect columns"):
            try:
                with st.spinner("Reading schema…"):
                    info = asyncio.run(discover(source, table))
                st.dataframe([{"Column": k, "Type": v} for k, v in info["columns"].items()],
                             hide_index=True, width="stretch")
            except Exception as error:
                failure(error, "Column lookup")
    else:
        st.info("No tables found." if connected else "Connect a source in the sidebar.")
with guide:
    st.subheader("Run locally")
    st.code("python -m streamlit run app.py --server.address localhost", language="powershell")
    st.caption("Set GOOGLE_API_KEY and MODEL_NAME in .env for chat. Run gcloud auth application-default login for live mode.")

with chat:
    ready = connected and consent and all(os.getenv(k) for k in ("GOOGLE_API_KEY", "MODEL_NAME"))
    if not connected:
        st.info("Start with Connect in the sidebar. Demo mode explores sample schemas without reading rows.")
    elif not consent:
        st.info("Browse tables locally or allow Gemini in the sidebar to start chatting.")
    elif not ready:
        st.warning("Add GOOGLE_API_KEY and MODEL_NAME to .env and restart.")
    if tables:
        st.caption("Available tables")
        st.text("  ·  ".join(tables[:6]) + ("  …" if len(tables) > 6 else ""))
    prompt = None
    if not turns:
        st.subheader("What would you like to explore?", anchor=False)
        name = tables[0] if tables else "a table"
        examples = ["What tables are available?", f"Show columns in {name}", f"Count rows in {name}"]
        for col, example in zip(st.columns(3), examples):
            if col.button(example, disabled=not ready, width="stretch"):
                prompt = example

    for i, turn in enumerate(turns):
        with st.chat_message("user"):
            st.text(turn["question"])
        with st.chat_message("assistant"):
            st.text(turn["text"])
            plan = turn.get("plan")
            if plan:
                with st.expander("SQL and scan estimate", expanded=bool(plan.get("demo"))):
                    st.code(plan["sql"], language="sql")
                    if not plan.get("demo"):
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
    if (typed or prompt) and ready:
        try:
            with st.spinner("Checking your question with MCP…"):
                turns.append(asyncio.run(ask(source, turns, typed or prompt)))
            st.rerun()
        except Exception as error:
            failure(error)
