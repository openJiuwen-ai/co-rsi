---
title: 设计文档索引
author: sync_documents.py
generated: true
---

<!-- 本文件由 .agents/skills/jw-design/scripts/generate_index.py 自动生成，请勿手改。重新生成：python .agents/skills/jw-design/scripts/generate_index.py -->

# 设计文档索引 (INDEX)

按模块目录分组，组内按生命周期展示；跨模块设计在各相关模块下列出。

## 模块目录

| 模块 |
|---|
| [.agents/skills](#module-agents-skills) |
| [RSI/code/agent-core](#module-RSI-code-agent-core) |
| [RSI/code/jiuwenswarm](#module-RSI-code-jiuwenswarm) |
| [config](#module-config) |
| [corsi](#module-corsi) |
| [examples/cannbench_operator](#module-examples-cannbench_operator) |
| [examples/paper_refinement](#module-examples-paper_refinement) |
| [examples/werewolf_arena](#module-examples-werewolf_arena) |
| [experiments](#module-experiments) |
| [experiments/harness-method-comparison](#module-experiments-harness-method-comparison) |
| [experiments/transfer](#module-experiments-transfer) |
| [library/operators](#module-library-operators) |
| [library/operators/optimize](#module-library-operators-optimize) |
| [library/orchestrators](#module-library-orchestrators) |
| [library/recipes](#module-library-recipes) |
| [plugins/rsi-lab](#module-plugins-rsi-lab) |
| [rsi-lab](#module-rsi-lab) |
| [src/corsi/adapters](#module-src-corsi-adapters) |
| [src/corsi/adapters/benchmarks](#module-src-corsi-adapters-benchmarks) |
| [src/corsi/adapters/benchmarks/cannbench](#module-src-corsi-adapters-benchmarks-cannbench) |
| [src/corsi/adapters/benchmarks/paper](#module-src-corsi-adapters-benchmarks-paper) |
| [src/corsi/adapters/targets](#module-src-corsi-adapters-targets) |
| [src/corsi/adapters/targets/harness](#module-src-corsi-adapters-targets-harness) |
| [src/corsi/adapters/workers](#module-src-corsi-adapters-workers) |
| [src/corsi/adapters/workers/miniagent](#module-src-corsi-adapters-workers-miniagent) |
| [src/corsi/agents](#module-src-corsi-agents) |
| [src/corsi/agents/codex](#module-src-corsi-agents-codex) |
| [src/corsi/agents/jiuwenswarm](#module-src-corsi-agents-jiuwenswarm) |
| [src/corsi/agents/miniagent](#module-src-corsi-agents-miniagent) |
| [src/corsi/contracts](#module-src-corsi-contracts) |
| [src/corsi/kernel](#module-src-corsi-kernel) |
| [src/corsi/kernel/evaluation](#module-src-corsi-kernel-evaluation) |
| [src/corsi/migration](#module-src-corsi-migration) |
| [src/corsi/orchestration](#module-src-corsi-orchestration) |
| [src/corsi/reports](#module-src-corsi-reports) |
| [src/corsi/run](#module-src-corsi-run) |
| [src/corsi/substrate](#module-src-corsi-substrate) |
| [src/corsi/substrate/evaluation](#module-src-corsi-substrate-evaluation) |
| [src/corsi/substrate/metering](#module-src-corsi-substrate-metering) |
| [src/corsi/substrate/process](#module-src-corsi-substrate-process) |
| [src/corsi/substrate/sandbox](#module-src-corsi-substrate-sandbox) |
| [src/corsi/substrate/storage](#module-src-corsi-substrate-storage) |
| [src/corsi/substrate/telemetry](#module-src-corsi-substrate-telemetry) |
| [src/corsi/views](#module-src-corsi-views) |

<a id="module-agents-skills"></a>

## .agents/skills

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261114-1126-corsi-usage-skills](archive/D-20261114-1126-corsi-usage-skills/design.md) | CO-RSI 使用 Skill 与最小适配模板设计方案 | superseded | zhangzhongteng | tooling | 2026-11-23 |

<a id="module-RSI-code-agent-core"></a>

## RSI/code/agent-core

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

<a id="module-RSI-code-jiuwenswarm"></a>

## RSI/code/jiuwenswarm

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

<a id="module-config"></a>

## config

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](active/D-20261105-1541-recipe-assembly/design.md) | Recipe 解析与公共装配方案 | in-development | zhangzhongteng | core | 2026-11-24 |

<a id="module-corsi"></a>

## corsi

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1941-generic-artifact-operators](active/D-20261123-1941-generic-artifact-operators/design.md) | 产物优化通用算子与领域能力分层 | in-development | guoyork | core | 2026-11-24 |

<a id="module-examples-cannbench_operator"></a>

## examples/cannbench_operator

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

<a id="module-examples-paper_refinement"></a>

## examples/paper_refinement

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](proposals/D-20261112-2041-paper-artifact-refinement/design.md) | 论文文档优化场景落地方案 | draft | sun_yuqi | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261118-1003-rsi-lab-paper-artifact](archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) | RSI Lab 通用产物优化接入 | superseded | guoyork | tooling | 2026-11-23 |

<a id="module-examples-werewolf_arena"></a>

## examples/werewolf_arena

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1607-werewolf-harness](archive/D-20261123-1607-werewolf-harness/design.md) | 狼人杀前端与 Agent Harness 联合优化 | shipped | guoyork | harness | 2026-11-25 |

<a id="module-experiments"></a>

## experiments

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261110-0937-corsi-compose-entry](archive/D-20261110-0937-corsi-compose-entry/design.md) | Compose 实验入口 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261117-1528-corsi-experiment-composition](archive/D-20261117-1528-corsi-experiment-composition/design.md) | 实验方法与数据配置分离 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-experiments-harness-method-comparison"></a>

## experiments/harness-method-comparison

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1945-corsi-flashrsi-baselines](archive/D-20261109-1945-corsi-flashrsi-baselines/design.md) | FlashRSI 对照基线 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | FlashRSI 主表 MiniAgent 的 C 侧适配 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-experiments-transfer"></a>

## experiments/transfer

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | FlashRSI 主表 MiniAgent 的 C 侧适配 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-library-operators"></a>

## library/operators

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](proposals/D-20261112-2041-paper-artifact-refinement/design.md) | 论文文档优化场景落地方案 | draft | sun_yuqi | core | 2026-11-24 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261105-1420-basic-operators](archive/D-20261105-1420-operators/design.md) | 六步算子与策略组合方案 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261105-1718-operator-registry](archive/D-20261105-1718-operator-registry/design.md) | 算子注册与名称发现方案 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261110-1623-corsi-multi-resource-evolution](archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | Benchmark 多资源演进接入方案 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261112-1950-corsi-yaml-native-methods](archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | YAML 配置原生演进算法 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-library-operators-optimize"></a>

## library/operators/optimize

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1607-werewolf-harness](archive/D-20261123-1607-werewolf-harness/design.md) | 狼人杀前端与 Agent Harness 联合优化 | shipped | guoyork | harness | 2026-11-25 |

<a id="module-library-orchestrators"></a>

## library/orchestrators

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261112-1950-corsi-yaml-native-methods](archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | YAML 配置原生演进算法 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | FlashRSI 主表 MiniAgent 的 C 侧适配 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-library-recipes"></a>

## library/recipes

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](active/D-20261105-1541-recipe-assembly/design.md) | Recipe 解析与公共装配方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |

<a id="module-plugins-rsi-lab"></a>

## plugins/rsi-lab

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1634-rsi-lab-module](proposals/D-20261123-1634-rsi-lab-module/design.md) | RSI Lab 模块设计 | draft | zhangzhongteng | tooling | 2026-11-24 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1840-rsi-lab-native-sessions](active/D-20261123-1840-rsi-lab-native-sessions/design.md) | RSI Lab SDK 原生可见会话与配方边界 | in-development | guoyork | tooling | 2026-11-24 |
| [D-20261125-1923-corsi-run-views](active/D-20261125-1923-corsi-run-views/design.md) | CO-RSI 运行视图与终端进度 | in-development | zhangzhongteng | tooling | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261123-1644-rsi-lab-external-run-control](archive/D-20261123-1644-rsi-lab-external-run-control/design.md) | RSI Lab 外部实验启动与容器接管 | shipped | guoyork | tooling | 2026-11-24 |
| [D-20261117-1936-rsi-lab-yaml-editor](archive/D-20261117-1936-rsi-lab-yaml-editor/design.md) | RSI Lab 高级 YAML 编辑 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261117-2021-rsi-lab-editable-scope](archive/D-20261117-2021-rsi-lab-editable-scope/design.md) | RSI Lab 优化对象与可编辑范围 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261118-1003-rsi-lab-paper-artifact](archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) | RSI Lab 通用产物优化接入 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261118-1509-rsi-lab-harness-base](archive/D-20261118-1509-rsi-lab-harness-base/design.md) | RSI Lab Harness 底座选择 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261118-1707-rsi-lab-experiment-assistant](archive/D-20261118-1707-rsi-lab-experiment-assistant/design.md) | RSI Lab 自然语言实验助手 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261119-1954-rsi-lab-cannbench-product](archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) | RSI Lab 接入 CANNBench 算子源码优化 | superseded | guoyork | tooling | 2026-11-23 |

<a id="module-rsi-lab"></a>

## rsi-lab

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1941-generic-artifact-operators](active/D-20261123-1941-generic-artifact-operators/design.md) | 产物优化通用算子与领域能力分层 | in-development | guoyork | core | 2026-11-24 |

<a id="module-src-corsi-adapters"></a>

## src/corsi/adapters

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261114-1126-corsi-usage-skills](archive/D-20261114-1126-corsi-usage-skills/design.md) | CO-RSI 使用 Skill 与最小适配模板设计方案 | superseded | zhangzhongteng | tooling | 2026-11-23 |
| [D-20261119-1507-neutral-runtime-names](archive/D-20261119-1507-neutral-runtime-names/design.md) | 实验运行代码按职责命名并兼容历史配置 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-adapters-benchmarks"></a>

## src/corsi/adapters/benchmarks

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](proposals/D-20261105-1420-evaluation-engine/design.md) | 三分评估与反馈隔离方案 | draft | zhangzhongteng | core | 2026-11-23 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](active/D-20261106-1015-corsi-agent-integration/design.md) | Agent 与 Benchmark 接入公共底座 | in-development | longyongliu | harness | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-0949-corsi-qa-benchmarks](archive/D-20261109-0949-corsi-qa-benchmarks/design.md) | CO-RSI 主实验表问答基准扩展 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261109-1633-corsi-harness-simplification](archive/D-20261109-1633-corsi-harness-simplification/design.md) | C 分工 Harness 与 Benchmark 接入收敛 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261109-1945-corsi-flashrsi-baselines](archive/D-20261109-1945-corsi-flashrsi-baselines/design.md) | FlashRSI 对照基线 | superseded | longyongliu | tooling | 2026-11-23 |

<a id="module-src-corsi-adapters-benchmarks-cannbench"></a>

## src/corsi/adapters/benchmarks/cannbench

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261119-1954-rsi-lab-cannbench-product](archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) | RSI Lab 接入 CANNBench 算子源码优化 | superseded | guoyork | tooling | 2026-11-23 |

<a id="module-src-corsi-adapters-benchmarks-paper"></a>

## src/corsi/adapters/benchmarks/paper

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](proposals/D-20261112-2041-paper-artifact-refinement/design.md) | 论文文档优化场景落地方案 | draft | sun_yuqi | core | 2026-11-24 |

<a id="module-src-corsi-adapters-targets"></a>

## src/corsi/adapters/targets

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](proposals/D-20261112-2041-paper-artifact-refinement/design.md) | 论文文档优化场景落地方案 | draft | sun_yuqi | core | 2026-11-24 |
| [D-20261123-1634-miniagent-harness](proposals/D-20261123-1634-miniagent-harness/design.md) | MiniAgent Harness 设计 | draft | zhangzhongteng | harness | 2026-11-26 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](active/D-20261106-1015-corsi-agent-integration/design.md) | Agent 与 Benchmark 接入公共底座 | in-development | longyongliu | harness | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1633-corsi-harness-simplification](archive/D-20261109-1633-corsi-harness-simplification/design.md) | C 分工 Harness 与 Benchmark 接入收敛 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261117-2059-corsi-jiuwenswarm-text-profile](archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) | JiuwenSwarm 文本基准配置对齐与有效提示守卫 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261119-1107-codex-python-harness](archive/D-20261119-1107-codex-python-harness/design.md) | Codex Python Harness 扩展接入 | superseded | gxh_1995 | harness | 2026-11-23 |

<a id="module-src-corsi-adapters-targets-harness"></a>

## src/corsi/adapters/targets/harness

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1721-jiuwenswarm-harness-unification](active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | JiuwenSwarm 统一 Harness 接入设计 | in-development | longyongliu | harness | 2026-11-25 |

<a id="module-src-corsi-adapters-workers"></a>

## src/corsi/adapters/workers

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](active/D-20261106-1015-corsi-agent-integration/design.md) | Agent 与 Benchmark 接入公共底座 | in-development | longyongliu | harness | 2026-11-24 |
| [D-20261125-1040-official-harness-integration](active/D-20261125-1040-official-harness-integration/design.md) | CO-RSI 官方 Harness 接入与内核源码演进设计 | in-development | zhangzhongteng | harness | 2026-11-25 |
| [D-20261125-1522-official-harness-execution](active/D-20261125-1522-official-harness-execution/design.md) | CO-RSI 官方 Harness 统一执行方案 | in-development | zhangzhongteng | harness | 2026-11-26 |
| [D-20261125-1721-jiuwenswarm-harness-unification](active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | JiuwenSwarm 统一 Harness 接入设计 | in-development | longyongliu | harness | 2026-11-25 |
| [D-20261126-1638-miniagent-baseagent](active/D-20261126-1638-miniagent-baseagent/design.md) | MiniAgent 候选内核、Rail 与子 Agent | in-development | zhangzhongteng | harness | 2026-11-26 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1607-werewolf-harness](archive/D-20261123-1607-werewolf-harness/design.md) | 狼人杀前端与 Agent Harness 联合优化 | shipped | guoyork | harness | 2026-11-25 |
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-adapters-workers-miniagent"></a>

## src/corsi/adapters/workers/miniagent

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1634-miniagent-harness](proposals/D-20261123-1634-miniagent-harness/design.md) | MiniAgent Harness 设计 | draft | zhangzhongteng | harness | 2026-11-26 |

<a id="module-src-corsi-agents"></a>

## src/corsi/agents

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](active/D-20261106-1015-corsi-agent-integration/design.md) | Agent 与 Benchmark 接入公共底座 | in-development | longyongliu | harness | 2026-11-24 |
| [D-20261125-1040-official-harness-integration](active/D-20261125-1040-official-harness-integration/design.md) | CO-RSI 官方 Harness 接入与内核源码演进设计 | in-development | zhangzhongteng | harness | 2026-11-25 |
| [D-20261125-1721-jiuwenswarm-harness-unification](active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | JiuwenSwarm 统一 Harness 接入设计 | in-development | longyongliu | harness | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1633-corsi-harness-simplification](archive/D-20261109-1633-corsi-harness-simplification/design.md) | C 分工 Harness 与 Benchmark 接入收敛 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261110-1623-corsi-multi-resource-evolution](archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | Benchmark 多资源演进接入方案 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261119-1507-neutral-runtime-names](archive/D-20261119-1507-neutral-runtime-names/design.md) | 实验运行代码按职责命名并兼容历史配置 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-agents-codex"></a>

## src/corsi/agents/codex

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261119-1107-codex-python-harness](archive/D-20261119-1107-codex-python-harness/design.md) | Codex Python Harness 扩展接入 | superseded | gxh_1995 | harness | 2026-11-23 |

<a id="module-src-corsi-agents-jiuwenswarm"></a>

## src/corsi/agents/jiuwenswarm

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261117-2059-corsi-jiuwenswarm-text-profile](archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) | JiuwenSwarm 文本基准配置对齐与有效提示守卫 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261118-1156-jiuwenswarm-prompt-skill](archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) | Jiuwen原生资源的YAML范围配置与演进 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-agents-miniagent"></a>

## src/corsi/agents/miniagent

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1634-miniagent-harness](proposals/D-20261123-1634-miniagent-harness/design.md) | MiniAgent Harness 设计 | draft | zhangzhongteng | harness | 2026-11-26 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261126-1638-miniagent-baseagent](active/D-20261126-1638-miniagent-baseagent/design.md) | MiniAgent 候选内核、Rail 与子 Agent | in-development | zhangzhongteng | harness | 2026-11-26 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | FlashRSI 主表 MiniAgent 的 C 侧适配 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-contracts"></a>

