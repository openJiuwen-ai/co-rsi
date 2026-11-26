---
id: D-20261117-1055-corsi-jiuwenswarm-benchmarks
title: JiuwenSwarm 接入统一 Benchmark 实验流程设计方案
slug: corsi-jiuwenswarm-benchmarks
type: D
status: superseded
stage: archive
approved-date: '2026-11-17'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- 用户
- Codex /root/jiuwen_target（执行与计量技术审阅）
- Codex /root/experiment_chain（装配与迁移技术审阅）
- Codex /root/worker_evidence（隔离与验收技术审阅）
created: '2026-11-17'
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/agents/jiuwenswarm
- src/corsi/adapters/targets
- src/corsi/adapters/workers
tags:
- corsi
- jiuwenswarm
- benchmark
- broker
- streaming
- evolution
- transfer
scope: C侧接通JiuwenSwarm六Benchmark基线、指令演进与冻结迁移，复用现有A/B内核和独立环境
related:
- D-20261106-1015-corsi-agent-integration
- D-20261109-0949-corsi-qa-benchmarks
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261112-1950-corsi-yaml-native-methods
- D-20261114-1532-corsi-sandbox
files:
- src/corsi/agents/registry.py
- src/corsi/agents/jiuwenswarm/__init__.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/workers/native/streaming.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- src/corsi/run/experiment.py
- src/corsi/run/harness.py
- compose.yaml
- config/broker.yaml
archived-date: '2026-11-23'
superseded-by: D-20261106-1015-corsi-agent-integration
---

# JiuwenSwarm 接入统一 Benchmark 实验流程设计方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 原生 Task/SSE、用量、Worker 和输入身份。[后端专有能力](../../active/D-20261106-1015-corsi-agent-integration/design.md#后端专有能力)

## 1. 设计定位与依据

本方案让用户通过 Experiment YAML 选择 jiuwenswarm、Benchmark、题量和演进方法，使用现有一条 `experiment evaluate/run` 命令完成准备、执行和报告。交付顺序为基线、指令演进、冻结迁移；每阶段取得对应证据后再推进。

源码调查基准为分支 `co-rsi-architecture`、HEAD `ed983db`。当前注册、独立环境、原生 Task/Worker 和合成闭环已有实现。本方案扩展正式 Benchmark 与 Broker 装配，不替代 [D-20261106-1015-corsi-agent-integration](../../active/D-20261106-1015-corsi-agent-integration/design.md) 的共享职责，不改写历史设计的实施事实。仅对本设计明确描述的 jiuwenswarm 能力扩展现有 miniagent 专用准入；miniagent 的资源及运行语义继续有效。

用户已确认最小范围及本文方案，批准按基线先行进入开发；确认记录见第10节，阶段以frontmatter为准。实际实施和验证归 F 记录及既有本地开发记录，不回填本文。

## 2. 当前行为、目标与范围

### 2.1 已核实的实现与缺口

| 领域 | `ed983db` 当前事实 | 本次目标 |
| --- | --- | --- |
| 环境与注册 | `Harness` 登记 Jiuwen Task/Worker、resources 和受管 check/setup；Linux/Python 3.12 哈希锁与六个 Git pin 已存在 | 使用已有可选镜像 stage 与独立环境，增加可直接选择的 Compose/YAML |
| 数据与答案 | SearchQA 保留公开 prompt；其他 QA 将 context/question 编入 prompt；SnapshotHarness 原样交付；Jiuwen 解析最终工具调用后的 assistant 答案 | 复用全部数据/评分链，验证实际请求与最终答案包装 |
| 演进装配 | Experiment 的 components/evolution 准入绑定 miniagent profile；Jiuwen 未声明 instruction_file | 按可信 Harness 能力校验 profile 和实际编辑路径 |
| 组件声明 | Jiuwen seed 已有 components.yaml，但 `skills/*/SKILL.md` 与 `config/config.yaml` 不符合当前声明解析规则 | 将本次受管类别收窄为实际系统指令，不扩大解析器规则 |
| 传输与计量 | Jiuwen 原生 CLI 输出 JSONL；固定模型客户端发送 SSE；现 C 网关只接受 Task 的非流式请求并返回 JSON | 增加受控下游 SSE，继续复用网关用量与 Broker 结算 |
| Worker | Jiuwen ask 无工具；edit 使用原生文件工具和 staging；AHEMiniAgentClient 只接受 miniagent | 三种指令方法使用无工具 Jiuwen ask；AHE diagnose/edit 均使用现有 MiniAgent Worker |
| 迁移 | 现有资源迁移检查完成源、selected snapshot、全部改动及固定文件；外部环境在 Target config 比较之后才解析 | 统一有效配置生成顺序，保留完整身份相等要求 |

