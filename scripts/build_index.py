"""Migrate verified embeddings or inspect the configured vector backend."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings, ROOT
from app.graph.models import GraphPlan
from app.retrieval.neo4j_vector import Neo4jVectorIndex, NAME
from app.extraction.pipeline import load_plan
from app.retrieval.embeddings import Encoder
from app.graph.builder import atomic_write, select_document
from app.retrieval.vector_index import open_index


def main(inspect=False):
    parser = argparse.ArgumentParser()
    parser.add_argument("--document")
    if not inspect:
        parser.add_argument("--rebuild", action="store_true")
        parser.add_argument("--reuse-v1", action="store_true")
    args = parser.parse_args()
    index = None
    try:
        settings = get_settings()
        directory = select_document(settings, args.document)
        if settings.vector_backend == "neo4j":
            if not inspect and args.rebuild:
                raise ValueError("Native index replacement is disabled")
            source = load_plan(directory)
            index = Neo4jVectorIndex(settings, source, Encoder(settings))
            if inspect:
                print(json.dumps(dict(index=NAME, ready=True, count=len(index.inspect()),
                                      encoder=index.encoder.identity)))
                return 0
            plan = GraphPlan.model_validate_json(
                (settings.data_dir / "graph" / index.doc / "plan.json").read_bytes())
            legacy = None
            if args.reuse_v1:
                legacy = open_index(settings, directory)
                legacy.folder = ROOT / "data" / "indexes" / index.doc
                legacy.marker = legacy.folder / "index_manifest.json"
            summary = index.migrate(plan, legacy)
            print(json.dumps(summary))
            output = settings.data_dir / "indexes" / index.doc
            atomic_write(output / "migration.json", json.dumps(summary, indent=2))
            return 0
        if not inspect and args.reuse_v1:
            raise ValueError("Use native migration for --reuse-v1")
        index = open_index(settings, directory)
        if not inspect:
            print(json.dumps(index.build(args.rebuild)))
        manifest = index.load()
        print(index.folder / manifest.generation)
        print(manifest.model_dump_json(indent=2))
    except Exception as exc:
        if hasattr(index, "last_failure"):
            print(json.dumps(index.last_failure))
        reason = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print(
            f"Index unavailable ({reason}). Check V2 connection, graph, model and source integrity.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
