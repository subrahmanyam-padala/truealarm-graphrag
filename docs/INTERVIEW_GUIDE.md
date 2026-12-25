# Interview guide

Padala Naga Subrahmanyam · TrueAlarm GraphRAG

## Two-minute introduction

“I built a local assistant for a six-page TrueAlarm datasheet. Imagine someone needs to identify a supervised relay for a heat sensor. The sensor selection, compatible base and relay power requirements appear in different parts of the document. Missing a condition can change the answer.

I used GraphRAG because the intermediate product matters. The graph records the sensor-to-base and base-to-relay facts separately. The assistant can show those links alongside the source pages. For specifications, it can also find relevant paragraphs and table rows using keyword and vector search.

I used Python, FastAPI, Neo4j and Streamlit. The ingestion pipeline created 64 evidence records. The graph contains 101 domain entities and 206 verified facts. Gemini selects approved statements, and the backend checks their wording and sources. Users can compare retrieval modes, inspect the graph and open the PDF.

I used AI assistance during development. I reviewed the implementation, checked the source evidence, debugged validation failures and verified the results with offline tests and live requests. I can walk through the code and explain the decisions.

On seven answerable questions per mode, graph and hybrid each got six correct. Keyword found more relevant evidence but got four answers correct. That difference mattered. I learned to evaluate evidence retrieval and final answers separately. The results are limited to one datasheet, and I still see occasional validation failures.”

## Five-minute architecture explanation

Use the [architecture diagrams](ARCHITECTURE.md) and the relay example. Allow about a minute per section.

**Minute 1 · Ingestion.** “I start with the PDF hash, which identifies the source revision. PyMuPDF gives me text blocks and locations. pdfplumber detects table grids. I match captions, headers and notes to rows. Each row is a separate evidence record so that a power requirement stays with its product. Paragraphs form narrative chunks. The manifest lets me check the saved files later.”

**Minute 2 · Graph.** “The rules normalize product IDs and build directed relationships. A configuration node represents properties shared by a particular combination. Each verified fact links to its evidence. I used Gemini Helium for optional extraction proposals. The recorded run produced 31 proposals, of which four matched rules, four were rejected and 23 need review. The graph uses the verified facts. Neo4j stores them and the application loads a checked snapshot.”

**Minute 3 · Retrieval.** “I encode the 64 chunks with MiniLM. Normalized vectors allow exact cosine search with NumPy. BM25 handles exact terms like part numbers. The query analyzer finds products and intent. The graph retriever follows relevant edges for up to two hops. Hybrid ranking combines the ranks, doubles the graph weight and rewards exact SKU matches. It reserves evidence for every edge of a retained path.”

**Minute 4 · Answering.** “FastAPI checks the resources and builds a bounded context. The grounding code creates approved statements and assigns source aliases. Gemini 3.5 Flash-Lite selects claims. Local code verifies exact wording, required claims and complete source groups. If validation fails, the service allows one regeneration. Streamlit shows validated claims and lets me open the source page. The retrieval lab works independently of generation.”

**Minute 5 · Results.** “I ran four modes on 40 questions, then used ten of those questions per mode for live answers. Graph and hybrid reached 85.71% on the seven answerable cases, below the 90% target. Six fresh hybrid checks passed after targeted changes. The keyword power comparison still failed. In the final smoke check, all four modes retrieved evidence for the direct relay question, but generation failed validation. A separate humidity question passed. That gives me a specific failure to investigate.”

## 25 interview questions

### 1. What did you build?

I built a local assistant for one technical datasheet. It connects product questions to verified relationships and original PDF citations. I can show the whole flow from ingestion to a validated response.

### 2. What problem does it solve?

A selection chart can name a base while another table specifies its relay or power requirement. The assistant helps a reviewer find those details together and check the conditions.

### 3. Why GraphRAG?

A graph makes the intermediate base visible. I can preserve direction, distinguish compatibility from explicit exclusion and show the source for each edge.

### 4. How does this differ from traditional RAG?

A text retrieval pipeline ranks chunks by relevance. This implementation also searches directed facts and reserves supporting evidence for each hop. That helps when a question spans several records.

### 5. What is a knowledge graph here?

Products, protocols and configurations are examples of entities. A predicate connects a subject to an object. A fact record preserves qualifications and evidence links. See `app/graph/models.py`.

### 6. Why Neo4j and Cypher?

Neo4j supports relationship patterns, constraints and inspection. I use Cypher to inspect paths and check the stored projection. The reader loads a validated snapshot for local traversal. See `app/graph/reader.py` and the [schema examples](KNOWLEDGE_GRAPH_SCHEMA.md).