历史 Linux 合成闭环实物只能证明当时版本。当前六 Benchmark、四方法和冻结迁移没有已确认的新版本通过结论。上一轮把组件声明问题写为“缺文件”不准确，以本节实际内容与解析规则为准。

### 2.2 承诺的可观察行为

- AIME、SearchQA、HotpotQA、NQ、TriviaQA、MuSiQue 均可选择 Jiuwen Harness、counts 和 seed，复用已有固定数据来源、缓存和评分器。
- 基线 `evaluate` 只评初始快照的 Sealed；演进 `run` 使用既有候选与选择机制，最终审计仅评选中版本；冻结目标只评 Sealed。
- GEPA、ACE、OPRO、AHE 及原通用组件流程只修改本次声明的系统指令。方法参数、完成判定和预算继续归既有 orchestrator。
- 每条命令自动产生现有阅读报告和可恢复档案，报告区分业务成绩、执行失败、计量完整性与真实费用未知。

### 2.3 范围边界

本次限 C 侧 agents/adapters/scenarios、种子资源声明、Compose/镜像许可、实验配置、测试与说明。`frozen/**`、`kernel/**`、`substrate/**`、`library/**` 公共执行、演进、评分、计量和权限机制不改。保留原生 Process CLI，不引入 Jiuwen 自带的 RSI、symphony evolution、TTSE 或记忆演进。

本次不开放 Skill、工具实现、运行代码或配置编辑，不新增 Swarm 拓扑演进，不升级固定上游、主 pyproject/uv.lock 或后端依赖锁，不迁移旧运行到新身份。不修改总体规划、figures、根 .env，不恢复 corsi-dev，不自动提交、推送或运行格式化/静态检查。

## 3. 约束、假设与推进条件

1. 使用 Docker Compose 和 Linux x86_64/Python 3.12。框架 SDK 与固定后端 core 维持独立解释器，运行时不下载或安装后端。
2. 公共 Broker 已支持受管 image/argv/files/deadline、网关审计和清理确认；本次仅扩展 C 的载荷/入口与网关协议兼容。若实施发现必须改变 A/B 接口，停止该扩展并报告，不绕过边界。
3. 固定上游 core 的 SSE first-token/idle 判断只认真实输出 token，role/heartbeat/usage 不延长等待。方案选择真实 delta 转发，不能用伪 token 或心跳代替。
4. 固定上游 ReadFileTool 允许绝对路径；原生 edit 的 staging 不是 OS 读取隔离。本次演进不调用 Jiuwen edit；Task 无工具，AHE 使用已有受限 MiniAgent 文件编辑器。
5. 真实服务模型、价格、输出能力和预算尚未选定。它们不阻止离线实施；真实冒烟前必须完成参数表并取得对应授权。当前“同意进入设计”不被记作付费执行授权。

## 4. 总体方案与取舍

```mermaid
flowchart LR
    Y[Experiment YAML] --> P[C 计划与准备]
    P --> D[现有缓存与固定划分]
    P --> R[现有 Recipe / Runner]
    R --> S[SnapshotHarness]
    S --> C[C Jiuwen Broker 桥]
    C --> B[现有公共 Broker]
    B --> T[一题一个 Jiuwen Task 容器]
    T --> J[固定独立环境与 Process CLI]
    J --> G[C 模型网关 SSE]
    G --> M[固定模型服务]
    G --> U[现有计量与结算]
    S --> Q[现有独立 Benchmark 评分]
    R --> W[Train 投影与既有 Worker]
    W --> V[现有候选 / Surface / 选择]
    Q --> O[现有归档与报告]
    U --> O
```

箭头表示调用或结果交接。真实模型凭据只由网关持有，Task 收到公开题目和当前候选；Worker 只收到当前 Train 投影及允许文件。

| 决策 | 选择及依据 | 代价与边界 |
| --- | --- | --- |
| D-01 执行 | 原生 CLI 放入已有 Broker 管理的可选 Task 镜像；保留现 Process 路径供可信原生测试 | 增加 C 入口与载荷桥，复用公共生命周期；正式 YAML 不静默回退 Process |
| D-02 流式 | 扩展现 C 网关的真实 SSE delta observer，JSON消费者保持现有行为 | 下游断连、错误终态和回收必须补验；不能只在完整响应后包装 SSE |
| D-03 预算 | 区分 native max_turns 与物理 HTTP max_calls；后者由可信 C 配置固定并受 Broker 服务 cap 限制 | 能力探测/重试也占 max_calls；新增 C 配置字段不改变公共 Broker 协议或 settled 预算 |
| D-04 资源 | prompt-only，路径来自已核实的当前 adapter 读取点 | 不承诺当前适配未加载的 runtime/tool 文件；扩大资源须另行设计 |
| D-05 Worker | GEPA/ACE/OPRO 和通用指令流程使用无工具 Jiuwen ask；AHE diagnose/edit 整体使用 MiniAgent | 不实现“Jiuwen diagnose + MiniAgent edit”组合客户端；报告明确实际 Worker |
| D-06 迁移 | 复用完整资源来源与身份检查，统一配置解析顺序 | 相同 Jiuwen 环境路径、固定资源及 Task 条件是迁移前提，不删字段放宽匹配 |

