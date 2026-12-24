"""Build a local cosine index from validated ingestion evidence."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings
from app.graph.builder import select_document
from app.retrieval.vector_index import open_index


def main(inspect=False):
    parser = argparse.ArgumentParser()
    parser.add_argument("--document")
    if not inspect:
        parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    try:
        settings = get_settings()
        index = open_index(settings, select_document(settings, args.document))
        if not inspect:
            print(json.dumps(index.build(args.rebuild)))
        manifest = index.load()
        print(index.folder / manifest.generation)
        print(manifest.model_dump_json(indent=2))
    except Exception as exc:
        print(
            f"Index unavailable ({type(exc).__name__}). Check ingestion, model download/cache, revision and device. Retry build_index.py --rebuild for damaged files.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
