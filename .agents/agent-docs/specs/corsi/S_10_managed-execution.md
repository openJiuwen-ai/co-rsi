---
id: S_10_managed-execution
title: 受管执行规约
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/substrate
- src/corsi/agents/miniagent
- src/corsi/kernel
- src/corsi/adapters
files:
- src/corsi/agents/miniagent/_container.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- src/corsi/adapters/workers/agentic/workspace.py
- compose.yaml
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/substrate/process/supervision.py
- src/corsi/substrate/process/_parent_guard.py
- src/corsi/kernel/scheduling.py
- src/corsi/kernel/execution/process_scope.py
- src/corsi/kernel/execution/worker_events.py
- tests/kernel/test_worker_events.py
- src/corsi/adapters/workers/agentic/cli.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/targets/harness/broker.py
- config/broker.yaml
- tests/integration/sandbox/test_experiment_broker.py
updated: '2026-11-26'
designs:
- D-20261120-1521-method-operator-contracts
- D-20261117-1138-durable-concurrency-events
- D-20261114-1532-corsi-sandbox
- D-20261105-1420-call-metering
- D-20261105-1938-runtime-logging
- D-20261105-1420-kernel-runtime
- D-20261106-1015-corsi-agent-integration
---

# 受管执行规约

实施决策、验证及遗留见 [broker-sandbox](../../features/F_20261114_1737_broker-sandbox.md)、[stage-timeouts-retries](../../features/F_20261114_1737_stage-timeouts-retries.md)；本规约不以测试记录代替契约，也不重复维护开发进度。

本规约定义单次受管调用的执行边界、启动、结束确认、结果获取和恢复查询。算子阶段、Target 执行与 Benchmark 判分共同使用这一能力；它们各自的业务重试和终态由调用方管理。

原生 Agent 的 POSIX ProcessRun 使用独立进程组和父进程管道守护。正式 Worker 给出本次执行的 child-scopes 登记目录；守护进程先登记组身份，再启动原生命令。外层 Worker 死亡时管道关闭，守护进程杀死所属组；正常结束时 ProcessRun 沿用组清理并移除登记。ProcessExecutor 在发布结束确认前同时等待其原 Worker 组与仍登记组全部无存活进程，无法确认时保持 ExecutionUncertain。该机制管理框架启动的进程，不是限制候选任意系统调用的 OS 沙箱。

## 1. 范围与责任

ProcessExecutor 管理所属执行及其后台子进程的生命周期，保存可用于恢复核对的执行结果。调用方分配执行身份，提供已确定的输入、时限及可选工作区，并负责结果的业务校验和正式提交。具名 JSON 产物随相应 execution 发布。上层只从成功提交的生产调用读取，核对文件摘要，并将其关联到调用结果。产物访问与阶段可见性见 [S_21](S_21_orchestration.md)。

运行调度与阶段恢复见 [S_07](S_07_kernel-runtime.md)，评测项恢复见 [S_05](S_05_evaluation-engine.md)。文件物化见 [S_02](S_02_snapshot-management.md)，持久证据保存见 [S_04](S_04_version-records.md)。

### 1.1 执行档位

公共沙箱入口按显式档位约束载荷、文件、网络和容器控制权限；档位及实际后端进入运行身份。保留 ProcessExecutor 的现有生命周期契约，不允许失败后静默降级到权限更宽的档位。

| 档位 | 适用对象 | 执行边界 |
| --- | --- | --- |
| `process` | 可信本地算子、简单场景 | 复用 ProcessExecutor、进程组及 Diff/Scope 检查；不是文件或网络安全边界 |
| `restricted` | 外部编码 Agent 的最终档位 | 只读资源、仅工作区可写、网络只放行模型网关；最后实现，平台限制未经验证不默认启用 |
| `container` | 执行 Shell、修改工程、运行测试的 Target；显式选择的外部 Agent 兜底 | 零宿主挂载、无 socket、无真实 Key、internal 网络、公共模型网关；一题一容器，任务后销毁 |

