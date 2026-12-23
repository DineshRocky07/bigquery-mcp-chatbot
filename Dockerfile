FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    LITELLM_LOCAL_MODEL_COST_MAP=True \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    HOME=/home/chat

WORKDIR /app
COPY requirements.txt requirements-ui.txt ./
COPY v2/requirements.txt ./v2/
RUN python -m pip install --no-cache-dir -r requirements-ui.txt && python -m pip check

RUN useradd --create-home --uid 10001 chat
COPY app.py ./
COPY shared/ ./shared/
COPY v1/ ./v1/
COPY v2/ ./v2/
COPY tests/ ./tests/
USER chat
EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=4 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3).close()"]
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
