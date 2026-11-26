---
id: F_20261125_1040_official-codex-harness
title: 官方 Codex Worker 与固定内核 Target 实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents/codex, src/corsi/adapters/workers, src/corsi/run]
files: [src/corsi/agents/codex/runner.py, src/corsi/agents/codex/runtime/entry.py, src/corsi/adapters/workers/codex.py, containers/agents/Dockerfile]
designs: [D-20261125-1040-official-harness-integration]
---

# 官方 Codex Worker 与固定内核 Target 实施记录

当前契约见 [Agent 正式接入组件规约](../specs/corsi/S_15_agent-components.md#官方-codex-固定内核-target-与通用-worker)。

官方稳定版选择 `rust-v0.172.0`，完整 commit 为 `3d86e43b075adeba2193ec5c22ac92f55afd82e6`。使用同版本的 Python SDK 和预编译运行时，沿用 Broker 的隔离、Responses 网关、取消与审计。固定内核与候选外围资源独立标识。通用 Worker 通过 Scope 暂存并验证写回。Python Core 的现行种子和文件哈希清单已退役，历史设计与档案仍可供原运行追溯。

## 验证与限制

本次验证基于 `f58ffd28` 与当前工作区差异。Linux amd64 Task 镜像在 OrbStack 上构建，镜像 ID 为 `sha256:9f855acfa71a2bbe7c35b9b2826229f10911b85bd7e4d229fa1913f65314a5af`。容器中 `codex --version` 返回 `codex-cli 0.172.0`，`rustc` 和 `cargo` 均不可用。

| 验证 | 实际结果 |
| --- | --- |
| 公开配置、兼容失败、Scope、Filter、RSI Lab、Harness 选择 | 86 项通过，包含本机官方 app-server 与模型替身。 |
| Responses 故障和 `agentic_mutator` CLI 相关回归 | 65 项通过，包含本机官方 app-server 和可信网关。 |
| Linux amd64 真 Docker Broker 与本地模型替身 | 6 项通过，覆盖候选指令、插件 Skill、shell 结果回传、三种取消后的审计和清理、通用 Worker 问答及编辑。仓外 wheel 调用 `corsi evaluate`，SearchQA fixture 评分为 1/1，`--resume` 沿用结果，模型替身总计收到一次请求。 |
| 现有仓外 wheel 流程 | 2 项通过，覆盖内置配方装配及 MiniAgent 准备、迁移、运行和恢复。 |

Docker 用例使用独立运行标识。此前复跑中复用固定标识时，Docker 返回容器名称冲突，导致 Broker 创建阶段报错。验收入口见 `tests/integration/sandbox/test_codex_sdk_broker.py`。真实模型服务凭据未配置，真实模型验收尚未执行。内核源码演进 Target 属于后续阶段。


## 发行身份跨容器校验返修

复查发现，控制端原先仅在归一化配方时校验发行身份，容器仅核对镜像内的包版本。两个检查之间缺少身份交接，其他发行版镜像可以执行模型调用并返回候选文件。现在 Worker 和 Target 均将冻结身份传给 Broker Task，容器核对镜像身份后才启动 Codex。控制端使用具备该校验的注册入口，使旧镜像在模型派发前停止。

返修版基于 `f58ffd28` 与本工作区差异。Linux amd64 镜像 ID 为 `sha256:29d8f4a98148f79a08a0a5577038700b36df61943c6870bb45ec1c5d0a3fc899`。

- 定向行为回归 66 项通过。
- 真实 Docker Broker 和本地模型替身 9 项通过。版本差异、同版本 commit 差异、旧镜像缺少校验入口三个场景均覆盖 Worker 问答、Worker 编辑和固定 Target。三个场景的模型请求与 Worker 写回均为零。
- 重新构建并仓外安装 wheel，现有打包回归 2 项通过。Docker 用例包含仓外 SearchQA `evaluate --resume`，确认已归档的发行身份匹配冻结配置，恢复期间无重复模型请求。
- 当前环境未配置独立 Responses 模型凭据，真实模型验收未执行。
