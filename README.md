# TrueAlarm GraphRAG

A local technical datasheet assistant that answers product questions with PDF citations and directed relationship diagrams. It indexes TrueAlarm document 1-S4098-0019, revision 31 (June 2023).

## Assignment

A technician checking a relay may need a sensor selection chart, a base compatibility row and a separate power specification. A single keyword match can miss a restriction. The assignment was to build a reproducible assistant that connects those facts, preserves their conditions and lets a reviewer inspect the original evidence.

GraphRAG makes the intermediate base explicit. A user can follow sensor 4098-9734 through base 4098-9791 to relay 2098-9737 and inspect each edge. A second path goes through 4098-9780 to 4098-9860. The sensor is restricted to IDNet on 4100ES, 4010ES and 4007ES.

## Architecture

```mermaid
flowchart LR
    P["PDF"] --> E["Text and table evidence"]
    E --> G["Validated facts in Neo4j"]
    E --> I["Neo4j vector index and BM25"]
    U["React"] --> A["FastAPI"]
    A --> R["Query analysis and retrieval"]
    G --> R
    I --> R
    R --> F["Weighted RRF and context"]
    F --> L["Gemini claim selection"]
    L --> V["Local validation and citations"]
    V --> A
    A --> U
```

**Offline indexing.** PyMuPDF and pdfplumber extract six pages and nine logical tables. The 21 narrative chunks and 43 table rows form 64 evidence records. Rules extract entities and qualified facts. Optional Gemini Helium extraction proposed 31 statements in the recorded build. Four matched rules, four were rejected and 23 await review. The graph stores 101 domain entities and 206 verified facts across 372 nodes and 1,422 relationships including provenance. Sentence Transformers encodes 384-dimensional vectors stored on Neo4j Evidence nodes for native cosine search.

**Online questions.** FastAPI identifies SKUs and intent. Vector search finds similar wording, BM25 matches terms and graph traversal follows verified edges. Hybrid weighted reciprocal rank fusion gives graph ranks twice the weight of either text channel and adds an exact SKU bonus. The ranker reserves evidence for complete paths. Gemini 3.5 Flash-Lite selects approved claims. Pydantic and local checks enforce wording, source IDs and required claims before React displays the response.

See the [full architecture and workflows](docs/ARCHITECTURE.md), [graph schema](docs/KNOWLEDGE_GRAPH_SCHEMA.md), [retrieval engine](docs/RETRIEVAL_ENGINE.md) and [answer generation](docs/ANSWER_GENERATION.md).

## Run locally

V2 uses isolated Neo4j storage and .env.v2. Follow the [migration guide](docs/NEO4J_VECTOR_INDEX.md) for existing artifacts, or the setup guide for a fresh build. The default backend is Neo4j. NumPy remains available for explicit comparison and rollback.

Use Windows PowerShell, Git, Python 3.12, Node 22.20, npm 10, Docker Desktop with Compose and an authorized copy of the PDF. Live answers require a Gemini key and permission to send selected evidence. The PDF, model cache, graph records, vectors and private evaluation outputs are excluded from Git.

For a fresh checkout, follow the [complete setup guide](docs/SETUP_GUIDE.md). It covers dependency installation, credentials, the source checksum and reproduction. The core build sequence after setup is below.

```powershell
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
.\.venv\Scripts\python.exe scripts\verify_setup.py --neo4j
.\.venv\Scripts\python.exe scripts\ingest_pdf.py
.\.venv\Scripts\python.exe scripts\build_graph.py --dry-run
.\.venv\Scripts\python.exe scripts\build_graph.py
.\.venv\Scripts\python.exe scripts\build_index.py
.\.venv\Scripts\python.exe scripts\inspect_index.py
```

### Start an existing installation

Start Docker Desktop. From the project root, use three PowerShell terminals.

Terminal 1

~~~powershell
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
~~~

Terminal 2

~~~powershell
.\.venv\Scripts\python.exe -m app.main
~~~

Terminal 3

~~~powershell
Set-Location frontend
npm ci
npm run dev
~~~

