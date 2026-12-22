"""Reproduce the v0.1 false block and the v1.0 correction on one sample."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

from prguard.gate import improved_gate, load_rules, load_sample

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    original = load_sample(ROOT / "samples/iteration-docs-feedback.json")
    before_sample = deepcopy(original)
    before_sample["rule_version"] = "0.1.0"
    before = improved_gate(before_sample, load_rules(ROOT / "rules/history/review_rules_v0.1.json"))
    after = improved_gate(original, load_rules(ROOT / "rules/review_rules.json"))
    assert before["decision"] == "review"
    assert after["decision"] == "pass"
    output = {
        "sample_id": "iteration-docs-feedback",
        "included_in_formal_metrics": False,
        "before": before,
        "correction": "将统一 10 行人工复核阈值改为 300 行，并保留真正高风险路径规则。",
        "after": after,
    }
    destination = ROOT / "artifacts/iteration/docs-feedback.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
