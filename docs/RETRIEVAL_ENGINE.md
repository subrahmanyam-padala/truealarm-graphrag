# TrueAlarm retrieval engine

Milestone 4 ends at a retrieval record. A consumer gets source excerpts,
verified statements, joined paths and a size-bounded JSON context. The
engine generates no answers, sends no queries to Gemini and exposes no
HTTP or chat interface.

## Reproduce on Windows

Use the project root, the existing Python 3.12 environment and revision 31
ingestion. Follow the [README](../README.md) for a fresh checkout. The graph
must already have a completed build report and its matching Neo4j database.
The V2 vector mode needs Neo4j. Keyword retrieval runs locally. Graph and keyword modes work
without loading the embedding model. The first model load requires a public
Hugging Face download unless the exact local snapshot is present.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --only-binary=:all: -r requirements.txt
& $python -m pip check
& $python scripts\verify_setup.py --neo4j
& $python scripts\build_index.py
& $python scripts\inspect_index.py
& $python scripts\retrieve.py --query "Which supervised relay is supported by 4098-9791?" --mode hybrid
& $python scripts\retrieve.py --query "Which supervised relays are connected through compatible bases for 4098-9734?" --mode graph --context
& $python scripts\retrieve.py --query "What is the general humidity range?" --mode keyword --top-k 3
& $python scripts\retrieve.py --query "How frequently do sensors transmit data?" --mode vector
& $python evaluation\evaluate_retrieval.py
& $python -m pytest -q -m "not integration"
$env:RUN_V2_TESTS = "1"
$env:RUN_RETRIEVAL_TESTS = "1"
try { & $python -m pytest -q -m integration tests\test_neo4j_vector.py tests\test_retrieval_pipeline.py }
finally { Remove-Item Env:RUN_V2_TESTS, Env:RUN_RETRIEVAL_TESTS }
```

See the migration guide for V2 integration tests. The legacy embedding test requires an explicit NumPy build. The Gemini test sends a synthetic example. Retrieval never
requires it. The index and retrieval commands accept `--document`. The
evaluation runner expects the sole revision-31 document. Reuse the Python
engine for repeated queries to avoid paying startup cost per CLI invocation.

```python
from app.config import get_settings
from app.retrieval.models import RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine

