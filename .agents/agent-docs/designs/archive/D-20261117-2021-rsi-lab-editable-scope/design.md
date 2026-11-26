---
id: D-20261117-2021-rsi-lab-editable-scope
title: RSI Lab 优化对象与可编辑范围
slug: rsi-lab-editable-scope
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
- src/corsi/run
scope: 场景与优化对象筛选、方法兼容性与可编辑路径
related:
- D-20261117-1936-rsi-lab-yaml-editor
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab 优化对象与可编辑范围

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 approved。归档保留原方案和当时的评审依据。

- 优化对象、方法兼容和编辑范围。[选择模板与确定 Scope](../../proposals/D-20261123-1634-rsi-lab-module/design.md#选择模板与确定-scope)

用户确认按场景、Artifact/Harness、任务模板、方法模板和编辑范围的顺序选择。方法只显示兼容选项。支持调整的 AHE 允许在模板声明的精确路径内收窄，指令方法展示固定指令。生成配置与高级编辑器共用路径选择。无可用入口的优化对象展示空状态。