外部 Agent 的 container 兜底按一次独立编辑任务创建，不跨任务共享可写层。restricted 不可用时失败关闭；只有显式允许 container、确认无遗留执行且满足 S_07 原恢复条件时才可重新派发，不得回 process。普通问答保持进程内判分；代码题判分容器不在本批范围，任务内跑测试不等于提供判分容器。

## 2. 对象与不变量

`execution_id` 标识一次实际执行，与 run、attempt、evaluation 的逻辑身份分开。重执行使用新执行身份；对原身份的恢复查询用于核对已有执行。阶段与评测项的执行序号由其调用方持久化。

请求携带实现描述、方法、参数、可选工作区及模型配置。返回结果携带执行身份、状态和可用结果；失败时保留原因、恢复分类及可取得的事实。具体结构与序列化类型见 [execution.py](../../../../src/corsi/kernel/execution/supervisor.py)。

- **I-1** 相同执行身份不能绑定不同的逻辑请求。
- **I-2** 结果文件存在与旧执行已结束是两个条件，恢复须分别核对。
- **I-3** 无法确认旧执行停止时报告执行状态不确定，调用方不得启动替代执行或清理其资源。
- **I-4** 执行成功不等于阶段提交、评估完成或版本晋升；业务提交由调用方负责。

## 3. 接口与结果

接口由 `ProcessExecutor(directory)` 提供。目录隔离执行记录，实例由内核持有；适配器通过受管评估桥接层调用同一执行能力。

### 3.1 启动与等待

`execute(execution_id, operator, method, args, *, timeout, deadline=None, workspace=None, model=None, kwargs=None, cancelled=...)` 同步等待本次执行得到可确认的结果。`timeout` 必须为有限正数，单位为秒；`deadline` 是可选的绝对截止时间。有效截止时间不晚于单次超时和传入总截止时间中的较早者。

同一身份已有请求时先核对实现描述、方法、参数、工作区及模型配置；不一致时报身份冲突，一致时走恢复查询，不启动第二份执行。重新请求原执行不延长其已保存截止时间。

返回完成结果表示所属执行已确认结束且结果可供调用方校验。返回失败结果保留错误原因和执行事实，调用方决定是否恢复；参数非法、记录异常或执行状态不确定可以显式抛错，不能统一解释为可重试失败。

### 3.2 结束事实交接

执行器向上层交付已知的实际启动时间、结束时间、退出码及终止原因，关联原 execution_id；没有取得的信息保持未知。业务调用结果与进程退出事实分别表达，不能以退出码零替代业务成功。返回结果的 `execution` 字段关联这些结束事实，阶段与评估保存时沿用该字段；旧结果没有该字段时不改写原记录。

执行收尾采用独立有限等待窗口：关闭接纳、回收直接子进程、读取登记后的成员核验分别计时（当前各5秒），不让前置持久化消耗后续观测窗口。仍须接纳关闭、直接子进程已回收和两次完整空观测；恢复缺少结束证明时仍失败关闭，不重写旧执行结果。关联缺陷：B_20261118_1646_execution-cleanup-windows.

### 3.3 查询与核对

`recover(execution_id)` 核对原执行归属、结束事实及结果关联。不存在对应执行目录时返回 `None`；已有执行但仍占有执行锁，或缺少结束确认时，报告 ExecutionUncertain。已结束且有有效结果时返回原结果，重复查询不重复执行。

`reconcile()` 核对执行目录中已有请求的执行状态，任一执行无法确认结束时报告异常。此入口不自行重试业务操作。执行身份或结果身份不一致时明确报错。

### 3.4 公共沙箱载荷与 Container Broker

公共请求携带 run/execution/task 身份、所选档位、固定 deadline、镜像身份、命令 argv、文件清单、结果路径及网关引用，不含真实 Key 或任意 Docker 参数。返回实际档位、执行状态、结果/日志/可信审计引用、清理确认及残留；业务成功与资源清理分别判断。阶段 deadline 及重执行条件唯一由 [S_07 §4.3–4.5](S_07_kernel-runtime.md) 定义，不恢复阶段内调用栈。

