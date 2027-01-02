# TrueAlarm GraphRAG architecture

## Architecture at a glance

Neo4j Community stores the graph and 384-dimensional MiniLM vectors together. FastAPI loads verified facts into a bounded traversal snapshot. The explicit NumPy comparison uses the same vectors. React is the primary V2 client. See the [final report](V2_FINAL_REPORT.md) for the measured backend tradeoffs.

The indexing scripts publish local artifacts. FastAPI loads the checked graph snapshot, the keyword corpus and the vector index. React calls the API through a local Vite proxy. The Streamlit fallback reads local page images.

```mermaid
flowchart LR
    PDF["Technical PDF"] --> I["Ingestion via PyMuPDF and pdfplumber"]
    I --> E["Evidence chunks"]
    E --> R["Deterministic extraction"]
    E -.-> H["Optional Gemini extraction"]
    R --> V["Fact validation"]
    H --> V
    V --> N["Neo4j knowledge graph"]
    E --> S["Sentence Transformers"]
    S --> X["Neo4j Evidence vector index"]
    E --> B["BM25"]
    N --> G["Graph traversal"]
    UI["React"] --> A["FastAPI"]
    A --> Q["Query analysis"]
    Q --> G
    Q --> B
    Q --> X
    G --> F["Weighted RRF"]
    X --> F
    B --> F
    F --> C["Context construction"]
    C --> L["Gemini answer generation"]
    L --> D["Claim and citation validation"]
    C --> D
    D --> A
    A --> UI
    PDF --> UI
```

## Offline indexing

The setup sequence builds Neo4j before the vector index. The encoder reads the evidence independently of the graph.

```mermaid
flowchart LR
    P["PDF"] --> T["Text and table extraction"]
    T --> E["Evidence generation"]
    E --> R["Entity and relationship extraction"]
    R --> V["Validation"]
    V --> N["Neo4j construction"]
    E --> M["Embedding generation"]
    M --> X["Retrieval index"]
    N -. setup order .-> M
```

## Online question answering

```mermaid
flowchart LR
    U["User question"] --> A["FastAPI"]
    A --> Q["Query analysis"]
    Q --> R["Selected retrieval channels"]
    R --> F["Evidence ranking"]
    F --> C["Context construction"]
    C --> G["Gemini"]
    G --> V["Answer validation"]
    V --> S["Structured response"]
    S --> UI["React"]
    C -->|Insufficient support| S
```

## Verified graph example

Both paths start at heat sensor 4098-9734. Page 4, Table 4, row 5 limits this sensor to IDNet on 4100ES, 4010ES and 4007ES. Both bases exclude 2120 CDT. The relay links are supported by page 2 and page 4, Table 3.

```mermaid
flowchart LR
    S["Sensor 4098-9734"] -->|COMPATIBLE_WITH| B["Base 4098-9791"]
    S -->|COMPATIBLE_WITH| C["Base 4098-9780"]
    B -->|SUPPORTS_RELAY| R["Supervised relay 2098-9737"]
    C -->|SUPPORTS_RELAY| T["Supervised relay 4098-9860"]
    E["Page 4 Table 4 row 5"] -. restriction .-> S
    F["Page 2 and page 4 Table 3 row 5"] -. support .-> R
    G["Page 2 and page 4 Table 3 row 7"] -. support .-> T
```

The dotted lines identify sources. The arrows describe observed directed facts. A path through a base establishes only the two displayed relationships.

## Current runtime

```text
Browser -> React (5173) -> FastAPI (8001) -> Neo4j Community (Bolt 7688)
Browser -> Streamlit fallback (8502) -> FastAPI (8001)
Browser --------------------------------------> Neo4j Browser (7475)
```

V2 runs in the truealarm-v2 Compose project with a separate named volume. The Python processes run on the host. Compose supplies Neo4j with a persistent
named volume. The database ports are available only on loopback.

| Module | Responsibility |
| --- | --- |
| `app/config.py` | Validate settings, mask secrets and anchor data paths to the repository root. Each process caches its own settings. |
| `app/main.py` | Build the FastAPI app, configure JSON application logs, own the driver lifecycle and expose service health. |
| `app/schemas.py` | Define public metadata and health response models used by the API and UI. |
| `app/graph/connection.py` | Own the Neo4j driver, bound connection acquisition and open one short session per probe. |
| `ui/streamlit_app.py` | Route five Streamlit views and manage session-local health and navigation. |
| `scripts/verify_setup.py` | Verify installation and, on request, live connectivity. |
| `evaluation/qa_runner.py`, `qa_scorer.py`, `qa_metrics.py` | Validate the pinned datasheet question set, call existing retrieval and answer endpoints, score evidence and answer outcomes, and aggregate private run records. |
| `tests/` | Exercise configuration, HTTP contracts and driver behavior with mock dependencies. Private PDF, stored graph, Gemini and Neo4j checks are independently opt-in. |

