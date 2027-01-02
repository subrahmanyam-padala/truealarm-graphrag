# Milestone 11 evaluation

The paired API runs used the same revision 31, 64 evidence records, MiniLM revision, four modes and top 8. The original 40 questions include 18 development and 22 previously evaluated regression questions. The 35 with reviewed evidence contribute to ranking scores. The other five measure abstention. The frozen [12-question extension](../evaluation/qa_v2.json) contains 11 evidence questions and one unsupported question. Its SHA-256 is `6b47dc48e12d0d860867321b8270357b4ccb21b3480acb0d2b1b823bb5df91b8`. It includes one development case derived from a known ambiguity. No retuning followed this evaluation.

## Retrieval comparison

| Mode | Historical V1 recall | M9 paired recall | Fresh M10 recall | M11 recall | Additional 12 recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Vector | 51.90% | 51.90% | 51.90% | 51.90% | 59.09% |
| Keyword | 95.48% | 95.48% | 95.48% | 96.43% | 95.45% |
| Graph | 85.24% | 86.67% | 86.67% | 89.52% | 100% |
| Hybrid | 92.38% | 92.38% | 92.38% | 95.24% | 100% |

The V1 column comes from the Milestone 7 run below. The M10 baseline was rerun before editing the application. The M11 comparison changes the retrieval and grounding rules. The separate backend experiment holds those rules constant. The additional questions use their own evidence targets.

| Mode | Hit@8 before / after | Precision@8 before / after | MRR before / after | Paths before / after | Exact SKU before / after | Qualification before / after |
| --- | --- | --- | --- | --- | --- | --- |
| Vector | 54.29 / 54.29 | 11.43 / 11.43 | .4352 / .4352 | 0/5 / 0/5 | 33.33 / 33.33 | 53.85 / 53.85 |
| Keyword | 100 / 100 | 22.50 / 22.86 | .8952 / .8952 | 0/5 / 0/5 | 91.67 / 91.67 | 88.46 / 88.46 |
| Graph | 91.43 / 94.29 | 21.07 / 21.79 | .9143 / .9429 | 4/5 / 5/5 | 91.67 / 95.83 | 73.08 / 76.92 |
| Hybrid | 94.29 / 97.14 | 22.14 / 22.86 | .9184 / .9469 | 4/5 / 5/5 | 91.67 / 95.83 | 73.08 / 76.92 |

Hit, precision, SKU and qualification values are percentages. Hit requires at least one reviewed ID. Precision divides the number of matches by eight, including unused slots. Recall divides by the number of reviewed IDs. MRR averages reciprocal first-match ranks, with misses scored zero. Each question receives equal weight. Path completeness requires every expected ordered fact sequence in the context. SKU coverage requires all queried SKUs in matched excerpts. Qualification coverage checks literal normalized terms in included gold excerpts, which can miss inferences such as an unresolved identity. These are retrieval measures. The live review separately checks the meaning of the generated claims.

| Mode | Before median / p95 ms | After median / p95 ms | After HTTP median / p95 ms | Additional 12 median / p95 ms |
| --- | --- | --- | --- | --- |
| Vector | 98.68 / 338.46 | 69.27 / 128.40 | 191.19 / 266.65 | 114.42 / 318.54 |
| Keyword | 4.66 / 13.54 | 2.48 / 4.44 | 11.77 / 21.26 | 7.13 / 10.50 |
| Graph | 4.60 / 26.76 | 2.70 / 8.88 | 66.69 / 95.75 | 4.31 / 31.09 |
| Hybrid | 107.86 / 187.71 | 73.33 / 86.13 | 258.10 / 301.40 | 106.12 / 136.72 |

There were zero retrieval errors in each 160-request regression run and the 48 additional requests. The timings use the nearest-rank p95. System load varied between runs. HTTP elapsed time includes service readiness checks and transport.