只有 Container Broker 持有 Docker socket；Worker、算子、Target 适配器及网关均不得直接访问。Broker 绑定可信调度端、run/execution 归属，只允许 `create/start/wait/logs/delete`；拒绝 `exec`、privileged、任意 bind mount、host 网络、socket 和任意 HostConfig。任务不发布宿主端口、不接入外网 bridge，也不能访问 Broker 控制端点。

载荷投送、白名单结果回收及专属网络管理是上述有限操作的内部步骤，不暴露通用 archive/network/inspect 或 Engine API 代理。文件清单及回收结果均校验相对路径、类型和大小，拒绝绝对路径、`..`、链接越界及超限载荷；结果仍须通过 Diff/Scope 校验。日志有界且脱敏，凭据不得进入载荷、命令或结果。

Broker 在创建前保存意图，并记录资源 ID、状态及 run/execution/task/role 标签。相同 execution_id 和相同载荷返回原资源，不同内容报冲突；创建或启动响应丢失后先对账，不能盲目创建第二份任务。删除核对标签与记录，不凭名称猜归属，不删除未知归属资源。尚未创建的身份收到 delete 时保存关闭记录，拒绝随后到达的 create。

本地 Broker 使用 Docker CLI 选择的 Engine，Engine 必须为 Linux amd64 或 arm64。Docker Desktop 通过 Linux Engine 内的 socket 管理 Task，原生 Linux 使用对应的 Unix socket。Broker 启动时核对挂载 socket 返回的 Engine ID。凭据目录以只读方式挂载给 Broker，持久状态使用命名卷。Windows 校验凭据目录的 ACL，Linux 与 macOS 校验凭据根目录、Broker 专属目录及凭据文件的属主和权限。凭据文件必须为单链接普通文件，Broker 专属目录禁止使用符号链接。就绪探测在身份密钥缺失时返回待准备状态，拒绝无效的身份密钥，且不创建准备锁。外部 Broker 沿用原有鉴权入口。

### 3.5 公共模型网关（目标契约）

任务只获得占位 Key 与网关地址，真实 Key 仅注入网关。网关只放行可信配置固定的模型服务、模型及 API 路径，拦截 CONNECT、任意上游 URL/主机、非模型路径与重定向绕行；internal 网络阻止任务绕开网关访问公网或宿主服务，不能仅依赖代理环境变量。

网关 rootfs 只读，审计写 tmpfs 或独立可写层，不挂宿主目录；任务不可写审计。网关将每次审计快照写入自己的 stdout，Broker 通过 Docker 有界日志回收最后完整快照；不从停止容器的 tmpfs archive 假定可读。Broker 销毁前回收审计，Kernel/UsageRecorder 正式提交后才成为 run settled。审计丢失保留开始凭据与 unknown 范围，不伪造完整用量。

网关逐次记录调用身份、可见 usage、错误和 `max_calls` 状态；max_calls 限制实际请求次数，与 Token/费用预算分开。预算结算及本地 meter 派发前检查唯一遵循 [S_06](S_06_call-metering.md)，本批不要求逐请求跨进程许可。缺 usage 记 WARN/usage_unknown，不因缺失本身停止；Target requires_usage 独立判断输出。网关不可达、鉴权/协议错误或外联策略违规时失败关闭，不将真实 Key 注入任务或回落直连模型。

## 4. 结束、取消与资源生命周期

超时、取消或调度者异常退出时，受管执行需要结束所属进程及其后台子进程。执行器确认退出后才提供可安全处理的结束结果；运行锁释放、PID 数值和阶段终态缺失均不能单独证明执行已经停止。

调度者中断后，已保存的完整结果只有在所属执行结束得到确认、身份匹配且结束状态允许复用时才能交付。没有可复用结果时返回失败或状态不确定；是否允许安全重执行由内核或评估策略决定。声明可重试的 Worker 可以在恢复前提成立后登记异常退出重试许可。只有所属进程和沙箱清理得到确认、执行异常退出且结果文件缺失时，执行器才据此标记可重试。取消、超时和已有终态继续按原规则处理。

