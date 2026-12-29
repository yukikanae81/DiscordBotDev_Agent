from __future__ import annotations

import os

from backends.base import LLMBackend, LLMBackendError, LLMRequest, LLMResponse


class GeminiApiBackend(LLMBackend):
    """Step 2 stub backend for direct Gemini API calls (requires GEMINI_API_KEY)."""

    name = "gemini_api"

    def __init__(self, api_key: str | None = None, default_model: str = "gemini-2.5-pro") -> None:
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.default_model = default_model

    def generate(self, request: LLMRequest) -> LLMResponse:
        raise LLMBackendError(
            "GeminiApiBackend is a Step 2 stub and not implemented yet. "
            "Use backend='agy' for Step 1, or implement google-genai call here "
            "with GEMINI_API_KEY loaded from environment variables."
        )