评估过的替代方案：仅新增 Recipe/合成 smoke 无法满足正式 Experiment 目标；翻转 `model_api=True` 会开放未实现的原生选项；完整缓冲后包装 SSE 会改变长响应的 first-token 行为；放开原生 edit 或照搬六文件会扩大读取/执行面。上述方案本次不采用。直接复用原生 Process 做正式基线保留了调用能力，但不满足本次 Broker 隔离与网关证据要求，不作为阶段验收替代品。

## 5. 详细设计

### 5.1 Harness、资源与能力准入

目标在 `Harness` 增加内部能力字段 `evolution_profiles: tuple = ()` 和 `evolution_paths: tuple | None = None`。miniagent 仅声明原 evolution profile、paths 不另收紧；jiuwenswarm 声明 `text`、paths 为 `("prompts/system.md",)`，补 `instruction_file="prompts/system.md"`。Experiment 以所选 profile、组件声明及最终编译的 Surface 共同准入。本轮 Jiuwen components 必须等于可信 prompt-only 声明，`observable_components` 只能为 `[]`；最终 Editable 仅允许该 prompt，Observable 为空。基线无 evolution 时也覆盖旧默认的 `skills/**` Observable；始终保留所选 Harness 的 Protected 规则。不能只检查 Editable 后放任用户声明 config/skills 为可读资源。

Jiuwen seed 的目标组件声明仅为 `prompt: [prompts/system.md]`。`agent.yaml`、`config/**`、Skills、components.yaml 和其他快照文件保持固定。无匹配权限的路径不提供给 Worker，不因进入快照就获得读写权限。所有 Benchmark 使用相同中性指令与固定资源，题面/答案只放 dataset，避免迁移被 Benchmark 特定固定文件阻断。

使用已有 `Harness.normalize` 接入 Jiuwen 专用归一化，移除 `model_api=False` 作为所有桥接选项的总开关；该标记继续表示上游 API 不可任意切换。仅实现的容器/网关/流式选项可接受，Worker 仍拒绝 Task 容器字段。原生进程的 llm_config 仍只接收当前四字段，网关 model/reasoning/调用许可单独传递；不向固定 ModelConfig 塞入不支持参数。

### 5.2 Task 与现有 Broker 的交接

复用 `broker_target` 的文件打包、身份、ExperimentClient、结果校验、取消等待和 audit 提取。抽取必要的小型共用函数，miniagent 的默认路径保持兼容；增加 Jiuwen 校验与入口分支。现有 miniagent `validate_agent` 不用于 Jiuwen seed。

公共 Broker 请求字段不变：`run_id/execution_id/task_id/profile/deadline/image/argv/files/result_paths/gateway_ref`。后端选择及新增 max_calls 等信息只进入 C 的 `corsi-task-request.json`，候选不能提交任意入口或镜像参数。

C create 响应增加独立能力标志，至少声明 Jiuwen 下游 SSE 与物理调用限额支持；新客户端在公共 `start` 前验证这两项。旧 Broker 即使接受新载荷但忽略 max_calls，也因缺少能力而被拒绝；客户端确认清理已创建的所属资源，不派发模型。清理未知则保留身份并停止。保留现 TRANSPORT 与旧 miniagent 缺省载荷兼容；不依赖“已重建”说明代替实际握手。

| C 载荷内容 | 来源与约束 |
| --- | --- |
| backend / transport | 可信注册表固定选择；仅已登记入口，兼容旧 miniagent 载荷缺省 |
| files / question | 指定快照的资源文件和本题 public_input.prompt；路径、类型与总大小复用公共载荷检查 |
| config | 占位 Key、固定 model-egress 地址、模型引用及许可内输出/推理设置；无真实凭据 |
| max_turns / max_calls | 前者原生迭代上限，后者所有物理模型请求上限，均为正整数 |
| deadline / timeout | 同一可信绝对业务截止时间和剩余秒数；Task 不得刷新 |
| backend environment | 固定镜像内环境引用，Task entry 不接受宿主或候选提供解释器路径 |

