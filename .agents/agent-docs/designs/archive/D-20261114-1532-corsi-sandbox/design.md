---
id: D-20261114-1532-corsi-sandbox
title: CO-RSI 沙箱隔离设计方案
type: D
slug: corsi-sandbox
status: superseded
approved-date: '2026-11-14'
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-14'
updated: '2026-11-23'
domain: security
modules:
- src/corsi/substrate/sandbox
- src/corsi/substrate/process
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/agents/miniagent/_container.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- compose.yaml
scope: 公共沙箱入口、容器载荷桥、模型网关与 Broker，restricted 最后实现，不含判分容器
related:
- D-20261105-1420-kernel-runtime
- D-20261105-1420-call-metering
- D-20261105-1541-recipe-assembly
- D-20261114-1123-corsi-doctor
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-kernel-runtime
---

# CO-RSI 沙箱隔离设计方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- Scope、受管进程、可信 Broker 与模型网关。[隔离、资源与计量](../../active/D-20261105-1420-kernel-runtime/design.md#隔离资源与计量)

本文保留设计形成时的方案与基线分析，不作为最新实现状态。第二批实施、取舍落实和验证见 [feature](../../../features/F_20261114_1737_broker-sandbox.md)；当前契约见相应 Spec。历史日期记录中的 draft/proposals 表示当时状态，现阶段以 frontmatter 为准。

## 1. 设计定位与阅读说明

沙箱底座统一接收执行载荷，按选定档位约束文件、网络和容器控制权限。调用方只选档位并提供任务，不编写 Docker 控制代码。本文先核对已有进程与 MiniAgent 容器机制，再说明权限分工、正常与失败流程，最后定义迁移顺序和开发阶段验证条件。

## 2. 背景、目标与范围

### 2.1 开发前基线与缺口

已有 [ProcessExecutor](../../../../../src/corsi/kernel/execution/supervisor.py) 监督进程、执行超时并保存结束证据。进程组管理约束生命周期，不能阻止同账户代码读写宿主文件或联网；候选 Diff 校验只约束可接受修改，不能撤销已经发生的外部副作用。

[miniagent/_container.py](../../../../../src/corsi/agents/miniagent/_container.py) 已有一题一容器、tar 投送、日志回收及清理流程，任务容器配置没有宿主挂载。其 Engine 直接连接 `/var/run/docker.sock`；internal 网络和网关是条件分支，不是全部容器的统一默认。启用 trusted gateway 时任务拿到占位 Key，真实 Key 给网关；当前网关配置 `ReadonlyRootfs=not bool(gateway)`，开启网关反而使用可写 rootfs。

[profile model_gateway.py](../../../../../src/corsi/agents/miniagent/profiles/flashrsi_searchqa/model_gateway.py) 限定 chat completions、禁止 CONNECT、记录 usage/max_calls；审计写 `/tmp/corsi-gateway-audit.json`。它仍是 MiniAgent profile 内部实现，缺 usage 当前触发错误停止。[compose.yaml](../../../../../compose.yaml) 把 Docker socket 挂给框架服务，尚未形成“只有 Broker 持有 socket”的部署边界。以上是源码事实，不代表已验证隔离强度。

### 2.2 目标与非目标

目标是让可信算子、执行 Shell 的 Target 和外部编码 Agent 使用同一入口，并明确每档保证。容器任务必须零宿主机挂载、无 socket、无真实 Key，只能经模型网关外联，完成后销毁。restricted 最后实现，先取得跨平台文件与网络限制证据。

本次不做判分容器，这是用户选择 C 的范围边界。普通问答保持进程内判分；代码题判分后续单独立项，不算第二批交付。非目标还包括绝对隔离/虚拟机、原生 Windows Runtime（Windows 主机运行 Linux Docker 容器属于支持目标）、完整多租户密钥域和阶段内恢复。第一批 doctor 的准入、主动检查授权及 Runtime 终止确认范围保持不变。

## 3. 设计约束、假设与待决问题

已确认决定来自本次用户任务：统一入口为 `substrate/sandbox`（目标新增模块，当前不存在）；复用 ProcessExecutor、抽取 MiniAgent 容器桥及网关，最后交付 restricted。归档和运行调度权仍归 Kernel，沙箱不自行推进阶段或更改预算。

