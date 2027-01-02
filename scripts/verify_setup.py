"""Verify the project installation without reading document content."""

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
docs/FRONTEND_GUIDE.md .streamlit/config.toml tests/test_ui.py
ui/api_client.py ui/state.py ui/sources.py ui/assistant.py ui/styles.py ui/graph_view.py ui/views.py
tests/test_health.py tests/test_graph_connection.py tests/conftest.py
app/ingestion/models.py app/ingestion/validator.py app/ingestion/pdf_parser.py
app/ingestion/table_extractor.py app/ingestion/chunker.py app/ingestion/storage.py
app/ingestion/pipeline.py scripts/ingest_pdf.py tests/pdf_fixtures.py
tests/test_pdf_validator.py tests/test_pdf_parser.py tests/test_table_extractor.py
tests/test_chunker.py tests/test_ingestion_pipeline.py
app/graph/models.py app/graph/schema.py app/graph/validation.py
app/graph/repository.py app/graph/builder.py app/extraction/__init__.py
app/extraction/normalizer.py app/extraction/rule_extractor.py app/extraction/prompts.py
app/extraction/pipeline.py app/extraction/gemini_client.py scripts/build_graph.py
scripts/inspect_graph.py docs/KNOWLEDGE_GRAPH_SCHEMA.md
app/graph/reader.py app/retrieval/models.py app/retrieval/pipeline.py
app/retrieval/vector_index.py app/retrieval/embeddings.py app/retrieval/keyword_search.py
app/retrieval/query_analyzer.py app/retrieval/entity_matcher.py app/retrieval/ranker.py
app/retrieval/graph_retriever.py app/retrieval/context_builder.py
scripts/build_index.py scripts/inspect_index.py scripts/retrieve.py
evaluation/questions.py evaluation/evaluate_retrieval.py docs/RETRIEVAL_ENGINE.md docs/ANSWER_GENERATION.md docs/API_REFERENCE.md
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
        from packaging.requirements import Requirement

        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate():
            continue
        package = requirement.name
        expected = next(iter(requirement.specifier)).version
        try:
            installed = version(package)
        except PackageNotFoundError:
            installed = "missing"
        if installed != expected:
            print(f"Expected {line}, found {installed}. Install requirements.txt.")
            return 1
    print("Direct dependencies OK")

    sys.path.insert(0, str(ROOT))
    from app.config import get_settings
    from app.graph.connection import Neo4jConnection
    from app.qa.generator import Generator
    from app.qa.models import ServiceError

    try:
        settings = get_settings()
    except ValueError:
        print("Invalid configuration. Check environment variables and .env.v2.")
        return 1
    print("Settings OK")
    if not settings.pdf_path.is_file():
        print("PDF absent. Supply a PDF to run ingestion.")
    if settings.gemini_api_key.get_secret_value() and settings.gemini_model:
        try:
            client = Generator(settings)
            print(f"Gemini model confirmed ({client.model})")
            client.close()
        except ServiceError as exc:
            print(f"Gemini model unavailable ({exc.code})")
            return 1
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
