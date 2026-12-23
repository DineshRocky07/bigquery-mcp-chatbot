$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    & .\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
} finally {
    Pop-Location
}