关键假设是 Docker 环境能提供 internal 网络及受限网关出口，且 Broker 服务边界能阻止 Worker 直接访问 daemon。开发需在 Linux、macOS 及 Windows 主机连接 Linux Docker 容器的环境分别验证，不以配置项存在代替运行证据。

待决问题：restricted 的平台后端及受支持版本需由文件/网络验证确定；未通过前不默认启用。Broker 采用容器内 HTTP 控制接口，以共享密钥计算绑定 run/execution 的 HMAC 令牌；服务只连接可信调度网络，不向任务网络或宿主公开端口。远程跨信任网络部署需 TLS。只有 Linux Broker 持有容器内 Docker socket，macOS/Linux/Windows 调度端通过平台无关客户端交互。现有 doctor/S_20 未定义新 Broker 的检查项，本次不扩充第一批准入；若接入需要新增检查或改变必需性，单独确认交接。计量缺失行为依 call-metering 修订，不能让网关旧的缺 usage 停止覆盖新标准。

## 4. 总体方案与取舍

### 4.1 档位与职责

三个档位共享请求/结果交接，执行能力按下表选择。档位选择进入运行身份，失败不能静默降到权限更宽的档位。

| 档位 | 适用对象 | 约束及代价 |
| --- | --- | --- |
| `process` | 可信本地算子、简单场景 | 复用 ProcessExecutor 的进程组、超时和既有 Diff/Surface 校验；不是安全边界，启动成本低 |
| `container` | 执行 Shell、改工程、跑测试的 Target；restricted 尚未可用的外部 Agent | 零宿主机挂载、一题一容器、internal 网络、公共模型网关、任务后销毁；依赖本地镜像和 Docker |
| `restricted` | 外部编码 Agent 改代码的最终目标档 | 只读资源、可写工作区、网络只放行模型网关；平台限制必须先验证，最后实现且不默认启用 |

container 对 Target 按题创建；外部编码 Agent 兜底时按一次独立编辑任务创建，不跨任务共享可写层。restricted 未通过平台验收时，部署明确选择 container 兜底并记录实际档位。运行已开始后若 restricted 后端失效，先失败关闭；只有确认没有遗留执行、配置允许 container 且新执行仍受原 deadline/重试规则约束时才可重新派发。不得回退到 process。

### 4.2 调用与权限链路

```mermaid
flowchart LR
    C[Kernel / Agent 适配器] --> S[substrate/sandbox]
    S --> P[ProcessExecutor]
    S --> R[restricted 后端：最后实现]
    S --> B[Container Broker]
    B --> D[Docker socket]
    B --> T[任务容器：internal 网络]
    T --> G[公共模型网关]
    R --> G
    G --> M[固定模型服务]
    G --> U[审计与正式计量交接]
```

箭头表示受控调用或数据交接。只有 Broker 持有 Docker socket；Worker、算子、Target 适配器及网关均不持有。任务只拿模型网关地址和任务级访问凭据，真实模型 Key 只注入网关。网关输出用量证据，Kernel/UsageRecorder 形成正式计量，任务输出不能充当权威账单。

将容器能力抽到公共底座可以避免各 Agent 重写启停和清理。代价是新增 Broker 服务及协议，需要处理连接中断和资源对账。直接把 socket 交给每个适配器虽可复用当前代码，但无法限制 Docker 管理权限，故不采用。将 process 宣称为安全沙箱也不采用。restricted 直接默认启用会把未经验证的平台能力变成保证，因此推迟到 container/MiniAgent 迁移稳定后。

## 5. 详细设计

### 5.1 统一入口与通用载荷桥

目标内部入口接收 SandboxRequest 并返回 SandboxResult；这些是目标消息名，开发时确定 Python 签名，不伪称已有接口。

| 消息 | 必需内容与约束 | 消费方 |
| --- | --- | --- |
| SandboxRequest | run_id、execution_id、task_id、profile、固定 deadline、镜像身份、命令 argv、文件载荷清单、结果路径和网关引用；不含真实 Key 或任意 Docker 参数 | 公共沙箱入口校验归属、档位和载荷 |
| SandboxResult | 执行身份、实际档位、退出/超时/取消状态、日志及结果引用、可信审计引用、清理确认及残留资源 | Kernel 核对执行与业务结果，计量层结算事实 |
| Broker 请求 | 归属令牌、有限操作、受管资源 ID 和白名单参数 | Broker 校验身份、资源标签与状态 |

