# V2 native vector index

The original backend loaded a NumPy matrix and computed exact cosine similarity over every row. V2 stores the vectors next to the evidence and uses Neo4j's native approximate nearest-neighbor search. This keeps vector IDs, provenance and graph facts in one database and avoids a second database service. The measured benefit is storage integration. On 64 records, the database search took longer.

## Isolation

| Resource | V1 | V2 |
| --- | --- | --- |
| Compose project | truealarm-graphrag | truealarm-v2 |
| Named volume | truealarm-graphrag_neo4j_data | truealarm-v2_v2_data |
| Browser / Bolt | 7474 / 7687 | 7475 / 7688 |
| API / Streamlit | 8000 / 8501 | 8001 / 8502 |
| Settings | .env | .env.v2 from .env.v2.example |
| Generated files | data/processed, data/graph, data/indexes | data/v2/processed, data/v2/graph, data/v2/indexes |
| Evaluation | evaluation/results and evaluation/retrieval_results.json | evaluation/results/v2 |

The original PDF and pinned encoder cache are shared inputs. The migration reads V1 artifacts without writing them. The V2 settings guard enforces local Bolt 7688, API 8001 and data/v2. Use a dedicated password. Keep the private key field empty for retrieval-only testing. The configured answer model is gemini-3.5-flash-lite.

## Prepare and migrate

Use Windows PowerShell at the project root on feature/graphrag-v2. Start Docker Desktop and check free disk space. Follow the [setup guide](SETUP_GUIDE.md) through step 2 to create the V2 profile. For a fresh install without V1 artifacts, run step 3 there. For an existing V1 installation, use the following commands. Ingestion can be skipped when the validated V2 ingestion records are present.

```powershell
git branch --show-current
$python = ".\.venv\Scripts\python.exe"
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
& $python scripts\verify_setup.py --neo4j
& $python scripts\ingest_pdf.py
& $python scripts\prepare_v2.py
& $python scripts\build_index.py --reuse-v1
& $python scripts\inspect_index.py
```

The preparation script validates the saved plan against the V2 evidence and reruns the rule checks before projecting it into V2. This retains four historical corroboration labels. The script checks the live facts and entities against the plan. No LLM calls are needed. The first local migration used a copy of the verified ingestion directory and the saved V1 plan.

The reuse flag validates the legacy manifest, source and artifact hashes, encoder identity, ordered IDs and input digests. It checks float32 shape, finite unit norms and uniqueness. An invalid legacy generation stops the import. To encode missing records from the verified source instead, run build_index.py without the reuse flag. Valid stored vectors are skipped. A single managed transaction updates batches of 16 by document, canonical ID, evidence ID and exact text. Readback checks all evidence properties and vector hashes. The ignored migration.json records the latest successful CLI run.

## Index and retrieval

Neo4j Community 5.26.35 uses the vector-2.0 provider. The index is evidence_embedding_vector_v1 on Evidence.embedding, with 384 dimensions and cosine similarity. The server reported default HNSW M=16, ef_construction=100 and quantization enabled. The migration checks the named index's schema and configuration, creates it if absent, waits up to 120 seconds and checks ONLINE and 100% population. Incompatible definitions stop the operation. Inspect the server using the [Neo4j 5 vector index reference](https://neo4j.com/docs/cypher-manual/5/indexes/search-indexes/vector-indexes/).

```cypher
SHOW VECTOR INDEXES YIELD name, state, populationPercent, options
WHERE name = 'evidence_embedding_vector_v1'
RETURN name, state, populationPercent, options
```

Each node keeps its original evidence ID, text, page, table, row, metadata and bounding boxes. Additional properties identify MiniLM, revision, dimension, input version, SHA-256 of the embedding input and SHA-256 of the float32 vector. The index covers the single document in this dedicated database.

The encoder produces a normalized query vector. The service passes index name, candidate count and vector to db.index.vector.queryNodes. It checks returned IDs, text, coordinates and model revision. It converts the native score to the existing cosine scale with 2 × score − 1. Weighted RRF uses ranks and stable IDs. BM25 remains local. Parameterized Cypher checks the graph and loads verified relationships for bounded traversal in memory.

For small requests, the search takes at least VECTOR_TOP_K candidates and applies the requested output limit. The first integration run found a missed self-match at one candidate. With the normal budget of ten, all 64 self-matches ranked first. Approximate retrieval can still miss neighbors. An unavailable index fails vector and hybrid retrieval without falling back to NumPy. Keyword and graph have their own prerequisites.

## Run and verify

Use separate terminals for the API and UI.

