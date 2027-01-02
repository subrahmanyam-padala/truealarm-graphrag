# TrueAlarm GraphRAG technical report

Padala Naga Subrahmanyam · 24 December 2026 · Independent assessment

This report describes the original V1 assessment. The [final V2 report](V2_FINAL_REPORT.md) covers the Neo4j vector migration, React workspace, corrected retrieval and final verification.

## Executive summary

The project turns a six-page technical datasheet into a searchable set of source records and directed product relationships. A reviewer can ask about a relay, follow the intermediate base and open the supporting PDF page. Graph and hybrid each answered six of seven baseline technical questions correctly. The proposed 90% target remains unmet. The final verification also found a live relay validation failure despite successful retrieval.

## Problem and requirements

A product identifier alone rarely captures the conditions attached to a selection. A sensor may require a particular protocol, and the power supply may depend on the chosen base. The objective was to preserve those conditions from the PDF through the answer.

| Requirement | Implementation and verification |
| --- | --- |
| Extract narrative and tables | Match the revision 31 digest and preserve page, table and row identity. |
| Answer product and specification questions | Search four ways, return qualified claims and expose the source behind each claim. |
| Explain relationships | Show directed facts and intermediate products. Check the path against verified graph records. |
| Handle unknowns | Abstain on missing evidence and surface conflicting identifiers separately. |
| Reproduce locally | Pin dependencies and the encoder revision, check persisted artifacts and run offline tests. |
| Bound resources and protect inputs | Limit request size, concurrency, graph depth and context. Keep private files out of Git and restrict services to loopback. |

## System design

Python 3.12 connects document processing, graph access, retrieval and the web interface. FastAPI exposes typed contracts for both Streamlit and independent clients. Docker Compose provides a persistent Neo4j Community 5.26.35 service. The indexing scripts work independently of the running API. The [architecture diagrams](ARCHITECTURE.md) show the data flow and the [setup guide](SETUP_GUIDE.md) gives the commands.

### Ingestion and evidence

PyMuPDF supplies page geometry and text blocks. pdfplumber identifies ruled grids. The parser handles column order, repeated margins and captions. It associates notes with affected rows and flags uncertain scopes. Each row keeps its headings, values, notes and coordinates. Narrative chunks follow paragraph and section boundaries. Table regions are excluded from narrative to avoid duplicate evidence.

The input hash identifies the document. Evidence IDs include location and content. The manifest checks the stored artifacts. The recorded build produced nine logical tables, 43 row chunks and 21 narrative chunks. Image regions and sparse pages require manual review.

### Graph and provenance

The rules normalize identifiers and extract products, control units, protocols, specifications, configurations and certifications. A configuration keeps joint properties attached to the right products. Explicit exclusions use a separate predicate. Each fact points to its subject, object and supporting evidence. Evidence connects to the document. The graph has 101 domain entities, 206 verified facts, 256 support links, 372 nodes and 1,422 relationships. Neo4j supports directed Cypher inspection and a checked snapshot for local traversal.

The optional Gemini Helium run proposed 31 statements from selected excerpts. Four corroborated rules, four were rejected and 23 need review. Only verified facts enter the technical graph. The separate source references for 2098-9739 and 2098-9737 remain unresolved. See the [schema and Cypher examples](KNOWLEDGE_GRAPH_SCHEMA.md).

### Retrieval and ranking

The pinned all-MiniLM-L6-v2 encoder produces 384-dimensional normalized vectors. NumPy computes exact cosine scores over the 64 rows. This small matrix fits comfortably in memory. BM25 rewards distinctive terms such as SKUs, with term frequency saturation and length normalization. Query analysis identifies products, intent, protocols and requested specifications.

Graph retrieval traverses checked directed edges up to two hops. For 4098-9734 the two paths pass through 4098-9791 and 4098-9780. The IDNet restriction stays with the sensor. A path describes the observed edges and does not establish a direct sensor-to-relay fact.

Hybrid ranking adds weighted reciprocal ranks using a constant of 60. Graph contributes weight two, vector and keyword one each. Exact SKU matches get a bonus. The ranker reserves supporting evidence for each retained path before filling remaining slots. The [retrieval guide](RETRIEVAL_ENGINE.md) explains the metrics and examples.

### Generation and validation

The context builder limits the evidence budget. The grounding layer binds permissible statements to facts, source aliases and qualifications. Gemini 3.5 Flash-Lite selects and orders approved claim wordings. Local validation checks status, exact text, required claims, source membership and completeness. The server constructs citation coordinates from local records. One regeneration can repair an invalid draft. A second failure returns a sanitized error.

The service treats questions and retrieved text as untrusted. Lexical checks catch obvious instruction overrides. The bounded worker pool limits concurrent calls. Health reports source, graph, index and model readiness separately. Selected excerpts leave the machine during provider calls. The [answer guide](ANSWER_GENERATION.md) and [API reference](API_REFERENCE.md) describe the controls.

### Reviewer interface

Streamlit keeps turns in session state and submits each question independently. The assistant expands citations into verified original pages. Plotly displays returned paths and bounded graph neighborhoods. Retrieval Lab compares four modes without generation. Document Explorer searches extracted records. System Overview reads local build counts and the historical retrieval benchmark. See the [frontend guide](FRONTEND_GUIDE.md).

## Experimental results

The historical 30-question retrieval test measured 98.77% keyword recall and 97.53% graph and hybrid recall at eight. The later 40-question set used 18 development and 22 held-out cases. Its 160 retrieval requests measured evidence coverage. Forty live requests tested ten common questions per mode, including seven answerable questions. The rubric checked required claims, qualifications, abstentions and citations.

| Mode | Milestone 7 Recall@8 | Correct technical answers |
| --- | ---: | ---: |
| Vector | 51.90% | 3/7 |
| Keyword | 95.48% | 4/7 |
| Graph | 85.24% | 6/7 |
| Hybrid | 92.38% | 6/7 |

Keyword found more evidence while graph and hybrid answered more questions completely. The baseline exposed missing temperature scopes and unrelated facts in ambiguity answers. Targeted fixes separated configuration claims and narrowed evidence selection. Six fresh hybrid checks passed. Eight of nine regression calls passed, with the keyword comparison still failing. The [evaluation report](EVALUATION_REPORT.md) contains the denominators and failure breakdown.

## Reliability and remaining work

The final offline suite passed 136 tests with eight integration tests deselected. A fresh project-local temporary directory and Windows access resolved pytest cleanup errors. The final live humidity question passed with page 5, Table 6, row 10. The relay question returned HTTP 502 after validation despite all four retrieval modes finding evidence. The earlier successful relay result remains useful as a reference for the expected evidence.

The next priorities are regression cases for missing source aliases, comparison completeness and combined paths, then independent review on more manuals. Image extraction needs a separate validation method. Provider availability and quota affect live answers. Exact wording checks and lexical filters reduce specific risks but cannot establish general semantic correctness.

The project demonstrates a traceable workflow for one revision. Its strongest evidence is the ability to inspect each relationship and its source even when generation fails. See the [verification ledger](BUILD_STATE.md).
