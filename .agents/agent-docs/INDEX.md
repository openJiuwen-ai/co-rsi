---
title: D/F/B/S 文档总索引
author: sync_documents.py
generated: true
---

# D/F/B/S 文档总索引

由 sync_documents.py 从文档 frontmatter 自动生成；请修改源文档后重新生成，不手工维护。

按模块分组；跨模块文档在各相关分组展示。

## 模块导航

| 模块 |
|---|
| [.agents/skills](#module-agents-skills) |
| [.agents/skills/corsi-adapter](#module-agents-skills-corsi-adapter) |
| [.agents/skills/corsi-experiment](#module-agents-skills-corsi-experiment) |
| [.agents/skills/jw-design](#module-agents-skills-jw-design) |
| [RSI/code/agent-core](#module-RSI-code-agent-core) |
| [RSI/code/jiuwenswarm](#module-RSI-code-jiuwenswarm) |
| [RSI/comparison_experiments](#module-RSI-comparison_experiments) |
| [config](#module-config) |
| [containers/agents](#module-containers-agents) |
| [containers/cannbench](#module-containers-cannbench) |
| [corsi](#module-corsi) |
| [corsi/orchestration](#module-corsi-orchestration) |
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
| [library/operators/_shared](#module-library-operators-_shared) |
| [library/operators/diagnose](#module-library-operators-diagnose) |
| [library/operators/filter](#module-library-operators-filter) |
| [library/operators/optimize](#module-library-operators-optimize) |
| [library/orchestrators](#module-library-orchestrators) |
| [library/recipes](#module-library-recipes) |
| [local_runs/20261123-harness-formal](#module-local_runs-20261123-harness-formal) |
| [local_runs/20261123-jiuwen-method-matrix](#module-local_runs-20261123-jiuwen-method-matrix) |
| [local_runs/20261123-jiuwen-remaining-smoke-first](#module-local_runs-20261123-jiuwen-remaining-smoke-first) |
| [local_runs/20261123-jiuwen-remaining-smoke-r2](#module-local_runs-20261123-jiuwen-remaining-smoke-r2) |
| [local_runs/20261124-jiuwen-import-cache](#module-local_runs-20261124-jiuwen-import-cache) |
| [local_runs/cann-transpose-baseline-20261126](#module-local_runs-cann-transpose-baseline-20261126) |
| [plugins/rsi-lab](#module-plugins-rsi-lab) |
| [rsi-lab](#module-rsi-lab) |
| [src/corsi](#module-src-corsi) |
| [src/corsi/adapters](#module-src-corsi-adapters) |
| [src/corsi/adapters/benchmarks](#module-src-corsi-adapters-benchmarks) |
| [src/corsi/adapters/benchmarks/aime](#module-src-corsi-adapters-benchmarks-aime) |
| [src/corsi/adapters/benchmarks/cannbench](#module-src-corsi-adapters-benchmarks-cannbench) |
| [src/corsi/adapters/benchmarks/fixed_dataset](#module-src-corsi-adapters-benchmarks-fixed_dataset) |
| [src/corsi/adapters/benchmarks/hotpotqa](#module-src-corsi-adapters-benchmarks-hotpotqa) |
| [src/corsi/adapters/benchmarks/musique](#module-src-corsi-adapters-benchmarks-musique) |
| [src/corsi/adapters/benchmarks/nq](#module-src-corsi-adapters-benchmarks-nq) |
| [src/corsi/adapters/benchmarks/paper](#module-src-corsi-adapters-benchmarks-paper) |
| [src/corsi/adapters/benchmarks/searchqa](#module-src-corsi-adapters-benchmarks-searchqa) |
| [src/corsi/adapters/benchmarks/triviaqa](#module-src-corsi-adapters-benchmarks-triviaqa) |
| [src/corsi/adapters/targets](#module-src-corsi-adapters-targets) |
| [src/corsi/adapters/targets/harness](#module-src-corsi-adapters-targets-harness) |
| [src/corsi/adapters/workers](#module-src-corsi-adapters-workers) |
| [src/corsi/adapters/workers/agentic](#module-src-corsi-adapters-workers-agentic) |
| [src/corsi/adapters/workers/continuous_session](#module-src-corsi-adapters-workers-continuous_session) |
| [src/corsi/adapters/workers/miniagent](#module-src-corsi-adapters-workers-miniagent) |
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
| [tests](#module-tests) |
| [tests/experiments/harness_method_comparison](#module-tests-experiments-harness_method_comparison) |
| [tests/integration](#module-tests-integration) |
| [tests/integration/experiments](#module-tests-integration-experiments) |
| [tests/integration/sandbox](#module-tests-integration-sandbox) |
| [tests/run](#module-tests-run) |

<a id="module-agents-skills"></a>

## .agents/skills

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) | D | CO-RSI 使用 Skill 与最小适配模板设计方案 | zhangzhongteng | — |

<a id="module-agents-skills-corsi-adapter"></a>

## .agents/skills/corsi-adapter

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |

<a id="module-agents-skills-corsi-experiment"></a>

## .agents/skills/corsi-experiment

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |

<a id="module-agents-skills-jw-design"></a>

## .agents/skills/jw-design

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261118_0913_stable-document-indexes](features/F_20261118_0913_stable-document-indexes.md) | F | 稳定文档索引生成 | zhangzhongteng | 无独立 D：按会话确认的索引同步方案实施，无独立设计文档。 |

<a id="module-RSI-code-agent-core"></a>

## RSI/code/agent-core

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |

<a id="module-RSI-code-jiuwenswarm"></a>

## RSI/code/jiuwenswarm

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |

<a id="module-RSI-comparison_experiments"></a>

## RSI/comparison_experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1928_server-handoff](features/F_20261109_1928_server-handoff.md) | F | RSI 对比实验迁移交接与历史证据归档 | gxh_1995 | 无独立 D：用户要求迁移现有工作、清理并提交远程；不改变演进机制，没有独立设计。 |

<a id="module-config"></a>

## config

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) | D | Recipe 解析与公共装配方案 | zhangzhongteng | — |
| [F_20261105_2028_yaml-price-config](features/F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |

<a id="module-containers-agents"></a>

## containers/agents

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261124_1533_jiuwen-image-import-cache](bugfix/corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-containers-cannbench"></a>

## containers/cannbench

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261109_1456_cannbench-runtime-image](features/F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](features/F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |

<a id="module-corsi"></a>

## corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261123-1941-generic-artifact-operators](designs/active/D-20261123-1941-generic-artifact-operators/design.md) | D | 产物优化通用算子与领域能力分层 | guoyork | — |
| [F_20261123_2004_generic-artifact-operators](features/F_20261123_2004_generic-artifact-operators.md) | F | 通用产物算子、任务知识与多 Agent 目标 | guoyork | [D-20261123-1941-generic-artifact-operators](designs/active/D-20261123-1941-generic-artifact-operators/design.md) |
| [B_20261123_1733_coding-standards-runtime-semantics](bugfix/corsi/B_20261123_1733_coding-standards-runtime-semantics.md) | B | 运行配对、回调、异常链与事件上下文 | zhangzhongteng | 无独立 D：按现有配对、调用和错误契约裁决诊断，修复异常输入与上下文隔离。 |
| [B_20261124_1453_windows-harness-catalog](bugfix/corsi/B_20261124_1453_windows-harness-catalog.md) | B | Windows Harness 场景及方法目录被 POSIX 提前导入阻断 | guoyork | 无独立 D：配置查询导入边界修复，不改变执行协议或方法契约。 |
| [B_20261124_1600_diagnosis-report-initialization](bugfix/corsi/B_20261124_1600_diagnosis-report-initialization.md) | B | 通用 Agent 诊断预建报告以兼容现有文件编辑 Worker | guoyork | 无独立 D：修复既有诊断交付文件初始化遗漏，不改变算子链路或 Worker 权限。 |

<a id="module-corsi-orchestration"></a>

## corsi/orchestration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1920_worker-diagnosis-references](bugfix/corsi/B_20261123_1920_worker-diagnosis-references.md) | B | Worker诊断字段遗漏与日志路径误引用的请求约束修复 | longyongliu | 无独立 D：现有结构化诊断契约的C侧明确缺陷修复，不改变接口、算法、持久化或评分，无独立设计。 |

<a id="module-docs"></a>

## docs

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261119_1648_open-source-review-followup](features/F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261119_1733_adapter-roles-and-release-root](features/F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_1959_release-closure](features/F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |

<a id="module-examples"></a>

## examples

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1718_open-source-layout](features/F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](features/F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_2112_retire-algotune-example](features/F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |
| [F_20261120_1138_research-recipe-layout](features/F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261125_1621_official_examples_consolidation](features/F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-examples-cannbench_operator"></a>

## examples/cannbench_operator

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261109_1222_cannforge-product-loop](features/F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261126_1135_transpose-baseline](features/F_20261126_1135_transpose-baseline.md) | F | Micro集合Transpose全新baseline与服务器官方验证 | guoyork | 无独立 D：按用户要求开发独立实验baseline，复用已有CANNBench评分适配器和官方工程骨架，无平台接口变更。 |
| [S_17_cannbench-product-tuning](specs/corsi/S_17_cannbench-product-tuning.md) | S | 固定 CANNBench 算子产物调优 | guoyork | — |

<a id="module-examples-paper_refinement"></a>

## examples/paper_refinement

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) | D | 论文文档优化场景落地方案 | sun_yuqi | — |
| [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) | D | RSI Lab 通用产物优化接入 | guoyork | — |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [S_23_paper-refinement](specs/corsi/S_23_paper-refinement.md) | S | 论文优化与裁决规约 | zhangzhongteng | — |

<a id="module-examples-searchqa_harness"></a>

## examples/searchqa_harness

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1552_searchqa_initial_evaluation](features/F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-examples-werewolf_arena"></a>

## examples/werewolf_arena

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) | D | 狼人杀前端与 Agent Harness 联合优化 | guoyork | — |
| [F_20261123_1655_werewolf-harness-arena](features/F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](features/F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](features/F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [B_20261123_1936_werewolf-reasoning-output-budget](bugfix/corsi/B_20261123_1936_werewolf-reasoning-output-budget.md) | B | 狼人杀推理模型输出额度截断与冻结运行入口修复 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [B_20261125_1124_werewolf-native-startup-readiness](bugfix/corsi/B_20261125_1124_werewolf-native-startup-readiness.md) | B | 六人原生启动预检：稳定会话超时与Codex环境 | guoyork | 无独立 D：用户授权启动一轮后的必要预检缺陷修复，无独立设计；保持六人规则、会话隔离、共享4路和30分钟优化限时。 |
| [S_23_werewolf-arena](specs/corsi/S_23_werewolf-arena.md) | S | 六席三框架狼人杀 Harness 场景规约 | guoyork | — |

<a id="module-experiments"></a>

## experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261110-0937-corsi-compose-entry](designs/archive/D-20261110-0937-corsi-compose-entry/design.md) | D | Compose 实验入口 | longyongliu | — |
| [D-20261117-1528-corsi-experiment-composition](designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) | D | 实验方法与数据配置分离 | longyongliu | — |
| [architecture](designs/architecture.md) | D | CO-RSI 总架构 | zhangzhongteng | — |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1647_corsi-experiment-composition](features/F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](features/F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1718_open-source-layout](features/F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](features/F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261120_1138_research-recipe-layout](features/F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [B_20261118_1002_remote-experiment-integration](bugfix/corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |

<a id="module-experiments-harness-method-comparison"></a>

## experiments/harness-method-comparison

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261109-1945-corsi-flashrsi-baselines](designs/archive/D-20261109-1945-corsi-flashrsi-baselines/design.md) | D | FlashRSI 对照基线 | longyongliu | — |
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | D | FlashRSI 主表 MiniAgent 的 C 侧适配 | longyongliu | — |
| [F_20261124_1643_jiuwenswarm-research-recipes](features/F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |
| [B_20261125_0942_develop-integration](bugfix/corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |

<a id="module-experiments-transfer"></a>

## experiments/transfer

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | D | FlashRSI 主表 MiniAgent 的 C 侧适配 | longyongliu | — |
| [F_20261124_1643_jiuwenswarm-research-recipes](features/F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |
| [B_20261125_0942_develop-integration](bugfix/corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |

<a id="module-library"></a>

## library

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [architecture](designs/architecture.md) | D | CO-RSI 总架构 | zhangzhongteng | — |
| [F_20261105_1718_operator-registry](features/F_20261105_1718_operator-registry.md) | F | 算子注册与名称发现实施 | zhangzhongteng | [D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_1957_operator-strategies](features/F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261115_1702_continuous-session-mutator](features/F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261119_1618_first-open-source-release-layout](features/F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [B_20261112_1526_rrsi-rejection-and-positive-cost](bugfix/corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261112_1554_rrsi-structured-diagnosis](bugfix/corsi/B_20261112_1554_rrsi-structured-diagnosis.md) | B | RRSI 结构化诊断兼容与高阶组合修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261124_1600_diagnosis-report-initialization](bugfix/corsi/B_20261124_1600_diagnosis-report-initialization.md) | B | 通用 Agent 诊断预建报告以兼容现有文件编辑 Worker | guoyork | 无独立 D：修复既有诊断交付文件初始化遗漏，不改变算子链路或 Worker 权限。 |
| [S_01_operator-contracts](specs/corsi/S_01_operator-contracts.md) | S | 算子扩展、注册与阶段能力规约 | zhangzhongteng | — |
| [S_08_basic-operators](specs/corsi/S_08_basic-operators.md) | S | 六步算子策略规约 | zhangzhongteng | — |
| [S_19_agentic-mutator](specs/corsi/S_19_agentic-mutator.md) | S | 通用 Agentic Mutator 与专用算子分类 | guoyork | — |

<a id="module-library-operators"></a>

## library/operators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-basic-operators](designs/archive/D-20261105-1420-operators/design.md) | D | 六步算子与策略组合方案 | zhangzhongteng | — |
| [D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) | D | 算子注册与名称发现方案 | zhangzhongteng | — |
| [D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | D | Benchmark 多资源演进接入方案 | longyongliu | — |
| [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | D | YAML 配置原生演进算法 | longyongliu | — |
| [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) | D | 论文文档优化场景落地方案 | sun_yuqi | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261109_1456_cannbench-runtime-image](features/F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](features/F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261110_1610_cannbench-profiling-api](features/F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261110_1655_corsi-multi-resource-evolution](features/F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261118_1059_rsi-lab-artifact-recipes](features/F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [F_20261119_1136_operator-library-ownership](features/F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261118_0938_paper-terminology-integration](bugfix/corsi/B_20261118_0938_paper-terminology-integration.md) | B | 论文优化场景适配框架术语迁移 | zhangzhongteng | 无独立 D：rebase 后对既有术语兼容契约的集成修复，无新增设计。 |
| [B_20261119_1004_component-diagnosis-envelope](bugfix/corsi/B_20261119_1004_component-diagnosis-envelope.md) | B | 原生组件诊断混用路径引用及JSON代码块导致尝试失败 | longyongliu | 无独立 D：已批准诊断失败排查的局部C侧修复，复用原诊断schema和严格校验，不扩大权限或新增执行及演进内核。 |
| [B_20261120_0922_jiuwen-run-storage](bugfix/corsi/B_20261120_0922_jiuwen-run-storage.md) | B | Jiuwen联合组执行设施失败与Linux卷独立迁移验收 | longyongliu | 无独立 D：已授权适配验收的局部部署配置调整，复用现有Runner和Broker；不新增公开能力或修改A/B内核。 |
| [B_20261120_1447_develop-merge-layout](bugfix/corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [S_17_cannbench-product-tuning](specs/corsi/S_17_cannbench-product-tuning.md) | S | 固定 CANNBench 算子产物调优 | guoyork | — |
| [S_21_orchestration](specs/corsi/S_21_orchestration.md) | S | 演进编排接口规约 | zhangzhongteng | — |
| [S_23_paper-refinement](specs/corsi/S_23_paper-refinement.md) | S | 论文优化与裁决规约 | zhangzhongteng | — |

<a id="module-library-operators-_shared"></a>

## library/operators/_shared

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_0942_develop-integration](bugfix/corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |
| [B_20261125_1709_method-evidence-budget](bugfix/operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |

<a id="module-library-operators-diagnose"></a>

## library/operators/diagnose

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1954_opro-train-evidence](bugfix/corsi/B_20261123_1954_opro-train-evidence.md) | B | OPRO原生Worker因未投影Train轨迹触发额外上下文压缩调用 | longyongliu | 无独立 D：对现有max_evidence_chars配置和C侧Train投递边界的明确修复，不改变算法参数或公共契约。 |
| [B_20261125_0942_develop-integration](bugfix/corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |
| [B_20261125_1436_ahe-evidence-truncation](bugfix/operators/B_20261125_1436_ahe-evidence-truncation.md) | B | AHE 诊断摘要截断丢失失败轨迹与总诊断 | longyongliu | 无独立 D：修复现有 AHE 证据交付缺陷，不改变公开配置或演进算法契约。 |
| [B_20261125_1709_method-evidence-budget](bugfix/operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |

<a id="module-library-operators-filter"></a>

## library/operators/filter

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |

<a id="module-library-operators-optimize"></a>

## library/operators/optimize

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) | D | 狼人杀前端与 Agent Harness 联合优化 | guoyork | — |
| [F_20261115_1702_continuous-session-mutator](features/F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |
| [F_20261123_1655_werewolf-harness-arena](features/F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1513_official_harness_role_isolation](features/F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1530_rrsi-experience-projection](bugfix/corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |
| [B_20261125_1709_method-evidence-budget](bugfix/operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |
| [B_20261126_1002_compaction-empty-delivery](bugfix/corsi/B_20261126_1002_compaction-empty-delivery.md) | B | 过大启动提示词触发压缩后空交付被记为无改动 | guoyork | 无独立 D：修复既有通用Agent证据交接和正式CANN完整回执检查的遗漏，无独立设计。 |
| [B_20261126_1054_native-agent-token-coverage](bugfix/rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |

<a id="module-library-orchestrators"></a>

## library/orchestrators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | D | YAML 配置原生演进算法 | longyongliu | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | D | FlashRSI 主表 MiniAgent 的 C 侧适配 | longyongliu | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261117_1149_durable-concurrency-events](features/F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](features/F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261126_1623_checkpoint-branch](features/F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |
| [B_20261112_1526_rrsi-rejection-and-positive-cost](bugfix/corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261117_1934_gepa-final-audit-budget](bugfix/corsi/B_20261117_1934_gepa-final-audit-budget.md) | B | GEPA 搜索题次预算误阻断最终 Sealed 审计 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |
| [S_21_orchestration](specs/corsi/S_21_orchestration.md) | S | 演进编排接口规约 | zhangzhongteng | — |

<a id="module-library-recipes"></a>

## library/recipes

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) | D | Recipe 解析与公共装配方案 | zhangzhongteng | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |

<a id="module-local_runs-20261123-harness-formal"></a>

## local_runs/20261123-harness-formal

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](bugfix/corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-method-matrix"></a>

## local_runs/20261123-jiuwen-method-matrix

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](bugfix/corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-remaining-smoke-first"></a>

## local_runs/20261123-jiuwen-remaining-smoke-first

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](bugfix/corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-remaining-smoke-r2"></a>

## local_runs/20261123-jiuwen-remaining-smoke-r2

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](bugfix/corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |
| [B_20261124_1533_jiuwen-image-import-cache](bugfix/corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-local_runs-20261124-jiuwen-import-cache"></a>

## local_runs/20261124-jiuwen-import-cache

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261124_1533_jiuwen-image-import-cache](bugfix/corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-local_runs-cann-transpose-baseline-20261126"></a>

## local_runs/cann-transpose-baseline-20261126

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261126_1135_transpose-baseline](features/F_20261126_1135_transpose-baseline.md) | F | Micro集合Transpose全新baseline与服务器官方验证 | guoyork | 无独立 D：按用户要求开发独立实验baseline，复用已有CANNBench评分适配器和官方工程骨架，无平台接口变更。 |

<a id="module-plugins-rsi-lab"></a>

## plugins/rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261117-1936-rsi-lab-yaml-editor](designs/archive/D-20261117-1936-rsi-lab-yaml-editor/design.md) | D | RSI Lab 高级 YAML 编辑 | guoyork | — |
| [D-20261117-2021-rsi-lab-editable-scope](designs/archive/D-20261117-2021-rsi-lab-editable-scope/design.md) | D | RSI Lab 优化对象与可编辑范围 | guoyork | — |
| [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) | D | RSI Lab 通用产物优化接入 | guoyork | — |
| [D-20261118-1509-rsi-lab-harness-base](designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) | D | RSI Lab Harness 底座选择 | guoyork | — |
| [D-20261118-1707-rsi-lab-experiment-assistant](designs/archive/D-20261118-1707-rsi-lab-experiment-assistant/design.md) | D | RSI Lab 自然语言实验助手 | guoyork | — |
| [D-20261119-1954-rsi-lab-cannbench-product](designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) | D | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261123-1634-rsi-lab-module](designs/proposals/D-20261123-1634-rsi-lab-module/design.md) | D | RSI Lab 模块设计 | zhangzhongteng | — |
| [D-20261123-1644-rsi-lab-external-run-control](designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) | D | RSI Lab 外部实验启动与容器接管 | guoyork | — |
| [D-20261123-1840-rsi-lab-native-sessions](designs/active/D-20261123-1840-rsi-lab-native-sessions/design.md) | D | RSI Lab SDK 原生可见会话与配方边界 | guoyork | — |
| [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) | D | CO-RSI 运行视图与终端进度 | zhangzhongteng | — |
| [architecture](designs/architecture.md) | D | CO-RSI 总架构 | zhangzhongteng | — |
| [F_20261117_1739_rsi-lab-package](features/F_20261117_1739_rsi-lab-package.md) | F | CO-RSI 仓库内的 RSI Lab 插件 | guoyork | [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1930_rsi-lab-theme](features/F_20261117_1930_rsi-lab-theme.md) | F | RSI Lab 亮色主题 | guoyork | 无独立 D：用户指定新增亮色主题与右上角切换按钮。 |
| [F_20261117_1945_rsi-lab-yaml-editor](features/F_20261117_1945_rsi-lab-yaml-editor.md) | F | 新建实验的高级 YAML 编辑器 | guoyork | [D-20261117-1936-rsi-lab-yaml-editor](designs/archive/D-20261117-1936-rsi-lab-yaml-editor/design.md) |
| [F_20261117_2030_rsi-lab-editable-scope](features/F_20261117_2030_rsi-lab-editable-scope.md) | F | RSI Lab 选择优化对象和 AHE 编辑范围 | guoyork | [D-20261117-2021-rsi-lab-editable-scope](designs/archive/D-20261117-2021-rsi-lab-editable-scope/design.md) |
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1059_rsi-lab-artifact-recipes](features/F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [F_20261118_1509_rsi-lab-harness-base](features/F_20261118_1509_rsi-lab-harness-base.md) | F | RSI Lab Harness 底座选择已接入 | guoyork | [D-20261118-1509-rsi-lab-harness-base](designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) |
| [F_20261118_1718_open-source-layout](features/F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261118_1723_rsi-lab-experiment-assistant](features/F_20261118_1723_rsi-lab-experiment-assistant.md) | F | RSI Lab 接入可拖动蜜蜂实验助手 | guoyork | [D-20261118-1707-rsi-lab-experiment-assistant](designs/archive/D-20261118-1707-rsi-lab-experiment-assistant/design.md) |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](features/F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1618_first-open-source-release-layout](features/F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_1733_adapter-roles-and-release-root](features/F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_1959_release-closure](features/F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |
| [F_20261119_2019_rsi-lab-cannbench-product](features/F_20261119_2019_rsi-lab-cannbench-product.md) | F | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | [D-20261119-1954-rsi-lab-cannbench-product](designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) |
| [F_20261120_1138_research-recipe-layout](features/F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261123_1707_rsi-lab-external-run-control](features/F_20261123_1707_rsi-lab-external-run-control.md) | F | RSI Lab 统一脚本启动与容器接管 | guoyork | [D-20261123-1644-rsi-lab-external-run-control](designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) |
| [F_20261123_1850_rsi-lab-native-sessions](features/F_20261123_1850_rsi-lab-native-sessions.md) | F | RSI Lab 原生桌面会话接入与核心测试收敛 | guoyork | [D-20261123-1840-rsi-lab-native-sessions](designs/active/D-20261123-1840-rsi-lab-native-sessions/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261125_1621_official_examples_consolidation](features/F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1634_workswarm-resume](features/F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |
| [F_20261125_1939_corsi_run_views](features/F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) |
| [F_20261126_1623_checkpoint-branch](features/F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |
| [F_20261126_1815_benchmark_dataset_layout](features/F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |
| [B_20261118_1241_rsi-lab-gateway-artifact-catalog](bugfix/corsi/B_20261118_1241_rsi-lab-gateway-artifact-catalog.md) | B | 修复 WorkSwarm 产物场景选择与概览 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [B_20261118_1548_rsi-lab-jiuwenswarm-method-catalog](bugfix/rsi-lab/B_20261118_1548_rsi-lab-jiuwenswarm-method-catalog.md) | B | 恢复 JiuwenSwarm 可用的提示词方法 | guoyork | [D-20261118-1509-rsi-lab-harness-base](designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) |
| [B_20261118_1732_rsi-lab-dataset-validation-handoff](bugfix/rsi-lab/B_20261118_1732_rsi-lab-dataset-validation-handoff.md) | B | RSI Lab 数据集接入减少环境探测与重复验证 | guoyork | 无独立 D：校正既有数据集接入任务和宿主 Docker 验证的分工，兼容运行入口。 |
| [B_20261123_1707_rsi-lab-external-run-control](bugfix/rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md) | B | 外部容器漏发现与执行状态身份不一致 | guoyork | [D-20261123-1644-rsi-lab-external-run-control](designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) |
| [B_20261123_1746_rsi-lab-host-integration](bugfix/rsi-lab/B_20261123_1746_rsi-lab-host-integration.md) | B | RSI Lab 安装配置与模块生命周期边界修复 | guoyork | 无独立 D：恢复已有 Jiuwen 应用插件安装与生命周期语义，不新增公开能力。原生任务服务替换另待设计确认。 |
| [B_20261124_0955_rsi-lab-input-boundaries](bugfix/rsi-lab/B_20261124_0955_rsi-lab-input-boundaries.md) | B | RSI Lab 归档、CLI 与原生会话边界修复 | zhangzhongteng | 无独立 D：按已确认的编码规范整改方案修复现有接口边界。 |
| [B_20261126_1033_lazy-run-detail](bugfix/rsi-lab/B_20261126_1033_lazy-run-detail.md) | B | 实验详情全量同步与反复解析大输入造成阻塞 | guoyork | 无独立 D：用户明确授权按轻量摘要、按需读取及缓存方案优化既有实验详情。 |
| [B_20261126_1054_native-agent-token-coverage](bugfix/rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |
| [B_20261126_1210_duplicate-scope-inputs](bugfix/corsi/B_20261126_1210_duplicate-scope-inputs.md) | B | 重复Scope输入展开导致运行文件和内存放大 | guoyork | 无独立 D：修复受管输入的重复编码与生命周期保留，不改变Operator可见Scope或重写旧运行。 |
| [S_01_artifact-recipes](specs/rsi-lab/S_01_artifact-recipes.md) | S | RSI Lab 产物 Recipe 接入契约 | guoyork | — |
| [S_02_harness-base](specs/rsi-lab/S_02_harness-base.md) | S | RSI Lab Harness 底座选择契约 | guoyork | — |
| [S_03_experiment-assistant](specs/rsi-lab/S_03_experiment-assistant.md) | S | RSI Lab 自然语言实验助手契约 | guoyork | — |
| [S_04_run-control](specs/rsi-lab/S_04_run-control.md) | S | RSI Lab 作业运行与控制规约 | zhangzhongteng | — |
| [S_23_paper-refinement](specs/corsi/S_23_paper-refinement.md) | S | 论文优化与裁决规约 | zhangzhongteng | — |

<a id="module-rsi-lab"></a>

## rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261123-1941-generic-artifact-operators](designs/active/D-20261123-1941-generic-artifact-operators/design.md) | D | 产物优化通用算子与领域能力分层 | guoyork | — |
| [F_20261123_2004_generic-artifact-operators](features/F_20261123_2004_generic-artifact-operators.md) | F | 通用产物算子、任务知识与多 Agent 目标 | guoyork | [D-20261123-1941-generic-artifact-operators](designs/active/D-20261123-1941-generic-artifact-operators/design.md) |
| [B_20261123_1542_coding-standards-rsi-lab-entrypoints](bugfix/rsi-lab/B_20261123_1542_coding-standards-rsi-lab-entrypoints.md) | B | RSI Lab 模板导入、数据接入与响应解析修复 | zhangzhongteng | 无独立 D：恢复已有 RSI Lab 入口的行为，验收与范围见本轮编码规范整改要求。 |
| [B_20261123_1733_coding-standards-runtime-semantics](bugfix/corsi/B_20261123_1733_coding-standards-runtime-semantics.md) | B | 运行配对、回调、异常链与事件上下文 | zhangzhongteng | 无独立 D：按现有配对、调用和错误契约裁决诊断，修复异常输入与上下文隔离。 |
| [B_20261124_1453_windows-harness-catalog](bugfix/corsi/B_20261124_1453_windows-harness-catalog.md) | B | Windows Harness 场景及方法目录被 POSIX 提前导入阻断 | guoyork | 无独立 D：配置查询导入边界修复，不改变执行协议或方法契约。 |
| [S_01_artifact-recipes](specs/rsi-lab/S_01_artifact-recipes.md) | S | RSI Lab 产物 Recipe 接入契约 | guoyork | — |

<a id="module-src-corsi"></a>

## src/corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [architecture](designs/architecture.md) | D | CO-RSI 总架构 | zhangzhongteng | — |
| [F_20261105_1744_unified-cli](features/F_20261105_1744_unified-cli.md) | F | 统一 CLI 与显式评估实施 | zhangzhongteng | [D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md) |
| [F_20261110_1610_cannbench-profiling-api](features/F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1718_open-source-layout](features/F_20261118_1718_open-source-layout.md) | F | CO-RSI 开源目录与发行资源整理 | zhangzhongteng | 无独立 D：用户在聊天中确认目录职责、迁移顺序与验收条件。 |
| [F_20261119_1618_first-open-source-release-layout](features/F_20261119_1618_first-open-source-release-layout.md) | F | CO-RSI 首版开源目录与发行入口 | zhangzhongteng | 无独立 D：用户在会话中明确了首版目录、退役范围、实施批次和验收条件。 |
| [F_20261119_2019_rsi-lab-cannbench-product](features/F_20261119_2019_rsi-lab-cannbench-product.md) | F | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | [D-20261119-1954-rsi-lab-cannbench-product](designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) |
| [B_20261114_1736_declared-input-resources](bugfix/corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261117_1648_searchqa-runtime-and-scale](bugfix/corsi/B_20261117_1648_searchqa-runtime-and-scale.md) | B | SearchQA 算子运行兼容性与完整题池 | guoyork | 无独立 D：将已确认的算子兼容性与完整题池配置迁移到当前 GitCode 的编排结构。 |
| [B_20261117_1915_experiment-deadline-sealed](bugfix/corsi/B_20261117_1915_experiment-deadline-sealed.md) | B | 实验时限与 Sealed 收尾 | guoyork | 无独立 D：用户明确指定单轮超时恢复与总时限后的 Sealed 行为。 |
| [B_20261125_1504_doctor-fixed-gate](bugfix/run/B_20261125_1504_doctor-fixed-gate.md) | B | Doctor 组件检查错误拒绝 AHE 固定 Gate | longyongliu | 无独立 D：修复现有预检二次规范化缺陷，不改变用户配置或运行策略。 |
| [S_12_unified-cli](specs/corsi/S_12_unified-cli.md) | S | 统一命令行规约 | zhangzhongteng | — |
| [S_20_doctor](specs/corsi/S_20_doctor.md) | S | 环境诊断与启动预检规约 | zhangzhongteng | — |

<a id="module-src-corsi-adapters"></a>

## src/corsi/adapters

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) | D | CO-RSI 使用 Skill 与最小适配模板设计方案 | zhangzhongteng | — |
| [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) | D | 实验运行代码按职责命名并兼容历史配置 | longyongliu | — |
| [F_20261105_1611_recipe-assembly](features/F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261109_1150_cannbench-official-grading](features/F_20261109_1150_cannbench-official-grading.md) | F | CANNBench 远程官方评分适配与 Exp 实测 | guoyork | 无独立 D：用户明确指定对已有 CANNBench 接入做评分适配及单算子实测；沿用现有 Benchmark 和 SSH 配置边界，不改框架六步契约。 |
| [F_20261109_1222_cannforge-product-loop](features/F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261114_1737_broker-sandbox](features/F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261114_1737_usage-budgets](features/F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261117_1111_jiuwenswarm-benchmarks](features/F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](features/F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](features/F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1130_codex-python-harness](features/F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1153_jiuwenswarm-runtime-layout](features/F_20261119_1153_jiuwenswarm-runtime-layout.md) | F | JiuwenSwarm 运行文件归入后端包 | zhangzhongteng | 无独立 D：按任务对话中确认的后端布局和五步验收方案执行。 |
| [F_20261119_1639_neutral-runtime-names](features/F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1733_adapter-roles-and-release-root](features/F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261119_2112_retire-algotune-example](features/F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |
| [F_20261125_1329_official_dsh_harness](features/F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1356_official_pi_harness](features/F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](features/F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [B_20261113_1459_ace-unknown-usage-diagnostics](bugfix/corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261118_1002_remote-experiment-integration](bugfix/corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261119_1607_codex-responses-review](bugfix/corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261119_2046_codex-merge-compatibility](bugfix/corsi/B_20261119_2046_codex-merge-compatibility.md) | B | Codex远端合入与本地中性命名及Windows固定资源兼容 | longyongliu | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md)<br>[D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [B_20261120_1101_threadpool-runtime-order](bugfix/corsi/B_20261120_1101_threadpool-runtime-order.md) | B | 线程池枚举顺序造成数值运行身份漂移 | longyongliu | 无独立 D：本地交付检视发现的C侧确定性修复，保留运行条件全部字段，不变更schema或放宽身份检查。 |
| [S_10_managed-execution](specs/corsi/S_10_managed-execution.md) | S | 受管执行规约 | zhangzhongteng | — |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |
| [S_16_cannbench-grading](specs/corsi/S_16_cannbench-grading.md) | S | CANNBench 官方评分适配 | guoyork | — |
| [S_19_agentic-mutator](specs/corsi/S_19_agentic-mutator.md) | S | 通用 Agentic Mutator 与专用算子分类 | guoyork | — |

<a id="module-src-corsi-adapters-benchmarks"></a>

## src/corsi/adapters/benchmarks

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md) | D | 三分评估与反馈隔离方案 | zhangzhongteng | — |
| [D-20261106-1015-corsi-agent-integration](designs/active/D-20261106-1015-corsi-agent-integration/design.md) | D | Agent 与 Benchmark 接入公共底座 | longyongliu | — |
| [D-20261109-0949-corsi-qa-benchmarks](designs/archive/D-20261109-0949-corsi-qa-benchmarks/design.md) | D | CO-RSI 主实验表问答基准扩展 | longyongliu | — |
| [D-20261109-1633-corsi-harness-simplification](designs/archive/D-20261109-1633-corsi-harness-simplification/design.md) | D | C 分工 Harness 与 Benchmark 接入收敛 | longyongliu | — |
| [D-20261109-1945-corsi-flashrsi-baselines](designs/archive/D-20261109-1945-corsi-flashrsi-baselines/design.md) | D | FlashRSI 对照基线 | longyongliu | — |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261117_1647_corsi-experiment-composition](features/F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1621_official_examples_consolidation](features/F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](features/F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |
| [B_20261113_1423_ace-reflection-grading](bugfix/corsi/B_20261113_1423_ace-reflection-grading.md) | B | ACE 多轮反思重答与原题评分身份适配 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261114_1736_declared-input-resources](bugfix/corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261126_1821_qa_jsonl_record_boundaries](bugfix/corsi/B_20261126_1821_qa_jsonl_record_boundaries.md) | B | 自备问答 JSONL 的记录边界 | zhangzhongteng | 无独立 D：本次返修落实已确认的自备数据顺序及题面保留契约。 |

<a id="module-src-corsi-adapters-benchmarks-aime"></a>

## src/corsi/adapters/benchmarks/aime

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-benchmarks-cannbench"></a>

## src/corsi/adapters/benchmarks/cannbench

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261119-1954-rsi-lab-cannbench-product](designs/archive/D-20261119-1954-rsi-lab-cannbench-product/design.md) | D | RSI Lab 接入 CANNBench 算子源码优化 | guoyork | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261109_1150_cannbench-official-grading](features/F_20261109_1150_cannbench-official-grading.md) | F | CANNBench 远程官方评分适配与 Exp 实测 | guoyork | 无独立 D：用户明确指定对已有 CANNBench 接入做评分适配及单算子实测；沿用现有 Benchmark 和 SSH 配置边界，不改框架六步契约。 |
| [F_20261109_1222_cannforge-product-loop](features/F_20261109_1222_cannforge-product-loop.md) | F | cannforge 交付式单算子产物调优闭环 | guoyork | 无独立 D：用户确认了固定问题、初始产物、Agent 调优、自动评测和接受决策的目标，并明确要求 Agent 不自行验证；实现沿用现有六步契约及官方评分适配，不改变 Kernel 接口。 |
| [F_20261109_1456_cannbench-runtime-image](features/F_20261109_1456_cannbench-runtime-image.md) | F | CANNBench 统一镜像与 cannforge 优化方向补齐 | guoyork | 无独立 D：用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。 |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](features/F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261110_1610_cannbench-profiling-api](features/F_20261110_1610_cannbench-profiling-api.md) | F | CANNBench 代表性 profiling 与受管 Agent 探针 | guoyork | 无独立 D：延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。 |
| [F_20261119_1136_operator-library-ownership](features/F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261125_1743_shared-context-probe-validation](bugfix/corsi/B_20261125_1743_shared-context-probe-validation.md) | B | 共享只读任务文件导致Agent不可读与探针提前拒绝 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261126_1002_compaction-empty-delivery](bugfix/corsi/B_20261126_1002_compaction-empty-delivery.md) | B | 过大启动提示词触发压缩后空交付被记为无改动 | guoyork | 无独立 D：修复既有通用Agent证据交接和正式CANN完整回执检查的遗漏，无独立设计。 |
| [S_17_cannbench-product-tuning](specs/corsi/S_17_cannbench-product-tuning.md) | S | 固定 CANNBench 算子产物调优 | guoyork | — |

<a id="module-src-corsi-adapters-benchmarks-fixed_dataset"></a>

## src/corsi/adapters/benchmarks/fixed_dataset

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |

<a id="module-src-corsi-adapters-benchmarks-hotpotqa"></a>

## src/corsi/adapters/benchmarks/hotpotqa

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-benchmarks-musique"></a>

## src/corsi/adapters/benchmarks/musique

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-benchmarks-nq"></a>

## src/corsi/adapters/benchmarks/nq

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-benchmarks-paper"></a>

## src/corsi/adapters/benchmarks/paper

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) | D | 论文文档优化场景落地方案 | sun_yuqi | — |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261118_1059_rsi-lab-artifact-recipes](features/F_20261118_1059_rsi-lab-artifact-recipes.md) | F | RSI Lab 通用 Artifact Recipe 工作流 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [B_20261118_0938_paper-terminology-integration](bugfix/corsi/B_20261118_0938_paper-terminology-integration.md) | B | 论文优化场景适配框架术语迁移 | zhangzhongteng | 无独立 D：rebase 后对既有术语兼容契约的集成修复，无新增设计。 |
| [S_23_paper-refinement](specs/corsi/S_23_paper-refinement.md) | S | 论文优化与裁决规约 | zhangzhongteng | — |

<a id="module-src-corsi-adapters-benchmarks-searchqa"></a>

## src/corsi/adapters/benchmarks/searchqa

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-benchmarks-triviaqa"></a>

## src/corsi/adapters/benchmarks/triviaqa

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-targets"></a>

## src/corsi/adapters/targets

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](designs/active/D-20261106-1015-corsi-agent-integration/design.md) | D | Agent 与 Benchmark 接入公共底座 | longyongliu | — |
| [D-20261109-1633-corsi-harness-simplification](designs/archive/D-20261109-1633-corsi-harness-simplification/design.md) | D | C 分工 Harness 与 Benchmark 接入收敛 | longyongliu | — |
| [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) | D | 论文文档优化场景落地方案 | sun_yuqi | — |
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | D | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | longyongliu | — |
| [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) | D | JiuwenSwarm 文本基准配置对齐与有效提示守卫 | longyongliu | — |
| [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) | D | Codex Python Harness 扩展接入 | gxh_1995 | — |
| [D-20261123-1634-miniagent-harness](designs/proposals/D-20261123-1634-miniagent-harness/design.md) | D | MiniAgent Harness 设计 | zhangzhongteng | — |
| [B_20261117_1747_jiuwenswarm-output-envelope](bugfix/corsi/B_20261117_1747_jiuwenswarm-output-envelope.md) | B | JiuwenSwarm 长推理事件信封触发输出硬限 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](bugfix/corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [S_23_paper-refinement](specs/corsi/S_23_paper-refinement.md) | S | 论文优化与裁决规约 | zhangzhongteng | — |

<a id="module-src-corsi-adapters-targets-harness"></a>

## src/corsi/adapters/targets/harness

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |
| [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | D | JiuwenSwarm 统一 Harness 接入设计 | longyongliu | — |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](features/F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](features/F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |

<a id="module-src-corsi-adapters-workers"></a>

## src/corsi/adapters/workers

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](designs/active/D-20261106-1015-corsi-agent-integration/design.md) | D | Agent 与 Benchmark 接入公共底座 | longyongliu | — |
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | D | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | longyongliu | — |
| [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) | D | 狼人杀前端与 Agent Harness 联合优化 | guoyork | — |
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |
| [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) | D | CO-RSI 官方 Harness 接入与内核源码演进设计 | zhangzhongteng | — |
| [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) | D | CO-RSI 官方 Harness 统一执行方案 | zhangzhongteng | — |
| [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | D | JiuwenSwarm 统一 Harness 接入设计 | longyongliu | — |
| [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) | D | MiniAgent 候选内核、Rail 与子 Agent | zhangzhongteng | — |
| [F_20261119_1136_operator-library-ownership](features/F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261123_1655_werewolf-harness-arena](features/F_20261123_1655_werewolf-harness-arena.md) | F | 八席双后端狼人杀前端与 Harness 优化 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](features/F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1040_official-codex-harness](features/F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](features/F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](features/F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [F_20261126_1638_miniagent-baseagent](features/F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) |
| [B_20261117_2317_worker-readonly-precedence](bugfix/corsi/B_20261117_2317_worker-readonly-precedence.md) | B | Worker staging 重叠规则遵守 readonly 优先级 | zhangzhongteng | 无独立 D：按用户本次明确确认的 Scope 优先级修复，没有独立 D；现行契约为 S_03。 |
| [B_20261125_1743_shared-context-probe-validation](bugfix/corsi/B_20261125_1743_shared-context-probe-validation.md) | B | 共享只读任务文件导致Agent不可读与探针提前拒绝 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [S_08_basic-operators](specs/corsi/S_08_basic-operators.md) | S | 六步算子策略规约 | zhangzhongteng | — |
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-adapters-workers-agentic"></a>

## src/corsi/adapters/workers/agentic

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261126_1054_native-agent-token-coverage](bugfix/rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |

<a id="module-src-corsi-adapters-workers-continuous_session"></a>

## src/corsi/adapters/workers/continuous_session

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261115_1702_continuous-session-mutator](features/F_20261115_1702_continuous-session-mutator.md) | F | 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配 | yumotu | 无独立 D：用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。 |
| [B_20261116_0939_continuous-session-recovery](bugfix/corsi/B_20261116_0939_continuous-session-recovery.md) | B | 连续会话首轮初始化恢复与 ACE 组合修复 | yumotu | 无独立 D：用户授权修复连续会话审查中发现的问题并准备 PR；在既有算子和 Jiuwen Driver 内补齐恢复条件与 ACE 配套元数据，不修改通用调度或新增独立设计审批。 |

<a id="module-src-corsi-adapters-workers-miniagent"></a>

## src/corsi/adapters/workers/miniagent

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261123-1634-miniagent-harness](designs/proposals/D-20261123-1634-miniagent-harness/design.md) | D | MiniAgent Harness 设计 | zhangzhongteng | — |

<a id="module-src-corsi-agents"></a>

## src/corsi/agents

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261106-1015-corsi-agent-integration](designs/active/D-20261106-1015-corsi-agent-integration/design.md) | D | Agent 与 Benchmark 接入公共底座 | longyongliu | — |
| [D-20261109-1633-corsi-harness-simplification](designs/archive/D-20261109-1633-corsi-harness-simplification/design.md) | D | C 分工 Harness 与 Benchmark 接入收敛 | longyongliu | — |
| [D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | D | Benchmark 多资源演进接入方案 | longyongliu | — |
| [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) | D | 实验运行代码按职责命名并兼容历史配置 | longyongliu | — |
| [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) | D | CO-RSI 官方 Harness 接入与内核源码演进设计 | zhangzhongteng | — |
| [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | D | JiuwenSwarm 统一 Harness 接入设计 | longyongliu | — |
| [F_20261110_1655_corsi-multi-resource-evolution](features/F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261117_1111_jiuwenswarm-benchmarks](features/F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_2150_jiuwenswarm-text-profile](features/F_20261117_2150_jiuwenswarm-text-profile.md) | F | JiuwenSwarm 文本提示策略、基础配置与最终输入核验 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](features/F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](features/F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1130_codex-python-harness](features/F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1639_neutral-runtime-names](features/F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1946_managed-harness-environment](features/F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261119_1959_release-closure](features/F_20261119_1959_release-closure.md) | F | 生成 Benchmark、配方与发行验收收尾 | zhangzhongteng | 无独立 D：用户在会话中明确生成路径、正式配方、研究归档与发行范围、协议重写及验收步骤。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_0943_werewolf-six-player-sessions](features/F_20261125_0943_werewolf-six-player-sessions.md) | F | 狼人杀六人守卫局与三框架玩家连续会话 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1356_official_pi_harness](features/F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](features/F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [B_20261113_1459_ace-unknown-usage-diagnostics](bugfix/corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261119_1000_harness-resource-category](bugfix/corsi/B_20261119_1000_harness-resource-category.md) | B | Harness 资源类别授权校验 | zhangzhongteng | 无独立 D：用户确认按后端注册的同名类别核验显式声明。 |
| [B_20261119_2046_codex-merge-compatibility](bugfix/corsi/B_20261119_2046_codex-merge-compatibility.md) | B | Codex远端合入与本地中性命名及Windows固定资源兼容 | longyongliu | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md)<br>[D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [B_20261120_1447_develop-merge-layout](bugfix/corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [B_20261125_1406_node_source_publication_recovery](bugfix/corsi/B_20261125_1406_node_source_publication_recovery.md) | B | 修复 Pi 首次安装和 Node 源码产物恢复 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |

<a id="module-src-corsi-agents-claude"></a>

## src/corsi/agents/claude

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1424_official_claude_harness](features/F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-codex"></a>

## src/corsi/agents/codex

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) | D | Codex Python Harness 扩展接入 | gxh_1995 | — |
| [F_20261125_1040_official-codex-harness](features/F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [B_20261119_1607_codex-responses-review](bugfix/corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261125_1124_werewolf-native-startup-readiness](bugfix/corsi/B_20261125_1124_werewolf-native-startup-readiness.md) | B | 六人原生启动预检：稳定会话超时与Codex环境 | guoyork | 无独立 D：用户授权启动一轮后的必要预检缺陷修复，无独立设计；保持六人规则、会话隔离、共享4路和30分钟优化限时。 |

<a id="module-src-corsi-agents-codex-source"></a>

## src/corsi/agents/codex/source

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1223_codex-native-source-target](features/F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-dsh"></a>

## src/corsi/agents/dsh

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1329_official_dsh_harness](features/F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-jiuwenswarm"></a>

## src/corsi/agents/jiuwenswarm

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) | D | JiuwenSwarm 接入统一 Benchmark 实验流程设计方案 | longyongliu | — |
| [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) | D | JiuwenSwarm 文本基准配置对齐与有效提示守卫 | longyongliu | — |
| [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) | D | Jiuwen原生资源的YAML范围配置与演进 | longyongliu | — |
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |
| [F_20261117_1111_jiuwenswarm-benchmarks](features/F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261118_1336_jiuwenswarm-prompt-skill](features/F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_1153_jiuwenswarm-runtime-layout](features/F_20261119_1153_jiuwenswarm-runtime-layout.md) | F | JiuwenSwarm 运行文件归入后端包 | zhangzhongteng | 无独立 D：按任务对话中确认的后端布局和五步验收方案执行。 |
| [B_20261119_1722_jiuwenswarm-stream-timeout](bugfix/corsi/B_20261119_1722_jiuwenswarm-stream-timeout.md) | B | Jiuwen 原生模型隐藏超时提前结束流式调用 | longyongliu | 无独立 D：明确的C侧局部修复，不新增公开字段或改变公共内核协议。 |

<a id="module-src-corsi-agents-miniagent"></a>

## src/corsi/agents/miniagent

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) | D | FlashRSI 主表 MiniAgent 的 C 侧适配 | longyongliu | — |
| [D-20261123-1634-miniagent-harness](designs/proposals/D-20261123-1634-miniagent-harness/design.md) | D | MiniAgent Harness 设计 | zhangzhongteng | — |
| [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) | D | MiniAgent 候选内核、Rail 与子 Agent | zhangzhongteng | — |
| [F_20261114_1737_broker-sandbox](features/F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261126_1638_miniagent-baseagent](features/F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) |
| [S_10_managed-execution](specs/corsi/S_10_managed-execution.md) | S | 受管执行规约 | zhangzhongteng | — |

<a id="module-src-corsi-agents-pi"></a>

## src/corsi/agents/pi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261125_1356_official_pi_harness](features/F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-checkpoint"></a>

## src/corsi/checkpoint

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261126_1623_checkpoint-branch](features/F_20261126_1623_checkpoint-branch.md) | F | 历史候选与轮末分支 | zhangzhongteng | 无独立 D：方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。 |

<a id="module-src-corsi-contracts"></a>

## src/corsi/contracts

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-basic-operators](designs/archive/D-20261105-1420-operators/design.md) | D | 六步算子与策略组合方案 | zhangzhongteng | — |
| [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) | D | 模型接入、计量与预算方案 | zhangzhongteng | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261105_1957_operator-strategies](features/F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](features/F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [S_01_operator-contracts](specs/corsi/S_01_operator-contracts.md) | S | 算子扩展、注册与阶段能力规约 | zhangzhongteng | — |
| [S_04_version-records](specs/corsi/S_04_version-records.md) | S | 版本与演进尝试记录规约 | zhangzhongteng | — |
| [S_05_evaluation-engine](specs/corsi/S_05_evaluation-engine.md) | S | 三分评估引擎规约 | zhangzhongteng | — |

<a id="module-src-corsi-kernel"></a>

## src/corsi/kernel

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) | D | Recipe 解析与公共装配方案 | zhangzhongteng | — |
| [D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) | D | 算子注册与名称发现方案 | zhangzhongteng | — |
| [D-20261105-1938-runtime-logging](designs/archive/D-20261105-1938-runtime-logging/design.md) | D | 运行日志与执行事实补齐设计方案 | zhangzhongteng | — |
| [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md) | D | CO-RSI 环境预检设计方案 | zhangzhongteng | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) | D | Durable 运行、并发调度与统一事件体系设计 | zhangzhongteng | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261105_1611_recipe-assembly](features/F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261105_1718_operator-registry](features/F_20261105_1718_operator-registry.md) | F | 算子注册与名称发现实施 | zhangzhongteng | [D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_1957_operator-strategies](features/F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_2010_runtime-logging](features/F_20261105_2010_runtime-logging.md) | F | 运行日志与执行事实补齐实施 | zhangzhongteng | [D-20261105-1938-runtime-logging](designs/archive/D-20261105-1938-runtime-logging/design.md) |
| [F_20261105_2028_yaml-price-config](features/F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261105_2100_nested-model-pricing](features/F_20261105_2100_nested-model-pricing.md) | F | 嵌套模型价格配置与区间计费 | zhangzhongteng | 无独立 D：用户在本次对话确认嵌套 YAML、固定价及整次请求选档，随后明确移除方案档位、实际模型记录和兼容逻辑。 |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261110_1520_cannbench-two-agent-operators](features/F_20261110_1520_cannbench-two-agent-operators.md) | F | 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子 | guoyork | 无独立 D：延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。 |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261114_1737_broker-sandbox](features/F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261114_1737_stage-timeouts-retries](features/F_20261114_1737_stage-timeouts-retries.md) | F | 阶段超时与安全重试实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) |
| [F_20261114_1737_usage-budgets](features/F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](features/F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1648_open-source-review-followup](features/F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261120_1441_cannbench_diagnosis_plan](features/F_20261120_1441_cannbench_diagnosis_plan.md) | F | CANNBench 诊断计划交接 | zhangzhongteng | 无独立 D：会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](features/F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [F_20261125_1634_workswarm-resume](features/F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |
| [B_20261112_1526_rrsi-rejection-and-positive-cost](bugfix/corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261114_1736_declared-input-resources](bugfix/corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1431_active-model-cost-policy](bugfix/corsi/B_20261116_1431_active-model-cost-policy.md) | B | 零次演进时未使用模型使费用上限失效 | zhangzhongteng | [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261116_1431_interrupted-sandbox-usage](bugfix/corsi/B_20261116_1431_interrupted-sandbox-usage.md) | B | 容器中断审计恢复与正式用量登记 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) |
| [B_20261116_1530_rrsi-experience-projection](bugfix/corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |
| [B_20261117_1543_killpg-exit-race](bugfix/corsi/B_20261117_1543_killpg-exit-race.md) | B | 并发取消与快速退出之间的进程组清理竞争 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [B_20261118_1002_remote-experiment-integration](bugfix/corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261118_1646_execution-cleanup-windows](bugfix/corsi/B_20261118_1646_execution-cleanup-windows.md) | B | 执行收尾共享截止时间耗尽导致零次进程观测 | longyongliu | 无独立 D：用户明确允许此处最小公共执行层缺陷修复；不新增接口或持久化格式，不改变归属、两次空观测和恢复失败关闭契约。 |
| [B_20261119_1951_evaluation-deadline-broker-recovery](bugfix/corsi/B_20261119_1951_evaluation-deadline-broker-recovery.md) | B | 评分外围计时误判、进程退出观测与 Broker 清理审计恢复 | longyongliu | 无独立 D：用户明确要求修复已定位的两处公共路径；局部修复既有时限与恢复语义，不新增协议或持久化格式，无独立 D。 |
| [B_20261120_1447_develop-merge-layout](bugfix/corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [B_20261126_1210_duplicate-scope-inputs](bugfix/corsi/B_20261126_1210_duplicate-scope-inputs.md) | B | 重复Scope输入展开导致运行文件和内存放大 | guoyork | 无独立 D：修复受管输入的重复编码与生命周期保留，不改变Operator可见Scope或重写旧运行。 |
| [S_01_operator-contracts](specs/corsi/S_01_operator-contracts.md) | S | 算子扩展、注册与阶段能力规约 | zhangzhongteng | — |
| [S_04_version-records](specs/corsi/S_04_version-records.md) | S | 版本与演进尝试记录规约 | zhangzhongteng | — |
| [S_06_call-metering](specs/corsi/S_06_call-metering.md) | S | 调用用量与预算规约 | zhangzhongteng | — |
| [S_07_kernel-runtime](specs/corsi/S_07_kernel-runtime.md) | S | 演进运行与恢复规约 | zhangzhongteng | — |
| [S_10_managed-execution](specs/corsi/S_10_managed-execution.md) | S | 受管执行规约 | zhangzhongteng | — |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |
| [S_14_runtime-logging](specs/corsi/S_14_runtime-logging.md) | S | 统一运行事件与观测规约 | zhangzhongteng | — |
| [S_17_cannbench-product-tuning](specs/corsi/S_17_cannbench-product-tuning.md) | S | 固定 CANNBench 算子产物调优 | guoyork | — |
| [S_19_agentic-mutator](specs/corsi/S_19_agentic-mutator.md) | S | 通用 Agentic Mutator 与专用算子分类 | guoyork | — |
| [S_20_doctor](specs/corsi/S_20_doctor.md) | S | 环境诊断与启动预检规约 | zhangzhongteng | — |
| [S_21_orchestration](specs/corsi/S_21_orchestration.md) | S | 演进编排接口规约 | zhangzhongteng | — |
| [S_22_run-record-migration](specs/corsi/S_22_run-record-migration.md) | S | 运行记录格式与恢复入口 | zhangzhongteng | — |

<a id="module-src-corsi-kernel-evaluation"></a>

## src/corsi/kernel/evaluation

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md) | D | 三分评估与反馈隔离方案 | zhangzhongteng | — |
| [D-20261109-1449-corsi-evaluation-recovery](designs/archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | D | CO-RSI 单题恢复与独立基准评测 | longyongliu | — |

<a id="module-src-corsi-migration"></a>

## src/corsi/migration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md) | D | 运行记录版本迁移设计 | zhangzhongteng | — |
| [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) | D | 实验运行代码按职责命名并兼容历史配置 | longyongliu | — |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261119_1648_open-source-review-followup](features/F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |

<a id="module-src-corsi-orchestration"></a>

## src/corsi/orchestration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) | D | Durable 运行、并发调度与统一事件体系设计 | zhangzhongteng | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_1149_durable-concurrency-events](features/F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261117_1642_paper-artifact-refinement](features/F_20261117_1642_paper-artifact-refinement.md) | F | 论文文档优化场景与可选成对评测端口 | sun_yuqi | [D-20261112-2041-paper-artifact-refinement](designs/proposals/D-20261112-2041-paper-artifact-refinement/design.md) |
| [F_20261119_1136_operator-library-ownership](features/F_20261119_1136_operator-library-ownership.md) | F | CO-RSI 内置算子与 Worker 归属 | zhangzhongteng | 无独立 D：用户在聊天中确认目录归属、迁移顺序和验收路径。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](features/F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261125_0942_develop-integration](bugfix/corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |
| [S_21_orchestration](specs/corsi/S_21_orchestration.md) | S | 演进编排接口规约 | zhangzhongteng | — |

<a id="module-src-corsi-reports"></a>

## src/corsi/reports

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) | D | CO-RSI 实验目录与阅读层设计 | longyongliu | — |
| [D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) | D | 实验产物阅读入口与对比报告 | longyongliu | — |
| [D-20261123-1634-rsi-lab-module](designs/proposals/D-20261123-1634-rsi-lab-module/design.md) | D | RSI Lab 模块设计 | zhangzhongteng | — |
| [F_20261110_1655_corsi-multi-resource-evolution](features/F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261125_1552_searchqa_initial_evaluation](features/F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](features/F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |
| [B_20261113_1459_ace-unknown-usage-diagnostics](bugfix/corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](bugfix/corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261120_0932_legacy-target-pair-check](bugfix/corsi/B_20261120_0932_legacy-target-pair-check.md) | B | C 配对校验遗漏已有 SnapshotHarness 兼容别名 | longyongliu | 无独立 D：真实冒烟后核对旧结果复用时发现既有兼容映射接线遗漏；C 侧局部修复，不扩展 Target 等价范围、不改公开协议或 A/B。 |
| [B_20261120_1447_develop-merge-layout](bugfix/corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |

<a id="module-src-corsi-run"></a>

## src/corsi/run

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) | D | Recipe 解析与公共装配方案 | zhangzhongteng | — |
| [D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md) | D | 统一命令行与显式评估设计 | zhangzhongteng | — |
| [D-20261106-1015-corsi-agent-integration](designs/active/D-20261106-1015-corsi-agent-integration/design.md) | D | Agent 与 Benchmark 接入公共底座 | longyongliu | — |
| [D-20261109-0949-corsi-qa-benchmarks](designs/archive/D-20261109-0949-corsi-qa-benchmarks/design.md) | D | CO-RSI 主实验表问答基准扩展 | longyongliu | — |
| [D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) | D | CO-RSI 实验目录与阅读层设计 | longyongliu | — |
| [D-20261109-1449-corsi-evaluation-recovery](designs/archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | D | CO-RSI 单题恢复与独立基准评测 | longyongliu | — |
| [D-20261110-0937-corsi-compose-entry](designs/archive/D-20261110-0937-corsi-compose-entry/design.md) | D | Compose 实验入口 | longyongliu | — |
| [D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md) | D | Benchmark 多资源演进接入方案 | longyongliu | — |
| [D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) | D | 实验产物阅读入口与对比报告 | longyongliu | — |
| [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) | D | YAML 配置原生演进算法 | longyongliu | — |
| [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md) | D | CO-RSI 环境预检设计方案 | zhangzhongteng | — |
| [D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) | D | CO-RSI 使用 Skill 与最小适配模板设计方案 | zhangzhongteng | — |
| [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) | D | 演进编排层与算子解耦设计 | zhangzhongteng | — |
| [D-20261117-1528-corsi-experiment-composition](designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) | D | 实验方法与数据配置分离 | longyongliu | — |
| [D-20261117-2021-rsi-lab-editable-scope](designs/archive/D-20261117-2021-rsi-lab-editable-scope/design.md) | D | RSI Lab 优化对象与可编辑范围 | guoyork | — |
| [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) | D | Jiuwen原生资源的YAML范围配置与演进 | longyongliu | — |
| [D-20261118-1509-rsi-lab-harness-base](designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) | D | RSI Lab Harness 底座选择 | guoyork | — |
| [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) | D | 实验运行代码按职责命名并兼容历史配置 | longyongliu | — |
| [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) | D | GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划 | zhangzhongteng | — |
| [D-20261123-1634-miniagent-harness](designs/proposals/D-20261123-1634-miniagent-harness/design.md) | D | MiniAgent Harness 设计 | zhangzhongteng | — |
| [D-20261123-1634-rsi-lab-module](designs/proposals/D-20261123-1634-rsi-lab-module/design.md) | D | RSI Lab 模块设计 | zhangzhongteng | — |
| [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) | D | CO-RSI 宿主机命令与 Docker 运行时 | zhangzhongteng | — |
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |
| [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) | D | CO-RSI 官方 Harness 接入与内核源码演进设计 | zhangzhongteng | — |
| [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) | D | CO-RSI 官方 Harness 统一执行方案 | zhangzhongteng | — |
| [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | D | JiuwenSwarm 统一 Harness 接入设计 | longyongliu | — |
| [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) | D | CO-RSI 运行视图与终端进度 | zhangzhongteng | — |
| [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) | D | MiniAgent 候选内核、Rail 与子 Agent | zhangzhongteng | — |
| [F_20261110_1655_corsi-multi-resource-evolution](features/F_20261110_1655_corsi-multi-resource-evolution.md) | F | Benchmark 多资源演进接入实施 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261110-1623-corsi-multi-resource-evolution](designs/archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) |
| [F_20261111_1739_rrsi-platform](features/F_20261111_1739_rrsi-platform.md) | F | 平台可选 RRSI 接入与验证记录 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [F_20261114_1509_doctor-preflight-and-skills](features/F_20261114_1509_doctor-preflight-and-skills.md) | F | 环境预检、受管范围与使用 Skill 实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md)<br>[D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md)<br>[D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261114-1126-corsi-usage-skills](designs/archive/D-20261114-1126-corsi-usage-skills/design.md) |
| [F_20261116_1431_evolution-orchestrator](features/F_20261116_1431_evolution-orchestrator.md) | F | 演进编排层实施记录 | zhangzhongteng | [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md)<br>[D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261116_2144_orchestrator-test-efficiency](features/F_20261116_2144_orchestrator-test-efficiency.md) | F | 演进编排测试分层与耗时优化 | zhangzhongteng | 无独立 D：用户确认五阶段测试优化计划并直接授权执行；沿用已实现的编排与 Runtime 契约，不建立独立设计。 |
| [F_20261117_1111_jiuwenswarm-benchmarks](features/F_20261117_1111_jiuwenswarm-benchmarks.md) | F | JiuwenSwarm 统一 Benchmark 接入实施 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [F_20261117_1252_corsi-flashrsi-miniagent-alignment](features/F_20261117_1252_corsi-flashrsi-miniagent-alignment.md) | F | FlashRSI MiniAgent 主表条件与固定集适配 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [F_20261117_1647_corsi-experiment-composition](features/F_20261117_1647_corsi-experiment-composition.md) | F | 实验方法与数据配置分离实施 | longyongliu | [D-20261117-1528-corsi-experiment-composition](designs/archive/D-20261117-1528-corsi-experiment-composition/design.md) |
| [F_20261117_1739_rsi-lab-package](features/F_20261117_1739_rsi-lab-package.md) | F | CO-RSI 仓库内的 RSI Lab 插件 | guoyork | [D-20261116-1028-evolution-orchestrator](designs/active/D-20261116-1028-evolution-orchestrator/design.md) |
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261118_1336_jiuwenswarm-prompt-skill](features/F_20261118_1336_jiuwenswarm-prompt-skill.md) | F | Jiuwen原生资源YAML范围适配及离线验收 | longyongliu | [D-20261118-1156-jiuwenswarm-prompt-skill](designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md) |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1028_release-run-layout](features/F_20261119_1028_release-run-layout.md) | F | CO-RSI 运行入口与发行目录拆分 | zhangzhongteng | 无独立 D：用户在聊天中确认目标目录、公开命令、发行边界和验收计划。 |
| [F_20261119_1119_rsi-lab-harness-scope](features/F_20261119_1119_rsi-lab-harness-scope.md) | F | RSI Lab 使用框架编辑范围查询 | zhangzhongteng | 无独立 D：按用户在任务对话中确认的四步实施方案执行。 |
| [F_20261119_1130_codex-python-harness](features/F_20261119_1130_codex-python-harness.md) | F | Codex Python Target 接入与冒烟 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [F_20261119_1639_neutral-runtime-names](features/F_20261119_1639_neutral-runtime-names.md) | F | 演进Worker与基线支持代码职责化命名 | longyongliu | [D-20261119-1507-neutral-runtime-names](designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [F_20261119_1946_managed-harness-environment](features/F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261120_1138_research-recipe-layout](features/F_20261120_1138_research-recipe-layout.md) | F | 研究配方平铺与正式示例入口 | zhangzhongteng | 无独立 D：用户在会话中给出并授权五阶段迁移方案。 |
| [F_20261120_1608_method_operator_contracts](features/F_20261120_1608_method_operator_contracts.md) | F | GEPA、ACE、AHE 的阶段装配与证据交接实施记录 | zhangzhongteng | [D-20261120-1521-method-operator-contracts](designs/archive/D-20261120-1521-method-operator-contracts/design.md) |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1040_official-codex-harness](features/F_20261125_1040_official-codex-harness.md) | F | 官方 Codex Worker 与固定内核 Target 实施记录 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1223_codex-native-source-target](features/F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1329_official_dsh_harness](features/F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](features/F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](features/F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1552_searchqa_initial_evaluation](features/F_20261125_1552_searchqa_initial_evaluation.md) | F | 从同一 SearchQA 配方评估初始快照和演进结果 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1621_official_examples_consolidation](features/F_20261125_1621_official_examples_consolidation.md) | F | 收敛 SearchQA 配方并迁移官方 Harness 自检 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1634_workswarm-resume](features/F_20261125_1634_workswarm-resume.md) | F | WorkSwarm 执行状态与归档恢复 | zhangzhongteng | 无独立 D：用户在任务对话中确认五项实施范围。 |
| [F_20261125_1745_jiuwenswarm-harness-unification](features/F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [F_20261125_1939_corsi_run_views](features/F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) |
| [F_20261126_1638_miniagent-baseagent](features/F_20261126_1638_miniagent-baseagent.md) | F | MiniAgent 候选内核、Rail 与子 Agent 实施记录 | zhangzhongteng | [D-20261126-1638-miniagent-baseagent](designs/active/D-20261126-1638-miniagent-baseagent/design.md) |
| [F_20261126_1815_benchmark_dataset_layout](features/F_20261126_1815_benchmark_dataset_layout.md) | F | 独立问答数据集适配与用户切分 | zhangzhongteng | 无独立 D：设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。 |
| [B_20261113_1101_final-report-publication](bugfix/corsi/B_20261113_1101_final-report-publication.md) | B | 实验完成标记先于最终用量报告发布导致配对核验失败 | longyongliu | [D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md)<br>[D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261113_1423_ace-reflection-grading](bugfix/corsi/B_20261113_1423_ace-reflection-grading.md) | B | ACE 多轮反思重答与原题评分身份适配 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261113_1459_ace-unknown-usage-diagnostics](bugfix/corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261114_1736_declared-input-resources](bugfix/corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261117_1934_gepa-final-audit-budget](bugfix/corsi/B_20261117_1934_gepa-final-audit-budget.md) | B | GEPA 搜索题次预算误阻断最终 Sealed 审计 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [B_20261117_2210_jiuwenswarm-profile-freeze](bugfix/corsi/B_20261117_2210_jiuwenswarm-profile-freeze.md) | B | Jiuwen文本策略实现摘要未在Experiment准备前冻结 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [B_20261118_1002_remote-experiment-integration](bugfix/corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261119_1054_task-artifact-archive-replay](bugfix/corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261120_0932_legacy-target-pair-check](bugfix/corsi/B_20261120_0932_legacy-target-pair-check.md) | B | C 配对校验遗漏已有 SnapshotHarness 兼容别名 | longyongliu | 无独立 D：真实冒烟后核对旧结果复用时发现既有兼容映射接线遗漏；C 侧局部修复，不扩展 Target 等价范围、不改公开协议或 A/B。 |
| [B_20261125_1504_doctor-fixed-gate](bugfix/run/B_20261125_1504_doctor-fixed-gate.md) | B | Doctor 组件检查错误拒绝 AHE 固定 Gate | longyongliu | 无独立 D：修复现有预检二次规范化缺陷，不改变用户配置或运行策略。 |
| [S_04_run-control](specs/rsi-lab/S_04_run-control.md) | S | RSI Lab 作业运行与控制规约 | zhangzhongteng | — |
| [S_11_recipe-assembly](specs/corsi/S_11_recipe-assembly.md) | S | Recipe、Experiment 配置与公共装配规约 | zhangzhongteng | — |
| [S_12_unified-cli](specs/corsi/S_12_unified-cli.md) | S | 统一命令行规约 | zhangzhongteng | — |
| [S_15_agent-components](specs/corsi/S_15_agent-components.md) | S | Agent 正式接入组件规约 | longyongliu | — |
| [S_22_run-record-migration](specs/corsi/S_22_run-record-migration.md) | S | 运行记录格式与恢复入口 | zhangzhongteng | — |

<a id="module-src-corsi-substrate"></a>

## src/corsi/substrate

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) | D | 基于演化树的通用并行探索设计方案 | guoyork | — |
| [F_20261105_1611_recipe-assembly](features/F_20261105_1611_recipe-assembly.md) | F | Recipe 解析与公共装配实施 | zhangzhongteng | [D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [F_20261105_1957_operator-strategies](features/F_20261105_1957_operator-strategies.md) | F | 高阶六步算子与受管阶段能力实施记录 | zhangzhongteng | D-20261105-1420-operators（非本仓或待定位）<br>[D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md)<br>[D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md)<br>[D-20261105-1718-operator-registry](designs/archive/D-20261105-1718-operator-registry/design.md) |
| [F_20261105_2010_runtime-logging](features/F_20261105_2010_runtime-logging.md) | F | 运行日志与执行事实补齐实施 | zhangzhongteng | [D-20261105-1938-runtime-logging](designs/archive/D-20261105-1938-runtime-logging/design.md) |
| [F_20261105_2028_yaml-price-config](features/F_20261105_2028_yaml-price-config.md) | F | 顶层 YAML 价格配置迁移 | zhangzhongteng | 无独立 D：用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。 |
| [F_20261105_2100_nested-model-pricing](features/F_20261105_2100_nested-model-pricing.md) | F | 嵌套模型价格配置与区间计费 | zhangzhongteng | 无独立 D：用户在本次对话确认嵌套 YAML、固定价及整次请求选档，随后明确移除方案档位、实际模型记录和兼容逻辑。 |
| [F_20261110_1500_cannbench-950dt-knowledge](features/F_20261110_1500_cannbench-950dt-knowledge.md) | F | CANNBench 950DT Ascend C 知识路由与性能优化反馈 | guoyork | 无独立 D：用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。 |
| [F_20261114_1737_stage-timeouts-retries](features/F_20261114_1737_stage-timeouts-retries.md) | F | 阶段超时与安全重试实施 | zhangzhongteng | [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) |
| [F_20261114_1737_usage-budgets](features/F_20261114_1737_usage-budgets.md) | F | 用量来源与预算降级实施 | zhangzhongteng | [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) |
| [F_20261117_1149_durable-concurrency-events](features/F_20261117_1149_durable-concurrency-events.md) | F | Durable 并发与事件体系实施记录 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [F_20261119_0936_harness-agent-target](features/F_20261119_0936_harness-agent-target.md) | F | Harness 资源声明与统一 AgentTarget | zhangzhongteng | 无独立 D：按用户确认的 Harness 后端目录、统一入口与五阶段方案执行，设计保存在任务对话。 |
| [F_20261119_1733_adapter-roles-and-release-root](features/F_20261119_1733_adapter-roles-and-release-root.md) | F | 适配器按角色组织与发布根迁移 | zhangzhongteng | 无独立 D：用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1031_shared-rollouts-incremental-context](features/F_20261125_1031_shared-rollouts-incremental-context.md) | F | 候选共享rollout容量与狼人杀连续会话增量观察 | guoyork | [D-20261123-1607-werewolf-harness](designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [F_20261125_1237_tree-parallel-exploration](features/F_20261125_1237_tree-parallel-exploration.md) | F | 通用演化树与六步多父本并行优化 | guoyork | [D-20261125-1157-tree-parallel-exploration](designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261116_1431_active-model-cost-policy](bugfix/corsi/B_20261116_1431_active-model-cost-policy.md) | B | 零次演进时未使用模型使费用上限失效 | zhangzhongteng | [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](bugfix/corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261119_1951_evaluation-deadline-broker-recovery](bugfix/corsi/B_20261119_1951_evaluation-deadline-broker-recovery.md) | B | 评分外围计时误判、进程退出观测与 Broker 清理审计恢复 | longyongliu | 无独立 D：用户明确要求修复已定位的两处公共路径；局部修复既有时限与恢复语义，不新增协议或持久化格式，无独立 D。 |
| [B_20261120_1447_develop-merge-layout](bugfix/corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [S_02_snapshot-management](specs/corsi/S_02_snapshot-management.md) | S | 受管文件快照规约 | zhangzhongteng | — |
| [S_03_surface-permissions](specs/corsi/S_03_surface-permissions.md) | S | Scope 路径权限规约 | zhangzhongteng | — |
| [S_04_version-records](specs/corsi/S_04_version-records.md) | S | 版本与演进尝试记录规约 | zhangzhongteng | — |
| [S_05_evaluation-engine](specs/corsi/S_05_evaluation-engine.md) | S | 三分评估引擎规约 | zhangzhongteng | — |
| [S_06_call-metering](specs/corsi/S_06_call-metering.md) | S | 调用用量与预算规约 | zhangzhongteng | — |
| [S_10_managed-execution](specs/corsi/S_10_managed-execution.md) | S | 受管执行规约 | zhangzhongteng | — |
| [S_14_runtime-logging](specs/corsi/S_14_runtime-logging.md) | S | 统一运行事件与观测规约 | zhangzhongteng | — |
| [S_20_doctor](specs/corsi/S_20_doctor.md) | S | 环境诊断与启动预检规约 | zhangzhongteng | — |

<a id="module-src-corsi-substrate-evaluation"></a>

## src/corsi/substrate/evaluation

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-evaluation-engine](designs/proposals/D-20261105-1420-evaluation-engine/design.md) | D | 三分评估与反馈隔离方案 | zhangzhongteng | — |
| [D-20261109-1449-corsi-evaluation-recovery](designs/archive/D-20261109-1449-corsi-evaluation-recovery/design.md) | D | CO-RSI 单题恢复与独立基准评测 | longyongliu | — |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |

<a id="module-src-corsi-substrate-metering"></a>

## src/corsi/substrate/metering

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) | D | 模型接入、计量与预算方案 | zhangzhongteng | — |
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |

<a id="module-src-corsi-substrate-process"></a>

## src/corsi/substrate/process

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) | D | CO-RSI 沙箱隔离设计方案 | zhangzhongteng | — |
| [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) | D | Durable 运行、并发调度与统一事件体系设计 | zhangzhongteng | — |
| [F_20261119_1946_managed-harness-environment](features/F_20261119_1946_managed-harness-environment.md) | F | 按 Harness 后端拆分受管环境实现 | zhangzhongteng | 无独立 D：用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](features/F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |

<a id="module-src-corsi-substrate-sandbox"></a>

## src/corsi/substrate/sandbox

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) | D | CO-RSI 沙箱隔离设计方案 | zhangzhongteng | — |
| [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) | D | CO-RSI 宿主机命令与 Docker 运行时 | zhangzhongteng | — |
| [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) | D | CO-RSI 官方 Harness 接入与内核源码演进设计 | zhangzhongteng | — |
| [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) | D | CO-RSI 官方 Harness 统一执行方案 | zhangzhongteng | — |
| [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) | D | JiuwenSwarm 统一 Harness 接入设计 | longyongliu | — |
| [F_20261114_1737_broker-sandbox](features/F_20261114_1737_broker-sandbox.md) | F | Broker 沙箱隔离与 Agent 接入实施 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md) |
| [F_20261119_2049_responses-sdk-transport](features/F_20261119_2049_responses-sdk-transport.md) | F | Responses 网关的 SDK 传输与取消 | zhangzhongteng | 无独立 D：按会话中用户确认的 Responses 网关 SDK 迁移、取消及验收计划实施。 |
| [F_20261120_1107_substrate-broker-and-process-ownership](features/F_20261120_1107_substrate-broker-and-process-ownership.md) | F | Harness Broker 与进程管理归属 | zhangzhongteng | 无独立 D：用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。 |
| [F_20261124_2216_corsi-host-runtime](features/F_20261124_2216_corsi-host-runtime.md) | F | CO-RSI 宿主机入口与共享 Broker | zhangzhongteng | [D-20261124-2216-corsi-host-runtime](designs/active/D-20261124-2216-corsi-host-runtime/design.md) |
| [F_20261125_1223_codex-native-source-target](features/F_20261125_1223_codex-native-source-target.md) | F | Codex 内核源码 Target 实施与验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1329_official_dsh_harness](features/F_20261125_1329_official_dsh_harness.md) | F | DeepSeek Harness RC 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1356_official_pi_harness](features/F_20261125_1356_official_pi_harness.md) | F | Pi Coding Agent 三类接入与本地验收 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1424_official_claude_harness](features/F_20261125_1424_official_claude_harness.md) | F | Claude Code Worker、固定内核 Target 与源码拒绝 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |
| [F_20261125_1513_official_harness_role_isolation](features/F_20261125_1513_official_harness_role_isolation.md) | F | 官方 Harness 的角色装配与原生容器 Worker | zhangzhongteng | [D-20261125-1522-official-harness-execution](designs/active/D-20261125-1522-official-harness-execution/design.md) |
| [F_20261125_1745_jiuwenswarm-harness-unification](features/F_20261125_1745_jiuwenswarm-harness-unification.md) | F | JiuwenSwarm 统一 Harness 接入实施与验证 | longyongliu | [D-20261125-1721-jiuwenswarm-harness-unification](designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md) |
| [B_20261116_1431_interrupted-sandbox-usage](bugfix/corsi/B_20261116_1431_interrupted-sandbox-usage.md) | B | 容器中断审计恢复与正式用量登记 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](designs/archive/D-20261114-1532-corsi-sandbox/design.md)<br>[D-20261105-1420-call-metering](designs/archive/D-20261105-1420-call-metering/design.md) |
| [B_20261119_1607_codex-responses-review](bugfix/corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261125_1406_node_source_publication_recovery](bugfix/corsi/B_20261125_1406_node_source_publication_recovery.md) | B | 修复 Pi 首次安装和 Node 源码产物恢复 | zhangzhongteng | [D-20261125-1040-official-harness-integration](designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-substrate-storage"></a>

## src/corsi/substrate/storage

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261105-1420-snapshot-management](designs/archive/D-20261105-1420-snapshot-management/design.md) | D | 快照、受限视图与候选提交方案 | zhangzhongteng | — |
| [D-20261109-1053-corsi-readable-experiments](designs/active/D-20261109-1053-corsi-readable-experiments/design.md) | D | CO-RSI 实验目录与阅读层设计 | longyongliu | — |
| [D-20261116-1950-run-record-migration](designs/archive/D-20261116-1950-run-record-migration/design.md) | D | 运行记录版本迁移设计 | zhangzhongteng | — |
| [D-20261125-1024-harness-core-source-evolution](designs/proposals/D-20261125-1024-harness-core-source-evolution/design.md) | D | 大型 Harness 核心源码演进可行性分析与实施方案 | longyongliu | — |

<a id="module-src-corsi-substrate-telemetry"></a>

## src/corsi/substrate/telemetry

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261105-1420-kernel-runtime](designs/active/D-20261105-1420-kernel-runtime/design.md) | D | 持久化执行与中断恢复方案 | zhangzhongteng | — |
| [D-20261105-1938-runtime-logging](designs/archive/D-20261105-1938-runtime-logging/design.md) | D | 运行日志与执行事实补齐设计方案 | zhangzhongteng | — |
| [D-20261117-1138-durable-concurrency-events](designs/archive/D-20261117-1138-durable-concurrency-events/design.md) | D | Durable 运行、并发调度与统一事件体系设计 | zhangzhongteng | — |
| [F_20261119_1648_open-source-review-followup](features/F_20261119_1648_open-source-review-followup.md) | F | CO-RSI 开源布局审查整改 | zhangzhongteng | 无独立 D：用户确认继续保留 Git 根位置，并在现有产品目录完成其余整改。 |

<a id="module-src-corsi-views"></a>

## src/corsi/views

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) | D | CO-RSI 运行视图与终端进度 | zhangzhongteng | — |
| [F_20261125_1939_corsi_run_views](features/F_20261125_1939_corsi_run_views.md) | F | CO-RSI 运行视图与终端进度实施 | zhangzhongteng | [D-20261125-1923-corsi-run-views](designs/active/D-20261125-1923-corsi-run-views/design.md) |
| [S_12_unified-cli](specs/corsi/S_12_unified-cli.md) | S | 统一命令行规约 | zhangzhongteng | — |

<a id="module-tests"></a>

## tests

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1710_test-layout](features/F_20261105_1710_test-layout.md) | F | 测试按职责组织与辅助模块解耦 | zhangzhongteng | 无独立 D：按用户确认的测试目录方案进行行为保持整理，无独立技术设计。 |
| [F_20261116_2144_orchestrator-test-efficiency](features/F_20261116_2144_orchestrator-test-efficiency.md) | F | 演进编排测试分层与耗时优化 | zhangzhongteng | 无独立 D：用户确认五阶段测试优化计划并直接授权执行；沿用已实现的编排与 Runtime 契约，不建立独立设计。 |
| [F_20261117_2201_terminology-migration](features/F_20261117_2201_terminology-migration.md) | F | Scope、Optimize、Filter 与评估命名迁移 | zhangzhongteng | 无独立 D：按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。 |
| [F_20261119_2112_retire-algotune-example](features/F_20261119_2112_retire-algotune-example.md) | F | 退役 AlgoTune 案例与适配器 | zhangzhongteng | 无独立 D：用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。 |
| [B_20261112_1554_rrsi-structured-diagnosis](bugfix/corsi/B_20261112_1554_rrsi-structured-diagnosis.md) | B | RRSI 结构化诊断兼容与高阶组合修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261116_0939_continuous-session-recovery](bugfix/corsi/B_20261116_0939_continuous-session-recovery.md) | B | 连续会话首轮初始化恢复与 ACE 组合修复 | yumotu | 无独立 D：用户授权修复连续会话审查中发现的问题并准备 PR；在既有算子和 Jiuwen Driver 内补齐恢复条件与 ACE 配套元数据，不修改通用调度或新增独立设计审批。 |
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](bugfix/corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1530_rrsi-experience-projection](bugfix/corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |

<a id="module-tests-experiments-harness_method_comparison"></a>

## tests/experiments/harness_method_comparison

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](features/F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |

<a id="module-tests-integration"></a>

## tests/integration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261105_1744_unified-cli](features/F_20261105_1744_unified-cli.md) | F | 统一 CLI 与显式评估实施 | zhangzhongteng | [D-20261105-1721-unified-cli](designs/archive/D-20261105-1721-unified-cli/design.md) |

<a id="module-tests-integration-experiments"></a>

## tests/integration/experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261120_1632_container-acceptance-fixture-budget](bugfix/corsi/B_20261120_1632_container-acceptance-fixture-budget.md) | B | 容器验收的数据缓存与配对预算未对齐 | longyongliu | 无独立 D：已授权容器验收中的测试环境及单项测试配置修正，不改生产契约、算子或Broker守卫，无独立设计。 |
| [B_20261126_1947_offline_miniagent_worker](bugfix/corsi/B_20261126_1947_offline_miniagent_worker.md) | B | 离线演进测试显式选择本机 MiniAgent Worker | zhangzhongteng | 无独立 D：通过已有公开配置恢复离线实验夹具的运行环境。 |

<a id="module-tests-integration-sandbox"></a>

## tests/integration/sandbox

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261120_1632_container-acceptance-fixture-budget](bugfix/corsi/B_20261120_1632_container-acceptance-fixture-budget.md) | B | 容器验收的数据缓存与配对预算未对齐 | longyongliu | 无独立 D：已授权容器验收中的测试环境及单项测试配置修正，不改生产契约、算子或Broker守卫，无独立设计。 |

<a id="module-tests-run"></a>

## tests/run

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [F_20261124_1643_jiuwenswarm-research-recipes](features/F_20261124_1643_jiuwenswarm-research-recipes.md) | F | Jiuwen公开方法研究配置与已验证条件同步 | longyongliu | 无独立 D：用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。 |
