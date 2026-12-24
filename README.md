# TrueAlarm GraphRAG

TrueAlarm GraphRAG answers questions about the six-page TrueAlarm technical
datasheet `1-S4098-0019.pdf`. Open a citation to compare the extracted evidence
with the original PDF page. Explore verified relationships or compare retrieval
methods in the [Streamlit interface](docs/FRONTEND_GUIDE.md).

**Milestone 4** retrieves cited evidence and verified graph paths with a local
MiniLM encoder, exact NumPy search, BM25 and Neo4j. The [retrieval guide](docs/RETRIEVAL_ENGINE.md)
covers the four modes, evaluation results and limitations. Retrieval runs in
Python and the CLI. The [answer service](docs/ANSWER_GENERATION.md) validates
Gemini's selections against the retrieved evidence.

**Milestone 3** builds a local evidence-backed Neo4j graph from completed
ingestion artifacts. Deterministic rules cover the selection charts and
technical statements. An optional Gemini pass proposes and corroborates
narrative claims. See the [schema and Cypher examples](docs/KNOWLEDGE_GRAPH_SCHEMA.md)
and the [verification record](docs/BUILD_STATE.md).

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
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Required only with `--gemini`. Store the key in the ignored .env and select an available API model ID or its unique display name. |
| `EMBEDDING_MODEL`, `EMBEDDING_REVISION`, `EMBEDDING_DEVICE`, `EMBEDDING_BATCH_SIZE` | Local pinned Sentence Transformer, CPU and batches of 16 by default. |
| `RETRIEVAL_MODE`, `VECTOR_TOP_K`, `KEYWORD_TOP_K`, `GRAPH_MAX_HOPS`, `GRAPH_MAX_PATHS`, `FINAL_TOP_K`, `RRF_K`, `MAX_CONTEXT_TOKENS` | [Retrieval settings](docs/RETRIEVAL_ENGINE.md) |
| `DATA_DIR`, `PDF_PATH` | Independent paths resolved from the project root unless absolute |

Keep the original document private. The local copy belongs in
`data/raw/1-S4098-0019.pdf`. It and generated data are ignored by Git.

### 3. Verify the installation and run offline tests

```powershell
.\.venv\Scripts\python.exe scripts\verify_setup.py
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
docker compose config --quiet
```

The default pytest run skips the opt-in integration tests. The setup check
only tests database connectivity when passed `--neo4j`.

### Ingest a PDF locally

Existing environments need the updated requirements. Run the
installation commands above using the existing interpreter. The default command
reads `PDF_PATH` and publishes to `DATA_DIR/processed/<document_id>/`.

```powershell
.\.venv\Scripts\python.exe scripts\ingest_pdf.py

# Equivalent explicit paths and chunking defaults
.\.venv\Scripts\python.exe scripts\ingest_pdf.py --pdf .\data\raw\1-S4098-0019.pdf --output-dir .\data\processed --target-tokens 450 --overlap-tokens 40
```

The CLI prints the destination, counts, warnings and elapsed seconds. A failure
returns exit code 1. Use a private output directory. Git ignores the default data paths and
generated document folders in this repository. Run one writer per document
at a time and keep unrelated files outside its generated directory.

| UTF-8 artifact | Contents |
| --- | --- |
| `manifest.json` | Completion status, counts, warnings and SHA-256 hashes of the other six files |
| `metadata.json` | Source identity, PDF properties, page count and printed revision |
| `pages.json` | Raw and cleaned page text, classified text blocks and image bounds |
| `tables.json` | Numbered tables, page fragments, cell geometry, row values and scoped notes |
| `chunks.json` | Stable, page-local narrative and table-row evidence with citation coordinates |
| `full_text.txt` | Raw page text separated by form feeds |
| `extraction_report.json` | Per-page and per-table statistics and extraction warnings |

Review flagged image regions and ambiguous readings against the original.
See the [ingestion design](docs/ARCHITECTURE.md) for reading order, table
continuations, note matching and chunk-size conventions. The private PDF
test validates the supplied revision, all nine tables, six requested facts
and repeatability. It writes only to pytest's temporary directory.

