"""Build a verified graph from one completed ingestion."""

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.graph.builder import build_graph, select_document


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document", help="Document ID or processed directory")
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate without Neo4j writes"
    )
    parser.add_argument(
        "--gemini",
        action="store_true",
        help="Send selected narrative to Gemini, reusing cached results",
    )
    args = parser.parse_args()
    settings = get_settings()
    try:
        source = select_document(settings, args.document)
        report = build_graph(settings, source, dry_run=args.dry_run, gemini=args.gemini)
    except (OSError, ValueError) as exc:
        print(f"Cannot select input or write report: {exc}", file=sys.stderr)
        return 1
    result = report.model_dump(exclude={"proposals", "warnings", "evidence_status"})
    result["needs_review"] = sum(
        p["status"] == "needs_review" for p in report.proposals
    )
    result["ingestion_warnings"] = len(report.warnings)
    print(json.dumps(result, indent=2))
    print("Report directory:", settings.data_dir / "graph" / report.document_id)
    return int(report.status == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
