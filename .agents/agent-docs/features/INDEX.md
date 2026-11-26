---
title: 实施与决策 F索引
author: sync_documents.py
generated: true
---

# 实施与决策 F索引

由 sync_documents.py 从文档 frontmatter 自动生成；请修改源文档后重新生成，不手工维护。

按模块分组；跨模块文档在各相关分组展示。

## 模块导航

| 模块 |
|---|
| [.agents/skills/corsi-adapter](#module-agents-skills-corsi-adapter) |
| [.agents/skills/corsi-experiment](#module-agents-skills-corsi-experiment) |
| [.agents/skills/jw-design](#module-agents-skills-jw-design) |
| [RSI/comparison_experiments](#module-RSI-comparison_experiments) |
| [config](#module-config) |
| [containers/cannbench](#module-containers-cannbench) |
| [corsi](#module-corsi) |
| [docs](#module-docs) |
| [examples](#module-examples) |
| [examples/cannbench_operator](#module-examples-cannbench_operator) |
| [examples/paper_refinement](#module-examples-paper_refinement) |
| [examples/searchqa_harness](#module-examples-searchqa_harness) |
| [examples/werewolf_arena](#module-examples-werewolf_arena) |
| [experiments](#module-experiments) |
| [experiments/harness-method-comparison](#module-experiments-harness-method-comparison) |
| [experiments/transfer](#module-experiments-transfer) |
| [library](#module-library) |
| [library/operators](#module-library-operators) |
| [library/operators/optimize](#module-library-operators-optimize) |
| [library/orchestrators](#module-library-orchestrators) |
| [library/recipes](#module-library-recipes) |
| [local_runs/cann-transpose-baseline-20261126](#module-local_runs-cann-transpose-baseline-20261126) |
| [plugins/rsi-lab](#module-plugins-rsi-lab) |
| [rsi-lab](#module-rsi-lab) |
| [src/corsi](#module-src-corsi) |
| [src/corsi/adapters](#module-src-corsi-adapters) |
| [src/corsi/adapters/benchmarks](#module-src-corsi-adapters-benchmarks) |
| [src/corsi/adapters/benchmarks/cannbench](#module-src-corsi-adapters-benchmarks-cannbench) |
| [src/corsi/adapters/benchmarks/fixed_dataset](#module-src-corsi-adapters-benchmarks-fixed_dataset) |
| [src/corsi/adapters/benchmarks/paper](#module-src-corsi-adapters-benchmarks-paper) |
| [src/corsi/adapters/targets/harness](#module-src-corsi-adapters-targets-harness) |
| [src/corsi/adapters/workers](#module-src-corsi-adapters-workers) |
| [src/corsi/adapters/workers/continuous_session](#module-src-corsi-adapters-workers-continuous_session) |
| [src/corsi/agents](#module-src-corsi-agents) |
| [src/corsi/agents/claude](#module-src-corsi-agents-claude) |
| [src/corsi/agents/codex](#module-src-corsi-agents-codex) |
| [src/corsi/agents/codex/source](#module-src-corsi-agents-codex-source) |
| [src/corsi/agents/dsh](#module-src-corsi-agents-dsh) |
| [src/corsi/agents/jiuwenswarm](#module-src-corsi-agents-jiuwenswarm) |
| [src/corsi/agents/miniagent](#module-src-corsi-agents-miniagent) |
| [src/corsi/agents/pi](#module-src-corsi-agents-pi) |
| [src/corsi/checkpoint](#module-src-corsi-checkpoint) |
| [src/corsi/contracts](#module-src-corsi-contracts) |
| [src/corsi/kernel](#module-src-corsi-kernel) |
| [src/corsi/migration](#module-src-corsi-migration) |
| [src/corsi/orchestration](#module-src-corsi-orchestration) |
| [src/corsi/reports](#module-src-corsi-reports) |
| [src/corsi/run](#module-src-corsi-run) |
| [src/corsi/substrate](#module-src-corsi-substrate) |
| [src/corsi/substrate/evaluation](#module-src-corsi-substrate-evaluation) |
| [src/corsi/substrate/process](#module-src-corsi-substrate-process) |
| [src/corsi/substrate/sandbox](#module-src-corsi-substrate-sandbox) |
| [src/corsi/substrate/telemetry](#module-src-corsi-substrate-telemetry) |
| [src/corsi/views](#module-src-corsi-views) |
| [tests](#module-tests) |
| [tests/experiments/harness_method_comparison](#module-tests-experiments-harness_method_comparison) |
| [tests/integration](#module-tests-integration) |
| [tests/run](#module-tests-run) |

<a id="module-agents-skills-corsi-adapter"></a>

## .agents/skills/corsi-adapter

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |

<a id="module-agents-skills-corsi-experiment"></a>

## .agents/skills/corsi-experiment

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |

<a id="module-agents-skills-jw-design"></a>

## .agents/skills/jw-design

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261118_0913_stable-document-indexes](F_20261118_0913_stable-document-indexes.md) | F | 稳定文档索引生成 | zhangzhongteng | 无独立 D：按会话确认的索引同步方案实施，无独立设计文档。 |

<a id="module-RSI-comparison_experiments"></a>

## RSI/comparison_experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1928_server-handoff](F_20261109_1928_server-handoff.md) | F | RSI 对比实验迁移交接与历史证据归档 | gxh_1995 | 无独立 D：用户要求迁移现有工作、清理并提交远程；不改变演进机制，没有独立设计。 |

<a id="module-config"></a>

## config

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_2028_yaml-price-config](F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |

<a id="module-containers-cannbench"></a>

## containers/cannbench

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1456_cannbench-runtime-image](F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |

<a id="module-corsi"></a>

## corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261123_2004_generic-artifact-operators](F_20261123_2004_generic-artifact-operators.md) | F | 通用产物算子、任务知识与多 Agent 目标 | guoyork | [D-20261123-1941-generic-artifact-operators](../designs/active/D-20261123-1941-generic-artifact-operators/design.md) |

<a id="module-docs"></a>

## docs

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_1648_open-source-review-followup](F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261119_1733_adapter-roles-and-release-root](F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_1959_release-closure](F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |

<a id="module-examples"></a>

## examples

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1718_open-source-layout](F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_2112_retire-algotune-example](F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |
| [F_20261120_1138_research-recipe-layout](F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261125_1621_official_examples_consolidation](F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-examples-cannbench_operator"></a>

## examples/cannbench_operator

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1222_cannforge-product-loop](F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261126_1135_transpose-baseline](F_20261126_1135_transpose-baseline.md) | F | Micro集合Transpose全新baseline与服务器官方验证 | guoyork | 无独立 D：按用户要求开发独立实验baseline，复用已有CANNBench评分适配器和官方工程骨架，无平台接口变更。 |

<a id="module-examples-paper_refinement"></a>

## examples/paper_refinement

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |

<a id="module-examples-searchqa_harness"></a>

## examples/searchqa_harness

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1552_searchqa_initial_evaluation](F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-examples-werewolf_arena"></a>

## examples/werewolf_arena

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261123_1655_werewolf-harness-arena](F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |

<a id="module-experiments"></a>

## experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1647_corsi-experiment-composition](F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](../designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](../designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1718_open-source-layout](F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261120_1138_research-recipe-layout](F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |

<a id="module-experiments-harness-method-comparison"></a>

## experiments/harness-method-comparison

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |

<a id="module-experiments-transfer"></a>

## experiments/transfer

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |

<a id="module-library"></a>

## library

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1718_operator-registry](F_20261105_1718_operator-registry.md) | F | 算子注册与名称发现实施 | zhangzhongteng | [D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_1957_operator-strategies](F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](../designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261115_1702_continuous-session-mutator](F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261119_1618_first-open-source-release-layout](F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |

<a id="module-library-operators"></a>

## library/operators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1456_cannbench-runtime-image](F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261110_1610_cannbench-profiling-api](F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261110_1655_corsi-multi-resource-evolution](F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](../designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261118_1059_rsi-lab-artifact-recipes](F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](../designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [F_20261119_1136_operator-library-ownership](F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-library-operators-optimize"></a>

## library/operators/optimize

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261115_1702_continuous-session-mutator](F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |
| [F_20261123_1655_werewolf-harness-arena](F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1513_official_harness_role_isolation](F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](../designs/active/D-20261125-1522-official-harness-execution/design.md) |

<a id="module-library-orchestrators"></a>

## library/orchestrators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1149_durable-concurrency-events](F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261126_1623_checkpoint-branch](F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |

<a id="module-library-recipes"></a>

## library/recipes

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |

<a id="module-local_runs-cann-transpose-baseline-20261126"></a>

## local_runs/cann-transpose-baseline-20261126

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261126_1135_transpose-baseline](F_20261126_1135_transpose-baseline.md) | F | Micro集合Transpose全新baseline与服务器官方验证 | guoyork | 无独立 D：按用户要求开发独立实验baseline，复用已有CANNBench评分适配器和官方工程骨架，无平台接口变更。 |

<a id="module-plugins-rsi-lab"></a>

## plugins/rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1739_rsi-lab-package](F_20261117_1739_rsi-lab-package.md) | F | CO-RSI 仓库内的 RSI Lab 插件 | guoyork | [D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1930_rsi-lab-theme](F_20261117_1930_rsi-lab-theme.md) | F | RSI Lab 亮色主题 | guoyork | 无独立 D：用户指定新增亮色主题与右上角切换按钮。 |
| [F_20261117_1945_rsi-lab-yaml-editor](F_20261117_1945_rsi-lab-yaml-editor.md) | F | 新建实验的高级 YAML 编辑器 | guoyork | [D-20261117-1936-rsi-lab-yaml-editor](../designs/archive/D-20261117-1936-rsi-lab-yaml-editor/design.md) |
| [F_20261117_2030_rsi-lab-editable-scope](F_20261117_2030_rsi-lab-editable-scope.md) | F | RSI Lab 选择优化对象和 AHE 编辑范围 | guoyork | [D-20261117-2021-rsi-lab-editable-scope](../designs/archive/D-20261117-2021-rsi-lab-editable-scope/design.md) |
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1059_rsi-lab-artifact-recipes](F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](../designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [F_20261118_1509_rsi-lab-harness-base](F_20261118_1509_rsi-lab-harness-base.md) | F | RSI Lab Harness 底座选择已接入 | guoyork | [D-20261118-1509-rsi-lab-harness-base](../designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) |
| [F_20261118_1718_open-source-layout](F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261118_1723_rsi-lab-experiment-assistant](F_20261118_1723_rsi-lab-experiment-assistant.md) | F | RSI Lab 接入可拖动蜜蜂实验助手 | guoyork | [D-20261118-1707-rsi-lab-experiment-assistant](../designs/archive/D-20261118-1707-rsi-lab-experiment-assistant/design.md) |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1618_first-open-source-release-layout](F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_1733_adapter-roles-and-release-root](F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_1959_release-closure](F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |
| [F_20261119_2019_rsi-lab-cannbench-product](F_20261119_2019_rsi-lab-cannbench-product.md) | F | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | [D-20261119-1954-rsi-lab-cannbench-product](../designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) |
| [F_20261120_1138_research-recipe-layout](F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261123_1707_rsi-lab-external-run-control](F_20261123_1707_rsi-lab-external-run-control.md) | F | RSI Lab 统一脚本启动与容器接管 | guoyork | [D-20261123-1644-rsi-lab-external-run-control](../designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) |
| [F_20261123_1850_rsi-lab-native-sessions](F_20261123_1850_rsi-lab-native-sessions.md) | F | RSI Lab 原生桌面会话接入与核心测试收敛 | guoyork | [D-20261123-1840-rsi-lab-native-sessions](../designs/active/D-20261123-1840-rsi-lab-native-sessions/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261125_1621_official_examples_consolidation](F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1634_workswarm-resume](F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |
| [F_20261125_1939_corsi_run_views](F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](../designs/active/D-20261125-1923-corsi-run-views/design.md) |
| [F_20261126_1623_checkpoint-branch](F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |
| [F_20261126_1815_benchmark_dataset_layout](F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |

<a id="module-rsi-lab"></a>

## rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261123_2004_generic-artifact-operators](F_20261123_2004_generic-artifact-operators.md) | F | 通用产物算子、任务知识与多 Agent 目标 | guoyork | [D-20261123-1941-generic-artifact-operators](../designs/active/D-20261123-1941-generic-artifact-operators/design.md) |

<a id="module-src-corsi"></a>

## src/corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1744_unified-cli](F_20261105_1744_unified-cli.md) | F | 统一 CLI 与显式评估实施 | zhangzhongteng | [D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md) |
| [F_20261110_1610_cannbench-profiling-api](F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1718_open-source-layout](F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_2019_rsi-lab-cannbench-product](F_20261119_2019_rsi-lab-cannbench-product.md) | F | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | [D-20261119-1954-rsi-lab-cannbench-product](../designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) |

<a id="module-src-corsi-adapters"></a>

## src/corsi/adapters

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1611_recipe-assembly](F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261109_1150_cannbench-official-grading](F_20261109_1150_cannbench-official-grading.md) | F | CANNBench 远程官方评分适配与 Exp 实测 | guoyork | 无独立 D：用户明确指定对已有 CANNBench 接入做评分适配及单算子实测；沿用现有 Benchmark 和 SSH 配置边界，不改框架六步契约。 |
| [F_20261109_1222_cannforge-product-loop](F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261114_1737_broker-sandbox](F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261114_1737_usage-budgets](F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261117_1111_jiuwenswarm-benchmarks](F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](../designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](../designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1130_codex-python-harness](F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1153_jiuwenswarm-runtime-layout](F_20261119_1153_jiuwenswarm-runtime-layout.md) | F | JiuwenSwarm 运行文件归入后端包 | zhangzhongteng | 无独立 D：按任务对话中确认的后端布局和五步验收方案执行。 |
| [F_20261119_1639_neutral-runtime-names](F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](../designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1733_adapter-roles-and-release-root](F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_2112_retire-algotune-example](F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |
| [F_20261125_1329_official_dsh_harness](F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1356_official_pi_harness](F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-adapters-benchmarks"></a>

## src/corsi/adapters/benchmarks

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261117_1647_corsi-experiment-composition](F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](../designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1621_official_examples_consolidation](F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |

<a id="module-src-corsi-adapters-benchmarks-cannbench"></a>

## src/corsi/adapters/benchmarks/cannbench

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1150_cannbench-official-grading](F_20261109_1150_cannbench-official-grading.md) | F | CANNBench 远程官方评分适配与 Exp 实测 | guoyork | 无独立 D：用户明确指定对已有 CANNBench 接入做评分适配及单算子实测；沿用现有 Benchmark 和 SSH 配置边界，不改框架六步契约。 |
| [F_20261109_1222_cannforge-product-loop](F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261109_1456_cannbench-runtime-image](F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261110_1610_cannbench-profiling-api](F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261119_1136_operator-library-ownership](F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-src-corsi-adapters-benchmarks-fixed_dataset"></a>

## src/corsi/adapters/benchmarks/fixed_dataset

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |

<a id="module-src-corsi-adapters-benchmarks-paper"></a>

## src/corsi/adapters/benchmarks/paper

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261118_1059_rsi-lab-artifact-recipes](F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](../designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |

<a id="module-src-corsi-adapters-targets-harness"></a>

## src/corsi/adapters/targets/harness

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |

<a id="module-src-corsi-adapters-workers"></a>

## src/corsi/adapters/workers

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_1136_operator-library-ownership](F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261123_1655_werewolf-harness-arena](F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1040_official-codex-harness](F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](../designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [F_20261126_1638_miniagent-baseagent](F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](../designs/active/D-20261126-1638-miniagent-baseagent/design.md) |

<a id="module-src-corsi-adapters-workers-continuous_session"></a>

## src/corsi/adapters/workers/continuous_session

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261115_1702_continuous-session-mutator](F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |

<a id="module-src-corsi-agents"></a>

## src/corsi/agents

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261110_1655_corsi-multi-resource-evolution](F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](../designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261117_1111_jiuwenswarm-benchmarks](F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](../designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](../designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1130_codex-python-harness](F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1639_neutral-runtime-names](F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](../designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1946_managed-harness-environment](F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261119_1959_release-closure](F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1356_official_pi_harness](F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |

<a id="module-src-corsi-agents-claude"></a>

## src/corsi/agents/claude

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1424_official_claude_harness](F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-codex"></a>

## src/corsi/agents/codex

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1040_official-codex-harness](F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-codex-source"></a>

## src/corsi/agents/codex/source

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1223_codex-native-source-target](F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-dsh"></a>

## src/corsi/agents/dsh

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1329_official_dsh_harness](F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-jiuwenswarm"></a>

## src/corsi/agents/jiuwenswarm

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1111_jiuwenswarm-benchmarks](F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](../designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_1153_jiuwenswarm-runtime-layout](F_20261119_1153_jiuwenswarm-runtime-layout.md) | F | JiuwenSwarm 运行文件归入后端包 | zhangzhongteng | 无独立 D：按任务对话中确认的后端布局和五步验收方案执行。 |

<a id="module-src-corsi-agents-miniagent"></a>

## src/corsi/agents/miniagent

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1737_broker-sandbox](F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261126_1638_miniagent-baseagent](F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](../designs/active/D-20261126-1638-miniagent-baseagent/design.md) |

<a id="module-src-corsi-agents-pi"></a>

## src/corsi/agents/pi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1356_official_pi_harness](F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-checkpoint"></a>

## src/corsi/checkpoint

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261126_1623_checkpoint-branch](F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |

<a id="module-src-corsi-contracts"></a>

## src/corsi/contracts

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1957_operator-strategies](F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](../designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-src-corsi-kernel"></a>

## src/corsi/kernel

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1611_recipe-assembly](F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261105_1718_operator-registry](F_20261105_1718_operator-registry.md) | F | 算子注册与名称发现实施 | zhangzhongteng | [D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_1957_operator-strategies](F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](../designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_2010_runtime-logging](F_20261105_2010_runtime-logging.md) | F | 运行日志与执行事实补齐实施 | zhangzhongteng | [D-20261105-1938-runtime-logging](../designs/archive/D-20261105-1938-runtime-logging/design.md) |
| [F_20261105_2028_yaml-price-config](F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261105_2100_nested-model-pricing](F_20261105_2100_nested-model-pricing.md) | F | 嵌套模型价格配置与区间计费 | zhangzhongteng | 无独立 D：用户在本次对话确认嵌套 YAML、固定价及整次请求选档，随后明确移除方案档位、实际模型记录和兼容逻辑。 |
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261114_1737_broker-sandbox](F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261114_1737_stage-timeouts-retries](F_20261114_1737_stage-timeouts-retries.md) | F | 阶段超时与安全重试实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md) |
| [F_20261114_1737_usage-budgets](F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1648_open-source-review-followup](F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261120_1441_cannbench_diagnosis_plan](F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261125_1634_workswarm-resume](F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |

<a id="module-src-corsi-migration"></a>

## src/corsi/migration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261119_1648_open-source-review-followup](F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |

<a id="module-src-corsi-orchestration"></a>

## src/corsi/orchestration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1642_paper-artifact-refinement](F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](../designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261119_1136_operator-library-ownership](F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-src-corsi-reports"></a>

## src/corsi/reports

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261110_1655_corsi-multi-resource-evolution](F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](../designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261125_1552_searchqa_initial_evaluation](F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |

<a id="module-src-corsi-run"></a>

## src/corsi/run

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261110_1655_corsi-multi-resource-evolution](F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](../designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261111_1739_rrsi-platform](F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261114_1509_doctor-preflight-and-skills](F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](../designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261116_1431_evolution-orchestrator](F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](../designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261116_2144_orchestrator-test-efficiency](F_20261116_2144_orchestrator-test-efficiency.md) | F | 演进编排测试分层与耗时优化 | zhangzhongteng | 无独立 D：用户确认五阶段测试优化计划并直接授权执行；沿用已实现的编排与 Runtime 契约，不建立独立设计。 |
| [F_20261117_1111_jiuwenswarm-benchmarks](F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1647_corsi-experiment-composition](F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](../designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261117_1739_rsi-lab-package](F_20261117_1739_rsi-lab-package.md) | F | CO-RSI 仓库内的 RSI Lab 插件 | guoyork | [D-20261116-1028-evolution-orchestrator](../designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1336_jiuwenswarm-prompt-skill](F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](../designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1028_release-run-layout](F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1130_codex-python-harness](F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1639_neutral-runtime-names](F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](../designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1946_managed-harness-environment](F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261120_1138_research-recipe-layout](F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261120_1608_method_operator_contracts](F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1040_official-codex-harness](F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1223_codex-native-source-target](F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1329_official_dsh_harness](F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](../designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1552_searchqa_initial_evaluation](F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1621_official_examples_consolidation](F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1634_workswarm-resume](F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |
| [F_20261125_1745_jiuwenswarm-harness-unification](F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [F_20261125_1939_corsi_run_views](F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](../designs/active/D-20261125-1923-corsi-run-views/design.md) |
| [F_20261126_1638_miniagent-baseagent](F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](../designs/active/D-20261126-1638-miniagent-baseagent/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |

<a id="module-src-corsi-substrate"></a>

## src/corsi/substrate

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1611_recipe-assembly](F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261105_1957_operator-strategies](F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](../designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_2010_runtime-logging](F_20261105_2010_runtime-logging.md) | F | 运行日志与执行事实补齐实施 | zhangzhongteng | [D-20261105-1938-runtime-logging](../designs/archive/D-20261105-1938-runtime-logging/design.md) |
| [F_20261105_2028_yaml-price-config](F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261105_2100_nested-model-pricing](F_20261105_2100_nested-model-pricing.md) | F | 嵌套模型价格配置与区间计费 | zhangzhongteng | 无独立 D：用户在本次对话确认嵌套 YAML、固定价及整次请求选档，随后明确移除方案档位、实际模型记录和兼容逻辑。 |
| [F_20261110_1500_cannbench-950dt-knowledge](F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261114_1737_stage-timeouts-retries](F_20261114_1737_stage-timeouts-retries.md) | F | 阶段超时与安全重试实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md) |
| [F_20261114_1737_usage-budgets](F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261117_1149_durable-concurrency-events](F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261119_0936_harness-agent-target](F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1733_adapter-roles-and-release-root](F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-src-corsi-substrate-evaluation"></a>

## src/corsi/substrate/evaluation

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |

<a id="module-src-corsi-substrate-process"></a>

## src/corsi/substrate/process

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_1946_managed-harness-environment](F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |

<a id="module-src-corsi-substrate-sandbox"></a>

## src/corsi/substrate/sandbox

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1737_broker-sandbox](F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261119_2049_responses-sdk-transport](F_20261119_2049_responses-sdk-transport.md) | F | Responses 网关的 SDK 传输与取消 | zhangzhongteng | 无独立 D：按会话中用户确认的 Responses 网关 SDK 迁移、取消及验收计划实施。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](../designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1223_codex-native-source-target](F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1329_official_dsh_harness](F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1356_official_pi_harness](F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](../designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |

<a id="module-src-corsi-substrate-telemetry"></a>

## src/corsi/substrate/telemetry

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_1648_open-source-review-followup](F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |

<a id="module-src-corsi-views"></a>

## src/corsi/views

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1939_corsi_run_views](F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](../designs/active/D-20261125-1923-corsi-run-views/design.md) |

<a id="module-tests"></a>

## tests

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1710_test-layout](F_20261105_1710_test-layout.md) | F | 测试按职责组织与辅助模块解耦 | zhangzhongteng | 无独立 D：按用户确认的测试目录方案进行行为保持整理，无独立技术设计。 |
| [F_20261116_2144_orchestrator-test-efficiency](F_20261116_2144_orchestrator-test-efficiency.md) | F | 演进编排测试分层与耗时优化 | zhangzhongteng | 无独立 D：用户确认五阶段测试优化计划并直接授权执行；沿用已实现的编排与 Runtime 契约，不建立独立设计。 |
| [F_20261117_2201_terminology-migration](F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261119_2112_retire-algotune-example](F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |

<a id="module-tests-experiments-harness_method_comparison"></a>

## tests/experiments/harness_method_comparison

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |

<a id="module-tests-integration"></a>

## tests/integration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1744_unified-cli](F_20261105_1744_unified-cli.md) | F | 统一 CLI 与显式评估实施 | zhangzhongteng | [D-20261105-1721-unified-cli](../designs/archive/D-20261105-1721-unified-cli/design.md) |

<a id="module-tests-run"></a>

## tests/run

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |
