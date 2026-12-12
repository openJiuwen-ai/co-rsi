---
name: corsi-experiment
description: 在 CO-RSI 中准备、运行或恢复 baseline/evolution/transfer 实验；用于用户要求启动实验、选择配置、核对预算或解释报告的场景，提供入口判断、参数核对、终态与失败解释；只读请求直接读取报告。
---

# CO-RSI 实验运行

先辨认请求类型（新实验、恢复运行、冻结评估/迁移、只读报告）并读取 [运行检查表](references/run-checklist.md)。新增或修复适配器转交 [corsi-adapter](../corsi-adapter/SKILL.md)。

## 入口判断与标准命令

- **核对注册项**：用 `BENCHMARKS`（`adapters/benchmarks/registry.py`）与 `HARNESSES`（`src/corsi/agents/registry.py`）确认是否走 Experiment YAML；未注册实现在用户同意下走 Recipe，不得未经说明切换入口。
- **授权与门禁**：缺少模型/预算授权、清理未确认、或声明值与实际生效值不一致（如 `cost_limit_ignored=true`）时停止真实调用并询问；`--deep` 与 `--probe-model` 仅在明确授权下运行。

```sh
python -m corsi doctor --experiment CONFIG --components --format json   # Recipe 改用 --recipe
python -m corsi prepare --config CONFIG --output DIR                    # 离线加 --offline --dataset-cache ...
python -m corsi run --output DIR --resume                               # max_attempts=0 仍会评估 Validation baseline
python -m corsi evaluate --output DIR --snapshot SNAPSHOT_ID --split train --evaluation-id EVAL_ID
python -m corsi report --output DIR                                     # 只读查看，禁止误加 --refresh
```

## 运行、恢复与只读边界

- **恢复与新建**：原配置与实现不变时用原目录 `--resume`；实现、行为配置、数据或价格策略变化须新建输出目录。`ExecutionUncertain` 或归属未明时保留现场与锁文件，禁止删锁或按历史 PID 强杀。
- **只读报告**：查看已有结果只用 `report --output DIR` 或直接读取已有报告，禁止触发 `doctor`、`prepare` 或 `report --refresh`（除非用户明确要求刷新）。

交付时汇报入口选择、配置与实际生效差异、完成数/终态、用量与费用完整性及证据路径。
