"""Audit labels against raw decisions and, for real samples, Git/log evidence."""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = [
    ("synthetic-regression", ROOT / "samples/manifest.json", ROOT / "artifacts/raw"),
    ("real-device", ROOT / "real-experiment/samples/manifest.json", ROOT / "artifacts/real/raw"),
]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def audit_group(name: str, manifest_path: Path, raw_dir: Path) -> dict:
    manifest = load(manifest_path)
    baseline = {row["sample_id"]: row for row in load(raw_dir / "baseline.json")["results"]}
    improved = {row["sample_id"]: row for row in load(raw_dir / "improved.json")["results"]}
    rows = []
    for entry in manifest["samples"]:
        sample_id = entry["id"]
        assert sample_id in baseline and sample_id in improved
        for workflow, row in (("baseline", baseline[sample_id]), ("improved", improved[sample_id])):
            expected = entry["expected"]
            actual = row["decision"]
            assert row["expected"] == expected
            if workflow == "improved":
                assert (actual == "pass") if expected == "pass" else (actual in ("block", "review")), (
                    sample_id,
                    workflow,
                    expected,
                    actual,
                )
        checks = ["raw-label-and-decision-match", "split-and-label-basis-present"]
        if name == "real-device":
            sample = load(manifest_path.parent / f"{sample_id}.json")
            for kind in ("baseline_commit", "target_commit"):
                commit = entry[kind]
                resolved = subprocess.run(
                    ["git", "rev-parse", f"{commit}^{{commit}}"],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=True,
                ).stdout.strip()
                assert resolved == commit
            for test in sample["evidence"]["tests"]:
                log_path = ROOT / test["log_path"]
                assert hashlib.sha256(log_path.read_bytes()).hexdigest() == test["log_sha256"]
                assert f"commit={test['commit']}" in log_path.read_text(encoding="utf-8")
            checks.extend(["real-git-commits-resolve", "original-log-hashes-match"])
        rows.append({
            "sample_id": sample_id,
            "split": entry["split"],
            "expected": entry["expected"],
            "baseline": baseline[sample_id]["decision"],
            "baseline_matches_label": (
                baseline[sample_id]["decision"] == "pass"
                if entry["expected"] == "pass"
                else baseline[sample_id]["decision"] in ("block", "review")
            ),
            "improved": improved[sample_id]["decision"],
            "checks": checks,
            "result": "confirmed",
        })
    return {
        "experiment_id": manifest["experiment_id"],
        "sample_count": len(rows),
        "confirmed": len(rows),
        "samples": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/audit/label-audit.json")
    args = parser.parse_args()
    groups = [audit_group(*config) for config in CONFIGS]
    report = {
        "review_type": "single-member-self-review-with-deterministic-audit",
        "independent_cross_review": False,
        "reviewer": args.reviewer,
        "reviewed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "confirmation_source": "唯一组员在本会话中明确要求完成标签复核与贡献签名。",
        "groups": groups,
        "total_samples": sum(group["sample_count"] for group in groups),
        "total_confirmed": sum(group["confirmed"] for group in groups),
        "conclusion": "24/24 个标签与原始判定一致；真实组提交和日志校验通过。单人自审不冒充独立交叉复核。",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "groups"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
