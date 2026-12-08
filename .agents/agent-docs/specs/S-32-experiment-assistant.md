---
id: S-32-experiment-assistant
title: RSI Lab 自然语言实验助手契约
type: S
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- rsi-lab
files:
- apps/rsi_lab/agent_service.py
- apps/rsi_lab/agent_client.py
- plugins/rsi-lab/extension.py
- plugins/rsi-lab/tools/rsi_lab_native.py
- plugins/rsi-lab/tools/rsi_lab_native.cjs
- apps/rsi_lab/tools/rsi_lab_experiment_assistant.py
- apps/rsi_lab/frontend/experiment-assistant.js
updated: '2026-11-24'
---


# RSI Lab 自然语言实验助手契约

新建实验页提供可拖动的 WorkSwarm 蜜蜂入口，初始位于页内右下角。后续在同一浏览器保存位置。单击打开任务需求与方案确认窗口。

实验助手通过已有 WorkSwarm 会话桥启动规划任务，为其提供注册模板清单、corsi-experiment 及其技能依赖。Agent 在任务目录返回结构化方案或澄清问题。通过校验的方案展示任务模板、优化对象、方法、轮数、划分、预算和 YAML 等已有信息。

规划阶段生成预览，确认动作使用同一份方案，并检查模板和运行配置变化。运行沿用既有 Experiment 或 Recipe 入口及实验详情。重复确认返回同一运行标识。方案保存在平台自己的 RSI Lab 状态目录，重新打开窗口可读回最近一次状态。

方案生成后，用户在原窗口提交修改意见。插件复用原 WorkSwarm 项目、会话和工作区，按版本读取新方案。生成中暂停确认，成功后只能确认最新版本。尚未进行过修改的方案继续兼容仅传任务 ID 的确认请求。

## 原生会话与方案确认

原生项目与 `persist_session` 会话由 ApplicationPluginServices 注入的 Agent 客户端创建，使用当前连接的原生用户身份。SDK 返回的 project_id/session_id 是插件回执，任务可从桌面原生项目/会话列表查阅。创建失败不发送聊天；重复操作和修订复用原生 ID。聊天、审批、取消和续接保留公开 Gateway 通道，插件不复制宿主任务服务、不直接写会话数据库。缺少 SDK 服务时明确失败。

插件在创建项目后保存 `project_id`，用稳定的 `create_token` 请求持久会话，再保存 `session_id`。会话创建失败时保留已有项目回执。同一用户重新准备时沿用原项目，其他用户不得复用该回执。用户确认的方案版本通过既有生成与启动入口交给 [作业控制](S-33-run-control.md)，会话 ID 可定位规划对话，运行名可定位作业和归档。宿主 SDK、回执及卸载边界见 [原生会话设计](../designs/D-20261123-rsi-lab/design.md)。


## 独立 Agent 服务


独立版通过 `apps/rsi_lab/agent_client.py` 注入同一规划与数据集流程，调用本地持久化服务，不回退到宿主 Gateway。服务只监听回环地址，内部请求使用状态目录的 bearer token；浏览器只访问 Lab Web 服务。模型认证由 Codex CLI 配置管理。

`agent-service/tasks.sqlite3` 保存请求、状态及 CLI 会话，任务目录的 `agent-session.json` 保存对应回执；不覆盖 `native-session.json`。两个 provider 的旧会话只能回原入口续接，独立入口可新建任务。相同任务目录、动作与内容复用任务，修订使用原 CLI 会话。收到退出码前保持执行中；取消确认退出后，执行方返回 130，取消请求适配层返回 0 表示取消已确认。

Web 重启后实验助手 GET 可重连原任务并消费同一版本产物。Agent 服务重启时未完成请求标记 interrupted，后续读取返回明确错误，不自动再次执行；同目录的新修订也被拒绝，核对原进程后新建任务。旧 WorkSwarm 原生会话不迁移。数据集接入的 Web 线程不提供整条流水线冷恢复，需核对暂存结果后新建接入任务。

最近一次修订：2026-12-07。
