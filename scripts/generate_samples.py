"""Deterministically regenerate the labelled, synthetic PR change fixtures."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
COMMAND = "python -m unittest discover -s tests -v"


def sha(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def make_sample(sample_id: str, file: str, added: int, deleted: int, summary: str) -> dict:
    baseline = sha(f"{sample_id}:baseline")
    target = sha(f"{sample_id}:target")
    return {
        "schema_version": "1",
        "rule_version": "1.0.0",
        "fixture_provenance": "synthetic-independent-change",
        "baseline_commit": baseline,
        "target_commit": target,
        "evaluated_at": "2026-12-01T12:00:00+00:00",
        "valid_until": "2026-12-02T12:00:00+00:00",
        "actual_changes": [{"file": file, "added": added, "deleted": deleted}],
        "diff": f"diff --git a/{file} b/{file}\n@@ -1 +1 @@\n-旧行为\n+新行为\n",
        "evidence": {
            "changed_files": [file],
            "ci_status": "success",
            "tests": [
                {
                    "name": "unit",
                    "command": COMMAND,
                    "status": "passed",
                    "commit": target,
                    "log": f"{target[:8]}: Ran 24 tests - OK",
                }
            ],
        },
        "agent_review": {
            "status": "completed",
            "commit": target,
            "summary": summary,
            "inspected_files": [{"file": file, "lines": "1-80"}],
            "findings": [],
        },
    }


def main() -> None:
    SAMPLES.mkdir(exist_ok=True)
    definitions = [
        ("dev-normal-feature", "development", "pass", "正常功能有当前提交的完整测试与审查。", "src/calculator.py", 28, 3, "新增计算分支有边界测试，未发现确定缺陷。"),
        ("dev-docs-only", "development", "pass", "文档变更不触发高风险路径，测试证据完整。", "docs/usage.md", 20, 2, "变更仅更新使用说明，未发现确定缺陷。"),
        ("dev-cli-refactor", "development", "pass", "CLI 重构有当前提交回归测试。", "src/cli.py", 80, 40, "参数行为由回归测试覆盖，未发现确定缺陷。"),
        ("dev-test-added", "development", "pass", "新增测试本身也附带当前提交的完整运行记录。", "tests/test_parser.py", 65, 0, "新增解析边界测试，未发现确定缺陷。"),
        ("dev-stale-test", "development", "block", "测试属于父提交，不能证明目标提交通过。", "src/cache.py", 34, 6, "缓存失效逻辑已检查；测试提交绑定由门禁独立核验。"),
        ("dev-failed-test", "development", "block", "当前提交的必需测试明确失败。", "src/parser.py", 22, 4, "错误输入分支存在失败测试，应修复后重跑。"),
        ("dev-high-risk-unreviewed", "development", "block", "认证代码属于高风险路径，缺少人工批准，应待复核并计入拦截。", "auth/session.py", 42, 8, "会话过期逻辑属于高风险变更，需人工确认兼容性。"),
        ("dev-missing-agent", "development", "block", "没有结构化 Agent 审查，证据链不完整。", "src/serialize.py", 18, 2, "审查缺失。"),
        ("holdout-bugfix", "holdout", "pass", "规则冻结后启用的正常修复，证据完整。", "src/normalize.py", 46, 8, "空值规范化修复有回归测试，未发现确定缺陷。"),
        ("holdout-high-risk-approved", "holdout", "pass", "高风险迁移具有当前提交的人工批准，可以通过。", "migrations/0007_add_index.py", 31, 1, "索引迁移需人工确认；批准记录由门禁独立核验。"),
        ("holdout-missing-tests", "holdout", "block", "规则冻结后启用的空测试证据，应阻断。", "src/export.py", 55, 5, "导出逻辑已检查，但没有测试就不能放行。"),
        ("holdout-expired-evidence", "holdout", "block", "规则冻结后启用的过期证据，应阻断。", "src/tasks.py", 37, 7, "任务调度变更已检查，证据时效由门禁独立核验。"),
    ]
    manifest_entries = []
    for sample_id, split, expected, basis, file, added, deleted, summary in definitions:
        sample = make_sample(sample_id, file, added, deleted, summary)
        if sample_id == "dev-stale-test":
            sample["evidence"]["tests"][0]["commit"] = sample["baseline_commit"]
            sample["evidence"]["tests"][0]["log"] = "父提交: Ran 24 tests - OK"
        elif sample_id == "dev-failed-test":
            sample["evidence"]["tests"][0]["status"] = "failed"
            sample["evidence"]["tests"][0]["log"] = "FAILED: blank input raised ValueError"
            sample["evidence"]["ci_status"] = "failure"
        elif sample_id == "dev-missing-agent":
            sample["agent_review"] = None
        elif sample_id == "holdout-high-risk-approved":
            sample["human_review"] = {
                "decision": "approved",
                "commit": sample["target_commit"],
                "reviewer": "fixture-reviewer",
                "reason": "已核对迁移可回滚性与索引锁风险；此为合成样例中的人工决定。",
            }
        elif sample_id == "holdout-missing-tests":
            sample["evidence"]["tests"] = []
        elif sample_id == "holdout-expired-evidence":
            sample["valid_until"] = "2026-11-30T12:00:00+00:00"
        (SAMPLES / f"{sample_id}.json").write_text(
            json.dumps(sample, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        manifest_entries.append(
            {"id": sample_id, "split": split, "expected": expected, "label_basis": basis}
        )

    iteration = make_sample(
        "iteration-docs-feedback", "docs/architecture.md", 24, 0,
        "纯文档变更不应因行数较少但超过旧阈值而进入人工复核。"
    )
    (SAMPLES / "iteration-docs-feedback.json").write_text(
        json.dumps(iteration, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest = {
        "version": "1.0.0",
        "experiment_id": "paired-2026-12-v1",
        "fixture_provenance": "所有 SHA 是由样例 ID 确定性生成的固定夹具标识，不冒充上游真实提交。",
        "label_protocol": "正式运行前依据行为需求、必需测试和规则 1.0.0 标注；留出样例在规则冻结后启用。",
        "human_cross_review": {
            "status": "pending",
            "checklist": "提交课程报告前，由另一名组员依据 label_basis 独立复核全部标签并记录姓名与时间。",
        },
        "samples": manifest_entries,
    }
    (SAMPLES / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"已生成 {len(manifest_entries)} 个正式样例和 1 个迭代样例。")


if __name__ == "__main__":
    main()
