# Local setup on Windows

Use PowerShell from the repository root. The tested interpreter is Python 3.12. The package also accepts 3.11. Install Git, Python with the Windows launcher, and Docker Desktop with Linux containers and Compose. Start Docker Desktop. Allow disk space for PyTorch, the Neo4j image and the model cache. The first setup needs internet access for dependencies and model files.

## 1. Clone and install

```powershell
git clone https://github.com/subrahmanyam-padala/truealarm-graphrag.git
Set-Location truealarm-graphrag
git switch feature/graphrag-v2
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force .venv\temp | Out-Null
$env:TEMP = (Resolve-Path .venv\temp).Path
$env:TMP = $env:TEMP
& $python -m pip install -r requirements.txt
& $python -m pip check
```

Use the virtual environment executable directly. In each new shell, set $python again or use the full relative path.

## 2. Configure private inputs

Create the local file once. This copies the template and replaces the password placeholder with a random value without printing it. Keep the same password for the lifetime of the Neo4j volume.

```powershell
if (!(Test-Path .env.v2)) {
    & $python -c "from pathlib import Path; import secrets; Path('.env.v2').open('x', encoding='utf-8').write(Path('.env.v2.example').read_text().replace('replace_with_local_password', secrets.token_hex(24)))"
}
```

Edit .env.v2 locally. For live answers, enter an authorized Google Gemini API key in `GEMINI_API_KEY` and keep `GEMINI_MODEL=gemini-3.5-flash-lite`. The key is optional for ingestion, rules, indexing, retrieval and offline tests. Both optional extraction and live answers send selected source excerpts to Gemini. Obtain permission for that use. Process environment variables override .env.v2. Restart services after changes.

| Settings | Required use and defaults |
| --- | --- |
| V2_NEO4J_PASSWORD, NEO4J_USERNAME, NEO4J_URI, NEO4J_DATABASE | Password required for Compose and graph access. Keep neo4j, bolt://127.0.0.1:7688 and neo4j for the other values. |
| APP_HOST, APP_PORT, BACKEND_BASE_URL, UI_REQUEST_TIMEOUT_SECONDS | Keep the API at 127.0.0.1:8001. The UI calls that URL with a 120 second timeout. Use Streamlit port 8502. |
| APP_NAME, APP_ENV, LOG_LEVEL | Optional service metadata and logging. Defaults are TrueAlarm GraphRAG, development and INFO. |
| PDF_PATH, DATA_DIR | Required local source for the full workflow. Defaults are data/raw/1-S4098-0019.pdf and data/v2. Paths resolve independently from the repository root. |
| EMBEDDING_MODEL, EMBEDDING_REVISION, EMBEDDING_DEVICE, EMBEDDING_BATCH_SIZE | Optional. Keep the pinned all-MiniLM-L6-v2 revision in the template, CPU and 16 for reproducibility. |
| RETRIEVAL_MODE, VECTOR_TOP_K, KEYWORD_TOP_K, GRAPH_MAX_HOPS, GRAPH_MAX_PATHS, FINAL_TOP_K, RRF_K, MAX_CONTEXT_TOKENS | Optional. Hybrid, 10, 10, 2, 30, 8, 60 and 4000 respectively. |
| QA_MAX_QUESTION_LENGTH, QA_MAX_CONTEXT_TOKENS, QA_MAX_OUTPUT_TOKENS, QA_TEMPERATURE | Optional. 1000 characters, 4000 context tokens, 1200 output tokens and 0.1. |
| QA_REQUEST_TIMEOUT_SECONDS, QA_MAX_RETRIES, QA_MAX_CONCURRENT_REQUESTS, QA_ENABLE_DIAGNOSTICS | Optional. 60 seconds, two retries, two concurrent requests and diagnostics enabled. |

The PDF, extracted text, graph reports, vectors, model cache, screenshots and raw evaluations stay outside Git. Obtain an authorized copy of revision 31 (June 2023). Replace the example source path with its actual location.

