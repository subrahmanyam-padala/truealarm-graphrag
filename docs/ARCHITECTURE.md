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
| `tests/` | Exercise configuration, HTTP contracts and driver behavior with mock dependencies. The integration check is opt-in. |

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

## Planned data flow

All modules below are reserved for later approval.

1. **Ingestion** will preserve page and table references for extracted text and
   structured rows from the private PDF. Derived artifacts belong in
   `data/processed/`.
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
No content is sent to model services in Milestone 1.
