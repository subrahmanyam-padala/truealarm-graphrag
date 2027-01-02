# TrueAlarm GraphRAG V2 final report

Padala Naga Subrahmanyam · Milestone 11 · 2 January 2027

**Status.** The local prototype passed final verification on feature/graphrag-v2. The system covers one authorized six-page datasheet, revision 31. The evidence supports local use with human review. Production authorization, broader document coverage and outstanding Python dependency advisories remain open.

## Product problem and design

A technician selecting a supervised relay needs to know which base fits the sensor, which relay the base supports and how that combination receives power. A product match alone can hide a condition. The assistant exposes directed relationships, the original source coordinates and the assumptions attached to each claim.

V1 used a NumPy matrix for exact cosine similarity, a Neo4j graph, local BM25, Gemini and Streamlit. V2 stores vectors on Neo4j evidence nodes alongside provenance and provides a React workspace. This reduces the number of separate stores to maintain. The legacy matrix remains an explicit comparison backend. Streamlit remains available as a fallback.

| Component | Final implementation |
| --- | --- |
| Ingestion | Python 3.12, PyMuPDF, pdfplumber, Pydantic |
| Storage | Neo4j Community 5.26.35, Docker Compose, isolated V2 volume |
| Retrieval | Sentence Transformers all-MiniLM-L6-v2, local BM25, verified graph snapshot, weighted reciprocal rank fusion |
| Generation | Google Gen AI SDK, gemini-3.5-flash-lite, local claim and citation validation |
| Service | FastAPI, Uvicorn, local port 8001 |
| Workspace | React 19, strict TypeScript, Vite, TanStack Query, Cytoscape, React-PDF, Recharts |
| Verification | pytest, Vitest, React Testing Library, Playwright with Chrome |

## Offline indexing

1. Verify the authorized PDF digest. Extract text blocks and ruled tables with page coordinates. Preserve captions, notes, row values and source metadata. The six pages yield nine logical tables, 43 table rows and 21 narrative chunks.
2. Assign stable evidence IDs. Extract domain entities and directed facts. Keep qualifications on the relevant product or configuration. Review conflicts separately. Only verified facts enter the graph.
3. Validate the plan and compare the stored projection with the expected entities, facts and provenance. A configuration binds a particular combination to its rating. Traversal preserves stored directions and cannot establish new compatibility by inference.
4. Encode evidence on CPU with the pinned MiniLM revision. Normalize the 384-dimensional vectors. Check model identity, input and vector hashes, dimensions, associations and index readiness. The native cosine index uses HNSW on Evidence.embedding. Local BM25 uses the same evidence collection.

| Verified inventory | Count |
| --- | ---: |
| Evidence records and vectors | 64 each |
| Domain entities | 101 |
| Verified facts | 206 |
| Total nodes including provenance | 372 |
| Total relationships | 1,422 |

The graph needed no new facts. The integration test compared the full database projection to the reviewed plan and ranked all 64 self-matches first with the normal candidate budget. A second migration skipped all 64 records. The original NumPy vectors matched exactly. The named index is evidence_embedding_vector_v1. The isolated V2 database uses Bolt 7688 and browser port 7475.

## Online query workflow

The browser calls the local Vite proxy. FastAPI validates input, checks readiness, identifies products and intent, then runs the requested retrieval mode.

- Vector mode finds semantically similar passages through native cosine search.
- Keyword mode ranks local evidence with BM25. It can answer from source text and table values without adding graph facts.
- Graph mode follows verified edges within two domain hops and collects the evidence for each step.
- Hybrid mode combines the three rankings. With one-based ranks and K = 60, a present vector or keyword rank contributes 1/(K + rank), a graph rank contributes 2/(K + rank), and an exact SKU match adds 0.75/(K + 1) once. Missing channels contribute zero. Stable IDs break ties.

The final budget is eight evidence records by default. The context builder reserves evidence for complete paths and keeps each excerpt once. It preserves qualifiers and separates ambiguous mentions. The backend prepares allowed claim wordings and aliases. Gemini selects complete options under a structured schema. Local validation checks required options, wording, facts, source IDs and citation coverage. An incomplete comparison abstains or fails validation. The backend derives citation coordinates from the stored records. React renders the response as returned.

