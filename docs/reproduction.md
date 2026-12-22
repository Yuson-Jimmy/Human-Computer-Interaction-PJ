# 安装、复现与 CI 验收

## 环境锁定

- 本地复验：Windows，Python 3.12.16。
- CI：Ubuntu Latest，Python 3.12，setuptools 68.2.2。
- 项目运行时仅使用 Python 标准库；规则为 1.0.0，证据 Schema 为 1，样本清单为 1.0.0。

无需安装依赖即可从源码运行。也可安装本地命令：

```bash
python -m pip install setuptools==68.2.2
python -m pip install --no-build-isolation -e .
prguard --help
```

## 一键复验

```bash
python scripts/reproduce.py --output .tmp/replayed
```

成功条件：41 项测试通过；基线总体 FN=5、FP=0；改进组 FN=0、FP=0；改进组人工复核数为 1。耗时是实测值，每次可不同，不应据此判定期望行发生变化。

逐项验收：

```bash
PYTHONPATH=src python -m prguard check samples/dev-normal-feature.json --output .tmp/pass-decision.json
PYTHONPATH=src python -m prguard check samples/holdout-missing-tests.json --output .tmp/block-decision.json
PYTHONPATH=src python -m prguard check samples/dev-high-risk-unreviewed.json --output .tmp/review-decision.json
```

第一条应退出 0，后两条应退出 10。记录文件分别包含目标提交和原因码。需要核对当前提交时添加 `--head <提交号>`；不匹配会返回 `TARGET_COMMIT_MISMATCH`。

## CI 证据

本地完整日志保存在 `artifacts/ci/local-ci.log`。推送 GitHub 后：

1. 打开 Actions 的 `quality-and-paired-experiment` 运行，下载 `prguard-experiment-*` 制品。
2. 打开 PR 的 `pr-evidence-gate` 运行，查看必需测试和证据绑定步骤，下载对应 `prguard-pr-*` 制品。
3. 线上日志 URL 与运行 ID 应由实际运行后补入课程报告；本仓库不预造远端成功记录。

PR 证据评论示例结构：

````text
```prguard
{
  "schema_version": "1",
  "rule_version": "1.0.0",
  "evaluated_at": "2026-12-22T10:00:00+00:00",
  "valid_until": "2026-12-23T10:00:00+00:00",
  "evidence": {
    "changed_files": ["src/example.py"],
    "ci_status": "success",
    "tests": [{
      "name": "unit",
      "command": "python -m unittest discover -s tests -v",
      "status": "passed",
      "commit": "<PR头提交>",
      "log": "<可定位测试日志>"
    }]
  },
  "agent_review": {
    "status": "completed",
    "commit": "<PR头提交>",
    "summary": "未发现确定缺陷。",
    "inspected_files": [{"file": "src/example.py", "lines": "1-40"}],
    "findings": []
  },
  "human_review": null
}
```
````

CI 会覆盖 base、head 和 `actual_changes`，所以评论不必也不能控制这些字段。高风险批准必须另外存在相同审阅者、相同 head 的 GitHub APPROVED Review。

## 排错

| 原因码 | 含义 | 修复动作 |
|---|---|---|
| `STALE_TEST_COMMIT` | 测试属于旧提交 | 在当前 head 重跑并更新日志 |
| `MISSING_TEST_EVIDENCE` / `MISSING_REQUIRED_TEST` | 没有测试或命令不符 | 运行规定命令并保留记录 |
| `EXPIRED_EVIDENCE` | 证据已过有效期 | 重新执行测试与审查 |
| `CHANGE_SCOPE_MISMATCH` | 声明文件与真实 diff 不同 | 更新证据文件清单 |
| `STALE_AGENT_REVIEW` | Agent 审查旧提交 | 用当前 diff 重新调用 Kimi |
| `INVALID_REVIEW_FINDING` | 发现缺文件、行、证据等 | 按 Skill 补齐具体字段 |
| `HUMAN_REVIEW_REQUIRED` | 高风险变更未批准 | 请求有权限的审阅者复核 |
| `TARGET_COMMIT_MISMATCH` | 证据与 PR head 不一致 | 更新证据评论，禁止复用旧结论 |

缺失 Agent 审查会快速返回一个主因，避免用后续空字段制造级联报错。所有失败都可依据 JSON 中的提交号和规则版本追溯到原始输入。
