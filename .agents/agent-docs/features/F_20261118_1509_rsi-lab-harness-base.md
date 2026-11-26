---
id: F_20261118_1509_rsi-lab-harness-base
title: RSI Lab Harness 底座选择已接入
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/index.html
- plugins/rsi-lab/tools/rsi_lab_core.py
- tests/integration/rsi_lab/test_rsi_lab_harness.py
designs: [D-20261118-1509-rsi-lab-harness-base]
specs: [S_02_harness-base]
updated: 2026-11-18
---

# RSI Lab Harness 底座选择已接入

右侧选择器按现有模板的有效 backend 筛选，切换时刷新模板及其运行镜像。左侧标注为 agentic_mutator 所用的后端。SearchQA 提供 JiuwenSwarm 小样本模板，沿用仓库现有的受管环境、原生资源和 Target。容器绝对路径在 Windows 上保持原样，宿主机验证 YAML 的结构和 Surface，容器在准备时验证受管环境。现有 Task 和 Worker 后端绑定规则继续适用。

测试覆盖有效配置、算子参数独立性、运行镜像选择及 Artifact 回归，三项通过。已安装的静态资源和插件 API 在隔离浏览器中通过底座切换、YAML 校验及 Artifact 隐藏检查。由本机缓存装配锁定源码后，镜像 agent check 通过。断网容器从真实 SearchQA 缓存完成 experiment prepare，验证生成的 Target 和 Worker 为 jiuwenswarm，可编辑入口为 prompts/system.md，模型调用为零。真实模型演进未执行。

两份插件安装均已更新并保留备份。当前代码和部署产物未提交。
