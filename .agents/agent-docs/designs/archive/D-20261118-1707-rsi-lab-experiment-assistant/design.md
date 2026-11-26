---
id: D-20261118-1707-rsi-lab-experiment-assistant
title: RSI Lab 自然语言实验助手
slug: rsi-lab-experiment-assistant
status: superseded
stage: archive
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers: []
created: 2026-11-18
updated: '2026-11-23'
approved-date: 2026-11-18
domain: tooling
modules:
- plugins/rsi-lab
scope: 实验助手、自然语言方案、确认启动和运行详情入口
related:
- D-20261118-1509-rsi-lab-harness-base
- D-20261118-1003-rsi-lab-paper-artifact
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab 自然语言实验助手

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 approved。归档保留原方案和当时的评审依据。

- 结构化规划、确认及幂等启动。[编辑 YAML、生成工作区并启动](../../proposals/D-20261123-1634-rsi-lab-module/design.md#编辑-yaml生成工作区并启动)

## 已确认的交互

在新建实验页右下角提供 WorkSwarm 蜜蜂入口，允许在页内拖动，单击弹出实验窗口。用户描述数据集、优化对象、方法和轮数。WorkSwarm Agent 先整理方案，用户核对后点确认运行。确认后打开现有实验详情，沿用进度、停止和结果读取能力。

## 任务与运行

复用接入数据集使用的 WorkSwarm 会话桥。规划任务使用隔离目录，提供仓库的 corsi-experiment、依赖的 corsi-adapter 和注册模板清单。任务返回结构化方案或说明缺失信息。插件使用既有实验 API 校验模板、组装 YAML 和启动 Docker，规划阶段形成可预览、可确认的配置。确认绑定同一方案，重复点击返回同一个运行。

直接执行自然语言需求需要在提交时确认，用户选择了先核对方案。展示的配置从既有模板和技能得出，模型、凭据和运行入口沿用插件配置。

## 验收

检查蜜蜂的初始位置、拖动和单击。用离线 Agent 替身验证 Harness 和 Artifact 方案分别进入正常预览，错误或缺参返回窗口，确认才启动且重复确认复用同一运行。检查运行详情沿用原导航。
