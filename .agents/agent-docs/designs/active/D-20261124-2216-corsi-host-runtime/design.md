---
id: D-20261124-2216-corsi-host-runtime
title: CO-RSI 宿主机命令与 Docker 运行时
type: D
slug: corsi-host-runtime
status: in-development
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-24'
updated: '2026-11-24'
approved-date: '2026-11-24'
domain: tooling
modules:
- src/corsi/run
- src/corsi/substrate/sandbox
scope: 源码与 wheel 命令启动隔离 Task，保留外部 Broker 和 Compose
files:
- src/corsi/run/broker_environment.py
- src/corsi/substrate/sandbox/local_broker.py
related:
- D-20261105-1541-recipe-assembly
- D-20261114-1532-corsi-sandbox
---

# CO-RSI 宿主机命令与 Docker 运行时

用户在会话中确认五阶段实施方案。默认 CLI 在宿主执行数据准备、调度、评分和归档。Task 与模型网关继续由 Broker 按原沙箱协议创建。CLI 使用本机 Docker Engine 启动共享 Broker，已有 Compose 和外部 Broker 接入方式继续可用。

1. 使用官方 SearchQA 基线和原沙箱设置验证宿主、Task、模型网关的边界。
2. 从锁定源码安装。执行按源码和平台选择或构建镜像，并启动、认证及复用本地 Broker。共享服务使用本机互斥机制，取消按资源归属清理。
3. 提供默认可读预览、显式 JSON、本地后端检查和就绪诊断。帮助、预览和报告直接读取本地信息。
4. 验证并发、源码变化、归档兼容、恢复和其他 Harness。研究对照继续从仓库进入。
5. 从仓外安装 wheel，运行官方和用户 YAML。按版本与平台准备运行镜像，归档实际身份。发布前通过本地交付材料验收。

SearchQA MiniAgent 沿用实验 `max_turns` 表达每题逻辑步数。模型请求和该响应交付的工具调用属于同一步，最终回答占一步。同一逻辑请求因超时重试时沿用原步，物理尝试独立审计和限制。自动 Broker 服务限额默认 11，由宿主显式配置，各 Task 各自计数。旧外部 Broker 缺少派发前限额时提示升级，退出且零评分。验收覆盖等于限额、超限且无评分、两题各自执行两步与三次物理尝试、恢复及共享策略兼容。

真实 Docker 配模型替身和真实模型分别验收。独立检视按实测范围记录完成项及阻塞项。当前用户入口见 [S_12](../../../specs/corsi/S_12_unified-cli.md)。
