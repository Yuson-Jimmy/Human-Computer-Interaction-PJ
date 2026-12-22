"""Kimi CLI adapter; recorded reviews remain the default for reproducibility."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any, Sequence

from .gate import COMMIT_RE


class AgentReviewError(RuntimeError):
    """Raised when Kimi cannot produce usable structured review output."""


def build_review_prompt(sample: dict[str, Any], skill_path: str | Path) -> str:
    skill = Path(skill_path).read_text(encoding="utf-8")
    review_input = {
        "baseline_commit": sample.get("baseline_commit"),
        "target_commit": sample.get("target_commit"),
        "actual_changes": sample.get("actual_changes", []),
        "diff": sample.get("diff", ""),
    }
    return (
        "你是 PR 审查者。严格遵循以下 Review Skill，只输出 JSON。\n\n"
        f"{skill}\n\n待审输入：\n{json.dumps(review_input, ensure_ascii=False, indent=2)}"
    )


def run_kimi_review(
    sample: dict[str, Any],
    command: Sequence[str],
    skill_path: str | Path,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    """Run an explicitly supplied Kimi command without invoking a shell.

    Exactly one command argument should contain ``{prompt}``. This keeps the
    adapter independent of Kimi CLI versions and makes credentials a local concern.
    """
    if not command or sum("{prompt}" in argument for argument in command) != 1:
        raise AgentReviewError("命令必须且只能有一个包含 {prompt} 的参数。")
    prompt = build_review_prompt(sample, skill_path)
    completed = subprocess.run(
        [argument.replace("{prompt}", prompt) for argument in command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout_seconds,
        check=False,
        shell=False,
    )
    if completed.returncode != 0:
        raise AgentReviewError(f"Kimi 退出码为 {completed.returncode}：{completed.stderr.strip()}")
    try:
        review = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise AgentReviewError("Kimi 输出不是纯 JSON，未将其作为有效审查。") from error
    if not isinstance(review, dict):
        raise AgentReviewError("Kimi 审查顶层必须是 JSON 对象。")
    target = sample.get("target_commit")
    if review.get("commit") != target or not isinstance(target, str) or not COMMIT_RE.fullmatch(target):
        raise AgentReviewError("Kimi 审查提交号与目标提交不一致。")
    return review
