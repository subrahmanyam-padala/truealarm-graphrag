# Build state

## Milestone 11

The local prototype passed final verification on feature/graphrag-v2. The starting commit was 6c3d124. Main stayed at 1fb6c4f. The [final report](V2_FINAL_REPORT.md) includes the completion checklist, security findings and reproducible commands. The [evaluation report](EVALUATION_REPORT.md) records the before and after measurements.

- Graph and hybrid recovered QA-028, covering 5/5 required paths. Keyword and hybrid each passed the live supervised comparison. A local validated draft for the explicit four-SKU query returned exactly two claims in keyword, graph and hybrid.
- The graph retained 101 entities, 206 facts, 372 nodes and 1,422 relationships. The native index had 64 vectors of dimension 384. All matched the read-only NumPy reference.
- The 40-question hybrid recall rose from 92.38% to 95.24%. The separate 12-question extension gave graph and hybrid 100% recall on 11 evidence questions. Ten live requests yielded 12 supported claims and 20 verified citation entries, with two abstentions and no provider failures.
- Offline tests passed 161/161 in both Python installs. Eight integration tests passed. Two optional Gemini tests were skipped. npm ci, lint, strict types, nine component tests, nine mocked browser checks, live workspace, saved QA replay and production build passed. Streamlit passed the live fallback check.
- Git excludes credentials, source data and generated artifacts. The Python audit has outstanding findings. The local prototype covers one revision and has no production authorization layer.

## Milestone 10 · React and TypeScript workspace

**Verified on feature/graphrag-v2.** The clean starting commit was ad8767e. Main remained at 1fb6c4f. The [React guide](REACT_FRONTEND.md) covers the primary interface on port 5173. Streamlit remains available on 8502. V2 FastAPI on 8001 reported retrieval and QA ready, Neo4j vector search, 64 embeddings and all-MiniLM-L6-v2.

- Added the frontend package and lockfile, generated OpenAPI types, a local Vite proxy, five responsive views, component tests and browser tests. The new read-only routes in app/workspace.py expose the authorized document, hash-checked PDF and graph totals with historical retrieval metrics. The original retrieval pipeline and V1 data were left intact.
- The Python baseline passed 153 tests with ten deselected. With the new document and overview tests, 155 passed with ten deselected and one Starlette TestClient deprecation warning. Lint, strict TypeScript, eight Vitest component tests and the Vite production build passed.
- Nine mocked Playwright checks passed in Chrome, including navigation, outage handling, themes and all five views at 360, 390, 768, 1024, 1440 and 1920 pixels. The separate live browser check passed with a filtered relay graph, four retrieval results, the historical comparison charts and PDF zoom. The Streamlit health endpoint returned ok.
- Six live hybrid requests returned HTTP 200. Four technical answers, one price abstention and one ambiguous SKU response rendered successfully. The relay citation opened page 4 and the viewer advanced to page 5. The heat sensor answer returned six directed paths and the IDNet restriction. The control-unit answer included 4100ES, 4010ES and 4007ES. The ambiguity response kept the two identifiers distinct. All 21 citation entries matched local evidence and the paths matched stored facts. A later browser replay used the six saved responses to verify exact citation labels without further provider calls.
- The power answer included the required 24 VDC and communications supply distinctions, but repeated statements and included an extra unsupervised relay configuration. The UI rendered the backend response verbatim. QA-028 and the historical keyword comparison validation issue remain open.
- Local screenshots and QA results are under frontend/screenshots. Git excludes these files, credentials, the PDF, generated data, dependencies and build outputs. The visible-file scan found no configured secret values. Changes remain unstaged and uncommitted.

The M11 results above supersede these historical findings.

## Milestone 9 final QA acceptance · 2 January 2027

**Accepted on feature/graphrag-v2.** The earlier migration entry describes the initial retrieval-only profile. For final acceptance, the existing Gemini credential was configured in the ignored .env.v2 and the V2 API restarted on port 8001. Health confirmed gemini-3.5-flash-lite, Neo4j, 64 indexed evidence records, retrieval_ready=true and qa_ready=true.

- Four hybrid questions returned HTTP 200 with validated answers. Each used one generation attempt. There were zero provider, rate-limit or claim-validation failures. The unsupported price question returned HTTP 200 with insufficient_evidence, zero claims, zero citations and zero generation attempts.
- Checked 10 claims and 16 citation entries across 12 distinct evidence IDs. The original six-page revision 31 PDF matched the stored SHA-256. Compared the claims with pages 2, 4 and 5, and verified citation IDs, file, document, page, table, row and text against the retrieved evidence and stored records. The live graph matched all 206 planned facts. The [native index guide](NEO4J_VECTOR_INDEX.md) lists the individual results.
- The historical QA-028 configuration path miss and keyword-mode relay comparison validation failure remain open. The live checks used hybrid retrieval.
- Git ignored .env.v2, the PDF, private evaluation records, generated data and model files. The visible-file scan found no configured credential values or private artifact paths. Main remained at 1fb6c4f. No staging, commit, push or merge occurred.