目标新增内部模块 `adapters/targets/_jiuwenswarm_container.py`，由框架解释器执行：读取并删除载荷、校验并解包候选、建立 `/task`、核对镜像内 `/opt/corsi-backends/jiuwenswarm`、取得固定 source_dir/python_executable，再调用现有 JiuwenSwarmAdapter 的 Process 分支。输出继续是 `output/steps/usage/error` JSON，公共 Broker 不解释上游 JSONL。

Task 镜像使用现有 Dockerfile `jiuwenswarm` stage，保留 `/opt/corsi-env/bin/python` 和独立后端。构建期 setup/check，运行期 check_environment、verify_source 和 verify_origins 共同保留 hash lock、六源 pin、dirty/untracked、包版本与 origin 检查；失败在模型调用前拒绝，不安装或联网修复。Task 没有宿主挂载、Docker socket、真实 Key 或私有评分数据，禁止 Task 访问控制端口和任意外联。

Compose 增加显式可选 Jiuwen 服务/镜像选择，复用现有 Broker、auth/state 卷与数据缓存；不覆盖 corsi 默认镜像或旧实验身份。Broker images 许可显式加入新 Task 镜像，默认模型/服务 cap 不扩大。构建/重建 Broker 仅在无旧运行时按现有规则执行。

### 5.3 下游 SSE 与原计量链

保持现有 C 网关为唯一模型出口。只在可信 Jiuwen transport 配置下接受下游 `stream=true` 和严格的 `stream_options.include_usage`；拒绝未知 stream_options、多个 choices、任意路由及未支持模型字段。miniagent 消费者继续收到完整 JSON。

目标内部扩展 `read_chat_stream(response, timeout, observe_usage=None, observe_chunk=None)`；observe_chunk 仅接收已校验的 content/reasoning/tool delta，复用现有单 choice、工具索引、累计字节与时间限制。Gateway/handler 在上游 HTTP 状态确定后发响应头，将真实 delta 有界写给 Task；不是把所有原始上游事件未经检查透传。HTTP 失败仍用标准错误响应；发送 SSE 后的错误发错误事件并关闭，不能补正常 `[DONE]`。

上游 finish、最终 usage 和完整终止标记经验证后，才结束下游流。role、heartbeat、usage-only 不被包装成输出 token，不用于延长原生 first-token/idle 时限。上游返回 JSON 时，可将完整且已验证的响应编码为 SSE；报告记录实际 response_mode，该路径受原生 first-token 限制，不声称实时流式。

Task 断连后关闭下游写入，继续读取这一已派发请求的终止用量，最多到现有请求/结算时限；不重发、不启动新请求，也不因计费回收延长答题时间。下游写入需受剩余时间限制，防止慢消费者阻塞结算。保留现 `ExperimentBroker.wait` 的最多 30 秒结算和公共清理证明；业务输出在 Task 截止时冻结。

账单只采用可信网关 audit；Jiuwen summary 的 usage 作为诊断保留，不再累加。每次实际 HTTP 请求产生一次调用事实，SSE chunk 不增加 call_count。缺失最终 usage、断流、401、服务许可错误与未知清理不能被候选答案掩盖，沿用 requires_usage、失败计分及设施失败的现有区别。

Worker loopback 也覆盖成功、失败和取消三种出口：停止新请求及业务结果接纳后，为已经放行的请求有限收尾，最多沿用30秒且不能突破外层受管收尾期限；收齐或到期后把可信 audit 转成同一 agent_usage。取消时先将该结果附到 `CancelledError.agent_result` 再重抛，不能跳过账单替换或回退原生 summary。缺失收据保持 unknown，外层强制终止时沿用已有 started→unknown 机制。审计交接完成后才关闭监听并释放临时资源；不接纳迟到编辑或答案。

### 5.4 物理调用上限与原生轮数

目标新增可选 C 配置 `agent.target.max_calls`、`agent.worker.max_calls`：仅在受管网关路径生效；不支持该路径的直接原生配置显式拒绝，不能接受后忽略。新增字段随 Recipe config/运行身份冻结。

Task payload 中 max_calls 缺省时仍取 max_turns，保留原 miniagent 行为；Jiuwen YAML 显式设置两个值。ExperimentBroker 校验请求 max_calls 不超过服务许可，网关以该值限制所有请求。Worker loopback gateway 同样使用明确 max_calls。原生能力探测和客户端内部重试全部进入同一网关、计量并消耗此上限；不设置“探测不收费”例外。

