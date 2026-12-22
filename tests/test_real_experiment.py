from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from prguard.gate import baseline_gate, improved_gate, load_rules, load_sample
from scripts.reproduce_real import replay_log_reference

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "real-experiment/samples"
RULES = load_rules(ROOT / "real-experiment/review_rules.json")


class RealExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_sample(SAMPLES / "manifest.json")

    def test_twelve_real_targets_resolve_in_git(self) -> None:
        self.assertEqual(len(self.manifest["samples"]), 12)
        for entry in self.manifest["samples"]:
            for kind in ("baseline_commit", "target_commit"):
                result = subprocess.run(
                    ["git", "rev-parse", f"{entry[kind]}^{{commit}}"],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertEqual(result.stdout.strip(), entry[kind])

    def test_real_samples_have_balanced_labels_and_correct_decisions(self) -> None:
        counts = {"development": {"pass": 0, "block": 0}, "holdout": {"pass": 0, "block": 0}}
        for entry in self.manifest["samples"]:
            counts[entry["split"]][entry["expected"]] += 1
            sample = load_sample(SAMPLES / f"{entry['id']}.json")
            improved = improved_gate(sample, RULES)
            if entry["expected"] == "pass":
                self.assertEqual(improved["decision"], "pass")
            else:
                self.assertIn(improved["decision"], ("block", "review"))
        self.assertEqual(counts["development"], {"pass": 4, "block": 4})
        self.assertEqual(counts["holdout"], {"pass": 2, "block": 2})

    def test_original_logs_match_hash_and_evidence_commit(self) -> None:
        tested = 0
        for entry in self.manifest["samples"]:
            sample = load_sample(SAMPLES / f"{entry['id']}.json")
            for test in sample["evidence"]["tests"]:
                path = ROOT / test["log_path"]
                attribute = subprocess.run(
                    ["git", "check-attr", "text", "--", test["log_path"]],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertEqual(
                    attribute.stdout.strip(),
                    f"{test['log_path']}: text: unset",
                    "原始日志必须禁止换行符转换，才能保持已登记的 SHA-256",
                )
                content = path.read_bytes()
                self.assertEqual(hashlib.sha256(content).hexdigest(), test["log_sha256"])
                self.assertIn(f"commit={test['commit']}", content.decode("utf-8"))
                tested += 1
        self.assertEqual(tested, 11)

    def test_external_replay_log_path_is_output_relative(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            output = Path(tempdir) / "runner-temp" / "prguard-real-replay"
            destination = output / "logs" / "dev-real-calculator.log"
            self.assertEqual(
                replay_log_reference(destination, output),
                "logs/dev-real-calculator.log",
            )

    def test_failed_and_stale_cases_use_real_distinct_commits(self) -> None:
        failed = load_sample(SAMPLES / "dev-real-failed-test.json")
        stale = load_sample(SAMPLES / "dev-real-stale-test.json")
        self.assertEqual(failed["evidence"]["tests"][0]["status"], "failed")
        self.assertIn("2 != 2.5", failed["evidence"]["tests"][0]["log"])
        self.assertEqual(stale["evidence"]["tests"][0]["commit"], stale["baseline_commit"])
        self.assertNotEqual(stale["baseline_commit"], stale["target_commit"])
        self.assertEqual(baseline_gate(stale)["decision"], "pass")


if __name__ == "__main__":
    unittest.main()