## Milestone 9 ? 2 January 2027

**Native vector migration verified on feature/graphrag-v2.** Started from a clean tree at 0f0ef0d. Main stayed at 1fb6c4f. Pre-migration tests returned 136 passed and eight deselected in 27.78 s. V1 used a local NumPy matrix, local BM25 and a checked Neo4j graph snapshot. V2 uses native vector search with the same encoder, evidence and ranking policy.

- Checked free space before provisioning (C: 8.82 GB, D: 171.80 GB). Created truealarm-v2 with truealarm-v2_v2_data and loopback ports 7475 and 7688. Compose reported healthy. V1 storage and files remain separate. The V2 API and UI use 8001 and 8502.
- Copied validated ingestion records to data/v2. The rules-only build matched every fact and reference but differed on four historical corroboration methods. Restored the validated V1 projection to V2 without external calls. Both saved plans are byte-identical. Verified 101 entities, 206 facts, 372 nodes and 1,422 relationships.
- The first migration reused 64/64 vectors with zero regenerated, skipped, invalid or failed. Write and verification took 741.377 ms. Index initialization took 813.654 ms. The index is ONLINE at 100%, cosine, 384 dimensions. Repeated migration skipped all 64. The comparison verified exact float32 equality by evidence ID.
- The initial top-one probe missed one self-match. Using the configured ten candidates and limiting output to one passed all 64 probes. Five selected integration tests passed with 34 deselected in 38.01 s. The offline suite returned 153 passed and ten deselected in 17.16 s.
- FastAPI health, Swagger, graph and all four retrieval modes returned HTTP 200. The price question returned insufficient evidence. Streamlit health returned 200. AppTest verified System Overview and four retrieval rows in separate sessions after a combined navigation probe failed in the test harness. Live Gemini generation was skipped. V2 has no Gemini key and reports retrieval_ready true and qa_ready false.
- The paired 320-call benchmark recorded zero failures. Both backends had vector recall 51.90%, hybrid recall 92.38% and four of five complete graph paths. Native vector median increased from 37.81 to 65.08 ms and hybrid from 41.48 to 64.83 ms. QA-028 remains a shared configuration path miss. The historical keyword comparison validation limitation remains open.
- Checked Git-visible paths and configured secrets. V2 credentials, PDF, private records and evaluation outputs remain ignored. No staging, commit or push.

See the [migration and rollback guide](NEO4J_VECTOR_INDEX.md) and [paired results](EVALUATION_REPORT.md). The following sections describe the historical V1 build.

## Milestone 8 · 24 December 2026

**Documentation and local verification complete. Submission pending.** The [README](../README.md) is the entry point. Added the [project report](PROJECT_REPORT.md), [setup guide](SETUP_GUIDE.md), [live demo](DEMO_GUIDE.md), [interview guide](INTERVIEW_GUIDE.md) and [submission checklist](SUBMISSION_CHECKLIST.md). Updated the [architecture](ARCHITECTURE.md), [API reference](API_REFERENCE.md), [answer guide](ANSWER_GENERATION.md) and [evaluation report](EVALUATION_REPORT.md). Checked local links, JSON examples and template coverage against Settings. The existing template uses placeholders and the configured generation model.

- Matched the revision 31 PDF digest to the ingestion record. Six pages, nine tables, 43 rows and 21 narrative chunks yielded 64 evidence records. The graph report showed 101 entities, 206 verified facts, 372 nodes and 1,422 relationships. The Gemini Helium extraction run recorded 23 proposals awaiting review, four corroborated and four rejected.
- Reused the existing graph and index. Docker Desktop and the existing Neo4j container started successfully. Compose reported healthy. The setup script confirmed structure, direct dependencies, settings, Gemini 3.5 Flash-Lite and Neo4j connectivity. The first sandboxed model discovery timed out. The authorized rerun succeeded. Pip reported no broken requirements. Index inspection validated 64 vectors of 384 dimensions.
- The offline suite returned **136 passed, eight integration tests deselected in 19.31 seconds** using a fresh project-local temporary directory under .venv. Both evaluation datasets passed offline validation. Fresh checkout, dependency installation and artifact rebuilding remain untested in this pass.
- FastAPI root, health, Swagger, OpenAPI, the SKU graph endpoint and both Streamlit root and health returned HTTP 200. The graph endpoint returned 16 nodes and 22 edges for 4098-9791. All four retrieval modes returned evidence for its supervised relay. Graph retrieval and the Neo4j inspection CLI confirmed both 4098-9734 paths and the IDNet restriction.
- Two live hybrid requests used gemini-3.5-flash-lite. The relay question returned HTTP 502 claim_validation_failed with no citations. The humidity question returned HTTP 200, validation passed, 10% to 95% RH, page 5, Table 6, row 10. Health then reported generation verified and QA ready. The full live benchmark was left at its recorded baseline.
- Verified the saved 30-question historical retrieval metrics and 40-question Milestone 7 records. The latter contain 160 retrieval calls and 40 baseline live calls. Answer accuracy was 3/7 vector, 4/7 keyword and 6/7 each graph and hybrid. The proposed 90% target was missed. Six fresh hybrid checks passed. Eight of nine targeted checks passed. Keyword relay comparison still failed validation.
- Reviewed 19 local screenshots. PDF previews and excerpts remain private. The Git scan covered tracked and untracked visible files and 153 distinct blobs in reachable local history. No configured secret values, common key signatures or restricted file paths matched. Git ignored local credentials, the environment, source PDF, generated data, caches, screenshots and private evaluations. No files were staged, committed or pushed.

