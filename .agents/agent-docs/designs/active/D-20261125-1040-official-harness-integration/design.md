---
id: D-20261125-1040-official-harness-integration
title: CO-RSI 官方 Harness 接入与内核源码演进设计
slug: official-harness-integration
stage: active
status: in-development
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-25'
updated: '2026-11-25'
domain: harness
modules: [src/corsi/agents, src/corsi/adapters/workers, src/corsi/run, src/corsi/substrate/sandbox]
related: [D-20261119-1107-codex-python-harness]
type: D
files: [src/corsi/agents/registry.py, src/corsi/run/harness.py, src/corsi/adapters/targets/harness/agent.py, src/corsi/agents/node_source.py]
---

# CO-RSI 官方 Harness 接入与内核源码演进设计

CO-RSI 以官方运行时作为评测基线，使任务分数能够追溯到具体发行版或由官方源码构建的候选。普通用户可以直接运行或扩展 Harness，只有研究内核修改的实验才承担获取源码与构建的成本。Codex 的正式接入取代此前的 Python 移植路径；历史运行继续由创建它的框架版本和镜像解释。

## 接入场景

| 场景 | 一次任务的执行过程 | 验收问题 |
|---|---|---|
| Worker | Optimize 交付任务；Worker 调用官方 SDK 或 CLI，在私有工作区执行，框架按 Scope 核对写回。 | 能否取回指定 Worker 的结果、修改和失败状态？ |
| 固定内核 Target | 公共 AgentTarget 展开候选快照；固定运行时加载快照内的指令、技能、配置或插件；Benchmark 评分。 | 在相同运行时上能否观察到不同候选资源的效果？ |
| 内核源码 Target | 显式准备官方源码，在基线上应用 Scope 内的修改，构建或加载候选内核，再由同一评测入口执行。 | 能否将分数对应到实际启动的候选及其官方基线？ |

例如，DSH 的 Cordis 插件可以改变事件处理行为，即使插件需编译，也属于固定内核 Target。若修改 DSH 自身的事件分派实现，则需运行相应的内核源码候选。接入角色与调用方式分别选择；采用服务 API 时，源码实验还需能定位服务端实际部署的候选。

## 版本、隔离与恢复

接入或升级时优先验收官方最新稳定发行版。没有稳定标签时，可选择能使 SDK、运行时和源码相互对应的官方预发行版，明确标注 RC。Recipe 冻结验收过的身份；源码基线还记录完整提交。升级建立新基线，以保持历史结果可解释。

仓库与 wheel 携带适配代码、版本声明和必要外围资源。源码实验在仓外准备只读基线与构建缓存，每个候选在独立工作区修改。构建结果按来源、快照和构建环境定位，多道题可以复用同一候选。Broker 核验并只读挂载产物，运行时使用指定路径和私有状态目录，避免调用用户设备上的同名程序。

可信网关控制模型路由、物理调用和输出上限并计量。身份冲突或已登记产物缺失时终止相应调用。恢复沿用原配方、快照和产物身份。各协议的终态、失败及恢复条件见[组件规约](../../../specs/corsi/S_15_agent-components.md)。

## 案例与回归

SearchQA 用同一份 `searchqa.yaml` 固定题集、Target 和评分条件。`evaluate --config` 评测初始快照，`evaluate --snapshot` 评测指定的历史快照，`run --config` 按配方执行演进。

Hello World 为四个官方固定运行时各提供一份配方，共用一道仅需输出 `Hello World` 的 Test 题，验证请求、执行与评分链路。默认回归检查配方装配和评分；需要构建镜像或启动真实运行时的自检单独按环境执行。

## 首批接入顺序与验证

| 阶段 | 本阶段要解决的问题 | 验收条件 |
|---|---|---|
| Codex 官方发行版 | 既有 Python 移植快照和官方运行时具有不同实现身份。保留原有修改器 CLI 入口，接入官方 Worker 和固定内核 Target。 | 无 Rust 环境完成任务和外围资源加载；发行不符时无模型派发或写回。 |
| Codex 源码 | Rust 编译有独立环境和磁盘成本。使用官方 SDK 的显式二进制路径和私有 CODEX_HOME。 | 对照基线与内核标记候选；验证并发、取消、恢复及设备隔离。记录冷构建、单文件增量、峰值空间及候选留存成本。 |
| DSH | 使用同版官方 RC 的 SDK、运行时和源标签。分别加载 Cordis 插件及构建事件分派候选。 | 同一任务能区分外围插件标记与内核修改；校验 Messages 用量和停止条件。 |
| Pi Coding Agent | 复用 CLI JSON 协议，分别执行本地扩展和内核事件循环候选；与 DSH 共用经验证的 Node 构建逻辑。 | 验证扩展实际激活、内核候选身份和系统 pi 隔离，覆盖共享产物的恢复。 |
| Claude Code | 通过官方 Agent SDK 与配套 CLI 提供 Worker 和固定内核 Target。 | 在模型历史观察到插件 Skill；源码请求在准备阶段拒绝，无下载、构建或模型调用。 |

各阶段通过公共入口验证仓外安装与恢复，分别记录模型替身、原生运行时和真实模型的证据。实际版本、实测数据与阶段复审记入对应阶段的 F。共享 Node 构建产物的发布与恢复故障记入 B。原方案经用户在对话中确认；原审批日期未提供，阶段复审不计为总体设计审批。

## 附录：Codex 首次整改的代码归属

```text
src/corsi/agents/
├── registry.py                 角色、资源与执行入口
└── codex/
    ├── upstream.json           官方发行身份
    ├── runner.py、runtime/      启动指定运行时与隔离状态
    ├── resources.yaml          固定内核可加载的外围资源
    └── source/                 显式准备、构建、核验和执行内核候选
src/corsi/adapters/workers/     通用 Worker 与既有 agentic CLI
src/corsi/substrate/sandbox/    Broker 和可信模型网关
examples/searchqa_harness/      基线、演进与仓外使用入口
```
