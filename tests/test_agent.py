from __future__ import annotations

import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from prguard.agent import AgentReviewError, build_review_prompt, run_kimi_review
from prguard.gate import load_sample

ROOT = Path(__file__).resolve().parents[1]


class KimiAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sample = load_sample(ROOT / "samples/dev-normal-feature.json")
        self.skill = ROOT / "skills/pr-review/SKILL.md"
        self.command = ["kimi", "--print", "{prompt}"]

    def completed(self, stdout: str, returncode: int = 0) -> subprocess.CompletedProcess:
        return subprocess.CompletedProcess(self.command, returncode, stdout=stdout, stderr="")

    def test_prompt_contains_skill_commit_and_diff(self) -> None:
        prompt = build_review_prompt(self.sample, self.skill)
        self.assertIn("PR Review Skill 1.0.0", prompt)
        self.assertIn(self.sample["target_commit"], prompt)
        self.assertIn("diff --git", prompt)

    @patch("prguard.agent.subprocess.run")
    def test_valid_json_is_returned_and_prompt_is_not_shell_interpolated(self, run) -> None:
        review = {
            "status": "completed",
            "commit": self.sample["target_commit"],
            "summary": "未发现缺陷。",
            "inspected_files": [{"file": "src/calculator.py", "lines": "1-20"}],
            "findings": [],
        }
        run.return_value = self.completed(json.dumps(review))
        self.assertEqual(run_kimi_review(self.sample, self.command, self.skill), review)
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertIn("PR Review Skill", run.call_args.args[0][2])

    @patch("prguard.agent.subprocess.run")
    def test_non_json_output_is_rejected(self, run) -> None:
        run.return_value = self.completed("看起来没有问题")
        with self.assertRaises(AgentReviewError):
            run_kimi_review(self.sample, self.command, self.skill)

    @patch("prguard.agent.subprocess.run")
    def test_wrong_commit_is_rejected(self, run) -> None:
        run.return_value = self.completed(json.dumps({"commit": self.sample["baseline_commit"]}))
        with self.assertRaises(AgentReviewError):
            run_kimi_review(self.sample, self.command, self.skill)

    def test_command_requires_exactly_one_prompt_placeholder(self) -> None:
        with self.assertRaises(AgentReviewError):
            run_kimi_review(self.sample, ["kimi", "--print"], self.skill)
        with self.assertRaises(AgentReviewError):
            run_kimi_review(self.sample, ["kimi", "{prompt}", "{prompt}"], self.skill)


if __name__ == "__main__":
    unittest.main()
