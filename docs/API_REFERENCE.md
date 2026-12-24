# Local API reference

FastAPI binds to the configured loopback host and port. Open `/docs` for the
generated request and response schemas. The API has no login or conversation
state and is intended for the local development environment.

## POST /ask

Request

```json
{"question":"Which supervised relay is supported by 4098-9791?","mode":"hybrid"}
```

The mode is optional and defaults to `RETRIEVAL_MODE`. Accepted values are
`hybrid`, `graph`, `keyword` and `vector`. Questions are limited by
`QA_MAX_QUESTION_LENGTH`. Successful grounded answers return status
`answered`, claims, deterministic citation coordinates, optional observed
graph paths, warnings and timings. If evidence is insufficient, return
status `insufficient_evidence` with a clear abstention. A disputed identifier
returns `ambiguous`. Provider or validation failures carry no claims.

Example response shape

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
  "diagnostics":{"retrieval_time_ms":0,"generation_time_ms":0,"validation_time_ms":0,"total_time_ms":0,"model":"gemini-helium","input_tokens":null,"output_tokens":null,"attempts":1,"regenerations":0,"prompt_version":"qa-1"},
  "error_code":null
}
```

Values above illustrate field types and are not captured live results.

## POST /retrieve

Accepts the M4 `RetrievalRequest`, with `query` and optional `mode` and
`top_k`. Returns the validated retrieval record without generating text.

## GET /graph

Optional `sku` filters verified facts incident to one normalized product.
`node_limit` and `edge_limit` each range from 1 to 100. The route uses
the already checked Neo4j snapshot and returns nodes and verified directed
facts. No Cypher parameter is accepted.

## GET /health

Returns application, Neo4j, source freshness, vector index and encoder
readiness, Gemini configuration and model discovery, observed generation
success, last safe provider error and overall configured-mode readiness.
The endpoint never sends a generation request. A provider 429 changes QA
readiness to false while retrieval remains independently available.

## Errors

| HTTP | Meaning |
|---|---|
| 422 | Invalid body, unsupported mode, question length or SKU |
| 502 | Provider rejection or generated claim validation failure |
| 503 | Unavailable source, index, graph, model, quota or worker capacity |
| 200 | Grounded response, abstention or ambiguity record |

Error bodies contain a fixed `detail` code. Stack traces, API responses and
credentials are not returned.

## Test locally

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m app.main
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-WebRequest http://127.0.0.1:8000/docs -UseBasicParsing
$body = @{ question = "What is the humidity range?"; mode = "hybrid" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/ask" -Method Post -ContentType "application/json" -Body $body
```

The answer example requires available Gemini quota. Retrieval-only requests
remain useful when generation is rate limited.