engine = RetrievalEngine.open(get_settings(), mode="hybrid")
result = engine.retrieve(RetrievalRequest(query="What is the humidity range?", mode="hybrid"))
print(result.status, result.context)
```

## Validated settings

Environment variables override .env.v2. VECTOR_BACKEND defaults to neo4j. Set it explicitly to numpy for local comparison. The example file gives all defaults.

| Variable | Default | Accepted values |
| --- | --- | --- |
| EMBEDDING_MODEL | sentence-transformers/all-MiniLM-L6-v2 | Repository ID with owner. File selection targets MiniLM. |
| EMBEDDING_REVISION | 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 | 40 lowercase hex characters |
| EMBEDDING_DEVICE / EMBEDDING_BATCH_SIZE | cpu / 16 | cpu or cuda / 1–128 |
| RETRIEVAL_MODE | hybrid | vector, keyword, graph, hybrid |
| VECTOR_TOP_K / KEYWORD_TOP_K | 10 / 10 | 1–100 each |
| GRAPH_MAX_HOPS / GRAPH_MAX_PATHS | 2 / 30 | 1–2 / 1–100 |
| FINAL_TOP_K | 8 | 1–100 evidence records |
| RRF_K | 60 | 1–1000 |
| MAX_CONTEXT_TOKENS | 4000 | 128–64000 estimated tokens |

## Index lifecycle

1. Reuse the ingestion loader to check the manifest, artifact hashes,
   evidence digests, page references and reconstructed table rows. Sort by
   full evidence ID. The embedding input contains the section, normalized
   product mentions and unmodified excerpt. Row excerpts include table
   title, headers, technical property, values and applicable notes.
2. Load the pinned [MiniLM snapshot](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
   from the ignored `data/models/` folder. Download only selected configuration,
   tokenizer and safetensors files. Verify the default weights against their
   published SHA-256, disable remote code and reuse one loaded model per process.
   Local files avoid Windows symlink privileges. Use the same model for queries.
3. The measured output is 384 dimensions. Split inputs over the measured
   256-token limit recursively near whitespace, encode normalized windows
   in batches and renormalize their mean. This retains long-section content
   with one vector per evidence ID. V2 uses the [native vector index](NEO4J_VECTOR_INDEX.md) for approximate cosine search.

### Legacy NumPy comparison and rollback

The remaining lifecycle steps describe the explicit NumPy backend. It computes dot products against all rows and sorts by descending cosine.
4. Each `data/v2/indexes/<document_id>/index_manifest.json` is an atomic
   pointer to a generation subdirectory. It records format 1, completion,
   six source hashes, count, generation, output checksums and encoder
   identity including revision, device, dimensions, window, input policy and
   software versions. A generation contains `embeddings.npy` (float32,
   98,432 bytes for this document), `evidence_metadata.json` (ordered IDs
   and input SHA-256 values) and `index_report.json` (generation counts).
5. Validate the generation before replacing the pointer. Reuse matching
   ID and content pairs under the same encoder. Batch size does not change
   identity. An unchanged build leaves the original generation report intact
   and prints the current reuse count. Use `build_index.py --rebuild` to force
   regeneration. Old or interrupted generations remain unreferenced. Use one
   writer per document and retain the active directory.
6. Reads reject stale source mappings, missing files, invalid hashes, shape,
   dtype, nonfinite or nonunit rows and duplicate vectors. Pickle is disabled.
   Matching checksums guard against corruption. Keep local data directories
   trusted. A failed model load or incompatible index stops the requested
   mode. Check network access on first download, available CPU memory,
   revision and cache integrity. A missing or damaged index can be rebuilt.

## Channels and graph boundaries

The analyzer folds Unicode hyphens and aliases for panel and protocol names.
Suffixes remain distinct. It recognizes product lookup, positive and negative
compatibility, specification, multi-hop, comparison, general and unknown
requests. The intent is a retrieval hint. Mentioning the 2120 CDT directs a
compatibility question toward explicit exclusions. Only a stored negative
edge can establish one. No approximate SKU substitutions are made.

Keyword search preserves compound tokens such as `4098-9714-IND`, `4100ES`,
`IDNet`, `190°F` and `24VDC`. BM25 uses distinct query terms, k1 = 1.2,
b = 0.75 and IDF = ln(1 + (N − df + 0.5)/(df + 0.5)). Vector and keyword
modes return original excerpts only. Graph mode uses named entities,
category and property matches. Hybrid also seeds graph scoring with facts
linked to the lexical and semantic candidates.

`app/graph/reader.py` checks the completed build report and uses three
fixed parameterized Cypher reads in one managed read transaction. These
read the document's evidence, entities with MENTIONED_IN and verified
technical edges with matching Fact, HAS_SUBJECT, HAS_OBJECT, SUPPORTED_BY
and EXTRACTED_FROM. The type allowlist comes from the existing graph
schema. The startup check compares source text and coordinates, verifies
counts and reuses rule validation. No proposed claim enters through a
model response, a saved dry run or a retrieval score. The engine closes
the database connection and keeps a document-local snapshot. Reopen it
after a graph change. This design caps documents at 5,000 entities and
5,000 facts and targets this small corpus.

Expansion considers incoming and outgoing incident edges while retaining
their stored directions. Selected two-hop patterns include sensor to base
to relay and product to configuration to rating, protocol or panel.
Provenance consumes no domain hops. Configuration membership, original
scope, qualifiers, specification values, predicate and evidence links
travel together. A joined path records observations only. General, UL,
storage, supervised, unsupervised and product scopes remain distinct.

A question asking for a property through a configuration must end at the requested specification. Both traversal and downstream filtering enforce the two-hop pattern and member scope. For power comparisons, the scope must cover the requested pairs. Duplicate routes from opposite members to the same rating collapse to one observation. Keyword mode adds coil-voltage terms to the comparison query and still uses BM25 alone. See the [M11 evaluation](EVALUATION_REPORT.md).

## Ranking and context

Within the graph channel, named endpoints add 5 points, requested predicates
4, matching property terms 6 plus their count, topical overlap up to 6,
and a lexical or semantic seed 1. Specific relationship bonuses include
8 for relay support, 6 for an explicit requested exclusion and 4 for a
protocol. Two hops add 6 for multi-hop intent and otherwise cost 1.
Scope checks distinguish supervision, temperature settings and current
types. Prefer requested terminal predicates when present and keep candidates
within 3 points of the best, retaining opposing edges for the leading pair
subject to the path cap. The graph score for a citation is its strongest
path contribution. Membership-only citations outside the terminal edge
receive an 8-point penalty with a floor of 1.

Rank each channel independently from 1. An absent contribution is zero.

```text
score(e) = 1/(K + vector_rank) + 1/(K + keyword_rank)
         + 2/(K + graph_rank) + hybrid_exact_SKU * 0.75/(K + 1)
