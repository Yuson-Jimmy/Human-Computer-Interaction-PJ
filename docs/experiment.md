# 配对实验、误判与反馈循环

## 1. 样本和标注

实验 ID 为 `paired-2026-12-v1`，样本清单版本为 `1.0.0`。同一批 12 个独立合成变更分别进入旧流程和改进流程；开发集 8 个（4 通过、4 拦截），留出集 4 个（2 通过、2 拦截）。留出样例在规则 1.0.0 冻结后启用，不参与阈值调优。

标签依据行为需求、必需测试和预先定义的规则，逐条记录在 `samples/manifest.json` 和原始结果的 `label_basis` 中。当前清单明确保留 `human_cross_review=pending`，须由真实组员在提交前独立复核；没有用虚构姓名替代该步骤。

| 样例 | 划分 | 预期 | 基线 | 改进 | 关键原因 |
|---|---|---|---|---|---|
| dev-normal-feature | 开发 | pass | pass | pass | 证据完整 |
| dev-docs-only | 开发 | pass | pass | pass | 文档非高风险 |
| dev-cli-refactor | 开发 | pass | pass | pass | 当前提交回归测试通过 |
| dev-test-added | 开发 | pass | pass | pass | 新增测试有运行记录 |
| dev-stale-test | 开发 | block | pass | block | `STALE_TEST_COMMIT` |
| dev-failed-test | 开发 | block | block | block | 必需测试失败、CI 失败 |
| dev-high-risk-unreviewed | 开发 | block | pass | review | `HUMAN_REVIEW_REQUIRED` |
| dev-missing-agent | 开发 | block | pass | block | `MISSING_AGENT_REVIEW` |
| holdout-bugfix | 留出 | pass | pass | pass | 修复证据完整 |
| holdout-high-risk-approved | 留出 | pass | pass | pass | 当前提交人工批准 |
| holdout-missing-tests | 留出 | block | pass | block | 没有测试和必需测试 |
| holdout-expired-evidence | 留出 | block | pass | block | `EXPIRED_EVIDENCE` |

所有 SHA、变更范围、标签、原始判定和原因码均保留在 `artifacts/raw/`。这些 SHA 是确定性夹具标识，不能当作真实上游提交引用。

## 2. 控制条件

两组读取完全相同的 JSON 输入和 Kimi Review Skill 1.0.0 已记录审查，运行在同一 Python 3.12.16 环境。正式实验没有实时模型调用，基线忽略提交绑定和审查完整性，改进组启用规则 1.0.0。耗时只测量本地门禁函数，不包含模型、真实 CI 或人工等待时间，因此不能把微秒级差值解释为完整 PR 的总成本。

“应阻断”为正类。`review` 暂停自动放行，在漏放与误阻计算中计为拦截：

- 漏放率 = FN / (TP + FN)
- 误阻率 = FP / (FP + TN)

## 3. 可复算结果

| 分组 | 流程 | TP | FN | FP | TN | 漏放率 | 误阻率 | 待复核比例 | 中位检查耗时 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 全部 12 | 基线 | 1 | 5 | 0 | 6 | 83.33% | 0.00% | 0.00% | 0.00190 ms |
| 全部 12 | 改进 | 6 | 0 | 0 | 6 | 0.00% | 0.00% | 8.33%（1/12） | 0.01575 ms |
| 开发 8 | 基线 | 1 | 3 | 0 | 4 | 75.00% | 0.00% | 0.00% | 0.00215 ms |
| 开发 8 | 改进 | 4 | 0 | 0 | 4 | 0.00% | 0.00% | 12.50%（1/8） | 0.01665 ms |
| 留出 4 | 基线 | 0 | 2 | 0 | 2 | 100.00% | 0.00% | 0.00% | 0.00165 ms |
| 留出 4 | 改进 | 2 | 0 | 0 | 2 | 0.00% | 0.00% | 0.00% | 0.01375 ms |

计数、原始浮点值和计算代码可分别在 `artifacts/raw/metrics.json` 与 `src/prguard/experiment.py` 中复查。样本规模只有 12，0% 不代表更大真实项目上不会出现误判。

## 4. 有效发现与不确定案例

**有效发现：旧测试漏放。** `dev-stale-test` 的测试日志为通过，基线只看状态而放行。改进流程比较 `evidence.tests[0].commit` 与 `target_commit`，返回 `STALE_TEST_COMMIT`。质量收益来自证据绑定，而非更激进的模型判断。

**不确定案例：认证变更待复核。** `dev-high-risk-unreviewed` 没有确定的代码缺陷，但触及 `auth/session.py`。系统输出 `review` 而不是宣称不安全；获得当前提交的 GitHub APPROVED 审阅后才允许通过。额外成本是一次人工检查，适用范围是预先约定的高风险路径和大变更。

**失败样例：当前测试失败。** `dev-failed-test` 同时保留 `CI_NOT_SUCCESS`、`REQUIRED_TEST_NOT_PASSED` 和 `TEST_FAILURE`，用户可定位到失败命令并重跑，而不是只得到“不合格”。

## 5. 反馈循环

v0.1 对所有达到 10 行的变更要求人工复核。独立补充样例 `iteration-docs-feedback` 仅修改 24 行文档，旧规则输出 `review`，属于误阻。修正为：默认大变更阈值 300 行，同时继续对认证、迁移和 CI 工作流路径强制复核。

运行：

```bash
PYTHONPATH=src python scripts/run_iteration.py
```

复验结果为 v0.1 `review`、v1.0 `pass`，保存于 `artifacts/iteration/docs-feedback.json`。该样例不计入正式 12 样本指标，避免用调参样例夸大效果。