## Three investigated limitations

### Repeated and unrelated supply claims

The M10 question named both pairs explicitly. The query omitted the word relay, so the prior comparison logic could miss the intended scope. A shared base also matched an unrelated unsupervised configuration. Traversal from either member exposed duplicate routes and the fallback offered separate statements for supply and rating. The historical browser showed seven claims, including repetition and an extra configuration.

The revised analyzer recognizes a four-product power comparison. The graph filter requires complete pair membership and relevant specifications. The grounding code groups supply and rating facts per configuration, requires coverage of the named products and permits one claim per pair. A synthetic test uses different products and voltages. A local draft for the original four-SKU wording passed validation in keyword, graph and hybrid modes with two claims in each. The live sample used the shorter QA-029 wording.

Page 2 describes both supplies. Page 5, Table 7 row 1 gives the external coil range for 4098-9791 with 2098-9737. This pair requires a separate 24 VDC supply, with a coil range of 18 to 32 VDC and nominal 24 VDC. Table 8 row 1 confirms that 4098-9780 with 4098-9860 receives power from communications and needs no separate supply.

### QA-028 configuration path

The question asks for external coil voltage through the supervised configuration for 4098-9791. The trusted graph already contained the base, configuration and specification. The original multi-hop guard treated the mention of a relay as a requirement for a relay endpoint. Traversal and downstream filtering rejected the specification endpoint before ranking. Graph and hybrid returned no paths and no evidence.

The corrected path uses HAS_CONFIGURATION followed by HAS_SPECIFICATION. The query must match the property and member scope. Both modes recovered the path and Table 7 row 1. Page 2 and the remaining configuration rows supply membership provenance. The live answer preserved the range and nominal value. A one-hop regression test still abstains.

### Keyword comparison validation

The earlier QA-029 run returned HTTP 502 with claim_validation_failed. The rejected model draft was unavailable, so the precise generation error cannot be reconstructed. The fresh baseline reproduced the retrieval weakness. BM25 returned the page 2 supply text and Table 8 row 1, along with base rows, but missed Table 7 row 1. The generic source-only path offered up to three optional excerpts without requiring both configurations.

The keyword query now includes coil-voltage terms. The source-only grounding path matches the supervised heading, pair-specific supply clauses and matching rating rows. It excludes unrelated rows even when BM25 ranks them highly. The live keyword result passed with three citations, two claims and zero graph paths. This confirms the tested question. Provider variability remains possible.

## Workspace and API

| View | Route | Function |
| --- | --- | --- |
| AI Assistant | /assistant | Submit an independent question, inspect claims, paths and citations, reset the conversation |
| Knowledge Graph | /knowledge-graph | Search a SKU, filter predicates, inspect nodes and edges |
| Retrieval Lab | /retrieval-lab | Compare four modes without generation |
| Document Explorer | /documents | Search source records and navigate or zoom the verified PDF |
| System Overview | /overview | Review readiness, graph totals and historical metrics |

The client uses generated OpenAPI types. TanStack Query caches server data. Conversation state stays in memory and the theme preference persists locally. A responsive drawer replaces the desktop sidebar on small screens. The live browser verified graph selection, all four retrieval modes, the overview charts, PDF rendering and zoom. The saved-answer replay checked answer cards, path and citation counts, page navigation and conversation reset.

GET / and GET /health expose service metadata and readiness. POST /retrieve returns ranked evidence, paths and diagnostics. POST /ask accepts a question and mode and returns validated claims, citations, paths or an abstention. GET /graph returns a bounded neighborhood. GET /document lists source records. GET /document/{document_id}/pdf serves the verified PDF. GET /overview returns counts and saved metrics. Swagger and OpenAPI are available at /docs and /openapi.json. See the [API contract](API_REFERENCE.md).

## Evaluation and performance

The [evaluation report](EVALUATION_REPORT.md) contains the frozen dataset hash, scoring rules, per-mode latency, path and qualification scores, and the ten live outcomes. The 40-question set includes 18 development and 22 previously evaluated regression questions. The separate 12-question set contains 11 evidence questions and one unsupported case. The evaluation used the same source, embedding model and top eight results.

