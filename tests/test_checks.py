from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from checks.ambiguity_check import check_ambiguous_terms
from checks.schema_check import validate_json_against_schema
from checks.traceability_check import (
    check_srs_traceability,
    check_sys_traceability,
    check_test_traceability,
    generate_rtm_markdown,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"


class ChecksSelfTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sys_req = {
            "document_type": "sys_req",
            "version": "1.0.0",
            "stakeholder_requirements": [
                {
                    "id": "STK-001",
                    "status": "active",
                    "category": "life_counter",
                    "statement": "ライフカウンターの初期値は40とする。",
                }
            ],
            "requirements": [
                {
                    "id": "SYS-001",
                    "status": "active",
                    "title": "初期ライフ値",
                    "category": "functional",
                    "priority": "must",
                    "source_ids": ["STK-001"],
                    "statement": "ゲーム開始時、各参加者のライフカウンターを40に設定する。",
                    "acceptance_criteria": ["参加者作成直後のライフ値が40である。"],
                    "verification_method": "test",
                }
            ],
            "out_of_scope": [],
            "assumptions": [],
            "open_questions": [],
        }
        self.sw_req = {
            "document_type": "sw_req",
            "version": "1.0.0",
            "architecture_boundary": {
                "dependency_rule": "Core層はdiscord.pyをimportしない。",
                "core_modules": [
                    {
                        "name": "life_counter",
                        "path": "src/core/life_counter.py",
                        "responsibility": "ライフカウンター状態管理と範囲制限。",
                        "public_interfaces": ["create_game(player_ids: list[str]) -> GameState"],
                    }
                ],
                "adapter_modules": [
                    {
                        "name": "discord_bot",
                        "path": "src/adapters/discord_bot.py",
                        "responsibility": "Discord SlashコマンドとEmbed表示。",
                        "public_interfaces": ["LifeCounterBot"],
                    }
                ],
            },
            "requirements": [
                {
                    "id": "SRS-001",
                    "status": "active",
                    "title": "初期ライフ値40の設定",
                    "layer": "core",
                    "module_names": ["life_counter"],
                    "category": "functional",
                    "parent_ids": ["SYS-001"],
                    "statement": "create_game()は各参加者の初期ライフ値を40で初期化する。",
                    "inputs": ["player_ids: list[str] (2..5件)"],
                    "outputs": ["GameState"],
                    "error_behavior": "参加者数が2未満または5超過の場合はValueErrorを送出する。",
                    "constraints": ["範囲は0..256"],
                }
            ],
            "data_definitions": [
                {
                    "name": "life",
                    "type_spec": "int",
                    "range_or_rule": "0 <= life <= 256 (initial=40)",
                }
            ],
        }
        self.test_spec = {
            "document_type": "test_spec",
            "version": "1.0.0",
            "test_cases": [
                {
                    "id": "TC-001",
                    "status": "active",
                    "title": "初期ライフ値が40であること",
                    "level": "unit_sil",
                    "perspective": "normal",
                    "target_ids": ["SRS-001"],
                    "preconditions": ["参加者2名を指定する"],
                    "steps": ["create_game(['p1', 'p2'])を呼び出す"],
                    "expected_result": "p1とp2のライフ値が40である。",
                    "automation_type": "automated",
                }
            ],
        }

    def test_valid_schemas(self) -> None:
        self.assertTrue(
            validate_json_against_schema(self.sys_req, SCHEMAS / "sys_req.schema.json").passed
        )
        self.assertTrue(
            validate_json_against_schema(self.sw_req, SCHEMAS / "sw_req.schema.json").passed
        )
        self.assertTrue(
            validate_json_against_schema(self.test_spec, SCHEMAS / "test_spec.schema.json").passed
        )

    def test_invalid_schema_caught(self) -> None:
        bad = dict(self.test_spec)
        bad["extra_key"] = True
        res = validate_json_against_schema(bad, SCHEMAS / "test_spec.schema.json")
        self.assertFalse(res.passed)
        self.assertTrue(any("extra_key" in e for e in res.errors))

    def test_traceability_and_rtm(self) -> None:
        self.assertTrue(check_sys_traceability(self.sys_req).passed)
        self.assertTrue(check_srs_traceability(self.sys_req, self.sw_req).passed)
        self.assertTrue(check_test_traceability(self.sw_req, self.test_spec).passed)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "rtm.md"
            md = generate_rtm_markdown(self.sys_req, self.sw_req, self.test_spec, out)
            self.assertTrue(out.exists())
            self.assertIn("[SYS-001](#sys-001)", md)
            self.assertIn("[SRS-001](#srs-001)", md)
            self.assertIn("[TC-001](#tc-001)", md)

    def test_traceability_detects_orphan_and_dangling(self) -> None:
        bad_srs = {
            "requirements": [
                {
                    "id": "SRS-001",
                    "status": "active",
                    "parent_ids": ["SYS-999"],
                }
            ]
        }
        res = check_srs_traceability(self.sys_req, bad_srs)
        self.assertFalse(res.passed)
        self.assertTrue(any("dangling parent_id SYS-999" in e for e in res.errors))
        self.assertTrue(any("SYS SYS-001: orphan" in e for e in res.errors))

    def test_srs_module_names_check(self) -> None:
        bad_sw_req = {
            "architecture_boundary": self.sw_req["architecture_boundary"],
            "requirements": [
                {
                    "id": "SRS-001",
                    "status": "active",
                    "layer": "core",
                    "module_names": ["discord_bot", "ghost_module"],
                    "parent_ids": ["SYS-001"],
                }
            ],
        }
        res = check_srs_traceability(self.sys_req, bad_sw_req)
        self.assertFalse(res.passed)
        self.assertTrue(any("unknown module_name 'ghost_module'" in e for e in res.errors))
        self.assertTrue(any("not in core_modules" in e for e in res.errors))
        self.assertTrue(any("Module 'life_counter'" in w for w in res.warnings))

    def test_ambiguity_check(self) -> None:
        noisy = {
            "requirements": [
                {
                    "id": "SYS-001",
                    "statement": "エラー発生時は適切に再試行する。",
                }
            ]
        }
        res = check_ambiguous_terms(noisy, ["適切に", "高速に"])
        self.assertFalse(res.passed)
        self.assertTrue(any("適切に" in e for e in res.errors))


if __name__ == "__main__":
    unittest.main()
