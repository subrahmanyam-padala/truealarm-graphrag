# Local API reference

FastAPI binds to the configured loopback host and port. Open `/docs` for the
generated request and response schemas. The API has no login or conversation
state and is intended for the local development environment.

The [V2 report](V2_FINAL_REPORT.md) describes the verified workflows. In keyword mode, relay power comparisons cite the matching source clauses and rows without graph paths. Invalid PDF IDs return HTTP 404. A changed source digest returns HTTP 409. Oversized questions and invalid modes return HTTP 422.

## GET /

No parameters. Returns ServiceInfo with name, version, docs and health links. This illustrative response uses the default service name.

```json
{"name":"TrueAlarm GraphRAG","version":"0.1.0","docs":"/docs","health":"/health"}
```

## POST /ask

Request

```json
{"question":"Which supervised relay is supported by 4098-9791?","mode":"hybrid"}
```

QuestionRequest requires a nonblank question of 1–1000 characters after trimming. Extra fields are rejected. The mode is optional and defaults to `RETRIEVAL_MODE`. Accepted values are
`hybrid`, `graph`, `keyword` and `vector`. Questions are limited by
`QA_MAX_QUESTION_LENGTH`. Successful grounded answers return status
`answered`, claims, deterministic citation coordinates, optional observed
graph paths, warnings and timings. If evidence is insufficient, return
status `insufficient_evidence` with a clear abstention. A disputed identifier
returns `ambiguous`. Provider or validation failures carry no claims.

AnswerResponse example with placeholder IDs and illustrative timings. The humidity value and source location were verified in the final smoke check.

```json
{
  "question":"What is the humidity range?",
  "status":"answered",
  "retrieval_mode":"hybrid",
  "answer":"The humidity range is 10% to 95% RH.",
  "claims":[{"text":"The Humidity range is 10% to 95% RH.","evidence_ids":["actual id"],"fact_ids":["actual fact id"],"qualifications":["General operating specifications"]}],
  "citations":[{"evidence_id":"actual id","document_id":"actual document","source_file":"1-S4098-0019.pdf","page_number":5,"table_number":6,"row_index":10}],
  "graph_paths":[],
  "warnings":[],
  "validation":"passed",
  "diagnostics":{"retrieval_time_ms":0,"generation_time_ms":0,"validation_time_ms":0,"total_time_ms":0,"model":"gemini-3.5-flash-lite","input_tokens":null,"output_tokens":null,"attempts":1,"regenerations":0,"prompt_version":"qa-1"},
  "error_code":null
}
```

Each claim carries evidence IDs, optional fact IDs and qualifications. Citation coordinates are one-based. Narrative citations use null for table and row. Diagnostics can be null when disabled. The validation field is passed, abstained or failed. A conflict response preserves competing statements and conditions. A generation_failed response carries error_code and empty claims, citations and paths.

## POST /retrieve

RetrievalRequest requires query with the same length and extra-field rules as question. Mode uses the same four choices. Optional top_k accepts 1–100 and defaults to FINAL_TOP_K (8).

```json
{"query":"Which supervised relay is supported by 4098-9791?","mode":"graph","top_k":8}
```

RetrievalResult includes query, mode, status, query_analysis, matched_entities, facts, evidence, graph_paths, conflicts, diagnostics and context. Evidence includes the source coordinates, text, status and ranking with channel ranks and scores. Status is evidence_found, insufficient_evidence or ambiguous. The route converts retrieval_failed to HTTP 503.

This illustrative graph_paths entry uses the verified relationship and placeholder IDs. Each predicate, fact ID and evidence ID group corresponds to one directed hop. The same structure appears in AnswerResponse.

```json
{"nodes":["4098-9791","2098-9737"],"predicates":["SUPPORTS_RELAY"],"fact_ids":["fact_id"],"evidence_ids":[["page_2_id","page_4_id"]],"interpretation":"observed_edges_only"}
```

## GET /graph

Optional `sku` filters verified facts incident to one normalized product.
`node_limit` and `edge_limit` each range from 1 to 100. The route uses
the already checked Neo4j snapshot and returns nodes and verified directed
facts. Defaults are 30 nodes and 40 edges. The SKU input accepts up to 32 characters. A valid unknown SKU returns empty arrays. Subgraph contains nodes with canonical_id, entity_type, category, original_values and review_required. Edges carry subject, predicate, object, qualifiers, fact_id, validation_status, evidence_ids, subject_scope, members and object_label.

`GET /graph?sku=4098-9791&node_limit=20&edge_limit=30` returns the incident neighborhood. An illustrative empty response is `{"nodes":[],"edges":[]}`.

## GET /health

Health takes no parameters. V2 adds vector_backend, vector_index_name, embedding_model, embedding_dimensions, embedded_evidence_count and retrieval_ready. Retrieval diagnostics include vector_backend. The example below predates these additions. HTTP 503 indicates disconnected Neo4j. HTTP 200 can coexist with qa_ready false. Inspect the flags for the configured mode. Returns application, Neo4j, source freshness, vector index and encoder
readiness, Gemini configuration and model discovery, observed generation
success, last safe provider error and overall configured-mode readiness.
The endpoint never sends a generation request. A provider 429 changes QA
readiness to false while retrieval remains independently available.

Example Health response observed before the first live question in the final session.

```json
{"status":"healthy","application":"available","neo4j":"connected","source_ready":true,"vector_index_ready":true,"embedding_ready":true,"graph_ready":true,"gemini_configured":true,"gemini_model":"gemini-3.5-flash-lite","gemini_model_confirmed":true,"gemini_generation_verified":false,"gemini_last_error":null,"qa_ready":true}
```

## Browser resources

GET /document returns DocumentView with filename, revision, page and table counts, warnings and evidence records. Every SourceRecord carries the citation fields, section, text and content type. A missing or stale ingestion snapshot returns 503.

GET /document/{document_id}/pdf accepts the exact logical ID from DocumentView. The server reads only PDF_PATH and verifies its SHA-256 before returning application/pdf with private no-store caching. Unknown IDs or missing files return 404. A mismatched file returns 409. The browser never supplies a filesystem path.

GET /overview returns graph totals from the checked build report and historical per-mode recall, precision and median timings from evaluation/results/v2/comparison.json. Missing graph totals are null. Missing or invalid benchmark results yield an empty list. The browser checks /health separately.

## Errors

| HTTP | Meaning |
|---|---|
| 422 | Invalid body, unsupported mode, question length or SKU |
| 502 | Provider rejection or generated claim validation failure |
| 503 | Unavailable source, index, graph, model, quota or worker capacity |
| 500 | Unexpected server failure |
| 200 | Grounded response, abstention, ambiguity or conflict record |

Request and service exceptions use a fixed `detail` code. Generation failures use AnswerResponse and degraded health uses Health. Stack traces, API responses and
credentials are not returned.

## Test locally

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m app.main
# Run the remaining commands in a second terminal.
Invoke-RestMethod http://127.0.0.1:8001/
Invoke-RestMethod http://127.0.0.1:8001/health
Invoke-RestMethod "http://127.0.0.1:8001/graph?sku=4098-9791"
$search = @{ query = "Which supervised relay is supported by 4098-9791?"; mode = "graph" } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8001/retrieve -Method Post -ContentType "application/json" -Body $search
Invoke-WebRequest http://127.0.0.1:8001/docs -UseBasicParsing
$body = @{ question = "What is the humidity range?"; mode = "hybrid" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8001/ask" -Method Post -ContentType "application/json" -Body $body
```

The answer example requires available Gemini quota. Retrieval-only requests
remain useful when generation is rate limited.
