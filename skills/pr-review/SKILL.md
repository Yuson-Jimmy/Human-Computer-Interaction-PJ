---
name: pr-review
version: 1.0.0
description: 审查 PR 的具体变更，输出可定位、可验证且绑定提交的 JSON 结论。
---

# PR Review Skill 1.0.0

## 输入边界

只审查用户提供的基线提交、目标提交和变更内容。不得把未提供的 issue、网页或历史审查当成事实；无法确认的内容必须列入 `summary` 的不确定性说明。测试是否通过只能由测试证据确认，不能由代码外观推断。

## 执行步骤

1. 核对基线与目标提交，逐文件阅读差异。
2. 检查行为回归、边界条件、测试缺口和变更范围。
3. 每个发现必须给出 `type`、`severity`、`file`、`line`、`evidence` 和 `verification`。
4. `line` 使用目标文件中的 1 起始行号；`verification` 必须是可以执行的测试或人工检查动作。
5. 没有确定发现时，`findings` 为空，但 `inspected_files` 仍须列出文件与行范围。
6. 输出的 `commit` 必须等于目标提交。不要编造测试日志、CI 状态或人工批准。

## 输出格式

只输出一个 JSON 对象，不要使用 Markdown 代码围栏：

```json
{
  "status": "completed",
  "commit": "40 位目标提交号",
  "summary": "结论与仍存在的不确定性",
  "inspected_files": [{"file": "src/example.py", "lines": "1-80"}],
  "findings": [
    {
      "type": "behavior-regression",
      "severity": "high",
      "file": "src/example.py",
      "line": 42,
      "evidence": "可观察的代码行为与触发条件",
      "verification": "运行某条测试或执行某个复现步骤"
    }
  ]
}
```

严重度使用 `info`、`low`、`medium`、`high`、`critical`。`high` 和 `critical` 的确定发现会阻断；高风险路径或大变更即使没有确定缺陷，也必须进入人工复核。
