---
id: D-20261126-1638-miniagent-baseagent
title: MiniAgent 候选内核、Rail 与子 Agent
type: D
slug: miniagent-baseagent
status: in-development
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-26'
updated: '2026-11-26'
approved-date: '2026-11-26'
domain: harness
modules:
- src/corsi/agents/miniagent
- src/corsi/adapters/workers
- src/corsi/run
related:
- D-20261123-1634-miniagent-harness
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
files:
- src/corsi/agents/miniagent/resources/runtime/agent.py
- src/corsi/agents/miniagent/resources/runtime/workspace.py
---

# MiniAgent 候选内核、Rail 与子 Agent

MiniAgent 以 agent-core 的接口接收任务，并由候选快照内的循环执行模型和工具回合。Target 执行所选快照，Worker 用独立种子和受限工具修改暂存区。两条路径继续使用受管进程和已有模型计量。

## 执行与迁移

- 继承锁定版本的 `BaseAgent`。SDK 批量与流式入口共用候选内核，候选代码继续参与演进。模型传输沿用 `Model` 与 Responses 续答项。
- `rails/<name>.py` 实现 `AgentRail`，候选配置选择注册的 Rail。内核在模型和工具调用的前后触发生命周期。模型返回最终文本时结束。
- 子 Agent 按 Markdown 声明装配。父模型看到名称和简介。同步 `delegate` 使用独立历史、声明正文及显式任务。工具受父任务授权和子声明的交集约束。父子共享预算、截止时间和取消。
- 新运行记录新实现身份。历史运行保留冻结记录，旧回调和 Python 子 Agent 按明确诊断迁移。Skill 从目录级 `SKILL.md` 读取。

直接使用 `ReActAgent` 会把循环移出可编辑快照。SDK 的 `SubagentRail` 需要 DeepAgent 配置、提示词装配及子实例工厂。自有候选循环和单层委派可以沿用当前进程边界与可信账本。

## 验收条件

公开 Target 的模型请求能观察到候选代码和 Rail 的改动。父两轮、子一轮对应三个计费请求，额度不足时从可信网关核对实际派发数。受限 Worker 的产物按实际文件校验。正式配置完成一次替身演进并恢复，仓外 wheel 执行同类运行和恢复，发行物的源码、资源、构建输入和第三方声明逐项核对。

## 设计确认

2026-11-26 用户要求在既有 v2 工作树上实施本方案，并启动独立开发审查流程。工作流验收项 R1–R4、P1–P2 界定开发与复查范围。


## 四阶段确认的边界

1. 工具实现和接口声明保存在同一个模块。候选可以选择自己的工具，任务文件工具由宿主按授权挂载。优化器提交文件前由宿主校验实际差异。筛选阶段只解析候选资源。
2. 主 Agent、子 Agent 和网页抽取使用 agent-core Model。任务网关持有供应商配置，统一控制物理请求数并记录账单。本机子进程管理生命周期，操作系统隔离由容器等独立环境提供。
3. SDK 为用户源目录创建任务副本。Target runner 接收框架已展开的候选。候选向宿主报告事件，公共 Target 将脱敏结果、任务身份和网关账单写入归档。
4. 从公共 Target 观察快照内容、Rail、委派、物理预算和归档。对网页模型、Responses 续答、取消、源目录、Scope、Docker 和仓外安装按实际入口补证据。核对 23 项历史归属与发行包内容，来源证据不足以排除衍生时保留专项声明。
