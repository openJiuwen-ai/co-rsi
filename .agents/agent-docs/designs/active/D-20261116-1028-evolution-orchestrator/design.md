---
id: D-20261116-1028-evolution-orchestrator
title: 演进编排层与算子解耦设计
type: D
slug: evolution-orchestrator
status: in-development
approved-date: '2026-11-16'
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers:
- 用户（本会话）
created: '2026-11-16'
updated: '2026-11-24'
domain: core
modules:
- src/corsi/orchestration
- src/corsi/contracts
- src/corsi/kernel
- library/orchestrators
- library/operators
- library/recipes
- src/corsi/run
files:
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/batching.py
- src/corsi/kernel/registry.py
- src/corsi/orchestration/operators.py
- library/orchestrators/gepa/orchestrator.py
- library/recipes/gepa.yaml
- src/corsi/contracts/interfaces.py
scope: 全部内置算法迁移、操作边界、Guardrail 快筛与受限 TrainProbe、运行恢复与配置边界
related:
- D-20261116-1950-run-record-migration
- D-20261105-1420-kernel-runtime
- D-20261105-1541-recipe-assembly
- D-20261105-1420-basic-operators
- D-20261105-1718-operator-registry
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261112-1950-corsi-yaml-native-methods
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
- D-20261120-1521-method-operator-contracts
- D-20261123-1941-generic-artifact-operators
supersedes:
- D-20261105-1718-operator-registry
- D-20261105-1420-operators
---

# 演进编排层与算子解耦设计

Orchestrator 安排演进步骤，Operator 执行阶段策略，框架通过受管调用绑定输入并提交结果。 [编排契约](../../../specs/corsi/S_21_orchestration.md) · [算子接口](../../../specs/corsi/S_01_operator-contracts.md)

