---
id: D-20261105-1420-kernel-runtime
title: 持久化执行与中断恢复方案
type: D
slug: kernel-runtime
status: in-development
approved-date: '2026-11-14'
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-05'
updated: '2026-11-24'
domain: core
modules:
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/substrate/process
- src/corsi/substrate/storage
- src/corsi/substrate/metering
- src/corsi/substrate/sandbox
- src/corsi/substrate/telemetry
- src/corsi/migration
files:
- src/corsi/kernel/runtime.py
- src/corsi/kernel/state/journal.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/substrate/storage/archive.py
- src/corsi/substrate/storage/_archive_storage.py
scope: 持久化执行与中断恢复、ProcessProbe、范围关闭与平台终止确认
related:
- D-20261114-1123-corsi-doctor
- D-20261105-1420-basic-operators
- D-20261105-1541-recipe-assembly
- D-20261105-1420-call-metering
- D-20261105-1938-runtime-logging
- D-20261114-1532-corsi-sandbox
- D-20261116-1950-run-record-migration
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
- D-20261117-1528-corsi-experiment-composition
- D-20261119-1507-neutral-runtime-names
- D-20261117-1138-durable-concurrency-events
- D-20261105-1420-snapshot-management
supersedes:
- D-20261105-1420-snapshot-management
- D-20261105-1938-runtime-logging
- D-20261105-1420-call-metering
- D-20261114-1532-corsi-sandbox
- D-20261116-1950-run-record-migration
---

# 持久化执行与中断恢复方案

内核为每个逻辑调用保存输入、实际执行和提交结果，使编排在中断后能够继续同一次尝试。底座管理资源、隔离、计量与证据。

