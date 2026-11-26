---
id: D-20261109-1633-corsi-harness-simplification
title: C 分工 Harness 与 Benchmark 接入收敛
type: D
slug: corsi-harness-simplification
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-09'
updated: '2026-11-23'
approved-date: '2026-11-09'
archived-date: '2026-11-16'
superseded-by: D-20261106-1015-corsi-agent-integration
domain: tooling
modules:
- src/corsi/agents
- src/corsi/adapters/targets
- src/corsi/adapters/benchmarks
related:
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1053-corsi-readable-experiments
- D-20261109-1449-corsi-evaluation-recovery
- D-20261106-1015-corsi-agent-integration
scope: C 接入层删减与注册集中、直接准备正式实验、README 单入口；不改变公共内核
files: []
---

# C 分工 Harness 与 Benchmark 接入收敛

> 2026-11-23 维护位置调整。整理前阶段为 archive，状态为 superseded。归档保留原方案和当时的评审依据。

- 保留接入收敛的历史归并。[发现、准备与资源声明](../../active/D-20261106-1015-corsi-agent-integration/design.md#发现准备与资源声明)

用户确认“同意，设计并实施”，并明确总体规划（如 CO-RSI_工程实现与仓库设计.md）不属于删除范围。此方案局部替代此前 C 接入组织和多文档用法，不改变公共 Runner、快照、权限、计量、固定来源及评分语义。实际实施只续写 C 记录，无额外用户指南或重复 F 台账。

## 依据和目标

本地 FlashRSI 将 agents 与 benchmarks 分目录、分别选择；RSIHub 的 recipe 分 target、evaluator 和 operators 并由受信设施执行。借鉴职责分离和声明组合，不导入两套外部运行内核。当前 C 的选择分散，正式准备先生成 smoke 再删除/替换，旧脚本和专用 QA 注册重复，README 仍需跳转多份指南。

## 收敛方案

1. agents/registry.py 显式登记 harness 的资源准备、正式 Target、任务执行器、Worker、环境检查/准备及支持的任务类型；benchmarks/registry.py 登记固定数据模块、数据入口参数、独立评分、来源/协议、默认 YAML 和任务类型。使用可信导入路径，不加插件发现系统、抽象容器或第二套框架。
2. YAML 校验、工厂、场景准备和 CLI 的已接入名称从注册表取得。新增组件无需修改这些分发代码；不兼容任务类型在下载/模型调用前拒绝。当前仍只声明经过验证的组合，不把注册等同验收。
3. 正式准备直接写目标数据、准备 harness 资源并组装一次 Recipe。合成 smoke 仅保留为测试场景，不作为正式准备的中间层。删除 prepare_aime 重复 profile、脚本兼容入口和模块 main，以及两份早期 standalone pilot 循环和其专用评分/校验助手；通用计量、取消、审计与资源边界测试保留或迁到现行接口。保留公共 agent 命令作薄调用及 A/B 核心 init/run/eval/report。
4. 删除 C 的重复用户指南 docs/experiment-output.md、experiments/README.md、三个 agent_harness_* 的 README，将其仍有效的内容统一到项目 README；总体规划、docs/framework.md、公共 CLI 参考、许可证、来源清单及固定上游材料保留。删除未发布的 QA 专用 registry/旧类名转发，测试改为直接引用独立 benchmark。
5. README 一处覆盖概念、能力矩阵、环境、配置、六基准使用、评分/划分、恢复/结果、扩展位置和验证范围。详细历史与测试事实继续在 C 记录；受管 spec/设计属于仓库强制基础设施，不新增分散的日常说明。

## 验证与边界

验证原六基准 prepare/评分/身份/私有数据、原生 Agent 回归、公开 evaluate/run/恢复、安装 wheel。新增一份测试用 harness/benchmark 注册，证明无需改分发即可配置/准备/执行；拒绝不兼容组合。检查正式准备不读取 smoke 任务/配置，不携带测试资源。Linux/Docker + uv 原锁，先离线后小规模真实冒烟；不运行格式化/静态检查，不打印或修改根 .env，不提交/推送，不删除旧实验事实或总体规划。