| Recall@8 | Vector | Keyword | Graph | Hybrid |
| --- | ---: | ---: | ---: | ---: |
| Historical V1 | 51.90% | 95.48% | 85.24% | 92.38% |
| Fresh M10 baseline | 51.90% | 95.48% | 86.67% | 92.38% |
| Final V2 | 51.90% | 96.43% | 89.52% | 95.24% |
| Additional 12 | 59.09% | 95.45% | 100% | 100% |

Graph and hybrid improved from four to five complete paths out of five. The same-code comparison held the retrieval implementation constant. NumPy and Neo4j had identical recall, with median vector times of 63.74 and 94.33 ms respectively. The historical V1 row measures the earlier implementation. The paired experiment isolates the storage backend.

Ten live requests yielded seven correct technical answers, one correct ambiguity response and two abstentions. Eight Gemini generations used 5,250 input and 1,122 output tokens. No provider failures or retries occurred. All 12 claims were supported, and all 20 citation entries matched the PDF and stored evidence. The sample contained no duplicate or unrelated claims. Median generation took 1.62 s and median end-to-end time was 2.01 s.

One independent retrieval-only process took 7.22 s for imports. With the model files already cached, runtime startup took 23.94 s including 23.77 s for the first encoder load. A second initialization in the same process took 0.14 s, including 0.006 s for the cached encoder. Three connectivity probes took 40, 7 and 6 ms against an already running Neo4j service. These figures exclude container boot, model download and provider discovery. The production frontend produced 19 files totaling 3,036,847 bytes, including a roughly 1 MB PDF worker.

## Verification record

| Check | Result |
| --- | --- |
| Python baseline | 155 passed, 10 deselected |
| Final offline suite | 171 collected, 161 passed, 10 deselected, zero failed. Repeated in a clean virtual environment |
| Integration | 171 collected, eight passed, two skipped, 161 deselected, zero failed |
| Frontend | Clean npm ci, lint, strict types, nine Vitest tests and Vite build passed |
| Browser | Nine mocked checks, one live workspace check and one saved-response replay passed |
| Responsive layout | Five routes at 360, 390, 768, 1024, 1440 and 1920 px. Inspected mobile and desktop screenshots |
| Streamlit | Health, System Overview and four-mode Retrieval Lab passed against V2 |

The opt-in Gemini client and QA tests were skipped to avoid duplicating the live evaluation. The Streamlit test timeout was increased after a busy-machine failure, and the rerun passed. The browser console check exposed missing favicon requests. An inline icon declaration eliminated the two 404s. The live workspace rerun passed with no console errors. The baseline and final runs used local project directories for temporary test files.

## Security review

The API, proxy and database bind to loopback. The Vite proxy restricts its target to a local URL and disables CORS. A foreign-origin probe received no allow-origin header. The frontend uses public routing settings only. The configured Gemini and database credentials were absent from Git-visible files and the built assets. The ignored files include private inputs, generated records, model cache, screenshots, credentials, local environments and build outputs. Docker database contents stay in a named volume.

Request validation rejected an oversized question, an unsupported mode and an excessive top-k with HTTP 422. The PDF handler compares the requested document ID against the loaded manifest, reads only the configured file and checks the PDF signature and SHA-256. The valid request returned the matching document. Four invalid or traversal-like IDs returned 404. Synthetic tests cover changed file contents. Cypher uses parameters for user values. The API exposes fixed error codes and the UI renders text through React. Prompt rules and local checks reject common override patterns. They cannot guarantee protection against all paraphrases.

The full npm audit reported zero vulnerabilities after the targeted Vitest 4.1.12 update. The working Python environment produced 23 pip-audit entries covering 14 unique advisory IDs across pip 24.2, Transformers 4.57.6 and Pillow 13.0.0. The separate install resolved Pillow 13.1.0. A successful dependency consistency check does not establish advisory remediation. The encoder uses pinned, checked safetensors and disables remote code. Review and retest affected versions before any broader deployment.

## Reproduction and operating limits

