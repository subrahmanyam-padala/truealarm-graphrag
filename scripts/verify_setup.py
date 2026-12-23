"""Verify the Milestone 1 installation without reading document content."""

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = """
.env.example .gitignore docker-compose.yml pyproject.toml requirements.txt README.md
app/__init__.py app/config.py app/main.py app/schemas.py app/graph/connection.py
app/graph/__init__.py app/ingestion/__init__.py app/retrieval/__init__.py
app/qa/__init__.py ui/__init__.py ui/streamlit_app.py scripts/verify_setup.py
docs/ARCHITECTURE.md docs/BUILD_STATE.md tests/__init__.py tests/test_config.py
tests/test_health.py tests/test_graph_connection.py tests/conftest.py
""".split()
DIRECTORIES = ("data/raw", "data/processed", "data/indexes", "evaluation")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--neo4j", action="store_true", help="Require a live database")
    args = parser.parse_args()
    if sys.version_info[:2] not in {(3, 11), (3, 12)}:
        print("Use Python 3.11 or 3.12.")
        return 1

    missing = [path for path in FILES if not (ROOT / path).is_file()]
    missing.extend(path for path in DIRECTORIES if not (ROOT / path).is_dir())
    if missing:
        print("Missing paths:", ", ".join(missing))
        return 1
    print("Project structure OK")

    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        package, expected = line.split("==")
        try:
            installed = version(package)
        except PackageNotFoundError:
            installed = "missing"
        if installed != expected:
            print(f"Expected {line}, found {installed}. Install requirements.txt.")
            return 1
    print("Direct dependencies OK")

    sys.path.insert(0, str(ROOT))
    from app.config import Settings
    from app.graph.connection import Neo4jConnection

    try:
        settings = Settings()
    except ValueError:
        print("Invalid configuration. Check environment variables and .env.")
        return 1
    print("Settings OK")
    if not settings.pdf_path.is_file():
        print("Optional PDF absent. Milestone 1 does not require it.")
    if args.neo4j:
        graph = Neo4jConnection(settings)
        try:
            if not graph.verify_connectivity():
                print("Neo4j unavailable. Check service, credentials and database.")
                return 1
            print("Neo4j connected")
        finally:
            graph.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
