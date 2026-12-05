---
id: S-28-profiles-and-payloads
type: S
title: 沙箱执行档位与载荷规约
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- sandbox
files:
- src/corsi/substrate/sandbox/__init__.py
- src/corsi/substrate/sandbox/broker.py
- src/corsi/substrate/sandbox/payload.py
- src/corsi/substrate/sandbox/experiment_broker.py
---


# 沙箱执行档位与载荷规约

本规约从原 [S-10](S-10-managed-execution.md)承接沙箱档位、公开载荷与权限边界，保持原作者。机制见 [D](../designs/D-20261114-sandbox/design.md)，资源状态见 [S-31](S-31-broker-lifecycle.md)。

## 1. 显式执行入口

`corsi.substrate.sandbox.execute(request, directory=None, client=None, cancelled=...)` 按 request.profile 分派；没有隐式档位回退。

| 档位 | 行为 | 保证边界 |
| --- | --- | --- |
| process | 要求显式 evidence directory，检查身份、deadline、argv、files 和结果路径后调用本地包装 | 可信执行与生命周期管理，不是文件/网络安全隔离 |
| container | 使用显式客户端或环境指定的 Broker | 按受信镜像、网关及有限载荷执行；Docker 是信任基础 |
| restricted | 立即抛 SandboxError | 当前不可用；旧方案中的平台隔离目标不是当前保证 |
| 非法档位或缺少 process 目录 | ValueError | 不启动替代档位 |

## 2. Container 请求与载荷

Broker 接收的字段集合固定为 `run_id`、`execution_id`、`task_id`、`profile`、`deadline`、`image`、`argv`、`files`、`result_paths`、`gateway_ref`。多余字段拒绝；deadline 必须有限，创建前检查尚未到期，镜像与网关必须在受信许可中。

| 条款 | 约束 | 核验点 |
| --- | --- | --- |
| SB-P1 | 不接受任意 HostConfig、privileged、host 网络或宿主挂载字段 | [validate_request](../../../src/corsi/substrate/sandbox/broker.py) |
| SB-P2 | 载荷和结果路径需满足相对路径、类型和大小限制，归档拒绝越界与链接逃逸 | [payload.py](../../../src/corsi/substrate/sandbox/payload.py) |
| SB-P3 | 任务不持有 Docker socket 或真实模型 Key，任务可写层按执行隔离 | Broker 创建的资源配置 |
| SB-P4 | Experiment Broker 的额外挂载只能由注册 Harness 的受信产物回调生成 | [task_mounts](../../../src/corsi/substrate/sandbox/experiment_broker.py) 与 [注册项](../../../src/corsi/agents/registry.py) |

SB-P4 不开放用户任意挂载；例如 [Codex 传输](../../../src/corsi/agents/codex/source/transport.py)校验产物后交付只读挂载。旧 S-10 的“全部 Task 零挂载”不能覆盖这一已存在的受信路径。

## 3. 网络、网关与用量

任务网络由 Broker 建立，模型请求通过受信配置选择的网关；不得由候选选择任意上游、服务脚本或凭据。网关使用只读根文件系统及专用可写审计位置，通过有界日志交付审计快照。Experiment 的额外服务出口来自受信配置，不授予任意公网访问。

`max_calls` 限制实际请求次数，与 Token/费用预算分开。缺失 usage 保留未知，不补造零账单；Target 对结果的用量要求仍可独立使评分失败。正式计量与预算见 [S-06](S-06-call-metering.md)。网关不可用或鉴权失败时不向任务注入真实 Key，不回落到直接模型访问。

## 4. 验证入口

[载荷测试](../../../tests/unit_tests/substrate/test_sandbox_payload.py)核对路径与归档约束，[Broker 测试](../../../tests/unit_tests/substrate/test_sandbox_broker.py)核对权限字段、身份及资源配置。真实容器的网络、挂载和凭据隔离需由 [Docker 验收](../../../tests/system_tests/substrate/sandbox/test_sandbox_docker.py)检查；测试替身不能证明宿主上的隔离强度。