max_turns 控制 CLI max_iterations，不能视作物理请求次数。Jiuwen Worker 可保持算法所需的一次 ask/一轮指令请求，其初始化探测不被错误挤入一条物理调用限额。离线实际请求形态必须证明此映射，再确定真实冒烟参数。run 的 Token/费用限制仍由既有 settled 预算机制处理，不能把 max_calls 宣称为费用硬上限。

### 5.5 同一截止时间与失败结果

Controller 从 Task timeout 和执行剩余期限取最早绝对 deadline。Task entry 的环境核验、源预检和 Process CLI 共同消耗剩余时间；adapter 不再执行“额外 preflight60 + 完整 Task timeout”。ProcessRun 和公共 Broker 仍负责停止进程及后代，Broker 到期终止是最终边界。HTTP/first-token/idle 各层不得突破剩余业务期限，清理与账单结算沿用现有有界收尾。

成功、业务答错、输出截断、协议错误、超时和清理未知分别记录。已发生调用事实持久化后才释放临时资源；清理无法确认时保留执行身份和证据并停止替代执行。恢复读取原执行和结果，不重设预算/截止时间，不因再次执行命令重发请求。

### 5.6 Worker 角色与 Train 隔离

GEPA/ACE/OPRO 和本次通用组件策略复用现有 NativeAgentClient/MethodDiagnose/MethodMutate，通过 Jiuwen `ask` 返回文本或结构化指令提案，实际写入仍由既有 CandidateWorkspace/候选桥提交。ask 的 tools 固定为空；不启用 Jiuwen 原生 read/write/edit。

AHE 沿用 `evolution.agent.backend: miniagent`。C 的同一 effective-worker 规则同时用于加载校验、归一化、Recipe 生成和报告：AHE worker backend=miniagent、native={}，diagnose 与 edit 均如此；Target 仍是 Jiuwen。Task 的 source_dir/python_executable/environment 不进入 AHE Worker。模型引用继续取 WORKER_MODEL_NAME 等现有 YAML 字段，诊断与编辑轮数各用已有独立预算。

Worker 只接收当前父本 Train rollout 的公开投影、可比较 Train history 和 Surface 允许文件。Gate/Sealed 题目、答案、逐题反馈和评分产物不提供给 Worker。AHE 编辑器继续使用现有拒绝绝对路径、`..`、链接和越界读取的固定文件工具，只写允许的已有 prompt；不加载候选运行代码，不提供任意 shell。

### 5.7 冻结迁移与有效配置

先读取 managed environment 的无副作用元数据，构造一次有效 Target native 配置，再用于计划 Recipe、归一化与源配置相等比较；正式组件预检仍按现有 check_environment 执行。不得在 plan 阶段安装、调用模型或额外启动后端检查。AHE effective-worker 的选择独立于 Target 环境。

迁移采用 `transfer_resources: [prompt]`，不使用旧 `_transfer_prompt`。复用 selected_resources/install_resources：源必须是已正常完成的演进，选择快照合法，所有实际改动被所选类别覆盖，固定文件逐字节及执行位一致，Target module/name/config 完整匹配。保留 source_dir/python_executable/environment、镜像、模型引用、输出/调用/时间上限和传输策略；不能删字段制造兼容。

源与目标使用同一个 Jiuwen Task 镜像与镜像内独立环境路径。现范围只支持同 Harness 的 SearchQA→NQ、SearchQA→TriviaQA、HotpotQA→MuSiQue；跨 Harness 迁移不在本次范围。目标 counts/seed/评分与目标基线配对，评分有效性重新测量，源成绩不作为目标成绩。

### 5.8 YAML 与一条命令入口

新增独立 `experiments/jiuwenswarm/` 命名空间：`_base/{harness,evolution,components}.yaml`；六 Benchmark 的 baseline/evolution；SearchQA/HotpotQA 的 `methods/{gepa,ace,opro,ahe}.yaml`；三条冻结路线及方法派生配置。复用现有单继承、components_file、training/search 和 transfer 字段，不增加 Experiment schema_version。

其余四 Benchmark 可通过派生 YAML 选择同四方法；本次不为所有组合预置文件。六 Benchmark×四方法都做零模型归一化/计划检查，完整执行覆盖明确限定在第8节的五个源运行和三条迁移，不把配置检查写成全部组合已经运行。

基类显式选择 managed environment、Task 镜像、网关、传输和最大物理请求数；不继承 miniagent 的文件工具/六文件/原生 API 参数。六 Benchmark 的来源、counts、seed、去重和评分保持对应 miniagent 配置。方法配置只替换已支持的 strategy/search 与 effective Worker 选项，Task 条件不变。