```powershell
Copy-Item -LiteralPath 'D:\1-S4098-0019.pdf' -Destination .\data\raw\1-S4098-0019.pdf
Get-FileHash .\data\raw\1-S4098-0019.pdf -Algorithm SHA256
```

The expected digest is `0899960d60a7b1b7f82ca0f6ca1937d3f8a539ba22455deb653b3c5c3d76f2b1`. A different file invalidates the reviewed benchmark.

## 3. Build once on a fresh checkout

The V2 profile uses VECTOR_BACKEND=neo4j and MODEL_CACHE_DIR=data/models. Keep the V2 ports and data path in the template. For existing V1 artifacts use the [migration sequence](NEO4J_VECTOR_INDEX.md) instead of the fresh build below.

```powershell
docker compose --env-file .env.v2 -f docker-compose.v2.yml config --quiet
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
& $python scripts\verify_setup.py --neo4j
& $python scripts\ingest_pdf.py
& $python scripts\build_graph.py --dry-run
& $python scripts\build_graph.py
& $python scripts\inspect_graph.py paths --sku 4098-9734
& $python scripts\build_index.py
& $python scripts\inspect_index.py
& $python scripts\retrieve.py --mode hybrid --query "Which supervised relay is supported by 4098-9791?"
```

The setup check validates installed versions and settings, probes Bolt and checks model discovery when credentials are present. A model timeout can occur before the database check. The graph dry run validates the plan before writes. The first index build downloads the pinned encoder into data/models. Expect 64 vectors with 384 dimensions. Keep CLI output private because it can contain source text.

The deterministic build reproduces the verified graph. The historical optional extraction run used Gemini Helium. To reproduce that step on a fresh build, use this block in place of the two graph build commands above if the account supports that model. The process override is scoped to this block. Model proposals may vary.

```powershell
$previousModel = $env:GEMINI_MODEL
try {
    $env:GEMINI_MODEL = 'gemini-helium'
    & $python scripts\build_graph.py --dry-run --gemini
    if ($LASTEXITCODE -eq 0) { & $python scripts\build_graph.py --gemini }
} finally {
    $env:GEMINI_MODEL = $previousModel
}
```

For an existing installation, start Neo4j and inspect the graph and index before rebuilding. Use the same local files for the API and UI.

## 4. Run the application

Keep the V2 database running from terminal 1. In terminal 2, from the project root, run the API and wait for startup.

```powershell
.\.venv\Scripts\python.exe -m app.main
```

In terminal 3, check readiness and start React. Install Node 22.20.0 and npm 10.9.3 for the verified setup.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8001/health
Set-Location frontend
npm ci
npm run dev
~~~