The single-datasheet sample, image-only extraction limits, unresolved 2098-9739 and 2098-9737 references, provider availability and intermittent validation failures limit the results. The developer still needs to review and stage the working tree, verify a fresh checkout, commit, push, confirm reviewer access and contact the recruiter. Earlier milestone records follow.

**24 December 2026 · Milestone 7 evaluation complete.** The detailed
[evaluation report](EVALUATION_REPORT.md) records the reviewed 40-question
dataset, comparisons across vector, keyword, graph and hybrid retrieval, live
answer scores, fresh and regression checks, test results and limitations.

## Milestone 7 verification

- Validated 40 manually reviewed revision 31 questions: 18 development and 22
  held-out, with 10 selected for the common live answer sample. Checked gold
  evidence IDs, page numbers, facts, qualifications and directed paths against
  the original PDF and existing graph plan.
- Recorded **160/160 retrieval requests** across four modes and **40/40 live
  requests** at `gemini-3.5-flash-lite`, 10 per mode. Hybrid achieved 94.29%
  Hit@8 and 92.38% Recall@8; keyword achieved 100% Hit@8 and 95.48% Recall@8.
  Graph and hybrid each scored 6/7 answerable cases correct. Baseline live
  records include four HTTP failures and the graph/hybrid ambiguity failure.
- Applied targeted evidence-scope and claim-construction fixes. The six fresh
  hybrid checks scored 6/6, including qualified technical ranges, separate
  relay power details, one correct ambiguity response, one correct abstention
  and the required two-hop path. Eight of nine targeted regression checks
  completed; keyword mode still returned `claim_validation_failed` on the relay
  comparison. No retries were sent after this validation failure.
- The final offline suite passed: **136 passed, 8 integration tests deselected
  in 14.29 seconds**. Pytest used a fresh `.venv`-local temp path. Its cleanup
  required Windows access to that directory; no unrelated system files were
  deleted.
- Root, OpenAPI and health returned HTTP 200 on API ports 8000 and 8001. The
  updated UI's prior browser smoke checks covered assistant citations and PDF
  preview, graph, retrieval lab, overview and document navigation. Git ignored
  `.env`, the original PDF, QA records and generated evaluation artifacts.
  Credentials and restricted source content were not included in tracked
  files. No commit or push was made.

The benchmark covers one datasheet and a small live sample. Vector retrieval
has lower recall than the other modes. Baseline ambiguity handling is still
wrong in graph and hybrid, and keyword comparison generation still has one
validation failure. See the report for exact denominators, scores and
reproduction commands.

**24 December 2026 · Milestone 6 complete.** The [frontend guide](FRONTEND_GUIDE.md)
describes the Streamlit application and its local data sources.

## Milestone 6 verification

- Reused the existing Python 3.12 environment, healthy Neo4j container and
  persisted index. FastAPI on port 8000 reported ready with
  `gemini-3.5-flash-lite`. Streamlit on port 8501 returned `ok` from
  `/_stcore/health`. Installed Plotly 7.3.0 for the UI and Playwright 1.66.1
  for local browser verification. The pip dependency check passed.
- **114 offline tests passed, eight integration tests deselected in 15.36 s.**
  This includes 95 earlier tests and 19 UI tests. Used the project-local
  temporary directory procedure from Milestone 5. Streamlit AppTest caught
  a navigation state write on typed input. The fix passed the suite and
  a fresh browser session. Live checks used the existing HTTP API.
- Chrome at 1340 × 930 and 390 × 844 showed the assistant, responsive
  answer diagrams and navigation. Checked both themes, conversation reset,
  citation expansion, the original page 4 preview and diagnostics controls.
  An isolated frontend pointed at an unused local port displayed the backend
  outage message. The healthy service remained available.
- A live answer linked base 4098-9791 to supervised relay 2098-9737 with
  page 2 and page 4, Table 3, row 5. The 4098-9734 question returned both
  paths through bases 4098-9791 and 4098-9780 and retained the IDNet
  restriction. The price question abstained. The 2098-9739 question
  displayed an ambiguity notice with separate references to Tables 1 and 5.
- The initial graph contained nine nodes and 12 directed facts. Filtering
  to SUPPORTS_RELAY showed two edges. Reviewed node inspection and reset.
  Grouped parallel labels and shortened configuration labels after visual
  inspection. The full canonical IDs remain in the fact details.
