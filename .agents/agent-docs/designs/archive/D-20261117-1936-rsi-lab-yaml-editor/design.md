---
id: D-20261117-1936-rsi-lab-yaml-editor
title: RSI Lab 高级 YAML 编辑
slug: rsi-lab-yaml-editor
status: superseded
stage: archive
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers: []
created: 2026-11-17
updated: '2026-11-23'
approved-date: 2026-11-17
domain: tooling
modules:
- plugins/rsi-lab
scope: 新建实验表单、YAML 草稿校验与现有生成启动流程
related:
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab 高级 YAML 编辑

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 approved。归档保留原方案和当时的评审依据。

- 表单草稿、校验应用、保存及启动。[编辑 YAML、生成工作区并启动](../../proposals/D-20261123-1634-rsi-lab-module/design.md#编辑-yaml生成工作区并启动)

用户确认将按钮放在「只生成配置」左侧。打开时用现有表单生成草稿，编辑器可校验和应用。应用后以 YAML 为配置来源，支持恢复表单。生成与运行沿用已有确认和启动流程，原模板保留。凭证继续由独立设置管理。

验证覆盖位置、草稿不落盘、语法和配置校验、保存原文、模板保留以及启动使用同一份配置。
