# Legacy Streamlit frontend

The M11 live fallback check loaded System Overview and compared all four modes in Retrieval Lab using the V2 API. The [React workspace](REACT_FRONTEND.md) is the primary V2 interface. Use this guide for the Streamlit fallback on port 8502.

Run the UI locally with the existing PDF, ingestion records, Neo4j graph and
vector index. The [setup guide](../README.md) covers a new installation.
The [API reference](API_REFERENCE.md) describes the HTTP contracts.

## Start the services

Use separate PowerShell terminals at the repository root. Start the existing
Neo4j service with `docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j` if needed. Install the pinned
dependencies with `python -m pip install -r requirements.txt` in the project
virtual environment.

Terminal 1

~~~powershell
.\.venv\Scripts\python.exe -m app.main
~~~

Terminal 2

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --server.port=8502
~~~

Open [the assistant](http://127.0.0.1:8502). On small screens, expand the
sidebar using the control in the top left. Streamlit supports light and dark
themes via the browser preference and its settings menu. The local theme
settings live in `.streamlit/config.toml`.

The optional `BACKEND_BASE_URL` overrides the URL derived from `APP_HOST`
and `APP_PORT`. `UI_REQUEST_TIMEOUT_SECONDS` defaults to 120 seconds with
a five-second connection timeout. The UI uses the existing backend model
configuration. A separate model key is unnecessary.

## Navigate the application

- **AI Assistant** sends the question and selected retrieval mode to
  `POST /ask`. Hybrid is the default. Each question stands alone. Click a
  suggestion or type a question. New chat clears the current session's turns.
  An explicit Retry submits the failed question again with its original mode.
- **Knowledge Graph** uses `GET /graph` for a bounded SKU neighborhood.
  Search for a product, adjust the node and edge limits, then filter by
  type, category or relationship. Drag to pan, scroll to zoom, and use
  Reset view to restore the layout. Select a node or use Inspect node for
  incident facts, configuration members, qualifications and supporting text.
  Red arrows denote explicit incompatibility. Multiple facts can share a spoke.
- **Retrieval Lab** sends one `POST /retrieve` per mode when you click
  Compare retrieval modes. Review ranked excerpts, channel scores, timings,
  facts and observed paths. The comparison uses no generation. The
  [retrieval guide](RETRIEVAL_ENGINE.md) defines the scores and benchmark.
- **Document Explorer** shows original pages and searchable extracted records.
  Filter by page and evidence type, or search a keyword or SKU. Table rows
  retain their headers and notes. Check the extraction warnings for image
  regions, sparse text and unresolved source identifiers.
- **System Overview** combines `GET /health` with local build records.
  Refresh status to update the health snapshot. Build counts come from
  the ingestion manifest, graph build report and index manifest. The
  benchmark reads `evaluation/results/v2/retrieval_results.json`. The development
  subset uses the saved cases tagged `dev`. Missing metrics show a dash.
  To create a missing benchmark, run
  `.\.venv\Scripts\python.exe evaluation\evaluate_retrieval.py` manually.

## Inspect an answer

Expand a citation below the answer to see the evidence and document IDs,
supporting text, claims, qualifications, directed relationships and the
matching PDF page. The reader matches the citation to the local record by
ID, filename, document and coordinates. It verifies the configured PDF digest
before rendering. Missing or mismatched sources produce a warning.

The diagram draws only returned paths. Each arrow represents an observed
relationship. A two-hop path keeps the base between the sensor and relay.
The UI may request a bounded neighborhood for node captions. A missing
caption leaves the canonical identifier visible.

Response diagnostics shows the effective mode, model, timings, token counts,
validation and regeneration attempts when available. The backend returns
citations but omits the full retrieval count for answers. Use Retrieval Lab
for the evidence count of a separate search.

## Architecture and testing

`ui/streamlit_app.py` manages navigation. `ui/state.py` consumes a queued
submission once before the HTTP call and retains each turn in session state.
`ui/api_client.py` validates responses against the shared Pydantic contracts.
`ui/assistant.py`, `ui/graph_view.py` and `ui/views.py` render the views.
`ui/sources.py` caches local metadata and PyMuPDF page renders with file
version keys. `ui/styles.py` holds the responsive layout. FastAPI handles
all inference, graph access and retrieval.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_ui.py
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
~~~

The frontend tests use mock HTTP responses, Streamlit AppTest and a synthetic
PDF. For manual verification, try the 4098-9791 relay question, open the
Table 3 citation, and inspect the two paths for 4098-9734. Test a price
question and the 2098-9739 discrepancy. Compare retrieval modes and reset
the conversation. Review the [build record](BUILD_STATE.md) for actual results.

## Limits

The graph view covers only the returned neighborhood. Large limits can
crowd the plot, especially on mobile. Filter the graph or inspect a node
for full labels and edge details. Source images have no overlay. Generation
depends on provider availability and evidence validation. A browser reload
can start a fresh session. The saved benchmark covers one datasheet and
measures retrieval performance. Private screenshots stay in the ignored
`docs/screenshots/` directory.