工作区由调用方准备并持有。执行停止且必要输出和正式诊断产物已保存后，调用方才可清理临时资源；被正式记录引用的产物保持可读。日志保存采用 [S_14](S_14_runtime-logging.md) 的非致命语义，不能因日志文件失败阻止进程回收或正常结果提交。重执行从已确定的父本或任务初始状态准备新工作区，不在未提交的半成品上继续修改。

### 4.1 范围关闭与结束证明

以下增量沿用 [Runtime 设计](../../designs/active/D-20261105-1420-kernel-runtime/design.md)。执行器通过 admission 锁关闭启动入口，在所有已接受登记完成后执行两次完整空观测。

范围管理者管理本次 Worker 及已登记子范围。在途登记是关闭前已经接受、尚未完成或撤销的登记请求。启动与登记受同一范围状态约束；关闭后不能凭此前的许可启动新进程。

| 状态 | 处理规则 | 转换条件 |
| --- | --- | --- |
| 开放 | 接受登记申请；原生 Agent 子范围先登记再启动 | 收到结束、取消、超时或调度者退出信号后停止接收 |
| 停止接收 | 拒绝新申请；已有登记完成或撤销；尚未启动的进程取消启动，已启动的进程完成归属登记并纳入清理 | 所有在途请求已处理，启动入口已关闭 |
| 终止中 | 终止范围内 live 成员并完整观测；发现成员时重置空观测计数并再次终止 | 连续两次完整观测为空，且直接子进程已经回收 |
| 确认空 | 保存结束证明，关联 execution_id 与范围身份 | 证明保存成功 |
| 关闭 | 允许调用方按归属清理资源 | 后续查询读取已保存证明 |

关闭后的新申请被拒绝；绕过关闭规则完成登记或启动属于违约，管理者尽力终止已知成员并报告未确认。正常完成此前已接受的登记不属于新申请。子范围只有在终止得到确认后才能注销。

完整观测要求平台查询成功、结果未截断、数据可解析，并覆盖全部登记范围。Linux 使用 /proc，macOS 使用 libproc；ps 回退同样满足完整性要求。权限错误、解析错误及查询失败保留为未知，不能计为空。僵尸不计 live，但直接子进程仍须由父进程回收。登记来源、范围 ID 与进程身份必须可关联，PID 数值或旧进程组号不能单独证明归属。

正常返回、异常、超时、取消和调度者退出都执行相同的终止与回收流程。清理使用独立于业务 deadline 的有限期限；业务超时不能跳过回收。期限耗尽仍未确认时报告 ExecutionUncertain，保留范围登记及诊断，阻止替代执行和资源清理。独立清理期限默认 5 秒，使用单调时钟计时。

结束证明记录格式版本、execution_id、平台后端、范围身份、完整观测次数、连续空观测次数、最后观测、直接子进程回收情况、残留、错误及确认状态。只有关闭登记、处理完在途请求并满足终止条件的证明，才能支持恢复继续；result.json 和退出码不替代该证明。具体持久化字段拼写随实现固定，以上语义为必需内容。

Windows 使用 Job Object 管理进程范围。Supervisor 先加入绑定其生命周期的 Job，再启动挂起的 Worker。Worker 加入本次调用的 Job 后才恢复执行，后代沿用 Job 范围。结束时终止本次调用的 Job，由 Job API 两次观察到活动进程数为零，再确认直接子进程已退出。Job 加入或查询失败时保留执行状态不确定。

POSIX 调度者将已锁定的描述符交给 Supervisor。Windows 调度者持有单独的派发锁，Supervisor 独立持有执行锁，并通过继承的管道检测调度者退出。恢复需要取得执行锁并读到结束证明。调度者退出后，Supervisor 按原执行身份收尾。

### 4.2 旧结束记录的重新检查

旧 finished.json 缺少上述证明时，恢复先尝试检查当前状态，不仅因缺少字段拒绝。recover 按下列规则处理，并将本次复查单独保存到 termination-recheck.json。

