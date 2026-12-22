"""Verify fixture-claimed human approval against GitHub PR reviews."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def verify(evidence: dict, reviews: list[dict]) -> None:
    human = evidence.get("human_review")
    if not isinstance(human, dict):
        return
    target = evidence["target_commit"]
    for review in reviews:
        if (
            review.get("author", {}).get("login") == human.get("reviewer")
            and review.get("state") == "APPROVED"
            and review.get("commit", {}).get("oid") == target
        ):
            print(f"已核验 GitHub 批准：{human['reviewer']} @ {target}")
            return
    raise ValueError("高风险人工批准没有匹配当前提交的 GitHub APPROVED 审阅记录。")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("pr_json", type=Path)
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    payload = json.loads(args.pr_json.read_text(encoding="utf-8"))
    verify(evidence, payload.get("reviews", []))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, json.JSONDecodeError) as error:
        raise SystemExit(f"人工复核身份验证失败：{error}")
