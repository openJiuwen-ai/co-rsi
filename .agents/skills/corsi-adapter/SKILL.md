---
name: corsi-adapter
description: 为 CO-RSI 接入或修改 Target、Benchmark、Worker 适配器；用于用户要求新增或修复适配器、核对真实后端响应、选择最小模板的场景，通过配置复用、离线契约测试和真实调用提供接入证据。
---

# CO-RSI 适配开发

优先复用现有配置。接口签名与模板位于 `src/corsi/contracts/benchmark.py`、`src/corsi/substrate/evaluation/evaluator.py` 与 [assets/templates](assets/templates)；Harness 运行规范见 [src/corsi/agents/AGENTS.md](../../../src/corsi/agents/AGENTS.md)，精确模块规约从 [模块地图](../../agent-docs/README.md) 查阅。

## 入口判断与工作边界

- **明确交付入口**。Recipe 接入通过 `{module, name, config}` 完成接口、装配与真实调用即可；Experiment 接入还须登记 `adapters/benchmarks/registry.py` / `src/corsi/agents/registry.py` 并打通准备、资源与 Recipe 生成链路，不得以 Recipe 冒烟替代 Experiment 验收。入口未明且影响范围时先询问。
- **配置、权限与只读门禁**。`resolve_config` / `normalize_config` / `input_resources` 不得联网或下载数据，运行准备在 `Benchmark.prepare` 执行；Scope 按 `NoAccess > Readonly > Editable` 生效，答案与私有判分留在评分侧并脱敏 `public_feedback`。缺少模型/预算授权、清理未确认或身份冲突时停止真实调用。

## 用量、异常与最小验证顺序

1. **计量与失败语义**：显式声明 `metering`（`external` / `gateway` / `none`，未声明默认 `none`），按真实协议归一化（cache/reasoning 口径须核实，缺失保持未知不得补零）；`requires_usage=False` 不关闭已知用量记录。`retry_safe=True` 仅在已证明可安全重复时声明；遇到 `ExecutionUncertain` 原样传播并保留现场，不得降格为可重试或直接 `rmtree`。
2. **离线与模板检查**：复制 [assets/templates](assets/templates) 后先跑模板契约测试与离线 `doctor --recipe CONFIG --components --format json`；文本 Harness 共用 `corsi.adapters.targets.harness.agent:AgentTarget`，在 `src/corsi/agents/<backend>/` 维护 `resources.yaml`、`seed/` 与 `runner.py`（仅具备 ask/edit 能力时登记 Worker）。
3. **真实冒烟与五段验收**：`run` 即使 `max_attempts=0` 也会先评估 Validation baseline；单题冒烟优先显式 `evaluate --output DIR --snapshot SNAPSHOT_ID --split train --evaluation-id EVAL_ID` 与 `report --output DIR`。输出上限推荐起点见 [运行检查表](../corsi-experiment/references/run-checklist.md#推荐起点与来源)。

每种协议保留至少一份脱敏真实响应样例并断言归一化用量；交付时分别给出 **离线契约测试**、**真实调用**、**评分**、**用量** 与 **清理** 证据，未复测项明确标为未验证。按 [全仓测试规范](../../../docs/testing.md) 与 [Harness 专项验证](../../../tests/README.md#harness-专项验证) 选择用例。
