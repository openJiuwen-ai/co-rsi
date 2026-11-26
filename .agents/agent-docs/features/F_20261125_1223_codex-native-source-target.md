---
id: F_20261125_1223_codex-native-source-target
title: Codex 内核源码 Target 实施与验收
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents/codex/source, src/corsi/run, src/corsi/substrate/sandbox]
files: [src/corsi/agents/codex/source/build.py, src/corsi/agents/codex/source/runner.py, src/corsi/agents/codex/source/transport.py, tests/integration/sandbox/test_codex_sdk_broker.py]
designs: [D-20261125-1040-official-harness-integration]
---

# Codex 内核源码 Target 实施与验收

基于 `f58ffd28` 及当前 worktree 差异。锁定 [官方发布版本](https://github.com/openai/codex/releases/tag/rust-v0.172.0) `rust-v0.172.0` 与 commit `3d86e43b075adeba2193ec5c22ac92f55afd82e6`。当前接口见 [Agent 组件规约](../specs/corsi/S_15_agent-components.md#codex-内核源码-target)。

## 构建与执行

显式准备在仓外保留上游 checkout 和缓存。官方 tag 将 workspace 版本设为 `0.172.0`，原 `Cargo.lock` 的本地 workspace 包版本仍为 `0.0.0`。准备过程生成仓外锁文件，只同步本地 workspace 包版本，保持第三方版本、摘要与来源，后续一律使用 `--locked`。锁文件摘要为 `0c017d96dae581ea09834ddbda7c572dd48e771cf86e9f87f8b3bcb4ab16f686`。

单文件候选读取独立副本，编译在无网络容器中进行。Broker 只读挂载候选二进制，官方 SDK 使用绝对路径启动。基线与候选保留各自产物回执。复查同一候选时复用已发布的二进制。

## 测量

在 Docker Linux ARM64 原生平台运行，VM 提供 10 CPU 和约 11.7 GiB 内存，构建容器限 4 CPU、8 GiB、Cargo 4 jobs。构建配置为 `dev-small`。构建镜像 `sha256:3703cd814be2b33ab3cd527445a8b044599f1898c8b301337a9413d0f6256d49`，验收 Task 镜像 `sha256:ee90baa480bea9618e2f38e42d7e742af1f8183d44c995e1bc1c5ff96f0d8261`。

| 场景 | Cargo 容器耗时 | 准备与发布合计 | 容器期间磁盘峰值增量 | 留存二进制 |
| --- | ---: | ---: | ---: | ---: |
| 空编译缓存的基线 | 642.252 s | — | 15.26 GiB | 373.53 MiB |
| 单文件候选 1 | 191.718 s | 249.099 s | 3.81 GiB | 373.53 MiB |
| 单文件候选 2 | 194.695 s | 253.666 s | 3.81 GiB | 373.53 MiB |

仓外 Cargo 缓存为 3.82 GiB，基线编译缓存为 11.96 GiB。保留基线和两个候选合计 1120.58 MiB，两个候选相对于只保留基线新增 747.05 MiB。候选的临时构建目录已回收。两个候选从开始到发布前的宿主可用空间降幅均为 22.89 GiB，包含工作区复制，这是发布前单点读数。表中的容器期间峰值取自每秒采样。两类读数均包含同一卷上的其他 I/O。增量的准备与发布时间包含复制基线缓存和产物校验。

基线编译从空编译缓存开始。成功这轮复用已准备的 Git 依赖缓存并继续下载 registry crate。先前全历史拉取 ICU 遇到 TLS 断流，已按上游 Git 子模块记录的完整 commit 验证并以本地浅镜像恢复。全空网络依赖缓存的一次性耗时未测得。

## 验收

- 定向回归 78 项通过。源 Target 的本地用例包含公共配方计划与准备、并发复用、产物损坏与缺失、取消与清理不确定。原生小型 Rust fixture 验证真实构建容器的取消和产物缓存。
- 真实 Docker Broker 回归 10 项通过，包含既有 Worker、固定 Target 及无 Rust 测试镜像中的受控产物启动。
- 官方源码的基线及两个标记候选通过公共 AgentTarget 评测，实际 Responses 请求仅在对应候选中包含其标记。两次并发及重新创建 Target 均复用同一候选产物。系统 PATH 的假 Codex 与调用者配置目录的 canary 未触及。缓存复跑暂移已登记二进制，公共 Target 明确报错，模型替身接收的请求数未增加。
- 仓外 wheel 的 SearchQA `evaluate --resume` 使用真实编译的基线，通过本地模型替身得到 1/1。恢复未再次请求模型。该用例与 2 项打包回归均通过。
- 当前环境缺少独立 Responses 凭据。以上模型调用使用本地替身。此次实测架构为 ARM64。

## 复查返修

候选复制期间检查磁盘余量。低于 30 GiB 时取消复制进程，确认清理后回收临时工作区。复制进程或基线构建容器的回收无法确认时，记录失败原因并阻断在原目录重新构建。三项故障注入回归覆盖低空间停止复制、复制清理不确定时保留现场，以及基线清理不确定时拒绝重试。

返修后的工作树通过 30 项回归。ARM64 Rust 容器重新完成小型 fixture 的冷构建、增量构建和取消。公共 AgentTarget 复用已编译的官方基线与两个候选，重新验证请求标记、并发复用、重建 Target 和产物缺失时零模型请求。新构建并在仓外安装的 wheel 分别通过固定内核与源码 Target 的 SearchQA 评测和恢复，两次恢复均未重复请求各自的本地模型替身。旧 Task 镜像拒绝用例本轮未重跑。官方源码构建耗时沿用上面的历史实测。
