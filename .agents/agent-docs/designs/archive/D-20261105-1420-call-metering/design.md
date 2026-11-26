---
id: D-20261105-1420-call-metering
title: 模型接入、计量与预算方案
type: D
slug: call-metering
status: superseded
approved-date: '2026-11-14'
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-05'
updated: '2026-11-23'
domain: core
modules:
- src/corsi/substrate/metering
- src/corsi/contracts
files:
- src/corsi/substrate/metering/model_client.py
- src/corsi/substrate/metering/agent_core_meter.py
- src/corsi/substrate/metering/llm_meter.py
- src/corsi/substrate/metering/pricing.py
- src/corsi/kernel/execution/worker_model.py
scope: 模型接入、计量与预算方案
related:
- D-20261105-1420-basic-operators
- D-20261105-1420-kernel-runtime
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-kernel-runtime
---

# 模型接入、计量与预算方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 模型计量、费用与未知用量保护。[隔离、资源与计量](../../active/D-20261105-1420-kernel-runtime/design.md#隔离资源与计量)

本文保留设计形成时的方案与基线分析，不作为最新实现状态。第二批实施、取舍落实和验证见 [feature](../../../features/F_20261114_1737_usage-budgets.md)；当前契约见相应 Spec。历史日期记录中的 draft/proposals 表示当时状态，现阶段以 frontmatter 为准。

本文说明相关行为契约的技术实现与设计取舍。先阅读[整体架构](../../architecture.md)了解模块关系，再按本文的正常流程和失败路径核对方案。

## 1. 背景、目标与范围

模型调用可能发生于优化、目标执行或判分，也可能在失败后发生新的请求。只统计成功输出或只汇总一个 Token 数值，会丢失用途和恢复开销，导致目标推理成本与研发成本混淆。

方案只累计提供方或本地模型网关返回的可见 usage，将其持久化后用于 run 级预算和报告。Token 是主预算，费用是可选预算；缺 usage 记录 `usage_unknown` 并输出 WARN，不因缺失本身停止运行。本文先说明当前差异，再定义计量来源、结算边界及失败处理。

2026-11-14 开发前基线：`llm_meter.py` 已支持已知小计、完整程度、幂等保存和已登记用量检查，但 `record(token_usage=None, automatic=False)` 直接返回，尚不记录外部缺用量警告。`external_agent_meter.py` 当前在已有 incomplete_usage 时抛出 BudgetExhausted；MiniAgent profile 网关也把缺 usage 当错误停止。这些路径需改为本次单一标准，不能据现有代码推断目标行为已经实现。`kernel/worker_model.py` 收集 Worker 事实；实际文件不在 substrate 下。来源见 [external_agent_meter.py](../../../../../src/corsi/substrate/metering/external_agent_meter.py) 和 [profile 网关](../../../../../src/corsi/agents/miniagent/profiles/flashrsi_searchqa/model_gateway.py)。

本次非目标为 tokenizer/字符估算兜底、费用绝对硬上限、在途预留、阶段级预算和隐藏调用反推；不增加 `strict` / `observed` 两套模式。Target 的 requires_usage 契约独立保留，详见 §4.6。

## 2. 约束与前提

现有用途与去重契约参考 S_06；本次新增标记及 WARN 语义是目标变更，S_06 尚未同步。默认模型后端使用 agent-core，CO-RSI 保留自己的运行身份、版本记录和调度。客户端配置明确超时、重试及单次输出额度；累计预算与单次输出上限独立生效。

提供方协议决定原始字段含义，接入层必须声明缓存及推理 Token 是否已包含在总量中。无法观察的 SDK 内部请求不从最后一次响应猜测；外部未提供用量时不追索不可见明细，但按显式 metering 标记保存缺失或未计量状态并输出 WARN。

## 3. 总体方案与取舍

模型接入、事实计量和预算调度各有独立责任。接入层复用已有 SDK，统一计量保留实际来源，预算在可观察的调用边界控制新增工作。

### 3.1 复用调用能力，独立管理事实

复用 agent-core 的 Model.invoke、Model.stream、响应结构、usage_metadata、实际模型信息和 LlmCallScope 事件。AgentCoreClient 处理默认客户端配置，MeteredModel 包装调用，BoundModel 将阶段上下文绑定到调用入口。

agent-core 的 RSI 运行状态、工作流、用量文件及 Rail 不作为依赖。Rail 的调用前后预算检查思路落实为 CO-RSI 自己的检查、采集和状态更新，使底座事实归属保持一致。

