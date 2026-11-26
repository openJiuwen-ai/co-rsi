---
id: F_20261120_1107_substrate-broker-and-process-ownership
title: Harness Broker 与进程管理归属
type: F
created: '2026-11-20'
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
designs: []
design_note: 用户在对话中确认两项迁移、旧容器兼容范围与验收顺序。
modules:
- src/corsi/substrate/sandbox
- src/corsi/substrate/process
- src/corsi/adapters/targets/harness
files:
- compose.yaml
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/substrate/sandbox/responses_gateway.py
- src/corsi/substrate/sandbox/payload.py
- src/corsi/substrate/process/command.py
- src/corsi/substrate/process/supervision.py
- src/corsi/substrate/process/_parent_guard.py
- src/corsi/adapters/targets/harness/broker.py
- tests/adapters/broker/test_experiment_broker.py
---

# Harness Broker 与进程管理归属

Harness Target 提交题目和候选快照，底座接管任务隔离和网关回收。Runner、Worker、Benchmark、Target、Operator 与 Doctor 统一从底座调用命令和进程监督。[架构](../../../docs/zh/explanation/architecture.md)

## 实施决策

Broker 创建新网关时使用迁移后的模块入口。Docker 保留容器创建时的 Entrypoint，因此收尾对归属验明的容器识别新旧两种入口，先停止网关，再读审计。共享传输标识由既有 payload 模块维护，Target 在创建回执中核对传输和运行所需能力。

进程管理整包迁移，保留监督模块通过同目录定位守护脚本的方式。JiuwenSwarm 连续会话的实现清单从实际加载的 ProcessRun 模块取得监督文件及守护脚本。MiniAgent 在加载候选代码前预加载底座监督模块。

## 验证

| 场景 | 结果 |
| --- | --- |
| 源码基线 | 74 个用例和 2 个子测试通过。 |
| Broker 源码回归 | 58 个用例通过。旧 Entrypoint 的模拟 Docker 元数据触发正常停止，重启后的 Broker 保存审计并回收资源。 |
| 进程及调用方回归 | 258 个用例和 73 个子测试通过，2 个 Windows 专属用例跳过。 |
| Compose 本地 provider | 用原 Compose entrypoint 启动服务。Codex 和 JiuwenSwarm 依次通过同一个 Broker 完成 SSE，分别结算 23 和 6 tokens。Docker inspect 确认新 Responses 入口。两次任务的审计均保存，容器和网络均回收。 |
| 容器调用上限 | Codex 工具返回后尝试第二次模型请求。上限为 1，provider 实收 1 次，审计记录违规，结算 23 tokens。 |
| 真实旧入口与取消 | 从迁移前源码取得网关模块，在验证镜像中按旧入口启动。新 Broker 取消任务后保留最终中断审计，Docker 确认资源移除。新入口的 Codex 工具调用和三种取消时机共 4 个用例通过。 |
| 仓外 wheel 与 Linux 镜像 | 仓外安装后的 CLI 准备、运行和恢复用例通过。用 wheel 和真实构建镜像分别启动进程，验证正常退出、超时、取消和父进程被杀后的回收。仓外检查确认 JiuwenSwarm 清单包含相邻的 supervision.py 和 _parent_guard.py，MiniAgent 两个容器 shell 用例通过。 |

容器测试使用本地 provider。OrbStack 上直接解析宿主名的 Codex 用例首次失败，改用 host.docker.internal 后通过。Codex 和 JiuwenSwarm 镜像均从仓库 Dockerfile 对应阶段构建。

## 兼容范围

服务端沿用既有传输及 Docker 作用域记录。JiuwenSwarm 连续会话冻结的 bundle_digest 包含驱动源码，导入路径迁移后摘要随之变化。持有迁移前摘要的 Recipe 仍按现有实现身份校验拒绝跨版本续跑。
