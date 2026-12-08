---
id: D-20261114-sandbox
type: D
title: 沙箱与 Broker 设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- sandbox
files:
- src/corsi/substrate/sandbox/__init__.py
- src/corsi/substrate/sandbox/broker.py
- src/corsi/substrate/sandbox/client.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/substrate/sandbox/payload.py
sources:
- id: D-20261114-1532-corsi-sandbox
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 82889ef1e531fca877b8ebbb8bf6db149f85dc04
- id: F_20261114_1737_broker-sandbox
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: d0df2b6f1de3cd661a084752de3728d2f366582e
- id: F_20261119_2049_responses-sdk-transport
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 92ef2ea2d01e4d03195b29a0118477e64e7ad9fa
- id: B_20261116_1431_interrupted-sandbox-usage
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: a2782849ca56c8af79c34d37313beb7c5686131f
---

# 沙箱与 Broker 设计

沙箱接收一个有固定执行身份和截止时间的载荷，选择显式执行档位，交回结果、清理状态与审计。例如 Harness 请求容器执行时，客户端登记所属沙箱范围，Broker 创建任务与网关，结束后清理资源并交付审计。业务是否成功、是否重试和是否晋升仍由调用方决定。

## 1. 职责与代码入口

```text
src/corsi/substrate/sandbox/
├── __init__.py          # process/container/restricted 的显式分派
├── process.py           # 可信本地执行包装
├── client.py            # HTTP 调用、范围登记及清理/审计恢复
├── broker.py            # 执行身份、资源归属与 Docker 生命周期
├── experiment_broker.py # Harness 策略、受信产物挂载和流结算
├── payload.py           # 路径、载荷、归档及回执解析
├── local_broker.py      # 本地 Broker 服务与凭据准备
├── service.py           # 有限控制协议与到期清理
├── service_network.py   # 受信服务的网络配置
└── gateways/            # Chat、Responses、Messages 等模型传输
```

| 相邻职责 | 维护方 | 本模块交接 |
| --- | --- | --- |
| 业务阶段、重试、正式结果提交 | Kernel/评估层 | 本模块保留执行事实，不推进演进阶段 |
| 本地进程结束证明 | 执行监督器 | 本地 Worker 结束后仍需核对所属沙箱资源 |
| 源码产物和调用载荷 | Harness/适配器 | 受信实现产生载荷或产物描述，候选不能选择任意 Docker 参数 |
| 正式费用和用量 | 计量模块 | 网关审计是输入证据，不等同已正式结算 |
| Broker 服务准备和配置 | 运行入口与本地 Broker | 提供可信镜像、网关、凭据和 Engine 身份 |

入口见 [execute](../../../../src/corsi/substrate/sandbox/__init__.py)、[Broker](../../../../src/corsi/substrate/sandbox/broker.py)、[客户端](../../../../src/corsi/substrate/sandbox/client.py)。本地进程监督本身不属于容器安全隔离；其结束判据见 [S-10](../../specs/S-10-managed-execution.md)。

## 2. 当前支持的档位与信任边界

`process` 是可信本地执行，不提供文件系统或网络安全边界；`container` 通过 Broker 执行；`restricted` 当前入口明确拒绝，不能把旧设计中的目标能力当作已实现保证。档位失败不隐式降级。

基础 Broker 不接受用户提供的 bind mount 或任意 HostConfig。Experiment Broker 则可以通过 Harness 注册的 `artifact_mounts` 回调生成受信源码产物挂载；例如 [Codex 产物传输](../../../../src/corsi/agents/codex/source/transport.py)校验并以只读挂载交付构建产物。因此当前规则是“调用载荷不得任意指定宿主挂载”，不能笼统声称所有 Task 均零挂载。

真实模型凭据由网关持有，任务通过受控网络使用网关；受信配置还可声明专用服务路由。候选不能自己扩大路由范围。Docker、Broker、受信 Harness 实现和宿主内核属于信任基础，不能据此声称虚拟机级隔离。

## 3. 身份与一次执行

| 事实 | 记录位置或主体 | 作用 |
| --- | --- | --- |
| 固定请求与摘要 | Broker 的 run/execution 记录 | 相同身份重入校验；冲突请求拒绝 |
| 创建意图、资源 ID 与标签 | Broker | 部分创建与响应丢失后定位所属资源 |
| sandbox-scopes 回执 | 客户端经框架指定目录保存 | Worker 退出后核对清理和审计是否完成 |
| 模型审计 | 网关、Broker 及客户端回执 | 保留已知用量、缺失或待结算状态，交计量模块处理 |

```mermaid
sequenceDiagram
    participant C as 客户端
    participant B as Broker
    participant T as Task 与网关
    participant K as 执行监督与计量
    C->>C: 保存 sandbox-scopes 身份
    C->>B: create 固定请求
    B->>B: 校验并保存创建意图
    B->>T: 建立受管资源并投送载荷
    C->>B: start / wait
    T-->>B: 输出与审计
    B-->>C: 有界结果
    C->>B: delete 原执行资源
    B-->>C: cleanup_confirmed
    C->>B: logs 原执行审计
    C->>C: 保存 audit_saved
    C-->>K: 结果、清理与审计事实
```

`cleanup_confirmed` 与 `audit_saved` 是两个完成点。客户端在异常路径也尝试 delete；Worker 已确认结束后，监督器按原回执对账。只补清理或审计不重新执行业务。不能因容器已删除就推断用量已正式提交。

### 外部 Target 需求

组件检查进程用已规范化的 Target 配置调用可选 `broker_requirements`，将有效需求放入已有运行身份的组件声明。控制进程从对应身份读取需求，在派发前核对 Broker 协议、适用能力、镜像及网关额度。未声明需求的 Target 保留原有装配路径。

