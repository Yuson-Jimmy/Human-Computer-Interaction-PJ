# PR Evidence Guard

人机交互课程 Final Project 4：基于 Coding Agent 的软件工程质量增强。

本项目把“旧测试、空测试、缺失审查或高风险变更未经复核仍被放行”整理为可执行的 PR 证据门禁。Kimi 负责按版本化 Skill 输出结构化审查，确定性规则负责最终判定，CI 负责绑定真实 Git 差异和验证人工审阅身份。

## 快速开始

要求 Python 3.10+，运行时无第三方依赖。本地验收使用 Python 3.12.16，CI 使用 Python 3.12。

```bash
python scripts/reproduce.py
```

该命令运行全部单元测试、12 个样例的配对实验和结果断言，默认更新 `artifacts/raw/`。如果只想复验而不覆盖已提交记录：

```bash
python scripts/reproduce.py --output .tmp/replayed
```

单独重跑一个应通过样例：

```bash
PYTHONPATH=src python -m prguard check samples/dev-normal-feature.json
```

单独重跑一个应阻断样例：

```bash
PYTHONPATH=src python -m prguard check samples/holdout-missing-tests.json
```

重跑一个应待人工复核样例：

```bash
PYTHONPATH=src python -m prguard check samples/dev-high-risk-unreviewed.json
```

`pass` 返回退出码 0；`block` 和 `review` 返回退出码 10，以便 CI 停止自动放行。`--output decision.json` 可保存判定记录，`--head <40位提交号>` 可强制核对当前 PR 头提交。

## 实验与证据

- `samples/manifest.json`：12 个正式样例、标签依据、开发/留出划分及人工交叉复核状态。
- `artifacts/raw/baseline.json`：旧流程的逐题原始判断。
- `artifacts/raw/improved.json`：改进流程的逐题原始判断、提交号和原因码。
- `artifacts/raw/metrics.json`：总体、开发集、留出集的混淆矩阵、漏放率、误阻率、人工复核比例和中位耗时。
- `artifacts/iteration/docs-feedback.json`：v0.1 误阻与 v1.0 修正的复验记录。
- `artifacts/ci/local-ci.log`：本机完整复验日志；推送后 GitHub Actions 另保留可搜索的线上运行日志和制品。

重新计算指标：

```bash
PYTHONPATH=src python -m prguard experiment --output artifacts/raw
PYTHONPATH=src python scripts/run_iteration.py
```

## Kimi 审查集成

`skills/pr-review/SKILL.md` 固定审查输出契约。正式实验使用同一批已记录审查，不发起实时模型调用，以隔离规则效果。需要生成新审查时，可显式提供本机 Kimi 命令模板：

```bash
PYTHONPATH=src python -m prguard agent-review samples/dev-normal-feature.json \
  --output .tmp/agent-review.json \
  kimi --print "{prompt}"
```

`kimi --print` 只是命令模板示例，应按本机 Kimi CLI 的实际参数替换。模板中必须且只能有一个 `{prompt}` 参数。适配器不使用 shell，拒绝非 JSON、非对象及提交号不匹配的输出；凭证只从本机 Kimi 配置读取。

## GitHub PR 门禁

`.github/workflows/quality.yml` 在 push 和 PR 上运行测试、配对实验与迭代复验。`.github/workflows/pr-evidence.yml` 在 PR 更新或证据评论变化时执行真实门禁：

1. 从最新 PR 评论的 ```` ```prguard ```` 代码块读取证据，证据保存在提交之外。
2. 使用 PR 的真实 base/head 和 `git diff --numstat` 覆盖证据中的提交及实际变更，防止伪造范围。
3. 独立运行必需测试，并用 GitHub Reviews 核验高风险批准的审阅者、状态与提交。
4. 返回 `pass`、`block` 或 `review`，上传测试日志、绑定证据和判定制品。

证据格式见 `schemas/evidence.schema.json` 和任一通过样例。新提交或人工批准后，应更新证据评论以触发重新检查。

## 文档入口

- 问题、基线与架构：`docs/design.md`
- 样本、对照指标与误判分析：`docs/experiment.md`
- 安装、CI、复现与排错：`docs/reproduction.md`
- Nielsen 用户体验评估：`docs/ux.md`

## 边界

12 个正式样例是明确标注的合成独立变更夹具，SHA 是固定夹具标识，不冒充真实上游提交。它们证明规则可执行和结果可复算，不等价于真实项目效果承诺。实时 Kimi 调用效果、GitHub 线上运行记录和组员标签交叉复核需分别在具备凭证、远端 Actions 和真实组员的环境中完成；仓库不会伪造这些证据。