## src/corsi/contracts

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261105-1420-call-metering](archive/D-20261105-1420-call-metering/design.md) | 模型接入、计量与预算方案 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261105-1420-basic-operators](archive/D-20261105-1420-operators/design.md) | 六步算子与策略组合方案 | superseded | zhangzhongteng | core | 2026-11-23 |

<a id="module-src-corsi-kernel"></a>

## src/corsi/kernel

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261105-1541-recipe-assembly](active/D-20261105-1541-recipe-assembly/design.md) | Recipe 解析与公共装配方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1138-durable-concurrency-events](archive/D-20261117-1138-durable-concurrency-events/design.md) | Durable 运行、并发调度与统一事件体系设计 | shipped | zhangzhongteng | core | 2026-11-23 |
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261105-1718-operator-registry](archive/D-20261105-1718-operator-registry/design.md) | 算子注册与名称发现方案 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261105-1938-runtime-logging](archive/D-20261105-1938-runtime-logging/design.md) | 运行日志与执行事实补齐设计方案 | superseded | zhangzhongteng | observability | 2026-11-23 |
| [D-20261114-1123-corsi-doctor](archive/D-20261114-1123-corsi-doctor/design.md) | CO-RSI 环境预检设计方案 | superseded | zhangzhongteng | tooling | 2026-11-23 |

