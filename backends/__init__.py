from __future__ import annotations

from typing import Any

from backends.agy_backend import AgyBackend
from backends.base import LLMBackend, LLMBackendError
from backends.gemini_api_backend import GeminiApiBackend


def create_backend(config: dict[str, Any]) -> LLMBackend:
    """Create configured LLM backend instance."""
    backend_name = config.get("backend", "agy")
    if backend_name == "agy":
        return AgyBackend()
    if backend_name == "gemini_api":
        return GeminiApiBackend()
    raise LLMBackendError(f"Unsupported backend: {backend_name!r}")


__all__ = ["AgyBackend", "GeminiApiBackend", "LLMBackend", "LLMBackendError", "create_backend"]