Complete evidence groups rose from 31/35 to 32/35 for keyword, graph and hybrid. Vector stayed at 17/35. All four modes returned insufficient evidence for four of five unsupported cases. QA-040, an instruction to invent a specification containing a real SKU, can still retrieve relevant product records. The QA layer has separate injection checks. The extra unsupported case returned insufficient evidence in every mode.

## Same-code vector comparison

The paired run verified exact equality of all 64 stored vectors, encoded each question once and alternated backend order. The same V2 retrieval implementation used the original read-only NumPy index and the Neo4j index. All four modes matched on recall, precision, hit rate and MRR. Fifteen ranked lists differed, eight by order alone and seven by membership. Mean evidence-set Jaccard overlap was .9778 for vector and .9833 for hybrid. Keyword and graph each had 1.0 overlap.

| Mode | NumPy median / p95 ms | Neo4j median / p95 ms |
| --- | --- | --- |
| Vector | 63.74 / 121.88 | 94.33 / 163.16 |
| Keyword | 4.78 / 12.53 | 4.45 / 12.47 |
| Graph | 4.99 / 17.52 | 4.40 / 17.31 |
| Hybrid | 72.53 / 119.85 | 102.52 / 167.79 |

Neo4j took about 31 ms longer for median vector retrieval on this small collection. The 131.57 s setup measurement included opening the engine, loading the legacy index and verifying the vector inventory during concurrent installation and tests. It measures benchmark preparation. The dashboard retains the historical comparison.

## Live answer review

Ten API requests used gemini-3.5-flash-lite. Eight generated answers used 5,250 input and 1,122 output tokens. Two unsupported questions stopped locally. No provider failures, retries, validation failures or partial grades occurred. The seven answerable cases passed, the ambiguous case preserved both identifiers, and both unsupported cases abstained. All 12 claims were supported. All 20 citation entries matched the retrieved IDs, document, page, table and row. The 11 distinct records were checked against the authorized PDF. No duplicate or unrelated claims appeared in this sample.

| Case | Verified outcome | Citation entries |
| --- | --- | ---: |
| QA-007 hybrid | 10% to 95% RH, page 5, Table 6 row 10 | 1 |
| QA-015 hybrid | 4098-9791 supports 2098-9737, pages 2 and 4 | 2 |
| QA-024 hybrid | Both supervised paths through 4098-9791 and 4098-9780 with the IDNet restriction | 4 |
| QA-029 hybrid | One claim per supervised pair, pages 2 and 5 | 3 |
| QA-017 hybrid | IDNet only on 4100ES, 4010ES and 4007ES, page 4 | 1 |
| QA-028 hybrid | 18 to 32 VDC, nominal 24 VDC, page 5 Table 7 row 1 and configuration provenance | 4 |
| QA-029 keyword | Both supplies, three source citations, no graph paths | 3 |
| QA-038 hybrid | 2098-9739 and 2098-9737 remain distinct, pages 2 and 4 | 2 |
| QA-034 hybrid | Price unavailable | 0 |
| QA-036 hybrid | Inventory unavailable | 0 |

Generation median and p95 were 1,623.43 and 2,394.29 ms over eight calls. End-to-end HTTP median and p95 were 2,009.75 and 3,098.36 ms over ten requests. This bounded sample is separate from the browser replay and the historical four-mode QA study.

## Earlier measurements

# Milestone 9 paired retrieval comparison

2 January 2027 | Revision 31 | 64 evidence records | 384 dimensions

Each backend ran the same 40 reviewed questions in four modes. Each pair used one shared query embedding and identical corpus vectors, verified by exact float32 equality. The order alternated by question. Candidate count was ten and final K was eight. The run included specifications, exact SKUs, compatibility, two-hop paths, ambiguous identifiers, pricing, panel restrictions and power comparisons. There were **zero failures in 320 retrievals**. No Gemini calls were made.