1. 在原运行所有权内核对执行锁、原请求、Worker 身份和全部子范围登记，阻止并发恢复及新启动。
2. 通过可追溯的原归属信息确认旧 Worker 与全部受管子进程已结束，并满足本节完整观测及回收要求。旧锁已释放或一个 PID 不存在，都不足以单独得出结论。
3. 检查通过后，单独保存本次复查时间、原记录关联、观测结果及结论，再继续原恢复流程。原 finished.json 和业务结果保持原样；复查只证明现在可以继续，不补写过去的检查历史。
4. 发现仍在运行的旧成员、登记不完整、归属无法核实或探针失败时，报告 ExecutionUncertain 并保留现场。复查不启动替代业务，也不凭无法确认归属的 PID 杀进程。

报告读取按 S_12 保持只读，不触发本节复查或写入。复查通过只满足执行结束前提；配置身份、结果身份、剩余预算及业务恢复条件仍按各自规约核对。

### 4.3 沙箱资源生命周期与失败

启动前核对所选档位、本地镜像及后端条件，不自动下载。Broker 先保存创建意图，建立归属明确的网络与网关；网关就绪且零挂载/无 socket/无真实 Key 条件成立后才投送并启动任务。结束时回收有界结果、日志及审计，保存必要证据，再销毁任务容器、网关和专属网络并保存清理确认。

**资源清理确认与审计保存是两个独立完成点。** 业务失败或本地 Worker 退出后，执行器仍按原作用域取得 Broker 保存的结果审计或中断审计，再交给 [S_06](S_06_call-metering.md) 定义的计量流程。旧执行只有清理回执、缺少审计完成记录时，须补取审计；本地已保存的审计可直接复用。

Broker 明确报告审计缺失时，保存缺失状态并按 unknown 计量。读取或保存失败时，保留待恢复状态，停止后续调度。恢复继续使用原执行身份，不重跑业务。

| 故障 | 必需行为 |
| --- | --- |
| 镜像缺失、Docker 不可用 | 创建前失败，保留镜像/后端诊断；不下载、不改用 process |
| 网关未就绪或不可用 | 不启动新任务；已启动任务停止并回收已知事实；不直连模型或注入真实 Key |
| 创建/启动失败或响应丢失 | 按创建意图、资源 ID 及标签对账，清理已创建资源；未确认终止不启动替代执行 |
| 超时、取消、控制连接中断 | 关闭新启动，有界终止、回收并保存证据；沿用 S_07 时限及本规约独立收尾窗口 |
| 清理失败或终止未知 | 报告未确认、资源 ID、残留及脱敏原因，按归属对账清理，不发布完整成功 |
| restricted 不可用或限制验证失败 | 失败关闭，记录平台缺口；只允许 §1.1 的显式 container 兜底 |
| 载荷越界或网络策略违规 | 拒绝结果/请求并终止任务，不放宽白名单 |
| 归档失败或审计丢失 | 停止新工作，尽力终止执行，保留结果、待提交证据及残留；缺失用量标 unknown，不为补账重发 |

fail closed 表示无法建立所选档位保证时不继续任务，不抹去已发生消耗或诊断。客户端在 create 前持久化 sandbox-scopes 登记，ProcessExecutor 确认 Worker 结束后必须核对容器清理，未确认时返回 ExecutionUncertain。恢复仅核对资源归属、已完成结果及清理状态，不恢复容器内调用栈；未确认终止不得替代执行。必要记录包含请求摘要、镜像 ID、实际档位、资源标签/ID、状态时间、退出状态、审计引用及残留。

## 5. 适用限制与兼容性

当前实现使用 POSIX 进程管理；正式执行不支持原生 Windows。macOS 使用 libproc，Linux 使用 /proc；原生后端不可用时，ps 回退仍须提供完整枚举。平台行为验证记录见 [Runtime 与预检实施记录](../../features/F_20261114_1509_doctor-preflight-and-skills.md)。脱离受管进程组的守护进程不在当前结束保证内。执行器不提供 OS 文件系统沙箱；Scope 的接口权限和提交检查不能据此扩展为进程隔离保证。

