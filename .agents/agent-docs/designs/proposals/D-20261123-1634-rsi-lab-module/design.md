---
id: D-20261123-1634-rsi-lab-module
title: RSI Lab 模块设计
type: D
slug: rsi-lab-module
status: draft
stage: proposals
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-23'
updated: '2026-11-24'
domain: tooling
modules:
- plugins/rsi-lab
- src/corsi/run
- src/corsi/reports
related:
- D-20261105-1541-recipe-assembly
- D-20261109-1053-corsi-readable-experiments
- D-20261112-2041-paper-artifact-refinement
- D-20261117-1936-rsi-lab-yaml-editor
- D-20261117-2021-rsi-lab-editable-scope
- D-20261118-1003-rsi-lab-paper-artifact
- D-20261118-1509-rsi-lab-harness-base
- D-20261118-1707-rsi-lab-experiment-assistant
- D-20261119-1954-rsi-lab-cannbench-product
- D-20261123-1644-rsi-lab-external-run-control
- D-20261123-1840-rsi-lab-native-sessions
files:
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/frontend/dist/app.js
- src/corsi/run/experiment_scope.py
supersedes:
- D-20261118-1509-rsi-lab-harness-base
- D-20261117-1936-rsi-lab-yaml-editor
- D-20261118-1003-rsi-lab-paper-artifact
- D-20261118-1707-rsi-lab-experiment-assistant
- D-20261119-1954-rsi-lab-cannbench-product
- D-20261117-2021-rsi-lab-editable-scope
---

# RSI Lab 模块设计

RSI Lab 将用户确认的实验配置交给 Runner，持续读取归档并展示状态、成绩和选中版本。前端负责选择和预览，插件保存配置和组织作业，框架解析配方、裁定 Scope 并执行。 [插件入口](../../../../../plugins/rsi-lab/README.md)

[产物模板](../../../specs/rsi-lab/S_01_artifact-recipes.md) · [方法与 Scope](../../../specs/rsi-lab/S_02_harness-base.md) · [作业运行与控制](../../../specs/rsi-lab/S_04_run-control.md)

## 选择模板与确定 Scope