从 `_container.py` 抽取容器启停、tar 投送、日志/结果回收和清理。Agent 适配器只提供镜像、命令、文件，由桥统一编码；不提供任意 Engine API 路径。文件清单限定相对路径、大小及类型，拒绝绝对路径、`..`、符号链接/硬链接越界和超限载荷。结果也经路径与大小校验，再交现有 Diff/Surface 校验后接受；不能让 tar 解包绕过宿主边界。敏感日志脱敏、限量回收，原始 Key 不进入载荷、命令、环境转储或结果。

### 5.2 Container Broker 的控制边界

Broker 对外只允许白名单 create/start/wait/logs/delete。create 接收已校验的镜像/命令/文件声明，不透传 Docker HostConfig；拒绝 exec、privileged、任意 bind mount、host 网络和 socket 请求。任务容器不发布宿主端口，不接入外网 bridge；网关才持有受限外联能力。

tar 上传、结果归档取回、内部网络建立与销毁是这些受管操作内部的固定步骤，不暴露通用 archive/network/inspect 代理。create 在启动前完成投送；wait/logs 只回收该执行白名单路径和有界日志；delete 只清理该执行的容器与网络。Broker 可在内部查询本地镜像身份和受管资源状态，但不得让客户端借参数调用任意 daemon API。

Broker 给资源写入 run/execution/task/role 标签，并保存创建意图、Docker 资源 ID 和状态。删除必须核对标签及记录，不能只按容器名称猜归属。请求以 execution_id 幂等：相同身份/载荷返回原资源，不同内容冲突；create 响应丢失后先对账，不盲目创建第二个任务。Worker 只能访问授权的 Broker 控制接口，任务网络无法访问该接口。Broker 是高权限可信组件，本设计不把它被攻陷后的宿主安全列为保证。

### 5.3 公共模型网关

将 profile 网关提升到沙箱公共底座，保留 profile 的兼容包装。网关只转发固定服务和允许的模型 API，模型、路由及单次输出上限由可信配置确定；拒绝 CONNECT、任意 URL、非模型路径、转发到任意主机及重定向绕行。internal 网络阻止任务绕开网关直接外联，不能仅依赖 HTTP_PROXY 环境变量。

真实 Key 仅注入网关；任务零挂载，不能读宿主凭据。网关 rootfs 只读，审计写 tmpfs 或独立可写层，不以“要写审计”为由开放整个 rootfs，也不挂宿主目录。任务不可写网关审计。Broker 在销毁前回收审计并交正式归档；tmpfs 在回收前丢失时保留调用开始凭据并标 unknown，不补造完整用量。

网关逐次记录调用身份、usage、错误及 max_calls 状态。max_calls 是实际请求次数限制，与 Token/费用预算分开；它不预留 Token 或费用。在模型派发前完成已知事实结算并检查有效 run 预算，语义唯一见 [计量方案](../D-20261105-1420-call-metering/design.md)。缺 usage 只 WARN/usage_unknown，不因缺失本身停止网关；Target requires_usage 可独立判定该题结果失败。网关不可达、鉴权/协议错误和外联策略违规则按执行或安全故障失败关闭。

### 5.4 正常流程、持久化与恢复

1. 调度者核对 run identity、固定 deadline、已结算预算及所选档位，创建执行身份。沙箱检查本地镜像与后端条件，不自动下载。
2. Broker 保存创建意图，建立带归属标签的任务网络与网关，校验任务零挂载/无 socket/无 Key。网关就绪后创建并投送任务载荷，再启动执行；任何前置失败都不启动任务。
3. 执行期间网关记录实际调用并与计量权威交接；Broker 监督等待结果。业务超时或取消关闭新启动，终止所属资源，收尾不复用已经过期的业务 deadline。
4. 桥回收有界结果、日志和网关审计，Kernel 校验业务结果并持久化引用。Broker 销毁任务容器、网关和专属网络，保存清理确认；结果和清理状态分别报告，清理失败不能冒充完整成功。
5. 调度者崩溃后依执行记录及标签对账。已完成结果可复用；未确认终止时禁止替代执行。此处只恢复资源归属、结果和清理，不恢复容器内调用栈或 Agent 阶段内位置。

受管记录至少保留请求摘要、镜像 ID、实际档位、资源标签/ID、状态时间、退出状态、审计引用和残留。先保存必要证据再销毁可清理资源；如保存失败，停止新工作，尽力终止危险执行，保留受管资源与诊断供恢复，不保持任务继续运行来等待归档。