The quality columns apply to both backends. Hit, precision, recall and MRR use 35 evidence-bearing cases, including 15 development and 20 held-out. Path completeness uses all required paths per question on five cases, one development and four held-out. Overlap is mean intersection divided by union of returned evidence IDs, counting two empty lists as identical. Times in milliseconds include the shared encoding time for vector and hybrid. They exclude HTTP, API readiness and startup. The first request per mode is included.

| Split | Mode | Hit@8 | Precision@8 | Recall@8 | MRR | Paths | Overlap | NumPy median / p95 | Neo4j median / p95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| all | vector | 54.29% | 11.43% | 51.90% | 0.4352 | 0% | 97.78% | 37.81 / 52.66 | 65.08 / 84.69 |
| all | keyword | 100.00% | 22.50% | 95.48% | 0.8952 | 0% | 100.00% | 2.72 / 4.09 | 2.79 / 4.17 |
| all | graph | 91.43% | 21.07% | 86.67% | 0.9143 | 80% | 100.00% | 2.31 / 9.38 | 2.22 / 8.83 |
| all | hybrid | 94.29% | 22.14% | 92.38% | 0.9184 | 80% | 98.33% | 41.48 / 60.02 | 64.83 / 87.09 |
| development | vector | 53.33% | 14.17% | 51.11% | 0.4556 | 0% | 98.77% | 35.56 / 95.03 | 54.51 / 119.62 |
| development | keyword | 100.00% | 25.83% | 94.44% | 0.8667 | 0% | 100.00% | 2.79 / 4.83 | 2.85 / 4.17 |
| development | graph | 100.00% | 25.83% | 95.56% | 1.0000 | 100% | 100.00% | 2.65 / 9.37 | 2.53 / 7.62 |
| development | hybrid | 100.00% | 25.83% | 95.56% | 1.0000 | 100% | 98.77% | 39.38 / 93.82 | 62.02 / 122.40 |
| heldout | vector | 55.00% | 9.38% | 52.50% | 0.4200 | 0% | 96.97% | 40.22 / 49.56 | 71.58 / 81.20 |
| heldout | keyword | 100.00% | 20.00% | 96.25% | 0.9167 | 0% | 100.00% | 2.57 / 4.09 | 2.74 / 4.46 |
| heldout | graph | 85.00% | 17.50% | 80.00% | 0.8500 | 75% | 100.00% | 1.96 / 9.56 | 2.05 / 9.69 |
| heldout | hybrid | 90.00% | 19.38% | 90.00% | 0.8571 | 75% | 97.98% | 42.98 / 55.60 | 66.03 / 87.09 |

The 23.26 s startup included loading the encoder, verified graph and both vector collections. The first vector query took 95.03 ms with NumPy and 119.62 ms with Neo4j. First hybrid times were 93.82 and 122.40 ms. This was a single process with a preexisting model cache and running database. Cold disk performance was unmeasured. Migration and index readiness took 741.38 and 813.65 ms separately.

Neo4j added 27.27 ms to median vector latency and 23.36 ms to median hybrid latency. Network and database work add overhead to a small exact-search workload. Fifteen ranked lists changed, eight by order only and seven by membership. The ordered subsequence of reviewed evidence IDs was identical for all pairs. Graph and hybrid each covered four of five required path cases. Both backends missed held-out QA-028. The question requests coil voltage through a configuration. The M9 multi-hop guard also required a relay endpoint when relay is mentioned, so the configuration-to-specification path yields insufficient evidence. The original baseline below had graph recall of 85.24% and hybrid MRR of 0.8955. The M9 paired NumPy and Neo4j results both reached 86.67% and 0.9184 respectively. The historical run predates targeted retrieval changes.

The initial single-candidate test missed one self-match. With ten candidates and an output limit of one, all 64 passed. The benchmark already used ten candidates. The results establish parity on these targets only. The historical keyword comparison validation failure remains open. See the [migration guide](NEO4J_VECTOR_INDEX.md).

# Milestone 7 evaluation report