The [Windows setup guide](SETUP_GUIDE.md) covers cloning, private configuration, source checksum, graph preparation, indexing and tests. The [React guide](REACT_FRONTEND.md) covers browser modes. The [demo guide](DEMO_GUIDE.md) gives a walkthrough. The isolated installation passed pip check and the offline suite. The live checks reused the populated V2 database. No second database was provisioned.

After preparation, use separate PowerShell terminals from the project root.

~~~powershell
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
~~~

~~~powershell
.\.venv\Scripts\python.exe -m app.main
~~~

~~~powershell
Invoke-RestMethod http://127.0.0.1:8001/health
Set-Location frontend
npm run dev
~~~

The optional fallback runs from the root.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --server.port=8502 --browser.gatherUsageStats=false
~~~

The evaluation uses private checkpoints. Run the live command only with authorization and quota. The paired comparison requires the original read-only V1 index and writes a separate result folder.

~~~powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m evaluation.qa_runner retrieve --run m11-after
& $python -m evaluation.qa_runner report --run m11-after
& $python -m evaluation.qa_runner retrieve --dataset v2 --run m11-fresh
& $python -m evaluation.qa_runner report --dataset v2 --run m11-fresh
& $python -c "from evaluation import compare_vectors as c; c.OUT=c.OUT/'m11-pair'; c.main()"
& $python -m evaluation.v2_live --run m11-after
& $python -m evaluation.qa_runner report --run m11-after
~~~

The prototype handles one revision. Image-only material requires manual review. The source leaves 2098-9739 and 2098-9737 unresolved. Retrieval can miss evidence, and generation depends on Gemini availability. The current full-inventory checks and in-memory traversal are suited to a small corpus. A larger deployment would need measured scaling, independent document review, access control and a separate security assessment. Cross-encoder reranking, multiple-document ingestion, OCR and cloud deployment remain outside the delivered scope.

## Change inventory

The working tree started clean at 6c3d124 on feature/graphrag-v2. Main remained at 1fb6c4fea5108569b1124d139629b921d52ed094. Four files were created and 31 tracked files modified. The lockfile remains tracked. Git diff --check passed.

| Change | Files |
| --- | --- |
| New | docs/V2_FINAL_REPORT.md, evaluation/qa_v2.json, evaluation/v2_live.py, tests/test_scoped_retrieval.py |
| Retrieval | app/retrieval/graph_retriever.py, app/retrieval/pipeline.py, app/retrieval/query_analyzer.py |
| QA | app/qa/grounding.py, app/qa/prompts.py |
| Evaluation | evaluation/qa_metrics.py, evaluation/qa_runner.py, evaluation/qa_scorer.py |
| Frontend | frontend/index.html, frontend/package.json, frontend/package-lock.json, frontend/src/tests/app.test.tsx, frontend/e2e/live.spec.ts, frontend/e2e/qa.spec.ts |
| Python tests | tests/conftest.py, tests/test_ui.py, tests/test_vector_index.py, tests/test_workspace.py |
| Documentation | README.md, docs/ANSWER_GENERATION.md, docs/API_REFERENCE.md, docs/ARCHITECTURE.md, docs/BUILD_STATE.md, docs/DEMO_GUIDE.md, docs/EVALUATION_REPORT.md, docs/FRONTEND_GUIDE.md, docs/NEO4J_VECTOR_INDEX.md, docs/PROJECT_REPORT.md, docs/REACT_FRONTEND.md, docs/RETRIEVAL_ENGINE.md, docs/SETUP_GUIDE.md |

## Final completion checklist

- [x] V2 branch isolated, original main unchanged and V1 storage protected.
- [x] Verified graph, MiniLM vectors, native index and all four modes.
- [x] Investigated the three limitations and verified the corrected cases.
- [x] Recorded the historical, paired, regression and additional retrieval results.
- [x] Checked live answers, technical qualifications, citations and abstention.
- [x] Passed offline, local integration, frontend and browser verification.
- [x] Checked all five React views, six widths and the Streamlit fallback.
- [x] Recorded startup, latency, dependency findings and private-file checks.
- [x] Documented setup, evaluation, demonstration and limitations.
- [x] Left changes unstaged and uncommitted for review.

Suggested commit message

`feat: finalize GraphRAG V2 evaluation and regression verification`