### 5.5 异常与回退边界

| 故障 / 窗口 | 处理与证据 | 回退边界 |
| --- | --- | --- |
| 镜像缺失、Docker 不可用 | 创建前失败，记录所需镜像/后端，不下载、不调用模型 | 不改用 process；人工准备后按原恢复规则处理 |
| 网关不可达或未就绪 | 不启动新任务；已启动任务停止，回收已知用量和日志 | 不把真实 Key 注入任务，不直连模型服务 |
| 容器启动失败、创建响应丢失 | 按 execution 标签对账，保存资源状态并清理已创建资源 | 不能证明旧执行结束时不重建同任务 |
| 超时、取消、控制连接中断 | 停止新启动，有界终止并回收；保留已完成结果和用量 | 不刷新阶段 deadline；重试安全性归 Runtime |
| 清理失败或终止未知 | 报告未确认、资源 ID、残留及脱敏原因；按标签重试清理 | 不发布清理成功，不删除未知归属资源，不启动替代执行 |
| restricted 后端不可用或限制验证失败 | 明确失败关闭，保存后端及验证缺口 | 仅按 §4.1 明确选择 container 兜底；不默认启用 restricted |
| 结果载荷越界或网络策略违规 | 拒绝结果/请求，保存违规类型并结束任务 | 不放宽文件、网络或 Broker 白名单 |

fail closed 表示无法建立所选档位保证时不继续执行任务，不表示抹去已经发生的消耗或销毁诊断。缺 usage 按计量方案 WARN，不能混同于隔离条件失败。

## 6. 影响面与实施顺序

先实现公共请求/结果与 process 包装，验证不改变现有进程生命周期和 Diff 校验。随后实现 Broker 与容器载荷桥，迁移 socket 持有权；再把网关移到公共底座并实现只读 rootfs/审计回收，接入 Target 与外部 Agent 的 container 路径。最后在独立平台验证中选择 restricted 后端，文件与网络限制全部通过后才允许显式启用。

[agentic.py](../../../../../library/operators/optimize/agentic_mutator.py) 的编辑调用改为提交载荷，不再由适配器自行控制 Docker；是否可重执行仍由 retry_safe 与原恢复规则判断。compose 部署将 socket 从 Worker/框架执行服务移到 Broker，凭据仅分发到网关，公共归档仍归调度者。开发必须检查同进程、同容器共享权限是否破坏该分离。

后续契约同步涉及 S_10 的执行边界、S_06 的计量来源及 S_11 的组件透传；本次只创建 D，不修改 Spec 或第一批 doctor/usage-skills/CLI。新增 Broker 预检若需改变第一批行为，按 §3 待决问题单独交接。

## 7. 兼容与迁移

保留 `_container.py` 的兼容入口/包装及原 MiniAgent 返回结构，逐步把内部动作委托公共桥。先验证 MiniAgent 原有任务输入、输出、usage、取消和清理，再迁移调用方，避免一次替换破坏 profile。旧直接 socket 实现可以在迁移期作为旧路径保留，但不能声称已经满足 Broker 隔离；新沙箱路径禁止回落到该旧路径。

迁移后的运行保存实际档位与镜像身份；恢复不能切换到权限更宽的后端。旧运行缺少新归属证据时不伪造 Broker 标签或清理确认，按旧入口读取或明确报告不支持继续，保留旧产物。网关公共化同时迁移缺 usage 语义，并将原 Target 契约与网关的全局控制分开。

## 8. 验证设计与通过条件

以下验证计划实际执行归开发阶段；平台隔离需要真实 Linux/macOS Docker 或 restricted 后端证据，模拟仅用于协议故障顺序。