[算子注册](../../../specs/corsi/S_01_operator-contracts.md#8-算子注册与查询) · [Agentic 策略](../../../specs/corsi/S_08_basic-operators.md#311-报告式-diagnose-与-agentic-optimize) · [编排终态](../../../specs/corsi/S_21_orchestration.md#13-方法终态和最终选择)

## 六阶段、注册与证据交接

| 阶段 | 交付及消费者 |
| --- | --- |
| Select | 选定父本，供后续尝试与谱系记录使用。 |
| Rollout | 选择 Train 任务和复用范围，评估反馈供 Diagnose 使用。 |
| Diagnose | 产出问题、证据和建议，供 Optimize 使用。 |
| Optimize | 修改候选和提交方法声明，框架校验实际 Diff 并保存候选。 |
| Filter | 产出结构、重复或同批探测裁决，编排决定是否安排正式评估。 |
| Gate | 消费父子可比报告并作裁决，内核记录最终尝试和接受事实。 |

Recipe 指定算法入口与阶段绑定。Registry 按阶段解释短名，也接受显式模块与类。实际绑定参与冻结。替换策略可改变尝试路径与成本，Scope、计量、结束确认和提交继续由框架提供。 [配方](../../../../../library/orchestrators/recipe.py) · [注册](../../../../../src/corsi/kernel/registry.py) · [默认策略](../../../specs/corsi/S_08_basic-operators.md) · [注册契约](../../../specs/corsi/S_01_operator-contracts.md#8-算子注册与查询)

默认策略以同一 Gate 主指标选择父本和比较候选，语法 Filter 先拦截结构错误，再支付正式评估成本。训练采样由 Rollout 声明，按案例可选全量、轮内批次或 EpochBatchSampler。文本 patch、Native Worker、Agentic 或连续会话是 Optimize 的不同实现，均通过同一候选工作区交付。

以 SearchQA 默认演进为例，Select 取得父本，Rollout 选择 Train 批次，Diagnose 据反馈定位问题，Optimize 编辑小范围文件。Filter 通过后编排请求 Gate 报告。某题判分重试读取原 Target 输出；进程随后中断时，编排以原 key 重进，用已提交的候选、筛选结果及评估继续，Gate 决策由框架保存后候选进入可选集合。 [案例配方](../../../../../examples/searchqa_harness/searchqa.yaml) · [默认编排](../../../../../library/orchestrators/default.py) · [评估](../../proposals/D-20261105-1420-evaluation-engine/design.md) · [恢复](../D-20261105-1420-kernel-runtime/design.md)

## 原生方法与交付

| 方法 | 现有通用装配 |
| --- | --- |
| GEPA | Population 维护种群、选择父本与反思批次。同批探测由 Filter 执行，正式 Gate 负责种群准入。 |
| ACE | ACE 编排组织任务流、反思、重试和 playbook 更新，最终版本随在线或离线模式选取。 |
| OPRO | 通用原生入口选择 Batch，按候选数组织提案，历史优质指令作为提案依据。历史研究另有共享父本、Train 历史最优和同分保留较早版本的规则，配方应明确所用流程。 |
| AHE | 从 current 的 Train 证据诊断，编辑器可提交修改预测，归因 Gate 用父子报告解释逐题变化。现有通用流程交付正常结束时的 current；历史研究提出对保留版本作 selection-dev 最终选优。 |

[方法装配](../../../../../src/corsi/run/native_methods.py) · [方法实现](../../../../../library/orchestrators) · [研究条件](../../../../../experiments/harness-method-comparison/README.md)

## GEPA、ACE 与 AHE 的方法设计

方法专项确认了两个公共决定。尝试在 Rollout 前登记父本，首个调用失败时仍可定位谱系。跨调用证据绑定同一运行中已成功提交的生产调用、具名产物及内容身份。绑定层校验来源、可见性和完整性，方法解释字段并分别处理缺失、损坏和无有效修改。

| 方法 | 已确认的取舍 | 实际执行 |
| --- | --- | --- |
| GEPA | 对装配选中的全部参数比较最终值，区分缺失与空值。先去重，再让通过的候选做同批探测。算法阈值在新轮开始前判断。 | Select 产生父本，Population 先登记它。默认 Filter 比较新候选与已入种群版本，重复候选跳过 Probe。探测通过后，正式评估交给 Gate 决定种群准入。编排器按累计评测次数决定是否再开轮，框架继续执行独立的 Token、费用和时间限制。 |
| ACE | 以 current 为编辑入口，允许同一份反思驱动连续的计数与修订。 | 编排器登记 current；Diagnose 把反思、条目标记和证据写成结构化产物。tally 用 V0 的反思更新 V0 得到 V1；需要 curate 时，原产物仍作证据，编辑目标改为 V1。两步按各自父本与调用键恢复，通过 Filter 的更新成为 current。 |
| AHE | 固定归因 Gate，标准路径 Filter 校验声明修改范围。用可比的完整 Train 报告归因，允许 MIXED 的有效候选继续演进。 | 执行时先登记 current，Optimize 交付 `ahe-manifest`。编排器将声明路径交给 Filter，通过后评估候选。固定 Gate 读取父子报告和清单，发布 `ahe-attribution`。编排器保存清单与归因的生产键，下轮 Diagnose 通过它们取回证据，并结合逐题结果继续诊断。 |

显式阶段配置及固定 Gate 的解析和冻结见第 4 类。合并交付已覆盖正式入口、结构化交接和中断恢复；部署中的 WorkSwarm、独立 JiuwenSwarm 环境及真实模型的完整方法链路仍待补验。历史冻结运行需要匹配的实施身份。 [阶段绑定](../D-20261105-1541-recipe-assembly/design.md#方法阶段绑定) · [编排契约](../../../specs/corsi/S_21_orchestration.md#9-ace-与-ahe-编排) · [专项评审](../../archive/D-20261120-1521-method-operator-contracts/design.md#评审记录) · [实施与验证](../../../features/F_20261120_1608_method_operator_contracts.md)

## 通用产物的单体与群体编排

单体沿用默认编排，由任务提供知识、目标和评价规则，由通用算子诊断或修改产物。群体选择 `artifact_group`，因为每个角色需要独立生成候选、同条件评价并作晋升判断，轮末才形成一个可交给下一轮的完整阵容。角色目标和可编辑文件由任务声明，底座用 Scope 限定实际写入。

1. 编排器从冻结任务读取角色，记录本轮父阵容、种子和循环座位顺序，用该计划取得父本 Val 基线。
2. 编排器安排角色并行调用单角色 Optimize。各角色读取同一父阵容并提交自己的候选。开启持久会话时，每个角色沿用自己的会话。
3. 编排器逐角色检查候选并替换该角色，保留其他父本对手。Target 执行同一计划，Benchmark 返回任务指标。Gate 消费可比的父子报告，按任务指定指标裁决该角色是否晋升。
4. 框架提交各角色终态。编排器等齐后组合已接受的变更，未晋升角色沿用父本。下一轮读取发布的阵容；中断恢复复用冻结计划、已完成调用和评价。

Tetris 以角色排名和存活时间为比较指标，训练方向和比赛评价在案例维护。轮数、并发和时限从案例 Recipe 读取。 [Tetris Recipe](../../../../../examples/tetris_group/recipe.yaml) · [算子名称](../../../specs/corsi/S_01_operator-contracts.md#8-算子注册与查询) · [角色算子](../../../specs/corsi/S_08_basic-operators.md#通用产物策略与任务知识) · [群体编排](../../../specs/corsi/S_21_orchestration.md#14-群体产物编排) · [专项设计](../D-20261123-1941-generic-artifact-operators/design.md#10-2026-11-24-用户修订单体与群体两类统一入口)

## 历史决定与评审

各项决定的评审记录见下列原设计。

- 六阶段默认策略、候选修改与准入约束。[六步算子与策略组合方案](../../archive/D-20261105-1420-operators/design.md)
- 分阶段短名、显式绑定及实现身份。[算子注册与名称发现方案](../../archive/D-20261105-1718-operator-registry/design.md)
- Prompt/Skill 策略与候选选择。[Benchmark 多资源演进接入方案](../../archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)
- YAML 方法装配、运行与终选。[YAML 配置原生演进算法](../../archive/D-20261112-1950-corsi-yaml-native-methods/design.md)
- OPRO 父本、AHE 保留和终选。[FlashRSI 主表 MiniAgent 的 C 侧适配](../../archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)
- 方法绑定、结构化交接、预算、兼容与验收。[GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划](../../archive/D-20261120-1521-method-operator-contracts/design.md)

<details>
<summary>原方案正文、取舍与历次评审</summary>

Orchestrator 表达演进算法，Operator 实现具体操作，Kernel 管理可靠执行和正式状态。本文面向设计评审者与实现者，回答三个问题：算法与操作如何分工，多次调用和多项结果如何表达，以及如何在保留现有行为的前提下迁移全部内置算法。

## RSI Lab 消费与控制补充（2026-11-17）

本节续写编排消费者的接口与状态规则，不改变框架执行或算子反馈。用户在本会话确认恢复边界并授权按“读取信息 → 展示进度 → 控制运行 → 整链路验证”实施。Lab 沿用现有启动、详情、Gate／Sealed、TrainProbe 与对比页面；只调整必要展示，并允许展示统一事件带来的调用、Worker、过程与失败关联信息。

正式来源是 Archive 中带 record_id 的事实及其校验摘要的引用文件。run_id 标识实验，attempt_id 标识尝试，call_id 标识逻辑调用，execution_id 标识 Worker 执行；阶段只用于分组。call_result / call terminal 证明调用完成，runtime:run:finished 证明实验已有保存终态，usage_recorded 引用决定有效用量。过程事件缺失、日志缺失和执行退出均不替代这些证据。Lab 分开返回实验结果、执行状态和最后成功同步时间；未知用量保持未知，重复读取按正式身份去重。

启动仍为 /api/start → start_run → prepare/init/run。恢复新增 /api/resume，只对原实验提交框架 run 或 experiment run --resume，不重新 prepare、不更换配置、不自行重放或拼接结果。恢复前后的调用沿用同一实验身份；已完成 A 保留，未完成 B 是否复用或重执行由框架检查，不保证算子内部断点。主动停止先持久化 stopping，停止已识别的执行容器并确认退出，后台退出不得覆盖停止意图；Gateway 重启通过持久化任务及确定容器名重新发现，不依赖内存 Popen。

本地直接读取运行目录；外部容器同步 Archive、runtime、evaluations、usage、observability、必要执行元数据和 recipe identity。镜像同步先写暂存再发布，失败保留已有数据与最后成功时间，缺少必需引用明确报不完整。分页游标仅供读取接口，不建立消费进度页面或持久消费者。Gate／Sealed／TrainProbe 的用途和反馈隔离沿用框架契约。

验收包含固定记录的同阶段并发、缺少过程事件、部分失败、重复读取、长流最新事件和用量缺失；真实 Docker 主线为 A/B 并发、A 完成、B 中断、页面恢复并完成，独立核对 CLI 报告和运行目录。另验停止实际退出、Gateway 重启重发现、容器同步失败保留、原串行与对比回归，以及少量真实模型启动和事件链路。宿主、Docker、自动化及在线验证分别报告实际结果。

第 1–3 节说明现状、已确认边界和总体方案，第 4–6 节定义操作、验证与恢复，第 7–9 节给出迁移、验收和评审记录。本文是开发前方案，以对应修订的源码基线说明现状，以接口草案和流程示例说明目标设计。2026-11-17 的 Guardrail 快筛职责修订见第 5 节及第 9.2 节；用户已在本次开发会话授权按该设计开始实施，既有 approved-date 保留此前确认日期。实施过程及验证结果由 feature 文档记录。

## 1 背景、目标与范围

### 1.1 当前实现

当前 Kernel 同时承担算法推进和可靠执行。[运行入口](../../../../../src/corsi/kernel/runtime.py)中的 `_run_owned` 根据配置分派算法，默认循环通过 `_attempt` 固定推进六步。其他算法直接调用 Kernel 私有方法，并读取算法配置和 Journal。因此，新增或调整算法时往往也需要修改 Kernel。

下表根据主流程源码整理。实施时还需逐项核对各流程的算子组合，并验证迁移前后的行为。

| 流程 | 当前入口 | 需要迁出的控制内容 |
| --- | --- | --- |
| 默认六步 | `runtime.py:Kernel._run_owned/_attempt` | 尝试循环、阶段顺序、拒绝后推进、最终选择 |
| 批量候选 | `batching.py:run_batches/_batch` | 生成数量、前置结果共享、评分安排、候选处理顺序 |
| 种群搜索 | `population.py:run_population/finish_population` | 搜索循环、算法评估额度、成员接纳、最终最佳版本选择 |
| ACE | `ace.py:run_ace/_step` | online/offline 分支、反思与整理频率、周期验证、最终选择 |
| AHE | `ahe.py:run_ahe/_step` | 目标分数停止、前次证据传递、更新与拒绝后的动作 |

[现有接口](../../../../../src/corsi/contracts/interfaces.py)包含 `BatchMutateOperator.plan_batch`，其输出决定候选数量，应迁入编排层。`BatchScoreOperator.plan_scores` 涉及任务选择与共享评分：具体任务选择方法应保留为操作能力，共享给哪些候选及何时评分属于编排。

### 1.2 目标与非目标

本次需要迁移全部内置算法。默认流程验证通过后，继续迁移其他算法。相同流程可以替换契约兼容的算子；相同算子可以在不同编排中复用。最终 Kernel 通用执行路径不再含依赖算法名称的控制分支。

迁移保留现有执行方式、预算语义、结果与恢复行为。本次不引入通用 DAG/DSL，不统一改成串行，也不扩展全局并发调度。批量调用接口先满足内置算法迁移，全部迁移后再统一梳理串行与并发。本次重构保留各算法现有的选择、生成和判定规则。

## 2 已确认约束与设计前提

会话已确认三层职责、全部算法迁移范围、Guardrail 完整快筛、验证通过与晋升分离，以及部分调用失败后由编排决定后续动作。一次业务结果可以包含多项内容。框架执行 N 次调用时，分别保存各次调用及其结果的对应关系。

普通 Python 编排、`runtime.call/map`、算子注入及显式状态恢复已获用户确认。示例中的辅助类型和方法参数用于说明目标接口；各算法结果提交条件、记录迁移规则及旧记录支持范围仍按第 8.2 节完成细化。现有有效契约仍见[算子规约](../../../specs/corsi/S_01_operator-contracts.md)、[运行规约](../../../specs/corsi/S_07_kernel-runtime.md)、[受管执行规约](../../../specs/corsi/S_10_managed-execution.md)。方案拟调整固定流程归属及调用身份；执行所有权、超时、计量、权限及已提交事实幂等要求继续有效。

本文将算法调度职责从 Kernel 移至 Orchestrator。[原运行设计](../D-20261105-1420-kernel-runtime/design.md)中的执行与恢复要求继续有效。Spec 在实现阶段随实际行为更新。

## 3 总体方案与关键取舍

### 3.1 三层协作

Recipe 装配一个 Orchestrator 及其需要的算子实例。Orchestrator 根据已有结果提出操作请求，Kernel 校验并执行请求，将已记录的结果返回编排。Operator 通过注入能力完成操作，正式状态由底座维护。

```mermaid
flowchart TD
    R[Recipe 装配] --> O[Orchestrator 算法流程]
    O -->|操作请求与依赖| K[Kernel 执行服务]
    K -->|输入与受限能力| P[Operator 具体方法]
    P -->|业务结果| K
    K -->|已记录结果| O
    K --> S[执行器 快照 评估 计量 Journal Archive]
    P -->|受限能力调用| S
```

箭头表示调用或结果传递。Orchestrator 通过 Kernel 提供的执行服务保存算法状态、请求正式状态变更。迁移时应将对 Kernel 私有方法的调用改为这些服务接口，Archive 的写入仍由底座负责。

| 对象 | 负责的决定与动作 | 边界 |
| --- | --- | --- |
| Orchestrator | 父本数量、cluster 分支、生成数量、验证安排、部分失败后续动作、算法停止、最终采用 | 通过操作实现具体分析、生成与判定 |
| Operator | 如何选、如何组织观察、如何诊断和生成、如何检查及判定 | 可有完成一次操作的局部循环，不接管全局演进 |
| Kernel | 上下文、执行、校验、硬预算、候选提交、评估、记录和恢复 | 不内置算法阶段顺序或循环条件 |

适配算法时，先按上述职责拆分原算法的流程控制与具体操作，再复用框架已有能力。Recipe 组合对应编排和算子；编排安排调用次数、顺序和结果传递，算子通过现有输入与注入能力完成一次完整操作。文件读写、权限、实际 Diff、快照、评估与恢复由框架提供；经验更新、修改声明和效果归因等算法规则由对应算子实现。

算子实现可以包含解析、编号、去重、统计、校验及局部修正，并按需要使用内部辅助函数。例如 ACE 的经验编号、去重、helpful/harmful 计数与 ADD 操作约束属于 Mutate；AHE 的生成回复与修改声明解析属于 Mutate，声明与实际 Diff 的一致性判定属于 Guardrail，预测与实际成绩的效果归因属于 Gate。跨算子传递的数据应明确字段、关联对象及校验责任，阶段安排和后续版本动作由 Orchestrator 决定。

共享代码按具体函数的职责与真实使用者判断。先核对框架已有能力，避免在算法中重复实现通用成绩读取等功能；算法特有处理优先留在所属算子。只有多个实现确实需要相同规则时才提取最小共享模块，不因共同操作一种数据就将整套算法逻辑归入 support。辅助函数的文件拆分不增加执行阶段；若调整校验责任使失败从 Mutate 转为 Guardrail 拒绝，应明确相应终态、记录和恢复语义并验证。

同一 run 始终由一个调度者持有执行权。恢复时，Kernel 复用已提交结果，并先核对状态未知的执行。替换算子后，Surface、计量和评估证据检查仍须生效。收到取消请求或预算耗尽时，Kernel 停止安排新操作。

### 3.2 主要取舍

Orchestrator 用代码表达流程，并通过执行服务复用当前算法所需的底座能力。这种方式需要明确操作请求和恢复状态，但可以直接迁移现有算法逻辑。

| 已讨论方案 | 处理与理由 |
| --- | --- |
| 强制算子只输出一个元素 | 不采用；诊断可含多个角度，联合生成可含多个候选 |
| 批量算子决定全局数量和追加轮次 | 不采用；次数与追加归编排，算子完成明确范围内的一次操作 |
| 新增 ProbeJudge 接口 | 不采用；候选快筛归 Guardrail，受限训练评估由 TrainProbe 提供，Gate 保留正式验证或归因职责 |
| 所有算法先统一串行执行 | 不采用；首版保留原有执行方式 |
| 仅迁移默认流程 | 不作为最终范围；默认流程先验证，再完成其他全部算法 |

## 4 操作契约与调用粒度

### 4.1 一次调用与多项结果

框架按每次调用记录结果、恢复执行和处理执行失败后的重试。一次调用返回的业务结果可以包含多个元素。三次 Diagnose 调用各产生三个角度时，框架保留三份报告及各自内容，不将其自动转换成九次操作。

| 算子 | 一次操作的业务结果 | 编排安排 |
| --- | --- | --- |
| Select | 一个或多个合格父本引用 | 请求数量、用途与后续分支 |
| Rollout | 执行数据及其报告引用 | 对哪些对象调用、何时复用 |
| Diagnose | 一份诊断报告，可含角度、归因或 cluster | 是否按结果分支或再次诊断 |
| Mutate | 一次生成结果，可含零个、一个或多个候选 | 生成目标、独立调用数量、是否补充 |
| Guardrail | 候选快筛结论及证据，含合法性、去重与受限 Train 效果探测 | 检查哪些候选、何时调用、拒绝后怎么走 |
| Gate | 基于指定用途证据的判定 | 使用哪个角色，判定后的动作 |

三角度联合诊断与三次独立诊断均允许。联合诊断可以综合三个角度推理，失败时重试整次调用。独立诊断则分别记录、调度和处理失败。Orchestrator 根据算法是否需要分别控制这些诊断来选择调用方式。Mutate 内部的编辑、检查、修正仍可保留，但选择下一轮父本、追加演进轮次和晋升归编排。

### 4.2 Orchestrator 的编写方式

Orchestrator 使用普通程序流程表达算法，通过框架提供的入口调用算子和 Kernel 能力。循环次数、分支条件、输入组合和结果消费顺序写在编排中；具体选择、诊断和生成方法由注入的算子实现。`corsi/orchestration/` 保存框架编排机制，内置编排与算法配置位于 `library/orchestrators/`，具体算子按角色位于 `library/operators/`。

Orchestrator 的入口接收运行上下文 `ctx`。上下文将算法配置、算子实例和 Kernel 能力分开提供，便于在流程不变时替换算子。Kernel 创建上下文，持有运行锁，并负责调用结束后的资源收尾。

| 上下文成员 | 含义与边界 |
| --- | --- |
| `ctx.config` | 当前算法的配置，例如轮数、候选数量与分支条件 |
| `ctx.operators` | Recipe 装配的算子集合，各实例保留所属类别的业务方法 |
| `ctx.runtime` | Kernel 提供的受管调用、工作区、评估、状态保存和结果提交能力 |

```python
class DefaultOrchestrator:
    def run(self, ctx):
        operators = ctx.operators
        runtime = ctx.runtime
        config = ctx.config
        # 加载算法状态，根据 config 推进流程。
        ...
```

Orchestrator 通过 `runtime.call/map` 调用算子。算子负责业务方法，不需要实现提交、等待或恢复方法。以下示例说明目标编写方式，辅助输入类型与具体参数尚需结合现有接口细化，代码不是当前可运行 API。

#### 4.2.1 默认六步示例

默认编排安排六步的先后顺序。`runtime.call` 接受一个已装配算子、对应的结构化输入和稳定调用标识。Kernel 按算子类别调用其业务方法，例如 Diagnose 的 `diagnose`、Gate 的 `decide`。示例展示一次尝试的主要路径；初始化、基线评估、执行异常处理和最终选择沿用原默认算法。

```python
# key() 根据 run、attempt 和调用位置生成稳定标识。
parent = runtime.call(
    operators.select, input=SelectInput(versions, history), key=key("select"))
report = runtime.call(
    operators.rollout, input=RolloutInput(parent, train_tasks), key=key("rollout"))
diagnosis = runtime.call(
    operators.diagnose, input=DiagnoseInput(parent, report), key=key("diagnose"))
generated = runtime.call(
    operators.mutate, input=MutateInput(parent, diagnosis), key=key("mutate"))

# 默认算法按单候选处理；旧 Mutate 适配为零或一个候选。
# 装配时检查算子的结果数量是否符合该算法要求。
if generated.is_empty:
    runtime.finish_attempt(key=key("terminal"), status="no_change")
else:
    candidate = generated.single_candidate
    check = runtime.call(
        operators.guardrail, input=GuardrailInput(parent, candidate, report),
        key=key("guardrail"))
    if not check.accepted:
        runtime.finish_attempt(key=key("terminal"),
                               status="rejected_guardrail", evidence=check)
    else:
        evidence = runtime.evaluate_pair(key=key("validation"),
                                         parent=parent, candidate=candidate)
        decision = runtime.call(
            operators.gate, input=GateInput(evidence), key=key("gate"))
        if decision.accepted:
            runtime.accept(key=key("terminal"), candidate=candidate,
                           decision=decision)
        else:
            runtime.finish_attempt(key=key("terminal"),
                                   status="rejected_gate", evidence=decision)
```

外层 Orchestrator 控制尝试循环，根据已保存结果更新可选版本与历史。`accept` 表达默认流程保存采用结果的需要；其他算法的提交接口根据实际状态变化确定。算法工作状态、快照保存和正式采用分别由对应能力处理。

#### 4.2.2 多候选示例

多候选编排可以复用单次 Mutate，通过 `runtime.map` 安排多次独立调用。当前 [批量流程](../../../../../src/corsi/kernel/batching.py)先逐个生成全部候选，再检查候选、完成共享任务评分，最后执行正式 Gate。迁移保留这些阶段之间的顺序，以及现有串行生成方式。

```python
# 编排先保存本批次的输入引用和生成数量。
# 同一 key 重复写入相同内容时复用已有记录，内容不同则报告冲突。
runtime.save_state(key=batch_key, value=batch_plan)
inputs = [
    MutateInput(parent, diagnosis, history=history, slot=slot)
    for slot in range(batch_plan.candidate_count)
]
results = runtime.map(
    operators.mutate,
    inputs=inputs,
    keys=[key("mutate", slot) for slot in range(len(inputs))],
)

# runtime 对此算法使用原有串行执行方式。
# results 按输入顺序排列，每项保留调用状态和业务结果。
for result in results:
    if result.failed:
        runtime.finish_attempt(key=result.key + "/terminal",
                               status="failed", evidence=result.error)
    else:
        # result.value 保留本次生成的候选集合。
        # 编排收集成功结果，随后统一进入候选检查与评分阶段。
        generated_results.append(result.value)

# 后续由编排依次安排：
# 1. 对成功生成的候选调用 Guardrail。
# 2. 调用任务选择方法，为合格候选安排共享 Train 评分。
# 3. 全部评分完成后，逐候选安排正式评估与 Gate。
# 4. 按原算法采用通过的候选并结束本批次。
```

`map` 表示对一组输入分别调用同一个算子，不规定所有算法采用相同的调度方式。Kernel 根据装配时确定的执行配置保留各算法现有行为。输入与调用标识一一对应，每个标识唯一；参数不匹配时，在启动执行前报告错误。返回结果保持输入顺序，候选集合保持原结构。

普通调用失败保存在对应结果中，由 Orchestrator 决定继续、追加调用或结束分支。取消、预算耗尽和运行身份冲突终止新的调度，并报告运行停止原因；已发生的执行与结果仍保存。首版不增加通用异步提交接口。若内置算法已有执行路径必须使用提交和等待能力，则按实际需求补充，不借此扩展并发策略。

单候选前置快筛通过 `runtime.call(operators.guardrail, ...)` 完成，Guardrail 可使用受限 TrainProbe。跨候选的共享 Train 评分仍由编排安排，任务选择和评分方法由对应算子提供。第 5 节定义快筛、显式评估及配置边界。

#### 4.2.3 调用契约与 Kernel 能力

`runtime.call` 等待一次操作结束，成功时返回经过校验的业务结果。执行失败且重试耗尽时，调用向编排报告执行异常。`runtime.map` 等待本组普通调用完成，返回各次调用的状态、业务结果或错误，使编排可以保留部分成功结果。两者共用同一套执行、校验和记录机制。

| 情况 | 调用状态与业务含义 |
| --- | --- |
| Gate 返回拒绝 | 调用成功，业务判定为拒绝 |
| Mutate 完成但 Diff 为空 | 调用成功，没有新候选 |
| Diagnose 超时且重试耗尽 | 该调用失败，记录错误及执行证据 |
| 整个运行预算耗尽或取消 | 运行停止，禁止继续安排新操作 |

一次受管调用至少包含稳定标识、算子实例和业务输入。Kernel 保存输入及实现身份，重复标识对应不同请求时报告冲突。框架保留每次调用的业务结果结构；一次诊断中的多个角度、一次生成中的多个候选都关联到原调用。

除调用能力外，runtime 按具体用途提供以下能力。辅助方法名称与参数应围绕真实消费者制定，不要求将所有操作包装成统一请求或版本动作类型。

| 编排需要做的事 | Kernel 提供的行为 |
| --- | --- |
| 生成候选 | 为 Mutate 注入受控工作区，检查实际 Diff，保存候选快照及父本关联 |
| 获取评估证据 | 执行或复用评估，检查任务范围、完整性、可比性及用途 |
| 加载和保存算法进度 | 读取已保存状态，保存下一步决定及所引用结果 |
| 保存采用结果 | 检查所需验证证据，保存结果，重复请求返回已提交事实 |
| 结束或停止运行 | 响应预算、时限和取消，保存终态并确认实际执行结束 |

报告保留候选、任务、条件和结果之间的对应关系。诊断中的归因或 cluster 引用实际证据，生成结果关联其父本、诊断和调用。Orchestrator 按算法需要使用这些关联，Kernel 检查引用范围及正式事实。

### 4.3 兼容当前候选工作区

现有 `MutateOperator.mutate(candidate, diagnosis, ctx) -> None` 修改一个工作区，由底座计算快照。适配器将其包装为零或一个候选的生成结果，实际 Diff 为空时，结果仍表示没有修改。正式快照及其引用继续由底座创建。

首版采用多次单候选调用：Orchestrator 决定生成次数，Kernel 为每次 Mutate 调用提供独立工作区，每次产生零个或一个候选。各次调用分别记录、重试与恢复，实际执行方式沿用对应算法。生成结果仍使用可容纳候选集合的结构，但首版适配与校验限定每次至多一个候选。

一次 Mutate 调用联合生成多个候选暂不实施，也不设计多工作区工厂接口。未来出现明确需求时，再补充一次调用内创建多个工作区及提交候选的契约。这项限制只针对首版 Mutate 的候选生成能力，Diagnose 仍可在一份报告中返回多个角度或 cluster。

多父本输入需区分主工作区来源与其他只读父本，并记录候选与全部父本的关联。如何组合内容由 Mutate 实现，框架不默认合并文件树。装配时，框架检查算子所需能力是否齐备。

## 5 候选快筛、正式验证与版本采用

本节采用原始六步算子设计中的 Guardrail 定义：它负责正式评估前的一次完整候选快筛，可组合合法性检查、修改去重和小批量 Train 效果探测。编排负责调用安排和后续动作，Runtime 负责实际执行及状态。原始依据见 [六步算子设计 §4.5](../../archive/D-20261105-1420-operators/design.md)；本次修订的范围和执行计划见第 9.2 节。

### 5.1 调用粒度与职责

一次 Guardrail 调用可以完成多项检查，并根据前项结果决定是否继续内部检查。选择本次探测任务、复用允许的父本报告、计算增益和形成拒绝原因，均属于这次快筛；搜索轮数、跨候选调度、候选池与最终版本选择属于编排。

| 对象 | 职责 | 结果 |
| --- | --- | --- |
| Orchestrator | 决定检查哪些候选、调用时机及接受、拒绝、失败后的流程 | 调用安排、尝试终态及版本动作 |
| Guardrail | 对授权候选执行语法、资源、去重和可选 Train 增益检查 | Decision 与可追溯证据 |
| TrainProbe | 对绑定父本或候选执行部分或全部授权 Train 任务 | 受限训练评估报告 |
| Runtime / 评估底座 | 校验任务和快照权限，执行探测，计量、保存和恢复 | 评估报告、调用记录及错误 |
| Gate | 根据算法指定的完整可比报告给出判定 | 验证或归因结论 |

Guardrail 不自行生成下一候选或提交版本；其接受结论表示快筛通过。编排按具体算法继续评估、归因或版本采用。ACE/AHE 保留各自学习更新与交付规则，不强制使用默认六步的正式 Gate 数据集。

### 5.2 GEPA 的统一路径

新建 GEPA 运行统一采用 Guardrail 快筛。Library 配方与 SearchQA、HotpotQA 场景入口使用同一职责划分：编排完成父本选择、Rollout、Diagnose、Mutate 与候选关联后调用 GEPAMinibatchGuard；Guardrail 复用父本反思批次并通过 TrainProbe 评估候选，按 acceptance_criterion 判断训练增益；通过后由编排安排正式 Gate，维护种群及最终选择。

重复指令的全种群检查继续由 GEPA 编排使用候选池完成；单次父子快筛由 Guardrail 负责。两者的输入范围不同。所有快筛判定需关联候选、父本、任务条件和报告；探测失败与有效低分拒绝分别记录。

### 5.3 探测执行与恢复

TrainProbe 只接受绑定父本、候选和授权 Train 任务，由 Runtime 执行并独立保存评估及计量事实。恢复复用已提交探测结果；Guardrail 重试沿用首次固定的阶段截止时间。取消、预算耗尽和设施故障保留原分类，不转为没有提升。

Guardrail 的内部评估使用独立探测请求键并计入该 Guardrail 的阶段期限；底层已完成评估仍可恢复，不能只比较最终分数而忽略执行记录和超时行为。新运行恢复时沿用原探测请求与截止时间，结果已提交但 Guardrail 尚未提交时不重复评估。Gate/Sealed 私有反馈继续受原有边界保护。

### 5.4 显式评估与配置边界

跨候选共享评估、批量评分及结果复用仍由编排显式安排，具体评分或判定由算子提供；单候选快筛统一归 Guardrail。TrainProbe 是受限训练评估能力，不是独立执行角色，可请求绑定父本或候选的部分或全部授权 Train 任务。

当前 Recipe 不再接受 probe_gate，配置解析按未知角色报错；Population 不保留显式候选 probe 分支，TrainGainGate 实现及注册退出。此次不建设旧 probe_gate 记录的转换器、身份映射或恢复分支，旧配置不静默转换成 Guardrail。历史实验文件和实施记录保留原事实，其他已支持迁移范围保持不变。

Guardrail 通过只表示快筛通过；Gate 根据算法要求的报告提供正式验证或归因结论，版本采用仍由编排提出并由 Runtime 校验。ACE/AHE 继续保留各自的学习更新、归因与交付规则。

## 6 状态、失败与恢复

### 6.1 状态权威与提交顺序

Orchestrator 定义算法状态含义，Journal 保存恢复所需请求和引用，Archive 保存已完成业务事实。恢复时，Orchestrator 显式加载算法状态，确定当前轮次、分支和下一步操作。Kernel 根据稳定调用标识复用已提交结果。一个逻辑步骤可以有多个实际执行序号，已提交结果只生效一次。

本次沿用 Journal 的状态保存方式，不新增从入口自动重放任意 Python 流程的机制。编排作者负责明确保存推进状态。下一次调用所依赖的随机选择、生成数量和分支决定，应在发起调用前保存；模型判断通过受管算子调用取得并记录。

Kernel 与 Orchestrator 按以下顺序推进：

1. Kernel 保存步骤标识与输入，执行并记录实际调用。
2. Kernel 校验输出、保存产物，再提交步骤结果。
3. Orchestrator 读取结果，通过 Kernel 保存下一步的编排决定。
4. Kernel 执行后续步骤。

如果步骤结果已提交，但编排状态尚未保存，Orchestrator 从已有结果恢复推进。涉及随机选择时，需保存种子和选择结果；涉及模型判断时，将判断作为受管操作记录。

`attempt_id` 保留算法分组及展示意义；独立 `step_id` 标识具体调用，允许同一 attempt 内重复调用同类算子。这样，同一 attempt 中同类算子的多次调用也能分别定位和恢复。

### 6.2 中断和部分失败

六个候选中三个完成 probe 后中断，恢复必须读取候选来源及各步骤结果，继续剩余操作。执行失败后的重试属于同一步骤的后续执行；算法补充生成使用新步骤标识。

| 窗口或条件 | 处理及可观察结果 |
| --- | --- |
| 请求保存后、执行前中断 | 使用原步骤标识继续，固定截止时间不刷新 |
| 外部可能执行但结果未保存 | 先核对执行状态与所有权，再按受管执行契约恢复 |
| 结果提交后、编排状态保存前中断 | 复用结果，不重新生成候选或评估已完成项 |
| 多次调用部分成功 | 保留各自结果，编排决定接受部分、追加或终止 |
| Gate 通过、采用前中断 | 保留资格，恢复已保存选择或重新执行确定性选择 |
| 采用已提交、响应前中断 | 返回已有事实，不重复晋升 |
| 取消或预算耗尽 | 停止新步骤，确认实际执行结束，保存已发生开销 |

外部请求可能已经执行，但结果尚未保存。Kernel 核对后如果必须重新请求，应记录新一次执行及其实际开销。如果重复请求可能产生不可安全重复的副作用，则按原有规则停止。

## 7 全部算法迁移与兼容

### 7.1 实施顺序

每阶段验证通过后继续推进，直到全部内置入口迁移。主流程之外，需从 registry、scenarios 和算法测试枚举全部组合，包括默认流程下的方法变体、ACE online/offline 及经验记录扩展。

| 阶段 | 修改对象 | 阶段工作与验证 |
| --- | --- | --- |
| I-01 | `frozen/interfaces.py`、`models.py`、`kernel/runtime.py`、新增编排协议 | 建立执行服务、步骤标识和旧接口适配；默认流程验证执行与恢复 |
| I-02 | 默认循环、`recipe.py`、`assembly.py`、`registry.py`、新增记录迁移模块 | 装配默认编排，验证旧新 Recipe 行为一致，并验证旧记录转至新目录后的恢复 |
| I-03 | `batching.py` 和批量策略实现 | 数量与共享安排进入编排，保留任务选择方法和工作区隔离 |
| I-04 | `population.py` 及运行入口中的种群分支 | 迁移种群控制与最终选择，保留额度、资格和得分相同时的选择规则 |
| I-05 | `ace.py`、`ahe.py` 及对应算子 | 迁移状态机、调用顺序和更新方式，检查算子内全局控制残留 |
| I-06 | 全部注册项、scenarios、测试、历史和输出消费者 | 逐项核对迁移结果，删除已替代分派路径，完成全量迁移回归 |

每个注册项都需明确其编排实现及算子实现，没有独立循环的算法组合也要验收。现有执行方式在迁移前逐个记录并保留，重构完成后再统一整理并发模型。

### 7.2 配置与运行数据兼容

新 Recipe 以 `orchestrator` 为算法配置入口，`operators` 位于 `orchestrator` 下，保留六个业务角色及各编排声明的必要方法角色。算法参数归编排，具体方法参数归算子，硬预算和时限归底座。开发完成后，仓库内 Recipe、场景、示例和测试全部转换为新结构。历史运行内的旧配置由独立迁移模块转换，正常运行入口使用新结构。

仓库 Recipe 转换和历史运行记录迁移分别验证。仓库文件直接修改为新结构；历史运行中的 Recipe 随迁移转换到目标目录，保留原文件。运行记录则通过独立迁移模块转换到新目录，Kernel 从校验通过的新目录恢复，不在正常执行路径中逐项解释旧格式。

### 7.3 本次运行记录兼容

通用的格式识别、适配器路由、目录转换、锁和独立恢复由[运行记录迁移设计](../../archive/D-20261116-1950-run-record-migration/design.md)维护，当前契约见 [S_22](../../../specs/corsi/S_22_run-record-migration.md)。本设计仅定义演进编排升级的具体转换要求：旧顶层 operators 转入 orchestrator.operators；旧算法参数转入 orchestrator.config；Batch 候选数量进入编排配置，评分实现保留为算子。

转换必须保持各算法已提交结果、调用关联、版本选择、用量及原截止时间。默认、Batch、Population、ACE online/offline、AHE 分别用真实旧记录验证恢复；无法确认实现语义相容时明确拒绝。结果导出、历史查询、经验记录、doctor 及评估入口继续保持原用途和信息边界。

### 7.4 文档同步与交接

实现阶段同步 S_01 的操作契约、S_07 的编排恢复、S_11 的装配、整体架构及各算法现行规约。S_10 的受管执行和既有评估、权限、计量规则继续复用，仅在实际接口受影响时局部修改。

设计通过后由 jw-dev 维护实施记录和验证证据。目标方案与当前有效 Spec 分别维护；尚未实施的修订在实施记录中列出差距，不提前标为实现完成。

## 8 验证设计与已知限制

### 8.1 验收矩阵

开发验证使用现有 pytest 和可控依赖，从真实装配入口进入。已有入口包括 `tests/integration/test_kernel_runtime.py`、`test_batch_operators.py`、`test_method_operators.py`、`test_ace_search.py` 和 `test_ahe_search.py`；实施前需检查其 support 用例的实际断言，据此确定需要补充的测试场景。

| ID | 场景与操作 | 通过条件 |
| --- | --- | --- |
| V-01 | 默认流程旧新编排使用固定输入和替身 | 顺序、候选内容、成绩、终态和预算一致 |
| V-02 | 同一编排替换兼容 Diagnose/Mutate | 不改编排源码，新结果正确消费；能力缺失在调用前报告 |
| V-03 | 三次诊断，每次三个角度 | 保留三份报告及内部关联，失败定位到独立调用 |
| V-04 | 三次生成中第二次失败 | 成功候选保留，追加或停止由编排决定，无隐式补数 |
| V-05 | 有无 probe 两种配置 | 不需要 probe 的流程正常装配；必需能力缺失明确报错 |
| V-06 | probe 通过但 Gate 拒绝；两个通过只采用一个 | 不用 probe 资格晋升，仅提交实际被选候选 |
| V-07 | 在第 6 节各窗口注入中断并恢复 | 步骤标识不变，已提交产物复用，未知执行先核对，无重复采用 |
| V-08 | 批量、种群、ACE 两模式、AHE 分别回归 | 顺序、停止条件、工作版本和最终输出保持各自契约 |
| V-09 | 旧新 Recipe、冲突配置、旧记录转换 | 配置规范化一致；转换后目标可加载和恢复，历史结果与用量保留，源目录内容不变 |
| V-10 | 冻结评测、audit、经验记录、历史及导出 | 原用途和信息边界保留，不依赖固定六步位置 |
| V-11 | 超时、取消、预算耗尽、非法写入 | 原保护生效，时限不刷新，执行正确收尾 |
| V-12 | call 返回拒绝或无修改，map 中某次执行失败 | 拒绝与无修改保持调用成功；失败归属到独立调用，其他成功结果保留 |
| V-13 | 重复调用标识、批量输入与标识数量不一致 | 相同请求复用已提交结果；冲突和参数不匹配在新执行前报错 |
| V-14 | 通用迁移失败与格式兼容 | 移交 D-20261116-1950-run-record-migration 的 M-02、M-04、M-07，不在编排设计重复定义 |
| V-15 | 迁移锁与目录独立性 | 移交 D-20261116-1950-run-record-migration 的 M-03、M-05、M-06 |
| V-16 | 通过 map 调用三次单候选 Mutate | 三个独立工作区和调用标识，每次至多一个候选，某次失败不破坏其他候选 |

原补充迁移验收 V-17 至 V-19 已移交[运行记录迁移设计](../../archive/D-20261116-1950-run-record-migration/design.md)第 5 节，以 M-01 至 M-07 为通用验收依据；V-09 继续验证本次编排配置转换和算法恢复。

基线对比可以归一化时间和临时路径，但保留候选与父本的关联、调用次数、顺序及失败分类。替身验证不代替真实模型效果验证；若迁移改变模型实际输入或提示词，需补对应真实调用验证并单独说明证据范围。实际结果写入 feature，不回填本设计。

### 8.2 风险和待细化事项

架构方向已确认。实施前还需完成下表中的技术核对并确定接口细节。如果核对结果要求改变已确认行为，应修订本设计并重新评审。

| 项目 | 影响与处理 |
| --- | --- |
| 旧记录依赖固定阶段键 | 核对全部读取入口，以旧格式 fixture 确定转换规则和支持范围 |
| 工作版本与最终晋升混同 | 逐算法明确状态归属和结果提交条件，保留验证用途；语义变化返回评审 |
| 任务选择与共享评分混合 | 保留具体方法，迁出调用安排，以可替换性验证边界 |
| 记录迁移依赖 | 通用行为与验收由独立迁移设计维护，本设计核对算法记录与恢复语义 |
| 并发路径尚未完整盘点 | 各算法迁移前记录当前路径并保留；本次不扩展调度能力 |

## 9 评审记录与开发交接

用户已确认本方案的架构、编写方式和调用原则，设计已获批准，当前进入开发阶段，范围限定为本节确认项。第 8.2 节列出的算法状态与结果提交条件、记录迁移规则及兼容范围仍须在对应实施阶段开始前补齐；改变已确认行为时重新评审。实际实施与待完成项见[实施记录](../../../features/F_20261116_1431_evolution-orchestrator.md)。

| 日期 | 确认方 | 主题 | 实际结论 |
| --- | --- | --- | --- |
| 2026-11-16 | 用户（本会话） | 三层职责与迁移范围 | 默认六步先验证，最终完成全部内置算法迁移 |
| 2026-11-16 | 用户（本会话） | probe 与执行方式 | 可选 `probe_gate` 复用 Gate 接口；保留现有执行方式 |
| 2026-11-16 | 用户（本会话） | 调用粒度与部分失败 | 一次结果可含集合，批量调用保留各次结果结构，后续动作归编排 |
| 2026-11-16 | 用户（本会话） | 编写设计 | 已授权开始；全文接口细节待评审 |
| 2026-11-16 | 用户（本会话） | 由编写方式推导接口 | 已确认先以默认六步和多候选示例说明如何调用算子及 Kernel 能力；本文据此撤下统一请求和版本动作类型草案，示例签名待评审 |
| 2026-11-16 | 用户（本会话） | 编排接口与恢复方式 | 确认普通 Python 编排、算子注入、`runtime.call/map`、调用状态与业务结果分离、显式保存算法状态；要求更新文档且不加入参考项目。已按此修改第 2、4、6、8 节 |

| 2026-11-16 | 用户（本会话） | 单候选调用与升级兼容 | 首版采用方式 A，通过多次单候选调用生成多个候选，联合生成待真实需求再设计；独立迁移模块将旧记录转至新目录，兼容范围由模块实现控制 |

后续开发按第 7 节阶段顺序和第 8 节验收条件推进，实施前补齐注册项清单、算法状态与结果提交方式，以及旧记录兼容方案。具体改动、验证命令、结果和遗留由 jw-dev 记录，本方案保存设计决定与评审结论。

用户于本会话继续确认：仓库 Recipe 统一改为 `orchestrator.operators` 结构；Rollout 的受管调用直接返回执行数据。已授权在独立 worktree 开始实现。

### 9.1 迁移方案修订与拆分（2026-11-16）

用户先要求更新迁移方案，随后明确将通用能力独立设计。格式识别、目录转换及迁移后独立恢复已转入 D-20261116-1950-run-record-migration；本设计第 7.3 节仅保留编排升级的转换规则。旧跨目录所有权要求由独立方案的目录独立恢复目标替代，其他编排决定保持有效。本次仅拆分文档，不代表实现完成。

### 9.2 Guardrail 快筛职责统一修订（2026-11-17）

用户确认候选快筛彻底收敛到 Guardrail，删除 probe_gate 配置与执行角色，保留 TrainProbe 作为受限训练评估能力，并要求直接按 jw-coding-flow → jw-dev → jw-review 开发。本节续写同一设计，替代此前“统一新配方但保留显式 probe 兼容路径”的决定，不建设旧 probe_gate 记录兼容或迁移机制。第 9 节此前关于可选角色的确认保留为历史决定，其当前效力由本节替代；普通 Python 编排、受管调用、单候选 Mutate 和正式状态职责继续有效。

基线 ed983db2 的 Library 配方为 syntax_check + probe_gate，场景 native_methods.py 已为 gepa_minibatch_guard；两个入口共用 PopulationOrchestrator。上一轮统一了新配方并保留显式兼容路径。本次去除这条分支，使 Library、SearchQA 与 HotpotQA 的 GEPA 只有 Guardrail 快筛路径。ACE/AHE 的多轮、编辑、版本采用和恢复仍为回归边界。

#### 9.2.1 职责、取舍与范围

Orchestrator 安排算子调用、候选范围、搜索推进、结果处理和版本采用。Guardrail 完成一次合法性、去重和可选 Train 效果探测；TrainProbe 只评估绑定父本或候选的授权 Train 任务，允许部分或全部 Train。Gate 按算法要求的报告给出正式验证或归因结论。Runtime 负责权限、执行、预算、固定期限、计量、持久化与恢复。

GEPA 的唯一链路为 Select → Rollout → Diagnose → Mutate → 全种群重复检查 → Guardrail 内部 TrainProbe 与增益判定 → 正式 Gate → 种群准入与最终选择。父本本轮 Rollout 报告复用，候选使用同一批任务；acceptance_criterion 的严格改善和平分语义保持。无效、不完整或不可比报告报告失败，不生成正常拒绝判定；有效低增益拒绝后不安排候选正式 Gate。

此次选择删除双入口，以使配置和执行职责一致；不再承担旧角色运行的恢复义务。代价是旧 probe_gate 配置不能继续执行，应明确报配置错误，而不是静默转换或维护专用兼容代码。TrainProbe 嵌套于 Guardrail，仍共享其首次固定截止时间，报告和用量独立持久化；已完成探测在新运行自身恢复时不得重复评估。历史实验文件与实施记录不改写，其他迁移功能保持原范围。

实施范围包括 Recipe、Kernel、OperatorBindings、Population、专属 TrainGainGate 实现与注册、当前配方及相关测试；同步 S_01/S_04/S_08/S_11/S_21/S_22 和既有实施记录。S_04 仅移除当前角色描述，不改变通用调用事实结构。不上线新的调度、迁移或记录格式。

#### 9.2.2 执行计划与验收

测试用本地确定性 Target/Worker 和真实受管执行器验证流程；真实模型实验不是本项职责完善的必需验收。先确定原断言承接，再删除旧角色专属断言。

| 步骤 | 工作与交付 | 验收条件 |
| --- | --- | --- |
| 1. 盘点职责和引用 | 按生产链、配方、测试、契约、历史材料区分引用，登记旧断言承接 | 保留训练筛选、计量、正式验证、种群及恢复断言，历史文件保持 |
| 2. 删除角色 | 删除角色接受/装配、绑定、编排分支、Kernel 特殊处理、TrainGainGate 实现及注册，删除双探测校验 | 正常配置校验拒绝未知角色；生产执行链不存在 probe_gate |
| 3. 验证唯一路径 | 复用 GEPAMinibatchGuard 和 TrainProbe，验证同批任务、报告关联、严格改善与平分、错误分类及顺序 | 拒绝不运行候选 Gate；快筛接受后正式判定、准入和最终选择正确 |
| 4. 验证恢复与回归 | 覆盖探测完成但 Guardrail 未提交的恢复、固定期限、预算、取消及设施故障；运行 Kernel/Library/迁移及原生场景回归 | 已完成探测不重执行，实际调用次数与用量保持；ACE/AHE 原行为及恢复保持 |
| 5. 同步与检视 | 原地更新设计、当前 Spec、实施记录和生成索引，按固定候选只读检视 | 只有历史说明和未知角色负向测试保留旧名称，无新增历史兼容机制；命令、退出码与最终差异可追溯 |

旧 TrainGainGate 的增益、平分和无效报告断言由 Guardrail 行为测试承接；候选与报告关联、探测后再正式验证、探测保存后中断恢复、种群准入、最终选择和调用次数由 GEPA 集成测试承接；预算、取消、期限与设施故障由真实受管执行测试承接。只删除已退出角色、旧阶段键及兼容执行路径的专属测试。新增配置负向测试证明旧角色明确拒绝，不新增转换或恢复入口。

</details>