### 3.2 可见用量预算与结算边界

本批由 Kernel 在阶段/评测项边界汇总并持久化可见用量（settled），据此检查 run 预算。框架内模型调用继续使用本地 meter 在派发前检查其已登记用量；Worker/外部事实被 Kernel 收集后才参与后续阶段/评测项判断。Token 是主预算，费用是可选预算；不比较在途用量，也不预留额度。在途请求允许完成，因此结算后可能超额。

### 3.3 固定价格快照

价格按实际模型、渠道及计价配置匹配，只用可见分类 Token 和固定单价计算。运行固定价格文件内容及币种，沿用当前 YAML 价格结构；版本、来源、日期若存在则保留，不增为必填字段。

价格、币种及对应可见用量完整时才计算该部分费用。部分字段缺失则只保留可计算的已知部分，并标 `incomplete`；无法选择价格区间时不套用其他单价。汇总展示已知费用和缺失范围，不能把小计冒充完整金额。不以估算 Token 生成费用，也不把缺 usage 当 0。固定单价计算值与提供方账单分别保存，不相加。

`cost_limit` 只对价格、币种和可见用量完整的已结算费用生效，不将 incomplete 小计当作完整费用参与限额比较。费用配置缺少所需价格时采用用户本次选择的降级方案：保留 Token 预算并 WARN，`cost_limit` 不生效，报告 `cost_limit_ignored` 与 `cost_unavailable` 及原因；若也没有 `token_limit`，不因这个配置停止。选择这一方案允许价格资料不全的实验继续，但用户无法依靠费用上限控制实际支出。拒绝启动与猜测价格均不采用。运行保存降级原因，恢复不因外部价格文件后来补齐而静默启用费用限制，需以新配置新建运行。

## 4. 详细设计

请求携带用途上下文进入模型层，用量经归一化和费用计算后持久保存。调用方只有在完成计量交接后继续推进，恢复从相同事实重建累计值。

### 4.1 上下文与事件采集

CallContext 绑定 run、attempt、evaluation、阶段及用途。MeteredModel 在请求前校验运行归属、检查预算并分配 call_id，把事件采集状态绑定到当前调用作用域；响应中的模型信息和用量归入该状态。

```mermaid
sequenceDiagram
    participant O as 阶段调用方
    participant M as MeteredModel
    participant A as agent-core Model
    participant U as UsageMeter
    participant R as UsageRecorder
    O->>M: 已绑定用途的 invoke 或 stream
    M->>U: check_budget
    M->>A: 请求模型并监听调用事件
    A-->>M: 响应、错误与原始用量
    M->>U: record 调用身份和事实
    U->>R: 保存不可变计量事实
    R-->>U: 正式记录确认
    M-->>O: 业务结果
```

用量提取发生在业务输出校验之前，空内容、格式错误或低质量结果也保留已发生消耗。调用失败可取得的用量和耗时同样登记。

### 4.2 归一化与去重

`normalize_usage(...)` 根据提供方配置将缓存包含方式转换为完整输入，并处理输出中已包含的推理部分。保留原始字段与诊断；非负整数以外的字段不变成已知零。流式采集显式区分增量与累计协议，重复累计事件只更新本次观测状态。

`UsageMeter.record(...)` 接收明细或汇总及作用域，使用稳定调用标识协调重复事件和写入重试。并发更新在锁内比较已有或待保存事实，同身份不同内容报冲突。框架自动明细与适配器整次汇总不能重复累计。

### 4.3 价格读取与费用计算

PriceCatalog 的路径优先使用显式参数，其次使用 CORSI_PRICES_FILE，最后使用框架默认 model_prices.yaml。首次访问加载并校验单位、渠道、模型、币种和分类单价，随后保持运行内快照；位置及嵌套格式沿用 S_06。

计算使用十进制数，按互不重叠的输入分类及输出分别计价。用量事实同时保存估算所用配置和服务方可选费用；汇总按选定口径及币种进行，未知部分单独报告。具体公式及字段语义由 S_06 维护。

### 4.4 子进程计量与恢复

默认 Mutate 在受管工作进程中重建模型客户端和绑定上下文，使用 WorkerArtifacts 保存输入、响应和用量。内核收集已产生事实并交给运行 Archive，以调用身份去重；预算恢复从正式 UsageRecorder 事实重建。

