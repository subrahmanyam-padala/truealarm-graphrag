# TrueAlarm GraphRAG V2 React workspace

React is the recommended interface for V2. The [Streamlit guide](FRONTEND_GUIDE.md) covers the legacy fallback. Both clients use the same FastAPI service, isolated Neo4j database, MiniLM encoder and Gemini configuration.

## Start locally

Use the [setup guide](SETUP_GUIDE.md) for the authorized PDF, V2 credentials, graph and vector index. Install Node 22.20.0 and npm 10.9.3 or a compatible Node release. Run the following in separate PowerShell terminals from the repository root.

Terminal 1 starts the V2 database after Docker Desktop is ready.

~~~powershell
docker compose --env-file .env.v2 -f docker-compose.v2.yml up -d --wait --wait-timeout 180 neo4j
~~~

Terminal 2 starts the API.

~~~powershell
.\.venv\Scripts\python.exe -m app.main
~~~

Terminal 3 starts the React workspace. Run npm ci on first setup or after lockfile changes.

~~~powershell
Set-Location frontend
npm ci
npm run dev
~~~

Open [React](http://127.0.0.1:5173) and [Swagger](http://127.0.0.1:8001/docs). The development server and local preview bind to loopback. The optional frontend .env.local can set VITE_API_BASE (default /api) and VITE_API_TARGET (default http://127.0.0.1:8001). Both are public strings. Keep credentials in the backend .env.v2 only. The Vite proxy forwards same-origin requests to FastAPI. The service is intended for an authorized local user.

## Architecture

The npm lockfile records React 19.3.1, TypeScript 5.9.3, Vite 7.3.8, Tailwind 4.3.5, React Router 7.18.8, TanStack Query 5.109.0, Cytoscape 3.35.1, Recharts 3.11.3, React-PDF 10.5.0 and Lucide React 0.577.0. Local shadcn/ui button code uses Radix Slot and class variants. Radix Dialog handles focus and Escape in the mobile drawer. Inter is bundled locally.

| Directory | Responsibility |
| --- | --- |
| frontend/src/app | Routes, responsive navigation, theme and status |
| frontend/src/api | OpenAPI types, request validation, cancellation, timeouts and query hooks |
| frontend/src/components | Shared buttons, citation links and relationship paths |
| frontend/src/features | Five views and the lazy PDF viewer |
| frontend/src/tests | Synthetic fixtures and React Testing Library tests |
| frontend/e2e | Mocked and opt-in browser tests |
| app/workspace.py | Read-only document, PDF and overview routes |

The API client uses generated types from FastAPI. Run npm run schema against the running backend after contract changes. TanStack Query caches server data by resource and SKU. The app disables automatic retries. Health refreshes every 30 seconds. A degraded health response can still support retrieval. The client distinguishes a provider error, missing evidence, timeout, unavailable API and a cancelled request. Cancelling a browser request may leave server work in progress.

## Views

- **AI Assistant** opens at /assistant. Enter submits and Shift+Enter adds a line. Suggestions use the selected mode. Only the current question and mode go to POST /ask. The conversation stays in memory across route changes. New chat clears it. The UI renders backend text, claims, qualifications, paths, warnings and citations. A retry is an explicit action.
- **Knowledge Graph** uses GET /graph with limits of 18 nodes and 24 edges. Search a SKU to request a neighborhood. Filter the displayed edges by predicate. Cytoscape supports selection, pan, zoom, fit and reset. A keyboard-accessible list shows nodes and directed relationships, with properties and evidence links. Counts describe the displayed subgraph. The component destroys its graph and disconnects the resize observer on cleanup.
- **Retrieval Lab** uses POST /retrieve only. Run one mode or compare four sequentially with the same question and K. A failed mode leaves the other results available. The evidence rows show ranks, source coordinates, IDs, original text and channel-specific scores. Client request time includes transport and parsing. Retrieval time comes from backend diagnostics.
- **Document Explorer** loads GET /document and searches its evidence locally. A citation matches the document, filename, evidence ID, page, table and row before the viewer selects a page. The PDF endpoint compares the configured bytes with the indexed digest. React-PDF uses a local PDF.js worker. Page navigation and zoom operate on a scrollable canvas. Missing or mismatched PDFs show an error. The PDF stays outside the frontend bundle.
- **System Overview** uses GET /health for readiness, model and vector counts. GET /overview reads a checked graph report and the saved V2 comparison. Recharts displays historical recall, precision and median latency. The underlying values are available in text. Missing metrics appear as unavailable. Run python -m evaluation.compare_vectors from the project root to generate the comparison when the V1 index is available.

The sidebar collapses on desktop and becomes a drawer on small screens. Only the theme preference is persisted in local storage. Keyboard controls have visible focus states. The UI respects reduced motion and includes textual alternatives to graph and chart visuals.

## Verification

Run from frontend. The default browser suite uses synthetic responses and local Chrome. The live tests require the running V2 stack. The QA test may incur provider charges and saves responses to the ignored screenshots folder. Existing responses are replayed to avoid repeating paid calls. Use a fresh local checkout for a new live run.

~~~powershell
npm run lint
npm run typecheck
npm run test
npm run build
npm run e2e
$env:RUN_LIVE_V2 = '1'
npm run e2e -- live.spec.ts
# Replay the nine saved M11 hybrid responses without new Gemini calls
$env:RUN_V2_REPLAY = '1'
npm run e2e -- qa.spec.ts
Remove-Item Env:RUN_V2_REPLAY
# Optional paid check in a separate session
$env:RUN_LIVE_QA = '1'
npm run e2e -- qa.spec.ts
~~~

The replay requires evaluation/results/v2/m11-after/live.json. The live workspace test checks console errors, graph selection and the PDF viewer. The browser suite checks all five views at 360, 390, 768, 1024, 1440 and 1920 pixels. Screenshots and saved responses are private. Production assets are generated in frontend/dist. Use npm run preview for a local production preview after stopping the dev server.

## Limits and fallback

The workspace covers one authorized document. The graph is bounded and the comparison is historical. Generation depends on provider availability. The M11 live sample recovered the QA-028 path and passed the keyword comparison. The hybrid answer returned one claim per requested pair. The UI preserves the returned wording.

To use the legacy interface, keep the API running and launch this command from the project root.

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py --server.address=127.0.0.1 --server.port=8502 --browser.gatherUsageStats=false
~~~