- Retrieval Lab returned eight hybrid, eight vector, eight keyword and
  two graph evidence records for the relay question. Graph and hybrid
  each returned one fact and one path. The comparison uses only /retrieve.
  Checked the saved benchmark, development and held-out controls, grouped
  recall and precision bars, document page preview and SKU search.
- Local build records displayed six pages, nine tables, 64 evidence chunks,
  384 dimensions, 101 entities, 206 verified facts, 372 nodes and 1,422
  relationships. Health and local build counts use separate sources.
- Actual screenshots are private under `docs/screenshots/`. Git ignored
  screenshots, the source PDF, local settings, generated records and
  evaluation artifacts. A scan of 109 readable Git-visible files found no
  matches for either configured secret. No files were staged or committed.

The graph can become crowded at high limits. The answer response provides
cited evidence counts only. The benchmark describes retrieval on a single
datasheet. For Milestone 7, use fresh reviewed questions to measure answer
correctness, evidence support, qualifications and abstention across modes.

## Milestone 4 historical record

Local retrieval and citation
construction are implemented and tested. See the [retrieval guide](RETRIEVAL_ENGINE.md)
for the full comparison, example paths, settings and reproduction commands.

## Milestone 4 verification

- Reused the existing Python 3.12.7 virtual environment and the completed
  revision 31 ingestion. Validated the live Neo4j projection against the
  existing graph plan before implementation. The read transaction returned
  all 101 entities and 206 verified facts with identical provenance. No
  graph rebuild, proposal promotion or source edit was required. The
  unresolved SKU discrepancy remains open.
- Installed Sentence Transformers 5.7.0, Transformers 4.57.6, PyTorch
  2.16.0 and Hugging Face Hub 0.36.2. The active NumPy version is 2.5.5.
  The alternate Python 3.11 dependency pin was not exercised. The setup
  check with Neo4j and pip dependency check passed.
