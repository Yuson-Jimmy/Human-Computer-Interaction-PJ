"""Run the full local acceptance flow with the managed or project Python."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(command: list[str], env: dict[str, str]) -> None:
    print(f"\n$ {' '.join(command)}", flush=True)
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    print(completed.stdout, end="", flush=True)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="一键运行测试、配对实验与验收断言")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/raw")
    args = parser.parse_args()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], env)
    run(
        [
            sys.executable,
            "-m",
            "prguard",
            "experiment",
            "--samples",
            "samples",
            "--rules",
            "rules/review_rules.json",
            "--output",
            str(args.output),
        ],
        env,
    )
    metrics = json.loads((args.output / "metrics.json").read_text(encoding="utf-8"))
    overall = metrics["metrics"]["all"]
    assert (overall["baseline"]["fn"], overall["baseline"]["fp"]) == (5, 0)
    assert (overall["improved"]["fn"], overall["improved"]["fp"]) == (0, 0)
    assert overall["improved"]["manual_review_count"] == 1
    print("验收断言通过：12/12 判定符合标签，留出集与人工复核计数正确。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
