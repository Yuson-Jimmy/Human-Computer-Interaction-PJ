# PR Evidence Guard

人机交互课程 Final Project 4：基于 Coding Agent 的软件工程质量增强。

本项目把“旧测试、空测试、缺失审查或高风险变更未经复核仍被放行”整理为可执行的 PR 证据门禁。Kimi 审查真实代码差异并输出结构化结论，确定性规则负责最终判定；测试证据与真实 Git 提交、原始日志和本机复验记录一一绑定。

## 真实设备实验

正式实验 ID 为 `real-device-2026-12-22-v1`：

- 目标项目：`real_project/`，仅使用 Python 标准库。
- 样本：12 个真实 Git 变更，开发集 8 个、留出集 4 个；各含等量通过与拦截样例。
- 设备：Windows 11、Python 3.12.16、Git 2.47.1.windows.1。
- 原始测试：每个有测试证据的样本均在对应提交实际执行命令并保存日志。
- 历史复验：从真实 SHA 创建独立工作树，共执行 11 次测试；10 次在目标提交，1 次在父提交，10 次通过、1 次按预期失败；缺失测试样本保持不运行。
- 最终结果：基线漏放 5/6，改进流程漏放 0/6、误阻 0/6，1 个真实认证变更进入人工复核。

真实测试命令：

```bash
python -m unittest discover -s real_project/tests -v
```

## 一键复验真实实验

要求 Python 3.10+，运行时无第三方依赖。本机验收使用 Python 3.12.16。

```bash
PYTHONPATH=src python scripts/reproduce_real.py
```

该命令会：

1. 验证 12 组 base/head 均为当前仓库可解析的真实提交。
2. 逐样本核对 `git diff`、numstat、原始日志内容及日志 SHA-256。
3. 在证据所属提交的独立工作树中重跑测试，验证通过或失败的实际退出码。
4. 重新运行基线与改进门禁，比对已提交的混淆矩阵与指标。
5. 将复验日志、原始结果和汇总写入 `artifacts/real/replay/`。

不覆盖已提交复验记录：

```bash
PYTHONPATH=src python scripts/reproduce_real.py --output .tmp/real-replay
```

运行门禁自身的 46 项测试及合成开发夹具：

```bash
python scripts/reproduce.py --output .tmp/synthetic-replay
```

## 单样本验收

应通过的真实样例：

```bash
PYTHONPATH=src python -m prguard check \
  real-experiment/samples/dev-real-calculator.json \
  --rules real-experiment/review_rules.json
```

应阻断的真实失败样例：

```bash
PYTHONPATH=src python -m prguard check \
  real-experiment/samples/dev-real-failed-test.json \
  --rules real-experiment/review_rules.json
```

应待人工复核的真实认证样例：

```bash
PYTHONPATH=src python -m prguard check \
  real-experiment/samples/dev-real-high-risk.json \
  --rules real-experiment/review_rules.json
```

`pass` 返回退出码 0；`block` 和 `review` 返回退出码 10。`--output decision.json` 可保存判定，`--head <40位提交号>` 可强制核对当前 PR 头提交。

## 证据目录

- `real-experiment/samples/manifest.json`：真实提交清单、标签依据、开发/留出划分和设备信息。
- `real-experiment/samples/*.json`：真实 diff、提交号、测试日志、日志哈希及 Kimi 审查。
- `artifacts/real/logs/`：第一次本机执行的原始测试日志。
- `artifacts/real/raw/`：基线与改进组的原始判断和指标。
- `artifacts/real/replay/logs/`：从历史提交工作树重跑得到的测试日志。
- `artifacts/real/replay/summary.json`：实际执行次数、提交归属、退出状态和耗时。
- `artifacts/ci/local-ci.log`：门禁自身的本机测试日志。
- `samples/` 与 `artifacts/raw/`：仅用于门禁单元测试和规则迭代的合成夹具，不再作为正式实验。

## Kimi 审查集成

`skills/pr-review/SKILL.md` 固定审查输出契约。正式实验中的审查由 Kimi 根据真实 diff 作出并记录；配对计算不重新调用模型，确保两组输入一致。需要生成新审查时，可显式提供本机 Kimi 命令模板：

```bash
PYTHONPATH=src python -m prguard agent-review real-experiment/samples/dev-real-calculator.json \
  --output .tmp/agent-review.json \
  kimi --print "{prompt}"
```

`kimi --print` 是命令模板示例，应按本机 Kimi CLI 实际参数替换。模板必须且只能包含一个 `{prompt}` 参数。适配器不使用 shell，并拒绝非 JSON、非对象及提交号不匹配的输出。

## GitHub PR 门禁

`.github/workflows/quality.yml` 运行门禁测试、合成回归、真实历史提交复验与规则迭代。`.github/workflows/pr-evidence.yml` 在 PR 更新或证据评论变化时：

1. 从最新 PR 评论的 ```` ```prguard ```` 代码块读取提交外证据。
2. 使用真实 base/head 和 `git diff --numstat` 覆盖提交及实际变更。
3. 独立运行必需测试，并通过 GitHub Reviews 核验高风险批准身份与提交。
4. 返回 `pass`、`block` 或 `review`，上传测试日志、绑定证据和判定制品。

## 文档入口

- 问题、真实基线与架构：`docs/design.md`
- 真实样本、对照指标与误判分析：`docs/experiment.md`
- 安装、历史复验、CI 与排错：`docs/reproduction.md`
- Nielsen 用户体验评估：`docs/ux.md`
- 贡献及人工复核待签记录：`docs/contributions.md`

## 边界

正式实验使用本仓库真实 Git 提交和本机实际测试，不是合成 SHA。缺失测试、旧提交证据和失败测试均是实验设计的一部分，原始记录不会被修正结果覆盖。唯一组员余全霖已完成 24/24 个标签的单人自审与贡献签名，详见 `artifacts/audit/label-audit.json` 和 `docs/contributions.md`；该记录明确不等同于第二人独立交叉复核。GitHub 线上 Actions 记录仍需实际推送运行后生成，本地实验不会冒充远端证据。