- Pinned sentence-transformers/all-MiniLM-L6-v2 at commit
  `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The first cache download
  hit Windows symlink error 1314. Retried with regular files on D:.
  The safetensors SHA-256 matched the model repository. The interrupted
  cache remains ignored and unused. CPU encoding in batches of 16
  generated **64 distinct normalized vectors of 384 float32 values**.
  Reopening and inspecting the saved generation succeeded. A repeat build
  generated zero vectors and reused 64. The integration check independently
  re-encoded the inputs and compared the stored matrix.
- Exercised the vector, keyword, graph and hybrid CLIs. The supervised
  relay query for 4098-9791 retrieved the verified edge to 2098-9737
  with source evidence on pages 2 and 4. The live path test confirmed
  both directed sensor-to-base-to-supervised-relay paths from 4098-9734.
- Measured 30 reviewed cases across all four modes. Graph and hybrid
  both reached 100% Hit@8, 97.53% Recall@8 and MRR 1.0000.
  Keyword recall was 98.77%. Vector recall was 61.73%. Graph and hybrid
  preserved 19/19 qualification groups, both complete path sets and all
  three unsupported cases. The full tables separate retrieval of source
  text from recovery of verified facts. This is a small retrieval benchmark.
- **87 offline and 7 integration tests passed**, including the 55 prior
  tests. The final offline run took 9.02 s. Development tests surfaced
  missing optional metadata, unsupported seed-only matches and a fixture
  with an unclassified relay. Corrected the handling and supplied a
  classification row in the fixture. The first integration run passed six
  checks and encountered HTTP 503 on the existing Gemini smoke test.
  The complete retry passed seven in 191.48 s. The two new integration
  flags are RUN_EMBEDDING_TESTS and RUN_RETRIEVAL_TESTS.
- The source, local model cache, vector data, graph files and expanded
  evaluation JSON are ignored. Git-visible files and generated text
  were checked for credential matches. No changes were staged or committed.

### Next milestone

After approval, use the bounded context for cited generation. Require
fact-to-evidence checks, explicit abstention on missing support, and review
of conflicted identifiers. Keep answer evaluation for Milestone 7.

## Milestone 3 verification

Built and verified the local
Neo4j Community 5.26.35 graph from the existing revision 31 ingestion.
The [README](../README.md) contains the PowerShell commands. See the
[graph schema](KNOWLEDGE_GRAPH_SCHEMA.md) for identifiers, edge directions,
source references and Browser examples.

- Reused the existing Python 3.12 environment and installed
  `google-genai==2.34.0` after checking binary dependency resolution.
  `pip check` and `scripts/verify_setup.py --neo4j` passed.
- Started the existing Compose container with its original volume. The
  initial database had no nodes or constraints. Authenticated Bolt access
  and the local Browser both worked. The unique identifier constraint
  and four secondary indexes are online. The earlier container startup
  blocker is resolved.
- Rechecked the PDF SHA-256 and all six pages of raw text against the
  ingestion records. Validated the artifact hashes and all 64 evidence
  records, comprising 21 narrative chunks and 43 table rows.
- The rules-only dry run validated 101 unique domain entities and 206
  technical assertions in 0.255 seconds. The extractor recorded 226
  repeated entity registrations. These are reused identities, including
  multiple mentions and shared properties.
- The live Gemini account list matched the configured display name to
  `gemini-helium`. The initial synthetic request exhausted its retries
  with HTTP 503. A later probe succeeded. Five generation attempts
  including retries processed 10 selected excerpts. The other 54 records
  were processed locally. All 31 proposals are retained in the report.
  Four agreed with rule-derived facts, four lacked the required product
  grounding and were rejected, and 23 await review. Model-only proposals
  created no verified edges.
- Hybrid CLI runs reused all 10 successful cached entries with zero
  generation requests. Each still checked model availability. The first
  build took 1.463 s for extraction and 14.057 s for the database. The
  repeat took 1.383 s and 12.203 s respectively.
- Both builds yielded **372 nodes and 1,422 relationships**. A deterministic
  snapshot of node labels, relationship endpoints, types and all properties
  had the same SHA-256 on both runs. A second audit compared all stored
  properties with the validated plan and found no duplicate identifiers.
  All 206 facts had a subject, an object and a path to document evidence
  through 256 support links. All nine CLI inspection views ran successfully.

| Node label | Count | Node label | Count |
| --- | ---: | --- | ---: |
| Document | 1 | Evidence | 64 |
| Product | 19 | ControlUnit | 10 |
| Protocol | 2 | Specification | 42 |
| Configuration | 19 | Certification | 9 |
| Fact | 206 | Total | 372 |

| Relationship | Count | Relationship | Count |
| --- | ---: | --- | ---: |
| COMPATIBLE_WITH | 61 | NOT_COMPATIBLE_WITH | 2 |
| SUPPORTS_RELAY | 7 | USES_PROTOCOL | 6 |
| HAS_SPECIFICATION | 73 | HAS_ACCESSORY | 12 |
| HAS_CERTIFICATION | 15 | HAS_CONFIGURATION | 15 |
| INCLUDES_PRODUCT | 15 | MENTIONED_IN | 278 |
| HAS_SUBJECT | 206 | HAS_OBJECT | 206 |
| SUPPORTED_BY | 256 | EXTRACTED_FROM | 270 |

### Source and multi-hop checks

- The page 3 additional set point belongs to 4098-9734. Page 4 limits
  that sensor to IDNet on 4100ES, 4010ES and 4007ES. This restriction
  stays attached to the relevant selections and panel configuration.
- The page 2 transmission interval and page 5 humidity range were
  traced to four seconds and 10% to 95% RH respectively. Operating
  temperature qualifications remain separate from storage limits.
- Pages 2 and 4 support both explicit exclusions of the 2120 CDT.
  Page 2 and Tables 7 and 8 scope external power to the four-wire
  4098-9791 and 2098-9737 combination. The two-wire 4098-9780 and
  4098-9860 pair uses communications power. The unsupervised relay
  requirements remain separate under Table 9.
- The inspection query returned 12 sensor-to-base-to-supervised-relay
  paths. Neo4j Browser displayed the two paths starting at 4098-9734,
  with five products and four relationships. These are joined source
  statements and confer no new transitive compatibility.
- One unresolved discrepancy remains. The mounting example 2098-9739
  and selection identifier 2098-9737 are separate products. The former
  has its own mention and no verified technical relationship.
  The three image warnings and sparse page 6 warning also remain recorded.
  No image-only properties were inferred.

### Final test record and limitations

- `python -m pytest -q --tb=short -m "not integration"` passed 50 tests
  with 5 deselected in 10.30 s. An earlier offline failure identified
  inconsistent synthetic evidence, which was corrected and retested.
- With all four opt-in switches enabled,
  `python -m pytest -q --tb=short -m integration` passed 5 tests with
  50 deselected in 22.86 s. The checks cover PDF ingestion, actual
  source assertions, authenticated Neo4j, stored graph projections and
  paths, and real Gemini structured output with a synthetic example.
- The ignored `data/graph/` directory holds the private projection,
  build reports, cache and Browser screenshot. The report covers the
  latest CLI run. The initial uncached attempt count was measured separately.
  No model secrets or source-derived files are staged.
- Rules target this datasheet structure. Technical verification means
  support in the supplied revision. Other documents and new extraction
  policies require review. Use one writer per document and avoid
  changing rule versions on an existing graph without a migration plan.

### Milestone 3 handoff

Milestone 3 ended with graph verification. The retrieval work is recorded above.

## Milestone 2 verification

The input was `data/raw/1-S4098-0019.pdf`, revision 31, dated 06/2023.
Its SHA-256 digest remained
`0899960d60a7b1b7f82ca0f6ca1937d3f8a539ba22455deb653b3c5c3d76f2b1`.
The output directory under `data/processed/` uses `doc_` followed by that digest.

- Installed PyMuPDF 1.28.2 and pdfplumber 0.11.11 in the existing Python
  3.12.7 environment after binary dependency resolution. Both
  `python -m pip check` and `python scripts/verify_setup.py` passed.
- Added validated records, read-only PDF validation, page layout parsing,
  table reconstruction, evidence chunking, verified publication and a CLI.
  The [architecture](ARCHITECTURE.md) describes their responsibilities.
- Extracted 17,967 raw characters and 10,768 cleaned narrative characters
  across six pages. The ten grids form nine logical tables. The 64 evidence
  records comprise 21 narrative chunks and 43 table rows. Each record carries
  a page, stable identifier and bounding boxes.
- The default CLI completed in 1.758 s and a repeat with explicit paths in
  1.806 s. All seven artifact hashes matched byte for byte. Timing is external
  to the output. The original PDF hash matched before and after ingestion.
- Git ignores the source, derived records, private settings and virtual
  environment. No generated source content or credentials were staged.

| Page | Raw characters | Narrative chunks | Row chunks |
| --- | ---: | ---: | ---: |
| 1 | 5,191 | 6 | 0 |
| 2 | 3,050 | 10 | 4 |
| 3 | 3,787 | 4 | 2 |
| 4 | 3,713 | 1 | 23 |
| 5 | 1,539 | 0 | 14 |
| 6 | 687 | 0 | 0 |

### Table verification

Reviewed rendered images of all six pages, including row boundaries,
qualifications, repeated headings and shared cells. An independent comparison
against PyMuPDF character centers matched all 110 distinct data cells and
29 printed header cells after normalizing whitespace and superscript 2.
The counts below exclude captions, column headings and full-width notes.

| Table | Page | Rows | Visual checks |
| --- | --- | ---: | --- |
| 1. Mounting reference | 2 | 4 | Both supervised relay examples stay together. One identifier needs review. |
| 2. Rated spacing | 3 | 2 | Shared FM spacing and the temperature-specific qualification are retained. |
| 3. Sensor bases | 4 | 8 | Separate compatibility lines inherit only the cells spanning their row, including restriction text. |
| 4. Sensors | 4 | 5 | Shared compatibility and mounting columns, plus a model-specific IDNet note. |
| 5. Accessories | 4 | 5 | Separate relay and base pairs share one mounting instruction. |
| 6. General specifications | 4–5 | 12 | Five rows followed by seven. The repeated header is excluded and the three temperature qualifiers retain distinct ratings. |
| 7. Four-wire supervised relay | 5 | 3 | Current units and contact-rating note preserved. |
| 8. Two-wire supervised relay | 5 | 1 | Power source retained under its own product title. |
| 9. Unsupervised relay | 5 | 3 | Voltage and currents retained separately from Tables 7 and 8. |

### Test results

- Baseline before implementation was 17 passing offline tests.
- Final `python -m pytest -q -m "not integration"` passed 32 tests with
  2 deselected in 3.69 s. This includes the existing tests and synthetic
  PDF coverage for invalid input, password protection, reading order,
  Unicode, merging, note handling, chunk boundaries and failed publication.
- With `RUN_PDF_TESTS=1`, `python -m pytest -q -m integration tests/test_ingestion_pipeline.py`
  passed 1 test with 4 deselected in 5.90 s. The live Neo4j test was excluded.
  A Windows sandbox restriction on pytest temporary directories required
  running the file-based tests with access to the temporary folder on D:.
- All six requested checks passed. The transmission interval is in page 2
  narrative, the additional high-temperature set point is in page 3 narrative,
  and the IDNet restriction is scoped to Table 4 row 5. The relay/base pairs
  appear on page 4 in Tables 3 and 5. The humidity range is in Table 6 row 10
  on page 5. These checks are assertions in the opt-in test.

### Warnings and limitations

Five warnings were recorded. Pages 1, 2 and 3 each contain embedded images.
The pipeline records six image rectangles and keeps available captions. Text
inside images, including mounting diagram dimensions, needs visual review.
Page 6 contains only the running title, legal text and footer. Its raw text
is retained and the sparse-page warning is expected. The fifth warning marks
a unique relay example in Table 1. The printed 2098-9739 differs from
2098-9737 elsewhere. Both remain as printed. No grid was unmatched or
flagged as ambiguous in this run.

The parser targets text-layer PDFs with one or two columns and numbered,
ruled tables. Other layouts and new revisions require review. Chunk sizes
are estimates. Short sections stay independent to avoid mixing products.
The [README](../README.md) includes reproduction commands.

## Milestone 1 historical record

### Completed work

- Inspected the empty workspace, initialized Git on `main` and created the
  package layout, local environment, configuration template and VS Code settings.
- Copied the provided PDF to the ignored raw directory without extracting
  content. The original remains at `D:\1-S4098-0019.pdf`.
- Added typed settings, a FastAPI lifespan, JSON application logging, Swagger,
  public response models and a Streamlit status page.
- Added Neo4j Community Compose configuration, a driver manager, offline
  tests, a live integration test and a setup verifier.
- Documented the current and planned architecture in [ARCHITECTURE.md](ARCHITECTURE.md).
  No Git commit, remote or push was made.

### Verification record

| Check | Actual result |
| --- | --- |
| Runtime | Python launcher listed 3.10 and 3.13. Created `.venv` with Anaconda Python 3.12.7 on Windows. |
| Resolution and installation | First dry run exhausted C: space. Redirected pip temporary files and cache to D:. Binary-only dry run succeeded before installation. Pinned eight direct dependencies. `python -m pip check` reported no broken requirements. |
| Layout and settings | `python scripts/verify_setup.py` passed all required path, direct dependency and settings checks. |
| Offline suite | `python -m pytest -q -m "not integration"` passed 17 tests with 1 live test deselected. The default run passed 17 with 1 skipped in 2.80 s. No database or Gemini API key required. |
| Live suite | With `RUN_NEO4J_TESTS=1` and the test URI set, `python -m pytest -q --tb=short` passed all 18 tests in 6.22 s after a database restart. |
| Neo4j | Used the checksum-verified [Community 5.26.35 Windows distribution](https://neo4j.com/deployment-center/) on D: with Java 21, authentication and `bolt://127.0.0.1:17687`. The first cold query exceeded 2 s, confirmed in the server log. A retry succeeded. Increased the transaction timeout to 6 s and repeated the full suite after restarting Neo4j. |
| API | Started `python -m app.main` on loopback. Verified HTTP 200 at `/`, `/docs` and `/health` with the database online. Stopped Neo4j and observed HTTP 503 at `/health` with `application=available` and `neo4j=unavailable`. Root and docs still returned HTTP 200. Observed JSON application logs and graceful shutdown. |
| Streamlit | Started the server on loopback port 8501. Root and `/_stcore/health` returned HTTP 200. Streamlit AppTest rendered the title, backend available and Neo4j connected. The sandbox denied cleanup of an AppTest temp directory at interpreter exit. |
| Compose | Docker 29.7.2 and Compose v5.4.0 detected. `docker compose config --quiet` passed. Checked loopback bindings and [official image tag](https://hub.docker.com/_/neo4j). Stopped the image pull due to C: capacity. Container startup, in-container health check and persistence across restarts remain unverified. |
| Git and credentials | Verified exclusions for the PDF, local settings, environment, keys and generated files. Scanned all 30 Git-visible files for the generated password, common key formats and embedded credentials. No matches. |

### Decisions and local state

The API exposes separate liveness and readiness behavior. Its synchronous
probe checks access to the configured database with a read-only constant
query. Each process owns one driver and closes it on shutdown. No model SDK,
PDF parser or embedding dependencies were installed.

The Python servers and temporary database were stopped. The Windows test
distribution was removed after verification. Docker Desktop returned to its
original stopped state, also stopping one unrelated container that was
running after Desktop started. No Docker data was deleted. The generated
local password remains in the ignored `.env` for first Compose startup.
The default Bolt port is still 7687.

### Historical Docker verification issue (resolved in Milestone 3)

C: ran out of space during Milestone 1. At the start of Milestone 2 it had
about 17.5 GB free. Docker was outside this milestone's scope and was not
retested. Check capacity before running the optional deployment steps.

```powershell
Get-PSDrive -Name C,D | Select-Object Name,Free
```

With sufficient space, run from the project root. Ensure ports 7474 and 7687
are available.

```powershell
Set-Location D:\truealarm-graphrag
docker desktop start
docker compose config --quiet
docker compose up -d --wait --wait-timeout 180 neo4j
docker compose ps
.\.venv\Scripts\python.exe scripts\verify_setup.py --neo4j
$env:RUN_NEO4J_TESTS = "1"
try { .\.venv\Scripts\python.exe -m pytest -q }
finally { Remove-Item Env:RUN_NEO4J_TESTS }
```

The [README](../README.md) contains the application startup commands.


## Milestone 5 implementation and verification

**24 December 2026.** Implemented the bounded Gemini QA service and FastAPI
routes over the existing private PDF, 64-record vector index and validated
Neo4j graph.

- `POST /ask` uses M4 retrieval and only allows Gemini to select complete
  wordings bound to verified facts and retrieved source aliases. It validates
  required claims, source mappings and citation metadata locally. Failed
  validation allows one regeneration. Prompt injection is rejected before
  retrieval or generation.
- `POST /retrieve` supports all four M4 modes without Gemini. `GET /graph`
  returns a bounded verified subgraph. `GET /health` checks the source, index,
  encoder, live Neo4j inventory and Gemini model discovery without generating
  text.
- The configured `gemini-helium` model was discovered, but repeated provider
  HTTP 429 responses blocked live answer verification. The account list also
  exposed `gemini-3.5-flash-lite`; a real structured answer completed with
  that model and passed claim and citation validation. The active `.env` uses
  it. A later attempt to repeat the 12 cases encountered connection failures
  during startup and HTTP 503 after model discovery timed out.
- A 12-case live API sweep returned HTTP 200 for every request. It exercised
  temperature, protocol restriction, supervised relay support, incompatibility,
  humidity, transmission interval, two-hop paths, configuration power,
  missing price, identifier ambiguity and prompt injection. The first sweep
  exposed a mistyped SKU, excessive comparison detail and a malformed
  qualifier character. The correct SKU was confirmed against the local graph;
  grounding now combines the two requested power facts into one answer and
  sources protocol qualifications from their cited lines.
- Direct local graph checks confirmed both multi-hop paths. The final
  acceptance run below covers the three outstanding live cases.
- The API returned safe abstentions for unsupported price and prompt-override
  queries. The unresolved 2098-9739/2098-9737 identifiers were disclosed as
  separate source mentions. Citations carry the retrieved page and table
  metadata, with validation marked passed on successful answers.
- Generated live case records and SDK data are ignored. No graph or index
  rebuild, Git staging, commit or push was performed.

### Milestone 5 final acceptance

**24 December 2026.** All three outstanding cases returned validated answers
on `gemini-3.5-flash-lite`. The full offline suite passed. The checks used
fresh FastAPI instances with the application lifespan, real Neo4j, the
persisted vector index and live Gemini requests through `POST /ask` in hybrid
mode. The sandboxed model discovery timed out. With network access, discovery
succeeded and the health endpoint reported QA ready. The acceptance run set
provider retries to zero for the test process and allowed one regeneration
per request for invalid output. No HTTP 429 occurred in this run.

| Case | Verified answer and citation | Total time | Input / output tokens |
| --- | --- | ---: | ---: |
| 2. Control units | 4098-9734 supports only IDNet on 4100ES, 4010ES and 4007ES. Page 4, Table 4, row 5 and its footnote. | 4,887.754 ms | 484 / 99 |
| 9. Supervised relay power | 4098-9791 with 2098-9737 requires a separate 24 VDC supply. 4098-9780 with 4098-9860 needs no separate power. Page 2, supervised relay bases. | 2,202.818 ms | 492 / 122 |
| 3. Corrected relay SKU | Base 4098-9791 supports supervised relay 2098-9737. Page 2 and page 4, Table 3, row 5. | 2,540.208 ms | 1,291 / 136 |

The first request for case 3 returned HTTP 502 `claim_validation_failed`
after one regeneration, with empty claims and citations. One diagnostic
retry rejected a draft that listed only one of the two required sources.
The single regeneration supplied both and passed. The table reports the
successful request, including its regeneration. The original failure took
3,183.356 ms and used 1,291 input and 102 output tokens. The two private
response records are `data/qa/m5-acceptance.json` and `data/qa/m5-relay-retry.json`.

The PDF SHA-256 matched the ingestion record. All four returned citations
matched the stored evidence IDs, document, file, pages, tables and rows.
Visual review of pages 2, 4 and 5 confirmed the claims. The power answer
cites page 2 and covers separate supply requirements. Page 5 independently
confirms the 18–32 VDC coil range, nominal 24 VDC, in Table 7 and power
from communications in Table 8. Those details are absent from the answer.
The relay answer covers relay support. The separate 2120 CDT exclusion is
printed alongside the base on pages 2 and 4.

**Offline suite.** Windows denied access to pytest's private subdirectory
in the sandbox even with a fresh project-local path. Running with access
to that directory resolved the error. The following PowerShell commands
produced **95 passed, 8 integration tests deselected in 5.73 seconds**.

```powershell
$qaTemp = New-Item -ItemType Directory -Path (Join-Path (Resolve-Path .venv).Path ("qa-" + [guid]::NewGuid().ToString("N")))
$env:TEMP = $qaTemp.FullName
$env:TMP = $qaTemp.FullName
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe -m pytest -q --tb=short -m "not integration" --basetemp (Join-Path $qaTemp.FullName 'suite')
```

**API and Git checks.** Root, Swagger, OpenAPI, health and the SKU-filtered
graph returned HTTP 200. The graph respected the requested five nodes and
four edges. All four retrieval modes returned `evidence_found`. An empty
question and a graph limit of 101 returned HTTP 422. Git ignored the local
settings, PDF, derived data, QA responses and page renders. A scan of 99
readable Git-visible files found neither configured secret value. Git
reported an access warning for the old `.pytest_tmp/milestone5/` directory.
No files were staged.

Known limitations include lexical injection detection, whole-wording matching
in place of general semantic entailment, a single source document, intermittent
provider availability and occasional incomplete citation selections. The full design and endpoint contract are in
[ANSWER_GENERATION.md](ANSWER_GENERATION.md) and [API_REFERENCE.md](API_REFERENCE.md).

### Milestone 6 recommendation

Build a stateless frontend over `/ask`, `/retrieve`, `/graph` and
`/health`. Make ambiguity, abstention, qualifications and citations
visible, and display only graph paths returned by the verified API.
