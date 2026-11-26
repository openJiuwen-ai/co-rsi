---
id: D-20261125-1522-official-harness-execution
title: CO-RSI 官方 Harness 统一执行方案
type: D
slug: official-harness-execution
stage: active
status: in-development
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-25'
updated: '2026-11-26'
approved-date: '2026-11-25'
domain: harness
modules:
- src/corsi/run
- src/corsi/adapters/workers
- src/corsi/substrate/sandbox
related:
- D-20261124-2216-corsi-host-runtime
scope: 官方 Harness 的角色选择、容器执行、候选交付和宿主 CLI 验收。
files: []
---

# CO-RSI 官方 Harness 统一执行方案

宿主 CLI 负责数据、调度、评分和归档。官方 Harness 在承担已注册角色时默认使用执行容器。MiniAgent 和 JiuwenSwarm 可担任 Target 或 Worker，Codex 在此基线上担任 Target。AHE 的编辑器使用 MiniAgent。基线只准备 Target。显式本机运行沿用本机环境，已有镜像配套声明按其来源和实际执行角色解释。

预览、诊断、运行和恢复复用按角色装配的配置。源码按需准备镜像，wheel 使用与发行版本和平台匹配的镜像。共享 Broker 按执行身份维护资源，模型网关分别应用各角色的模型、超时和用量预算。需要容器 Worker 的配方在派发前检查相应能力。

Worker 接收本次任务、父候选及 Scope 可见文件，在隔离工作区运行原生 Harness。宿主核对执行身份、父候选、文件完整性和可编辑范围，再发布候选快照。中断、迟到结果或不完整写回不得发布候选。连续会话保留各自的工作区和状态。恢复先复用已提交调用，再确认未提交执行的状态。取消仅清理当前执行拥有的资源。

论文和 CANNBench 沿用现有文件及目录契约。Benchmark 沿用既有判分协议。

## 阶段与验收

1. 复现五种演进读取宿主环境元数据的故障，按实际角色解析环境。验证基线、同后端 Component 和跨后端 AHE。
2. 用真实 Docker 和本地模型替身验证两个已支持的容器 Worker，各完成一次可评测编辑，覆盖无修改、越界和中途退出。
3. 接入正式运行与恢复，验证连续会话、并发取消、迟到结果、旧 Broker 和归档兼容。
4. 分别使用源码和仓外 wheel 验收一题基线、至少一轮 Component 和 AHE、GEPA/ACE/OPRO 的实际 Worker 及 Codex Target 组合。区分可用平台和模型证据。
5. 更新用户指南和受管规约，以归档回执及测试证据交固定主审复核。

## 2026-11-25 确认

原设计会话 `01a20d7d-48cb-7e41-a823-f8623304e88b` 确认五阶段方案。用户确认旧 JiuwenSwarm SearchQA AHE 配方每步使用完整 Train，且由编排器绑定 AHE Attribution Gate。兼容层识别旧空参数 EpochBatchSampler 声明，保留原采样、步骤、debugger 和 MiniAgent 编辑预算，继续校验自定义冲突。

## 2026-11-25 确认的收敛方案

Worker 由后端、启用的操作和预算装配。本机调用使用 `NativeAgentClient`，容器调用使用 `ContainerWorkerClient`，两者按同一配置计算操作预算。内置 AHE 算子要求 MiniAgent 和编辑能力，继续维护编辑任务及候选验收。编辑默认 30 轮、1200 秒，诊断和 Target 每题预算各自生效。Broker 按有效操作预算检查物理请求额度。

## 2026-11-26 确认的编辑配置

AHE Experiment 省略方法 Recipe 时绑定 `AHEMiniAgentMutator`。命令编辑由 `AHEAgenticMutator` 显式声明 `optimize.config.agent` 和 `timeout`。WorkSwarm 模板沿用命令编辑。恢复继续使用冻结的算子与预算。容器连续会话由 `session.model` 指定 Broker 注册模型，旧配置中的同值路由得到相同绑定，冲突配置在启动前拒绝。

`ContinuousSessionMutator` 和 `continuous_session.yaml` 支持本机和容器。连续会话适配器维护容器在途归属、检查点、清理与回退。容器入口执行原生会话的当前轮。恢复时，有可复用外层结果就沿用该结果和对应检查点。旧执行清理确认且外层结果缺失时，回退到上轮检查点，再按阶段重试规则从本轮父快照重派。本机连续会话沿用原重试行为。

预览、Doctor 和运行复用同一角色选择，恢复读取冻结配置。基线只装配 Target，JiuwenSwarm AHE 使用 JiuwenSwarm Target 和 MiniAgent Worker。验收覆盖本机与容器操作预算、仓外 wheel 的小样本 Docker AHE，以及连续会话的两轮继承和发布窗口。
