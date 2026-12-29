from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CheckResult:
    name: str
    passed: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _check_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _validate_fallback(data: Any, schema: dict[str, Any], path: str, errors: list[str]) -> None:
    if "const" in schema and data != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {data!r}")
        return

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path}: value {data!r} not in enum {schema['enum']!r}")
        return

    if "type" in schema and not _check_type(data, schema["type"]):
        errors.append(f"{path}: expected type {schema['type']}, got {type(data).__name__}")
        return

    if isinstance(data, str):
        if "minLength" in schema and len(data) < schema["minLength"]:
            errors.append(f"{path}: string length {len(data)} < minLength {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], data) is None:
            errors.append(f"{path}: value {data!r} does not match pattern {schema['pattern']!r}")

    if isinstance(data, list):
        if "minItems" in schema and len(data) < schema["minItems"]:
            errors.append(f"{path}: array length {len(data)} < minItems {schema['minItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(data):
                _validate_fallback(item, item_schema, f"{path}[{idx}]", errors)

    if isinstance(data, dict):
        required = schema.get("required", [])
        for req_key in required:
            if req_key not in data:
                errors.append(f"{path}: missing required property {req_key!r}")

        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in data.items():
            child_path = f"{path}.{key}"
            if key in properties:
                _validate_fallback(value, properties[key], child_path, errors)
            elif additional is False:
                errors.append(f"{path}: unexpected additional property {key!r}")


def validate_json_against_schema(data: Any, schema_path: Path) -> CheckResult:
    """Validate parsed JSON data against a JSON Schema file."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []

    try:
        from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

        validator = Draft202012Validator(schema)
        for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
            loc = ".".join(str(p) for p in err.path) or "$"
            errors.append(f"{loc}: {err.message}")
    except ImportError:
        warnings.append("jsonschema not installed; used built-in subset validator.")
        _validate_fallback(data, schema, "$", errors)

    return CheckResult(
        name=f"schema:{schema_path.name}",
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
