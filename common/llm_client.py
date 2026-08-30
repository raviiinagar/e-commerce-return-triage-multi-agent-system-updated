"""Small provider-agnostic LLM wrapper with resilient structured JSON output."""

from __future__ import annotations

import json
import logging
import os
import random
import time
from typing import Any, TypeVar

# --- Windows WMI hang workaround (Python 3.13/3.14) ---
# google-genai -> aiohttp calls platform.system() at import time, which on some
# Windows machines triggers a WMI query (Win32_OperatingSystem) that hangs.
# os.name is authoritative for the OS family and never touches WMI, so we
# short-circuit platform.system() on Windows BEFORE aiohttp is imported.
import platform as _platform

if os.name == "nt":
    _platform.system = lambda: "Windows"

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from common.observability import get_logger, log_event

T = TypeVar("T", bound=BaseModel)
logger = get_logger(__name__)


class LLMClient:
    """Default Gemini Flash client; swap providers by overriding ``generate``."""

    def __init__(
        self,
        provider: str = "gemini",
        model: str | None = None,
        api_key: str | None = None,
        max_retries: int = 3,
        backoff_seconds: float = 1.0,
    ) -> None:
        load_dotenv()
        self.provider = provider.lower()
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self._client: Any | None = None

    def _gemini_client(self) -> Any:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is required for Gemini requests.")
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    @staticmethod
    def _is_retryable(error: Exception) -> bool:
        # Retry rate limits (429) AND transient server errors (500/502/503/504,
        # overloaded, deadline/timeout) so a momentary API hiccup does not surface
        # as a hard "unavailable" fallback in the live pipeline.
        status = getattr(error, "status_code", None) or getattr(error, "code", None)
        if status in {429, 500, 502, 503, 504}:
            return True
        msg = str(error).lower()
        return any(
            token in msg
            for token in ("429", "500", "502", "503", "504", "rate limit", "resource_exhausted",
                          "unavailable", "overloaded", "deadline", "timeout", "try again")
        )

    def _sleep(self, attempt: int) -> None:
        delay = self.backoff_seconds * (2**attempt) + random.uniform(0, 0.25)
        time.sleep(delay)

    def generate(self, prompt: Any, *, json_mode: bool = False) -> str:
        """Generate content and retry Gemini rate-limit responses with backoff."""
        if self.provider != "gemini":
            raise NotImplementedError(f"Provider '{self.provider}' is not configured yet.")

        for attempt in range(self.max_retries + 1):
            try:
                config = {"temperature": 0}
                if json_mode:
                    config["response_mime_type"] = "application/json"
                response = self._gemini_client().models.generate_content(
                    model=self.model, contents=prompt, config=config
                )
                return response.text
            except Exception as error:
                retryable = self._is_retryable(error)
                if not retryable or attempt >= self.max_retries:
                    log_event(
                        "gemini_request_failed",
                        logger=logger,
                        level=logging.WARNING,
                        model=self.model,
                        attempts=attempt + 1,
                        retryable=retryable,
                        error_type=type(error).__name__,
                    )
                    raise
                log_event(
                    "gemini_request_retry",
                    logger=logger,
                    level=logging.WARNING,
                    model=self.model,
                    attempt=attempt + 1,
                    max_attempts=self.max_retries + 1,
                    error_type=type(error).__name__,
                )
                self._sleep(attempt)
        raise AssertionError("unreachable")

    def structured_json(self, prompt: str, schema: type[T]) -> T:
        """Return schema-validated JSON, retrying malformed model output."""
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        structured_prompt = (
            f"{prompt}\n\nReturn only JSON conforming to this schema:\n{schema_json}"
        )
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw = self.generate(structured_prompt, json_mode=True)
                return schema.model_validate_json(raw)
            except (json.JSONDecodeError, ValidationError, ValueError) as error:
                last_error = error
                if attempt >= self.max_retries:
                    break
                self._sleep(attempt)
        raise RuntimeError("LLM did not return schema-valid JSON.") from last_error

    def structured_json_with_image(self, prompt: str, image_path: str, schema: type[T]) -> T:
        """Run the same Gemini JSON flow with one local image part attached."""
        from mimetypes import guess_type
        from google.genai import types

        mime_type = guess_type(image_path)[0] or "image/jpeg"
        with open(image_path, "rb") as image_file:
            image_part = types.Part.from_bytes(data=image_file.read(), mime_type=mime_type)
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        structured_prompt = f"{prompt}\n\nReturn only JSON conforming to this schema:\n{schema_json}"
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                raw = self.generate([structured_prompt, image_part], json_mode=True)
                return schema.model_validate_json(raw)
            except (json.JSONDecodeError, ValidationError, ValueError) as error:
                last_error = error
                if attempt >= self.max_retries:
                    break
                self._sleep(attempt)
        raise RuntimeError("LLM did not return schema-valid image JSON.") from last_error
