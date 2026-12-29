from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from backends.agy_backend import AgyBackend
from backends.base import LLMBackendError, LLMRequest

ROOT = Path(__file__).resolve().parent.parent


class AgyBackendTest(unittest.TestCase):
    def test_parse_real_agy_envelope(self) -> None:
        sample = {
            "conversation_id": "4a3cd4a0-0083-4dc4-844d-65d813399ffe",
            "status": "SUCCESS",
            "response": '{"findings":[],"spec_issue_suspected":false,"summary":"ok","verdict":"PASS"}\n',
            "duration_seconds": 2.405474,
            "num_turns": 1,
            "structured_output": {
                "findings": [],
                "spec_issue_suspected": False,
                "summary": "ok",
                "verdict": "PASS",
            },
            "usage": {"input_tokens": 12341, "output_tokens": 174, "total_tokens": 12515},
        }
        fake_proc = subprocess.CompletedProcess(
            args=["agy"], returncode=0, stdout=json.dumps(sample), stderr=""
        )
        backend = AgyBackend()
        with patch("backends.agy_backend.subprocess.run", return_value=fake_proc) as mock_run:
            resp = backend.generate(
                LLMRequest(
                    prompt="test",
                    schema_path=ROOT / "schemas" / "review_result.schema.json",
                    timeout_sec=60,
                    model="sample-model",
                    effort="low",
                )
            )
            called_cmd = mock_run.call_args.args[0]
            self.assertIn("60s", called_cmd)
            self.assertIn("--disable-slash-commands", called_cmd)
            self.assertIn("--model", called_cmd)
            self.assertIn("--effort", called_cmd)

        self.assertEqual(resp.data, sample["structured_output"])
        self.assertEqual(resp.usage, sample["usage"])
        self.assertAlmostEqual(resp.duration_seconds or 0.0, 2.405474)

    def test_non_success_status_raises(self) -> None:
        sample = {"status": "ERROR", "response": "boom"}
        fake_proc = subprocess.CompletedProcess(
            args=["agy"], returncode=0, stdout=json.dumps(sample), stderr=""
        )
        backend = AgyBackend()
        with patch("backends.agy_backend.subprocess.run", return_value=fake_proc):
            with self.assertRaises(LLMBackendError):
                backend.generate(LLMRequest(prompt="test"))


if __name__ == "__main__":
    unittest.main()