I-01的baseline仅继承Harness/数据条件，不携带尚未开放的evolution策略；I-02的演进配置使用相同固定初始资源、数据和Task条件，再增加policy/search。不得为复用YAML让基线依赖后续阶段才能通过的能力准入。具体单继承组织以减少重复为准，成对identity检查是最终约束。

目标命令形态如下，路径是待实施的产品入口，不是当前可运行交付；服务最终命名可在不改职责的情况下收敛：

```sh
docker compose --profile jiuwenswarm build corsi-jiuwenswarm
docker compose --profile jiuwenswarm run --rm corsi-jiuwenswarm experiment evaluate --config experiments/jiuwenswarm/searchqa/baseline.yaml --output /work/jiuwenswarm/searchqa/baseline
docker compose --profile jiuwenswarm run --rm corsi-jiuwenswarm experiment run --config experiments/jiuwenswarm/searchqa/methods/opro.yaml --output /work/jiuwenswarm/searchqa/opro --audit-final
```

使用说明集中 README；细粒度命令、参数来源和真实收据续写 local_runs/C_开发与验证记录.md。基线/演进/迁移继续自动发布原报告；报告中的 Task Harness、实际 Worker、模型引用和执行模式不得混淆。

## 6. 关键接口与事实归属

以下为目标设计位置；新符号不得被表述为当前已实现接口。

| 类/函数 | 修改类型与目标约束 |
| --- | --- |
| `Harness` | 修改内部注册数据，增加 evolution_profiles/evolution_paths；沿用 normalize/resource_profiles/instruction_file |
| `agents.jiuwenswarm.normalize_options(config, *, base_dir=None)` | 新内部归一化；严格校验已支持的桥接选项和角色限制，不加载环境/模型 |
| `broker_target.run_task(adapter, source, question, context=None)` | 复用并抽取内部后端分派；原调用保持兼容，只使用可信注册入口 |
| `_jiuwenswarm_container.main()` | 新 Task 入口；固定镜像环境核验、公开载荷物化、原生 Process 调用、结果 JSON |
| `read_chat_stream(response, timeout, observe_usage=None, observe_chunk=None)` | 修改现 C parser；保留原完整响应返回，增加有界真实 delta observer |
| `Gateway.invoke` / `handler` | 修改 C 下游 SSE 协商和发送；开始响应前后错误分开，保留审计权威 |
| `native_agent_client.normalize_native/native_llm/native_options` | 修改桥接选项与原生四字段分离；Worker loopback 复用同一 SSE/计量逻辑 |
| `harness._recipe` / `experiment.plan_experiment/load_experiment` | 修改统一 effective Target/Worker 生成顺序及准入；不改公共 Recipe Protocol |

数据权威仍为：固定 dataset/manifest 与评分侧私有附件；SnapshotStore 的资源；Archive 中的正式执行、选中版本与用量事实；Broker 的资源归属/清理记录。报告、控制台和本地汇总均为派生视图。恢复以这些已保存事实及冻结配置为准，不读取现 YAML 重建旧状态。

## 7. 实施顺序、影响与兼容

| 阶段 | 主要修改点 | 进入下一阶段的条件 |
| --- | --- | --- |
| I-01 基线传输 | Jiuwen normalize注册、prompt-only seed声明、六baseline YAML；C broker_target/service、Jiuwen adapter/entry、C model_gateway/streaming_worker、可选 Compose/镜像许可 | V-01基线/环境部分、V-02～V-06、V-10基线部分、V-11：真实原生进程与 Docker、本地服务下六 Benchmark 基线、失败计量和清理通过；固定初始资源与后续源演进一致 |
| I-02 指令演进 | registry演进能力、C experiment/harness/evolution 准入与 effective Worker、方法 YAML | V-01方法计划/声明部分、V-07～V-08、V-10演进部分：实际资源差异、Train隔离及恢复通过；不再改变I-01已冻结的初始资源 |
| I-03 冻结迁移 | 有效 Target 比较顺序、三路线/方法 YAML、配对与回归测试 | V-09、V-10迁移部分：来源/固定条件/成员/报告与恢复通过 |
| I-04 小规模真实冒烟 | 新目录的显式小配置、参数表、脱敏响应及账本 | V-12：先基线，再按已确认预算逐步验证演进与迁移；不启动正式矩阵 |

在 jw-dev 阶段同步 S_11/S_15 的 C 配置、资源、角色和传输契约，必要时仅补 S_20 对现有检查的接入说明；不修改公共 S_05/S_06/S_10 语义。实施决策续写相关 F 并关联本 D，详细复现留本地 C 记录。总体设计、旧批准记录及 figures 不动。

