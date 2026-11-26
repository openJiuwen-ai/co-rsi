---
id: F_20261114_1737_broker-sandbox
title: Broker 沙箱隔离与 Agent 接入实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-14'
updated: '2026-11-16'
designs:
- D-20261114-1532-corsi-sandbox
modules:
- src/corsi/substrate/sandbox
- src/corsi/kernel
- src/corsi/agents/miniagent
- src/corsi/adapters
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/execution/worker_model.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/agents/miniagent/_container.py
- compose.yaml
- README.md
- tests/integration/sandbox/test_sandbox_docker.py
- src/corsi/substrate/sandbox/__init__.py
- src/corsi/substrate/sandbox/agentic.py
- src/corsi/substrate/sandbox/broker.py
- src/corsi/substrate/sandbox/client.py
- src/corsi/substrate/sandbox/docker_api.py
- src/corsi/substrate/sandbox/miniagent.py
- src/corsi/substrate/sandbox/model_gateway.py
- src/corsi/substrate/sandbox/payload.py
- src/corsi/substrate/sandbox/process.py
- src/corsi/substrate/sandbox/service.py
---

# Broker 沙箱隔离与 Agent 接入实施

本特性将 Docker 管理权集中到 Broker，让任务容器只取得受限文件载荷和模型网关地址，并在接受执行结果前确认资源清理。实现对应 S_10 与 S_15。本文从原第二批合并记录拆出；restricted 和三平台全部验收仍未完成。

## 1 范围与平台选择

方案依据：[D D-20261114-1532-corsi-sandbox](../designs/archive/D-20261114-1532-corsi-sandbox/design.md)。当前契约：[S_10](../specs/corsi/S_10_managed-execution.md)、[S_15](../specs/corsi/S_15_agent-components.md)。

用户要求 macOS/Linux/Windows 可用，并澄清 Windows 可以与 Docker 容器交互。实现采用平台无关 HTTP 客户端与 Linux 容器内 Broker，HMAC 绑定 run/execution；只有 Broker 持有 Docker socket。该选择不等于原生 Windows Runtime 已支持。

开发基线为 corsi-batch2-design 的 `12cdf868`。阶段原时限来自[阶段时限实施](F_20261114_1737_stage-timeouts-retries.md)，审计正式入账与预算控制由[用量与预算实施](F_20261114_1737_usage-budgets.md)负责。沙箱不推进业务阶段，也不将临时审计直接当作 run settled。

## 2 实际行为与开发决策

substrate/sandbox 提供 process/container 入口。process 复用 ProcessExecutor；restricted 显式失败，不降级。Broker 只开放 create/start/wait/logs/delete，保存创建意图、实际镜像、归属标签、资源 ID 与状态，相同身份不同载荷冲突。任务零宿主挂载、仅 internal 网络、使用占位模型 Key；网关固定上游、模型和输出上限，rootfs 只读，审计暂存在限量 tmpfs。

真实 Docker 测试发现停止容器的 tmpfs 不能通过 archive 假定回收。网关因此向自己的 stdout 写出完整审计快照，Broker 有界读取最后快照；任务伪造账单不能覆盖它。MiniAgent container 路径迁入 Broker；外部 Agent 按一次编辑投送 workspace/state，安全回收后继续原 Surface/Diff 检查。Compose 只有 Broker 挂载 socket，调度方等待服务健康；不自动拉取镜像。

外层 Worker 结束不代表容器已经结束。客户端在 create 前持久化 sandbox-scopes 登记，ProcessExecutor 确认 Worker 结束后核对 Broker 清理，失败时保持 ExecutionUncertain。delete-before-create 保存关闭记录，阻止迟到创建产生孤儿；watchdog 同时按原 deadline 清理失联任务。先确认任务停止，再回收中断审计，清理失败不能发布成功。

### 2.1 取舍与未采用方案

采用有限操作 Broker，拒绝让每个适配器直接持有 socket，因为后者无法限制 Docker 管理权限。process 只用于可信代码，不把进程组监督等同于文件/网络隔离；restricted 未获平台验证前保持不可用，避免静默降级扩大权限。审计从独立网关回收，拒绝依赖任务自报账单。

## 3 检视与修复

按 jw-review 核对权限链、载荷边界、鉴权、资源归属、Agent 接入及恢复清理。没有运行格式化或静态检查；安全边界仍需独立人工代码审查，本次代码自查不替代它。

| 问题 | 修复与复查 |
| --- | --- |
| 外层 Worker 结束早于容器清理 | 持久化登记，执行器结束确认前对账；真实 Docker 超时和清理失败恢复测试 |
| 运行中网关失效 | 终止任务并拒绝完整成功；Broker 故障测试 |
| 载荷全量读取后才判断大小 | 按剩余总限额读取，限制文件数、路径、tar 类型和总字节 |
| 容器配置提前返回丢失模型参数 | 保留 reasoning_effort/llm_max_retries；原生配置回归 |
| 停止容器的 tmpfs 审计不可回收 | 从可信网关 stdout 回收；真实 Docker 验证 |

## 4 验证范围与结果

环境为 macOS arm64、Python 3.13、OrbStack Linux Docker。验收从已有镜像离线派生标准库测试镜像，只添加 Python 路径，没有下载镜像或调用真实模型。测试覆盖任务网络与凭据隔离、daemon 元数据零挂载、网关只读文件系统、编辑往返、外层超时清理，以及清理失败阻止恢复。它们不能替代完整发行镜像、实际编码 CLI 或其他主机平台的验证。

协议测试位于 tests/substrate/test_sandbox_*.py；接入回归位于 tests/test_model_gateway.py、test_miniagent_adapter.py、test_agentic_mutator.py。真实 Docker 测试为 tests/integration/test_sandbox_docker.py，需显式设置 CORSI_SANDBOX_TEST_IMAGE。从 CO-RSI/v1_mvp 使用已初始化 Python 并设置 PYTHONPATH=src:.。各联合批次的通过数和失败修复历史统一见[联合回归记录](F_20261114_1737_usage-budgets.md)。

`docker compose --profile sandbox config --quiet` 已通过，未部署用户服务。测试按自身标签核对并清理容器及网络；收尾确认没有本次资源残留，核对镜像 ID 后删除派生测试镜像，保留原基础镜像。

## 5 使用限制与遗留

restricted 的平台文件/网络约束未实现，选择即失败。macOS 连接 Linux Docker 之外的主机平台尚未验收；完整 CO-RSI 容器镜像和实际编码 CLI 的模型往返未验证。Broker 只支持 chat completions，不支持任意模型 API 或宿主 SessionService 跨容器传递。

旧 _container.py Engine 保留兼容代码，新路径不回落它，标准 Compose 不再给 Worker socket。2026-11-16 合并保留第一批进程范围管理，执行器先核对进程结束证明，再对账 Broker 资源；协议替身回归覆盖清理失败阻止恢复，联合结果见用量与预算实施记录。本次合并未重新运行真实 Docker 隔离验收。沙箱设计保持 active/in-development，reviewers 为空，不补造人工安全评审或三平台交付确认。