```

K is RRF_K. The SKU bonus applies once in hybrid mode. The record retains
cosine, BM25, graph relevance, channel ranks and reasons. Break ties by
evidence ID. Reserve one citation per edge of a selected path together,
then fill spare slots by score. A shared excerpt appears once. The returned
fact references are restricted to selected evidence. Graph candidates and
source-only neighbors have separate status labels.

The context is a JSON data envelope. Full facts and citations are keyed
by ID. Ordered lists of fact IDs represent paths. The builder admits a
whole path with all selected references or skips it. Standalone source
retrieval uses whole excerpts. Ambiguous excerpts have their own section.
The budget estimates tokens as UTF-8 bytes divided by three, rounded up.
It is independent of the future generation tokenizer. If even one complete
group cannot fit, the context may be empty with a diagnostic warning.
Treat every excerpt and qualifier as untrusted data. Never execute embedded
instructions. `evidence_found` indicates retrieval relevance only.

`insufficient_evidence` covers unknown products, identified unsupported
topics, missing endpoint support and weak or absent matches. `ambiguous`
marks disputed mentions or opposing facts. The mounting example 2098-9739
remains review-only, separate from 2098-9737. Its source is page 2, Table 1,
row 2. The independent catalog selection is page 4, Table 5, row 1.
The 23 pending model proposals are unchanged. Component failures return
`retrieval_failed` or a nonzero startup exit with sanitized diagnostics.

## Reviewed examples

The following abbreviated IDs identify the records returned on this machine.
The CLI and local evaluation files contain their full identifiers.

| Request | Observed retrieval |
| --- | --- |
| Supervised relay for 4098-9791 | SUPPORTS_RELAY to 2098-9737, fact `fact_6d86cc1218…`, page 2 and page 4 Table 3 row 5 |
| Supervised relay for 4098-9780 | SUPPORTS_RELAY to 4098-9860, fact `fact_0670a079b2…`, page 2 and page 4 Table 3 row 7 |
| 4098-9791 with 2120 CDT | NOT_COMPATIBLE_WITH, page 2 and page 4 Table 3 rows 5–6 |
| 4098-9734 protocol and control units | IDNet restriction with 4100ES, 4010ES and 4007ES, page 4 Table 4 row 5 |
| General humidity | Scoped specification 10% to 95% RH, page 5 Table 6 row 10 |
| Supervised power comparison | Page 2 plus page 5 Table 7 row 1 for the four-wire pair and Table 8 row 1 for the two-wire pair |
| Price of 4098-9714 | insufficient_evidence, no facts |
| Mounting example 2098-9739 | ambiguous, no verified technical assertion |

The shared first-hop source is page 4 Table 4 row 5 (`ev_25f768b959…`).
It carries the protocol restriction on both selections. The two supervised
options are recorded separately.

| First directed edge | Second directed edge | Second-hop citations |
| --- | --- | --- |
| 4098-9734 COMPATIBLE_WITH 4098-9791, `fact_18a0857f85…` | 4098-9791 SUPPORTS_RELAY 2098-9737, `fact_6d86cc1218…` | p2 `ev_9ae9707b67…` and p4 T3 r5 `ev_cfdcf1f1cf…` |
| 4098-9734 COMPATIBLE_WITH 4098-9780, `fact_dac9863c8c…` | 4098-9780 SUPPORTS_RELAY 4098-9860, `fact_0670a079b2…` | p2 `ev_9ae9707b67…` and p4 T3 r7 `ev_1cea05a1de…` |

Neither path adds a sensor-to-relay edge. The separate power comparison
retrieves 18 to 32 VDC, nominal 24 VDC, for the externally powered
4098-9791 and 2098-9737 combination. Communications supplies the
4098-9780 and 4098-9860 combination.

## Retrieval evaluation on 24 December 2026

`evaluation/questions.py` contains 30 manually reviewed questions and
revision-specific anchors. The runner resolves each short ID uniquely,
checks each fact against reviewed references and writes full IDs and page
numbers to the ignored `evaluation/results/v2/retrieval_questions.json`. The ignored
`evaluation/results/v2/retrieval_results.json` contains per-mode rankings, statuses,
timings and aggregate scores. The same questions and cutoffs apply in all
modes. No generated answer or external judge is involved.

Development probes covered lookup wording, qualified temperatures, relay
supervision, power and controller paths. They motivated preference for the
requested predicate, qualification checks, a three-point graph score band
and reserving path citations. Eleven overlapping cases are tagged dev.
Nineteen are separately reported as the held-out subset. After the first
comparison, regression checks prompted fixes for empty metadata, unsupported
graph seeds and mismatched relay categories. The setting check also excludes
explicitly mismatched temperature settings. The reported verification run
uses unchanged gold labels and ranking weights. This small, single-document
comparison is exploratory. The held-out questions have now been inspected
and should be retired for future blind evaluations.

- Hit@8 is the fraction of questions with at least one reviewed evidence ID
  in the first eight. Precision@8 divides the matching distinct count by
  eight, including unfilled slots. Recall@8 divides by all annotated IDs,
  including alternative citations. MRR averages the reciprocal rank of the
  first match, with zero for a miss. All four are macro averages over 27
  evidence-bearing cases, including the disputed mention.
- Multi-hop evidence coverage requires a complete, unmodified excerpt at
  the right page in the bounded context for each edge group on a question.
  A single excerpt can support two edges. Path coverage separately checks
  every ordered fact pair in the context. Two questions require paths.
- Qualification preservation checks all required citation groups for
  19 conditional questions, accepting alternative citations within each
  group. It measures retention of the complete original text and scope.
  The stronger scoped-fact check requires every target fact in context
  with matching qualifiers and configuration members. Neither score
  penalizes additional candidates. Fact recall averages the fraction of
  expected fact IDs returned over the 26 cases with technical targets.
- Unsupported handling requires insufficient_evidence for each of three
  negative cases. Ambiguity handling requires ambiguous and a source hit
  on the one disputed case. These are separate from retrieval accuracy.
- Timing uses a shared engine, one warm-up query per mode and a single pass
  of 30 timed requests per mode. It includes analysis, active channels,
  ranking and context creation. Median is the midpoint and p95 the nearest
  rank at ceiling(0.95 × N). Loading and checking the model, index and
  live database snapshot took 27.191 seconds in this run and is excluded.
  CLI startup, JSON printing and network download time are outside the
  per-request numbers. Laptop load and concurrent checks affect timings.

| Mode | Hit@8 | Precision@8 | Recall@8 | MRR | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 66.67% | 9.72% | 61.73% | 0.5679 | 28.708 | 32.980 |
| Keyword | 100% | 18.98% | 98.77% | 0.8809 | 1.516 | 2.379 |
| Graph | 100% | 18.52% | 97.53% | 1.0000 | 1.817 | 7.340 |
| Hybrid | 100% | 18.52% | 97.53% | 1.0000 | 45.791 | 55.361 |

| Mode | Multi-hop evidence | Paths | Qualifications | Scoped facts | Fact recall | Unsupported | Ambiguity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 0/2 | 0/2 | 12/19 | 0/19 | 0% | 3/3 | 1/1 |
| Keyword | 2/2 | 0/2 | 18/19 | 0/19 | 0% | 3/3 | 1/1 |
| Graph | 2/2 | 2/2 | 19/19 | 19/19 | 100% | 3/3 | 1/1 |
| Hybrid | 2/2 | 2/2 | 19/19 | 19/19 | 100% | 3/3 | 1/1 |

The two source-only baselines do not emit verified graph facts by design.

| Held-out subset, 19 questions | Hit@8 | Precision@8 | Recall@8 | MRR | Qualifications | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 68.75% | 10.16% | 65.62% | 0.6042 | 9/11 | 27.585 | 30.858 |
| Keyword | 100% | 16.41% | 100% | 0.9531 | 11/11 | 1.512 | 1.919 |
| Graph | 100% | 16.41% | 100% | 1.0000 | 11/11 | 1.707 | 14.813 |
| Hybrid | 100% | 16.41% | 100% | 1.0000 | 11/11 | 45.780 | 54.465 |

### Failure cases and limitations

- Vector search missed questions 2, 3, 4, 8, 11, 12, 21, 25 and 26.
  Similar product codes and near-identical rows are especially difficult.
  A missing exact identifier among selected excerpts can also cause abstention.
- Keyword search had the highest recall. It missed one comparison citation
  on question 9. Graph and hybrid each missed the alternative Table 5
  accessory row for questions 3 and 4, while returning both direct sources.
  Graph tied hybrid on these quality measures and ran faster.
- Gold sets typically have far fewer than eight relevant records. A single
  correct citation with no extras scores 12.5% precision under this fixed
  denominator. Recall and first-hit scores do not measure the purity of all
  returned facts. Broad certification and current requests can include other
  scopes. Inspect the subject and conditions on each record. Additional
  source neighbors may be useful for review and are excluded from grounded
  context when verified paths are present.
- Unsupported-topic rules and token overlap cannot guarantee abstention
  on every novel question. Very small path, evidence or context budgets
  can omit alternatives. Image-only labels remain outside ingestion.
  The evaluation does not establish answer correctness, regulatory suitability
  or performance on other documents.
