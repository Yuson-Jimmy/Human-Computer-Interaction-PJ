# Real Experiment Target

这是一个仅使用 Python 标准库的小型目标项目。课程实验中的每个变更都对应本仓库可解析的真实 Git 提交；测试命令为：

```bash
python -m unittest discover -s real_project/tests -v
```

该目录只包含被审查的应用代码与测试。实验证据、审查结论和门禁结果保存在提交之外的 `real-experiment/` 与 `artifacts/real/`，避免证据文件自引用目标提交。