保存失败时保留已经取得的响应及待保存事实，停止继续请求。ModelResultPersistenceError 可以携带已完成结果供保存处理，恢复不得为补记用量而重发模型请求。真实重新请求使用新的 call_id，历史引用沿用原事实。

### 4.5 结算、并发与停止边界

settled 指已经由 UsageRecorder 正式保存、可以从归档恢复的用量事实；在途（in-flight）请求、调用开始凭据及尚未提交的临时结果不参与限额比较，也不预留额度。Kernel 在阶段/评测项边界先汇总并持久化可收集事实，再检查 settled 的已知 Token 及有效费用预算。框架内模型调用在派发前由本地 meter 检查其已登记事实。对应检查发现累计量达到上限（含恰好相等）时停止新增工作。未知部分保持未知，不因未知本身触发预算停止。

Worker/外部执行在本地保存带稳定 call_id 的事实，Kernel 在阶段/评测项边界收集、去重并正式提交后，才将这些事实用于下一阶段/评测项的预算判断。网关审计是调用证据，正式引用提交之前不冒充 run 的 settled。边界收集或持久化失败时不推进下一阶段/评测项，保留待提交结果；这是事实保存失败，不是缺 usage 的停止规则。本批不要求 Worker 每个请求向调度者申请许可；未来若需要逐请求跨进程结算与派发许可，另行独立设计。

并发请求获准时不预留 Token 或费用。已获准在途请求允许完成，仍受原超时和取消约束，结束后继续结算，可能使累计量超过限额。external 仅最终汇总时只能在任务边界控制；不能声称能截停它的内部调用。`metering=none` 的执行不贡献预算停止依据，但不绕过 run 已因其他已计量调用耗尽预算而停止的状态。

### 4.6 显式计量能力与独立 Target 契约

新增组件标记 `metering`，由适配器声明，经组件配置透传、校验后固定到运行身份。它描述观测通道，不由某次响应有无 usage 推断。

| metering | 事实来源与粒度 | 缺失或不完整时的目标行为 |
| --- | --- | --- |
| `gateway` | 本地模型网关逐次产生调用事实，保留提供方返回的原始 usage | 记录 usage_unknown、已知部分及 WARN；缺 usage 本身不停止 |
| `external` | 适配器可提供最终汇总，完整时标为实测；明细/汇总粒度明确 | 不完整或缺失时记录 usage_unknown、已知部分及 WARN；内部调用次数不可见则未知 |
| `none` | 纯黑盒，不将任意输出解释为计量事实 | WARN 并标 unmetered，不参与预算停止；报告明确未覆盖范围 |

未标记的第三方适配器默认 `none` 并 WARN；内置适配器在实现时逐个核实和标注，不能批量假定 gateway。显式标记非法值按配置错误拒绝。网关明细与同作用域外部汇总只能选择一个计账来源，不重复累加。完整零用量与没有 usage 必须区分；只有可见协议事实明确给出零才记为已知零。

`requires_usage` 是 Target 的独立契约，不是预算开关，也不从 metering 推断。`requires_usage=true` 时缺用量可按 Target 输出契约失败；该失败不变成全局预算的 WARN/停止规则。纯黑盒 Target 应设 false；组件校验不得由 metering 自动设置 requires_usage。开发迁移须分别验证网关继续服务和 Target 对单题结果的契约判断。

当前 `substrate/model_client.py` 设置 SDK `max_retries=0`。未来若启用内部重试，必须让每次实际请求独立产生调用事实或统一走可观测网关，否则无法计量。阶段重试与 SDK 重试不共用身份，真正再次请求分配新 call_id；保存重试和历史引用仍复用原身份。

### 4.7 报告与配置边界

报告同时显示配置限额、有效限额、known_tokens、已知费用小计、usage_unknown/unmetered 范围及费用完整程度，WARN 带 run、组件和调用关联。`incomplete_cost` 是费用不完整的记录条数，不是金额，不能参与金额相加或与 cost_limit 比较。费用按币种分别呈现，不跨币种求和；缺币种不能伪造预算币种。

UsageMeter 提供预算状态，Kernel 落实停止新增工作，执行器落实时间限制及取消。预算耗尽不转为设施故障恢复。模型耗时、目标算法耗时及运行经过时间分开记录；并发调用耗时之和不作为运行经过时间。

## 5. 影响与兼容

