from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CommandResult:
    name: str
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def run_tool_command(
    name: str,
    command: list[str],
    cwd: Path,
    python_executable: str | None = None,
    timeout_sec: int = 120,
) -> CommandResult:
    """Run an external QA tool (ruff, mypy, pytest, etc.) inside target project directory."""
    cmd = list(command)
    if python_executable and cmd and cmd[0] in {"ruff", "mypy", "pytest"}:
        cmd = [python_executable, "-m", *cmd]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        return CommandResult(
            name=name,
            command=cmd,
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
    except FileNotFoundError as exc:
        return CommandResult(
            name=name,
            command=cmd,
            returncode=127,
            stdout="",
            stderr=f"Command not found: {exc}",
        )
    except subprocess.TimeoutExpired:
        return CommandResult(
            name=name,
            command=cmd,
            returncode=124,
            stdout="",
            stderr=f"Command timed out after {timeout_sec}s",
        )
