# Iteration 29：LlamaFactory Smoke Script Standardization

## 1. 本轮目标

本轮推进 P2 缺口：LlamaFactory 训练级 clean-room reproduction 仍未完成。

目标不是运行训练，而是把早期 hardcoded smoke 脚本更新为当前推荐的 dedicated training env 方案，避免后续 smoke 时误用旧的 `new_project` Python 环境。

## 2. 为什么这一轮值得先做

现有文档已经说明应该创建 `llamafactory-train` 环境，但旧脚本仍指向：

- `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`

这会造成面试复现路径不一致：文档说 dedicated env，脚本却用旧 env。因此本轮先修执行入口，不创建环境、不安装依赖、不跑训练。

## 3. 本轮调整了什么

- 更新 `scripts/run_doc2dial_smoke_sft.ps1`
- 更新 `scripts/run_preference_dpo_smoke.ps1`
- 更新 `scripts/run_project_verification.py`，加入 LlamaFactory smoke-script syntax check
- 更新 `docs/llamafactory_training_smoke_plan.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`

## 4. 运行命令

脚本语法检查：

```powershell
$null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 scripts\run_doc2dial_smoke_sft.ps1))
$null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 scripts\run_preference_dpo_smoke.ps1))
```

结果：

- `SFT_SCRIPT_PARSE_OK`
- `DPO_SCRIPT_PARSE_OK`

项目级验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

## 5. 这一步对应的学习/面试要点

- 环境复现不是只写 manifest，还要保证执行脚本与 manifest 指向同一个环境策略。
- 旧脚本如果继续指向过时 env，会削弱“可复现”的可信度。
- 这一步只能 claim smoke scripts standardized，不能 claim SFT/DPO smoke passed。

## 6. 还差什么

- 仍需要创建 `llamafactory-train` conda env。
- 仍需要运行 `.\scripts\run_doc2dial_smoke_sft.ps1`。
- SFT smoke 成功后，才考虑运行 `.\scripts\run_preference_dpo_smoke.ps1`。
- 当前 `llamafactory_end_to_end_training_status` 仍是 `not_run_heavy_boundary`。

## 7. 自审结论

本轮关闭的是“smoke 执行脚本与 dedicated env 策略不一致”的问题。

本轮没有关闭“training env 已创建”或“SFT/DPO smoke 已运行”的问题。验证矩阵中 LlamaFactory smoke scripts 应标为 `partial`。
