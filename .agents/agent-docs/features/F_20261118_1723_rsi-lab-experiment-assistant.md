---
id: F_20261118_1723_rsi-lab-experiment-assistant
title: RSI Lab 接入可拖动蜜蜂实验助手
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/tools/rsi_lab_experiment_assistant.py
- plugins/rsi-lab/tools/rsi_lab_native.cjs
- plugins/rsi-lab/frontend/dist/experiment-assistant.js
- tests/plugins/rsi_lab/test_rsi_lab_experiment_assistant.py
designs: [D-20261118-1707-rsi-lab-experiment-assistant]
specs: [S_03_experiment-assistant]
updated: 2026-11-18
---

# RSI Lab 接入可拖动蜜蜂实验助手

复用 WorkSwarm 安装目录内的静态蜜蜂图和既有会话桥。助手根据数据集、优化对象、方法及轮数生成实验方案。用户核对配置后确认运行，页面转到现有实验详情。任务回复使用结构化文件，以便平台核对配置和启动身份。

两套插件源码上的助手回归各 4 项，覆盖两类实验、流程确认、模板变化和不完整需求。隔离浏览器使用本机已安装的页面、真实会话桥和模拟 Gateway，验证了蜜蜂拖动、刷新恢复、自然语言提交、预览和运行详情跳转。测试没有调用真实模型。两处本机安装已同步。

后续界面更新使用名师插件同款透明蜜蜂素材，浮动按钮为 96 像素。

方案支持在原窗口修改。修改意见发往已有 WorkSwarm 会话，使用独立的结构化结果文件，并校验确认版本。两份源码的相关用例各通过 7 项。隔离浏览器验证了在原窗口修改和确认最新版本。真实 WorkSwarm 对 SearchQA（JiuwenSwarm Harness、GEPA）首次生成用时 122.77 秒，同一会话把一轮改为两轮并设置 50,000 Token 预算用时 49.72 秒。验证止于方案确认前。
