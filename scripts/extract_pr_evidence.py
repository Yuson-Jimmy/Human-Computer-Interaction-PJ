"""Extract the latest fenced prguard evidence object from gh pr view JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

PATTERN = re.compile(r"```prguard\s*(\{.*?\})\s*```", re.DOTALL)


def extract(comments: list[dict]) -> dict:
    candidates: list[dict] = []
    for comment in comments:
        body = comment.get("body", "")
        for match in PATTERN.finditer(body):
            value = json.loads(match.group(1))
            if not isinstance(value, dict):
                raise ValueError("PR 证据必须是 JSON 对象。")
            value["source_comment_author"] = comment.get("author", {}).get("login")
            candidates.append(value)
    if not candidates:
        raise ValueError("PR 评论中没有 ```prguard JSON 证据块。")
    return candidates[-1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pr_json", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.pr_json.read_text(encoding="utf-8"))
    evidence = extract(payload.get("comments", []))
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已提取最新 PR 证据评论。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, json.JSONDecodeError) as error:
        raise SystemExit(f"证据提取失败：{error}")