<a id="module-src-corsi-kernel-evaluation"></a>

## src/corsi/kernel/evaluation

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](proposals/D-20261105-1420-evaluation-engine/design.md) | 三分评估与反馈隔离方案 | draft | zhangzhongteng | core | 2026-11-23 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1449-corsi-evaluation-recovery](archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | CO-RSI 单题恢复与独立基准评测 | superseded | longyongliu | core | 2026-11-23 |

<a id="module-src-corsi-migration"></a>

## src/corsi/migration

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261116-1950-run-record-migration](archive/D-20261116-1950-run-record-migration/design.md) | 运行记录版本迁移设计 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261119-1507-neutral-runtime-names](archive/D-20261119-1507-neutral-runtime-names/design.md) | 实验运行代码按职责命名并兼容历史配置 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-orchestration"></a>

## src/corsi/orchestration

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1138-durable-concurrency-events](archive/D-20261117-1138-durable-concurrency-events/design.md) | Durable 运行、并发调度与统一事件体系设计 | shipped | zhangzhongteng | core | 2026-11-23 |
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |

<a id="module-src-corsi-reports"></a>

## src/corsi/reports

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1634-rsi-lab-module](proposals/D-20261123-1634-rsi-lab-module/design.md) | RSI Lab 模块设计 | draft | zhangzhongteng | tooling | 2026-11-24 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1053-corsi-readable-experiments](active/D-20261109-1053-corsi-readable-experiments/design.md) | CO-RSI 实验目录与阅读层设计 | in-development | longyongliu | tooling | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261111-1538-corsi-readable-artifacts](archive/D-20261111-1538-corsi-readable-artifacts/design.md) | 实验产物阅读入口与对比报告 | superseded | longyongliu | tooling | 2026-11-23 |