实施先固定计量标记及事实完整性表达，再接通 Worker/网关事实在阶段/评测项边界的收集与正式结算，随后迁移 external_agent_meter 的缺失阻断和 MiniAgent 网关缺 usage 错误，最后核对 Kernel 阶段检查点、Recipe 透传及报告。`adapters/operators/agentic.py` 的调用前凭据仍保留；凭据只证明调用可能发生，不据此预扣预算。旧事实保留原字段和来源，旧适配器默认 none 的新诊断不得反向伪造历史用量。

必须同步的契约：S_06 对外部 None 的“无记录”规则须同步为本次 unknown/WARN。价格缺失以本设计 B 方案为准：doctor / S_20 的 `model.prices` 对配置 cost_limit 而缺价格的情况必须返回 warn，不得仅因该配置要求完整费用依据而 fail；仅配置 cost_limit、没有 token_limit 时同样不阻断。实现前必须完成 S_20 及 doctor 对应契约同步，本次只记录要求，不修改这些文件。

待决问题：内置适配器实际可观测粒度需开发逐个确认，未确认前采用 none 并 WARN。旧运行如何携带新增标记、有效限额状态和身份编码须明确迁移规则；不能以新规则静默重解释旧运行。


该方案连接阶段模型能力、可选适配器用量、Archive 和 Kernel。新增提供方时适配原始字段及事件粒度，保持统一计量契约；修改价格只影响采用新配置的运行，旧事实保留原估算依据。

## 6. 验证设计与通过条件

以受控响应构造两种缓存口径、流式累计与增量、失败响应以及缺失字段，核对归一化事实和预算。为并发调用设置不同上下文，验证用途与运行不会串账。

- 同请求重复事件、重复保存和历史引用不重复计量，真实重请求独立登记。
- 输出无效仍保留原用量；未知字段与零值可区分，external 的 None 形成 unknown/WARN，不要求追索内部明细。
- 达到预算后阻止新调用，在途请求完成后继续登记；恢复前后累计量一致。
- 价格匹配、必要分类缺失、自定义渠道及不同币种分别验证，估算可由保存的依据重算。

SDK 事件顺序和实际提供方字段映射需要对应后端验证；受控响应只证明所覆盖的协议转换，不代表内部隐藏重试可观测。

第二批验收在开发阶段从派发入口、正式归档与报告共同观察，不以内存计数替代持久化证据。

| ID | 场景 / 操作 | 通过条件 |
| --- | --- | --- |
| UM-01 | gateway 缺 usage，external 完整/部分/缺失，none 及未标记插件 | 标记不自动切换；完整记实测；缺失 WARN/unknown；黑盒 WARN/unmetered，无未知零值 |
| UM-02 | 缺价格配置 cost_limit，分别有/无 token_limit，检查 doctor 与启动路径 | model.prices 为 warn，不因缺价格 fail；cost_limit_ignored/cost_unavailable 可见；仅有效 Token 限额可停止；无 Token 时不因费用配置阻断 |
| UM-03 | 并发在途执行后，在阶段/评测项边界收集事实，结算恰好达限 | 在途不预留也不比较；Kernel 结算后停止下一阶段/评测项；在途完成可超额且继续结算；本地 meter 仍检查本地已登记事实 |
| UM-04 | Worker 本地事实尚未收集、边界提交失败、恢复重复收集 | 未收集事实不计入 run settled；边界保存失败不推进下一阶段/评测项；恢复幂等，不重复计量或为补账重发；不要求逐请求跨进程许可 |
| UM-05 | 缺 usage，requires_usage 分别 true/false | 预算层均 WARN；仅 Target 自己的独立契约可使结果失败 |
| UM-06 | 部分分类/币种缺失，费用不完整多条 | 保留可计算小计和 incomplete；incomplete_cost 为条数；无 tokenizer/字符估算费用 |
| UM-07 | SDK 重试关闭、阶段安全重执行、缓存复用 | 实际新请求各自有 call_id；缓存/保存重试无新增调用；启用 SDK 重试前先满足可观测条件 |

## 7. 已知限制

可见用量预算不预留在途额度，在途完成后可能超额；Worker/外部用量在阶段/评测项边界收集前尚不参与 run 判断，可观察数据之外的消耗未知。固定单价不覆盖全部折扣与阶梯计费，估算不等同于账单。当前内核注入的模型能力范围由 S_01 说明，接口占位不自动获得调用能力。

## 8. 参考、接口定位与设计修订