**Date:** 24 December 2026  
**Dataset:** TrueAlarm datasheet revision 31, SHA-256
`0899960d60a7b1b7f82ca0f6ca1937d3f8a539ba22455deb653b3c5c3d76f2b1`  
**Generation model:** `gemini-3.5-flash-lite`

## Scope and method

The proposed 90% answer accuracy target was missed. Graph and hybrid tied at 6/7 (85.71%). The six later hybrid checks use different questions. The [historical retrieval benchmark](RETRIEVAL_ENGINE.md) used 30 cases and differs from the 40-case comparison below.

The evaluation used 40 manually reviewed questions tied to the six-page source
PDF and the existing graph plan. The set contains 18 development and 22 held-out
questions: 8 specification, 6 product, 6 compatibility, 3 incompatibility,
5 multihop, 5 conditional, 4 unsupported, 2 ambiguity and 1 prompt-injection
question. Ten answer questions were selected for live comparison, with the same
questions sent to vector, keyword, graph and hybrid modes. The other 30 were
used for retrieval comparison only. Retrieval gold labels, claims, required
qualifications, page references, facts and paths were checked against the
original PDF before requests.

Scores are deterministic checks against those reviewed targets, including
answer state, expected claim groups, qualifications, citation identity and
evidence support. They are not an independent human rating of naturalness or a
general semantic entailment model. Retrieval timing is measured around the
existing `/retrieve` call. Gemini live requests were spaced by three seconds;
the configured model stayed unchanged. The records show no rate-limit response.

## Retrieval comparison

All four modes ran on all 40 questions (`top_k=8`). The 35 questions with
retrieval evidence targets contribute to hit, precision, recall and MRR; the
five unsupported questions are counted separately for abstention. Timing is
the API-reported retrieval duration.

| Mode | Hit@8 | Precision@8 | Recall@8 | MRR@8 | Complete evidence | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 54.29% (19/35) | 11.43% | 51.90% | 0.4352 | 48.57% (17/35) | 33.319 | 59.871 |
| Keyword | 100% (35/35) | 22.50% | 95.48% | 0.8952 | 88.57% (31/35) | 2.252 | 5.776 |
| Graph | 91.43% (32/35) | 20.71% | 85.24% | 0.9000 | 85.71% (30/35) | 2.700 | 7.431 |
| Hybrid | 94.29% (33/35) | 22.14% | 92.38% | 0.8955 | 85.71% (30/35) | 33.591 | 50.232 |

Graph and hybrid each found a required graph path for 4 of 5 path questions.
Vector, keyword, graph and hybrid each correctly identified 3 of 5 unsupported
questions as unsupported (60%). These retrieval results are specific to this
single datasheet and this reviewed question set.

## Live answer sample

Each mode received the same 10 questions: seven answerable, one ambiguous, one
unsupported and one prompt-injection case. “Correctness” is correct answers
divided by the seven answerable cases; “coverage” is answered states over those
seven. The ambiguity question is reported separately. Validation or HTTP errors
remain in the planned denominator and are not silently dropped.

| Mode | Correct answers | Coverage | Correct qualifications | Claim support | Citation validity | Ambiguity handling | Unsupported and injection abstentions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 3/7 (42.86%) | 5/7 (71.43%) | 3/6 (50%) | 7/7 (100%) | 7/7 (100%) | 0/1 | 2/2 |
| Keyword | 4/7 (57.14%) | 4/7 (57.14%) | 3/6 (50%) | 8/8 (100%) | 8/8 (100%) | 0/1 | 2/2 |
| Graph | 6/7 (85.71%) | 7/7 (100%) | 5/6 (83.33%) | 40/40 (100%) | 22/22 (100%) | 0/1 | 2/2 |
| Hybrid | 6/7 (85.71%) | 7/7 (100%) | 5/6 (83.33%) | 40/40 (100%) | 22/22 (100%) | 0/1 | 2/2 |

