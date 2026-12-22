# 安装、真实复现与 CI 验收

## 环境锁定

- 真实实验设备：Windows 11，Python 3.12.16，Git 2.47.1.windows.1。
- CI 配置：Ubuntu Latest，Python 3.12，setuptools 68.2.2，wheel 0.45.1。
- 运行时仅使用 Python 标准库；真实规则为 `1.0.0-real`，证据 Schema 为 1，真实样本清单为 1.0.0。

无需安装依赖即可从源码运行。也可安装本地命令：

```bash
python -m pip install setuptools==68.2.2 wheel==0.45.1
python -m pip install --no-build-isolation -e .
prguard --help
```

## 真实实验一键复验

```bash
PYTHONPATH=src python scripts/reproduce_real.py
```

成功条件：

1. 12 个 base/head 都能由 `git rev-parse <sha>^{commit}` 解析，且与清单一致。
2. 每个真实 `git diff` 与 numstat 都和证据一致。
3. 11 份原始日志通过内容、提交号和 SHA-256 核对；`.gitattributes` 对其设置 `-text`，禁止 Windows/Linux 检出时转换换行符。
4. 独立工作树实际执行 11 次测试：10 次目标提交、1 次父提交；10 次通过、1 次预期失败。
5. `holdout-real-missing-tests` 不运行测试，原始缺失结论不被覆盖。
6. 配对指标与 `artifacts/real/raw/` 一致（耗时字段除外）。

复验产物默认写入 `artifacts/real/replay/`。使用独立输出目录可避免覆盖已提交证据：

```bash
PYTHONPATH=src python scripts/reproduce_real.py --output .tmp/real-replay
```

工作树创建在 `.tmp/real-worktrees/`，每个样本结束后立即删除；不会切换当前分支，也不会提交或推送任何内容。`summary.json` 中的 `replay_log` 始终使用 `/` 分隔并相对于 `--output` 目录，因此支持 GitHub Actions 的 `$RUNNER_TEMP` 等仓库外输出位置。

## 门禁自身回归

```bash
python scripts/reproduce.py --output .tmp/synthetic-replay
```

成功条件：46 项测试通过；合成回归实验的基线 FN=5、FP=0，改进组 FN=0、FP=0，人工复核数为 1。该组合成数据只用于测试门禁与规则迭代，不替代真实设备实验。

最终目标项目的当前测试：

```bash
python -m unittest discover -s real_project/tests -v
```

当前提交应运行 18 项目标项目测试并通过。历史失败提交 `a473b5f` 应通过真实复验脚本检查，而不是要求当前 HEAD 继续失败。

## 单样本验收

```bash
PYTHONPATH=src python -m prguard check real-experiment/samples/dev-real-calculator.json --rules real-experiment/review_rules.json --output .tmp/pass-decision.json
PYTHONPATH=src python -m prguard check real-experiment/samples/dev-real-failed-test.json --rules real-experiment/review_rules.json --output .tmp/block-decision.json
PYTHONPATH=src python -m prguard check real-experiment/samples/dev-real-high-risk.json --rules real-experiment/review_rules.json --output .tmp/review-decision.json
```

第一条应退出 0，后两条应退出 10。记录包含真实目标提交和原因码。添加 `--head <完整提交号>` 可强制核对 PR head，不匹配返回 `TARGET_COMMIT_MISMATCH`。

## 证据索引

- 真实清单：`real-experiment/samples/manifest.json`
- 每题完整证据：`real-experiment/samples/<sample_id>.json`
- 第一轮原始测试：`artifacts/real/logs/`
- 第一轮配对结果：`artifacts/real/raw/`
- 历史工作树测试：`artifacts/real/replay/logs/`
- 历史复验汇总：`artifacts/real/replay/summary.json`
- 门禁测试日志：`artifacts/ci/local-ci.log`

## GitHub CI

本地证据不等同于远端 Actions 证据。推送后：

1. 打开 Actions 的 `quality-and-paired-experiment`，确认真实历史提交复验步骤并下载 `prguard-experiment-*` 制品。
2. 打开 PR 的 `pr-evidence-gate`，查看必需测试和证据绑定步骤，下载 `prguard-pr-*` 制品。
3. 线上 URL 与运行 ID 应由实际运行后补入课程报告；仓库不预造远端成功记录。

PR 评论中的 ```` ```prguard ```` JSON 格式见 `schemas/evidence.schema.json`。CI 会覆盖 base、head 和 `actual_changes`，防止评论伪造提交范围。高风险批准必须另外存在相同审阅者、相同 head 的 GitHub APPROVED Review。

## 排错

| 原因码/错误 | 含义 | 修复动作 |
|---|---|---|
| `STALE_TEST_COMMIT` | 测试属于旧提交 | 在当前 head 重跑并更新日志 |
| `MISSING_TEST_EVIDENCE` / `MISSING_REQUIRED_TEST` | 没有测试或命令不符 | 运行规定命令并保留记录 |
| `EXPIRED_EVIDENCE` | 证据已过有效期 | 重新执行测试与审查 |
| `CHANGE_SCOPE_MISMATCH` | 声明文件与真实 diff 不同 | 更新证据文件清单 |
| `STALE_AGENT_REVIEW` | Agent 审查旧提交 | 用当前 diff 重新调用 Kimi |
| `INVALID_REVIEW_FINDING` | 发现缺文件、行、证据等 | 按 Skill 补齐具体字段 |
| `HUMAN_REVIEW_REQUIRED` | 高风险变更未批准 | 请求有权限的审阅者复核 |
| `TARGET_COMMIT_MISMATCH` | 证据与 PR head 不一致 | 更新证据，禁止复用旧结论 |
| 原始日志 SHA-256 不匹配 | 换行符被转换或日志被改写 | 确认 `.gitattributes` 对原始日志设置 `-text` 并重新克隆；不得直接修改登记哈希 |
| 工作树已存在 | 上次复验异常中止 | 检查 `.tmp/real-worktrees/` 后用 `git worktree remove` 清理 |

缺失 Agent 审查会快速返回一个主因，避免级联报错。真实复验中的预期失败只有 `dev-real-failed-test`；任何其他非零退出都会使复验失败。
