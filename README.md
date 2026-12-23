# TrueAlarm GraphRAG

TrueAlarm GraphRAG will answer questions about the six-page TrueAlarm technical
datasheet `1-S4098-0019.pdf` and cite the pages supporting each answer. Product
identifiers, specifications and compatibility information can span prose and
tables. The planned system will preserve these relationships and their sources
so readers can check an answer against the document.

**Milestone 1** provides a FastAPI service, a Streamlit status page and a Neo4j
connection. It runs without a Gemini key, a model download or a PDF. See the
[build tracker](docs/BUILD_STATE.md) for verification results and open issues.

## Windows PowerShell setup

Run commands from the repository root. On this workstation the project already
has a local `.venv` and `.env`. For an existing setup, skip creation and start
with the verification commands below.

### 1. Create the environment on a fresh checkout

Use Python 3.12 or 3.11. The launcher and Anaconda may list different versions.

```powershell
Set-Location D:\truealarm-graphrag
py -0p
py -3.12 -m venv .venv
```

If the launcher lacks 3.12, the following command uses the Python 3.12
installation detected on this workstation.

```powershell
& "$env:USERPROFILE\anaconda3\python.exe" -m venv .venv
```

Use the virtual environment directly to avoid changing execution policy.
VS Code defaults to `.venv`. If a different interpreter was previously selected,
use **Python: Select Interpreter** and choose `.venv\Scripts\python.exe`.

```powershell
$python = ".\.venv\Scripts\python.exe"
# Keep installer storage on the project drive for this shell.
New-Item -ItemType Directory -Force .venv\temp | Out-Null
$env:TEMP = (Resolve-Path .venv\temp).Path
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = "$PWD\.venv\pip-cache"
& $python -m pip install --dry-run --only-binary=:all: -r requirements.txt
& $python -m pip install --only-binary=:all: -r requirements.txt
& $python -m pip check
```

### 2. Configure local settings

For a fresh setup, generate a random local database password in an ignored
file. This command uses exclusive creation to preserve existing credentials.

```powershell
if (!(Test-Path .env)) {
    .\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; Path('.env').open('x', encoding='utf-8').write(Path('.env.example').read_text().replace('replace_with_local_password', secrets.token_hex(24)))"
}
```

Process environment variables override the root `.env`, followed by defaults
in `app/config.py`. Restart the applications after editing settings.

| Variables | Purpose |
| --- | --- |
| `APP_NAME`, `APP_ENV`, `LOG_LEVEL` | Service title, environment label and uppercase logging level |
| `APP_HOST`, `APP_PORT` | Local API bind address and port, also used by the UI |
| `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` | Bolt connection, authentication and target database. Keep the default username and database for local Compose. |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `EMBEDDING_MODEL` | Reserved for future milestones. Leave Gemini values empty. |
| `DATA_DIR`, `PDF_PATH` | Independent paths resolved from the project root unless absolute |

Keep the original document private. The local copy belongs in
`data/raw/1-S4098-0019.pdf`. It and generated data are ignored by Git.

### 3. Verify the installation and run offline tests

```powershell
.\.venv\Scripts\python.exe scripts\verify_setup.py
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
docker compose config --quiet
```

The default pytest run skips the integration test unless explicitly enabled.
The setup check only tests database connectivity when passed `--neo4j`.

### 4. Start Neo4j Community

Use Docker Desktop with Linux containers and adequate free space on the drive
that holds its disk image. See [the local storage issue](docs/BUILD_STATE.md)
before pulling the image on this machine.

```powershell
docker desktop start
docker compose up -d --wait --wait-timeout 180 neo4j
docker compose ps
.\.venv\Scripts\python.exe scripts\verify_setup.py --neo4j
$env:RUN_NEO4J_TESTS = "1"
try { .\.venv\Scripts\python.exe -m pytest -q -m integration }
finally { Remove-Item Env:RUN_NEO4J_TESTS }
```

Open [Neo4j Browser](http://127.0.0.1:7474) and use the local credentials.
The Bolt port is 7687. Both ports bind to loopback. Authentication initializes
on first startup. Changing `.env` alone cannot rotate credentials in an existing
volume. Keep it in sync with the database password. Avoid sharing expanded
Compose configuration or container inspection output, which can include secrets.
Use `docker compose down` to stop the service and preserve the named data volume.

### 5. Start FastAPI

```powershell
.\.venv\Scripts\python.exe -m app.main
```

| URL | Meaning |
| --- | --- |
| [GET /](http://127.0.0.1:8000/) | API availability and metadata, independent of Neo4j |
| [GET /health](http://127.0.0.1:8000/health) | HTTP 200 when connected. HTTP 503 with application available and Neo4j unavailable during a database outage. |
| [Swagger UI](http://127.0.0.1:8000/docs) | Interactive API documentation |

### 6. Start Streamlit in a second PowerShell terminal

```powershell
Set-Location D:\truealarm-graphrag
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

Visit [the status page](http://127.0.0.1:8501) and click **Refresh status** after
starting or stopping the database. Press Ctrl+C in each terminal to stop the
Python services.

## Layout and architecture

```text
app/
  config.py, main.py, schemas.py   Settings, HTTP service and response types
  graph/connection.py              Neo4j driver lifecycle and connectivity
  ingestion/, retrieval/, qa/      Reserved modules
ui/streamlit_app.py                Backend and database status
data/raw/, processed/, indexes/    Private local files under data/
docs/                              Architecture and milestone tracker
evaluation/                        Reserved for quality evaluation
scripts/verify_setup.py            Installation checks
tests/                             Offline and opt-in live tests
docker-compose.yml                 Neo4j Community service
requirements.txt, pyproject.toml   Dependencies, Python and pytest settings
.env.example, .gitignore           Configuration template and exclusions
```

The current stack uses Python, Pydantic Settings, FastAPI, Uvicorn, Streamlit,
HTTPX, the Neo4j Python driver, Cypher, Docker Compose and pytest. Planned
components appear in the [architecture](docs/ARCHITECTURE.md). Their dependencies
are deferred until needed.

## Proposed milestones

1. Environment, configuration, service health and database connectivity.
2. With approval, extract page-aware text and tables using PyMuPDF and pdfplumber.
3. Model entities, relationships and source provenance in Neo4j.
4. Combine Sentence Transformers vector search with Cypher retrieval.
5. Generate cited answers using Gemini through the Google Gen AI SDK.
6. Evaluate answer grounding, retrieval quality and failure cases.