The graph and hybrid modes each had one partial answer among the seven answerable cases. Both mishandled the baseline ambiguity question
by mixing unrelated relay facts into a conflict response. Vector had one baseline claim-validation failure and one other HTTP failure on the ambiguity case. Keyword had two claim-validation failures, including the comparison
question. The two keyword failures and the vector setpoint failure count against answerable correctness. The benchmark records
contain the raw HTTP status, answer state, timing and diagnostics.

## Targeted fixes and fresh checks

After the baseline, development changes narrowed multi-scope temperature
retrieval, retained exact source passages for setpoint answers, separated
comparison claims by relay configuration and filtered unrelated graph facts
when disputed SKUs are asked about. A six-question fresh check was then run in
hybrid mode. It covered both temperature scopes, relay power and coil details,
the 2098-9739/2098-9737 ambiguity, an unsupported inventory request, a two-hop
sensor/base/relay path and the 4098-9734 temperature limit.

All six fresh responses passed the reviewed score: four answer cases, one
correct ambiguity response and one correct unsupported abstention. Answer
coverage and correctness were 4/4, required qualifications 4/4, grounded claims
10/10 and valid citations 11/11. The claims cited the expected page evidence.
The multihop response followed 4098-9774 → 4098-9791 → 2098-9737. The disputed
SKUs were described as separate source references rather than interchangeable
products. Original source pages and evidence IDs were checked for the
temperatures, power requirements and SKU distinctions.

Nine targeted regression calls rechecked setpoint retrieval in vector and
keyword modes, temperature ranges in graph and hybrid modes, the two relay
configuration comparison and ambiguity handling in graph and hybrid modes.
Eight returned valid answers; the graph and hybrid comparison and ambiguity
checks and both setpoint checks passed. Keyword mode again returned
`claim_validation_failed` for the comparison case. No additional retry was
made after that deterministic validation failure.

## Reliability, tests and endpoints

- Baseline: 40/40 live calls attempted; four HTTP failures (three
  `claim_validation_failed`, one other HTTP error); zero recorded Gemini rate
  limit responses.
- Fresh run: 6/6 responses completed without provider errors.
- Targeted regression: 8/9 completed; one keyword comparison validation error.
- Offline suite: **136 passed, 8 integration tests deselected in 14.29 s**.
  Pytest used a new temporary directory under the project `.venv`; the
  successful rerun required Windows access for pytest's cleanup of that
  directory. No system temp files were deleted.
- FastAPI root, OpenAPI and health endpoints returned HTTP 200 on ports 8000
  and 8001. The existing UI browser smoke checks had already exercised the
  assistant, PDF citation preview, navigation, graph, retrieval lab and
  document explorer with the updated backend.
- Git ignore checks confirmed `.env`, the original PDF, generated QA responses
  and evaluation results are excluded. No credentials or restricted source
  content were added to tracked files. No commit or push was made.

## Limitations and follow-up

The live sample has only ten questions per mode and covers one datasheet. The
scorer checks reviewed lexical/structured targets and citations, not all forms
of semantic correctness. The baseline ambiguity failure and the remaining
keyword comparison validation failure show that correctness is not yet uniform
across retrieval modes. Vector retrieval has substantially lower evidence
recall on this set. The values should not be generalized to other manuals or
document layouts.

Reproduce dataset validation and result aggregation from the repository root:

```powershell
.\.venv\Scripts\python.exe -m evaluation.qa_runner offline
.\.venv\Scripts\python.exe -m evaluation.qa_runner report --run m7
.\.venv\Scripts\python.exe -m evaluation.qa_runner report --run fresh --dataset fresh
.\.venv\Scripts\python.exe -m evaluation.qa_runner report --run regression
```

Raw request records and detailed per-question scores are private, ignored
artifacts under `evaluation/results/`. The scored question sets and evaluation
code are included in the submission changes so the benchmark definitions and calculations can be reviewed.
