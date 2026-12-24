"""Reuse one SDK connection pool. No model substitution or provider text in errors."""

import random
import time

import httpx
from google import genai
from google.genai import types, errors
from pydantic import ValidationError

from app.extraction.gemini_client import resolve_model, ExtractionError
from .models import Draft, ServiceError, InvalidDraft
from .prompts import SYSTEM, REPAIR


class Generator:
    def __init__(self, settings, *, sdk=None, sleep=time.sleep):
        self.settings = settings
        self.sleep = sleep
        self.verified = False
        self.last_failure = None
        key = settings.gemini_api_key.get_secret_value()
        name = settings.gemini_model.strip().removeprefix("models/")
        if not key or not name:
            raise ServiceError("gemini_unconfigured")
        self.sdk = sdk or genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=settings.qa_request_timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        try:
            models = self._call(lambda: list(self.sdk.models.list()))
            self.model = resolve_model(models, name)
        except ExtractionError:
            self.close()
            raise ServiceError("model_unavailable") from None
        except Exception:
            self.close()
            raise

    def close(self):
        self.sdk.close()

    def _call(self, operation):
        for n in range(self.settings.qa_max_retries + 1):
            try:
                return operation()
            except errors.APIError as exc:
                if exc.code in (401, 403):
                    raise ServiceError("gemini_authentication") from None
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    raise ServiceError("provider_rejected_request", 502) from None
                code = (
                    "gemini_rate_limited" if exc.code == 429 else "gemini_unavailable"
                )
            except (httpx.TransportError, TimeoutError, ConnectionError):
                code = "gemini_timeout"
            if n == self.settings.qa_max_retries:
                raise ServiceError(code)
            self.sleep(2**n + random.uniform(0, 0.35))

    def generate(self, content, diagnostics, *, repair=False):
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM + (REPAIR if repair else ""),
            response_mime_type="application/json",
            response_json_schema=Draft.model_json_schema(),
            max_output_tokens=self.settings.qa_max_output_tokens,
            temperature=self.settings.qa_temperature,
        )

        def request():
            diagnostics.attempts += 1
            return self.sdk.models.generate_content(
                model=self.model, contents=content, config=config
            )

        diagnostics.model = self.model
        started = time.perf_counter()
        try:
            response = self._call(request)
            self.verified = True
            self.last_failure = None
        except ServiceError as exc:
            self.last_failure = exc.code
            raise
        except Exception:
            self.last_failure = "provider_error"
            raise ServiceError("provider_error", 502) from None
        finally:
            diagnostics.generation_time_ms = round(
                (diagnostics.generation_time_ms or 0)
                + (time.perf_counter() - started) * 1000,
                3,
            )
        usage = getattr(response, "usage_metadata", None)
        for field, key in (
            ("input_tokens", "prompt_token_count"),
            ("output_tokens", "candidates_token_count"),
        ):
            value = getattr(usage, key, None)
            previous = getattr(diagnostics, field)
            if value is None or (repair and previous is None):
                setattr(diagnostics, field, None)
            else:
                setattr(diagnostics, field, (previous or 0) + value)
        try:
            return Draft.model_validate_json(response.text or "")
        except (ValidationError, ValueError, TypeError, AttributeError):
            raise InvalidDraft("invalid_json") from None
