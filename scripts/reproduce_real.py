"""Replay real evidence against historical commits in isolated Git worktrees."""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import time

from prguard.experiment import run_experiment
from prguard.gate import load_sample

ROOT = Path(__file__).resolve().parents[1]
WORKTREES = ROOT / ".tmp/real-worktrees"


def run_git(*arguments: str, capture: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        check=False,
    )


def require_git(*arguments: str) -> str:
    result = run_git(*arguments)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(arguments)} 失败：{result.stderr}")
    return result.stdout


def numstat(baseline: str, target: str) -> list[dict]:
    rows = []
    for line in require_git("diff", "--numstat", baseline, target).splitlines():
        added, deleted, file = line.split("\t", 2)
        rows.append({"file": file, "added": int(added), "deleted": int(deleted)})
    return rows


def replay_log_reference(log_destination: Path, output: Path) -> str:
    """返回相对于复验输出目录的可移植路径，支持 RUNNER_TEMP 等仓库外目录。"""
    return log_destination.resolve().relative_to(output.resolve()).as_posix()


def replay_test(sample: dict, sample_id: str, output: Path) -> dict:
    tests = sample["evidence"]["tests"]
    if not tests:
        marker = (ROOT / f"artifacts/real/logs/{sample_id}.log").read_text(encoding="utf-8")
        assert "target_test_run=false" in marker
        return {"sample_id": sample_id, "executed": False, "reason": "missing-test-evidence"}

    test = tests[0]
    evidence_commit = test["commit"]
    source_path = ROOT / test["log_path"]
    source_bytes = source_path.read_bytes()
    source_text = source_path.read_text(encoding="utf-8")
    assert hashlib.sha256(source_bytes).hexdigest() == test["log_sha256"]
    assert source_text == test["log"]
    assert f"commit={evidence_commit}" in source_text
    assert require_git("rev-parse", f"{evidence_commit}^{{commit}}").strip() == evidence_commit

    worktree = WORKTREES / sample_id
    worktree.parent.mkdir(parents=True, exist_ok=True)
    if worktree.exists():
        raise RuntimeError(f"复验工作树已存在：{worktree}")
    added = False
    try:
        add_result = run_git("worktree", "add", "--detach", str(worktree), evidence_commit)
        if add_result.returncode != 0:
            raise RuntimeError(add_result.stderr)
        added = True
        command = shlex.split(test["command"])
        start = time.perf_counter()
        completed = subprocess.run(
            command,
            cwd=worktree,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        duration_ms = (time.perf_counter() - start) * 1000
        expected_status = test["status"]
        if expected_status == "passed":
            assert completed.returncode == 0, f"{sample_id} 预期通过，实际退出码 {completed.returncode}"
        elif expected_status == "failed":
            assert completed.returncode != 0, f"{sample_id} 预期失败但测试通过"
        else:
            raise AssertionError(f"不支持的复验状态：{expected_status}")
        replay_log = (
            f"sample={sample_id}\ncommit={evidence_commit}\ncommand={test['command']}\n"
            f"{completed.stdout}\nexit_code={completed.returncode}\nduration_ms={duration_ms:.6f}\n"
        )
        log_destination = output / "logs" / f"{sample_id}.log"
        log_destination.parent.mkdir(parents=True, exist_ok=True)
        log_destination.write_text(replay_log, encoding="utf-8")
        return {
            "sample_id": sample_id,
            "executed": True,
            "evidence_commit": evidence_commit,
            "target_commit": sample["target_commit"],
            "is_target_commit": evidence_commit == sample["target_commit"],
            "status": expected_status,
            "exit_code": completed.returncode,
            "duration_ms": round(duration_ms, 6),
            "source_log_sha256": test["log_sha256"],
            "replay_log": replay_log_reference(log_destination, output),
        }
    finally:
        if added:
            removed = run_git("worktree", "remove", "--force", str(worktree))
            if removed.returncode != 0:
                raise RuntimeError(f"清理工作树失败：{removed.stderr}")


def main() -> int:
    parser = argparse.ArgumentParser(description="在真实历史提交上复验测试并重新计算配对指标")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/real/replay")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = load_sample(ROOT / "real-experiment/samples/manifest.json")
    replay_rows = []
    for entry in manifest["samples"]:
        sample_id = entry["id"]
        sample = load_sample(ROOT / f"real-experiment/samples/{sample_id}.json")
        assert sample["baseline_commit"] == entry["baseline_commit"]
        assert sample["target_commit"] == entry["target_commit"]
        assert require_git("rev-parse", f"{sample['baseline_commit']}^{{commit}}").strip() == sample["baseline_commit"]
        assert require_git("rev-parse", f"{sample['target_commit']}^{{commit}}").strip() == sample["target_commit"]
        assert numstat(sample["baseline_commit"], sample["target_commit"]) == sample["actual_changes"]
        assert require_git("diff", sample["baseline_commit"], sample["target_commit"]).strip() + "\n" == sample["diff"]
        replay_rows.append(replay_test(sample, sample_id, args.output))
        print(f"{sample_id}: 真实差异与日志校验通过")

    metrics = run_experiment(
        ROOT / "real-experiment/samples",
        ROOT / "real-experiment/review_rules.json",
        args.output / "raw",
    )
    committed = json.loads((ROOT / "artifacts/real/raw/metrics.json").read_text(encoding="utf-8"))
    strip = lambda value: {
        split: {
            workflow: {key: item for key, item in values.items() if key != "median_duration_ms"}
            for workflow, values in workflows.items()
        }
        for split, workflows in value["metrics"].items()
    }
    assert strip(metrics) == strip(committed)
    executed = [row for row in replay_rows if row["executed"]]
    summary = {
        "experiment_id": manifest["experiment_id"],
        "replayed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "device": manifest["environment"],
        "sample_count": len(replay_rows),
        "test_runs": len(executed),
        "target_commit_test_runs": sum(row["is_target_commit"] for row in executed),
        "baseline_commit_test_runs": sum(not row["is_target_commit"] for row in executed),
        "missing_test_runs": sum(not row["executed"] for row in replay_rows),
        "passed_test_runs": sum(row["status"] == "passed" for row in executed),
        "failed_test_runs": sum(row["status"] == "failed" for row in executed),
        "median_replayed_test_duration_ms": sorted(row["duration_ms"] for row in executed)[len(executed) // 2],
        "results": replay_rows,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: value for key, value in summary.items() if key != "results"}, ensure_ascii=False, indent=2))
    print("真实历史提交复验与配对指标比对全部通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