### 7. How do you extract entities?

I normalize identifiers and classify products by description and table context. `Rules.entity` in `app/extraction/rule_extractor.py` registers identities and source references. Repeated mentions can point to the same entity.

### 8. How do you extract relationships?

`Rules.selection` interprets selection rows, and `Rules.fact` records the subject, predicate, target and conditions. For example, a base supports a relay. I keep the source restriction on the relevant fact.

### 9. Why combine rules with an LLM?

Rules give repeatable results for known layouts. Gemini can propose relationships from narrative excerpts. The validation pipeline checks support and keeps unconfirmed proposals out of the verified graph. See `app/extraction/pipeline.py`.

### 10. How do you process PDF tables?

`extract_tables` in `app/ingestion/table_extractor.py` combines ruled grids with page geometry. It associates captions, headers and notes with rows. Uncertain note scopes need review.

### 11. How did you choose chunks?

`build_chunks` in `app/ingestion/chunker.py` keeps one complete table row per record. Narrative uses a target of about 450 estimated tokens with up to 40 tokens of paragraph overlap within a section.

### 12. Why MiniLM?

The pinned all-MiniLM-L6-v2 model provides compact 384-dimensional vectors and runs locally on CPU. `Encoder.encode` in `app/retrieval/embeddings.py` handles long inputs in windows. The benchmark revealed weak vector recall for this SKU-heavy set.

### 13. How does cosine similarity work?

Cosine similarity measures the angle between vectors. After unit normalization, the dot product gives the cosine score. `VectorIndex.search` ranks the stored rows using that property.

### 14. Why NumPy instead of a vector database?

Exact search over 64 vectors is inexpensive. NumPy gives a simple local matrix and reproducible comparison. I would measure latency and memory before changing storage for a larger corpus.

### 15. What does BM25 contribute?

It rewards distinctive matching terms, saturates repeated counts and adjusts for document length. `KeywordSearch.search` uses k1 of 1.2 and b of 0.75. Exact part numbers make this channel useful.

### 16. How does weighted RRF work?

`rank` in `app/retrieval/ranker.py` adds weight divided by 60 plus rank for each participating channel. Graph weight is two, vector and keyword one each. Hybrid also adds 0.75/61 for an exact SKU match.

### 17. How do you analyze queries?

`analyze` in `app/retrieval/query_analyzer.py` identifies products, controls, protocols and specification terms. It classifies intent such as comparison or compatibility. Entity matching connects recognized identifiers to graph nodes.

### 18. How does multi-hop search work?

`GraphRetriever.search` expands compatible bases to their relay edges. For 4098-9734, the paths go through 4098-9791 and 4098-9780. A path supports those two edges only. The IDNet restriction stays with the sensor.

### 19. How do you build context?

`build_context` in `app/retrieval/context_builder.py` packages ranked evidence within a budget. `prepare` in `app/qa/grounding.py` constructs permitted claims, qualifications and source groups for generation.

### 20. What does Gemini generate?

Gemini selects and orders approved wordings in a structured draft. `AnswerService.ask` in `app/qa/service.py` handles abstention, validation and a bounded regeneration attempt.

### 21. How do you validate citations?

`validate` in `app/qa/answer_validator.py` compares the selected source aliases with the full required group. The backend maps those aliases to local page, table and row coordinates. The UI checks the PDF digest before preview.

### 22. How do you reduce hallucinations?

I constrain the model to approved statements, check exact wording and require supporting evidence. The system can abstain. These controls reduce unsupported output but can reject valid paraphrases and miss semantic issues.

### 23. How did you evaluate it?

Hit@8 checks whether any target appears, recall measures target coverage and MRR measures the first relevant rank. On 40 questions, keyword recall reached 95.48% and hybrid 92.38%. On seven answerable cases, vector scored 3/7, keyword 4/7 and graph and hybrid 6/7 each. See the [evaluation report](EVALUATION_REPORT.md).

### 24. What was the hardest failure?

A relay answer can fail validation even when retrieval finds the edge. The final smoke check showed that behavior. The public error identifies the validation stage but leaves the specific rejected claim unknown. I would inspect the approved source groups and compare them with a controlled draft.

### 25. What would you improve next?

I would add reviewed cases for incomplete citation groups, configuration comparisons and multi-hop questions. Then I would test independent documents and image-heavy layouts. I would track accuracy, abstention and validation failures separately.
