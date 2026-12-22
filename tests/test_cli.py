from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from prguard.cli import main
from prguard.gate import load_sample

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, arguments: list[str]) -> tuple[int, dict]:
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(arguments)
        return exit_code, json.loads(output.getvalue())

    def test_pass_returns_zero(self) -> None:
        code, result = self.run_cli(["check", str(ROOT / "samples/dev-normal-feature.json"), "--rules", str(ROOT / "rules/review_rules.json")])
        self.assertEqual(code, 0)
        self.assertEqual(result["decision"], "pass")

    def test_block_returns_ten_and_can_write_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "decision.json"
            code, result = self.run_cli(["check", str(ROOT / "samples/holdout-missing-tests.json"), "--rules", str(ROOT / "rules/review_rules.json"), "--output", str(destination)])
            self.assertEqual(code, 10)
            self.assertEqual(result["decision"], "block")
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8")), result)

    def test_review_returns_ten(self) -> None:
        code, result = self.run_cli(["check", str(ROOT / "samples/dev-high-risk-unreviewed.json"), "--rules", str(ROOT / "rules/review_rules.json")])
        self.assertEqual(code, 10)
        self.assertEqual(result["decision"], "review")


if __name__ == "__main__":
    unittest.main()
