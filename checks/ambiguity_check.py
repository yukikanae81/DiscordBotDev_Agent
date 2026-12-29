from __future__ import annotations

from typing import Any

from checks.schema_check import CheckResult

TARGET_FIELDS = {
    "statement",
    "acceptance_criteria",
    "error_behavior",
    "expected_result",
    "title",
    "constraints",
}


def _scan_value(
    value: Any,
    path: str,
    terms: list[str],
    errors: list[str],
) -> None:
    if isinstance(value, str):
        for term in terms:
            if term and term in value:
                errors.append(f"{path}: contains forbidden ambiguous term {term!r} in {value!r}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _scan_value(item, f"{path}[{idx}]", terms, errors)


def _walk(
    node: Any,
    path: str,
    terms: list[str],
    errors: list[str],
    item_id: str | None = None,
) -> None:
    if isinstance(node, dict):
        current_id = node.get("id") if isinstance(node.get("id"), str) else item_id
        for key, value in node.items():
            label = f"{current_id}.{key}" if current_id else f"{path}.{key}"
            if key in TARGET_FIELDS:
                _scan_value(value, label, terms, errors)
            elif isinstance(value, (dict, list)):
                _walk(value, label, terms, errors, item_id=current_id)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _walk(item, f"{path}[{idx}]", terms, errors, item_id=item_id)


def check_ambiguous_terms(data: dict[str, Any], forbidden_terms: list[str]) -> CheckResult:
    """Detect profile-defined forbidden ambiguous expressions in requirement/test fields."""
    errors: list[str] = []
    _walk(data, "$", forbidden_terms, errors)
    return CheckResult(
        name="ambiguity",
        passed=len(errors) == 0,
        errors=errors,
    )
