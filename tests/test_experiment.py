from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from prguard.experiment import calculate_metrics, run_experiment

ROOT = Path(__file__).resolve().parents[1]


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tempdir = tempfile.TemporaryDirectory()
        cls.output = run_experiment(ROOT / "samples", ROOT / "rules/review_rules.json", cls.tempdir.name)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tempdir.cleanup()

    def test_manifest_has_balanced_frozen_splits(self) -> None:
        manifest = json.loads((ROOT / "samples/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["samples"]), 12)
        for split in ("development", "holdout"):
            rows = [row for row in manifest["samples"] if row["split"] == split]
            self.assertEqual(sum(row["expected"] == "pass" for row in rows), 2 if split == "holdout" else 4)
            self.assertEqual(sum(row["expected"] == "block" for row in rows), 2 if split == "holdout" else 4)

    def test_overall_counts_are_reproducible(self) -> None:
        baseline = self.output["metrics"]["all"]["baseline"]
        improved = self.output["metrics"]["all"]["improved"]
        self.assertEqual((baseline["tp"], baseline["fn"], baseline["fp"], baseline["tn"]), (1, 5, 0, 6))
        self.assertEqual((improved["tp"], improved["fn"], improved["fp"], improved["tn"]), (6, 0, 0, 6))
        self.assertEqual(improved["manual_review_count"], 1)

    def test_holdout_is_reported_separately(self) -> None:
        holdout = self.output["metrics"]["holdout"]
        self.assertEqual(holdout["baseline"]["miss_rate"], 1.0)
        self.assertEqual(holdout["improved"]["miss_rate"], 0.0)
        self.assertEqual(holdout["improved"]["total"], 4)

    def test_raw_outputs_retain_commit_and_reasons(self) -> None:
        improved = json.loads((Path(self.tempdir.name) / "improved.json").read_text(encoding="utf-8"))
        self.assertEqual(len(improved["results"]), 12)
        for row in improved["results"]:
            self.assertRegex(row["target_commit"], r"^[0-9a-f]{40}$")
            self.assertIn("label_basis", row)
        stale = next(row for row in improved["results"] if row["sample_id"] == "dev-stale-test")
        self.assertEqual(stale["reasons"][0]["code"], "STALE_TEST_COMMIT")

    def test_metrics_keep_zero_denominator_undefined(self) -> None:
        metrics = calculate_metrics([])
        self.assertIsNone(metrics["miss_rate"])
        self.assertIsNone(metrics["false_block_rate"])
        self.assertIsNone(metrics["median_duration_ms"])


if __name__ == "__main__":
    unittest.main()
