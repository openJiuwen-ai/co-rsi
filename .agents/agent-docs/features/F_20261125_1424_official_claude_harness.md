---
id: F_20261125_1424_official_claude_harness
title: Claude Code Worker、固定内核 Target 与源码拒绝
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents/claude, src/corsi/adapters, src/corsi/substrate/sandbox, src/corsi/run]
files: [src/corsi/agents/claude/container_entry.py, src/corsi/substrate/sandbox/messages_gateway.py, tests/integration/sandbox/test_claude_sdk_broker.py, tests/agents/test_claude_source_unavailable.py]
designs: [D-20261125-1040-official-harness-integration]
---

# Claude Code Worker、固定内核 Target 与源码拒绝

基于 `f58ffd28` 与当前 worktree 的前序阶段。官方 Python SDK `0.2.189` 的 tag 完整提交为 `6c1b03f920981a5e93efae884a31fadbfabb9418`，随平台 wheel 发行的 CLI 为 `2.1.332`。SDK 提交只标识 SDK，CLI 按发行版本与实际二进制摘要识别。[官方 SDK](https://github.com/anthropics/claude-agent-sdk-python/releases/tag/v0.2.189) · [当前规约](../specs/corsi/S_15_agent-components.md#claude-code)

三个角色的范围在 [正式支持清单](../../../docs/zh/reference/supported-components.md) 统一核对。支持项引用各自的历史归档和复跑入口。保持 Codex Python Core 退役规则、DSH 的 RC 基线与 Pi 现行源码产物恢复规则。

## 实施

Worker 与固定 Target 共用 `PinnedBrokerAdapter` 和官方 SDK，使用 `get_server_info` 检查所选快照的本地 Skill。无工具的 Worker 问答使用空工具列表，编辑由 Broker 执行并由 Scope 审核写回。固定 Target 的外围候选仅包括显式指令和本地插件 Skill。

Messages 网关复用 DSH 已有的 SSE 和审计传输。仅 Claude 路由接受其 CLI 的 Messages 查询模式和工具元数据。客户端身份、上下文裁剪请求与可信模型选项分开处理，前两项不传递给服务。关闭 `claude-source` 的准备入口，SDK 源码与内核源码使用各自的发行范围。

## 实测

- **代码及模拟**。定向回归 52 项通过。三个源码拒绝用例通过正常 CLI，分别覆盖显式 setup、实验 prepare 和固定 Target 传入源码参数。禁止进程与网络的探针均未触发，目标输出目录未创建。
- **原生 SDK/CLI 配合模型替身**。Linux arm64、Docker Broker。最终套件为 `5 passed in 17.39s`。Worker 问答、Bash 往返、Scope 写回、取消审计和身份错误零派发均已覆盖。两个固定 Target 快照分别加载各自的 `AGENTS.md`，原生 Skill 调用把对应正文带回独立的模型请求。容器内 `agent check --backend claude` 返回 `ready: true`。
- **仓外 wheel**。wheel 包含固定身份、插件清单和 Skill、内置 SearchQA 配置。仓外的正常 `evaluate` 调用评分为 1/1，`evaluate --resume` 复用已完成评测，模型替身总计收到一次请求。
- **兼容复查**。前序 Codex、DSH 和 Pi 使用真实 Docker 与本地模型替身的选定回归为 `20 passed, 10 deselected in 123.70s (0:02:03)`。内置案例装配审计为 `8/8 builtin plans, zero model calls`。

Task 镜像 ID 为 `sha256:fee776d1fcb30e3a7032827b7426ee9d519f8b7e97d99544225495cd1e623025`，仓外 wheel SHA-256 为 `0c6e74a8d70cbc0efad09ce9c6ced5dbc34e706d6d5a6ca7ab1781643e3541d9`。证据在仓外 `/private/tmp/corsi-claude.GNZlIO`。真实 Anthropic Messages 凭据未配置，真实模型未调用。Claude 本轮只验证 Linux arm64。未找到独立的 `code-quality` Skill，使用 AGENTS 和 jw-review 检视。未运行静态检查。
