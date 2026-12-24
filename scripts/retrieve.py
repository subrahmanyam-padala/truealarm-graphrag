"""Print a retrieval record with full citations. No answer generation."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings
from app.retrieval.models import RetrievalMode, RetrievalRequest
from app.retrieval.pipeline import RetrievalEngine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document")
    parser.add_argument("--query", required=True)
    parser.add_argument("--mode", choices=list(RetrievalMode))
    parser.add_argument("--top-k", type=int)
    parser.add_argument(
        "--context",
        action="store_true",
        help="Include serialized context in addition to citations",
    )
    args = parser.parse_args()
    try:
        request = RetrievalRequest(query=args.query, mode=args.mode, top_k=args.top_k)
        engine = RetrievalEngine.open(get_settings(), request.mode, args.document)
        result = engine.retrieve(request)
        sys.stdout.reconfigure(encoding="utf-8")
        print(
            result.model_dump_json(
                indent=2, exclude=set() if args.context else {"context"}
            )
        )
        return int(result.status == "retrieval_failed")
    except Exception as exc:
        print(
            f"Retrieval unavailable ({type(exc).__name__}). Check settings, ingestion, index and graph status.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
