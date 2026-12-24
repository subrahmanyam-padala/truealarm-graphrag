"""Run grounded QA against the local corpus and the configured Gemini model."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings
from app.qa.models import QuestionRequest, ServiceError
from app.qa.generator import Generator
from app.qa.service import AnswerService, http_status
from app.retrieval.models import RetrievalMode
from app.retrieval.pipeline import RetrievalEngine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--mode", choices=list(RetrievalMode))
    args = parser.parse_args()
    client = None
    try:
        settings = get_settings()
        req = QuestionRequest(question=args.query, mode=args.mode)
        if len(req.question) > settings.qa_max_question_length:
            parser.error("Question exceeds the configured limit")
        service = AnswerService(settings, RetrievalEngine.open(settings, req.mode))

        def init(mode):
            nonlocal client
            try:
                client = Generator(settings)
                service.generator = client
            except ServiceError as exc:
                service.generator_error = exc.code

        result = service.ask(req, initialize=init)
        sys.stdout.reconfigure(encoding="utf-8")
        print(result.model_dump_json(indent=2))
        return int(http_status(result) != 200)
    except ServiceError as exc:
        print(exc.code, file=sys.stderr)
    except Exception as exc:
        print(
            f"QA unavailable ({type(exc).__name__}). Check request, settings, index and graph.",
            file=sys.stderr,
        )
    finally:
        if client:
            client.close()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