## Availability and failure handling

Each worker creates a connection manager at startup. The driver connects lazily.
A synchronous health handler runs in FastAPI's worker thread pool so Bolt I/O
does not block the event loop. A session scoped to the selected database runs
`RETURN 1 AS ok`. This checks access without reading or modifying business data.
The session closes after each request and the driver closes on lifespan shutdown.

Use `GET /` for liveness and `GET /health` for readiness. Database failures
produce a degraded 503 response. A later probe can succeed after recovery.
Missing credentials disable probes until configuration is supplied and the
process restarts. Known driver errors use generic log messages. The API
does not expose driver exceptions or configuration values in responses.

Compose checks its own database with an authenticated Cypher query. This
container check complements the API probe, which also exercises host networking
and the application's selected database.

## Offline ingestion

```text
scripts/ingest_pdf.py -> pipeline.ingest_pdf
    validator -> PyMuPDF page blocks -> pdfplumber ruled grids
    -> classify matched regions and notes -> evidence -> validate -> publish
```

This path is independent of the API lifespan and never opens the Neo4j driver.
`app/ingestion/models.py` defines Pydantic records separately from the public
HTTP schemas. Coordinates are PDF points measured from the top left on the
unrotated source. Pages and logical table rows start at one.

1. **Validation.** `validator.py` reads a single byte snapshot, checks the
   extension, signature, password requirements, page access and parser repair
   status. The full SHA-256 digest determines the document ID. Revision and
   date come from the printed footer. The PDF metadata dictionary is preserved.
2. **Layout.** `pdf_parser.py` stores raw text and groups aligned lines into
   paragraphs. A central gutter separates left and right columns within
   full-width bands. Repeated margins, printed page labels and copyright
   material stay in page records. Image regions and sparse pages trigger review.
3. **Tables.** `table_extractor.py` pairs numbered captions with nearby ruled
   grids. Each horizontal strip uses cells whose rectangles actually cover
   it. A vertically merged cell retains its original bounds and an inheritance
   flag. Multiple cells below one spanning header are combined in left-to-right
   order, preserving individual cell text. Matching numbers, titles, headings
   and consecutive pages allow continuation. Full-width notes are separate
   from data rows. Adjacent notes referencing a model, suffix or temperature
   are matched to the relevant first-column values. Unmatched note scopes
   and ambiguous grids trigger warnings. Unresolved grid content stays in
   narrative text. Successfully parsed rows and notes are excluded from it.
4. **Evidence.** `chunker.py` groups related paragraphs within a page.
   The default budget is approximately 450 tokens at four characters per
   token, with up to 40 tokens of whole-paragraph overlap within a section.
   Product and section boundaries take priority, so short sections can yield
   short chunks. Oversized paragraphs split at sentence boundaries. A single
   long statement or table row can exceed the budget. Row evidence includes
   the exact table title, columns, values and applicable notes. Its boxes cover
   the caption, headers, contributing cells and notes. Evidence IDs hash the
   document identity, page-local narrative ordinal or table and row numbers,
   and chunk text. Changing the chunking policy can change these IDs.
5. **Publication.** `storage.py` checks page coverage, unique evidence IDs and
   one chunk per row. It writes a temporary sibling directory, checks bytes,
   revalidates the records, and writes the manifest last. A previous directory
   is renamed to a backup and restored if the publish rename fails. This
   assumes one writer. A process crash between renames can leave a hidden
   backup that needs manual recovery. Consumers should check the manifest
   and hashes before use. Timing stays on the CLI for reproducible files.

## Knowledge graph construction

```text
Completed ingestion -> integrity checks -> deterministic entities and facts
                                          -> optional Gemini proposals
                    -> validation -> typed projection -> Neo4j transaction
                                                        -> read-back check
```

- `app/extraction/pipeline.py` checks the six artifact hashes and the
  document, evidence and table identities before extracting anything. It
  compares table excerpts with the assembled headers, cells and notes.
- `normalizer.py` canonicalizes identifiers and quantities. `rule_extractor.py`
  reads products, explicit relationships, negative statements and conditional
  properties. It preserves disputed identifiers as separate mentions.
