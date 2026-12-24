"""Bounded SDK calls, account-level model resolution and resumable local caching."""

import json
import time
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

import httpx
from pydantic import TypeAdapter
from google import genai
from google.genai import errors, types

from app.config import Settings

from .prompts import INSTRUCTIONS, VERSION, Proposal, Response

T = TypeVar("T")


class ExtractionError(RuntimeError):
    """Safe to report without exposing request bodies, URLs or credentials."""


class GeminiClient:
    def __init__(
        self,
        settings: Settings,
        cache: Path,
        *,
        sdk: genai.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cache = cache
        self.sleep = sleep
        self.hits = 0
        self.requests = 0
        key = settings.gemini_api_key.get_secret_value()
        requested = settings.gemini_model.strip().removeprefix("models/")
        if not requested or not key:
            raise ExtractionError("Gemini credentials or model missing")
        self.sdk = sdk or genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=60000, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )
        try:
            models = self._retry(lambda: list(self.sdk.models.list()))
            allowed = {
                m.name.removeprefix("models/"): m.display_name
                for m in models
                if m.name and "generateContent" in (m.supported_actions or [])
            }
            matches = [
                name for name, display in allowed.items() if display == requested
            ]
            if requested in allowed:
                self.model = requested
            elif len(matches) == 1:
                self.model = matches[0]
            else:
                raise ExtractionError(
                    "Configured Gemini model unavailable or ambiguous"
                )
        except Exception:
            self.close()
            raise

    def _retry(self, fn: Callable[[], T]) -> T:
        for attempt in range(3):
            try:
                return fn()
            except errors.APIError as exc:
                reason = f"Gemini HTTP {exc.code}"
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    raise ExtractionError(reason) from None
            except (httpx.TransportError, TimeoutError, ConnectionError):
                reason = "Gemini transport error"
            except (ValueError, TypeError):
                reason = "Malformed Gemini output"
            if attempt < 2:
                self.sleep(2**attempt)
        raise ExtractionError(reason)

    def _path(self, text: str) -> Path:
        key = sha256(f"{VERSION}\0{self.model}\0{text}".encode()).hexdigest()
        return self.cache / f"{key}.json"

    def extract(self, texts: list[str]) -> dict[str, list[Proposal]]:
        """Call once per batch of cache misses. Return a result for every text."""
        found = {}
        missing = []
        for text in dict.fromkeys(texts):
            path = self._path(text)
            try:
                found[text] = TypeAdapter(list[Proposal]).validate_json(
                    path.read_bytes()
                )
                self.hits += 1
            except (OSError, ValueError, TypeError):
                missing.append(text)
        if not missing:
            return found

        def request() -> Response:
            self.requests += 1
            response = self.sdk.models.generate_content(
                model=self.model,
                contents=json.dumps(dict(enumerate(missing)), ensure_ascii=False),
                config=types.GenerateContentConfig(
                    system_instruction=INSTRUCTIONS,
                    response_mime_type="application/json",
                    response_json_schema=Response.model_json_schema(),
                ),
            )
            parsed = Response.model_validate_json(response.text or "")
            if sorted(item.index for item in parsed.results) != list(
                range(len(missing))
            ):
                raise ValueError("Incomplete response")
            return parsed

        response = self._retry(request)
        self.cache.mkdir(parents=True, exist_ok=True)
        for item in response.results:
            text = missing[item.index]
            path = self._path(text)
            temporary = path.with_suffix(f".{uuid4().hex}.tmp")
            temporary.write_text(
                json.dumps([c.model_dump() for c in item.claims], ensure_ascii=False),
                encoding="utf-8",
            )
            temporary.replace(path)
            found[text] = item.claims
        return found

    def close(self) -> None:
        self.sdk.close()