物理执行不具备通用的恰好一次保证。外部请求可能已经生效但结果未保存，调用方须依据操作的可重复性处理。执行管理不负责撤销远端副作用。

公共入口为 `corsi.substrate.sandbox.execute(request, *, directory=None, client=None, cancelled=...)`。container 使用有限 HTTP Broker 协议，HMAC 绑定 run/execution；仅可信调度网络可访问控制端口。Broker 在 Linux 容器内运行，只有 Broker 挂载 socket。各平台的实测环境记录在对应 Feature。Docker、Broker 和宿主内核属于可信基础，不承诺虚拟机级隔离。restricted 尚未开放，显式选择立即失败，无隐式回退。第一批 S_20 准入与主动检查范围不扩展，不新增 Broker 预检项。

保留 `_container.py` 兼容入口/包装与原 MiniAgent 输入输出结构；先回归原输入、输出、usage、取消和清理，再迁移到公共桥。旧直连 socket 路径不代表满足 Broker 契约，新沙箱路径不得回落旧路径。旧运行缺少新归属证据时不伪造标签或清理确认，保留产物，使用旧入口读取或明确报告不支持继续。

## 6. 关联与验证索引

受管成功结果的方法返回时间必须有限且不晚于持久化的 deadline。监督者可在 deadline 后观察到结果，原返回时间仍作为判据。缺失或非法 deadline 的执行记录无法建立可复用的执行边界。

BrokerClient仅对幂等logs/delete的暂时HTTP408/429/500/502/503/504及连接故障最多尝试三次；create/start/wait、鉴权或非法响应不重试。清理与审计各自须有证明；耗尽后保留阻断，不重发模型调用或重复计量。procfs读取已枚举PID时的FileNotFoundError/ProcessLookupError同等视为进程消失，其他错误及两次完整空观测要求保持不变。

技术实现见 [持久化执行与中断恢复方案](../../designs/active/D-20261105-1420-kernel-runtime/design.md)。验证需要真实进程：超时或取消后所属执行结束；主进程退出后后台子进程仍能回收；调度者退出后的完整结果可以查询复用；缺少结束确认时阻止重执行和清理；同身份不同请求被拒绝。

验证入口为 [执行器行为测试](../../../../tests/kernel/test_execution.py)、[内核恢复测试](../../../../tests/integration/recovery/test_kernel_runtime.py) 与 [test_evaluation_resume.py](../../../../tests/integration/recovery/test_evaluation_resume.py)。测试执行记录单独保存。

沙箱验收对应 [沙箱设计 SB-01–SB-10](../../designs/archive/D-20261114-1532-corsi-sandbox/design.md)，以下列出验收要求，实际已执行子集见 feature；隔离强度需真实 Linux/macOS/Windows 主机 Docker 或对应 restricted 平台证据，模拟只能验证协议分支。

- **SB-01** process 正常/超时/取消/非法 Diff 与原入口行为一致，结束确认不弱化，不声称安全隔离。
- **SB-02** Shell、工程修改及任务测试可执行；daemon 元数据确认零挂载，任务看不到 socket/真实 Key，不同题可写层互不可见。
- **SB-03** 只有模型网关请求通过；公网、宿主地址、CONNECT 和非模型路径均拒绝，审计关联真实调用且无 Key 泄露。
- **SB-04** 网关非可写区写入失败，审计可回收；usage/max_calls 正确，缺 usage 为 WARN，Target 输出契约独立判断。
- **SB-05** Worker/算子/Target 无法连接 socket；Broker 拒绝 exec、privileged、bind mount 及跨 execution 请求。
- **SB-06** 正常、超时、取消、启动中断、响应丢失及清理失败均按标签对账；无重复任务，成功时全部专属资源销毁，失败时残留可见。
- **SB-07** 缺镜像、Docker/网关不可用时不非法启动、不下载、不注入 Key、不降到 process，保留证据。
- **SB-08** restricted 只读资源、写工作区、仅网关可达均通过才允许该平台启用；失败只允许显式 container 兜底。
- **SB-09** MiniAgent 兼容入口与公共入口的输入输出、文件、usage 归属、取消及清理一致，迁移后 profile 不自行控制 Docker。
- **SB-10** 归档失败、审计丢失及 Kernel 重启不补造用量、不重发已完成请求；unknown 明示，未确认执行不替代，时限遵循 S_07。

