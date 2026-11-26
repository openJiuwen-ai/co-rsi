---
title: 故障修复 B索引
author: sync_documents.py
generated: true
---

# 故障修复 B索引

由 sync_documents.py 从文档 frontmatter 自动生成；请修改源文档后重新生成，不手工维护。

按模块分组；跨模块文档在各相关分组展示。

## 模块导航

| 模块 |
|---|
| [containers/agents](#module-containers-agents) |
| [corsi](#module-corsi) |
| [corsi/orchestration](#module-corsi-orchestration) |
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
| [local_runs/20261123-harness-formal](#module-local_runs-20261123-harness-formal) |
| [local_runs/20261123-jiuwen-method-matrix](#module-local_runs-20261123-jiuwen-method-matrix) |
| [local_runs/20261123-jiuwen-remaining-smoke-first](#module-local_runs-20261123-jiuwen-remaining-smoke-first) |
| [local_runs/20261123-jiuwen-remaining-smoke-r2](#module-local_runs-20261123-jiuwen-remaining-smoke-r2) |
| [local_runs/20261124-jiuwen-import-cache](#module-local_runs-20261124-jiuwen-import-cache) |
| [plugins/rsi-lab](#module-plugins-rsi-lab) |
| [rsi-lab](#module-rsi-lab) |
| [src/corsi](#module-src-corsi) |
| [src/corsi/adapters](#module-src-corsi-adapters) |
| [src/corsi/adapters/benchmarks](#module-src-corsi-adapters-benchmarks) |
| [src/corsi/adapters/benchmarks/cannbench](#module-src-corsi-adapters-benchmarks-cannbench) |
| [src/corsi/adapters/benchmarks/paper](#module-src-corsi-adapters-benchmarks-paper) |
| [src/corsi/adapters/targets](#module-src-corsi-adapters-targets) |
| [src/corsi/adapters/workers](#module-src-corsi-adapters-workers) |
| [src/corsi/adapters/workers/agentic](#module-src-corsi-adapters-workers-agentic) |
| [src/corsi/adapters/workers/continuous_session](#module-src-corsi-adapters-workers-continuous_session) |
| [src/corsi/agents](#module-src-corsi-agents) |
| [src/corsi/agents/codex](#module-src-corsi-agents-codex) |
| [src/corsi/agents/jiuwenswarm](#module-src-corsi-agents-jiuwenswarm) |
| [src/corsi/kernel](#module-src-corsi-kernel) |
| [src/corsi/orchestration](#module-src-corsi-orchestration) |
| [src/corsi/reports](#module-src-corsi-reports) |
| [src/corsi/run](#module-src-corsi-run) |
| [src/corsi/substrate](#module-src-corsi-substrate) |
| [src/corsi/substrate/sandbox](#module-src-corsi-substrate-sandbox) |
| [tests](#module-tests) |
| [tests/integration/experiments](#module-tests-integration-experiments) |
| [tests/integration/sandbox](#module-tests-integration-sandbox) |

<a id="module-containers-agents"></a>

## containers/agents

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261124_1533_jiuwen-image-import-cache](corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-corsi"></a>

## corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1733_coding-standards-runtime-semantics](corsi/B_20261123_1733_coding-standards-runtime-semantics.md) | B | 运行配对、回调、异常链与事件上下文 | zhangzhongteng | 无独立 D：按现有配对、调用和错误契约裁决诊断，修复异常输入与上下文隔离。 |
| [B_20261124_1453_windows-harness-catalog](corsi/B_20261124_1453_windows-harness-catalog.md) | B | Windows Harness 场景及方法目录被 POSIX 提前导入阻断 | guoyork | 无独立 D：配置查询导入边界修复，不改变执行协议或方法契约。 |
| [B_20261124_1600_diagnosis-report-initialization](corsi/B_20261124_1600_diagnosis-report-initialization.md) | B | 通用 Agent 诊断预建报告以兼容现有文件编辑 Worker | guoyork | 无独立 D：修复既有诊断交付文件初始化遗漏，不改变算子链路或 Worker 权限。 |

<a id="module-corsi-orchestration"></a>

## corsi/orchestration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1920_worker-diagnosis-references](corsi/B_20261123_1920_worker-diagnosis-references.md) | B | Worker诊断字段遗漏与日志路径误引用的请求约束修复 | longyongliu | 无独立 D：现有结构化诊断契约的C侧明确缺陷修复，不改变接口、算法、持久化或评分，无独立设计。 |

<a id="module-examples-werewolf_arena"></a>

## examples/werewolf_arena

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1936_werewolf-reasoning-output-budget](corsi/B_20261123_1936_werewolf-reasoning-output-budget.md) | B | 狼人杀推理模型输出额度截断与冻结运行入口修复 | guoyork | [D-20261123-1607-werewolf-harness](../designs/archive/D-20261123-1607-werewolf-harness/design.md) |
| [B_20261125_1124_werewolf-native-startup-readiness](corsi/B_20261125_1124_werewolf-native-startup-readiness.md) | B | 六人原生启动预检：稳定会话超时与Codex环境 | guoyork | 无独立 D：用户授权启动一轮后的必要预检缺陷修复，无独立设计；保持六人规则、会话隔离、共享4路和30分钟优化限时。 |

<a id="module-experiments"></a>

## experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261118_1002_remote-experiment-integration](corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |

<a id="module-experiments-harness-method-comparison"></a>

## experiments/harness-method-comparison

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_0942_develop-integration](corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |

<a id="module-experiments-transfer"></a>

## experiments/transfer

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_0942_develop-integration](corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |

<a id="module-library"></a>

## library

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261112_1526_rrsi-rejection-and-positive-cost](corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261112_1554_rrsi-structured-diagnosis](corsi/B_20261112_1554_rrsi-structured-diagnosis.md) | B | RRSI 结构化诊断兼容与高阶组合修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261124_1600_diagnosis-report-initialization](corsi/B_20261124_1600_diagnosis-report-initialization.md) | B | 通用 Agent 诊断预建报告以兼容现有文件编辑 Worker | guoyork | 无独立 D：修复既有诊断交付文件初始化遗漏，不改变算子链路或 Worker 权限。 |

<a id="module-library-operators"></a>

## library/operators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261118_0938_paper-terminology-integration](corsi/B_20261118_0938_paper-terminology-integration.md) | B | 论文优化场景适配框架术语迁移 | zhangzhongteng | 无独立 D：rebase 后对既有术语兼容契约的集成修复，无新增设计。 |
| [B_20261119_1004_component-diagnosis-envelope](corsi/B_20261119_1004_component-diagnosis-envelope.md) | B | 原生组件诊断混用路径引用及JSON代码块导致尝试失败 | longyongliu | 无独立 D：已批准诊断失败排查的局部C侧修复，复用原诊断schema和严格校验，不扩大权限或新增执行及演进内核。 |
| [B_20261120_0922_jiuwen-run-storage](corsi/B_20261120_0922_jiuwen-run-storage.md) | B | Jiuwen联合组执行设施失败与Linux卷独立迁移验收 | longyongliu | 无独立 D：已授权适配验收的局部部署配置调整，复用现有Runner和Broker；不新增公开能力或修改A/B内核。 |
| [B_20261120_1447_develop-merge-layout](corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |

<a id="module-library-operators-_shared"></a>

## library/operators/_shared

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_0942_develop-integration](corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |
| [B_20261125_1709_method-evidence-budget](operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |

<a id="module-library-operators-diagnose"></a>

## library/operators/diagnose

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1954_opro-train-evidence](corsi/B_20261123_1954_opro-train-evidence.md) | B | OPRO原生Worker因未投影Train轨迹触发额外上下文压缩调用 | longyongliu | 无独立 D：对现有max_evidence_chars配置和C侧Train投递边界的明确修复，不改变算法参数或公共契约。 |
| [B_20261125_0942_develop-integration](corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |
| [B_20261125_1436_ahe-evidence-truncation](operators/B_20261125_1436_ahe-evidence-truncation.md) | B | AHE 诊断摘要截断丢失失败轨迹与总诊断 | longyongliu | 无独立 D：修复现有 AHE 证据交付缺陷，不改变公开配置或演进算法契约。 |
| [B_20261125_1709_method-evidence-budget](operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |

<a id="module-library-operators-filter"></a>

## library/operators/filter

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |

<a id="module-library-operators-optimize"></a>

## library/operators/optimize

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1530_rrsi-experience-projection](corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |
| [B_20261125_1709_method-evidence-budget](operators/B_20261125_1709_method-evidence-budget.md) | B | GEPA ACE 证据截断与 Component OPRO 预算耗尽 | longyongliu | 无独立 D：修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。 |
| [B_20261126_1002_compaction-empty-delivery](corsi/B_20261126_1002_compaction-empty-delivery.md) | B | 过大启动提示词触发压缩后空交付被记为无改动 | guoyork | 无独立 D：修复既有通用Agent证据交接和正式CANN完整回执检查的遗漏，无独立设计。 |
| [B_20261126_1054_native-agent-token-coverage](rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |

<a id="module-library-orchestrators"></a>

## library/orchestrators

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261112_1526_rrsi-rejection-and-positive-cost](corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261117_1934_gepa-final-audit-budget](corsi/B_20261117_1934_gepa-final-audit-budget.md) | B | GEPA 搜索题次预算误阻断最终 Sealed 审计 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |

<a id="module-local_runs-20261123-harness-formal"></a>

## local_runs/20261123-harness-formal

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-method-matrix"></a>

## local_runs/20261123-jiuwen-method-matrix

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-remaining-smoke-first"></a>

## local_runs/20261123-jiuwen-remaining-smoke-first

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |

<a id="module-local_runs-20261123-jiuwen-remaining-smoke-r2"></a>

## local_runs/20261123-jiuwen-remaining-smoke-r2

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1515_local-batch-recovery](corsi/B_20261123_1515_local-batch-recovery.md) | B | 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正 | longyongliu | 无独立 D：用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。 |
| [B_20261124_1533_jiuwen-image-import-cache](corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-local_runs-20261124-jiuwen-import-cache"></a>

## local_runs/20261124-jiuwen-import-cache

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261124_1533_jiuwen-image-import-cache](corsi/B_20261124_1533_jiuwen-image-import-cache.md) | B | Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离 | longyongliu | 无独立 D：用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。 |

<a id="module-plugins-rsi-lab"></a>

## plugins/rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261118_1241_rsi-lab-gateway-artifact-catalog](corsi/B_20261118_1241_rsi-lab-gateway-artifact-catalog.md) | B | 修复 WorkSwarm 产物场景选择与概览 | guoyork | [D-20261118-1003-rsi-lab-paper-artifact](../designs/archive/D-20261118-1003-rsi-lab-paper-artifact/design.md) |
| [B_20261118_1548_rsi-lab-jiuwenswarm-method-catalog](rsi-lab/B_20261118_1548_rsi-lab-jiuwenswarm-method-catalog.md) | B | 恢复 JiuwenSwarm 可用的提示词方法 | guoyork | [D-20261118-1509-rsi-lab-harness-base](../designs/archive/D-20261118-1509-rsi-lab-harness-base/design.md) |
| [B_20261118_1732_rsi-lab-dataset-validation-handoff](rsi-lab/B_20261118_1732_rsi-lab-dataset-validation-handoff.md) | B | RSI Lab 数据集接入减少环境探测与重复验证 | guoyork | 无独立 D：校正既有数据集接入任务和宿主 Docker 验证的分工，兼容运行入口。 |
| [B_20261123_1707_rsi-lab-external-run-control](rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md) | B | 外部容器漏发现与执行状态身份不一致 | guoyork | [D-20261123-1644-rsi-lab-external-run-control](../designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) |
| [B_20261123_1746_rsi-lab-host-integration](rsi-lab/B_20261123_1746_rsi-lab-host-integration.md) | B | RSI Lab 安装配置与模块生命周期边界修复 | guoyork | 无独立 D：恢复已有 Jiuwen 应用插件安装与生命周期语义，不新增公开能力。原生任务服务替换另待设计确认。 |
| [B_20261124_0955_rsi-lab-input-boundaries](rsi-lab/B_20261124_0955_rsi-lab-input-boundaries.md) | B | RSI Lab 归档、CLI 与原生会话边界修复 | zhangzhongteng | 无独立 D：按已确认的编码规范整改方案修复现有接口边界。 |
| [B_20261126_1033_lazy-run-detail](rsi-lab/B_20261126_1033_lazy-run-detail.md) | B | 实验详情全量同步与反复解析大输入造成阻塞 | guoyork | 无独立 D：用户明确授权按轻量摘要、按需读取及缓存方案优化既有实验详情。 |
| [B_20261126_1054_native-agent-token-coverage](rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |
| [B_20261126_1210_duplicate-scope-inputs](corsi/B_20261126_1210_duplicate-scope-inputs.md) | B | 重复Scope输入展开导致运行文件和内存放大 | guoyork | 无独立 D：修复受管输入的重复编码与生命周期保留，不改变Operator可见Scope或重写旧运行。 |

<a id="module-rsi-lab"></a>

## rsi-lab

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261123_1542_coding-standards-rsi-lab-entrypoints](rsi-lab/B_20261123_1542_coding-standards-rsi-lab-entrypoints.md) | B | RSI Lab 模板导入、数据接入与响应解析修复 | zhangzhongteng | 无独立 D：恢复已有 RSI Lab 入口的行为，验收与范围见本轮编码规范整改要求。 |
| [B_20261123_1733_coding-standards-runtime-semantics](corsi/B_20261123_1733_coding-standards-runtime-semantics.md) | B | 运行配对、回调、异常链与事件上下文 | zhangzhongteng | 无独立 D：按现有配对、调用和错误契约裁决诊断，修复异常输入与上下文隔离。 |
| [B_20261124_1453_windows-harness-catalog](corsi/B_20261124_1453_windows-harness-catalog.md) | B | Windows Harness 场景及方法目录被 POSIX 提前导入阻断 | guoyork | 无独立 D：配置查询导入边界修复，不改变执行协议或方法契约。 |

<a id="module-src-corsi"></a>

## src/corsi

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261114_1736_declared-input-resources](corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261117_1648_searchqa-runtime-and-scale](corsi/B_20261117_1648_searchqa-runtime-and-scale.md) | B | SearchQA 算子运行兼容性与完整题池 | guoyork | 无独立 D：将已确认的算子兼容性与完整题池配置迁移到当前 GitCode 的编排结构。 |
| [B_20261117_1915_experiment-deadline-sealed](corsi/B_20261117_1915_experiment-deadline-sealed.md) | B | 实验时限与 Sealed 收尾 | guoyork | 无独立 D：用户明确指定单轮超时恢复与总时限后的 Sealed 行为。 |
| [B_20261125_1504_doctor-fixed-gate](run/B_20261125_1504_doctor-fixed-gate.md) | B | Doctor 组件检查错误拒绝 AHE 固定 Gate | longyongliu | 无独立 D：修复现有预检二次规范化缺陷，不改变用户配置或运行策略。 |

<a id="module-src-corsi-adapters"></a>

## src/corsi/adapters

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261113_1459_ace-unknown-usage-diagnostics](corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261118_1002_remote-experiment-integration](corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261119_1607_codex-responses-review](corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261119_2046_codex-merge-compatibility](corsi/B_20261119_2046_codex-merge-compatibility.md) | B | Codex远端合入与本地中性命名及Windows固定资源兼容 | longyongliu | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md)<br>[D-20261119-1507-neutral-runtime-names](../designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [B_20261120_1101_threadpool-runtime-order](corsi/B_20261120_1101_threadpool-runtime-order.md) | B | 线程池枚举顺序造成数值运行身份漂移 | longyongliu | 无独立 D：本地交付检视发现的C侧确定性修复，保留运行条件全部字段，不变更schema或放宽身份检查。 |

<a id="module-src-corsi-adapters-benchmarks"></a>

## src/corsi/adapters/benchmarks

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261113_1423_ace-reflection-grading](corsi/B_20261113_1423_ace-reflection-grading.md) | B | ACE 多轮反思重答与原题评分身份适配 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261114_1736_declared-input-resources](corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261126_1821_qa_jsonl_record_boundaries](corsi/B_20261126_1821_qa_jsonl_record_boundaries.md) | B | 自备问答 JSONL 的记录边界 | zhangzhongteng | 无独立 D：本次返修落实已确认的自备数据顺序及题面保留契约。 |

<a id="module-src-corsi-adapters-benchmarks-cannbench"></a>

## src/corsi/adapters/benchmarks/cannbench

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_1743_shared-context-probe-validation](corsi/B_20261125_1743_shared-context-probe-validation.md) | B | 共享只读任务文件导致Agent不可读与探针提前拒绝 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |
| [B_20261126_1002_compaction-empty-delivery](corsi/B_20261126_1002_compaction-empty-delivery.md) | B | 过大启动提示词触发压缩后空交付被记为无改动 | guoyork | 无独立 D：修复既有通用Agent证据交接和正式CANN完整回执检查的遗漏，无独立设计。 |

<a id="module-src-corsi-adapters-benchmarks-paper"></a>

## src/corsi/adapters/benchmarks/paper

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261118_0938_paper-terminology-integration](corsi/B_20261118_0938_paper-terminology-integration.md) | B | 论文优化场景适配框架术语迁移 | zhangzhongteng | 无独立 D：rebase 后对既有术语兼容契约的集成修复，无新增设计。 |

<a id="module-src-corsi-adapters-targets"></a>

## src/corsi/adapters/targets

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261117_1747_jiuwenswarm-output-envelope](corsi/B_20261117_1747_jiuwenswarm-output-envelope.md) | B | JiuwenSwarm 长推理事件信封触发输出硬限 | longyongliu | [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |

<a id="module-src-corsi-adapters-workers"></a>

## src/corsi/adapters/workers

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261117_2317_worker-readonly-precedence](corsi/B_20261117_2317_worker-readonly-precedence.md) | B | Worker staging 重叠规则遵守 readonly 优先级 | zhangzhongteng | 无独立 D：按用户本次明确确认的 Scope 优先级修复，没有独立 D；现行契约为 S_03。 |
| [B_20261125_1743_shared-context-probe-validation](corsi/B_20261125_1743_shared-context-probe-validation.md) | B | 共享只读任务文件导致Agent不可读与探针提前拒绝 | guoyork | [D-20261125-1157-tree-parallel-exploration](../designs/active/D-20261125-1157-tree-parallel-exploration/design.md) |

<a id="module-src-corsi-adapters-workers-agentic"></a>

## src/corsi/adapters/workers/agentic

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261126_1054_native-agent-token-coverage](rsi-lab/B_20261126_1054_native-agent-token-coverage.md) | B | 通用Agent原生Token用量未进入实验汇总 | guoyork | 无独立 D：修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。 |

<a id="module-src-corsi-adapters-workers-continuous_session"></a>

## src/corsi/adapters/workers/continuous_session

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_0939_continuous-session-recovery](corsi/B_20261116_0939_continuous-session-recovery.md) | B | 连续会话首轮初始化恢复与 ACE 组合修复 | yumotu | 无独立 D：用户授权修复连续会话审查中发现的问题并准备 PR；在既有算子和 Jiuwen Driver 内补齐恢复条件与 ACE 配套元数据，不修改通用调度或新增独立设计审批。 |

<a id="module-src-corsi-agents"></a>

## src/corsi/agents

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261113_1459_ace-unknown-usage-diagnostics](corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261119_1000_harness-resource-category](corsi/B_20261119_1000_harness-resource-category.md) | B | Harness 资源类别授权校验 | zhangzhongteng | 无独立 D：用户确认按后端注册的同名类别核验显式声明。 |
| [B_20261119_2046_codex-merge-compatibility](corsi/B_20261119_2046_codex-merge-compatibility.md) | B | Codex远端合入与本地中性命名及Windows固定资源兼容 | longyongliu | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md)<br>[D-20261119-1507-neutral-runtime-names](../designs/archive/D-20261119-1507-neutral-runtime-names/design.md) |
| [B_20261120_1447_develop-merge-layout](corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [B_20261125_1406_node_source_publication_recovery](corsi/B_20261125_1406_node_source_publication_recovery.md) | B | 修复 Pi 首次安装和 Node 源码产物恢复 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-src-corsi-agents-codex"></a>

## src/corsi/agents/codex

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261119_1607_codex-responses-review](corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261125_1124_werewolf-native-startup-readiness](corsi/B_20261125_1124_werewolf-native-startup-readiness.md) | B | 六人原生启动预检：稳定会话超时与Codex环境 | guoyork | 无独立 D：用户授权启动一轮后的必要预检缺陷修复，无独立设计；保持六人规则、会话隔离、共享4路和30分钟优化限时。 |

<a id="module-src-corsi-agents-jiuwenswarm"></a>

## src/corsi/agents/jiuwenswarm

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261119_1722_jiuwenswarm-stream-timeout](corsi/B_20261119_1722_jiuwenswarm-stream-timeout.md) | B | Jiuwen 原生模型隐藏超时提前结束流式调用 | longyongliu | 无独立 D：明确的C侧局部修复，不新增公开字段或改变公共内核协议。 |

<a id="module-src-corsi-kernel"></a>

## src/corsi/kernel

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261112_1526_rrsi-rejection-and-positive-cost](corsi/B_20261112_1526_rrsi-rejection-and-positive-cost.md) | B | RRSI 拒绝反馈与正成本晋升修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261114_1736_declared-input-resources](corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1431_active-model-cost-policy](corsi/B_20261116_1431_active-model-cost-policy.md) | B | 零次演进时未使用模型使费用上限失效 | zhangzhongteng | [D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261116_1431_interrupted-sandbox-usage](corsi/B_20261116_1431_interrupted-sandbox-usage.md) | B | 容器中断审计恢复与正式用量登记 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md) |
| [B_20261116_1530_rrsi-experience-projection](corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |
| [B_20261117_1543_killpg-exit-race](corsi/B_20261117_1543_killpg-exit-race.md) | B | 并发取消与快速退出之间的进程组清理竞争 | zhangzhongteng | [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md) |
| [B_20261118_1002_remote-experiment-integration](corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261118_1646_execution-cleanup-windows](corsi/B_20261118_1646_execution-cleanup-windows.md) | B | 执行收尾共享截止时间耗尽导致零次进程观测 | longyongliu | 无独立 D：用户明确允许此处最小公共执行层缺陷修复；不新增接口或持久化格式，不改变归属、两次空观测和恢复失败关闭契约。 |
| [B_20261119_1951_evaluation-deadline-broker-recovery](corsi/B_20261119_1951_evaluation-deadline-broker-recovery.md) | B | 评分外围计时误判、进程退出观测与 Broker 清理审计恢复 | longyongliu | 无独立 D：用户明确要求修复已定位的两处公共路径；局部修复既有时限与恢复语义，不新增协议或持久化格式，无独立 D。 |
| [B_20261120_1447_develop-merge-layout](corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |
| [B_20261126_1210_duplicate-scope-inputs](corsi/B_20261126_1210_duplicate-scope-inputs.md) | B | 重复Scope输入展开导致运行文件和内存放大 | guoyork | 无独立 D：修复受管输入的重复编码与生命周期保留，不改变Operator可见Scope或重写旧运行。 |

<a id="module-src-corsi-orchestration"></a>

## src/corsi/orchestration

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261125_0942_develop-integration](corsi/B_20261125_0942_develop-integration.md) | B | Jiuwen诊断修复迁入develop新算子调用链及schema3配置 | longyongliu | 无独立 D：用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。 |

<a id="module-src-corsi-reports"></a>

## src/corsi/reports

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261113_1459_ace-unknown-usage-diagnostics](corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261120_0932_legacy-target-pair-check](corsi/B_20261120_0932_legacy-target-pair-check.md) | B | C 配对校验遗漏已有 SnapshotHarness 兼容别名 | longyongliu | 无独立 D：真实冒烟后核对旧结果复用时发现既有兼容映射接线遗漏；C 侧局部修复，不扩展 Target 等价范围、不改公开协议或 A/B。 |
| [B_20261120_1447_develop-merge-layout](corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |

<a id="module-src-corsi-run"></a>

## src/corsi/run

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261113_1101_final-report-publication](corsi/B_20261113_1101_final-report-publication.md) | B | 实验完成标记先于最终用量报告发布导致配对核验失败 | longyongliu | [D-20261111-1538-corsi-readable-artifacts](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md)<br>[D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261113_1423_ace-reflection-grading](corsi/B_20261113_1423_ace-reflection-grading.md) | B | ACE 多轮反思重答与原题评分身份适配 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md) |
| [B_20261113_1459_ace-unknown-usage-diagnostics](corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md) | B | ACE 未知用量停止归因与安全诊断 | longyongliu | [D-20261112-1950-corsi-yaml-native-methods](../designs/archive/D-20261112-1950-corsi-yaml-native-methods/design.md)<br>[D-20261111-1538-corsi-readable-artifacts](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md) |
| [B_20261114_1736_declared-input-resources](corsi/B_20261114_1736_declared-input-resources.md) | B | doctor 输入文件误报与显式资源声明 | zhangzhongteng | [D-20261114-1123-corsi-doctor](../designs/archive/D-20261114-1123-corsi-doctor/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261117_1934_gepa-final-audit-budget](corsi/B_20261117_1934_gepa-final-audit-budget.md) | B | GEPA 搜索题次预算误阻断最终 Sealed 审计 | longyongliu | [D-20261117-1140-corsi-flashrsi-miniagent-alignment](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) |
| [B_20261117_2210_jiuwenswarm-profile-freeze](corsi/B_20261117_2210_jiuwenswarm-profile-freeze.md) | B | Jiuwen文本策略实现摘要未在Experiment准备前冻结 | longyongliu | [D-20261117-2059-corsi-jiuwenswarm-text-profile](../designs/archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md) |
| [B_20261118_1002_remote-experiment-integration](corsi/B_20261118_1002_remote-experiment-integration.md) | B | 远程术语与并发更新合并到统一实验接入 | longyongliu | 无独立 D：用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。 |
| [B_20261119_1054_task-artifact-archive-replay](corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261120_0932_legacy-target-pair-check](corsi/B_20261120_0932_legacy-target-pair-check.md) | B | C 配对校验遗漏已有 SnapshotHarness 兼容别名 | longyongliu | 无独立 D：真实冒烟后核对旧结果复用时发现既有兼容映射接线遗漏；C 侧局部修复，不扩展 Target 等价范围、不改公开协议或 A/B。 |
| [B_20261125_1504_doctor-fixed-gate](run/B_20261125_1504_doctor-fixed-gate.md) | B | Doctor 组件检查错误拒绝 AHE 固定 Gate | longyongliu | 无独立 D：修复现有预检二次规范化缺陷，不改变用户配置或运行策略。 |

<a id="module-src-corsi-substrate"></a>

## src/corsi/substrate

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_1431_active-model-cost-policy](corsi/B_20261116_1431_active-model-cost-policy.md) | B | 零次演进时未使用模型使费用上限失效 | zhangzhongteng | [D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md)<br>[D-20261105-1541-recipe-assembly](../designs/active/D-20261105-1541-recipe-assembly/design.md) |
| [B_20261119_1054_task-artifact-archive-replay](corsi/B_20261119_1054_task-artifact-archive-replay.md) | B | 单题产物写入重复重放完整归档导致长时文件校验 | longyongliu | 无独立 D：用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。 |
| [B_20261119_1951_evaluation-deadline-broker-recovery](corsi/B_20261119_1951_evaluation-deadline-broker-recovery.md) | B | 评分外围计时误判、进程退出观测与 Broker 清理审计恢复 | longyongliu | 无独立 D：用户明确要求修复已定位的两处公共路径；局部修复既有时限与恢复语义，不新增协议或持久化格式，无独立 D。 |
| [B_20261120_1447_develop-merge-layout](corsi/B_20261120_1447_develop-merge-layout.md) | B | develop根目录与模块拆分后的本地修复迁入 | longyongliu | 无独立 D：用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。 |

<a id="module-src-corsi-substrate-sandbox"></a>

## src/corsi/substrate/sandbox

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261116_1431_interrupted-sandbox-usage](corsi/B_20261116_1431_interrupted-sandbox-usage.md) | B | 容器中断审计恢复与正式用量登记 | zhangzhongteng | [D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md)<br>[D-20261105-1420-call-metering](../designs/archive/D-20261105-1420-call-metering/design.md) |
| [B_20261119_1607_codex-responses-review](corsi/B_20261119_1607_codex-responses-review.md) | B | Codex 搜索权限与网关失败策略修复 | gxh_1995 | [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md) |
| [B_20261125_1406_node_source_publication_recovery](corsi/B_20261125_1406_node_source_publication_recovery.md) | B | 修复 Pi 首次安装和 Node 源码产物恢复 | zhangzhongteng | [D-20261125-1040-official-harness-integration](../designs/active/D-20261125-1040-official-harness-integration/design.md) |

<a id="module-tests"></a>

## tests

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261112_1554_rrsi-structured-diagnosis](corsi/B_20261112_1554_rrsi-structured-diagnosis.md) | B | RRSI 结构化诊断兼容与高阶组合修复 | yumotu | 无独立 D：设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。 |
| [B_20261116_0939_continuous-session-recovery](corsi/B_20261116_0939_continuous-session-recovery.md) | B | 连续会话首轮初始化恢复与 ACE 组合修复 | yumotu | 无独立 D：用户授权修复连续会话审查中发现的问题并准备 PR；在既有算子和 Jiuwen Driver 内补齐恢复条件与 ACE 配套元数据，不修改通用调度或新增独立设计审批。 |
| [B_20261116_1007_rrsi-initialization-and-input-boundaries](corsi/B_20261116_1007_rrsi-initialization-and-input-boundaries.md) | B | RRSI 初始化身份与可见输入边界修复 | yumotu | 无独立 D：对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。 |
| [B_20261116_1530_rrsi-experience-projection](corsi/B_20261116_1530_rrsi-experience-projection.md) | B | RRSI 轮决议与平台经验投递修复 | yumotu | 无独立 D：保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。 |

<a id="module-tests-integration-experiments"></a>

## tests/integration/experiments

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261120_1632_container-acceptance-fixture-budget](corsi/B_20261120_1632_container-acceptance-fixture-budget.md) | B | 容器验收的数据缓存与配对预算未对齐 | longyongliu | 无独立 D：已授权容器验收中的测试环境及单项测试配置修正，不改生产契约、算子或Broker守卫，无独立设计。 |
| [B_20261126_1947_offline_miniagent_worker](corsi/B_20261126_1947_offline_miniagent_worker.md) | B | 离线演进测试显式选择本机 MiniAgent Worker | zhangzhongteng | 无独立 D：通过已有公开配置恢复离线实验夹具的运行环境。 |

<a id="module-tests-integration-sandbox"></a>

## tests/integration/sandbox

| ID / 文档 | 类型 | 标题 | 作者 | 关联 D |
|---|---|---|---|---|
| [B_20261120_1632_container-acceptance-fixture-budget](corsi/B_20261120_1632_container-acceptance-fixture-budget.md) | B | 容器验收的数据缓存与配对预算未对齐 | longyongliu | 无独立 D：已授权容器验收中的测试环境及单项测试配置修正，不改生产契约、算子或Broker守卫，无独立设计。 |