<a id="module-src-corsi-run"></a>

## src/corsi/run

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261123-1634-miniagent-harness](proposals/D-20261123-1634-miniagent-harness/design.md) | MiniAgent Harness 设计 | draft | zhangzhongteng | harness | 2026-11-26 |
| [D-20261123-1634-rsi-lab-module](proposals/D-20261123-1634-rsi-lab-module/design.md) | RSI Lab 模块设计 | draft | zhangzhongteng | tooling | 2026-11-24 |
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](active/D-20261105-1541-recipe-assembly/design.md) | Recipe 解析与公共装配方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261106-1015-corsi-agent-integration](active/D-20261106-1015-corsi-agent-integration/design.md) | Agent 与 Benchmark 接入公共底座 | in-development | longyongliu | harness | 2026-11-24 |
| [D-20261109-1053-corsi-readable-experiments](active/D-20261109-1053-corsi-readable-experiments/design.md) | CO-RSI 实验目录与阅读层设计 | in-development | longyongliu | tooling | 2026-11-24 |
| [D-20261116-1028-evolution-orchestrator](active/D-20261116-1028-evolution-orchestrator/design.md) | 演进编排层与算子解耦设计 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261124-2216-corsi-host-runtime](active/D-20261124-2216-corsi-host-runtime/design.md) | CO-RSI 宿主机命令与 Docker 运行时 | in-development | zhangzhongteng | tooling | 2026-11-24 |
| [D-20261125-1040-official-harness-integration](active/D-20261125-1040-official-harness-integration/design.md) | CO-RSI 官方 Harness 接入与内核源码演进设计 | in-development | zhangzhongteng | harness | 2026-11-25 |
| [D-20261125-1522-official-harness-execution](active/D-20261125-1522-official-harness-execution/design.md) | CO-RSI 官方 Harness 统一执行方案 | in-development | zhangzhongteng | harness | 2026-11-26 |
| [D-20261125-1721-jiuwenswarm-harness-unification](active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | JiuwenSwarm 统一 Harness 接入设计 | in-development | longyongliu | harness | 2026-11-25 |
| [D-20261125-1923-corsi-run-views](active/D-20261125-1923-corsi-run-views/design.md) | CO-RSI 运行视图与终端进度 | in-development | zhangzhongteng | tooling | 2026-11-25 |
| [D-20261126-1638-miniagent-baseagent](active/D-20261126-1638-miniagent-baseagent/design.md) | MiniAgent 候选内核、Rail 与子 Agent | in-development | zhangzhongteng | harness | 2026-11-26 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261120-1521-method-operator-contracts](archive/D-20261120-1521-method-operator-contracts/design.md) | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | shipped | zhangzhongteng | core | 2026-11-24 |
| [D-20261105-1721-unified-cli](archive/D-20261105-1721-unified-cli/design.md) | 统一命令行与显式评估设计 | superseded | zhangzhongteng | tooling | 2026-11-23 |
| [D-20261109-0949-corsi-qa-benchmarks](archive/D-20261109-0949-corsi-qa-benchmarks/design.md) | CO-RSI 主实验表问答基准扩展 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261109-1449-corsi-evaluation-recovery](archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | CO-RSI 单题恢复与独立基准评测 | superseded | longyongliu | core | 2026-11-23 |
| [D-20261110-0937-corsi-compose-entry](archive/D-20261110-0937-corsi-compose-entry/design.md) | Compose 实验入口 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261110-1623-corsi-multi-resource-evolution](archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | Benchmark 多资源演进接入方案 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261111-1538-corsi-readable-artifacts](archive/D-20261111-1538-corsi-readable-artifacts/design.md) | 实验产物阅读入口与对比报告 | superseded | longyongliu | tooling | 2026-11-23 |
| [D-20261112-1950-corsi-yaml-native-methods](archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | YAML 配置原生演进算法 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261114-1123-corsi-doctor](archive/D-20261114-1123-corsi-doctor/design.md) | CO-RSI 环境预检设计方案 | superseded | zhangzhongteng | tooling | 2026-11-23 |
| [D-20261114-1126-corsi-usage-skills](archive/D-20261114-1126-corsi-usage-skills/design.md) | CO-RSI 使用 Skill 与最小适配模板设计方案 | superseded | zhangzhongteng | tooling | 2026-11-23 |
| [D-20261117-1528-corsi-experiment-composition](archive/D-20261117-1528-corsi-experiment-composition/design.md) | 实验方法与数据配置分离 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261117-2021-rsi-lab-editable-scope](archive/D-20261117-2021-rsi-lab-editable-scope/design.md) | RSI Lab 优化对象与可编辑范围 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261118-1156-jiuwenswarm-prompt-skill](archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) | Jiuwen原生资源的YAML范围配置与演进 | superseded | longyongliu | harness | 2026-11-23 |
| [D-20261118-1509-rsi-lab-harness-base](archive/D-20261118-1509-rsi-lab-harness-base/design.md) | RSI Lab Harness 底座选择 | superseded | guoyork | tooling | 2026-11-23 |
| [D-20261119-1507-neutral-runtime-names](archive/D-20261119-1507-neutral-runtime-names/design.md) | 实验运行代码按职责命名并兼容历史配置 | superseded | longyongliu | harness | 2026-11-23 |