旧 miniagent YAML/默认缺省 max_calls/JSON消费者继续兼容；旧 Jiuwen Process/native测试路径保留，不静默启用容器/网关。新行为配置使用新 run 和独立镜像；现有严格实现/镜像身份校验若拒绝旧 run，保留原镜像复现和只读报告，不重写旧档案或摘除身份字段。回退只关闭新配置入口，不回收或删除旧运行事实。

## 8. 验证设计与通过条件

所有 V 项是预期，当前无本方案测试通过结论。Linux 测试环境按既有 pyproject/uv.lock 初始化 dev/qa；后端沿用独立 hash lock。HTTP/SSE 替身不读取根 .env、不访问真实模型。默认缺 Jiuwen 环境的 skip 不能充当交付通过。

| ID | 操作入口/故障注入 | 通过条件与证据 |
| --- | --- | --- |
| V-01 配置/环境 | 六 Benchmark doctor --components、离线 prepare；六Benchmark×四方法计划；发布的所有YAML加载与声明检查；无效后端/参数/声明/环境/镜像负例 | 零模型；成员与同counts/seed基线一致；拒绝把config/skills加入Observable或Editable；缺失在预期边界失败，不由缺依赖偶然失败替代；固定来源和core隔离通过 |
| V-02 基线链路 | 六 Benchmark 各1/1/1，本地HTTP/SSE，真实Jiuwen Task与真实独立grader | 仅一题Sealed，Train/Gate/Worker/候选为零；完整context哨兵到达，正确/错误答案和包装可判分；报告/失败分母正确 |
| V-03 SSE | 延迟最终结果但及时输出真实delta；工具参数分块、reasoning、JSON回退、缺DONE、无usage、未知字段 | 内容在原生first-token预算内到达；role/heartbeat不能掩盖停滞；工具组装正确；错误不产生正常终态；上游模式如实记录 |
| V-04 计量/限额 | 原生初始化探测、重试、max_calls/max_tokens/model/reasoning越限；篡改Task summary；旧Broker能力缺失 | 所有实际HTTP按次计量，chunk不计次；服务cap不扩大；只计网关audit一次，未知不补零；缺能力在start前拒绝并清理，模型调用为零 |
| V-05 期限/取消 | 受控预检延迟、Task及Worker超时/取消、监督进程SIGTERM、流中断、迟到答案/usage | 同一deadline约束预检+CLI；迟到答案/编辑不接纳，已发调用可在有界收尾内补账；Worker取消agent_result与上层归档含网关probe/retry事实，缺收据unknown且不回退summary；结束与清理证明可核对，未知则停止替代 |
| V-06 Task隔离 | 真实Broker运行生产Jiuwen入口；测试侧按本次标签/资源ID检查Mounts/Env/网络，并在所属Task内做只读合成canary/socket/外联探针 | 零宿主挂载、无socket/真Key/私有题库，无法绕网关外联；检查与读取探针分列证据，不以“无工具调用被拒”代替OS边界证明；不向Worker或公共Broker开放exec，成功/故障后task/gateway/network均确认清理 |
| V-07 算法接线 | SearchQA的GEPA/ACE/OPRO/AHE各一次最小搜索周期（4个源运行）；HotpotQA的component_rca一次（1个源运行） | 真实所选Task/Worker及既有orchestrator执行；prompt实际变化影响后续请求；拒绝越权，选择/拒绝理由可追踪，最终Sealed合法；其他组合只列配置级通过 |
| V-08 Worker隔离 | Gate/Sealed题目、答案、反馈、历史放不同哨兵；非法声明config/skills Observable；AHE诱导绝对/../链接读取外部canary | Worker实际HTTP/文件/历史无私有哨兵，Train哨兵存在；非法可读声明在准备前拒绝；Jiuwen ask无工具；AHE诊断编辑均miniagent且native环境不串入，越界读取被拒 |
| V-09 冻结迁移 | 用V-07已选中修改版的SearchQA OPRO源→NQ/TriviaQA各一次，HotpotQA component_rca源→MuSiQue一次；未完成源、固定文件/模型/预算/镜像不匹配、漏迁资源负例 | 本地服务保证源产生合法选中修改；selected来源/摘要/固定执行位可核对；目标只Sealed，零Worker/Train/Gate/候选；pair audit通过，非法迁移按对应原因拒绝；不推导四方法×三路线全部运行通过 |
| V-10 恢复/报告 | 基线、演进和冻结目标重复resume及阅读；安装wheel执行同入口 | 请求/用量不增加，预算/deadline不刷新，实际Worker和来源正确；包内配置/种子/来源锁可用 |
| V-11 兼容 | 现miniagent Broker/stream/worker/native方法/transfer定向回归 | 旧JSON路径、既有YAML及物理调用缺省不变；公共A/B检查不放宽 |
| V-12 真实服务 | 离线通过后新目录小配置、脱敏响应与请求/usage/清理收据 | 见下一段分阶段边界；只证明接入，不证明收益 |

