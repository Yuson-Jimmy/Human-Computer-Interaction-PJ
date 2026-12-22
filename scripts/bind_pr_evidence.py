"""Bind untrusted PR evidence to the actual base, head, and git diff."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess


def actual_changes(baseline: str, target: str) -> list[dict]:
    completed = subprocess.run(
        ["git", "diff", "--numstat", baseline, target],
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise ValueError(completed.stderr.strip())
    changes = []
    for line in completed.stdout.splitlines():
        added, deleted, file = line.split("\t", 2)
        if added == "-" or deleted == "-":
            raise ValueError(f"二进制文件需要人工复核：{file}")
        changes.append({"file": file, "added": int(added), "deleted": int(deleted)})
    return changes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = json.loads(args.evidence.read_text(encoding="utf-8"))
    value["baseline_commit"] = args.baseline
    value["target_commit"] = args.target
    value["actual_changes"] = actual_changes(args.baseline, args.target)
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"证据已绑定真实差异：{args.baseline} -> {args.target}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, json.JSONDecodeError) as error:
        raise SystemExit(f"证据绑定失败：{error}")