- `gemini_client.py` resolves the configured model against the account and
  sends up to three selected excerpts per batch using the Google Gen AI SDK.
  The request timeout is 60 seconds. Each operation has up to three attempts
  with bounded exponential backoff. The cache key hashes the model ID,
  prompt version and exact evidence text. Invalid and incomplete responses
  are retried. A failed batch marks its evidence and stops publication.
- `prompts.py` defines structured responses and treats document content as
  untrusted input. Verbatim support and agreement with the rule-derived
  triple are required for corroboration. Generated descriptions and
  unconfirmed semantics stay in the review report.
- `app/graph/models.py`, `schema.py` and `validation.py` define the record
  types, permitted endpoint pairs and validation checks. The builder
  reconstructs the trusted rule set before accepting model annotations.
- `builder.py` manages reports and driver shutdown. `repository.py` creates
  indexes and the shared identifier constraint and writes the validated
  projection in one managed data transaction. Read-back checks run before
  commit. A failed build has a nonzero CLI exit status.
- `scripts/inspect_graph.py` runs only fixed, parameterized queries. See the
  [graph schema](KNOWLEDGE_GRAPH_SCHEMA.md) for cardinality, provenance,
  scope and Cypher examples.

## Retrieval runtime

```text
validated chunks -> local MiniLM -> Evidence embeddings and native Neo4j cosine index
                 -> BM25 term counts
completed Neo4j graph -> managed read transaction -> checked directed adjacency
query -> deterministic analysis -> independent channels -> weighted RRF
      -> citation groups -> bounded retrieval record and JSON context
```

The CLI opens only the resources needed by its selected mode. The Python
engine can be reused across requests. `app/graph/reader.py` reads a single
document and revalidates its source links and rule coverage before traversal.
A running engine uses that snapshot until reopened. The native vector query uses a short-lived session per search. The index and retrieval
paths never write graph data. `app/retrieval/` keeps query intent, matching,
search, graph exploration, ranking and context construction separate.
The evaluation runner uses a single warmed hybrid engine with the individual
channels enabled independently. The [retrieval guide](RETRIEVAL_ENGINE.md)
documents publication, provenance, metrics and limitations.

## Grounded answering and API

```text
local retrieval snapshot -> verified facts and source excerpts
                         -> allowed complete claim wordings
                         -> configured Gemini schema output
                         -> exact wording and citation checks
                         -> HTTP response or safe abstention
```

The application lifespan loads M4 source and index, validates a graph snapshot
and discovers the configured Gemini model once. Startup continues when
optional resources are incomplete, while health reports readiness. Synchronous
retrieval runs in FastAPI's worker pool under a bounded semaphore. Requests
check source, index and live graph freshness. Shutdown closes SDK and Neo4j.
The graph route bounds nodes and edges and accepts no Cypher.

The answer compiler creates approved wordings and evidence groups from M4
facts. Gemini selects and orders those wordings. Strict output models, exact
wording equality, source alias membership and fact/provenance checks gate
answers. Invalid claims allow one regeneration. Obvious prompt override
attempts and image-only questions receive abstentions. These measures reduce
unsupported output, though they cannot establish full semantic entailment.
See [answer generation](ANSWER_GENERATION.md) and [API reference](API_REFERENCE.md).

## React frontend

The [React workspace](REACT_FRONTEND.md) uses generated OpenAPI types and TanStack Query. The browser receives verified document metadata, evidence and a SHA-256 checked PDF through read-only routes. The overview reads the graph report and saved V2 comparison. Cytoscape renders bounded graph data. React-PDF and Recharts load on demand.

## Streamlit fallback

The [frontend guide](FRONTEND_GUIDE.md) describes the UI and its data sources.
`ui/api_client.py` validates HTTP responses with the public Pydantic contracts.
The assistant consumes a queued turn once. Each turn holds its own question,
mode and answer metadata. The retrieval lab uses four retrieval-only calls.
Plotly renders bounded graph facts and the saved benchmark.

`ui/sources.py` checks the configured PDF digest, ingestion manifest and
evidence coordinates before displaying an excerpt with its original page.
The browser receives only the rendered page. The Streamlit process reads
local metadata and reports. FastAPI owns the embedding model, Neo4j connection
and Gemini client.

The document is untrusted source material. Text found inside it must never
control application behavior, credentials, tool invocation or system settings.
No content is sent to model services during ingestion.