```powershell
$env:RUN_PDF_TESTS = "1"
try { .\.venv\Scripts\python.exe -m pytest -q -m integration tests\test_ingestion_pipeline.py }
finally { Remove-Item Env:RUN_PDF_TESTS }
```

### 4. Start Neo4j Community

Use Docker Desktop with Linux containers and adequate free space on the drive
that holds its disk image. The [build tracker](docs/BUILD_STATE.md)
records the earlier storage issue and successful container check.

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

### 5. Build and inspect the graph

The existing environment needs the current pinned packages. The default
builder selects the only completed document under `DATA_DIR/processed`.
With multiple documents, pass `--document` and a document ID or its folder.
The rules-only dry run needs neither Neo4j nor Gemini.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\build_graph.py --dry-run
.\.venv\Scripts\python.exe scripts\build_graph.py
```

For hybrid extraction, configure the Gemini settings locally and use the
following commands. Only use this option for material you may send to Google.
It sends selected technical narrative excerpts with local batch indices.
The account model list is checked even when all extracted results are cached.
A hybrid dry run may make billable model requests. It does not connect to Neo4j.

```powershell
.\.venv\Scripts\python.exe scripts\build_graph.py --dry-run --gemini
.\.venv\Scripts\python.exe scripts\build_graph.py --gemini
.\.venv\Scripts\python.exe scripts\inspect_graph.py nodes
.\.venv\Scripts\python.exe scripts\inspect_graph.py relationships
.\.venv\Scripts\python.exe scripts\inspect_graph.py products --category SensorBase
.\.venv\Scripts\python.exe scripts\inspect_graph.py products --sku 4098-9734
.\.venv\Scripts\python.exe scripts\inspect_graph.py bases --sku 4098-9734
.\.venv\Scripts\python.exe scripts\inspect_graph.py relays
.\.venv\Scripts\python.exe scripts\inspect_graph.py incompatibilities
.\.venv\Scripts\python.exe scripts\inspect_graph.py specs --sku 4098-9780
.\.venv\Scripts\python.exe scripts\inspect_graph.py evidence --sku 4098-9734 --limit 3
.\.venv\Scripts\python.exe scripts\inspect_graph.py paths --sku 4098-9734
```

The build command validates the complete projection before opening the driver.
Reports distinguish projected counts in a dry run from committed counts.
Review `data/graph/<document_id>/build_report.json` for unresolved identifiers,
model-only proposals, rejections, timings and per-evidence status. Dry runs
write `dry_run.json`. The latest validated projection input is `plan.json`.
Successful proposals are cached in `data/graph/cache/`. Repeat the same command
after a transient failure. The private graph directory and content-derived
output must remain outside version control. Keep the default data root or
arrange equivalent exclusions for any custom location.

The opt-in suite below exercises real services. It requires the ingested
PDF and a graph already built from it. Gemini receives a synthetic example.
The graph integration test reads the database without deleting records.

```powershell
$env:RUN_PDF_TESTS = "1"
$env:RUN_NEO4J_TESTS = "1"
$env:RUN_GRAPH_TESTS = "1"
$env:RUN_GEMINI_TESTS = "1"
try { .\.venv\Scripts\python.exe -m pytest -q -m integration }
finally {
    Remove-Item Env:RUN_PDF_TESTS, Env:RUN_NEO4J_TESTS, Env:RUN_GRAPH_TESTS, Env:RUN_GEMINI_TESTS
}
```

### 6. Index and retrieve evidence

Use the existing ingestion artifacts and completed graph. The first index
build downloads public model files to `data/models/`. Queries and source
content stay local. Subsequent runs reuse the cache. Run on CPU with the
default settings. No Gemini credentials are needed for retrieval.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python scripts\build_index.py
& $python scripts\inspect_index.py
& $python scripts\retrieve.py --mode hybrid --query "Which supervised relay is supported by 4098-9791?"
& $python scripts\retrieve.py --mode graph --query "Which supervised relays are connected through compatible bases for 4098-9734?" --context
& $python scripts\retrieve.py --mode keyword --query "What is the general humidity range?"
& $python scripts\retrieve.py --mode vector --query "How frequently do sensors transmit data?"
& $python evaluation\evaluate_retrieval.py
```

