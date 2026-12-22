"""Command-line interface for checks, experiments, and Kimi review generation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .agent import AgentReviewError, run_kimi_review
from .experiment import run_experiment
from .gate import improved_gate, load_rules, load_sample


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prguard", description="提交绑定的 PR 审查与测试证据门禁")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="检查一份证据；block/review 返回退出码 10")
    check.add_argument("sample", type=Path)
    check.add_argument("--rules", type=Path, default=Path("rules/review_rules.json"))
    check.add_argument("--head", help="当前 PR 头提交；提供后强制核对")
    check.add_argument("--output", type=Path)

    experiment = subparsers.add_parser("experiment", help="运行固定样例的配对实验")
    experiment.add_argument("--samples", type=Path, default=Path("samples"))
    experiment.add_argument("--rules", type=Path, default=Path("rules/review_rules.json"))
    experiment.add_argument("--output", type=Path, default=Path("artifacts/raw"))

    review = subparsers.add_parser("agent-review", help="通过本机 Kimi CLI 生成结构化审查")
    review.add_argument("sample", type=Path)
    review.add_argument("--skill", type=Path, default=Path("skills/pr-review/SKILL.md"))
    review.add_argument("--timeout", type=int, default=300)
    review.add_argument("--output", type=Path)
    review.add_argument(
        "kimi_command",
        nargs=argparse.REMAINDER,
        help="Kimi 命令；其中一个参数必须包含 {prompt}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "check":
        sample = load_sample(args.sample)
        result = improved_gate(sample, load_rules(args.rules), head_commit=args.head)
        _print_json(result)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0 if result["decision"] == "pass" else 10
    if args.command == "experiment":
        output = run_experiment(args.samples, args.rules, args.output)
        _print_json(output["metrics"])
        return 0
    if args.command == "agent-review":
        try:
            review = run_kimi_review(
                load_sample(args.sample),
                args.kimi_command,
                args.skill,
                timeout_seconds=args.timeout,
            )
        except (AgentReviewError, OSError) as error:
            print(f"Agent 审查失败：{error}", file=sys.stderr)
            return 2
        _print_json(review)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
