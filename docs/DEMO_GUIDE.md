# Live technical interview demonstration

Allow eight minutes. Use the authorized local PDF and a configured Gemini account. Keep the browser on the application and the report. The historical V1 smoke check showed that retrieval can succeed even when generation fails, so keep Retrieval Lab available.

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

Run `Invoke-RestMethod http://127.0.0.1:8001/health` and check retrieval_ready and qa_ready. Open Swagger to inspect the request schemas. Confirm the backend is online and select Hybrid GraphRAG. Check the model and revision. If the dashboard has no saved benchmark, run `.\.venv\Scripts\python.exe -m evaluation.compare_vectors` before the interview.

## 1. Introduction · 30 seconds

“I built a datasheet assistant for a technician who needs to check which products work together. Product selections, restrictions and power requirements appear in different places. A graph lets me show the intermediate product and the evidence for each relationship.”

## 2. Architecture · 50 seconds

Open the [architecture diagrams](ARCHITECTURE.md). “Offline, I extract paragraphs and table rows, validate relationships and build the Neo4j graph and vector index. Online, FastAPI combines keyword, vector and graph rankings. Gemini selects supported claims and the backend checks the wording and citations before React displays them.”

## 3. Direct question · 40 seconds

In AI Assistant ask **Which supervised relay is supported by 4098-9791?**

The verified relationship is 4098-9791 → 2098-9737. Point to the SUPPORTS_RELAY edge and citations. If validation fails, show the diagnostics and use Retrieval Lab to inspect the same graph evidence. The historical V1 smoke run returned HTTP 502 on this question. For a successful answer example, ask **What is the general humidity range?** The V1 check returned 10% to 95% RH.

## 4. Source evidence · 40 seconds

Open the relay citation for page 4, Table 3, row 5, and compare it with page 2. If using the humidity example, open page 5, Table 6, row 10. In Document Explorer, locate the same record. “The backend gets the page and row from the local evidence record. I can verify the claim against the original page.”

## 5. Multi-hop retrieval · 60 seconds

Ask **Which supervised relays are connected through compatible bases for 4098-9734?**

Follow 4098-9734 → 4098-9791 → 2098-9737 and 4098-9734 → 4098-9780 → 4098-9860. The sensor requires IDNet on 4100ES, 4010ES or 4007ES. Both bases exclude 2120 CDT. “Each arrow is a recorded fact. The path alone cannot establish direct sensor-to-relay compatibility.”

If the assistant rejects the draft, inspect the two paths in Retrieval Lab using graph mode. Both were verified in the final retrieval check. Knowledge Graph also lets you inspect each base separately.

## 6. Conditional specifications · 50 seconds

Ask **Compare the documented power requirements of the two supervised relay configurations.**

Check that 4098-9791 with 2098-9737 requires separate 24 VDC power. The 4098-9780 and 4098-9860 combination draws power from communications and requires no separate supply. “The graph attaches the requirement to the configuration. I check that the answer keeps each condition with the correct pair.”

For the configuration path, ask **Through the supervised relay configuration for 4098-9791, what external coil voltage is specified?** Follow the two edges to the rating on page 5, Table 7, row 1. The range is 18 to 32 VDC with a nominal 24 VDC.

## 7. Unsupported question · 25 seconds

Ask **What is the price of 4098-9714?** Show the insufficient-evidence response. “The document lacks pricing, so the assistant abstains.”

## 8. Source ambiguity · 35 seconds

Ask **Do 2098-9739 and 2098-9737 refer to the same relay?** Open page 2, Table 1, row 2 and page 4, Table 5, row 1. “The mounting example and accessories table use different identifiers. The source leaves interchangeability unresolved.”

## 9. Retrieval comparison · 60 seconds

In Retrieval Lab enter the direct relay question and click Compare all four. Check the first evidence item, scores and latency for vector, keyword, graph and hybrid. “Keyword resolves exact identifiers. Vector matches similar wording. Graph shows the directed relationship. Hybrid combines the rankings. This comparison makes four retrieval calls without Gemini generation.”

## 10. Evaluation · 55 seconds

Open System Overview for the historical comparison and graph totals. Use the [evaluation report](EVALUATION_REPORT.md) for final results. On the original 40 questions, hybrid recall rose from 92.38% to 95.24%. Graph and hybrid found all five required paths. The live sample produced seven correct technical answers, one ambiguity response and two abstentions. All 20 citation entries matched the source.

## 11. Limitations and close

Explain that the results cover one revision. Image-only details need review. The two relay identifiers remain distinct, and live answers depend on provider availability. For the backend and frontend test commands, use the [setup guide](SETUP_GUIDE.md) and [React guide](REACT_FRONTEND.md).
