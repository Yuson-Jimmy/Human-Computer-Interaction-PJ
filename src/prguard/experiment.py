"""Paired baseline/improved experiment and reproducible metric calculation."""

from __future__ import annotations

import json
from pathlib import Path
import statistics
import time
from typing import Any, Iterable

from .gate import baseline_gate, improved_gate, load_rules, load_sample

MODEL_SETTINGS = {
    "mode": "recorded-review-replay",
    "agent": "Kimi Review Skill 1.0.0",
    "live_model_calls": False,
    "note": "两组使用同一批已记录审查；正式对照只改变门禁规则。",
}


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def calculate_metrics(results: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows = list(results)
    tp = sum(row["expected"] == "block" and row["decision"] in ("block", "review") for row in rows)
    fn = sum(row["expected"] == "block" and row["decision"] == "pass" for row in rows)
    fp = sum(row["expected"] == "pass" and row["decision"] in ("block", "review") for row in rows)
    tn = sum(row["expected"] == "pass" and row["decision"] == "pass" for row in rows)
    durations = [row["duration_ms"] for row in rows]
    return {
        "total": len(rows),
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "correct": tp + tn,
        "miss_rate": _ratio(fn, tp + fn),
        "false_block_rate": _ratio(fp, fp + tn),
        "manual_review_count": sum(row["decision"] == "review" for row in rows),
        "manual_review_rate": _ratio(sum(row["decision"] == "review" for row in rows), len(rows)),
        "median_duration_ms": statistics.median(durations) if durations else None,
    }


def _result_record(sample_id: str, sample: dict[str, Any], manifest_entry: dict[str, Any], result: dict[str, Any], duration_ms: float) -> dict[str, Any]:
    return {
        "sample_id": sample_id,
        "split": manifest_entry["split"],
        "label_basis": manifest_entry["label_basis"],
        "expected": manifest_entry["expected"],
        "baseline_commit": sample.get("baseline_commit"),
        "target_commit": sample.get("target_commit"),
        "decision": result["decision"],
        "reasons": result["reasons"],
        "duration_ms": round(duration_ms, 6),
    }


def run_experiment(
    samples_dir: str | Path,
    rules_path: str | Path,
    output_dir: str | Path | None = None,
) -> dict[str, Any]:
    samples_dir = Path(samples_dir)
    manifest = load_sample(samples_dir / "manifest.json")
    rules = load_rules(rules_path)
    baseline_rows: list[dict[str, Any]] = []
    improved_rows: list[dict[str, Any]] = []

    for entry in manifest["samples"]:
        sample_id = entry["id"]
        sample = load_sample(samples_dir / f"{sample_id}.json")
        start = time.perf_counter()
        baseline_result = baseline_gate(sample)
        baseline_duration = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        improved_result = improved_gate(sample, rules)
        improved_duration = (time.perf_counter() - start) * 1000
        baseline_rows.append(_result_record(sample_id, sample, entry, baseline_result, baseline_duration))
        improved_rows.append(_result_record(sample_id, sample, entry, improved_result, improved_duration))

    groups: dict[str, Any] = {}
    for split in ("all", "development", "holdout"):
        selector = (lambda row: True) if split == "all" else (lambda row, name=split: row["split"] == name)
        groups[split] = {
            "baseline": calculate_metrics(filter(selector, baseline_rows)),
            "improved": calculate_metrics(filter(selector, improved_rows)),
        }
    output = {
        "schema_version": "1",
        "experiment_id": manifest["experiment_id"],
        "sample_manifest_version": manifest["version"],
        "positive_class": "block",
        "review_counts_as_intercepted": True,
        "model_settings": MODEL_SETTINGS,
        "metrics": groups,
    }
    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        baseline_payload = {
            "schema_version": "1",
            "workflow": "baseline-v0",
            "model_settings": MODEL_SETTINGS,
            "results": baseline_rows,
        }
        improved_payload = {
            "schema_version": "1",
            "workflow": rules["version"],
            "model_settings": MODEL_SETTINGS,
            "results": improved_rows,
        }
        (output_dir / "baseline.json").write_text(
            json.dumps(baseline_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (output_dir / "improved.json").write_text(
            json.dumps(improved_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (output_dir / "metrics.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return output
