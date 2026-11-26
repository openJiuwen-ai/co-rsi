---
id: D-20261123-1634-miniagent-harness
title: MiniAgent Harness 设计
type: D
slug: miniagent-harness
status: draft
stage: proposals
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-23'
updated: '2026-11-26'
domain: harness
modules:
- src/corsi/agents/miniagent
- src/corsi/adapters/workers/miniagent
- src/corsi/adapters/targets
- src/corsi/run
related:
- D-20261126-1638-miniagent-baseagent
- D-20261106-1015-corsi-agent-integration
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
files:
- src/corsi/agents/registry.py
- src/corsi/agents/miniagent/runner.py
- src/corsi/adapters/workers/miniagent.py
---

# MiniAgent Harness 设计

候选 SDK 内核、Rail 和子 Agent 的后续设计见 [D-20261126-1638-miniagent-baseagent](../../active/D-20261126-1638-miniagent-baseagent/design.md)。

MiniAgent 以同一组运行模块支持答题与修改，但两条路径拥有独立配置、资源根和输出。Harness 主设计维护公共接入规则，本文维护 MiniAgent 的 profile、执行环境与两条实际调用链。 [Harness 主设计](../../active/D-20261106-1015-corsi-agent-integration/design.md)

[Worker 请求与工作区](../../../specs/corsi/S_15_agent-components.md#外部-agent-请求与暂存交接) · [编辑与监督](../../../specs/corsi/S_10_managed-execution.md#外部-agent-的监督与清理)

## 从 Harness 注册到一道题的输出

1. 注册项 HARNESSES["miniagent"] 指定候选校验、MiniAgentAdapter、容器入口、资源清单及 Worker。prepare_profile 读取 agent.resources，materialize_benchmark 按 text、benchmark-initial 或 benchmark-evolution 物化种子并冻结声明。evolution 允许按方法选择资源，initial 供冻结条件使用。 [注册](../../../../../src/corsi/agents/registry.py) · [资源实现](../../../../../src/corsi/agents/miniagent/__init__.py) · [准备](../../../../../src/corsi/run/harness.py)
2. AgentTarget 按 snapshot_id 取得候选，并将公开任务交给 MiniAgentAdapter。适配器检查目录和运行选项；候选须包含 components.yaml、agent.yaml、运行入口以及所选系统指令。设置容器镜像时交给 Broker；进程路径也把候选和 Task 工作目录分开。 [AgentTarget](../../../../../src/corsi/adapters/targets/harness/agent.py) · [MiniAgentAdapter](../../../../../src/corsi/agents/miniagent/runner.py) · [Broker 交接](../../../../../src/corsi/adapters/targets/harness/broker.py)
3. MiniAgent 从候选 agent.yaml 加载 prompt、Skill、工具、middleware 和子 Agent 资源，执行模型与工具循环。Task 文件工具按配置启用并作用于任务工作区。可信模型网关在相应容器配置下约束模型出口和物理调用。答复、轨迹、用量及失败返回适配器，Benchmark 再判分。非 finished 或传输异常按适配器记录错误和计量完整性；轮数限制与物理请求数分别解释。 [资源加载](../../../../../src/corsi/agents/miniagent/resources/runtime/workspace.py) · [任务循环](../../../../../src/corsi/agents/miniagent/resources/runtime/agent.py) · [评估设计](../D-20261105-1420-evaluation-engine/design.md)

## 从 Optimize 到工作区改动

1. **Optimize 提交编辑材料。** `MiniAgentHarnessOptimize` 用受计量的 `ctx.model.invoke` 提交 `operation=edit`、含训练诊断的编辑指令、候选的可见文件字节及 Scope。 [方法装配](../../../../../src/corsi/run/native_methods.py) · [Optimize](../../../../../library/operators/optimize/native_methods.py)
2. **客户端准备 checkout。** Worker 配置为编辑设定轮数和超时。`NativeAgentClient` 校验输入路径并构造临时 checkout，再按 Harness 注册把 checkout、编辑指令和 Scope 交给 `MiniAgentWorker`。 [受计量客户端](../../../../../src/corsi/adapters/workers/native/client.py)
3. **Worker 在暂存区编辑。** `MiniAgentWorker.aedit` 用独立运行资源编辑精确文件或 Scope 允许的暂存视图，成功且路径校验通过后交回 checkout，由客户端返回完整字节树、输出与回执。 [Worker](../../../../../src/corsi/adapters/workers/miniagent.py) · [工作区 staging](../../../../../src/corsi/adapters/workers/workspace/staging.py)
4. **Optimize 验证并写回。** Optimize 根据字节差异和 AHE manifest 将合法增删改写入 `CandidateWorkspace`，框架重算实际 Diff 并校验 Scope 后提交候选快照。 [编排设计](../../active/D-20261116-1028-evolution-orchestrator/design.md) · [恢复设计](../../active/D-20261105-1420-kernel-runtime/design.md)

通用 AHE 使用本地受管 Worker，固定工具资源模式须经 Broker 隔离，加载 `benchmark-initial` 并使用受 Scope 约束的编辑器。文本提案可绑定独立模型 Worker，`ask` 只交付文本及回执。空修改或 manifest 无效时保留诊断，编排可跳过候选评测；异常或取消保存已知用量和诊断，未完成的暂存编辑不会写回。

将 Target 种子和 Worker 运行资源分开，使候选自身的演进不会更换编辑器的运行能力或权限。验收覆盖一次 Task 的候选指令与实际返回、一份越权编辑和一次 Worker 取消，并分别核对 Task 工作区、Worker staging 与正式候选的变化。固定包、模型和对照预算见研究入口。 [研究条件](../../../../../experiments/harness-method-comparison/README.md)

## 历史决定与评审

各项决定的评审记录见下列原设计。

- Target 与 Worker 两条链。[FlashRSI 主表 MiniAgent 的 C 侧适配](../../archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)
