"""Deterministic baseline and improved PR gate implementations."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


def load_rules(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def load_sample(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def _reason(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def _result(workflow: str, decision: str, target: Any, reasons: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "workflow": workflow,
        "decision": decision,
        "target_commit": target if isinstance(target, str) else None,
        "reasons": reasons,
    }


def baseline_gate(sample: dict[str, Any]) -> dict[str, Any]:
    """Reproduce the old workflow: only an explicitly failed test blocks."""
    target = sample.get("target_commit")
    evidence = sample.get("evidence")
    tests = evidence.get("tests", []) if isinstance(evidence, dict) else []
    if not isinstance(tests, list):
        tests = []
    if any(isinstance(test, dict) and test.get("status") == "failed" for test in tests):
        return _result(
            "baseline-v0",
            "block",
            target,
            [_reason("TEST_FAILURE", "至少一条测试明确失败。")],
        )
    return _result("baseline-v0", "pass", target, [])


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed


def improved_gate(
    sample: dict[str, Any],
    rules: dict[str, Any],
    head_commit: str | None = None,
) -> dict[str, Any]:
    """Return pass, block, or review without using model output as proof."""
    target = sample.get("target_commit")
    baseline = sample.get("baseline_commit")
    blocking: list[dict[str, str]] = []
    review: list[dict[str, str]] = []

    if not isinstance(target, str) or not COMMIT_RE.fullmatch(target):
        blocking.append(_reason("INVALID_TARGET_COMMIT", "目标提交号必须是 40 位小写十六进制字符串。"))
    if not isinstance(baseline, str) or not COMMIT_RE.fullmatch(baseline):
        blocking.append(_reason("INVALID_BASELINE_COMMIT", "基线提交号必须是 40 位小写十六进制字符串。"))
    if head_commit is not None and target != head_commit:
        blocking.append(_reason("TARGET_COMMIT_MISMATCH", "证据目标提交与当前 PR 头提交不一致。"))
    if sample.get("schema_version") != "1":
        blocking.append(_reason("SCHEMA_VERSION_MISMATCH", "证据 Schema 版本不受支持。"))
    if sample.get("rule_version") != rules.get("version"):
        blocking.append(_reason("RULE_VERSION_MISMATCH", "证据规则版本与当前规则不一致。"))

    evaluated_at = _parse_time(sample.get("evaluated_at"))
    valid_until = _parse_time(sample.get("valid_until"))
    if evaluated_at is None or valid_until is None:
        blocking.append(_reason("INVALID_TIMESTAMP", "评估时间和有效期必须是带时区的 ISO 8601 时间。"))
    elif valid_until < evaluated_at:
        blocking.append(_reason("EXPIRED_EVIDENCE", "证据已超过有效期。"))

    actual_changes = sample.get("actual_changes")
    if not isinstance(actual_changes, list):
        actual_changes = []
        blocking.append(_reason("INVALID_CHANGES", "实际变更必须是文件变更数组。"))
    actual_files: set[str] = set()
    changed_lines = 0
    for change in actual_changes:
        if not isinstance(change, dict) or not isinstance(change.get("file"), str):
            blocking.append(_reason("INVALID_CHANGES", "变更条目缺少文件名。"))
            continue
        actual_files.add(change["file"])
        added = change.get("added")
        deleted = change.get("deleted")
        if (
            not isinstance(added, int)
            or isinstance(added, bool)
            or added < 0
            or not isinstance(deleted, int)
            or isinstance(deleted, bool)
            or deleted < 0
        ):
            blocking.append(_reason("INVALID_CHANGES", f"{change['file']} 的增删行数无效。"))
        else:
            changed_lines += added + deleted

    evidence = sample.get("evidence")
    if not isinstance(evidence, dict):
        evidence = {}
        blocking.append(_reason("MISSING_EVIDENCE", "缺少测试与 CI 证据对象。"))
    declared_files = evidence.get("changed_files")
    if (
        not isinstance(declared_files, list)
        or not all(isinstance(file, str) for file in declared_files)
        or set(declared_files) != actual_files
    ):
        blocking.append(_reason("CHANGE_SCOPE_MISMATCH", "证据声明的变更范围与实际变更不一致。"))
    if evidence.get("ci_status") != "success":
        blocking.append(_reason("CI_NOT_SUCCESS", "CI 状态不是 success。"))

    tests = evidence.get("tests")
    if not isinstance(tests, list) or not tests:
        tests = tests if isinstance(tests, list) else []
        blocking.append(_reason("MISSING_TEST_EVIDENCE", "没有可验证的测试记录。"))

    required_tests = rules.get("required_tests", [])
    required_test_ids: set[int] = set()
    for required in required_tests:
        matches = [
            test
            for test in tests
            if isinstance(test, dict)
            and test.get("name") == required.get("name")
            and test.get("command") == required.get("command")
        ]
        if not matches:
            blocking.append(
                _reason(
                    "MISSING_REQUIRED_TEST",
                    f"缺少必需测试 {required.get('name')}：{required.get('command')}",
                )
            )
            continue
        for test in matches:
            required_test_ids.add(id(test))
            if test.get("status") != "passed":
                blocking.append(_reason("REQUIRED_TEST_NOT_PASSED", f"必需测试 {test.get('name')} 未通过。"))
            if test.get("commit") != target:
                blocking.append(_reason("STALE_TEST_COMMIT", f"测试 {test.get('name')} 不属于当前提交。"))
            if not isinstance(test.get("log"), str) or not test.get("log", "").strip():
                blocking.append(_reason("MISSING_TEST_LOG", f"测试 {test.get('name')} 缺少日志。"))

    for test in tests:
        if not isinstance(test, dict):
            blocking.append(_reason("INVALID_TEST_EVIDENCE", "测试记录格式无效。"))
            continue
        if test.get("status") == "failed":
            blocking.append(_reason("TEST_FAILURE", f"测试 {test.get('name', '<unknown>')} 明确失败。"))
        if test.get("commit") != target and id(test) not in required_test_ids:
            # Non-required tests must also belong to the reviewed commit.
            blocking.append(_reason("STALE_TEST_COMMIT", f"测试 {test.get('name')} 不属于当前提交。"))

    agent = sample.get("agent_review")
    if not isinstance(agent, dict):
        blocking.append(_reason("MISSING_AGENT_REVIEW", "缺少结构化 Agent 审查。"))
        return _result(rules.get("version", "unknown"), "block", target, blocking)
    if agent.get("status") != "completed":
        blocking.append(_reason("AGENT_REVIEW_NOT_COMPLETED", "Agent 审查尚未完成。"))
    if agent.get("commit") != target:
        blocking.append(_reason("STALE_AGENT_REVIEW", "Agent 审查不属于当前提交。"))
    if not isinstance(agent.get("summary"), str) or not agent.get("summary", "").strip():
        blocking.append(_reason("INVALID_AGENT_REVIEW", "Agent 审查缺少总结。"))
    inspected = agent.get("inspected_files")
    if not isinstance(inspected, list) or not inspected:
        blocking.append(_reason("INVALID_AGENT_REVIEW", "Agent 审查未列出检查过的文件与行范围。"))
    else:
        for item in inspected:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("file"), str)
                or not item.get("file")
                or not isinstance(item.get("lines"), str)
                or not re.fullmatch(r"[1-9][0-9]*(-[1-9][0-9]*)?", item["lines"])
            ):
                blocking.append(_reason("INVALID_AGENT_REVIEW", "检查文件或行范围格式无效。"))

    findings = agent.get("findings")
    if not isinstance(findings, list):
        findings = []
        blocking.append(_reason("INVALID_AGENT_REVIEW", "findings 必须是数组。"))
    required_fields = rules.get("required_review_fields", [])
    allowed_severities = set(rules.get("allowed_severities", []))
    for finding in findings:
        if not isinstance(finding, dict) or any(
            field not in finding or finding[field] in (None, "") for field in required_fields
        ):
            blocking.append(_reason("INVALID_REVIEW_FINDING", "审查发现缺少定位、证据或验证字段。"))
            continue
        if finding.get("severity") not in allowed_severities:
            blocking.append(_reason("INVALID_REVIEW_FINDING", "审查发现使用了未知严重度。"))
        line = finding.get("line")
        if not isinstance(line, int) or isinstance(line, bool) or line < 1:
            blocking.append(_reason("INVALID_REVIEW_FINDING", "审查发现行号必须是正整数。"))
        if finding.get("severity") in rules.get("blocking_severities", []):
            blocking.append(
                _reason(
                    "BLOCKING_REVIEW_FINDING",
                    f"{finding.get('file')}:{finding.get('line')} 存在高严重度发现。",
                )
            )

    high_risk_paths = tuple(rules.get("high_risk_path_prefixes", []))
    path_risk = any(file.startswith(high_risk_paths) for file in actual_files)
    size_risk = changed_lines >= rules.get("high_risk_changed_lines", 300)
    if path_risk or size_risk:
        human = sample.get("human_review")
        if not isinstance(human, dict):
            review.append(_reason("HUMAN_REVIEW_REQUIRED", "高风险变更需要当前提交的人工复核。"))
        elif human.get("commit") != target:
            blocking.append(_reason("STALE_HUMAN_REVIEW", "人工复核不属于当前提交。"))
        elif human.get("decision") == "rejected":
            blocking.append(_reason("HUMAN_REVIEW_REJECTED", "人工复核拒绝该变更。"))
        elif human.get("decision") != "approved":
            review.append(_reason("HUMAN_REVIEW_REQUIRED", "人工复核尚未给出批准结论。"))
        elif not human.get("reviewer") or not human.get("reason"):
            review.append(_reason("HUMAN_REVIEW_REQUIRED", "人工批准缺少审阅者或理由。"))

    # Remove exact duplicates while preserving deterministic rule order.
    blocking = list({(item["code"], item["message"]): item for item in blocking}.values())
    review = list({(item["code"], item["message"]): item for item in review}.values())
    if blocking:
        return _result(rules.get("version", "unknown"), "block", target, blocking + review)
    if review:
        return _result(rules.get("version", "unknown"), "review", target, review)
    return _result(rules.get("version", "unknown"), "pass", target, [])
