---
id: B_20261118_1548_rsi-lab-jiuwenswarm-method-catalog
title: 恢复 JiuwenSwarm 可用的提示词方法
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/frontend/dist/app.js
- tests/integration/rsi_lab/test_rsi_lab_harness.py
designs: [D-20261118-1509-rsi-lab-harness-base]
specs: [S_02_harness-base]
updated: 2026-11-18
---

# 恢复 JiuwenSwarm 可用的提示词方法

## 现象与根因

选择 JiuwenSwarm 后，任务模板仍为 SearchQA 小样本任务，方法下拉框只剩手动配置。插件把使用原生演进策略的 checkout 限制套到了所有平台，导致当前部署的 Recipe 方法入口也被挡住。

## 修复与验证

目录与配置生成根据平台的装配入口判断兼容性。使用 Recipe 方法模板的入口可以对 JiuwenSwarm 的系统提示词启用 GEPA、OPRO 和 ACE；要求 MiniAgent 演进资源的入口保留手动算子选项。当前小样本任务只有提示词可编辑，AHE 继续按可编辑资源规则筛选。测试覆盖两种 checkout 的目录与配置生成。真实 JiuwenSwarm 镜像在断网模式分别使用插件预览生成的配置完成三种方法的 SearchQA 准备，模型调用为零。
