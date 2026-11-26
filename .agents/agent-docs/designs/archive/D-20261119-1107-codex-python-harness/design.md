---
id: D-20261119-1107-codex-python-harness
title: Codex Python Harness 扩展接入
slug: codex-python-harness
status: superseded
approved-date: 2026-11-19
stage: archive
author: gxh_1995
author_email: aldPqlD8pFlEMl6X.gxh_1995@noreply.gitcode.com
reviewers: []
created: 2026-11-19
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/agents/codex
- src/corsi/adapters/targets
type: D
files: []
related:
- D-20261106-1015-corsi-agent-integration
archived-date: '2026-11-23'
superseded-by: D-20261106-1015-corsi-agent-integration
---

# Codex Python Harness 扩展接入

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- Responses、版本化资源及 Target 接入。[后端专有能力](../../active/D-20261106-1015-corsi-agent-integration/design.md#后端专有能力)

用户在本会话确认复用 FlashRSI Codex Python 核心，并授权按扩展点方案实施、冒烟、提交新分支，不推送远程。此文固化已确认方案，不代表独立第三方评审。

新增 Target、版本资源、实验配置；补齐可信容器入口、Responses 网关及资源规则扩展。保留 MiniAgent/JiuwenSwarm 旧默认，Worker 沿用现有实现。核心固定 FlashRSI 78f8252，不依赖 FlashRSI 框架，不冒称官方 Rust CLI。

候选代码从所选快照加载。模型、认证、计量、评分及物理执行预算保持框架控制。注册描述提供特有入口/参数/资源规则，候选不得指定宿主加载入口。Responses 流缺少完成事件或用量时不得记为成功；失败请求照实记账。每题独立 HOME/状态，无跨题记忆。

验收：原有配置行为回归；真实工具读取；候选快照改变执行行为；SearchQA 2/1/1 基线和单轮 component 演进。晋升不是冒烟通过条件。CLI、Codex Worker、高级 MCP/子代理全量验证不在本期。