Open [React](http://127.0.0.1:5173). The [frontend guide](REACT_FRONTEND.md) covers the local proxy and tests. To use the legacy fallback, launch Streamlit from the root in a separate terminal.

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --server.port=8502 --browser.gatherUsageStats=false
```

Open [Streamlit](http://127.0.0.1:8502) and [Swagger](http://127.0.0.1:8001/docs). Check the individual readiness flags, including qa_ready for live questions. The [demo guide](DEMO_GUIDE.md) uses the existing graph and index.

## 5. Verify and evaluate

Use a separate shell. The fresh directory avoids stale Windows pytest permissions. If a sandbox denies access, run these commands in a normal local PowerShell with access to the project directory.

```powershell
$qaTemp = New-Item -ItemType Directory -Path (Join-Path (Resolve-Path .venv).Path ("qa-" + [guid]::NewGuid().ToString("N")))
$env:TEMP = $qaTemp.FullName
$env:TMP = $qaTemp.FullName
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short -m "not integration" --basetemp (Join-Path $qaTemp.FullName 'suite')
```

With V2 running, run the eight local integration tests in a fresh PowerShell. The MiniLM comparison test requires the original read-only V1 NumPy index. On a V2-only installation omit RUN_EMBEDDING_TESTS. Leave RUN_GEMINI_TESTS and RUN_QA_GEMINI_TESTS unset to skip the two optional paid checks.

```powershell
$env:RUN_V2_TESTS='1'
$env:RUN_PDF_TESTS='1'
$env:RUN_GRAPH_TESTS='1'
$env:RUN_NEO4J_TESTS='1'
$env:RUN_RETRIEVAL_TESTS='1'
$env:RUN_EMBEDDING_TESTS='1'
$qaTemp = New-Item -ItemType Directory -Path (Join-Path (Resolve-Path .venv).Path ("qa-" + [guid]::NewGuid().ToString("N")))
$env:TEMP = $qaTemp.FullName
$env:TMP = $qaTemp.FullName
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short -m "integration" --basetemp (Join-Path $qaTemp.FullName 'suite')
```

Run the final evaluation from the root. Use a fresh run name when changing the dataset or implementation. The report command reads saved responses.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m evaluation.qa_runner retrieve --run m11-after
& $python -m evaluation.qa_runner report --run m11-after
& $python -m evaluation.qa_runner retrieve --dataset v2 --run m11-fresh
& $python -m evaluation.qa_runner report --dataset v2 --run m11-fresh
```

Only with permission and sufficient Gemini quota, run the bounded ten-case sample. This reuses its checkpoint. A provider failure stops the sample.

```powershell
& $python -m evaluation.v2_live --run m11-after
& $python -m evaluation.qa_runner report --run m11-after
```

Use a separate shell in frontend for lint, strict TypeScript, Vitest, the build and browser checks. Install Chrome for Playwright. The last flag replays the local M11 checkpoint and requires the saved live sample.

```powershell
Set-Location frontend
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
$env:RUN_LIVE_V2 = '1'
$env:RUN_V2_REPLAY = '1'
npm run e2e
```

### Historical evaluation commands

 For the benchmark, keep the API running. Use a new run name for a new experiment. The historical retrieval script creates the local dashboard records. It writes to evaluation/results/v2. The original V1 records stay in their original locations. The Milestone 7 runner validates the reviewed set and measures all four modes.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m evaluation.qa_runner offline
& $python evaluation\evaluate_retrieval.py
& $python -m evaluation.qa_runner retrieve --run review
& $python -m evaluation.qa_runner report --run review
```

Only with permission and sufficient quota, run the following for the common live sample. This schedules 40 requests plus possible bounded retries. A provider stop leaves a checkpoint. Resolve the blocker before resuming with the same configuration. Repeating the report command uses local records.

```powershell
& $python -m evaluation.qa_runner live --run review
& $python -m evaluation.qa_runner report --run review
& $python -m evaluation.qa_runner live --dataset fresh --mode hybrid --run review-fresh
& $python -m evaluation.qa_runner report --dataset fresh --run review-fresh
```

To repeat the targeted regression sample with a separate checkpoint, run these commands only with sufficient quota.

```powershell
& $python -m evaluation.qa_runner retrieve --run review-regression --case QA-001 QA-009 QA-029 QA-038
& $python -m evaluation.qa_runner live --run review-regression --case QA-001 --mode vector keyword
& $python -m evaluation.qa_runner live --run review-regression --case QA-009 QA-029 QA-038 --mode graph hybrid
& $python -m evaluation.qa_runner live --run review-regression --case QA-029 --mode keyword
& $python -m evaluation.qa_runner report --run review-regression
```

The [evaluation report](EVALUATION_REPORT.md) preserves the original measurements. New runs use the current implementation, so results can differ from the earlier baseline.

For the V2 integration suite and paired comparison, follow the [migration guide](NEO4J_VECTOR_INDEX.md). The comparison requires the V1 NumPy generation.

## 6. Stop

Press Ctrl+C in the frontend and API terminals. From the root, run `docker compose --env-file .env.v2 -f docker-compose.v2.yml stop neo4j` to stop Neo4j while keeping the named volume.
