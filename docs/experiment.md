# 真实设备配对实验、误判与反馈循环

## 1. 真实样本和标注

正式实验 ID 为 `real-device-2026-12-22-v1`，样本清单版本为 `1.0.0`，规则版本为 `1.0.0-real`。12 个样本全部是本仓库可解析的真实 Git 提交，目标代码位于 `real_project/`。开发集 8 个（4 通过、4 拦截），留出集 4 个（2 通过、2 拦截）。

每个目标提交只包含应用代码与测试变化，证据在后续独立提交中保存，避免证据文件自引用目标 SHA。标签依据真实行为需求、diff、必需测试和冻结规则，记录于 `real-experiment/samples/manifest.json`。唯一组员余全霖已于 2026-12-22 完成 24/24 个标签的单人自审；逐样本审计见 `artifacts/audit/label-audit.json`，不将单人自审冒充独立交叉复核。

| 样例 | 目标提交 | 划分 | 预期 | 基线 | 改进 | 真实行为与原因 |
|---|---|---|---|---|---|---|
| dev-real-calculator | `b3657b2` | 开发 | pass | pass | pass | 6 项测试通过 |
| dev-real-text | `919c870` | 开发 | pass | pass | pass | 7 项测试通过 |
| dev-real-store | `537b4f7` | 开发 | pass | pass | pass | 8 项测试通过 |
| dev-real-cli | `f9b8012` | 开发 | pass | pass | pass | 10 项测试通过 |
| dev-real-stale-test | `fe8c70b` | 开发 | block | pass | block | 通过日志实际属于父提交 `f9b8012` |
| dev-real-failed-test | `a473b5f` | 开发 | block | block | block | 小数除法测试真实失败，退出码 1 |
| dev-real-high-risk | `795e2b0` | 开发 | block | pass | review | 13 项测试通过，但认证变更无人工批准 |
| dev-real-missing-agent | `d3a2b67` | 开发 | block | pass | block | 14 项测试通过，但没有 Agent 审查 |
| holdout-real-bugfix | `5f06ce3` | 留出 | pass | pass | pass | 真实修复除法回归，11 项测试通过 |
| holdout-real-export | `897e216` | 留出 | pass | pass | pass | 16 项测试通过 |
| holdout-real-missing-tests | `79f4fa5` | 留出 | block | pass | block | 新增 retry，但目标提交未运行测试 |
| holdout-real-expired | `b0ddc54` | 留出 | block | pass | block | 18 项测试通过，但评估时证据已过期 |

所有完整 SHA、diff、numstat、日志和审查均在 `real-experiment/samples/`。原始测试输出在 `artifacts/real/logs/`，不是由指标脚本反推或生成。

## 2. 本机执行与历史复验

设备环境为 Windows 11、Python 3.12.16、Git 2.47.1.windows.1。必需测试命令为：

```bash
python -m unittest discover -s real_project/tests -v
```

第一轮在每个提交上实际运行并记录 stdout/stderr、退出码和提交号。第二轮由 `scripts/reproduce_real.py` 从证据所属 SHA 创建独立工作树，重新执行同一命令：

- 12 个真实 base/head 和 diff 均通过 Git 核对。
- 11 份原始日志的内容与 SHA-256 均匹配。
- 实际重跑 11 次：10 次在目标提交，1 次在父提交。
- 10 次通过、1 次失败；失败仍为 `AssertionError: 2 != 2.5`，退出码 1。
- 1 个缺失测试样本未运行，保持 `target_test_run=false`。
- 第一轮历史复验测试耗时中位数为 127.5934 ms，逐次实测值见 `artifacts/real/replay/summary.json`。

## 3. 控制条件和指标

两组读取完全相同的真实提交证据及 Kimi 对真实 diff 作出的已记录审查。配对计算不重新调用模型；基线只识别显式测试失败，改进组启用 `1.0.0-real`。门禁耗时只测量规则函数，不包含测试执行、Kimi 审查或人工等待。真实测试耗时在复验汇总中单独报告。

“应阻断”为正类，`review` 暂停自动放行并计为拦截：

- 漏放率 = FN / (TP + FN)
- 误阻率 = FP / (FP + TN)

| 分组 | 流程 | TP | FN | FP | TN | 漏放率 | 误阻率 | 待复核比例 | 中位门禁耗时 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 全部 12 | 基线 | 1 | 5 | 0 | 6 | 83.33% | 0.00% | 0.00% | 0.00530 ms |
| 全部 12 | 改进 | 6 | 0 | 0 | 6 | 0.00% | 0.00% | 8.33%（1/12） | 0.03380 ms |
| 开发 8 | 基线 | 1 | 3 | 0 | 4 | 75.00% | 0.00% | 0.00% | 0.00520 ms |
| 开发 8 | 改进 | 4 | 0 | 0 | 4 | 0.00% | 0.00% | 12.50%（1/8） | 0.03660 ms |
| 留出 4 | 基线 | 0 | 2 | 0 | 2 | 100.00% | 0.00% | 0.00% | 0.00530 ms |
| 留出 4 | 改进 | 2 | 0 | 0 | 2 | 0.00% | 0.00% | 0.00% | 0.03380 ms |

原始浮点值与逐样本结果见 `artifacts/real/raw/`。复验组在排除耗时字段后与上述计数完全一致。样本规模只有 12，0% 不代表其他项目不会误判。

## 4. 失败诊断与不确定案例

**真实行为回归。** `dev-real-failed-test` 从 `fe8c70b` 变更到 `a473b5f`，`real_project/calculator.py` 第 11 行把浮点除法改为 `int(left / right)`。本机日志实际显示 `divide(5, 2)` 返回 2 而非 2.5。Kimi 给出文件、行、严重度和验证动作，门禁同时保留 `CI_NOT_SUCCESS`、`REQUIRED_TEST_NOT_PASSED`、`TEST_FAILURE` 与高严重度发现。后续真实提交 `5f06ce3` 只恢复浮点除法，11 项测试转为通过，支持该根因判断。

**真实旧证据漏放。** `dev-real-stale-test` 的目标为 `fe8c70b`，新增 `multiply`，所附通过日志却属于 `f9b8012`。历史工作树在父提交重跑仍通过，证明“测试通过”本身真实，但不能证明目标提交。改进门禁返回 `STALE_TEST_COMMIT`，基线漏放。

**真实高风险待复核。** `dev-real-high-risk` 的目标为 `795e2b0`，13 项测试真实通过。由于变更涉及 `real_project/auth/session.py` 且没有人工批准，输出 `review`。这不是宣称代码有缺陷，而是明确呈现证据不足及下一步人工动作。

**真实缺失与过期。** `79f4fa5` 的 retry 变更没有目标测试记录；`b0ddc54` 的 18 项测试真实通过，但其 `valid_until` 等于日志实际完成时间，评估发生在此之后，因此返回 `EXPIRED_EVIDENCE`。

## 5. 反馈循环

规则开发阶段使用独立合成样例 `iteration-docs-feedback` 复现 v0.1 的误阻：24 行纯文档变更因统一 10 行阈值进入 `review`。v1.0 将大变更阈值改为 300 行，并保留认证、迁移和 CI 路径规则，复验转为 `pass`。

```bash
PYTHONPATH=src python scripts/run_iteration.py
```

该反馈样例及 `samples/` 下的其他合成夹具只用于单元测试和规则迭代，不计入上述真实设备正式指标。