首页先读取平台连接设置并开放概览与实验记录。完整模板及环境检查在后台加载，新建和数据集导入等目录就绪后开放。这样已有作业的查询无需等待模板装配。 [首页加载契约](../../../specs/rsi-lab/S_01_artifact-recipes.md#首页连接与目录就绪)

用户选择场景、Harness 或产物、任务模板和方法。Harness 底座取自实际展开的模板 agent.backend，切换底座会切换可用模板，候选编辑器按独立 Optimize 配置选择。方法兼容与 Scope 从框架查询取得：模板资源声明、方法要求、不可访问规则与用户收窄请求共同决定范围。指令方法展示固定路径；AHE 可在模板开放范围内选择路径。冻结评估可以展示资源而不授予编辑权。插件校验生成前后 Scope 一致，框架在运行时执行。 [Scope 查询](../../../../../src/corsi/run/experiment_scope.py) · [Harness 契约](../../../specs/rsi-lab/S_02_harness-base.md)

## 编辑 YAML、生成工作区并启动

以选研究配方并切换方法为例，表单生成草稿，高级编辑器校验并应用 YAML；选择恢复表单时改用表单输入。预览可在保存前完成，原模板保留，凭据由独立环境设置提供。

1. 用户应用 YAML 并确认生成后，`save_experiment_yaml` 将原文保存到宿主的 `local_runs/.rsi_lab/configs/generated/<实验名>.yaml`。
2. 首次启动时，插件为准备阶段构造 `corsi prepare --config /opt/corsi/local_runs/.rsi_lab/configs/generated/<实验名>.yaml --output /work/experiment`，Runner 解析并冻结配置，再生成 `input/recipe.yaml`。
3. 随后的运行和中断恢复沿用 `/work/experiment`，使用 `--resume` 读取 `reports/experiment.yaml`，核对 `reports/experiment.json` 与已发布的 `input/recipe.yaml`。 [启动参数](../../../../../plugins/rsi-lab/tools/rsi_lab_core.py) · [冻结配置读取](../../../../../src/corsi/run/experiment_run.py) · [Recipe 装配](../../active/D-20261105-1541-recipe-assembly/design.md)

### 原生会话与实验助手

用户从新建页打开助手并描述实验。插件用当前连接的宿主身份经注入的 Agent 客户端创建原生项目和持久会话，保存宿主返回的两份 ID。相同任务的后续反馈复用这些 ID，并通过原生 Gateway 提交聊天。选择宿主持久会话让桌面端可以按原 ID 找到同一规划任务，并沿原交互通道处理审批、取消或续接。

规划任务在工作区返回结构化方案或澄清问题。插件通过与页面相同的预览入口校验方案。用户要求修订时暂停确认，新方案成功生成后只接受最新版本。用户确认该版本后，插件保存对应运行配置并按既有启动入口提交作业。重复确认返回同一个运行。会话 ID 定位对话，运行名定位作业和结果。宿主会话适配在补充设计维护，助手的方案版本及确认契约由 S_03 维护。 [原生会话补充设计](../../active/D-20261123-1840-rsi-lab-native-sessions/design.md) · [实验助手契约](../../../specs/rsi-lab/S_03_experiment-assistant.md)

## 产物模板与专用 Runner

通用产物入口从受信任运行时的声明发现模板，将模板路径、支持的算子、编辑文件和参数交给表单。插件限定覆盖范围，确认后生成实际 Recipe，通过运行容器初始化并执行。论文模板配置编译、证据和评估端口，通用 Runner 使用该 Recipe 启动。 [产物契约](../../../specs/rsi-lab/S_01_artifact-recipes.md) · [论文模板](../../../../../examples/paper_refinement/rsi-lab-artifact.yaml) · [论文设计](../D-20261112-2041-paper-artifact-refinement/design.md)

CANNBench 源码优化复用产物入口，使用受信任模板绑定专用 Runner、种子和本地资源。预览只检查条件并列缺项，正式启动使用专用容器及卷，验证机执行官方测量；凭据和挂载由本地受信配置决定。插件投影作业进度和评估事实，恢复使用同一运行身份和卷，导出选中快照。 [专用 Runner](../../../../../plugins/rsi-lab/tools/rsi_lab_cannbench_runtime.py) · [平台契约](../../../specs/corsi/S_17_cannbench-product-tuning.md)

## 读取运行进度与结果

插件分别展示实际执行状态、归档结果和最后成功同步时间。分数、尝试、选中版本和导出文件来自框架归档与快照；CANNBench 使用对应的公开投影。进程退出可以改变执行状态，正式结果仍以归档终态为准。验收走完选择研究配方、切换方法、编辑 YAML、确认、启动和查看结果，核对生成配置、冻结配置、正式记录和页面指标。产物入口分别检查论文的通用 Recipe 和 CANNBench 专用启动。 [记录读取](../../../../../plugins/rsi-lab/tools/rsi_lab_records.py) · [工作区与报告](../../active/D-20261109-1053-corsi-readable-experiments/design.md)

### 启动或接管，再控制作业

Lab 启动时保存运行名、配置引用和可控制的执行身份。外部脚本也经同一个在线 Gateway 启动，避免两个进程竞争同一作业记录。已有容器可由用户显式接管。Lab 验证容器内目录的框架身份，并绑定 Docker 返回的完整 ID。同名容器重建后会取得新 ID，旧作业的控制操作仍指向原 ID。

1. 列表和详情分别展示 Docker 或宿主的执行观测、框架业务终态以及最近成功的同步结果。容器可能已确认退出，页面同时展示上次成功同步的分数和时间。
2. 停止通过前置检查后，插件先写入停止意图，再由后台控制原执行。确认退出才写 `stopped`。恢复自建作业时跳过插件 prepare，交给框架按原目录和冻结输入继续。接管作业须核对原框架入口，再按原 ID 恢复。已提交步骤的复用由运行底座裁定。
3. 删除接管作业只处理绑定容器、插件镜像和登记，保留宿主源目录与外部卷。容器退出一时无法核实时，页面保留相应的执行观测。同步失败继续展示最近成功镜像及错误，下一次同步可重试。

验收分别使用 Lab 启动和外部接管，检查执行身份、停止受理和实际退出是否能在页面区分，恢复是否使用原执行入口，并在同步失败时核对页面保留的结果时间。 [作业控制规约](../../../specs/rsi-lab/S_04_run-control.md) · [运行底座](../../active/D-20261105-1420-kernel-runtime/design.md#中断恢复与记录迁移)

### 查看论文候选的 TeX 差异和 PDF

打开产物实验详情，进入「论文产物」，选中根稿或候选快照，再选择文件查看相对父稿的 TeX 差异。在同一候选下打开 PDF 预览，可查看现有构建。无缓存时可请求编译该快照，页面显示构建状态、可用页面和 PDF 下载入口。产物导出仍由归档的选中版本决定。 [预览接口](../../../specs/rsi-lab/S_01_artifact-recipes.md#论文候选预览) · [快照与构建身份](../D-20261112-2041-paper-artifact-refinement/design.md#候选差异与-pdf-来源)

## 历史决定与评审

各项决定的评审记录见下列原设计。

2026-11-23 按归并检视补齐配置交接、停止与恢复、同步失败和助手方案确认规则。 [控制与恢复的历史依据](../../active/D-20261116-1028-evolution-orchestrator/design.md#rsi-lab-消费与控制补充2026-11-17)

- 表单草稿、校验应用、保存及启动。[RSI Lab 高级 YAML 编辑](../../archive/D-20261117-1936-rsi-lab-yaml-editor/design.md)
- 优化对象、方法兼容和编辑范围。[RSI Lab 优化对象与可编辑范围](../../archive/D-20261117-2021-rsi-lab-editable-scope/design.md)
- 声明发现、通用 Recipe 启动与产物导出。[RSI Lab 通用产物优化接入](../../archive/D-20261118-1003-rsi-lab-paper-artifact/design.md)
- 以模板选择 Target 底座、独立选择修改后端。[RSI Lab Harness 底座选择](../../archive/D-20261118-1509-rsi-lab-harness-base/design.md)
- 结构化规划、确认及幂等启动。[RSI Lab 自然语言实验助手](../../archive/D-20261118-1707-rsi-lab-experiment-assistant/design.md)
- 专用作业、官方测量、卷恢复与源码导出。[RSI Lab 接入 CANNBench 算子源码优化](../../archive/D-20261119-1954-rsi-lab-cannbench-product/design.md)

- 在线 Gateway、外部启动与容器接管。[外部运行控制专项](../../archive/D-20261123-1644-rsi-lab-external-run-control/design.md)
- SDK 宿主接入、会话生命周期与回执。[原生会话补充设计](../../active/D-20261123-1840-rsi-lab-native-sessions/design.md)
