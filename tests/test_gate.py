from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest

from prguard.gate import baseline_gate, improved_gate, load_rules, load_sample

ROOT = Path(__file__).resolve().parents[1]
RULES = load_rules(ROOT / "rules/review_rules.json")


def sample(name: str = "dev-normal-feature") -> dict:
    return load_sample(ROOT / "samples" / f"{name}.json")


def codes(result: dict) -> set[str]:
    return {reason["code"] for reason in result["reasons"]}


class BaselineGateTests(unittest.TestCase):
    def test_baseline_allows_stale_test(self) -> None:
        self.assertEqual(baseline_gate(sample("dev-stale-test"))["decision"], "pass")

    def test_baseline_allows_missing_tests(self) -> None:
        self.assertEqual(baseline_gate(sample("holdout-missing-tests"))["decision"], "pass")

    def test_baseline_blocks_explicit_failure(self) -> None:
        result = baseline_gate(sample("dev-failed-test"))
        self.assertEqual(result["decision"], "block")
        self.assertIn("TEST_FAILURE", codes(result))


class ImprovedGateTests(unittest.TestCase):
    def assertBlock(self, name: str, code: str) -> None:
        result = improved_gate(sample(name), RULES)
        self.assertEqual(result["decision"], "block")
        self.assertIn(code, codes(result))

    def test_valid_change_passes(self) -> None:
        result = improved_gate(sample(), RULES)
        self.assertEqual(result["decision"], "pass")
        self.assertEqual(result["reasons"], [])

    def test_stale_test_is_blocked(self) -> None:
        self.assertBlock("dev-stale-test", "STALE_TEST_COMMIT")

    def test_failed_test_is_blocked(self) -> None:
        self.assertBlock("dev-failed-test", "REQUIRED_TEST_NOT_PASSED")

    def test_missing_tests_are_blocked(self) -> None:
        self.assertBlock("holdout-missing-tests", "MISSING_TEST_EVIDENCE")

    def test_expired_evidence_is_blocked(self) -> None:
        self.assertBlock("holdout-expired-evidence", "EXPIRED_EVIDENCE")

    def test_missing_agent_review_is_blocked_without_cascading_noise(self) -> None:
        result = improved_gate(sample("dev-missing-agent"), RULES)
        self.assertEqual(result["decision"], "block")
        self.assertEqual(codes(result), {"MISSING_AGENT_REVIEW"})

    def test_unreviewed_high_risk_change_waits_for_human(self) -> None:
        result = improved_gate(sample("dev-high-risk-unreviewed"), RULES)
        self.assertEqual(result["decision"], "review")
        self.assertEqual(codes(result), {"HUMAN_REVIEW_REQUIRED"})

    def test_approved_high_risk_change_passes(self) -> None:
        self.assertEqual(improved_gate(sample("holdout-high-risk-approved"), RULES)["decision"], "pass")

    def test_rejected_high_risk_change_is_blocked(self) -> None:
        changed = sample("holdout-high-risk-approved")
        changed["human_review"]["decision"] = "rejected"
        result = improved_gate(changed, RULES)
        self.assertEqual(result["decision"], "block")
        self.assertIn("HUMAN_REVIEW_REJECTED", codes(result))

    def test_stale_human_review_is_blocked(self) -> None:
        changed = sample("holdout-high-risk-approved")
        changed["human_review"]["commit"] = changed["baseline_commit"]
        result = improved_gate(changed, RULES)
        self.assertEqual(result["decision"], "block")
        self.assertIn("STALE_HUMAN_REVIEW", codes(result))

    def test_head_commit_mismatch_is_blocked(self) -> None:
        changed = sample()
        result = improved_gate(changed, RULES, head_commit=changed["baseline_commit"])
        self.assertEqual(result["decision"], "block")
        self.assertIn("TARGET_COMMIT_MISMATCH", codes(result))

    def test_wrong_rule_version_is_blocked(self) -> None:
        changed = sample()
        changed["rule_version"] = "0.9.0"
        result = improved_gate(changed, RULES)
        self.assertIn("RULE_VERSION_MISMATCH", codes(result))

    def test_wrong_required_command_is_blocked(self) -> None:
        changed = sample()
        changed["evidence"]["tests"][0]["command"] = "python -m unittest tests.test_gate"
        result = improved_gate(changed, RULES)
        self.assertIn("MISSING_REQUIRED_TEST", codes(result))

    def test_change_scope_mismatch_is_blocked(self) -> None:
        changed = sample()
        changed["evidence"]["changed_files"] = ["src/unrelated.py"]
        result = improved_gate(changed, RULES)
        self.assertIn("CHANGE_SCOPE_MISMATCH", codes(result))

    def test_high_severity_finding_is_blocked(self) -> None:
        changed = sample()
        changed["agent_review"]["findings"] = [
            {
                "type": "behavior-regression",
                "severity": "high",
                "file": "src/calculator.py",
                "line": 12,
                "evidence": "除零输入会抛出异常。",
                "verification": "运行 test_divide_by_zero。",
            }
        ]
        result = improved_gate(changed, RULES)
        self.assertIn("BLOCKING_REVIEW_FINDING", codes(result))

    def test_finding_without_line_is_blocked(self) -> None:
        changed = sample()
        changed["agent_review"]["findings"] = [
            {
                "type": "test-gap",
                "severity": "low",
                "file": "src/calculator.py",
                "evidence": "缺少边界测试。",
                "verification": "补充测试。",
            }
        ]
        result = improved_gate(changed, RULES)
        self.assertIn("INVALID_REVIEW_FINDING", codes(result))

    def test_stale_nonrequired_test_is_blocked_once(self) -> None:
        changed = sample()
        extra = deepcopy(changed["evidence"]["tests"][0])
        extra["name"] = "integration"
        extra["command"] = "python integration.py"
        extra["commit"] = changed["baseline_commit"]
        changed["evidence"]["tests"].append(extra)
        result = improved_gate(changed, RULES)
        stale = [reason for reason in result["reasons"] if reason["code"] == "STALE_TEST_COMMIT"]
        self.assertEqual(len(stale), 1)

    def test_malformed_lists_do_not_crash(self) -> None:
        changed = sample()
        changed["actual_changes"] = "not-a-list"
        changed["evidence"] = {"changed_files": [{}], "tests": "not-a-list"}
        result = improved_gate(changed, RULES)
        self.assertEqual(result["decision"], "block")
        self.assertIn("INVALID_CHANGES", codes(result))

    def test_naive_timestamp_is_rejected(self) -> None:
        changed = sample()
        changed["evaluated_at"] = "2026-12-01 12:00:00"
        result = improved_gate(changed, RULES)
        self.assertIn("INVALID_TIMESTAMP", codes(result))

    def test_docs_feedback_sample_passes_current_rule(self) -> None:
        self.assertEqual(improved_gate(sample("iteration-docs-feedback"), RULES)["decision"], "pass")


if __name__ == "__main__":
    unittest.main()
