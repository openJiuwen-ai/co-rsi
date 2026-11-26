---
id: D-20261110-1623-corsi-multi-resource-evolution
title: Benchmark 多资源演进接入方案
slug: corsi-multi-resource-evolution
type: D
status: superseded
stage: archive
approved-date: '2026-11-10'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- 用户
created: '2026-11-10'
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/agents
- src/corsi/run
- library/operators
tags:
- co-rsi
- benchmark
- evolution
- skillopt
- multi-resource
scope: 复用公共 Runner 的资源权限配置、Skill 快更新、联合演进、冻结迁移及报告；YAML组件声明及隔离的工具、代码与受限配置演进
related:
- D-20261105-1420-basic-operators
- D-20261105-1541-recipe-assembly
- D-20261106-1015-corsi-agent-integration
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1945-corsi-flashrsi-baselines
- D-20261116-1028-evolution-orchestrator
files: []
archived-date: '2026-11-23'
---

# Benchmark 多资源演进接入方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 组件资源声明、权限及候选交接。[发现、准备与资源声明](../../active/D-20261106-1015-corsi-agent-integration/design.md#发现准备与资源声明)
- Prompt/Skill 策略与候选选择。[原生方法与交付](../../active/D-20261116-1028-evolution-orchestrator/design.md#原生方法与交付)
- 组件与方法配置装配。[从方法和数据组合到冻结 Recipe](../../active/D-20261105-1541-recipe-assembly/design.md#从方法和数据组合到冻结-recipe)

## 1. 设计定位与确认边界

目标是让相同 benchmark 入口支持按资源选择演进，而不是建设只能修改 Prompt 或 Skill 的专用系统。单类与联合演进复用 A 的六步算子、候选、快照、权限、Gate、计量和最终 Sealed。

最初确认的开发范围为：资源权限配置、SkillOpt 快速更新子集、Prompt 与 Skill 联合演进、这两类资源的冻结迁移和自动报告。2026-11-10后续确认扩展见本节：工具实现、工具定义、Agent 配置和运行代码纳入组件YAML控制；分阶段切换仍属后续能力。新增范围须完成对应隔离和契约验证后开放，不能仅增加一个配置值就宣称支持。

用户于2026-11-10明确确认本方案，批准进入开发及离线验证，未授权付费演进。管理状态以frontmatter为准；批准不等于效果验收。实际实施与验证续写项目C记录，不增加第二份日常使用说明。

### 2026-11-10：组件YAML与可执行资源扩展确认

用户要求参考FlashRSI的组织方式以YAML控制资源，并在两层YAML、工具实现与定义、受限Agent配置和代码的具体方案后明确回复“同意，开始执行吧”。本修订部分替代原“工具/代码待后续设计”的范围决定；既有Prompt/Skill实验及其历史结果保持原适用条件。用户此前已解除费用预算并授权自主推进；先离线验证，再小规模真实冒烟，仍不运行FlashRSI付费实验、不自动提交。

目标方案：

- Agent组件YAML沿用FlashRSI的code/skill/prompt/tool/config及路径组织。实验以agent.components_file引用；解析成冻结的agent.components映射，记录源文件哈希，恢复不依赖原文件。允许自定义组件名，路径限Agent资源目录，拒绝重叠及越界。components.yaml自身始终受保护，候选不能重新授权。
- evolution.editable_components/observable_components选择权限；bounded_patch可选modules映射模块名到具体文件，实际可编辑范围是模块文件并集，且必须属于可编辑组件。不实现ModularRSI算法，只参考其模块文件组织；SkillOpt fast仍只改Skill。
- 组件权限编译为A现有Surface，保留候选、完整Diff、Guardrail、Gate与选择机制。code包括runtime、middleware、sub_agents，tool包括实现及JSON定义。候选agent.yaml只允许prompts/tools/skills/middlewares/sub_agents资源选择；模型、凭据、调用预算、超时、出口及评分不属于候选配置。
- 开放可执行资源必须使用无挂载Task容器、内部网络及独立模型网关。真实模型凭据仅在网关，不交给候选；网关固定模型、每请求输出上限、reasoning和单响应协议，独立限制每题请求次数（Task max_turns），不提供CONNECT或任意URL转发。网关账本由控制器经Docker读取，替代候选自报计量；过滤、未知用量、非法出口请求或超额均明确失败，不接受候选伪造成功。
- Guardrail仅解析资源声明、工具定义和已有Python语法检查，不导入候选代码；实际加载与执行在Task容器验证。最终仍仅选中版本Sealed；冻结迁移和报告按同一冻结组件映射识别多种资源及增删文件。
- 旧基线保持旧出口实现，新增真实对比须使用同样网关配置的零演进基线，保持初始资源、Task模型、成员和评分一致；历史未演进分数不能代替新配对基线。

验收：YAML继承/冻结/恢复与自定义组件生效；越界、重叠、配置注入和自提权在模型调用前或候选阶段拒绝；工具实现、定义、配置、运行代码的改变能通过实际Task入口被加载；公共Runner可完成候选选择和仅选中Sealed及冻结迁移；候选伪报用量、改模型/输出预算、额外请求及过滤不能绕过外部网关；预算失败不跳过题目；离线通过后SearchQA小批真实冒烟，报告分开记录演进和Sealed成本，不宣称复现主表或实现完整ModularRSI。

### 2026-11-10：复用A组件诊断/定向修改确认

用户明确不扩大数据集，要求优先使用A现有多资源算法，并在“接入structured_rca_diagnoser与targeted_component_mutator，Train/Gate/Sealed各4题、最多3次候选，保持Gate”方案后回复“同意，开始执行”。本次是既有多资源入口的算法装配扩展，不以完整移植ModularRSI作为前置，也不改变A的公共接口或算法实现。

新增component_rca策略：由C侧薄适配调用A的StructuredRCADiagnoser和TargetedComponentMutator。组件声明及模块路径仍由现有YAML控制；modules存在时以具体路径组作为诊断组件（可声明待创建文件），否则在每个父本的可见文件中展开可编辑组件glob。诊断与修改使用相同父本、相同展开规则并记录实际映射，A的引用和目标路径验证继续生效。无可执行findings返回no_change，不为此制造修改。

原生Worker通过既有绑定计量能力调用，C侧只转换聚合返回值到A需要的content文本；错误、过滤及用量不完整必须先失败，完整Worker请求/响应仍归档。只投影当前父本Train，限制证据文本，既有公共完整Train事实不变；修改阶段不传Gate结果或历史原因。本次不接入Pareto/TrainProbe等其他高阶算子，保留原Select/Rollout/ResourceGuard/AgentGate。

定向修改先作用于受限内存候选代理，复用A的operations解析及应用，完整校验编辑条数、路径、Agent资源配置及操作合法性后才写回真实CandidateWorkspace；最终Diff、Guardrail和晋升仍由A控制。允许新增的文件须列入modules具体路径，不将A的定向策略描述为任意glob新建。

验收包括：公开YAML冻结装配、glob展开/新文件显式声明、A真实类调用、原生协议错误与预算、空诊断无修改、整批越界/超额/配置拒绝、至少三次候选的选择/晋升或拒绝/恢复、Worker无Gate/Sealed输入及只选中版本Sealed。离线通过后只运行SearchQA 4/4/4零演进配对基线与3次候选小实验；不调整Gate门槛、不挑选或跳过题目，不承诺收益。

这是新的资源演进接入决定，局部扩展 D-20261106-1015-corsi-agent-integration 的“仅已有 Prompt”范围。旧 Prompt 实验、独立评测、隔离和计量要求继续有效；不整体替代旧设计，不修改总体规划或 figures。当前 spec 在实现前保持现状。

## 2. 当前事实与依据

### 2.1 CO-RSI

分析起点为 co-rsi-architecture / ad1e03346419f553f1716d0daf7e186beba323b7，工作区干净。设计资料提供意图，以下源码才是当前行为依据。

| 代码/规约 | 当前已实现行为 | 本次目标变化 |
| --- | --- | --- |
| kernel/runtime.py；S_01、S_07、S_08 | Gate根基线；Select→Train Rollout→Diagnose→Mutate→Guardrail→Gate；从合法版本选最终版本 | 复用，不增加外部搜索循环 |
| substrate/snapshot_store.py、surface_guard.py；S_02、S_03 | 受管文件快照；候选可新增/写入/删除；实际Diff整批检查；Protected优先，其次Observable、Editable | 复用，用配置确定资源路径 |
| scenarios/harness.py::_recipe | Editable只有prompts/system.md，skills/**只读 | 增加显式、受限的资源选择 |
| adapters/operators/native_agent.py | Diagnose/Mutate硬编码已有Prompt；NativeMutate拒绝增删文件 | 保留旧实现，另装配通用文本编辑或Skill算子 |
| adapters/native_agent_client.py | ask可用；edit仍限定prompts/system.md | 新路径只用ask，不放宽旧edit权限 |
| scenarios/experiment.py | flashrsi-searchqa-initial强制max_attempts=0；transfer_from仅复制系统Prompt | 保留基线约束；新演进配置和显式多资源迁移 |
| agents/miniagent/__init__.py | 参考初始profile装配原始shell、空学习Skill及工作区文件工具 | 演进profile使用同一资源装配，初始字节相同 |
| adapters/operators/agent_gate.py | 完整评分/用量；严格正确率提升；已解题保持率；Token比率 | 本次沿用，明确不同于原SkillOpt |
| substrate/llm_meter.py、external_agent_meter.py | 调用开始前检查已知用量，软预算；未知外部用量阻止继续Worker调用 | 如实报告，不宣称硬费用上限 |
| scenarios/experiment_run.py、experiment_output.py | Linux正式执行、冻结配置、公共RunSession、报告；正常结束后显式audit-final | 复用；补充资源与分项成本阅读视图 |

S_10及实际执行器不提供通用OS文件系统沙箱。Surface不等于阻止进程读取宿主其他目录。当前Task容器不挂载数据或答案；带原始shell的Task仅有模型出口。新Worker采用无工具文本ask，不向其提供挂载、文件工具、运行目录或Gate/Sealed读取能力。

现有 local_runs/20261110-flashrsi-native-aligned/README.md 实际存在，记载六项各8题未演进结果；SearchQA为75% Hard、91.67% F1。该入口是历史实验事实，不替代开发前对底层manifest、快照、模型与评分摘要的复核。本设计阶段未重新执行这些评测或测试。

### 2.2 FlashRSI真实链路

本地参考提交为4c7f6327fdec7ce09150a1b2958f8051a9653e4a，检查时参考工作区干净。来源均为本地文件，不推断远端最新状态。

| 来源 | 可确认内容 |
| --- | --- |
| examples/searchqa_deepseek/miniagent.yaml | Target与Worker模型、预算；SkillOpt全量参数 |
| scripts/run_searchqa_experiment.py | smoke/pilot/full；full成员400/200/1400；选择结束后initial-test和final-test配对评估 |
| scripts/_searchqa_experiment_support.py::create_seed | 复制完整harness，安装INITIAL_SKILL；独立Hard/F1评分 |
| flashrsi/algorithms/skillopt/__init__.py | Train批次、成功/失败反思、合并、裁剪、慢更新、dev严格提升 |
| flashrsi/algorithms/skillopt/_patch.py | append/insert_after/replace/delete文本编辑；只有append可新建Skill；快更新不能改SLOW_UPDATE区域 |
| flashrsi/core/algorithm.py | 算法scope与Target组件声明共同决定读写权限 |
| flashrsi/agents/miniagent/components.yaml | code、skill、prompt、tool、config资源映射 |
| flashrsi/agents/miniagent/runtime/workspace.py | 配置中的平铺main Skill拼入系统指令；目录Skill自动发现并按需read_skill |
| flashrsi/runner.py | 通用入口在演进后只评估最终test；区别于专用脚本的双版本test |

SkillOpt只观察和演进skill；OPRO只演进prompt。ModularRSI的全组件scope允许其算法约束内的Target已声明资源，不能据此给SkillOpt开放代码和工具。

主表可确认的是多个算法、四个源任务及冻结迁移关系：SearchQA→NQ/TriviaQA，HotpotQA→MuSiQue；AIME不在该总体表中。专用SearchQA配置不能证明所有主表单元格使用相同预算。quick-start examples/searchqa_skillopt.yaml 明确为小实验（3轮、4096、一次更新），也不能替代专用配置。scripts/plot_readme_results.py只重绘README数值，无法证明主表运行配置、成本或快照来源。

### 2.3 参数对齐

FlashRSI列指上述专用SearchQA实验，非整张主表。

| 项 | FlashRSI | CO-RSI当前 | 本次拟采用/差异 |
| --- | --- | --- | --- |
| 算法 | SkillOpt快慢更新 | 比较配置无演进；普通配置Native诊断与编辑 | skillopt_fast子集；联合资源另用bounded_patch，均不标为完整SkillOpt |
| 次数 | 4epoch，40快批次，最多另有3慢更新 | 比较配置0次 | 首轮1次attempt；后续可显式增加次数 |
| Train/反思/合并批次 | 40/8/8 | 普通Rollout抽样8，无分组反思与合并 | 首轮4/4/8；批次差异记录 |
| 编辑预算 | 最终补丁≤4项 | 无等价通用条数限制 | 两类新策略均显式≤4项 |
| 慢更新/meta | 开启；比较Train样本20；第二epoch末起 | 无 | 本次不实现；不以增加attempt模拟epoch |
| Target | deepseek-v4-flash；16384、10轮、high、300秒 | 对齐预算，实际为DeepSeek-V4.1-Flash-1017 | 同当前任务模型，保留模型差异 |
| Worker | deepseek-v4-pro；32768、high、600秒；独立文本LLM | 普通配置4096、240秒，同模型环境变量 | 独立model_env；首轮拟用已授权替代模型，32768、high、600秒；无工具、max_turns=1 |
| 初始资源 | stock Prompt、空学习Skill、原始shell与文件工具 | native-aligned资源存在 | 源码级复用初始装配，双方资源摘要一致 |
| 修改范围 | skills/** | prompts/system.md | Skill实验只改Skill；联合实验显式改两类 |
| Gate | dev严格提升，同分不接纳 | 另有保持率1、Token比≤2与完整性要求 | 沿用A策略，记录算法差异 |
| 最终评测 | 选择后固定test；专用入口评初始/最终 | 固定Sealed，可独立基线 | 相同成员、评分和模型；演进侧只评selected_version |

## 3. 关键决策与替代方案

选择通过实验YAML编译现有Recipe的surface和operators。算法只负责反思、编辑提议及策略，不持有晋升状态；底座拥有Diff、候选、正式分数与选择事实。初始资源与演进权限分开，避免为了允许演进改动起始Prompt或工具。

首轮开放Skill，下一组离线验收覆盖Prompt+Skill联合演进。同一候选修改两个组件后，只形成一份快照、一份Gate决策，不分别挑选两个最优文件再拼接。联合修改不保证比单类好，效果须用配对实验测量。

| 候选 | 处理及理由 | 重新评估条件 |
| --- | --- | --- |
| 只扩展现有NativeMutate为Skill | 不采用：文件编辑权限和指令多处硬编码，不能表达反思合并，也不利于保留旧行为 | 原生Agent Worker确有工具需求且完成隔离验证 |
| 直接移植FlashRSI.evolve外循环 | 不采用：重复候选、评估、选择和恢复权威 | 无，本任务复用A内核 |
| 一次开放全部资源 | 暂缓：代码与配置可能改变预算、网络、评分协议；Task隔离并不证明任意runtime安全 | 各资源级别契约与隔离验收完成 |
| 首次实现完整SkillOpt快慢更新 | 暂缓：跨epoch父本比较、meta状态及恢复需要A额外受控历史与调度设计 | 快更新链路验收，另行确认公共契约影响 |
| 直接使用simple_hillclimb_gate对齐参考 | 本次不采用：同分接受，且不包含现有Agent严格约束 | 新增明确的实验选择策略并经确认 |

## 4. 总体链路与责任

```mermaid
flowchart LR
  Y[YAML资源和策略配置] --> P[prepare编译Recipe]
  P --> R[A公共Runner]
  R --> T[仅Train执行及反馈]
  T --> D[文本Worker反思]
  D --> M[合并或受限编辑]
  M --> C[CandidateWorkspace与实际Diff]
  C --> G[Guardrail与正式Gate]
  G --> V[合法版本及最终选择]
  V --> S[选中版本Sealed]
  V --> X[显式资源冻结迁移]
  R --> A[公共账本与自动报告]
```

箭头表示配置、结果或受控能力的交接；Gate逐题结果只给Gate策略，不给文本Worker。Sealed结果只面向使用方，绝不返回搜索输入。

### 4.1 配置草案与资源权限

在schema_version=1下增加可选evolution映射；旧配置缺省保持旧Prompt行为。新evolution必须显式给出strategy、editable_components和observable_components，未知字段/资源/策略拒绝。配置冻结、摘要、恢复身份沿用当前机制。

```yaml
evolution:
  strategy: skillopt_fast
  editable_components: [skill]
  observable_components: []
  edit_budget: 4
  reflection_minibatch_size: 4
  merge_batch_size: 8
  success_threshold: 0.0
  max_evidence_chars: 30000
```

strategy为skillopt_fast或bounded_patch。前者要求Editable恰为skill，不额外暴露Prompt，避免悄然改变参考方法观察范围；后者允许prompt、skill任意非空组合。bounded_patch仅接受edit_budget、max_evidence_chars和objective；反思参数仅限skillopt_fast，混用即拒绝。显式operators中与evolution不一致的diagnose/mutate绑定在prepare前拒绝，不能以算子覆盖绕开策略。其余四步继续使用已有装配。

资源映射由harness注册的固定白名单解析，不能信任候选中的components.yaml授权自身。首轮prompt映射prompts/system.md，skill映射skills/**；extract Prompt继续不开放。Editable/Observable组件必须互斥；保护规则永远覆盖授权。旧profile的Protected规则保留。

工具、tool_descriptions、agent.yaml、runtime、middleware、sub_agents、components.yaml本次均不可编辑；未获Observable授权的内容不进入Worker。路径穿越、符号链接、别名、二进制编辑沿用现有拒绝机制。skills/**可新增UTF-8 Skill，包括目录Skill；必须验证实际发现/装载，不能只验证文件存在。未知或不受支持的资源类别明确报错。

参考基线profile继续强制零演进。新增演进profile复用完全相同的资源装配函数，仅解除新profile的零演进要求并强制Task容器、文件工具与模型专用网络条件；不复制另一份初始资源。报告单独记录资源profile和内容摘要，以内容证明基线一致。

### 4.2 关键扩展点（目标设计，尚未实现）

| 位置/符号 | 变化 | 责任与接口 |
| --- | --- | --- |
| scenarios.experiment.load_experiment(path) | 修改现有内部函数 | 校验evolution、transfer_resources及冲突；返回当前resolved结构 |
| scenarios.harness._recipe(...) | 修改现有内部函数 | 将资源白名单编译为现有SurfaceSpec；装配策略 |
| 新SkillFastDiagnose(DiagnoseOperator) | 新内部策略类 | diagnose(parent, rollout, ctx)→DiagnosisReport；仅Train分组反思，JSON摘要携带提议 |
| 新SkillFastMutate(MutateOperator) | 新内部策略类 | mutate(candidate, diagnosis, ctx)→None；合并、裁剪、校验并写受限候选 |
| 新BoundedPatchMutate(MutateOperator) | 新内部策略类 | 相同mutate契约；复用parse_operations/apply_operations等现有文本机制，增加编辑数限制 |
| library/diagnose/raw_passthrough.py | 复用 | 联合策略保留Train证据，不调用旧Prompt专用诊断 |
| adapters.native_agent_client.NativeAgentClient.invoke | 复用ask | 文本JSON协议；每次调用均经ctx.model.invoke绑定计量；旧edit范围不变 |
| scenarios.experiment._transfer_prompt | 保留旧路径 | 旧transfer_from仍仅迁移Prompt；新分支做显式资源迁移 |
| scenarios.experiment_output | 扩展生成视图 | 从正式归档投影资源差异、算法差异、成本和失败；不成为事实权威 |

沿用S_01方法参数和返回类型，不增加frozen字段。DiagnosisReport.summary_markdown携带内部带schema标识的JSON；findings保留已有默认，不把自由文本提议伪装为正式契约。算子内部辅助函数和文件名在开发中确定，不要求新建通用工作流引擎。

### 4.3 SkillOpt快速子集

一次attempt只对应一次Train批次。首轮Train全集4题，使用现有full_or_random_sampler；多attempt继续使用现有稳定种子的独立抽样，不宣称等价于FlashRSI按epoch遍历。完整epoch采样和慢更新不属于本次。

Diagnose核对parent、split=train和任务关联，只从公开Train输出、状态与评分构造证据，排除私有判分产物和Gate/Sealed内容。按任务既定顺序每reflection_minibatch_size分组；finished且主指标>success_threshold为成功，其余进入失败组。缺失评分不能被当成成功。分别经ask生成提议，保留来源、输入、响应及截断说明；完整原始证据仍在Archive。

Mutate先分别按merge_batch_size递归合并成功/失败提议，再合并两类；超过edit_budget时请求排序裁剪。只有存在至少两份待合并提议时调用合并；无提议不调用模型。每个ask独立计量。对4题/单反思小批次，最多两次反思、一次两类合并和一次裁剪，共4次Worker逻辑请求，不含明确配置的服务重试。

补丁采用参考append/insert_after/replace/delete语义，delete为删除唯一匹配文本。拒绝不平衡慢更新标记、快更新修改SLOW_UPDATE区域、非Skill路径和编辑超限。先在内存对整批可见文本应用全部操作，成功后才经CandidateWorkspace.write_bytes写回；框架再次计算Diff及权限，失败不提交候选。append新文件须获skills/**授权。此子集不声称已实现慢更新或跨epoch元技能。

### 4.4 Prompt与Skill联合策略

bounded_patch使用Train透传诊断和一次模型JSON operations，支持现有replace/write/delete文件操作，操作总数≤edit_budget。不要把其文件delete与SkillOpt的文本delete混用。整批解析、范围和编辑数校验后应用；部分失败丢弃候选。允许同一候选修改Prompt与Skill，但不允许模型修改权限、工具、Task模型或执行预算。

该策略使用通用文件机制，算法名和报告与skillopt_fast分开。对工具、配置、运行代码的未来支持优先复用此机制；是否能执行和可接纳仍需对应Guardrail及隔离，不由编辑器决定。

### 4.5 Gate、终态与最终评测

现有AgentGate继续拥有正式逐题结果，要求严格正确率改善、已解题保持率≥1、Token比≤2，并拒绝评分失败或用量不完整的晋升。Select及最终选择沿用合法版本集合和主指标排序。同分不晋升，因此不会凭模型自评选择版本。

内核run reason继续使用现有attempt_limit、budget_exhausted、deadline、cancelled、baseline_failed等机制；attempt内保留promoted/rejected/no_change/failed。报告同时给出run终态和每次attempt终态：attempt_limit不代表演进成功。无效补丁记录失败类别，空提议记录no_change；模型内容过滤、输出长度耗尽、未知用量、提交错误分别报告，不能归为正常拒绝以隐藏故障。

模型过滤或超时的评测项按固定规则计零，保留计划全分母；不换题、不跳过、不静默重试。预算/截止/取消导致未开始的题保留对应状态。失败attempt不产生可选候选。已晋升父本保留，但预算停止不自动冒充正常完成并运行Sealed。只有公共入口满足正常完成条件并明确请求audit-final时，才对selected_version调用既有审计；不对被拒候选评Sealed。无改善时selected_version可以仍是根版本，报告明确说明。

恢复沿用当前阶段journal和持久化用量。新策略含多次ask，整体标记retry_safe=False；阶段提交前中断不从第一条模型请求自动重跑。已记录远端调用但未取得完整结果时按未知用量/阶段失败停止，不虚构子请求级恰好一次恢复。正常已提交阶段和审计恢复不得重复模型调用。

### 4.6 冻结迁移与比较

旧transfer_from字符串保持Prompt-only语义，新增可选transfer_resources组件列表；本次仅允许prompt、skill显式非空子集，缺省仍为prompt。禁止将仅Skill演进的结果通过旧Prompt-only路径报告为完整迁移。读取源配置/策略与实际选中差异，发现被遗漏的已演进组件时拒绝或要求明确新资源列表，不能静默丢失Skill。

仅允许正常完成、可读、有selected_version的源run。源run身份、选中快照、固定harness/运行依赖、资源清单及每个文件摘要进入provenance；源Sealed分数不用于挑选迁移版本。目标保留自己的数据和私有评分。对迁移组件先移除目标初始对应文件，再按源快照整体覆盖，保证源版本中的删除不会被目标种子复活；未选择的组件必须与固定目标初始资源一致，否则拒绝。

迁移后max_attempts=0；使用同一Task模型、执行预算和评分协议，只运行目标的冻结Sealed。源域基线和演进在相同Sealed成员上配对；NQ/TriviaQA只接受SearchQA选中资源，MuSiQue后续接受HotpotQA选中资源，不在迁移任务上继续训练。AIME后续作为独立源实验，不映射为主表同一列。

### 4.7 未来开放矩阵

| 资源/模式 | 当前接入 | 本次设计承诺 | 后续开放所需证据 |
| --- | --- | --- | --- |
| 系统Prompt | 已支持已有文件编辑 | 保留；可与Skill联合 | 同等评测和成本证据 |
| Skill | 只读 | 编辑/新增、快更新、冻结迁移 | 独立与联合实际效果分别测量 |
| 工具定义/工具实现 | 不开放 | 保持拒绝 | schema与实现一致、导入/执行、网络与权限不扩大；Task隔离回归 |
| Agent配置 | 不开放 | 保持拒绝 | 字段白名单；模型/密钥/预算/网络外置不可变；配置引用完整性 |
| runtime/middleware/sub_agents | 不开放 | 保持拒绝 | 监督/代理/计量可信边界位于候选外；不可绕过隔离或执行限制 |
| 联合演进 | Prompt单类 | Prompt+Skill原子候选 | 跨组件收益与成本实验，不保证正向 |
| 分阶段演进 | 当前Recipe为固定Surface | 本次不做动态切换 | A确认阶段计划、父本继承、基线、恢复、资源迁移和预算契约；另行设计 |
| SkillOpt慢更新/meta | 未实现 | 本次不实现 | A提供受控跨epoch比较/历史状态，且不泄漏Gate/Sealed |

## 5. 首轮最小实验与费用边界

首轮SearchQA为4/4/8、seed42、一次attempt、一次测量；Task使用DeepSeek-V4.1-Flash-1017，16384单次输出、high、10轮、300秒，原始shell、初始空学习Skill、工作区文件工具、仅模型出口。Worker独立环境变量配置，拟同一替代模型，32768、high、600秒、max_turns=1、无工具；不探测未获权限的参考模型。

按根Gate4+Train4+候选Gate4+最终Sealed8，最多20次逻辑任务执行；最多4次Worker逻辑请求。10轮和16384是Task单次调用约束，不是每题Token总上限或20次API请求保证。底层重试、失败调用必须计量；沿用参考Task的llm_max_retries=1，并在报告列明实际请求数。

总Token软停止拟500000，总时间拟3600秒；stage_timeout拟900秒，给单次600秒Worker和600秒以内的受管阶段留下监督余量。多请求合并仍受900秒阶段截止，不保证最坏情况下全部完成，不因超时静默延长。首轮不启用评测项恢复或阶段自动重试。

费用目标为人民币20元以内，但当前config/model_prices.yaml无实际渠道价格，且现有计量不预留最大输入/输出及重试消耗。因此这不是已实现的硬上限，未确定价格和限额方式时禁止付费启动。不得从“50万Token”推导具体金额，也不得用模型公开标价替代用户实际渠道费率。可接受的付费前提为可核验的服务端硬限额；若仅能使用框架软停止，应先确定最大越界风险并由用户单独确认，不能在本设计中默认为同意。

基线复用前核对现有SearchQA八题manifest、Task模型、初始资源、评分及执行预算；Gate从2增到4不应改变已固定Sealed成员，须用实际manifest证明。若不匹配，重新准备相同成员的独立未演进基线，额外8次Task评估成本另批，不默认为本轮20次之内。

正式归档拥有原始usage。报告按Worker反思/编辑、Train、Gate、最终Sealed分别汇总；baseline Sealed为独立比较成本。unknown、缺价、重试、缓存口径全部保留，不能将未知记为免费。既有59次/248946 Token是六项历史评测总数，不能当作本轮费用估算。

## 6. 实施影响与兼容

开发前进入jw-dev；本次仍停留设计阶段。实施按以下顺序形成可独立评审单元：

1. 配置和资源映射：扩展实验schema并保持旧行为；同源初始装配；新演进profile；无模型prepare拒绝非法组合。
2. 策略：Skill反思/合并/裁剪与受限补丁；联合文本编辑；复用A权限、选择与计量，不修改kernel/frozen公共接口。
3. 迁移和报告：完整迁移所选资源、身份核验、成本分项及失败阅读视图；保留旧Prompt-only接口。
4. 离线验证通过后形成最小真实冒烟配置，满足费用前提并获得真实运行授权后才启动；扩大实验再次确认。

本次拟同步S_08算子、S_12统一CLI/实验入口及S_15组件接入规约；S_01/S_02/S_03/S_05/S_06/S_07/S_10/S_11不预设改变不变量。开发若发现必须改变A的公共契约，应停止相关实现、说明影响并确认，不能借此设计默许动态阶段或新状态API。

旧YAML、旧快照、已冻结实验与恢复身份保持原语义；旧run不原地升级。新增配置采用新输出目录。README集中使用及扩展方法；C_开发与验证记录.md续写执行、详细测试与复现命令，不改总体规划、受保护文件和figures。无自动提交或推送。

继续使用现有pyproject.toml、uv.lock与正式Linux/Docker环境；无新增依赖方案，禁止另建付费调度器。目标命令沿用experiment run --config <新YAML> --output <新目录> --audit-final，一次命令一个实验；此处参数形式为设计目标，实际新YAML尚不存在。

## 7. 验证设计与通过条件

以下均为开发后的验收计划，不表示已执行或已通过。

| 场景 | 可观察通过条件 |
| --- | --- |
| 旧配置回归 | 原Prompt演进和native未演进配置语义、初始资源及独立评分保持；native基线仍拒绝演进 |
| Skill实际生效 | 本地受控模型的真实Task请求包含修改后的main Skill；新目录Skill可发现且read_skill读取受控内容；非Skill资源字节不变 |
| 联合候选 | 同一次修改Prompt+Skill，只有一个候选与Gate决策；若其中一项失败则无快照提交 |
| Worker数据边界 | Gate/Sealed题面、答案、逐题反馈注入唯一标记；所有Worker请求及受控工具能力中均不存在标记，不传运行目录/私有产物 |
| 权限边界 | 修改工具、定义、配置、runtime、components、越界路径、别名均在模型前配置拒绝或候选提交拒绝；父本不变 |
| 快更新协议 | 成功/失败分组、递归合并、failure_first合并、排序索引、编辑预算、唯一匹配及保护区与参考实现做离线差分；无远端请求 |
| 失败透明 | 无效JSON、超长空输出、内容过滤、模型错误、补丁部分失败、用量未知均保留对应记录；空提议单独no_change |
| Gate/最终选择 | 构造晋升与拒绝链路；最终只审计合法selected_version；Sealed不改变选择；同分不晋升 |
| 固定分母 | 过滤、错误、超时、未开始项不换题；汇总使用全部计划成员，失败数量与原因可见 |
| 恢复 | 已提交阶段和审计无重复模型调用/计量；中断多请求阶段不自动整段重跑；未知用量不继续消费 |
| 冻结迁移 | 源Skill增改删完整迁移，固定工具/runtime不变；成员与协议摘要可核验；旧Prompt-only遗漏已演进Skill时不能报告完整迁移 |
| 成本 | Worker/Train/Gate/Sealed加总对应正式账本，不重复aggregate与底层detail；价格未知明确；软限额不宣称硬限额 |
| 真正入口 | 新YAML→prepare→公共RunSession→报告；安装包/Docker环境内可运行，不只直接调用新算子类 |
| 真实冒烟 | 满足费用与授权后，只跑SearchQA最小实验；保留无改善/拒绝，核查实际资源Diff、模型与评分、容器退出清理 |

不运行格式化或静态检查。先运行与变更相关的离线行为测试，再进行费用受限真实冒烟；不直接全量跑六项，不运行FlashRSI付费实验。

## 8. 风险、待决问题与交接

多资源可编辑性不代表质量收益。本方案首先证明链路、权限和可比性；8题Sealed无法证明统计稳定改善。Task与Worker均存在参考模型差异，必须报告；A严格Gate也是算法差异。

本次明确不实现完整SkillOpt的epoch/slow/meta，也不开放工具、配置、runtime或动态Surface。它们有可复用底座，但尚缺对应接入与安全证据。要实现完整参考算法，不能仅将max_attempts设为40或将meta文本保存在进程内。

待用户确认本设计范围和取舍：本次交付Skill快更新、Prompt+Skill联合、显式资源迁移，保留A严格Gate；后续开放级别分别验收。费用渠道价格与硬限额方式只阻塞真实调用，不阻塞离线开发。若用户希望本次直接交付工具或完整慢更新，需要扩展本设计并明确A公共契约影响。

### 2026-11-10 设计形成记录

用户同意进入多资源演进正式设计，授权的是设计阶段。文档基于当前源码与测试入口进行作者自查，补充了原生edit仍限Prompt、迁移仅Prompt、阶段内多次请求恢复限制和软预算边界；未进行独立评审，未记录用户批准，无运行收益或测试通过结论。

确认后交jw-dev，引用本设计完整标识，按第6节实施和第7节验收。实际代码、偏差、验证与复现只进入既定开发记录及按jw-dev要求维护的正式资产，设计管理字段和确认记录按生命周期更新。

### 2026-11-10 用户确认

用户明确回复“确认”，批准本方案并进入jw-dev开发与离线验证。付费冒烟仍受第5节费用前提及独立运行确认约束。

## 2026-11-12 Train epoch 遍历替换确认

用户明确要求：“把逻辑修改为让现有的Train 至少完整覆盖一次，epoch也可以调整，也就是对齐FlashRSI的逻辑，现在的逻辑不用保留了，直接修改替换掉”。据此确认替换正式实验中的独立随机抽样，而非新增可选旧模式。

采用 training.num_epochs（默认1）和 training.batch_size（默认8）；每个epoch使用benchmark.seed+epoch打乱Train，再按顺序切批，尾批不丢弃。次数为num_epochs*ceil(train_count/batch_size)，装配为原Runner的max_attempts；baseline/transfer显式0仍禁用演进。拒绝与派生次数不一致的显式非零上限。每批用当时选中的父本重新执行Train，不复用旧版本答题结果。恢复依赖原attempt身份和已提交阶段；同一attempt确定性得到同一批次，无持久可变游标。

在C增加符合既有RolloutOperator接口的epoch采样器，不修改A公共契约或内核循环；调用身份沿用当前Runner的attempt-N。原A内置随机算子保留为其他已有recipe/历史运行的兼容依赖，正式benchmark演进不再选择它。对齐FlashRSI按epoch打乱完整训练池并分批遍历的组织方式，不声称对齐SkillOpt的反思、合并算法或主表参数。

正常完成全部epoch才称完整训练；失败、取消、用量保护及超时必须明确报告已完成批次数和训练未完成，不能保证提前终止仍覆盖。基线/冻结迁移不展示已训练。新增参数、派生Recipe、恢复确定性、尾批、跨epoch、不同Train规模及Train-only边界需离线验证。旧实验输入和正在运行镜像不改动，更新README及C记录，不自动开启付费实验。
