---
id: S-31-broker-lifecycle
type: S
title: Broker 资源与审计生命周期规约
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- sandbox
files:
- src/corsi/kernel/evaluation/managed.py
- src/corsi/substrate/sandbox/audit.py
- src/corsi/substrate/sandbox/client.py
- src/corsi/substrate/sandbox/broker.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/substrate/sandbox/git_workspace.py
- src/corsi/kernel/execution/supervisor.py
---


# Broker 资源与审计生命周期规约

本规约承接原 [S-10](S-10-managed-execution.md)的容器资源与审计交接，保持原署名。档位与权限见 [S-28](S-28-profiles-and-payloads.md)，机制见 [D](../designs/D-20261114-sandbox/design.md)。

## 1. 身份与操作

控制请求使用绑定 run/execution 的 HMAC 身份。业务操作为 create、start、wait、logs、delete；health 查询能力与就绪状态。没有通用 Engine API 代理。

| 条款 | 条件 | 行为 |
| --- | --- | --- |
| SB-L1 | 同身份同请求重复 create | 核对请求摘要后返回已记录资源；creating 中断状态报告不确定 |
| SB-L2 | 同身份不同请求 | 冲突，不能覆盖原执行 |
| SB-L3 | delete 先于 create 到达 | 保存关闭记录，随后 create 不得启动任务 |
| SB-L4 | 清理已有资源 | 核对 run/execution/task 及角色标签与资源记录，不凭名称推断归属 |
| SB-L5 | Worker 退出后的恢复 | 继续使用原作用域和 Broker 地址，仅补清理/审计，不重跑业务 |

客户端在 create 前通过框架指定目录保存 sandbox-scopes 回执。资源创建意图先持久化，再建立网络、网关和 Task；创建或启动回执丢失时按原身份对账。

## 2. 两个完成点

| 已有事实 | 允许动作 | 仍不成立的结论 |
| --- | --- | --- |
| Worker 已确认结束，cleanup 未确认 | 通过原 Broker 清理并核对所属资源 | 不能启动替代执行 |
| cleanup_confirmed=true，audit_saved 缺失 | 读取并保存原执行 logs 审计 | 不能认为用量已经收齐或正式结算 |
| Broker 明确报告审计缺失 | 保存缺失状态，交计量模块记录 unknown | 不能推导零调用或零消耗 |
| cleanup 与 audit_saved 均完成 | 交给调用方按业务条件恢复 | 不自动代表业务成功或可重试 |

原 Broker 对从未准入的作用域发布清理墓碑，记录无资源和镜像，并拒绝迟到的创建。该证据确认无模型调用。Target 连接被拒绝时，评估核实原执行结束、所有作用域已清理，且每个作用域提供未准入证据或完整且无违规的模型账单，才按原预算重新派发。已回收账单计入原执行，缺失审计的已准入作用域继续视为用量未知。

[reconcile_scopes](../../../src/corsi/substrate/sandbox/client.py)仅在所属 Worker 已确认停止后调用。Broker 地址变化、清理未确认、审计读取或保存失败时保留阻断；已保存审计可复用，不为补账重发模型请求。

## 3. 错误与有限恢复

logs/delete 对暂时 HTTP 408、429、500、502、503、504 及指定连接异常最多尝试三次。create/start/wait 不因传输不确定自动重发；鉴权失败或非法响应不由这条重试规则恢复。每次连接超时为 15 秒，不能将业务固定 deadline 在重试时重置。

超时、取消、网关故障及控制连接断开都需执行有界收尾；部分成功保留资源身份、已知审计和失败。无法建立所选档位条件时停止任务，不改用 process，也不删除归属未知资源。业务恢复资格归 [S-07](S-07-kernel-runtime.md)。

## 4. Experiment Broker 流结算

Experiment 使用 `corsi-stream-settlement-v1` 能力，客户端在 Task 启动前核对能力。可信镜像和模型许可来自 `config/broker.yaml`；本次调用自己的轮数与输出上限仍参与校验。