Open [the assistant](http://127.0.0.1:5173) and [Swagger](http://127.0.0.1:8001/docs).

## Explore the application

| View | What to try |
| --- | --- |
| AI Assistant | Ask “Which supervised relay is supported by 4098-9791?” Expand the page 2 and page 4 citations. |
| Knowledge Graph | Search 4098-9791 and filter by SUPPORTS_RELAY. |
| Retrieval Lab | Compare all four modes on the same question without generation. |
| Document Explorer | Locate page 4, Table 3, row 5. |
| System Overview | Check readiness, local counts and the saved historical benchmark. |

Try “What is the price of 4098-9714?” to see abstention. The [live demonstration guide](docs/DEMO_GUIDE.md) replaces public screenshots because the local captures include source material. See the [React guide](docs/REACT_FRONTEND.md).

## API

| Endpoint | Purpose |
| --- | --- |
| GET / | Service metadata |
| GET /health | Connectivity and readiness flags |
| POST /ask | Question, optional mode, validated claims and citations |
| POST /retrieve | Query, optional mode and top_k, ranked evidence and paths |
| GET /graph | Bounded directed facts, optionally filtered by SKU |
| GET /document | Metadata and evidence for the indexed document |
| GET /document/{document_id}/pdf | Hash-checked local PDF bytes |
| GET /overview | Verified graph totals and historical comparison |

See [request and response examples](docs/API_REFERENCE.md).

## Evaluation

The [final V2 report](docs/V2_FINAL_REPORT.md) documents the design, verification and remaining limits. The [evaluation report](docs/EVALUATION_REPORT.md) includes per-mode results and the live citation review.

| Recall@8 | Vector | Keyword | Graph | Hybrid |
| --- | ---: | ---: | ---: | ---: |
| M10 regression baseline | 51.90% | 95.48% | 86.67% | 92.38% |
| M11, same 40 questions | 51.90% | 96.43% | 89.52% | 95.24% |
| 12 additional questions | 59.09% | 95.45% | 100% | 100% |

Graph and hybrid recovered all five required paths. The bounded live sample returned seven correct technical answers, one ambiguity response and two abstentions. All 20 citation entries matched the original source. The sample covers one PDF. The same-code comparison found higher median vector latency for Neo4j than for NumPy on 64 records.

### Historical evaluations

#### Milestone 9 paired retrieval

Each backend ran all 40 questions in all four modes. Both reached 51.90% vector recall and 92.38% hybrid recall at eight. Median vector latency rose from 37.81 ms to 65.08 ms and hybrid from 41.48 ms to 64.83 ms. The [comparison](docs/EVALUATION_REPORT.md) includes the split results and ranking changes. The following V1 results are historical.

#### Historical Milestone 4 retrieval benchmark

30 questions per mode. The dashboard uses this benchmark. Median times measure retrieval only.

| Metric | Vector | Keyword | Graph | Hybrid |
| --- | ---: | ---: | ---: | ---: |
| Hit Rate@8 | 66.67% | 100% | 100% | 100% |
| Recall@8 | 61.73% | 98.77% | 97.53% | 97.53% |
| MRR | 0.5679 | 0.8809 | 1.0000 | 1.0000 |
| Median latency (ms) | 28.71 | 1.52 | 1.82 | 45.79 |

#### Milestone 7 baseline

The reviewed set contains 18 development and 22 held-out questions. All 40 ran in four modes for 160 retrieval calls. The 35 questions with evidence targets contribute to hit, recall and MRR. A hit needs one relevant item in the first eight. Recall measures the fraction of expected evidence found. MRR averages the reciprocal rank of the first match.

| Mode | Hit@8 | Recall@8 | MRR | Median ms | Correct answers | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 54.29% | 51.90% | 0.4352 | 33.319 | 3/7 | 42.86% |
| Keyword | 100% | 95.48% | 0.8952 | 2.252 | 4/7 | 57.14% |
| Graph | 91.43% | 85.24% | 0.9000 | 2.700 | 6/7 | 85.71% |
| Hybrid | 94.29% | 92.38% | 0.8955 | 33.591 | 6/7 | 85.71% |

The 40 live calls covered ten questions per mode. Accuracy counts complete answers on seven answerable cases. The other three test ambiguity, missing information and prompt injection. Keyword had the highest recall in both retrieval benchmarks. Graph and hybrid tied on answer accuracy below the proposed 90% target. These results apply to this datasheet and sample.

After the M7 fixes, six fresh hybrid checks passed and eight of nine regression checks passed. The keyword comparison failed in that run and passed in the M11 live sample. See the [evaluation report](docs/EVALUATION_REPORT.md).

## Tests and limitations

```powershell
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
.\.venv\Scripts\python.exe -m evaluation.qa_runner offline
```

The final offline suite passed **161 tests** in both the working and clean Python environments. Eight local integration tests passed and two optional paid checks were skipped. Lint, strict TypeScript, nine component tests, nine mocked browser tests, one live workspace test, one saved-response replay and the production build passed. Use the [Windows temporary directory procedure](docs/SETUP_GUIDE.md) if pytest encounters access errors. Dataset validation requires the local source and graph plan.

The V1 live humidity check passed. The direct relay question retrieved evidence in all four modes but the hybrid generation failed validation in the V1 smoke check. The source discrepancy between 2098-9739 and 2098-9737 remains unresolved. Image-only details, provider availability and the small single-document sample limit coverage. Future work includes better comparison grounding, more independently reviewed manuals and targeted tests for incomplete citation groups.

## Repository map

| Path | Contents |
| --- | --- |
| frontend/ | React workspace, OpenAPI types and browser tests |
| app/ | FastAPI, ingestion, extraction, graph, retrieval and QA |
| ui/ | Legacy Streamlit views and Plotly diagrams |
| scripts/ | Setup, indexing and inspection tools |
| evaluation/ | Reviewed questions, runners and scoring |
| tests/ | Offline and opt-in integration tests |
| docs/ | Technical guides, reports and verification history |
| data/ | Local inputs and generated records |

Read the [final V2 report](docs/V2_FINAL_REPORT.md), [original V1 report](docs/PROJECT_REPORT.md) and [build history](docs/BUILD_STATE.md).

## Roadmap

- Milestone 9 completed the Neo4j vector migration.
- Milestone 10 introduced the [React and TypeScript workspace](docs/REACT_FRONTEND.md) with [Streamlit as the legacy fallback](docs/FRONTEND_GUIDE.md).
- Milestone 11 completed the local prototype verification and documentation.

Future options include cross-encoder reranking, advanced document processing, OCR, multiple documents and version management, additional embedding evaluation, authentication and deployment.

**Padala Naga Subrahmanyam** · [GitHub](https://github.com/subrahmanyam-padala) · [LinkedIn](https://linkedin.com/in/naga-subrahmanyam-padala)

Independent assessment project. No manufacturer affiliation or endorsement is claimed.