<a id="module-src-corsi-substrate"></a>

## src/corsi/substrate

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1157-tree-parallel-exploration](active/D-20261125-1157-tree-parallel-exploration/design.md) | 基于演化树的通用并行探索设计方案 | in-development | guoyork | core | 2026-11-25 |

<a id="module-src-corsi-substrate-evaluation"></a>

## src/corsi/substrate/evaluation

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](proposals/D-20261105-1420-evaluation-engine/design.md) | 三分评估与反馈隔离方案 | draft | zhangzhongteng | core | 2026-11-23 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261109-1449-corsi-evaluation-recovery](archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | CO-RSI 单题恢复与独立基准评测 | superseded | longyongliu | core | 2026-11-23 |

<a id="module-src-corsi-substrate-metering"></a>

## src/corsi/substrate/metering

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-call-metering](archive/D-20261105-1420-call-metering/design.md) | 模型接入、计量与预算方案 | superseded | zhangzhongteng | core | 2026-11-23 |

<a id="module-src-corsi-substrate-process"></a>

## src/corsi/substrate/process

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1138-durable-concurrency-events](archive/D-20261117-1138-durable-concurrency-events/design.md) | Durable 运行、并发调度与统一事件体系设计 | shipped | zhangzhongteng | core | 2026-11-23 |
| [D-20261114-1532-corsi-sandbox](archive/D-20261114-1532-corsi-sandbox/design.md) | CO-RSI 沙箱隔离设计方案 | superseded | zhangzhongteng | security | 2026-11-23 |

