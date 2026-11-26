---
id: F_20261125_1329_official_dsh_harness
title: DeepSeek Harness RC 三类接入与本地验收
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents/dsh, src/corsi/adapters, src/corsi/substrate/sandbox, src/corsi/run]
files: [src/corsi/agents/dsh/container_entry.py, src/corsi/agents/dsh/source/build.py, src/corsi/substrate/sandbox/messages_gateway.py, tests/integration/sandbox/test_dsh_sdk_broker.py]
designs: [D-20261125-1040-official-harness-integration]
---

# DeepSeek Harness RC 三类接入与本地验收

候选基于已提交的 `f58ffd28` 和本 worktree 前两阶段实现。按无稳定版时采用匹配发行物的规则选定官方 `dsh-v0.2.2-rc.2`，完整提交为 `ddac96760b6edf8fa0fe17cbdcf0b512f4c12b2c`，PyPI SDK/runtime 都是 `0.2.2rc2`。通过 [Agent 组件规约](../specs/corsi/S_15_agent-components.md#deepseek-harness-rc) 查阅当前接口。

## 实施决策

两种预编译角色使用官方 Python SDK 和 runtime wheel。实验启动时冻结发行身份，Task 核对 SDK/runtime 分发包及实际启动器版本。固定内核 Target 在 Cordis 叠加层加载 `AGENTS.md` 和本地插件，先核对激活回执再发任务。源码 Target 编译官方 RC 的 Node 载体，由 SDK 指定绝对 `dsh_bin`。独立构建机按锁文件装配依赖，候选构建禁网，缓存与输出保存在仓外。发布回执将选定内核文件、构建环境和产物摘要绑定。

DSH 的原生 DeepSeek 适配器使用 Messages。Broker 新路由校验物理调用、模型和输出限制，转发上游原生 SSE，只有终态及用量字段齐全才记录完整 token 用量。RC 的默认 profile 还会发送 session log 与插件包清单，Task 在可信 profile 层关闭这两项附加上报。当前 Broker 收完一条有界 SSE 响应后交付 Task。

## 证据

- **代码和装配**。公共注册表、Scope、Benchmark、Worker 和 AgentTarget 贯通三类入口。仓外 wheel 通过 `agent plan` 装配内置 SearchQA。定向回归 43 项通过，含原 Codex 小型 Rust 构建和取消夹具。使用同一 Broker 路由复跑 Codex 原生 8 项通过，另 4 项超出本次选测。
- **模型替身与原生运行时**。Linux arm64 OrbStack 29.8.2 使用实际 SDK、官方预编译 Task 和 Broker。8 项运行用例通过，另有独立源码构建取消用例通过。Worker 问答、真实 Bash 工具结果往返、无 Rust 和 Scope 写回通过。版本不符时零请求且零写回。取消时保留待结算的未知用量。同一个固定镜像运行两个快照，实际 Messages 请求分别出现各自的 `AGENTS.md` 与插件标记。故障插件零模型请求。
- **源码原生对照**。同一官方基线编译两份产物，候选只修改 `packages/core/agent/src/dispatch.ts` 的 `agent/inbox/claimed` 事件分派。真实工具将候选标记带回第二次模型请求，基线给出对照值。两份归档分别记录所选快照和产物。在 Broker 缺少产物回执的对照中零模型请求。并发读取既有候选复用同一发布回执。独立取消测试确认构建容器退出且无发布回执。显式 `setup --offline` 返回原基线身份。
- **仓外 wheel**。固定 Target 与源码 Target 分别完成 SearchQA 单题夹具评测，各得到 1 题正确。两次 `evaluate --resume` 各复用原评测并保持模型请求总数为 1。wheel SHA-256 为 `9dac026adf2dbf1034d56c569f73290e97657f89d159f8620ec3cfae767a8c1b`。
- **构建实测**。macOS 27.2.1 arm64，Docker 10 CPU 可用，构建容器上限 6 CPU、12 GiB。使用已下载的依赖缓存重新准备基线耗时 102.419 秒，单文件候选从复用缓存的工作区编译打包耗时 40.730 秒，两项均为容器计时。最终缓存约 2.3 GiB，构建工作区约 2.6 GiB。基线及候选发布产物分别为 203,942,174 和 203,948,983 字节。宿主空闲块采样期间有文件系统回收，无法从差值推断磁盘峰值。
- **身份回执**。Task 镜像 `sha256:3e3c670127006304bf26be3b04d2f6995a2632a86bee1832170f944eac4663bd`。源码基线及改动产物 SHA-256 分别为 `ddc37faa44f5d0cb50b443f1aa542af6288aa583001941657456551bcb0fe812` 和 `c99c178d85ea58f21cd0d6e2d1b3fd6dd1d0e05a0153d10ea7f8b5dbcd4d2142`。

仓外证据目录为 `/private/tmp/corsi-dsh.0ICUqh`。测试输出见 `dsh-test-final.log`、`dsh-build-cancel.log`、`regression.log`、`codex-docker-regression.log`。构建及发布回执位于 `managed-clean`。

## 独立复查与返修

- Compose 启动说明改为构建 `corsi` 和 `corsi-dsh`。`broker` 复用 `corsi` 的 framework 镜像。通过 Compose 的构建计划核对两个目标和镜像标签。
- Messages 回归用本地上游复现了一个少计用量的错误。上游只在起始事件报告临时输出计数时，网关曾将其当作最终值。修复后该调用保留未知用量，含最终计数的对照正常结算。Messages 与 Responses 定向用例共 16 项通过，另有公共入口与 Broker 定向回归 45 项通过。
- 返修后重新构建 Linux arm64 镜像并安装新 wheel。复跑 DSH 原生用例 8 项通过，包含 Worker Scope 写回、两类 Target 的候选对照、仓外 SearchQA 评测及恢复。源码候选用例复用已有受管产物，独立构建取消用例 1 项通过。通过正式 CLI 离线核对了原源码构建身份。
- 共用 Broker 的 Codex 原生回归 8 项通过，4 项超出本次选测。初次使用的旧验证镜像只有 `container_entry:main`，Task 在派发模型前退出。改用提供当前 `run_pinned_task` 入口的 Linux arm64 镜像后，通过工具往返、取消、身份拒绝及仓外评测恢复。
- 本次复查使用的镜像 ID 为 `sha256:ebf83532476fa17de8e2defa2b20bca4915d4e0ebb74a37b14f4389d0d376392`，wheel SHA-256 为 `b650ce99127f40dbeffee67db922572b04c2b894796e3cf34eaade91bc1cd554`。仓外复验日志位于 `/private/tmp/corsi-dsh-review.OwLGRy`。

## 遗留

本阶段缺少独立 DeepSeek Messages 凭据，真实模型验收待执行。已验证 Linux arm64，Linux amd64 未重跑 DSH 原生用例。未找到独立的 `code-quality` Skill，代码检视使用仓库 AGENTS 与 jw-review。未运行静态检查。

共享构建端的故障与复验见[Node 源码产物恢复记录](../bugfix/corsi/B_20261125_1406_node_source_publication_recovery.md)。
