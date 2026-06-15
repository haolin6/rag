# Eval Goal Artifacts

这个目录用于保存每个 goal 执行过程中生成的文档化产物。

命名规则：

```text
G<goal_number>_<artifact_name>_v<version>.md
```

示例：

```text
G01_eval_asset_inventory.md
G01_domain_boundary_report.md
G03_eval_contract_v1.md
G04_mini_scorecard_v1.md
G06_badcase_lifecycle_v1.md
```

边界：

- artifact 可以记录盘点、设计、映射、scorecard、triage rubric。
- artifact 不等于正式 eval dataset。
- artifact 不等于正式 historical report。
- 如果 artifact 中包含 smoke 或 stub 结果，必须显式标注 `smoke_only` 或 `stub_only`。