```powershell
.\.venv\Scripts\python.exe -m app.main
```

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --server.port=8502
```

Check vector_index_ready, embedded_evidence_count, graph_ready and retrieval_ready. QA readiness also requires a configured provider. The API verifies the complete inventory for vector and hybrid requests. That cost grows with the corpus. The comparison measures engine retrieval separately from HTTP and readiness checks.

```powershell
$qaTemp = New-Item -ItemType Directory -Path (Join-Path (Resolve-Path .venv).Path ("qa-" + [guid]::NewGuid().ToString("N")))
$env:TEMP = $qaTemp.FullName
$env:TMP = $qaTemp.FullName
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short -m "not integration" --basetemp (Join-Path $qaTemp.FullName 'suite')
```

Run the following in a separate PowerShell with the V2 API running. These integration checks use the private source and dedicated database.

```powershell
$env:RUN_PDF_TESTS = '1'
$env:RUN_V2_TESTS = '1'
$env:RUN_RETRIEVAL_TESTS = '1'
$env:RUN_GRAPH_TESTS = '1'
.\.venv\Scripts\python.exe -m pytest -q -m integration --tb=short tests\test_neo4j_vector.py tests\test_retrieval_pipeline.py tests\test_graph_builder.py
.\.venv\Scripts\python.exe -m evaluation.compare_vectors
.\.venv\Scripts\python.exe -m evaluation.qa_runner retrieve --run m9
.\.venv\Scripts\python.exe -m evaluation.qa_runner report --run m9
```

The paired comparison requires the V1 index. It writes comparison.json under evaluation/results/v2. The separate API evaluation uses the current backend. The [evaluation report](EVALUATION_REPORT.md) records the measured results. In the historical M9 run for the 40-question set, vector recall was 51.90% and hybrid recall was 92.38% for both backends. Native median vector latency was 65.08 ms versus 37.81 ms for exact search.

## Final live QA acceptance · 2 January 2027

The V2 API on port 8001 reported retrieval_ready=true and qa_ready=true with the existing gemini-3.5-flash-lite configuration. Five hybrid requests returned HTTP 200. The four technical answers passed validation on the first generation attempt. The price question abstained before generation. No provider failures, quota responses or validation failures occurred.

| Question | Verified result | Returned citations |
| --- | --- | --- |
| Supervised relay for 4098-9791 | 2098-9737 | Page 2 and page 4, Table 3, row 5 |
| Relays through compatible bases for 4098-9734 | Six paths. Supervised 2098-9737 through 4098-9791 and 4098-9860 through 4098-9780. Unsupervised 4098-9822 through 4098-9775, 4098-9789, 4098-9791 and 4098-9780. The IDNet restriction was retained. | Page 2 and page 4, Table 3, rows 3–8 and Table 4, row 5 |
| Separate power requirements | 4098-9791 with 2098-9737 requires separate 24 VDC. 4098-9780 with 4098-9860 draws power from communications and needs no separate supply. | Page 2 and page 5, Table 7, rows 1–3 and Table 8, row 1 |
| Protocol and control units for 4098-9734 | IDNet only on 4100ES, 4010ES and 4007ES | Page 4, Table 4, row 5 and its note |
| Price of 4098-9714 | Insufficient evidence. The datasheet contains no price. | None |

The PDF digest matched revision 31. All 10 claims were checked against the original pages. All 16 citation entries matched the stored and retrieved evidence, including 12 unique IDs. The six relay paths were checked edge by edge against verified graph facts. The private record is evaluation/results/v2/acceptance.json.

At M9, graph and hybrid missed QA-028 and the keyword comparison failed validation. The [M11 evaluation](EVALUATION_REPORT.md) records the corrected path and one successful live comparison in each mode. The V2 integration test verified all 64 self-matches, an idempotent second migration and the full graph projection. The stored vectors matched the V1 NumPy vectors exactly.

## Rollback and limits

Stop the API and UI with Ctrl+C. Set VECTOR_BACKEND=numpy in .env.v2, run scripts\build_index.py and scripts\inspect_index.py with the project Python, then restart the services. This builds the local comparison index under data/v2/indexes. The graph and native index remain available. To restore native retrieval, set VECTOR_BACKEND=neo4j, inspect the index and restart. To stop the V2 database while preserving storage, run `docker compose --env-file .env.v2 -f docker-compose.v2.yml stop neo4j`.

The corpus is small. For a larger collection, measure recall against exact search, memory, concurrent latency and index build time before changing HNSW settings. Consider a verified inventory marker to reduce full readback costs. The single Community instance provides local persistence. No clustering or high availability was tested.