Task 结束后最多进行 30 秒的有界结算，回收已经派发请求的事实，不延长原回答 deadline、不新增请求、不接纳迟到答案。取消或结算到期保留 unsettled/target_exit 与清理义务。流式配置固定在载荷中，协议校验不完整时保留失败回执，不自动补发或填零。

具体流传输见 [Experiment Broker](../../../src/corsi/substrate/sandbox/experiment_broker.py)与[客户端桥](../../../src/corsi/adapters/shared/broker_task.py)。本地服务凭据与 Engine 身份核对由 [local_broker.py](../../../src/corsi/substrate/sandbox/local_broker.py)维护；本规约不改变主动安装、下载或真实模型调用的授权范围。

### Git 工作区能力

显式 Git 工作区调用要求 Broker 提供 `task_workspace_v1`，并使用含所选 Harness 工作区入口的 Task 镜像。Broker 按受信工件回执校验来源及摘要，只读挂载工作区归档。Task 在自己的运行目录准备可写副本。通用工件存储使用 `CORSI_GIT_WORKSPACE_ARTIFACTS`，沿用旧存储配置时接受 `CORSI_SWEBENCH_WORKSPACE_ARTIFACTS`。冻结旧调用沿用其 Broker 传输和匹配的镜像。[工作区与评分契约](S-38-swebench.md)

Harness 的工作区回调解释后端原生终态。Broker 确认容器回收与可信网关审计，并核对本次应回收的产物。补丁导出错误按失败保留。显式工作区的停止原因归档为 `workspace_stop`，旧 Task 回执由宿主在归档前归一化。冻结旧协议沿用原事件名称。

### 可信模型流传输

`upstream_stream` 是 Task/Worker 的 Chat Completions 可选布尔项，Task 使用它必须启用可信模型网关。上游请求 `stream_options.include_usage`；网关将文本、reasoning 和工具调用交接为下游约定的回执。合法 finish_reason、DONE 和完整非负的终止用量分别核验；缺失、HTTP 错误或协议截断保留失败回执，不自动重发或填零。诊断仅保留安全枚举 error_kind/error_stage、已获得的状态码、响应字节与耗时，不包含端点、凭据和原响应正文。

### 本地 Broker 与旧运行

本地 Broker 使用 Docker CLI 选择的 Linux amd64/arm64 Engine，启动时核对挂载 socket 对应的 Engine ID。凭据目录只读交给 Broker，持久状态使用命名卷；Windows 检查凭据 ACL，Linux/macOS 检查属主及权限。凭据文件要求单链接普通文件，Broker 专属目录禁止符号链接。就绪探测对缺失身份密钥返回待准备，对无效密钥拒绝，探测本身不创建准备锁。

旧直接 socket 路径不因此获得 Broker 保证；当前沙箱不回退旧路径。旧运行缺少归属证据时，不伪造资源标签或清理回执。清理只恢复资源、结果与审计交接，不恢复容器内调用栈。必要事实包括固定请求摘要、镜像 ID、实际档位、资源标签/ID、状态时间、退出状态、审计引用与残留。

## 5. 验证入口

| 检查 | 入口 |
| --- | --- |
| 身份冲突、创建中断、提前删除与资源归属 | [test_sandbox_broker.py](../../../tests/unit_tests/substrate/test_sandbox_broker.py) |
| 清理成功但审计缺失、恢复与未知用量 | [test_sandbox_audit_recovery.py](../../../tests/unit_tests/substrate/test_sandbox_audit_recovery.py) |
| 幂等操作重试及禁止重发 | [test_control_retry.py](../../../tests/unit_tests/substrate/sandbox/test_control_retry.py) |
| Experiment 实际传输与结算 | [test_experiment_broker.py](../../../tests/system_tests/substrate/sandbox/test_experiment_broker.py) |

前面三项以协议和故障构造为主；真实 Docker 与模型传输验收须单独注明环境和实际执行范围。
