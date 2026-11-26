---
id: B_20261125_1406_node_source_publication_recovery
title: 修复 Pi 首次安装和 Node 源码产物恢复
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents, src/corsi/substrate/sandbox]
files: [src/corsi/agents/node_source.py, docs/install.md, examples/searchqa_harness/README.md, tests/agents/test_node_source_publication.py, tests/support/node_source.py]
designs: [D-20261125-1040-official-harness-integration]
---

# 修复 Pi 首次安装和 Node 源码产物恢复

首次按 Pi 文档构建时，Broker 服务没有自己的 Compose build 定义。它使用 `corsi` 服务构建的 `corsi-corsi:latest` 镜像。两处命令现显式构建 `corsi corsi-pi`。

共享 Node 构建端原用同目录的归档、回执判断候选是否发布。两者同时缺失时，旧逻辑会进入候选构建。现在发布前在私有构建环境独立写入候选键及 SHA-256，再公开 Broker 使用的文件。两者同时缺失时终止，换成另一组自洽的归档与回执也会拒绝。完整的旧产物在首次复用时补录。旧环境如果只留下对应的构建日志或指标，视为已有发布并要求恢复原文件。

## 实测

- 单元 2 项通过，覆盖首次发布、旧版证据兼容和两个文件同时缺失。
- Linux arm64 的 Pi、DSH 共 12 项实际 Docker 用例通过，模型使用本地替身。通过公共 AgentTarget 在隔离副本中移除两个文件，再放入摘要自洽的替换文件。两种情况均为零构建、零模型请求。补回原归档和回执后，各收到一次模型请求，运行轨迹继续记录原摘要。
- 修订后的仓外 wheel 共 4 项 SearchQA 评测与恢复用例通过，覆盖 Pi 和 DSH 各自的固定和源码 Target。定向回归 54 项通过。
- Compose 从 `corsi-corsi:latest` 和 `corsi-pi:1.6.0` 均不存在的状态，按文档构建两张 `linux/amd64` 镜像。独立 Compose 项目启动 Broker 并达到 `healthy`。同次构建的 Pi 镜像通过绝对路径报告 `1.6.0`。

证据目录为仓外 `/private/tmp/corsi-pi-repair.1CtB9e`。首次镜像检查、Compose 构建与启动、Pi 与 DSH 复跑均留存日志。真实模型调用仍缺独立凭据。本次 amd64 证据覆盖首次安装、Broker 启动和 Pi 版本探测。未运行静态检查。
