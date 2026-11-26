---
id: D-20261118-1509-rsi-lab-harness-base
title: RSI Lab Harness 底座选择
slug: rsi-lab-harness-base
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
- src/corsi/run
scope: Harness 任务模板选择、原生运行环境和候选生成后端说明
related:
- D-20261117-2021-rsi-lab-editable-scope
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab Harness 底座选择

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 approved。归档保留原方案和当时的评审依据。

- 以模板选择 Target 底座、独立选择修改后端。[选择模板与确定 Scope](../../proposals/D-20261123-1634-rsi-lab-module/design.md#选择模板与确定-scope)

## 目标

新建 Harness 实验时按底座筛选当前场景的兼容模板。沿用原生 Experiment 契约，以所选模板的 agent.backend 装配对应的初始资源、答题 Target 和原生 Worker。左侧 Agent 后端明确标记为 agentic_mutator 的配置。用户于 2026-11-18 确认上述边界。

## 设计

- 从模板实际展开的 backend 构建选择器。切换底座即时切换任务模板和模板相关表单。Artifact 隐藏该控件。
- 在 SearchQA 提供 JiuwenSwarm 模板，使用原生资源和镜像内的受管环境。沿用场景的题目准备与评分入口。
- 候选修改后端继续通过独立的 agentic_mutator 配置，模板绑定可通过该算子照常覆盖。
- 复用继承、预览、保存和 Runner 的既有路径。以下拉框选中的模板为准，避免在原有 MiniAgent 专用配置上直接覆写 backend。

## 验收

在 SearchQA 切换两种底座，核对模板、预览和保存后的有效 backend 一致。选择 Codex 生成候选时核对仅修改该算子绑定。核对 Artifact 不显示底座控件，并确认 JiuwenSwarm 镜像与受管环境的启动前检查。
