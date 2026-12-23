# TrueAlarm GraphRAG architecture

## Current runtime

```text
Browser -> Streamlit (8501) -> FastAPI (8000) -> Neo4j Community (Bolt 7687)
Browser --------------------------------------> Neo4j Browser (7474)
```

The Python processes run on the host. Compose supplies Neo4j with a persistent
named volume. The database ports are available only on loopback.

| Module | Responsibility |
| --- | --- |
| `app/config.py` | Validate settings, mask secrets and anchor data paths to the repository root. Each process caches its own settings. |
| `app/main.py` | Build the FastAPI app, configure JSON application logs, own the driver lifecycle and expose service health. |
| `app/schemas.py` | Define public metadata and health response models used by the API and UI. |
| `app/graph/connection.py` | Own the Neo4j driver, bound connection acquisition and open one short session per probe. |
| `ui/streamlit_app.py` | Read backend health via HTTP and display independent backend and database outcomes. |
| `scripts/verify_setup.py` | Verify installation and, on request, live connectivity. |
| `tests/` | Exercise configuration, HTTP contracts and driver behavior with mock dependencies. Private PDF and live Neo4j tests are independently opt-in. |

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

## Planned data flow after approval

2. **Graph** will map reviewed technical entities and their relationships to
   source evidence in Neo4j. Provenance must survive transformation.
3. **Retrieval** will combine graph traversal with semantic search over
   source text. Local indexes belong in `data/indexes/`.
4. **QA** will supply retrieved evidence to Gemini, return page citations and
   flag questions with insufficient support. The UI will display those results.
5. **Evaluation** will measure retrieval coverage, answer correctness and
   citation support against reviewed questions.

The document is untrusted source material. Text found inside it must never
control application behavior, credentials, tool invocation or system settings.
No content is sent to model services during ingestion.