Use `--document` with an ingestion directory or ID to disambiguate sources.
Use `--rebuild` for full vector regeneration and `--top-k` to override the
evidence count for one retrieval. The CLI emits JSON with whole excerpts.
Keep console exports private. The [retrieval guide](docs/RETRIEVAL_ENGINE.md)
includes test flags, data locations and metric definitions.

### 7. Start FastAPI with grounded question answering

The backend opens the verified source, local vector index, checked graph
snapshot and configured Gemini model during startup. No model-generation call
is made by health checks. See the [API reference](docs/API_REFERENCE.md) and
[answer-generation guide](docs/ANSWER_GENERATION.md).

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m app.main

# In a second terminal
$body = @{ question = "Which supervised relay is supported by 4098-9791?"; mode = "hybrid" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/ask" -Method Post -ContentType "application/json" -Body $body
$body = @{ query = "What is the humidity range?"; mode = "keyword" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/retrieve" -Method Post -ContentType "application/json" -Body $body
Invoke-RestMethod "http://127.0.0.1:8000/graph?sku=4098-9791&node_limit=20&edge_limit=30"
```

Swagger is at [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).
A configured but rate-limited model makes answer readiness false. See
[health and error details](docs/API_REFERENCE.md).

| URL | Meaning |
| --- | --- |
| [GET /](http://127.0.0.1:8000/) | API availability and metadata, independent of Neo4j |
| [GET /health](http://127.0.0.1:8000/health) | HTTP 200 when connected. HTTP 503 with application available and Neo4j unavailable during a database outage. |
| [Swagger UI](http://127.0.0.1:8000/docs) | Interactive API documentation |

### 8. Start Streamlit in a second PowerShell terminal

```powershell
Set-Location D:\truealarm-graphrag
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

Open [TrueAlarm GraphRAG](http://127.0.0.1:8501). Choose a suggested question or
type your own. Use **Refresh status** after changing backend availability.
The [frontend guide](docs/FRONTEND_GUIDE.md) explains navigation, local data
and browser verification. Press Ctrl+C in each terminal to stop the services.

## Layout and architecture

```text
app/
  config.py, main.py, schemas.py   Settings, HTTP service and response types
  graph/                           Schema, driver, verification and Neo4j persistence
  extraction/                      Rule extraction and Gemini corroboration
  ingestion/                       Local PDF parsing, evidence and persistence
  retrieval/                       Local search, graph paths, citation context
  qa/                              Grounded answer generation and validation
ui/                                Streamlit views, API client and PDF previews
data/raw/, processed/, indexes/    Private local files under data/
docs/                              Architecture and milestone tracker
evaluation/                        Reviewed questions and mode comparison
scripts/verify_setup.py            Installation checks
scripts/ingest_pdf.py              Local ingestion CLI
scripts/build_graph.py             Validation and graph construction
scripts/inspect_graph.py           Read-only graph views
scripts/build_index.py             Create or update private embeddings
scripts/inspect_index.py           Verify persistence and compatibility
scripts/retrieve.py                CLI retrieval and citations
tests/                             Offline and opt-in live tests
docker-compose.yml                 Neo4j Community service
requirements.txt, pyproject.toml   Dependencies, Python and pytest settings
.env.example, .gitignore           Configuration template and exclusions
```

The current stack uses Python, Pydantic Settings, FastAPI, Uvicorn, Streamlit,
HTTPX, PyMuPDF, pdfplumber, the Google Gen AI SDK, the Neo4j Python driver, Cypher, Docker Compose
and pytest. Planned components appear in the [architecture](docs/ARCHITECTURE.md). Their dependencies
are deferred until needed.

## Milestones

1. Environment, configuration, service health and database connectivity.
2. Page-aware extraction, table reconstruction, validation and evidence chunking.
3. Model entities, conditional facts and source provenance in Neo4j.
4. Retrieve evidence with Sentence Transformers, BM25 and directed graph paths.
5. Generate grounded answers from verified GraphRAG context and local citations.
6. Explore answers, citations, graphs, retrieval and system status in Streamlit.
7. Evaluate answer correctness, citations and abstention on broader reviewed datasets.