<a id="module-src-corsi-substrate-sandbox"></a>

## src/corsi/substrate/sandbox

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261124-2216-corsi-host-runtime](active/D-20261124-2216-corsi-host-runtime/design.md) | CO-RSI 宿主机命令与 Docker 运行时 | in-development | zhangzhongteng | tooling | 2026-11-24 |
| [D-20261125-1040-official-harness-integration](active/D-20261125-1040-official-harness-integration/design.md) | CO-RSI 官方 Harness 接入与内核源码演进设计 | in-development | zhangzhongteng | harness | 2026-11-25 |
| [D-20261125-1522-official-harness-execution](active/D-20261125-1522-official-harness-execution/design.md) | CO-RSI 官方 Harness 统一执行方案 | in-development | zhangzhongteng | harness | 2026-11-26 |
| [D-20261125-1721-jiuwenswarm-harness-unification](active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | JiuwenSwarm 统一 Harness 接入设计 | in-development | longyongliu | harness | 2026-11-25 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261114-1532-corsi-sandbox](archive/D-20261114-1532-corsi-sandbox/design.md) | CO-RSI 沙箱隔离设计方案 | superseded | zhangzhongteng | security | 2026-11-23 |

<a id="module-src-corsi-substrate-storage"></a>

## src/corsi/substrate/storage

