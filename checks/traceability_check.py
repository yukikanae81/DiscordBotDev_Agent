from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from checks.schema_check import CheckResult


def _anchor(item_id: str) -> str:
    return item_id.lower()


def _check_duplicate_ids(items: list[dict[str, Any]], label: str, errors: list[str]) -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    for item in items:
        item_id = item.get("id", "")
        if not item_id:
            errors.append(f"{label}: item missing id")
            continue
        if item_id in mapping:
            errors.append(f"{label}: duplicate id {item_id}")
        else:
            mapping[item_id] = item
    return mapping


def check_sys_traceability(sys_req: dict[str, Any]) -> CheckResult:
    """Validate STK <-> SYS traceability inside sys_req.json."""
    errors: list[str] = []
    warnings: list[str] = []

    stks = _check_duplicate_ids(sys_req.get("stakeholder_requirements", []), "STK", errors)
    syss = _check_duplicate_ids(sys_req.get("requirements", []), "SYS", errors)

    covered_stks: set[str] = set()
    for sys_id, item in syss.items():
        if item.get("status") != "active":
            continue
        for src in item.get("source_ids", []):
            if src not in stks:
                errors.append(f"SYS {sys_id}: dangling source_id {src} (not found in STK)")
            else:
                covered_stks.add(src)

    for oos in sys_req.get("out_of_scope", []):
        for src in oos.get("source_ids", []):
            if src not in stks:
                errors.append(f"out_of_scope: dangling source_id {src} (not found in STK)")
            else:
                covered_stks.add(src)

    for stk_id, item in stks.items():
        if item.get("status") == "active" and stk_id not in covered_stks:
            warnings.append(f"STK {stk_id}: not covered by any active SYS requirement or out_of_scope")

    return CheckResult(
        name="traceability:stk_sys",
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def check_srs_traceability(sys_req: dict[str, Any], sw_req: dict[str, Any]) -> CheckResult:
    """Validate SYS <-> SRS traceability."""
    errors: list[str] = []
    warnings: list[str] = []

    syss = _check_duplicate_ids(sys_req.get("requirements", []), "SYS", errors)
    srss = _check_duplicate_ids(sw_req.get("requirements", []), "SRS", errors)

    covered_syss: set[str] = set()
    for srs_id, item in srss.items():
        if item.get("status") != "active":
            continue
        for pid in item.get("parent_ids", []):
            if pid not in syss:
                errors.append(f"SRS {srs_id}: dangling parent_id {pid} (not found in SYS)")
            elif syss[pid].get("status") != "active":
                warnings.append(f"SRS {srs_id}: references deprecated SYS {pid}")
                covered_syss.add(pid)
            else:
                covered_syss.add(pid)

    for sys_id, item in syss.items():
        if item.get("status") == "active" and sys_id not in covered_syss:
            errors.append(f"SYS {sys_id}: orphan (no active SRS traces to it)")

    boundary = sw_req.get("architecture_boundary")
    if isinstance(boundary, dict):
        core_mods = {m["name"] for m in boundary.get("core_modules", []) if "name" in m}
        adapter_mods = {m["name"] for m in boundary.get("adapter_modules", []) if "name" in m}
        all_mods = core_mods | adapter_mods
        used_mods: set[str] = set()

        for srs_id, item in srss.items():
            if item.get("status") != "active":
                continue
            mod_names = item.get("module_names", [])
            layer = item.get("layer")
            if not mod_names:
                errors.append(f"SRS {srs_id}: missing module_names")
                continue
            for mname in mod_names:
                if mname not in all_mods:
                    errors.append(
                        f"SRS {srs_id}: unknown module_name {mname!r} "
                        "(not found in architecture_boundary)"
                    )
                    continue
                used_mods.add(mname)
                if layer == "core" and mname not in core_mods:
                    errors.append(
                        f"SRS {srs_id}: layer is 'core' but module {mname!r} is not in core_modules"
                    )
                elif layer == "adapter" and mname not in adapter_mods:
                    errors.append(
                        f"SRS {srs_id}: layer is 'adapter' but module {mname!r} "
                        "is not in adapter_modules"
                    )

        for mname in sorted(all_mods - used_mods):
            warnings.append(
                f"Module {mname!r}: defined in architecture_boundary but not assigned to any active SRS"
            )

    return CheckResult(
        name="traceability:sys_srs",
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def check_test_traceability(sw_req: dict[str, Any], test_spec: dict[str, Any]) -> CheckResult:
    """Validate SRS <-> TC traceability."""
    errors: list[str] = []
    warnings: list[str] = []

    srss = _check_duplicate_ids(sw_req.get("requirements", []), "SRS", errors)
    tcs = _check_duplicate_ids(test_spec.get("test_cases", []), "TC", errors)

    covered_srss: set[str] = set()
    for tc_id, item in tcs.items():
        if item.get("status") != "active":
            continue
        for tid in item.get("target_ids", []):
            if tid not in srss:
                errors.append(f"TC {tc_id}: dangling target_id {tid} (not found in SRS)")
            elif srss[tid].get("status") != "active":
                warnings.append(f"TC {tc_id}: references deprecated SRS {tid}")
                covered_srss.add(tid)
            else:
                covered_srss.add(tid)

    for srs_id, item in srss.items():
        if item.get("status") == "active" and srs_id not in covered_srss:
            errors.append(f"SRS {srs_id}: orphan (no active TC verifies it)")

    return CheckResult(
        name="traceability:srs_tc",
        passed=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def generate_rtm_markdown(
    sys_req: dict[str, Any] | None = None,
    sw_req: dict[str, Any] | None = None,
    test_spec: dict[str, Any] | None = None,
    output_path: Path | None = None,
) -> str:
    """Generate a human-readable Traceability Matrix (RTM) with internal anchor links."""
    stk_to_sys: dict[str, list[str]] = defaultdict(list)
    sys_to_srs: dict[str, list[str]] = defaultdict(list)
    srs_to_tc: dict[str, list[str]] = defaultdict(list)

    stks = sys_req.get("stakeholder_requirements", []) if sys_req else []
    syss = sys_req.get("requirements", []) if sys_req else []
    srss = sw_req.get("requirements", []) if sw_req else []
    tcs = test_spec.get("test_cases", []) if test_spec else []

    for s in syss:
        if s.get("status") == "active":
            for src in s.get("source_ids", []):
                stk_to_sys[src].append(s["id"])

    for r in srss:
        if r.get("status") == "active":
            for pid in r.get("parent_ids", []):
                sys_to_srs[pid].append(r["id"])

    for tc in tcs:
        if tc.get("status") == "active":
            for tid in tc.get("target_ids", []):
                srs_to_tc[tid].append(tc["id"])

    def fmt_links(ids: list[str]) -> str:
        if not ids:
            return "-"
        return ", ".join(f"[{i}](#{_anchor(i)})" for i in sorted(set(ids)))

    lines: list[str] = [
        "# Requirements Traceability Matrix (RTM)",
        "",
        "> 自動生成ファイルです。正本（JSON）の単方向参照から逆方向リンクを算出しています。",
        "> 手動で編集せず、`traceability_check.py` で再生成してください。",
        "",
    ]

    lines.extend([
        "## サマリー",
        "",
        "| 層 | 件数 (active) |",
        "|---|---|",
        f"| STK（要求仕様） | {sum(1 for x in stks if x.get('status') == 'active')} |",
        f"| SYS（システム要件） | {sum(1 for x in syss if x.get('status') == 'active')} |",
        f"| SRS（SW要求仕様） | {sum(1 for x in srss if x.get('status') == 'active')} |",
        f"| TC（テストケース） | {sum(1 for x in tcs if x.get('status') == 'active')} |",
        "",
    ])

    if stks:
        lines.extend([
            "## STK → SYS トレース",
            "",
            "| STK ID | カテゴリ | 内容 | 紐づく SYS |",
            "|---|---|---|---|",
        ])
        for item in stks:
            sid = item["id"]
            lines.append(
                f"| <a id=\"{_anchor(sid)}\"></a>{sid} | {item.get('category', '')} "
                f"| {item.get('statement', '')} | {fmt_links(stk_to_sys.get(sid, []))} |"
            )
        lines.append("")

    if syss:
        lines.extend([
            "## SYS → SRS → TC トレース",
            "",
            "| SYS ID | タイトル | 親 STK | 紐づく SRS | 紐づく TC |",
            "|---|---|---|---|---|",
        ])
        for item in syss:
            sys_id = item["id"]
            linked_srs = sorted(set(sys_to_srs.get(sys_id, [])))
            linked_tc: list[str] = []
            for r_id in linked_srs:
                linked_tc.extend(srs_to_tc.get(r_id, []))
            lines.append(
                f"| <a id=\"{_anchor(sys_id)}\"></a>{sys_id} | {item.get('title', '')} "
                f"| {fmt_links(item.get('source_ids', []))} | {fmt_links(linked_srs)} "
                f"| {fmt_links(linked_tc)} |"
            )
        lines.append("")

    if srss:
        lines.extend([
            "## SRS 詳細一覧",
            "",
            "| SRS ID | 層 | タイトル | 親 SYS | 検証 TC |",
            "|---|---|---|---|---|",
        ])
        for item in srss:
            srs_id = item["id"]
            lines.append(
                f"| <a id=\"{_anchor(srs_id)}\"></a>{srs_id} | {item.get('layer', '')} "
                f"| {item.get('title', '')} | {fmt_links(item.get('parent_ids', []))} "
                f"| {fmt_links(srs_to_tc.get(srs_id, []))} |"
            )
        lines.append("")

    if tcs:
        lines.extend([
            "## TC 詳細一覧",
            "",
            "| TC ID | レベル | 観点 | タイトル | 対象 SRS |",
            "|---|---|---|---|---|",
        ])
        for item in tcs:
            tc_id = item["id"]
            lines.append(
                f"| <a id=\"{_anchor(tc_id)}\"></a>{tc_id} | {item.get('level', '')} "
                f"| {item.get('perspective', '')} | {item.get('title', '')} "
                f"| {fmt_links(item.get('target_ids', []))} |"
            )
        lines.append("")

    content = "\n".join(lines)
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
    return content