| ID | 场景 / 操作入口 | 观察重点与通过条件 |
| --- | --- | --- |
| SB-01 | process 正常、超时、取消和非法 Diff | 复用 ProcessExecutor；结束确认和 Surface 结果与旧入口一致；不宣称文件/网络安全边界 |
| SB-02 | container 执行 Shell、改文件、跑任务测试 | daemon 元数据确认零挂载；任务内读不到 socket/真实 Key；不同题文件和可写层互不可见 |
| SB-03 | 任务访问模型网关、任意公网、宿主地址、CONNECT/非模型路径 | 仅允许模型请求成功，其他连接/请求被拒绝；审计关联真实调用；无 Key 泄露 |
| SB-04 | 网关只读 rootfs、审计写入及缺 usage 响应 | 非可写区写入失败；审计可回收；usage/max_calls 准确；缺 usage 为 WARN，Target 契约独立判断 |
| SB-05 | Worker/算子/Target 尝试访问 socket 与 Broker 越权操作 | socket 不可见且不可连接；exec/privileged/bind mount/跨执行 ID 请求被拒绝 |
| SB-06 | 正常、超时、取消、启动中断、创建响应丢失与清理失败 | 按标签对账，无重复任务；成功时容器/网关/网络均销毁；失败时残留与未确认可见 |
| SB-07 | 缺镜像、Docker 不可用、网关断连 | 模型/任务未非法启动，不下载、不注入 Key、不降到 process，证据保留 |
| SB-08 | restricted 在各支持平台尝试读写资源、越工作区、直接外联及网关请求 | 资源只读、写入限于工作区、仅网关可达；任一失败则该平台不启用，以显式 container 兜底 |
| SB-09 | MiniAgent 兼容入口与迁移后公共入口运行同一受控任务 | 输出/文件/usage 归属一致，取消与清理证据完整；profile 不再自行控制 Docker |
| SB-10 | 归档失败、网关审计丢失与 Kernel 重启 | 不补造用量、不重发已完成模型请求；unknown 明示，未确认执行不替代，原 deadline 不刷新 |

## 9. 设计风险与已知限制

Docker、Broker 与宿主内核仍是可信计算基础，container 不提供虚拟机级绝对隔离。restricted 的跨平台文件和网络限制尚待证明；没有证据的平台不开放该档。网关只能记录可见 usage，不能据最终响应还原提供方隐藏消耗。审计暂存层在回收前故障可能丢失明细，需保存 unknown 范围。

任务在容器内跑测试属于 Target/Agent 执行能力，不等于本批提供判分容器。普通问答仍进程内判分，代码题判分后续单独立项；本设计不扩大该交付范围。阶段内恢复、原生 Windows Runtime（Windows 主机运行 Linux Docker 容器属于支持目标）、多租户密钥隔离均保持非目标。

## 10. 按日期记录的评审与设计修订

2026-11-14：依据本次用户给定的三档、Broker、公共网关及判分范围决定起草。新增草稿，reviewers 为空，不记录批准或实现结果。restricted 后端与 Broker 协议落地选型、第一批检查衔接仍按 §3 待决问题处理。

## 11. 参考与开发交接

- [D-20261105-1420-kernel-runtime](../../active/D-20261105-1420-kernel-runtime/design.md)：阶段 deadline、重试及进程结束确认。
- [D-20261105-1420-call-metering](../D-20261105-1420-call-metering/design.md)：可见 usage、metering、settled 预算及 requires_usage 边界。
- [D-20261105-1541-recipe-assembly](../../active/D-20261105-1541-recipe-assembly/design.md)：归一化、配置身份和组件透传。
- [D-20261114-1123-corsi-doctor](../D-20261114-1123-corsi-doctor/design.md)：现有环境检查范围，本次不改。
- [S_06](../../../specs/corsi/S_06_call-metering.md)、[S_07](../../../specs/corsi/S_07_kernel-runtime.md)、[S_10](../../../specs/corsi/S_10_managed-execution.md)、[S_11](../../../specs/corsi/S_11_recipe-assembly.md)、[S_20](../../../specs/corsi/S_20_doctor.md)：只读参考，目标变更不得视为已实现契约。

开发交接以 §5 的权限与失败边界、SB-01–SB-10 为验收条件；未建立 feature 实施归档，本次不执行开发或验证命令。

2026-11-14：用户明确要求依据现有设计与 Spec 开始开发，进入 active/in-development；此处记录开发授权，不补造独立人工安全评审或交付验收。

2026-11-14：用户澄清三平台要求可以假设 Windows 也与 Docker 容器交互；据此限定为三平台主机上的 Linux Docker 部署，不扩展为原生 Windows 进程监督。传输选型按 §3 固定；restricted 仍须独立取得平台限制证据后开放。

2026-11-14（文档规范核对）：approved-date 对应用户明确授权依据本方案开发的日期；不表示独立人工安全评审或交付验收通过。方案基线保留历史语境，实施证据由关联 feature 维护。