外部 Target 使用 Broker 的原始容器 Task 与 Chat Completions 网关。本机自动 Broker 在启动前组装网关策略，优先采用 Experiment 的 `broker.max_calls`，其次采用宿主环境的 `CORSI_BROKER_MAX_CALLS`。两者均未设置时，Target 默认限额为 11，Recipe 显式声明更高的 `max_calls` 可提高限额，Worker 按操作额度设置。外部 Broker 的镜像白名单和网关上限由服务部署决定。Task 输出、设施错误、产物和用量通过现有逐次评测路径归档。

### Task 资源与模型角色

Recipe 的容器资源请求经适配器传入 Broker。Broker 在创建资源前校验部署上限，并用有效内存、NanoCPUs 和 PIDs 创建 Task 容器。资源回执记录实际应用的配置。网关容器沿用自己的受信部署配置。

绑定按稳定名称选择信任配置。一个 Task 的模型网关使用同一物理请求计数。各角色在受信配置内选择上游别名、采样和推理参数、输出上限及单请求超时。本地 Broker 由宿主环境解析别名，外部 Broker 由部署绑定解析别名。Task 按名称选择已批准角色，独立网关保存上游地址和凭据。请求派发前在同一锁下核对角色额度与总额度，审计以实际请求模型记录用量和角色。

共享额度优先核对。若共享额度仍可用，角色子额度用尽只拒绝该角色的请求，审计记下角色、原因和次数。其他角色可继续派发，成功的 Task 输出及编辑工作区按正常回执交付。共享额度用尽后拒绝请求时，审计设置 Task 的 `budget_exhausted` 标记并按请求角色累计拒绝次数。

启用 NativeOptimize 历史查询并选择 LiteAgent 容器编辑时，运行装配为编辑调用加入 `worker_history_v1`。本地 Broker 准备和外部 Broker 就绪检查使用同一能力集合，实际派发再次检查能力。Worker 工具携带评测及任务标识或快照路径，Broker 转发固定 mailbox 消息。宿主以冻结历史、调用 Scope 和 Benchmark 公布的逐项摘要产生分页响应。候选索引可提供算法裁决状态，供 Worker 发现已淘汰候选。容器只收到授权投影。

### 执行产物交接

Broker 在选用产物采集的 Task 启动前连接 Docker 输出流，运行时持续写入受限前缀。Broker 在创建执行时确定单项留存上限并写入执行回执，日志捕获、停止后的结果文件回收和中断恢复都复用该值。完整产物的上限由部署和 Target 配方声明，内联输出和工作区仍受原有传输限制。Task 确认停止后读取声明的普通文件。既有小型 Task 回执用于业务输出和计量，大产物通过原 Broker 的执行身份分块回收。结果文件路径逐级检查，摘要校验传输完整性。

受管进程把产物写入 Run Archive，校验长度和摘要后原子发布。清单提交后确认释放 Broker 副本。进程退出时复用已有 sandbox-scope 回执恢复交接，控制端只向相同的受信归档补写。Broker 的容器和网络清理与产物留存分别确认，远端下载可在执行资源释放后继续。

## 4. 失败与恢复

| 窗口 | 处理 |
| --- | --- |
| create 中断 | 原状态为 creating 时报告不确定；按归属清理，不能用同身份从头再建 |
| 镜像、网关或载荷校验失败 | 停止，不下载镜像或回退到 process |
| 业务超时/取消 | 保留原 deadline，清理和审计分别完成或保留待恢复状态 |
| cleanup 成功但审计保存失败 | 按原 run/execution 补取审计，不重复业务调用 |
| Broker 地址变化或资源归属无法确认 | 阻止恢复，不凭同名资源猜测身份 |

客户端仅对有限的幂等读取/删除操作重试；详情见 [S-31](../../specs/S-31-broker-lifecycle.md)。Experiment Broker 的流结算保持原回答 deadline，额外的结算窗口只回收已有请求事实，不接受迟到答案或新增请求。

如果连接拒绝后，原 Broker 对该执行返回从未创建资源的清理墓碑，客户端将未准入事实和空模型账单保存在回执。受管评估核对 Worker 退出及全部作用域证据，并保留已准入作用域的完整账单，再按原预算重新派发 Target。

## 5. 契约、依据与验证

- [S-28 执行档位与载荷](../../specs/S-28-profiles-and-payloads.md)：公开入口、信任边界和载荷限制。
- [S-31 Broker 生命周期](../../specs/S-31-broker-lifecycle.md)：身份、有限操作、资源清理、审计与流结算。
- [执行收尾窗口 N](../../notes/N-20261118-independent-cleanup-windows.md)：相邻执行监督器的失败经验，归属 managed-execution，不归入沙箱业务。

本设计沿用[原沙箱设计](design.md)的作者与职责依据，并以当前源码核对机制。[Broker 测试](../../../../tests/unit_tests/substrate/test_sandbox_broker.py)使用 Engine 替身验证协议和归属，[Docker 集成测试](../../../../tests/system_tests/substrate/sandbox/test_sandbox_docker.py)承担真实隔离检查。前者通过不等于后者已验收。

## 行为契约与经验

- [沙箱执行档位与载荷规约](../../specs/S-28-profiles-and-payloads.md)
- [Broker 资源与审计生命周期规约](../../specs/S-31-broker-lifecycle.md)

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `D-20261114-1532-corsi-sandbox` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261114_1737_broker-sandbox` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261119_2049_responses-sdk-transport` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261116_1431_interrupted-sandbox-usage` | zhangzhongteng | zhangzhongteng1@huawei.com |
