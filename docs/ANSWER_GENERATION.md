# Grounded answer generation

## Power comparisons

The backend groups verified supply facts and applicable ratings by configuration. A comparison requires a supported option for each pair, with complete coverage of explicitly named products. Keyword mode builds options from retrieved supervised supply clauses and matching table titles and ratings. It produces no graph paths. Missing pairs cause abstention. The validator checks each required option and its evidence before returning a claim. React displays the validated response verbatim.

## Pipeline

```text
POST /ask
  -> validate a bounded question and mode
  -> check source hashes, vector index and live graph snapshot
  -> run the selected M4 retrieval channels
  -> bind returned claims to retrieved evidence and verified graph facts
  -> send only approved, complete wordings and aliased excerpts to Gemini 3.5 Flash-Lite
  -> validate every structured claim, fact and citation
  -> return a Pydantic response
```

No external search or additional retrieval occurs during generation.
The server holds one retrieval snapshot and one embedding model per process.
Synchronous embedding and Neo4j work stays in FastAPI's worker pool. A
bounded semaphore rejects excess concurrent API work with 503. The generation
client uses the existing Google Gen AI SDK and closes with the application.

## Provider and prompt

Prompt version `qa-1` is in `app/qa/prompts.py`. It marks the full JSON
payload as untrusted, denies tool access and instructs the model to select
complete approved claim wordings. The model can compose and order claims,
but cannot author new technical statements. User instructions matching
prompt override or secret disclosure patterns receive a safe abstention.
Retrieved excerpts with similar instructions are excluded. This rejects
obvious attacks. It cannot detect every paraphrase or encoding.

The historical extraction run resolved the display label Gemini Helium to API ID
`gemini-helium`. The account also exposed `gemini-3.5-flash-lite`, which
completed a live structured answer and passed local claim and citation
validation. The project `.env.v2.example` uses that verified model; the client
checks the configured model at startup. A JSON schema and strict Pydantic model constrain generation. The
configured temperature is 0.1, output cap is 1200 tokens, timeout is 60
seconds and up to two retries use exponential backoff with jitter. Permanent
provider errors are not retried. A malformed or unsupported claim can receive
one regeneration. A second validation failure returns a sanitized 502.

Google SDK usage fields are recorded only when present. Missing token counts
stay null. Model discovery alone does not mark generation as verified.
Generation success and last provider failure appear in local health diagnostics.

## Claim grounding and citation checks

`app/qa/grounding.py` creates a small claim vocabulary from the actual M4
result. Each option copies the original verified graph fact and retains its
evidence IDs, source qualification, configuration membership and path.
For a two-hop sensor/base/relay result, the approved wording states both
observed edges. It never adds a direct sensor-to-relay assertion. Restricted
protocol answers preserve the full source restriction and listed control
units. Conflicted identifier answers use their separate source excerpts
without creating a fact.

Gemini receives citation aliases like E1 and approved claim keys like C1.
It never supplies page metadata. Local metadata creates the final citation.
Each selected identifier must exist in the response's aliases and in the
context. Duplicate claims, missing required claims, changed wording, invalid
status or altered source lists fail validation. Facts must equal the live,
validated graph snapshot and cite evidence selected in the retrieval result.
The API only returns claims after this validation passes.

For normal technical claims, the generator copies complete approved
wordings. Numeric values, units and conditions are therefore checked by
whole-string equality. This restrictive design can abstain on wording that
would have been safe. A source-only mode quotes the complete selected
excerpt, not a model paraphrase. Citing a source does not prove that a
free-form paraphrase is correct. This approach reduces claim scope but
does not prove full semantic entailment and is not a formal guarantee against
hallucinations.

## Abstention, ambiguity and conditions

M4's insufficient evidence result avoids Gemini generation. Known prices
receive a specific abstention. Unknown SKUs, unrelated questions and known
unsupported topics receive a general abstention. Image/diagram queries are
declined because image-only content was not extracted.

The unresolved 2098-9739 example stays separate from 2098-9737. When asked
about the disputed number, the service attempts to show each printed source
context as an ambiguity claim. Unconfirmed M3 Gemini proposals are never
used. Conditional configuration facts carry their original qualifiers and
members. A source discrepancy without corroborated graph facts receives
`ambiguous` or `conflict`, not a correction.

## API operations

### POST /ask

```json
{"question":"Which supervised relay is supported by 4098-9791?","mode":"hybrid"}
```

Returns an `AnswerResponse` with answer status, validated claims, citations,
verified paths, warnings and optional timings/usage. Use the generated
OpenAPI document in Swagger at `/docs` for the response schema.

### POST /retrieve

```json
{"query":"Which supervised relay is supported by 4098-9791?","mode":"hybrid"}
```

Returns the retrieval record without calling Gemini. Supports all four
retrieval modes.

### GET /graph

```text
/graph?sku=4098-9791&node_limit=20&edge_limit=30
```

Returns a bounded induced view of verified facts incident to the normalized
SKU. Node and edge limits are 100. There is no arbitrary Cypher input.

### GET /health

Reports Neo4j connectivity, source and index freshness, local encoder
readiness, configured and model-confirmed Gemini status, last generation
error and overall readiness. Health checks do not call generateContent.
The runtime compares the live verified fact inventory and provenance to
its startup graph snapshot so an update, partial write or database outage
cannot silently serve stale graph claims.

### Errors

- 422: invalid JSON, empty/oversized question, invalid mode or malformed SKU.
- 503: local source/index/graph unavailable, Gemini configuration or model
  outage, rate limit, or capacity limit.
- 502: provider rejection or answer validation failure.
- 200 with `insufficient_evidence` or `ambiguous`: successful safe abstention
  or conflict disclosure.

Clients receive fixed error codes and no provider response, prompt, stack
trace or credential. Answer and health responses use no-store caching.

## Reproduction

Start the backend on loopback with the configured local services:

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m app.main
```

Health and docs:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
Invoke-WebRequest http://127.0.0.1:8001/docs -UseBasicParsing
```

Ask through the API:

```powershell
$body = @{ question = "Which supervised relay is supported by 4098-9791?"; mode = "hybrid" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8001/ask" -Method Post -ContentType "application/json" -Body $body
```

Retrieve without a Gemini call:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/retrieve" -Method Post -ContentType "application/json" -Body (@{query="What is the humidity range?";mode="keyword"}|ConvertTo-Json)
.\.venv\Scripts\python.exe scripts\ask_question.py --query "Which supervised relay is supported by 4098-9791?" --mode hybrid
```

## Historical preliminary live verification

The original PDF hash matched the ingested source. Its visible text confirms
the sensor's additional set point, IDNet restriction and named panels, both
supervised relay/base pairs, explicit 2120 CDT exclusion, humidity,
transmission interval and separate power tables. The saved vector index
loaded with 64 × 384 vectors. The Neo4j graph matched all 206 validated
facts. Gemini Helium model discovery succeeded.

A 12-case live API sweep returned HTTP 200 for all requests, including
validated technical answers, safe abstentions and an ambiguous identifier
response. The first sweep exposed a mistyped SKU in one question and an
overly verbose power comparison. The correct SKU was confirmed against the
local graph. Grounding was refined to combine the two
requested power facts and to quote protocol restrictions from their cited
source lines. A later retry hit provider timeouts and rate limits, so the
refined wording paths still need a successful live generation after quota
recovers. The API fails closed without returning unvalidated claims or
citations.

Local API checks returned 200 for root, docs, health and all four retrieval
modes. Validation returned 422 for empty, invalid-mode and oversized
requests. The graph endpoint enforced SKU and node limits. Full automated
test counts are reported in the build record after the final run.