### 开发前 (proposals)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](proposals/D-20261125-1024-harness-core-source-evolution/design.md) | 大型 Harness 核心源码演进可行性分析与实施方案 | draft | longyongliu | harness | 2026-11-25 |

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |
| [D-20261109-1053-corsi-readable-experiments](active/D-20261109-1053-corsi-readable-experiments/design.md) | CO-RSI 实验目录与阅读层设计 | in-development | longyongliu | tooling | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-snapshot-management](archive/D-20261105-1420-snapshot-management/design.md) | 快照、受限视图与候选提交方案 | superseded | zhangzhongteng | core | 2026-11-23 |
| [D-20261116-1950-run-record-migration](archive/D-20261116-1950-run-record-migration/design.md) | 运行记录版本迁移设计 | superseded | zhangzhongteng | core | 2026-11-23 |

<a id="module-src-corsi-substrate-telemetry"></a>

## src/corsi/substrate/telemetry

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](active/D-20261105-1420-kernel-runtime/design.md) | 持久化执行与中断恢复方案 | in-development | zhangzhongteng | core | 2026-11-24 |

### 开发后 (archive)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261117-1138-durable-concurrency-events](archive/D-20261117-1138-durable-concurrency-events/design.md) | Durable 运行、并发调度与统一事件体系设计 | shipped | zhangzhongteng | core | 2026-11-23 |
| [D-20261105-1938-runtime-logging](archive/D-20261105-1938-runtime-logging/design.md) | 运行日志与执行事实补齐设计方案 | superseded | zhangzhongteng | observability | 2026-11-23 |

<a id="module-src-corsi-views"></a>

## src/corsi/views

### 开发中 (active)

| ID | 标题 | 状态 | 作者 | 领域 | 更新日期 |
|---|---|---|---|---|---|
| [D-20261125-1923-corsi-run-views](active/D-20261125-1923-corsi-run-views/design.md) | CO-RSI 运行视图与终端进度 | in-development | zhangzhongteng | tooling | 2026-11-25 |
