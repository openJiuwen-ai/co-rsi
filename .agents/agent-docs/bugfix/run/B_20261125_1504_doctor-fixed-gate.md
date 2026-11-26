---
id: B_20261125_1504_doctor-fixed-gate
title: Doctor 组件检查错误拒绝 AHE 固定 Gate
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: 2026-11-25
updated: 2026-11-25
modules: [src/corsi/run, src/corsi]
files: [src/corsi/doctor.py, tests/integration/cli/test_doctor.py]
designs: []
design_note: 修复现有预检二次规范化缺陷，不改变用户配置或运行策略。
---

# Doctor 组件检查错误拒绝 AHE 固定 Gate

真实 AHE 重跑的 doctor --experiment --components 在尚未调用模型时失败，错误为 orchestrator.operators.gate: Implementation is fixed by this orchestrator。作者配置和生成的 Recipe 并未覆盖 Gate。

根因：doctor 的静态检查先规范化并注入方法固定绑定，随后组件检查把 resolved.config 当成原始用户配置再次规范化。AHE 固定 Gate 因而被误判为用户覆盖。

修复：第二次 normalize_recipe 使用 frozen=True，按已规范化配置检查。第一遍仍按原始用户配置检查权限，未开放用户覆盖固定 Gate。

验证：Linux 容器内原有 doctor 两组测试 16 passed；新增真实 AHE Recipe 的组件检查回归 1 passed。测试首次因命令编辑器未声明 stdin/参数而失败，修正夹具 stdin=True 后通过。Windows 主机测试受不支持的平台及 fcntl 限制，结果不作为产品回归判断；Linux 结果是本次有效证据。真实模型重跑前的 AHE Experiment 预检通过。

未自动提交。真实模型实验及用量在 local_runs/20261125-ahe-evidence-rerun/ 独立记录。
