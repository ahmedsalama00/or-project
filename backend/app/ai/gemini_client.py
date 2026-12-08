
import os
import time
from typing import Any, Callable, Optional

try:
    from google import genai
    from google.genai import types
    from google.genai.errors import APIError
except ImportError:
    genai = None
    types = None
    APIError = Exception

from app.ai.errors import AIUnavailableError
from app.ai.schemas import ExtractionResult


class GeminiClient:
    """Client wrapper for structured extraction using Google GenAI SDK."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        timeout_seconds: float = 20.0,
        retry_delays: tuple[float, ...] = (1.0, 2.0, 4.0),
        sleep_fn: Callable[[float], None] = time.sleep,
        client: Optional[Any] = None,
    ) -> None:
        self.model_name = model_name or os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
        self.timeout_seconds = timeout_seconds
        self.retry_delays = retry_delays
        self.sleep_fn = sleep_fn
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if genai is None or types is None:
            raise AIUnavailableError("google-genai package is not installed.")
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise AIUnavailableError("GEMINI_API_KEY environment variable is missing.")
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(self.timeout_seconds * 1000)),
        )
        return self._client

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        if isinstance(exc, TimeoutError):
            return True
        if APIError is not Exception and isinstance(exc, APIError):
            status = getattr(exc, "code", None)
            if status in {408, 429, 500, 502, 503, 504}:
                return True
        msg = str(exc).lower()
        return any(
            token in msg
            for token in ("429", "rate limit", "timeout", "timed out", "503", "502", "504", "unavailable")
        )

    def generate_structured_extraction(self, system_prompt: str, user_message: str) -> str:
        """Execute structured extraction call with retries on transient errors."""
        client = self._get_client()
        config = (
            types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                temperature=0.0,
            )
            if types is not None
            else {}
        )

        last_error: Optional[Exception] = None
        total_attempts = len(self.retry_delays) + 1

        for attempt in range(total_attempts):
            try:
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=user_message,
                    config=config,
                )
                return response.text or ""
            except Exception as exc:
                last_error = exc
                if attempt < len(self.retry_delays) and self._is_retryable_error(exc):
                    self.sleep_fn(self.retry_delays[attempt])
                    continue
                raise AIUnavailableError(f"Gemini request failed: {exc}") from exc

        raise AIUnavailableError(f"Gemini request exhausted retries: {last_error}")