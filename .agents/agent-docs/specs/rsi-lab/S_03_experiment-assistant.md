---
id: S_03_experiment-assistant
title: RSI Lab 自然语言实验助手契约
type: S
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
  - plugins/rsi-lab/extension.py
  - plugins/rsi-lab/tools/rsi_lab_native.py
  - plugins/rsi-lab/tools/rsi_lab_native.cjs
  - plugins/rsi-lab/tools/rsi_lab_experiment_assistant.py
  - plugins/rsi-lab/frontend/dist/experiment-assistant.js
designs: [D-20261118-1707-rsi-lab-experiment-assistant, D-20261123-1840-rsi-lab-native-sessions]
updated: '2026-11-24'
---

# RSI Lab 自然语言实验助手契约

新建实验页提供可拖动的 WorkSwarm 蜜蜂入口，初始位于页内右下角。后续在同一浏览器保存位置。单击打开任务需求与方案确认窗口。

实验助手通过已有 WorkSwarm 会话桥启动规划任务，为其提供注册模板清单、corsi-experiment 及其技能依赖。Agent 在任务目录返回结构化方案或澄清问题。通过校验的方案展示任务模板、优化对象、方法、轮数、划分、预算和 YAML 等已有信息。

规划阶段生成预览，确认动作使用同一份方案，并检查模板和运行配置变化。运行沿用既有 Experiment 或 Recipe 入口及实验详情。重复确认返回同一运行标识。方案保存在平台自己的 RSI Lab 状态目录，重新打开窗口可读回最近一次状态。

方案生成后，用户在原窗口提交修改意见。插件复用原 WorkSwarm 项目、会话和工作区，按版本读取新方案。生成中暂停确认，成功后只能确认最新版本。尚未进行过修改的方案继续兼容仅传任务 ID 的确认请求。

## 原生会话与方案确认

原生项目与 `persist_session` 会话由 ApplicationPluginServices 注入的 Agent 客户端创建，使用当前连接的原生用户身份。SDK 返回的 project_id/session_id 是插件回执，任务可从桌面原生项目/会话列表查阅。创建失败不发送聊天；重复操作和修订复用原生 ID。聊天、审批、取消和续接保留公开 Gateway 通道，插件不复制宿主任务服务、不直接写会话数据库。缺少 SDK 服务时明确失败。

插件在创建项目后保存 `project_id`，用稳定的 `create_token` 请求持久会话，再保存 `session_id`。会话创建失败时保留已有项目回执。同一用户重新准备时沿用原项目，其他用户不得复用该回执。用户确认的方案版本通过既有生成与启动入口交给 [作业控制](S_04_run-control.md)，会话 ID 可定位规划对话，运行名可定位作业和归档。宿主 SDK、回执及卸载边界见 [原生会话设计](../../designs/active/D-20261123-1840-rsi-lab-native-sessions/design.md#目标链路)。
