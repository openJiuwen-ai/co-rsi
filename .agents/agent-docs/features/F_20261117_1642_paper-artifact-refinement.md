---
id: F_20261117_1642_paper-artifact-refinement
title: 论文文档优化场景与可选成对评测端口
type: F
author: sun_yuqi
author_email: sunyuqi4@huawei.com
modules:
- src/corsi/contracts
- src/corsi/kernel
- src/corsi/orchestration
- library/operators
- src/corsi/adapters/benchmarks/paper
- examples/paper_refinement
files:
- src/corsi/contracts/interfaces.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/runtime.py
- src/corsi/orchestration/operators.py
- src/corsi/adapters/benchmarks/paper/benchmark.py
- src/corsi/adapters/benchmarks/paper/pairwise_evaluator.py
- examples/paper_refinement/recipe.yaml
- tests/integration/pipelines/test_pairwise_hook.py
- tests/support/pairwise_hook.py
- tests/integration/pipelines/test_paper_recipe.py
designs:
- D-20261112-2041-paper-artifact-refinement
---

# 论文文档优化场景与可选成对评测端口

## 1. 实施范围

按 D-20261112-2041-paper-artifact-refinement 落地：

- **核心（仅加法）**：可选 `evaluation.pairwise` 端口。
  - `frozen/interfaces.py`：新增 `PairwiseEvaluator.compare(parent, candidate, *, context)` 与 `PairedGateOperator.decide_paired`。
  - `kernel/recipe.py`：`pairwise` 组件类型（方法 `compare`，经 `from_runtime` 构造）；未配置时 recipe 归一化结果不变。
  - `kernel/assembly.py`：pairwise 与 benchmark 共享 runtime，并额外拿到 benchmark 归一化配置。
  - `kernel/runtime.py`：`Kernel(pairwise=...)`；`_pairwise` 每个 attempt 只调用一次（journal 键 `<attempt>:pairwise`，幂等，可重试），用量以 `grading_usage` / `external` 计量；`_gate_method` 在 Gate 实现 `decide_paired` 时切换方法名。
  - `orchestration/operators.py`：`OperatorBindings._gate` 在配置了 pairwise 时先取成对报告，再按 Gate 能力传参。
- **场景**：`library/specialized/paper_artifact/`（Judge 子系统、benchmark、target、pairwise evaluator、四个专用算子）与 `scenarios/paper_artifact_refinement/`（case-0 测试论文、recipe、Dockerfile、场景说明 README）。

## 2. 与设计的偏差

| 项 | 设计 | 实际 | 原因 |
|---|---|---|---|
| grade 阶段计量（I-06） | 在 `evaluator.py` 新增 grade 计量分支 | 不改 `evaluator.py`；`PaperJudgeBenchmark` 声明 `metering = "external"` | 当前核心已按组件 `metering` 记录 grade 阶段 `token_usage`，无需再加分支 |
| pairwise 接入点 | 在 kernel gate 调用处插入 | 放在 `OperatorBindings._gate` + `Kernel._gate_method` | 核心已改为 orchestrator + 绑定层，放在绑定层后 default / batch / gepa / ahe / rrsi 都生效 |
| 通用算子路径 | `library.{mutate,diagnose,gate}` | `library.operators.{mutate,diagnose,gate}` | 跟随目录重构 |
| recipe 结构 | 顶层 `operators:` | `orchestrator: {use: default, config: {}, operators: ...}` | 跟随 recipe schema 变更 |

## 3. 验证

- 场景与端口测试：`tests/library/paper_artifact`、`tests/integration/test_pairwise_hook.py` 全部通过（191 passed）。
- 全量回归（基于 `bee1a59`）：1960 passed / 97 skipped / 3 failed。2 个失败为 `tests/integration/test_algotune_recipe.py`（环境缺 scipy）；1 个为 `tests/integration/test_native_methods.py::test_public_method_modification_final_audit_transfer_and_resume[ace]`。3 个在上游基线 `bee1a59` 上同样失败，与本改动无关。
- 未配置 `evaluation.pairwise` 的 recipe：归一化结果和 `Kernel.config` 都不出现 `pairwise` 键，Gate 仍调用 `decide`；现有 recipe / 编排测试照常通过。

## 4. 遗留

- 真实运行的运行目录与原始数据不在本提交内；场景 README 第 8 节只保留汇总。