[快照提交](../../../specs/corsi/S_02_snapshot-management.md) · [已提交事实](../../../specs/corsi/S_04_version-records.md#73-完整调用终态) · [并发后处理与恢复](../../../specs/corsi/S_07_kernel-runtime.md#72-停止与恢复)

## 受管调用与候选提交

以默认演进的 Optimize 为例。编排以尝试、阶段和阶段内位置建立稳定调用 key，受管运行时绑定输入并登记执行。调度器管理并发槽，正式执行受截止时间和预算限制。逻辑调用可对应多次物理执行，每次执行各有身份和结束证据。并发组按原输入位置消费结果，完成顺序可以不同。max_operator_calls 限制逻辑调用，max_active_workers 限制实际执行。Rollout 的算子执行结束后，框架评估可以独立获得实际执行额度，逻辑调用继续保留，直到后处理和提交都结束。 [内核](../../../../../src/corsi/kernel/runtime.py) · [调度器](../../../../../src/corsi/kernel/scheduling.py) · [编排运行时](../../../../../src/corsi/orchestration/runtime.py)

底座从父快照构造可见视图，为编辑器提供临时工作区。Scope 统一解释可见、可写和排除路径。执行结束后重算实际 Diff，验证增删改，再将合法改动和父本隐藏文件组合成完整候选。快照保存、阶段提交和晋升是独立边界。用实际 Diff 作提交依据可约束通过不同工具产生的写入。 [快照](../../../specs/corsi/S_02_snapshot-management.md) · [Scope](../../../specs/corsi/S_03_surface-permissions.md)

## 隔离、资源与计量

Scope 贯穿视图和提交。进程档使用受管进程和限定载荷，容器档由可信 Broker 管理容器、网络与模型网关。隔离条件不足时按配置报错。执行器先确认实际执行结束，调用方保存应留的产物，再回收临时工作区。 [沙箱](../../../../../src/corsi/substrate/sandbox) · [受管执行](../../../specs/corsi/S_10_managed-execution.md)

请求上限控制单次模型调用，运行硬预算控制后续派发，方法可以另有评测次数阈值。已放行的请求仍须收尾，保存已知用量、部分响应和失败证据；缺计量时保留未知标记。取消、预算耗尽和截止时间保留各自的终止原因。 [计量](../../../specs/corsi/S_06_call-metering.md)

## 执行事实、事件与运行日志

| 记录 | 来源与消费者 |
| --- | --- |
| 输入身份、执行开始和结束、产物引用、阶段和尝试终态 | 内核与正式归档保存，恢复和候选谱系从这里重建。 |
| 调度、子进程、容器与模型事件 | 底座校验来源并关联调用及执行身份，进度可以解释等待、运行和收尾。 |
| 诊断日志、stdout、stderr 与 SDK 轨迹 | 日志层按调用范围归集与脱敏，供诊断和展示。 |

主进程把正式事实写入 archive.jsonl，Journal 保存冻结输入、状态和待核对产物。Worker 上报的过程事件携带 run、call 与 execution 身份，执行器按授权核对，并在结束时尝试收集剩余事件。观测流可分段保存，日志发布失败时恢复仍依据正式执行和提交记录。 [归档](../../../../../src/corsi/substrate/storage/archive.py) · [版本记录](../../../specs/corsi/S_04_version-records.md) · [日志](../../../specs/corsi/S_14_runtime-logging.md)

## 中断恢复与记录迁移

一道题的 execute 已提交、grade 尚未完成时，评估器读取已保存输出并继续判分。若进程随后中断，恢复先取得运行所有权、核对冻结配置与旧执行结束证据，再检查阶段结果。已提交且身份匹配的调用复用；产物存在、提交缺失时按受管协议核验；旧执行未结束或状态不确定时阻止重复派发。可重复的请求仍可能物理重试，例如远端已处理但回执丢失。下游 Gate 从原报告继续，只有正式接受事件才使候选进入可选集合。 [恢复](../../../specs/corsi/S_07_kernel-runtime.md) · [评估](../../proposals/D-20261105-1420-evaluation-engine/design.md)

跨阶段证据从成功提交的生产调用读取。恢复先按照原调用键解析具名产物并核对摘要，再交给消费者。这样一次 ACE 反思已提交而 tally 尚未开始时，可以从原反思继续。方法规定谁需要证据，底座保存可核对的生产身份和内容。 [受管产物与可见性](../../../specs/corsi/S_10_managed-execution.md) · [方法证据交接](../D-20261116-1028-evolution-orchestrator/design.md#gepaace-与-ahe-的方法设计)

旧运行继续受原实现身份和已提交事实约束。显式迁移在独立目录识别受支持格式、核验产物和可恢复边界后发布新目录，源运行仍可追溯。配置别名由装配解释，已冻结运行的兼容由迁移与恢复协议决定。 [记录迁移](../../../specs/corsi/S_22_run-record-migration.md) · [装配](../D-20261105-1541-recipe-assembly/design.md)

验收应核对评分失败后 Target 的实际执行次数、终态提交前后的调用身份，以及越权 Diff 和旧执行未确认结束时框架如何保护状态。

## 历史决定与评审

各项决定的评审记录见下列原设计。

- 模型计量、费用与未知用量保护。[模型接入、计量与预算方案](../../archive/D-20261105-1420-call-metering/design.md)
- 正式事实、诊断日志、脱敏及恢复边界。[运行日志与执行事实补齐设计方案](../../archive/D-20261105-1938-runtime-logging/design.md)
- Scope、受管进程、可信 Broker 与模型网关。[CO-RSI 沙箱隔离设计方案](../../archive/D-20261114-1532-corsi-sandbox/design.md)
- 旧归档格式识别、验证后发布、独立恢复。[运行记录版本迁移设计](../../archive/D-20261116-1950-run-record-migration/design.md)
- 提交复用与恢复。[FlashRSI 主表 MiniAgent 的 C 侧适配](../../archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)
- 冻结兼容与恢复。[实验方法与数据配置分离](../../archive/D-20261117-1528-corsi-experiment-composition/design.md)
- 旧运行身份与恢复义务。[实验运行代码按职责命名并兼容历史配置](../../archive/D-20261119-1507-neutral-runtime-names/design.md)
- 并发、资源结束、统一事件与恢复；并发调度与调用身份；执行结束与公共预算。[Durable 运行、并发调度与统一事件体系设计](../../archive/D-20261117-1138-durable-concurrency-events/design.md)
- 完整快照、Scope、物化及真实 Diff。[快照、受限视图与候选提交方案](../../archive/D-20261105-1420-snapshot-management/design.md)

<details>
<summary>原方案正文、取舍与历次评审</summary>

本文保留设计形成时的方案与基线分析，不作为最新实现状态。第二批实施、取舍落实和验证见 [feature](../../../features/F_20261114_1737_stage-timeouts-retries.md)；当前契约见相应 Spec。历史日期记录中的 draft/proposals 表示当时状态，现阶段以 frontmatter 为准。

本文说明相关行为契约的技术实现与设计取舍。先阅读[整体架构](../../architecture.md)了解模块关系，再按本文的正常流程和失败路径核对方案。

## 1. 背景、目标与范围

运行可能在请求发出、结果生成、产物保存和正式提交之间中断。单独保存当前阶段无法说明外部执行是否结束，也无法判断结果能否复用。恢复需要同时核对执行生命周期与正式事实。

方案以 Archive 保存业务事实，以 Journal 保存运行恢复所需的输入和结果引用，以 ProcessExecutor 管理实际执行。目标是在明确的提交边界继续运行，同时保留全部执行、失败和开销。本方案覆盖记录保存、受管执行、阶段提交与恢复的协作；评测项如何重试由评估方案定义。

## 2. 约束与前提

run、attempt、evaluation 是逻辑身份，实际执行使用独立 execution_id，正式记录使用 record_id。运行与评估恢复沿用原逻辑身份；实际重执行分配下一序号。各身份、计数和截止时间的契约由关联 Spec 维护。

同一 run 只有一个调度者和正式记录写入者。可重复操作由调用方明确声明，不能从缺少结果推导外部操作尚未生效。受管执行依赖 POSIX 进程与文件锁；系统级文件隔离属于独立边界。

在途登记指已经获准、尚未完成登记的启动；停止接收后不得新增。

本设计约束仍是有界进程范围保证：范围停止接收后拒绝新登记申请和新启动，等待此前已接受的登记完成或撤销，再终止已登记范围。主动 setsid/setpgid 或 Job breakaway 逃离登记范围不在保证内；该方案不增加 cgroup/Job 强隔离或 OS 文件沙箱承诺。

已核实源码事实（HEAD 12cdf868）：`CO-RSI/v1_mvp/src/corsi/kernel/execution.py:132` 收集 child-scopes，`:136` 调用 ps，`:141` 在一次无 live 结果时退出观察循环。下文的观测确认条件、登记关闭和平台后端均是目标细化，不表示当前实现已具备。

## 3. 总体方案与取舍

恢复需要同时回答业务提交到了哪里、外部执行是否结束。方案分别管理正式事实与进程生命周期，再以稳定身份关联二者。

### 3.1 正式记录与派生进度

archive.jsonl 作为事件权威，接受版本和查询索引由有效记录重建。Journal 将运行输入、阶段结果和原事件内容保存为不可变 JSON，再登记产物引用。这样不需要同时提交另一份当前阶段或当前版本指针。

代价是恢复时需要读取事实并核对引用。相比只保存整次 attempt 终态，阶段产物更细，但能够复用已经完成的模型请求和评测输出。保存的是业务数据，运行中的客户端与 Python 调用栈在恢复时重建。

### 3.2 幂等保存与外部执行分开

调用方在首次提交前固定 record_id、时间与事件内容。相同身份和内容重提返回原记录，不同内容报冲突，解决写入成功但响应丢失的不确定性。模型请求的物理执行不因此获得恰好一次保证。

损坏尾部通过显式包装保留原字节。直接丢弃会丢失诊断依据，补造字段又会制造业务事实。包装只恢复可读格式，原事件是否完成仍须由调用方核对。

### 3.3 监督进程与结束证据

执行器为工作进程建立独立进程组，由监督进程观察取消、截止时间及调度者连接。即使组长已经退出，监督进程仍处理后台成员，并在确认结束后发布完成证据。

运行锁负责调度权，执行锁和结束证据负责具体执行，二者不能互相代替。这增加了监督进程及记录文件，但使调度者崩溃后的子进程收尾具有明确责任方。逃离进程组的执行不属于该机制的保证范围。

完整观测指后端成功返回、结果未截断、可解析且覆盖全部已登记范围；任一条件不满足即为观测失败，不能确认范围为空。

ProcessProbe 是执行器及预检共用的进程观察能力，负责报告完整观测或明确错误，不能把观察失败编码为空集合。Linux 使用 `/proc`；macOS 使用 `libproc`，`ps` 仅作为回退；Windows 第一批通过 Linux 容器，原生 Windows 单独评估。测试使用 FakeScope 注入成员和观察错误，但平台可用性仍需真实环境验证。本次文档任务未复测 macOS libproc，不作新增平台验证结论。

平台原生探针减少外部命令解析依赖；仅 ps 的方案保留为受限回退，psutil 统一 API 也不能代替范围关闭协议。cgroup/Job 需要不同权限及隔离承诺，留后续独立评估。doctor 只消费探针可用性和主动自检结果，不另实现终止算法。

## 4. 详细设计

下面按事实保存、阶段提交、实际执行与恢复继续的顺序说明交接。业务终态由内核提交，进程结束由执行器确认。

### 4.1 对象与数据布局

Kernel 持有运行配置、调度锁和底座对象。Journal 绑定 Archive，以稳定键保存运行事实。ProcessExecutor 持有执行记录目录；ManagedEvaluation 将 Target 和 Benchmark 调用转换为受管执行请求，并把执行结果映射回评估错误分类。

Archive 管理 archive.jsonl、产物引用与内存索引；详细结果先保存为不可变文件，事件再引用。每个执行目录按 execution_id 的摘要定位，内部请求、归属、结果和结束证据分别保存。请求载荷定义调用内容，结束证据定义进程终态，结果载荷定义可供业务校验的输出。

### 4.2 事件保存与尾部修复

`Archive.append(event)` 在串行写入范围内检查身份及引用，分配 sequence，编码完整 JSON 行，刷新缓冲并同步文件；文件创建与替换按存储层处理目录项同步。只有同步成功才向调用方确认并更新可用索引。

发生写入或同步错误时暂停追加，重新检查原身份和文件尾部。已保存完整事件可以按原身份重提；损坏尾部由 `repair_tail()` 在临时文件中保留完整前缀并添加 corrupted_record，再完成替换。完整 JSON 的契约错误与文件中间损坏直接报错，不使用尾部修复。

### 4.3 阶段执行与提交

`Kernel.run(root)` 取得运行锁，核对初始化身份，恢复截止时间与用量，再核对未结束执行。初始化和基线同样具有提交边界。每阶段经 `Journal` 固定开始事实和输入，通过执行器取得结果，经校验后登记 stage_result。

```mermaid
sequenceDiagram
    participant K as Kernel
    participant J as Journal 与 Archive
    participant E as ProcessExecutor
    K->>J: 保存阶段输入与执行开始事实
    K->>E: execute 实际执行身份
    E->>E: 保存请求并启动监督与工作进程
    E->>E: 保存结果并确认所属进程结束
    E-->>K: 返回可复用结果或明确失败
    K->>K: 校验结果及业务关联
    K->>J: 保存结果产物与 stage_result
    J-->>K: 正式提交完成
```

结果产物与 stage_result 不是跨文件原子事务。Journal 使用确定键定位已保存结果；恢复会核对原结果后补齐提交。候选快照、评估和 Gate 决策分别提交，正式接受终态就绪后才重建候选的父本资格。

#### 4.3.1 六阶段共用默认时限，按需覆盖长阶段

第二批目标是在保留全局 `loop.stage_timeout` 的前提下，让长阶段获得明确时限，并让恢复沿用同一截止时间。当前 `runtime.py` 的阶段调用仅在 `stage == "guardrail"` 分支保存 `{key}:deadline`；其他阶段把 run deadline 交给执行器，由每次 execution 的启动时间加全局时限计算截止时间。因而“所有阶段恢复均不刷新阶段时限”是本次目标，不能作为当前实现事实。

`loop.stage_overrides` 是可选映射，键允许 `select`、`rollout`、`diagnose`、`mutate`、`guardrail`、`gate`，值为只含 `timeout` 的映射。仅推荐为 `diagnose`、`mutate`、`guardrail` 三个长阶段配置；其他阶段通常继承全局值。`timeout` 单位为秒，必须为有限正数，排除布尔值；未知阶段、未知字段、空覆盖项或非法值在 Recipe 数据校验时拒绝。缺省或空映射均表示全部继承。配置归一化和 run identity 归 Recipe，本节拥有运行时语义。

Kernel 在每个 attempt 的逻辑阶段首次执行前确定 `effective_timeout`：有覆盖时取 `override.timeout`，否则取 `stage_timeout`；再固定 `stage_deadline = min(首次开始时间 + effective_timeout, run_deadline)`；没有 run deadline 时只采用前一项。Journal 先持久化该阶段的生效时限、首次开始时间及 deadline，再保存 execution 开始事实并派发。持久化失败不启动执行。阶段键不包含重试序号，所有后续 execution 使用同一个 deadline；Guardrail 的 probe 继续受这个 deadline 约束。

恢复先复用已提交结果，或核对并补交已保存的完整结果；需要实际执行时才检查剩余时限。截止时间已到则停止新增执行，保存超时原因及已发生用量。停机、重试等待、重建客户端均不刷新 deadline。执行收尾仍使用 §4.4 的独立清理期限，阶段超时或 run 预算耗尽不能跳过终止确认。此处的“阶段时限”只覆盖算子阶段及其绑定能力；正式 evaluation 仍遵循其既有时限，不把六阶段覆盖值变成另一套评估重试配置。

#### 4.3.2 超时停止与可恢复故障分开

重试继续由全局 `loop.max_retries`、算子 `retry_safe` 与错误类型共同决定，不新增按阶段的 `max_retries`。阶段超时是停止条件，不自动重试。仅当旧执行已确认结束、无可复用结果、错误明确属于可安全重复的执行故障、算子声明 `retry_safe=true`，且剩余次数及原 deadline 均允许时，才保存下一 execution 序号并重执行。预算耗尽、取消、策略拒绝、非法输出与执行状态未知均不能借重试绕过。

`preparation` 继续使用全局 `stage_timeout` / `max_retries`，不读取六阶段覆盖，也不新增独立配置；等实际数据再决定是否拆出。六阶段固定 deadline 的本次变更不顺带重写准备步骤的计时协议。预算仍是 run 级：派发新请求或进入下一阶段前先收集、持久化可见用量，再按 [计量方案](../../archive/D-20261105-1420-call-metering/design.md)检查 settled 事实。阶段是结算检查点，不拥有阶段级预算；在途请求可完成并继续结算。

### 4.4 执行监督与恢复查询

`ProcessExecutor.execute(...)` 保存请求和有效截止时间，把执行锁与调度者连接交给监督进程。工作进程根据实现描述创建对象、恢复参数和候选能力，执行方法并保存编码结果。模型能力及证据写入能力在工作进程中重新构造。

监督进程监听取消标志、截止时间及连接断开；需要结束时终止所属进程组并等待组长，继续查询存活成员，确认后写 finished.json。即使工作方法正常返回，也需要完成后台成员检查。超时或查询失败导致无法确认时，恢复入口报告 ExecutionUncertain。

`recover(execution_id)` 先检查执行锁和结束证据，再检查结果身份。`reconcile()` 对已有请求执行相同核对。仅有 result.json 不能绕过结束检查；调度者退出但完整结果已保存且结束状态允许复用时，可以交付原结果。

#### 4.4.1 范围生命周期与登记

本节、状态表及 PP-01 中的“在途登记”均采用 §2 的定义。范围管理者拥有登记状态；所有启动方须遵守同一范围关闭边界。范围从开放进入停止接收后，拒绝新登记申请；关闭前已接受的登记可以完成或撤销。尚未启动的进程取消启动，已启动的进程完成归属登记并纳入清理。登记和启动许可必须共同受范围状态约束，不能出现关闭后仅凭旧登记许可启动的新进程。

| 状态 | 允许动作及转换条件 |
| --- | --- |
| 开放 | 接受登记和启动；原生 Agent 子范围先登记再启动 |
| 停止接收 | 拒绝新登记申请和新启动；等待已有登记完成或撤销，无法确认则不推进成功 |
| 终止中 | 终止登记范围并循环完整观测；发现新成员再次终止 |
| 确认空 | 连续两次完整观测为空，且直接子进程已 reap；允许发布终止确认 |
| 关闭 | 按结束证据释放范围；所需证据保存后才清理归属资源 |

停止接收后的新登记申请被拒绝；绕过关闭规则完成登记或启动属于违约；完成此前已接受的登记不属于违约。发生违约时，结果保持未确认；已知违约成员仍尽力终止并列入残留，不把违约忽略为正常空范围。子范围注销以其终止确认为条件，不能在主命令返回时立即删除登记。登记来源、范围 ID 和进程身份必须可关联，避免将 PID 数值单独当归属证明。

#### 4.4.2 观测、终止与证据

本节“完整观测”统一采用 §3.3 的四项条件。收尾使用独立于业务 deadline 的清理期限；即使业务已超时，也必须给终止和回收明确的有界窗口。循环为终止已知 live 成员、完整观测、按结果继续：观察到成员则重置空观测计数并再次终止；连续两次完整观测为空才确认。两次之间不得恢复范围登记或启动许可。

观测失败、权限不足、结果截断、解析失败都按未确认处理，不记为空；超过清理期限后报告 ExecutionUncertain，禁止替代执行和资源清理。僵尸不计 live，但直接子进程仍须 reap；不能以观察不到 live 代替父进程回收责任。

终止确认与业务结果分开记录：结束证据保存 backend、范围 ID、完整观测次数、最后观测、残留、错误及确认状态，恢复按结束证据核对；业务结果仍由调用方校验。结果文件存在、退出码 0 或函数返回均不代替范围终止确认。

### 4.5 中断窗口与继续位置

阶段已经提交时直接读取原结果；完整执行结果已保存而阶段未提交时，经原校验完成提交；没有可复用结果时，确认执行结束后按剩余额度重执行。状态仍不确定时停止推进并保留证据。

Mutate 重执行从原父本重新物化。评估阶段交回评估引擎，已有输出只补判分，已有终态不重跑。执行序号在启动前保存；启动未确认而需要重跑时仍占用下一恢复额度，避免重启刷新次数。

### 4.6 配置、停止与资源

配置及实现身份在初始化时固定。恢复核对这些值，发现影响行为的变化则要求另建运行。run 和 evaluation 的截止时间跨停机保持不变，单次执行时限受其约束；累计用量从正式计量事实恢复。

用户取消、预算耗尽和到达截止时间停止新增工作。已开始执行仍完成结束确认与必要证据保存；调用方随后清理工作区。保存失败保留已取得结果，处理原提交而非重发外部请求。最终审计独立追加事实，不改写已经提交的演进终态。

正常返回、异常、超时、取消及调度者退出都走同一范围收尾；不得因业务成功提前清理 child-scopes 或工作区。重复收尾先核对已有结束证据；状态未知保留诊断与归属，禁止从不完整证据推定可重执行。清理期限默认 5 秒，不能沿用已过期业务 deadline 跳过回收。

## 5. 影响与兼容

### 5.1 第二批阶段时限兼容

第二批实施先扩展 Recipe 归一化及 Kernel 配置传递，再把 Guardrail 的逻辑阶段 deadline 保存扩展到六阶段，最后核对重试、probe、模型派发及预算检查点。省略覆盖时仍采用原全局默认秒数和重试次数；恢复时限不刷新的行为修正仍然生效，不承诺保留旧的重复计时行为。旧运行不得在恢复时改写配置或追加新的时限。

旧记录已有阶段 deadline 时直接复用；旧阶段已执行但缺少 deadline 时，不以恢复时刻补造起点。待决问题：开发前明确哪些旧开始事实足以可靠重建首次时限，以及是否需要显式版本迁移。不能可靠核对时停止该运行的自动继续并保留证据；尚未开始的阶段可按保存的全局配置首次固定时限。S_07/S_11 的第二批契约同步留开发交接，本次只修订 D；第一批 S_10 及 doctor 的准入与终止规则保持原范围。

### 5.2 既有恢复与结束保证

本方案同时支撑事实记录、演进运行与受管执行三份契约，并为评估提供恢复底座。Archive 管保存保证，Kernel 管业务推进，ProcessExecutor 管执行终止；任何一层都不根据另一层的单一文件推断全部完成。

运行恢复依赖原配置、实现身份和持久化编码。实现升级改变这些条件时明确拒绝混用，保留原运行用于追溯。Recipe 的公共装配与初始化交接由 [Recipe 方案](../D-20261105-1541-recipe-assembly/design.md)补齐；该入口待实现，完整 CLI 另行设计。

实施顺序是先定义范围登记与观察结果，再接入平台 ProcessProbe、执行器和原生 Agent 子范围，最后接入 Recipe 组件检查及 doctor 自检。已有正式业务记录保持不变；旧结束证据缺少新增观测字段时不能伪造两次观测证明，恢复先复查原执行锁、可追溯的进程身份及全部登记范围；确认旧 Worker 与受管子进程当前均已结束后，单独保存复查证据并继续。旧记录保持原样，复查不伪造历史检查；成员仍在运行或归属、观测无法确认时报告 ExecutionUncertain 并保留现场。

文档同步计划：S_10 补充范围状态、在途登记、完整观测、独立清理期限、平台后端和结束证据；S_07 继续引用“未确认不重执行”，不复制算法。本次修订 D，并将相关 Spec 同步为目标契约（待实现），仍待评审/实施。这是对既有结束保证的细化，不是新的强隔离承诺。

## 6. 验证设计与通过条件

验证在执行开始前、结果发布后、stage_result 提交后以及接受终态提交后分别注入进程退出。恢复后核对执行调用数、原逻辑身份、阶段记录、候选资格、累计用量和固定截止时间。

- 用真实后台子进程测试超时、取消和调度者退出，确认结束后才允许清理与重跑。
- 保留结果但缺少结束证据，恢复必须报告不确定；不能仅因文件可读而继续。
- 相同事件重提只产生一个 sequence；不同内容复用身份报冲突。模拟同步失败后以原身份核对。
- 对不完整 UTF-8 尾部执行修复，原字节可取回，完整记录不变，包装记录不进入业务终态汇总。
- 恢复已提交阶段不重新调用模型；Gate 接受后中断不重复晋升，停机不会延长总截止时间。

记录故障可用受控文件操作注入；终止保证必须在真实受管进程环境验证。业务状态与执行状态分别观察。

新增计划采用可控登记时序与真实子进程分别验证，FakeScope 用于故障分支，不替代平台终止证据。

| ID | 故障或顺序 | 通过条件 |
| --- | --- | --- |
| PP-01 | 关闭与在途登记并发，Agent 先登记后启动 | 停止接收后不新启动；等待在途登记；迟到违约保持未确认 |
| PP-02 | 观测先空后非空、终止后出现新成员 | 发现成员再次终止；只有连续两次满足 §3.3 全部条件的空观测才确认 |
| PP-03 | 权限不足、截断、解析失败、后端错误 | 任一不满足 §3.3 条件均不计为空，deadline 后未确认，不启动替代执行或清理工作区 |
| PP-04 | 业务超时、主进程退出、僵尸及后台成员 | 清理使用独立 deadline；直接子进程 reap；后台成员确认结束 |
| PP-05 | Linux /proc、macOS libproc 及 ps 回退 | 对应真实平台分别记录完整观察和终止证据；原生 Windows 不声称支持 |
| PP-06 | 业务成功但结束未知、旧结束证据恢复 | 业务结果不掩盖终止失败，新增证据字段及残留可核对，旧证据不补造 |

第二批验证在开发阶段执行，使用可控时钟、明确的执行故障与 Journal 提交窗口观察实际派发次数。

| ID | 场景 / 操作 | 通过条件 |
| --- | --- | --- |
| ST-01 | 六阶段分别配置覆盖与继承，run deadline 短于阶段时限 | 执行器取得正确有效值；阶段首次派发前保存封顶后的 deadline |
| ST-02 | deadline 保存后、执行开始后分别中断再恢复 | 沿用同一 deadline；停机耗时计入；未保存 deadline 时没有派发 |
| ST-03 | 可恢复故障、retry_safe=false、超时、取消、预算耗尽 | 仅安全故障可在全局剩余次数内重试；重试 deadline 不变；超时不产生下一 execution |
| ST-04 | 已完成结果待提交、旧阶段缺 deadline | 已确认结果补交不重发；无法还原旧时限时明确停止，不从当前时间重算 |
| ST-05 | preparation 与未配置覆盖的旧 Recipe | 准备仍消费全局值；六阶段采用全局默认；没有独立 preparation 或阶段预算字段 |
| ST-06 | 阶段结束尚有计量待保存，或 settled 刚好达到限额 | 保存失败不推进；达到限额不进下一阶段；在途消耗继续登记且可超过限额 |

## 7. 已知限制

单一运行的调度是串行的，记录文件不支持任意多进程并发追加。平台和进程组边界见 S_10。远端请求结果丢失时可能需要新的物理请求，所有可观察消耗均保留；不可安全重复的外部操作停止自动恢复。

原生 Windows、主动逃离登记范围及强隔离均不在第一批保证内。观察后系统仍可能变化，保证依赖关闭范围的启动/登记协议；不遵守该协议的第三方进程不能由两次空观测获得无限期保证。清理期限默认值与旧证据兼容策略需在开发前细化确认。

## 8. 参考、接口定位与设计修订

行为契约：[版本与演进尝试记录规约](../../../specs/corsi/S_04_version-records.md)、[三分评估引擎规约](../../../specs/corsi/S_05_evaluation-engine.md)、[演进运行与恢复规约](../../../specs/corsi/S_07_kernel-runtime.md)、[受管执行规约](../../../specs/corsi/S_10_managed-execution.md)。规则、默认值和错误语义由这些 Spec 分别维护。

关键实现定义：[runtime.py](../../../../../src/corsi/kernel/runtime.py)、[journal.py](../../../../../src/corsi/kernel/state/journal.py)、[execution.py](../../../../../src/corsi/kernel/execution/supervisor.py)、[evaluation.py](../../../../../src/corsi/kernel/evaluation/managed.py)、[archive.py](../../../../../src/corsi/substrate/storage/archive.py)、[_archive_storage.py](../../../../../src/corsi/substrate/storage/_archive_storage.py)。这些链接用于定位已有接口；验证设计规定预期通过条件，实际执行证据独立记录。

工程来源沿用原调研的固定版本及核查范围，参考项目仅作机制依据。本轮未重新执行参考项目或核验在线资料。

- [RSIHub archive.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/archive.py)：追加事实、按代汇总及多次评估组织。
- [RSIHub driver.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/driver.py)：工作区锁、失败记录及正式决策衔接。
- [FlashRSI 记录写入](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/_records.py)：独立产物记录及凭据脱敏。
- [AWS 幂等 API 原理](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)：稳定请求标识、重复请求等价响应及参数冲突校验。
- [Python 文件同步](https://docs.python.org/3/library/os.html#os.fsync) 与 [Linux fsync](https://man7.org/linux/man-pages/man2/fsync.2.html)：程序缓冲刷新、文件同步和目录项持久化的区别。
- [RSIHub driver](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/driver.py) 与同版本 `runtime/process.py`：单调度者锁、从已保存候选继续 Gate、进程树终止。
- [Hermit trainer](https://github.com/Infini-AI-Lab/hermit/blob/9681c3d49e2305808bb34f5ca884e6ac3c1d0864/hermit/trainer/trainer.py)：恢复上个完整步骤及预算状态。
- [agent-core](https://gitcode.com/openJiuwen/agent-core)：本地版本 `5a35c39f0163a4e6190800df53ad7e24848756eb` 的 `openjiuwen/rsi/artifact_rsi/program_opt/state.py`，用于核对恢复读入与原子状态文件的职责。
- [LangGraph 检查点](https://docs.langchain.com/oss/python/langgraph/checkpointers)与[故障处理](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)：同步持久化、已完成子任务复用及外部操作结果不确定性。采用相关行为设计，不引入其运行时依赖。

2026-11-05：按用户确认的语义组织调整，将关联契约的技术机制集中到本方案。保留原设计标识和既有选择；本稿等待内容复核。

2026-11-14，用户对话确认第一批文档归属；本稿将进程探针、范围关闭、终止确认与平台后端细化到本设计。保留 proposals/draft 和原作者，不新增 approved；设计确认不表示上述验证已执行。环境检查消费者见 [D-20261114-1123-corsi-doctor](../../archive/D-20261114-1123-corsi-doctor/design.md)，组件消费者见 [D-20261105-1541-recipe-assembly](../D-20261105-1541-recipe-assembly/design.md)。

## 高阶算子关联：高阶阶段能力与受控历史扩展

关联设计：[六步算子与策略组合](../../archive/D-20261105-1420-operators/design.md)（D-20261105-1420-basic-operators）。2026-11-05 用户确认详细规则并授权开发；既有其他设计决定继续有效。

本节定义用户确认的运行扩展与跨进程交接。既有单调度者、阶段输入持久化、受管进程结束确认和正式接纳规则继续有效。

Select 需要正式版本的可比多指标及成本摘要；Rollout 需要有效缓存的公开 Train 统计；定向修改和去重需要筛选后的历史摘要。由内核构建受控投影，并在首次阶段执行前固定，恢复沿用原输入。不可通过历史原因、诊断正文或文件内容旁路暴露 Gate 私有资料、Protected 或 Sealed。

Diagnose 的 model 与证据保存能力复用工作进程构造方式。DiagnoseContext 增加可选 record 字段，旧编码省略时使用 None；工作进程按与 Mutate 相同的机制注入 model/record。

Guardrail 的 TrainProbe 需要跨进程调用评估服务，但正式记录仍由唯一调度方写入。工作进程发布请求文件，Kernel 校验父子范围和 Train 任务集合后执行，持久化结果后发布响应。身份由 attempt、快照和归一化任务集合确定；恢复复用完成结果。Guardrail 保存初始截止时间，重跑与嵌套调用不得重置；取消和预算通过同一评估链路传播。算子不直接写 Archive。

新增验收包括模型与探测完成后的故障窗口、重复请求不重复计量、阶段恢复保持原历史投影、父本/候选及 Train 范围校验。历史摘要的字段与兼容默认值由 S_01 维护。

### 2026-11-14 已确认边界

用户在当前对话确认：关闭后允许此前接受的登记完成或撤销，禁止新启动；旧结束记录缺少新增字段时先复查当前状态，确认该旧执行及其全部受管子进程、登记范围已结束后允许恢复，否则保留现场并报告未确认。对应目标契约写入 S_10，尚未形成实施结果。

2026-11-14，后续已将相关 Spec 同步为目标契约（待实现），仍待评审/实施；本次同步不表示批准。

### 2026-11-14 开发授权与参数确认

用户审查并完善当前 Design/Spec 后明确授权开始实现。主动范围自检和组件检查各 5 秒，独立清理期限 5 秒；容器探测 30 秒并显式指定已有本地镜像；模型探测 30 秒、最多 16 个输出 token、单次无重试，多个模型引用时显式选择。实际实施及验证另归 feature 记录。

2026-11-14（第二批修订）：按本次用户给定决定补充 §4.3.1–4.3.2、第二批兼容策略和 ST-01–ST-06。保留原作者和状态，不新增审批记录。非目标为阶段级重试配置、阶段预算、独立 preparation 配置、阶段内调用栈恢复和强隔离；旧 deadline 迁移证据仍待开发前核对。

2026-11-14（文档规范核对）：approved-date 对应用户明确授权依据本方案开发的日期；不表示独立人工安全评审或交付验收通过。方案基线保留历史语境，实施证据由关联 feature 维护。

</details>
