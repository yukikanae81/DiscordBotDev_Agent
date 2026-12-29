from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class LLMBackendError(RuntimeError):
    """Raised when an LLM backend call fails or returns invalid output."""


@dataclass(frozen=True)
class LLMRequest:
    prompt: str
    schema_path: Path | None = None
    model: str | None = None
    effort: str | None = None
    timeout_sec: int = 180
    cwd: Path | None = None


@dataclass(frozen=True)
class LLMResponse:
    backend_name: str
    raw_text: str
    data: dict[str, Any] | None = None
    raw_envelope: dict[str, Any] | None = None
    usage: dict[str, Any] | None = None
    duration_seconds: float | None = None


class LLMBackend(ABC):
    """Abstract interface for LLM execution backends (HAL-style abstraction)."""

    name: str

    @abstractmethod
    def generate(self, request: LLMRequest) -> LLMResponse:
        """Execute a stateless single-shot prompt and return the structured/text response."""