六 Benchmark 使用 `test_aime_scenario/test_searchqa_scenario/test_context_qa` 的固定 raw/cache 和真实评分器；不能用 SyntheticBenchmark 证明判分接入。现 `tests.support.resource_evolution.LocalTarget` 硬编码 miniagent，不能用其结果代替 Jiuwen Task。原生回归复用 test_jiuwenswarm_adapter/worker/process/native；Docker层在 test_task_container/test_experiment_broker 的真实边界新增 Jiuwen 入口；流式和权限复用 test_model_gateway、EditorScopeTests、test_builtin_miniagent/test_ahe_miniagent。新建测试只补本方案差异，不复制整套内核测试。

真实冒烟先限一个 Benchmark 的1/1/1基线，实际一题Sealed、repetitions=1、关闭额外评测重试、零Worker；一题可能包含能力探测和多次模型请求。执行前列明实际模型、输出/上下文能力、max_turns/max_calls、Task/HTTP期限、Token/费用预算和价格未知项。基线通过后，单步演进和一次冻结目标各用独立小配置列明调用范围；不自动扩大四方法×三路线付费矩阵。不把本设计中的示意参数当作已授权真实值。

## 9. 风险与已知限制

- 原生 SSE 包含能力探测、reasoning和工具分块，协议细节必须以 pinned 进程+本地服务证明；不以字符串构造测试代替真实消费。
- 上游若忽略SSE并缓慢返回JSON，仍可能触发原生first-token期限；如实失败，不伪造进展或默默延长期限。
- Jiuwen原生文件工具没有stage读取沙箱，因此本次不选择其edit；后续Skill或工具范围扩展不能据本方案自动获准。
- 源/目标严格匹配镜像、环境路径和固定文件会限制可搬迁性，这是现有迁移契约的有意限制；不通过字段剔除解决。
- 生产镜像缺pytest，开发应在一次性Linux测试环境初始化锁定dev依赖；现有镜像/旧收据不是本方案新版本通过证明。
- 预算是可见用量的软控制，在途调用可超限；价格/usage不完整时报告未知，不声称零费用或算法提升。

## 10. 日期评审与设计修订

| 日期 | 参与者/确认方 | 主题 | 实际结论 |
| --- | --- | --- | --- |
| 2026-11-17 | 用户 | 调查后的最小范围与设计路由 | 用户回复“同意”，批准进入jw-design；未批准尚未成稿的详细设计或实施 |
| 2026-11-17 | Codex | 源码与旧证据核对、方案起草 | 修正组件声明问题；纳入真实SSE、物理调用限额、外部环境比较顺序和实际Worker角色；本文待正式确认 |
| 2026-11-17 | Codex /root/jiuwen_target、/root/experiment_chain、/root/worker_evidence | 三路只读技术审阅 | 补入start前C能力握手、Worker取消账单交接、可读范围准入、基线前置资源冻结及明确组合覆盖；属于代理技术审阅，不代表用户批准 |
| 2026-11-17 | 同上三名技术审阅代理 | 修订项复核 | 所提必要修订均已在设计层闭合，审阅范围内无剩余阻断；未执行实现或测试，仍待用户确认 |
| 2026-11-17 | 用户 | 正式方案与进入开发 | 用户回复“确认”，批准本文方案并从基线接入开始实施；不授权提交/推送或完整付费矩阵 |

## 11. 参考与开发交接

- 当前组件/准备/评分/计量/执行契约：[S_15](../../../specs/corsi/S_15_agent-components.md)、[S_11](../../../specs/corsi/S_11_recipe-assembly.md)、[S_05](../../../specs/corsi/S_05_evaluation-engine.md)、[S_06](../../../specs/corsi/S_06_call-metering.md)、[S_10](../../../specs/corsi/S_10_managed-execution.md)。
- 算法与隔离方案：[D-20261112-1950-corsi-yaml-native-methods](../D-20261112-1950-corsi-yaml-native-methods/design.md)、[D-20261114-1532-corsi-sandbox](../D-20261114-1532-corsi-sandbox/design.md)。
- 开发交接：确认本文后按I-01→I-04与V项实施；若改变资源面、Worker角色、SSE/期限语义或公共接口边界，返回设计确认。关联实施归档尚无，不预填实现或验收结论。