行为契约：[算子扩展与阶段能力规约](../../../specs/corsi/S_01_operator-contracts.md)、[版本与演进尝试记录规约](../../../specs/corsi/S_04_version-records.md)、[调用用量与预算规约](../../../specs/corsi/S_06_call-metering.md)、[演进运行与恢复规约](../../../specs/corsi/S_07_kernel-runtime.md)。规则、默认值和错误语义由这些 Spec 分别维护。

关键实现定义：[model_client.py](../../../../../src/corsi/substrate/metering/model_client.py)、[agent_core_meter.py](../../../../../src/corsi/substrate/metering/agent_core_meter.py)、[llm_meter.py](../../../../../src/corsi/substrate/metering/llm_meter.py)、[pricing.py](../../../../../src/corsi/substrate/metering/pricing.py)、[worker_model.py](../../../../../src/corsi/kernel/execution/worker_model.py)。这些链接用于定位已有接口；验证设计规定预期通过条件，实际执行证据独立记录。

工程来源沿用原调研的固定版本及核查范围，参考项目仅作机制依据。本轮未重新执行参考项目或核验在线资料。

- [agent-core](https://gitcode.com/openJiuwen/agent-core)：本地参考版本 `5a35c39f0163a4e6190800df53ad7e24848756eb`。核对 `core/foundation/llm/model.py`、`call_scope.py`、`schema/message.py`、`rsi/usage.py` 及 `agent_teams/workflow/backends/budget_rail.py`，确认调用事件、上下文归属、用量采集及调用前后预算检查机制。以上路径均相对 `openjiuwen/`。
- [FlashRSI 用量汇总](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/_run_summary.py)：明细去重、失败用量与统计来源。
- [Hermit 预算](https://github.com/Infini-AI-Lab/hermit/blob/9681c3d49e2305808bb34f5ca884e6ac3c1d0864/hermit/trainer/budget.py)：共享累计值及预算判定；同版本 `runtime/wire_meter.py` 提供流式用量归一化参考。
- [HarnessPro 费用估算](https://github.com/pzs19/HarnessPro/blob/6fd2d4dbc3b73881b2b48833764fcd803aacb7b8/src/rho/pricing.py)：分类 Token 计价、价格来源与日期；同版本 `observability.py` 按实际模型归集用量。

2026-11-05：按用户确认的语义组织调整，将关联契约的技术机制集中到本方案。保留原设计标识和既有选择；本稿等待内容复核。

## 高阶算子关联：新增诊断与探测的用量归属

关联设计：[六步算子与策略组合](../D-20261105-1420-operators/design.md)（D-20261105-1420-basic-operators）。2026-11-05 用户确认详细规则并授权开发；既有其他设计决定继续有效。

本节为高阶算子的计量扩展设计，不更改已有用量、价格和预算计算规则。新增 Diagnose 模型调用须绑定真实阶段身份，不能沿用 Mutate 标签；探测中的目标执行和判分分别沿用对应用途记录。

所有可见、已持久化的新调用用量累计计入运行预算；未知及 unmetered 范围明确报告。缓存结果引用和阶段结果恢复不产生第二次用量；重新发出的物理请求仍计费。目标推理成本、评判开销、优化器开销分别呈现，算子效果—成本比较不能将它们无差别求和。

第二批确定 Token 为主预算、费用为可选预算；目标效果比较中的成本指标仍由 Benchmark 契约维护。各指标均须携带来源与完整性；未知费用和缺失调用统计不能解释为零。费用继续使用固定价格快照及声明币种/口径。对应验收需比较不同阶段归属、失败请求、缓存引用和恢复后的独立调用计数。

2026-11-14（第二批修订）：按本次用户给定决定统一可见 usage、Token 主预算、费用降级、settled 检查和显式 metering，补充独立 requires_usage 边界及 UM-01–UM-07。保留原作者、draft/proposals 状态和历史记录，不新增批准；相邻契约冲突记录在 §5，实际实现与验证另行交接。

2026-11-14（首轮 review 修订）：移除逐请求跨进程许可承诺，明确阶段/评测项结算与本地 meter 检查；缺价格降级改为实现前必须同步的 doctor/S_20 契约，补齐 UM-02–UM-04；统一可见用量预算措辞。未修改 Spec，未新增审批记录。

2026-11-14：用户明确要求依据现有设计与 Spec 开始开发，进入 active/in-development；此处记录开发授权，不补造独立人工安全评审或交付验收。

2026-11-14（文档规范核对）：approved-date 对应用户明确授权依据本方案开发的日期；不表示独立人工安全评审或交付验收通过。方案基线保留历史语境，实施证据由关联 feature 维护。
