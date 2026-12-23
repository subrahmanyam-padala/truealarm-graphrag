# Build state

**23 December 2026 · Milestone 1 implemented.** The application and live
database checks passed. The Docker deployment check remains open because
the Docker Desktop storage drive is critically low on space. No later
milestone has started.

## Completed work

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

## Verification record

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

## Decisions and local state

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

## Open issue and exact recovery steps

C: reached zero free space during verification and remained critically low
after shutdown. Docker Desktop stores its disk there. Before restarting it,
free space on C: or relocate the Docker disk using Docker Desktop's storage
settings. Review available space in PowerShell. Avoid deleting Docker volumes.

```powershell
Get-PSDrive -Name C,D | Select-Object Name,Free
Start-Process -FilePath "ms-settings:storagesense"
```

After restoring space, run from the project root. Ensure ports 7474 and 7687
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

## Next milestone

After explicit approval, start Milestone 2 with page-aware text and table
extraction and validation of source references. Leave graph construction,
embeddings, retrieval and generation for subsequent milestones.