## 8. 并发执行额度与关联上下文

执行额度限制同时工作的受管执行单元，不等同于全部存活的 OS 进程数。监督进程和等待框架子调用的外层 Worker 不重复计入正在工作的执行额度；等待者仍属于原逻辑调用，数量受 max_operator_calls 限制。进程/容器的所有权、终止确认和清理职责保持第 4 节不变。

### 8.1 等待子调用时的额度

Filter 发出同步 TrainProbe 请求后，外层 Worker 等待框架返回结果。协调者在服务该请求期间让出外层执行额度，子评估取得同一个 max_active_workers 额度；子调用结束后，外层先重新取得额度，再继续执行。资源上限为 1 时仍能完成合法嵌套 Probe。让出额度不会释放原进程所有权或把等待者误标为已结束；取消、超时和父协调者退出仍清理所有受管范围。


Rollout 算子实际退出并取得结束证明后释放其执行额度。尚在进行的后处理可以继续持有逻辑调用，Target 与 grade 各自获得实际执行额度；它们的退出确认分别处理。中断时释放或重新取得执行额度以运行监督证据为准，逻辑完成与恢复由 [S_07](S_07_kernel-runtime.md#72-停止与恢复) 决定。

### 8.2 上下文与执行周期

新格式请求显式携带 run_id、call_id、execution_id 和适用的 trace_id、span_id、parent_span_id。执行重试沿用逻辑调用与 trace 身份，使用独立 execution_id 和执行 Span。Worker 在自身执行目录保存过程事件；执行器在轮询中持续收集，成功、失败、取消和恢复时共用最后收集；收集不依赖正常结果文件。主进程按已保存请求逐字段核对执行上下文后接收，不接受 Worker 通过过程事件提交正式事实。源文件传输位置在目标写入并刷新成功后推进，重读保留 record_id，身份冲突指出具体 execution_id。模型与工具子操作以其调用身份关联执行，不向算法历史开放管理轨迹。

ProcessExecutor.execute 保留同步接口；iterate 为协调者提供可推进的执行周期。关闭周期会关闭原父存活通道并等待监督者清理，不能用 Future 完成或 Worker PID 消失代替已有结束证明。真实并发和探测入口为 `tests/integration/runtime/test_durable_concurrency.py`，进程退出与续跑入口为 `tests/integration/recovery/test_durable_concurrency.py`。

进程组信号与成员退出竞争时，PermissionError 只有在完整观测确认无存活成员后才可跳过该次信号；直接子进程回收和两次空观察仍需完成。信号后仍有活成员时继续核对至原清理期限，未确认不得替代执行。问题与回归证据见 B_20261117_1543_killpg-exit-race。

## 外部 Agent 的监督与清理

本节承接原 S_19 的嵌套监督、容器执行与 SessionService 条款。Worker 的请求和回执见 [S_15](S_15_agent-components.md#外部-agent-请求与暂存交接)，提示与编辑策略见 [S_08](S_08_basic-operators.md#311-报告式-diagnose-与-agentic-optimize)。

使用嵌套现有 POSIX ProcessExecutor，AgentCommand 的 CLI 继承受管 worker 进程组；外层 scope 注册内层进程组，监督者通过父进程管道处理上级退出，超时和正常退出都清理遗留后台成员。外层 stage_timeout/total_timeout 仍有权提前终止，应按 Agent 时限配置足够开销。

默认仅传递必要系统环境（包含 Agent 自有配置的 HOME/PATH 等），额外变量经 agent.env 显式传入。临时源码与导入权限是能力边界，不宣称 OS 沙箱；外部工具可能有宿主权限，强隔离由用户配置的运行容器/UID wrapper 承担。Codex 的 workspace-write 沙箱需要运行环境支持 namespace，平台不自动绕过。

AgenticMutator 的配置、编辑交接和隔离限制如下：

- **配置：**显式设置 `sandbox: {profile: container, image: 本地镜像, gateway_ref: 网关名称}`。镜像必须包含所选 CLI 和 `/opt/corsi-env/bin/python`，CLI 必须支持网关 chat completions 接口。
- **编辑交接：**每次编辑投送独立 workspace/state；回收后继续执行原 Scope/Diff 与 CLI 完成协议校验。
- **宿主数据：**宿主 SessionService 不跨容器传递；真实模型密钥及宿主 env 白名单不投送任务。
- **支持范围：**`restricted` 未开放；旧配置缺省使用 `process`，该模式不提供安全隔离。

AgenticMutator.session_service(workspace, state, candidate, ctx) 默认返回 None；子类可返回含 instructions() 的平台 callable。说明注入真实 prompt；callable 只在平台 ProcessExecutor.execute(session_service=...) 的监督循环中执行，不序列化进 Agent 请求，不改变通用 Context。CANNBench 通过它实现有预算的评分侧 profiling 邮箱；通用模板默认不提供测量接口。

取消、超时、输出超限和父进程退出触发受管收尾。POSIX Worker 硬终止后，ProcessRun 守护进程根据存活通道关闭终止登记的调用组；监督器无法证明结束时返回 `ExecutionUncertain`。Windows 沿用 Job 管理。结束确认前保留执行范围及证据；确认实际进程或容器结束、收集必要回执后才回收目录。恢复调度资格由 [S_07](S_07_kernel-runtime.md#72-停止与恢复)判断，计量归 [S_06](S_06_call-metering.md)。

## Experiment Broker 传输与收尾

原 S_12 的容器传输在此维护。MiniAgent Experiment 的客户端、服务端使用公共 Broker 执行和生命周期，并要求 `corsi-stream-settlement-v1` 能力。能力不足时在 Task 启动前拒绝并清理。传输配置放入身份固定的载荷，`config/broker.yaml` 定义可信镜像和模型许可；实际请求仍用自身的轮数与输出上限。候选不得选择服务脚本、凭据或出口。

客户端在同一个 execute 生命周期内短轮询至可信终态。Task 结束后的有界结算最多等待 30 秒，不延长原回答 deadline、不新增请求、不接纳迟到答案；短轮询不重置原结算期限。取消或到期未结算时标注 `unsettled/target_exit`，保留原失败、持久身份与清理义务。旧运行按原实现身份恢复。流协议及传输审核见 [模型流传输](#可信模型流传输)，用量完整性见 [S_06](S_06_call-metering.md)。

### 可信模型流传输

`upstream_stream` 是 Task/Worker 的 Chat Completions 可选布尔项，公共 Experiment 可显式启用；Task 使用它必须启用可信模型网关。上游请求 `stream_options.include_usage`，网关将文本、reasoning 和工具调用聚合为下游约定的回执。验证合法 `finish_reason` 和 DONE，终止用量须完整、非负且总和一致。缺失、HTTP 错误或协议截断保留失败回执，不自动重发或填零。传输异常的诊断仅保留安全枚举 `error_kind/error_stage`、已获得的状态码、响应字节及耗时，端点、凭据和原响应正文不进入诊断。 [客户端](../../../../src/corsi/adapters/targets/harness/broker.py) · [服务端](../../../../src/corsi/substrate/sandbox/experiment_broker.py)


## 大型不可变字节输入

受管wire编码对>=4096字节内容按SHA256在单个payload内去重，buffer使用zlib/raw并声明原长度；解码校验摘要、长度和流结束，重复引用共享不可变bytes。payload自包含，旧inline $bytes兼容可读。恢复对旧新编码按同一编码规范比较语义输入，不覆写旧request。调度器发布后不保留额外编码副本；监督进程仅持有生命周期字段；worker解码后释放编码字段。该约束不改变Scope可见内容，不承诺跨调用去重或恒定磁盘占用。
