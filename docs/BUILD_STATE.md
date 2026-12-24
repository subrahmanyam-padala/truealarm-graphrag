# Build state

**24 December 2026 · Milestone 4 complete.** Local retrieval and citation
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
