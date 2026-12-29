from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from backends.base import LLMBackend, LLMBackendError, LLMRequest, LLMResponse


def _extract_structured_output(envelope: dict[str, Any]) -> dict[str, Any] | None:
    """Extract structured JSON payload from agy --output-format json output."""
    if isinstance(envelope.get("structured_output"), dict):
        return envelope["structured_output"]

    for key in ("response", "result"):
        value = envelope.get(key)
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
    return None


class AgyBackend(LLMBackend):
    """Step 1 backend using Antigravity CLI headless mode (`agy -p`)."""

    name = "agy"

    def __init__(self, executable: str = "agy", sandbox: bool = True) -> None:
        self.executable = executable
        self.sandbox = sandbox

    def generate(self, request: LLMRequest) -> LLMResponse:
        exe = shutil.which(self.executable) or self.executable
        cmd: list[str] = [
            exe,
            "-p",
            request.prompt,
            "--output-format",
            "json",
            "--disable-slash-commands",
            "--print-timeout",
            f"{request.timeout_sec}s",
        ]
        if self.sandbox:
            cmd.append("--sandbox")
        if request.schema_path is not None:
            cmd.extend(["--json-schema", str(request.schema_path.resolve())])
        if request.model:
            cmd.extend(["--model", request.model])
        if request.effort:
            cmd.extend(["--effort", request.effort])

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(request.cwd) if request.cwd else None,
                capture_output=True,
                text=True,
                timeout=request.timeout_sec + 15,
                check=False,
            )
        except FileNotFoundError as exc:
            raise LLMBackendError(f"agy executable not found: {self.executable}") from exc
        except subprocess.TimeoutExpired as exc:
            raise LLMBackendError(f"agy timed out after {request.timeout_sec}s") from exc

        if proc.returncode != 0:
            raise LLMBackendError(
                f"agy exited with code {proc.returncode}.\n"
                f"stderr: {proc.stderr.strip()}\n"
                f"stdout: {proc.stdout.strip()}"
            )

        raw_stdout = proc.stdout.strip()
        if not raw_stdout:
            raise LLMBackendError("agy returned empty stdout.")

        try:
            envelope = json.loads(raw_stdout)
        except json.JSONDecodeError as exc:
            raise LLMBackendError(
                f"Failed to parse agy JSON output: {exc}\nraw stdout:\n{raw_stdout[:1000]}"
            ) from exc

        if not isinstance(envelope, dict):
            raise LLMBackendError(f"Expected JSON object from agy, got {type(envelope).__name__}")

        status = envelope.get("status")
        if status is not None and status != "SUCCESS":
            raise LLMBackendError(f"agy returned non-SUCCESS status: {status!r}. envelope={envelope}")

        data = _extract_structured_output(envelope)
        if request.schema_path is not None and data is None:
            raise LLMBackendError(
                "schema_path was provided, but no structured JSON object could be extracted "
                f"from agy output. Keys: {sorted(envelope.keys())}"
            )

        raw_text = (
            envelope["response"]
            if isinstance(envelope.get("response"), str)
            else envelope["result"]
            if isinstance(envelope.get("result"), str)
            else raw_stdout
        )
        usage = envelope.get("usage") if isinstance(envelope.get("usage"), dict) else None
        duration = (
            float(envelope["duration_seconds"])
            if isinstance(envelope.get("duration_seconds"), (int, float))
            else None
        )
        return LLMResponse(
            backend_name=self.name,
            raw_text=raw_text,
            data=data,
            raw_envelope=envelope,
            usage=usage,
            duration_seconds=duration,
        )
