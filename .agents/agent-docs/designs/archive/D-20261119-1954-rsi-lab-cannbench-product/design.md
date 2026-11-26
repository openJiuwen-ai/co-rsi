---
id: D-20261119-1954-rsi-lab-cannbench-product
title: RSI Lab 接入 CANNBench 算子源码优化
slug: rsi-lab-cannbench-product
status: superseded
stage: archive
approved-date: '2026-11-19'
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers:
- 用户
created: '2026-11-19'
updated: '2026-11-23'
domain: tooling
modules:
- plugins/rsi-lab
- src/corsi/adapters/benchmarks/cannbench
tags:
- artifact
- cannbench
- ascend
scope: RSI Lab 产物目录、CANNBench 容器启动及状态读取、选中源码导出
related:
- D-20261118-1003-rsi-lab-paper-artifact
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab 接入 CANNBench 算子源码优化

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 专用作业、官方测量、卷恢复与源码导出。[产物模板与专用 Runner](../../proposals/D-20261123-1634-rsi-lab-module/design.md#产物模板与专用-runner)

## 1. 背景与目标

本地已有 `corsi.scenarios.cannbench_product`，从初始源码工程创建快照，经 CANNBench 官方精度和性能评测选择源码版本。本地 `level1/exp` 有一轮运行终态记录。旧 `cannbench_operator/recipe.yaml` 的目标文件为 `brief.md`，与算子源码任务的目标不同。

RSI Lab 通过场景声明发现产物模板，现有通用执行入口使用 Docker 内的 `corsi init/run`。CANNBench 通过 `cannbench_product run/resume` 准备种子、生成 Recipe 并管理归档，同时依赖专用镜像、数据集、模型配置、Ascend C 资源和远端验证机。目标是让源码优化出现在既有产物入口，并支持预览、确认启动、跟踪和导出。

| 用户操作 | 预期行为 |
| --- | --- |
| 新建实验，选择「产物优化」 | 可选择「CANNBench 算子源码优化」。首个模板使用已有 `level1/exp` 源码基线。 |
| 预览并确认启动 | 可设置优化轮数，选择已登记的算子与初始源码配对。预览显示评分目标、阶段绑定和执行条件。 |
| 查看进展 | 显示初始验证、诊断、源码修改、候选评测和接纳结果，以及执行失败原因。 |
| 查看结果 | 显示基线与候选的官方精度及性能，标明选中版本。可导出该版本的源码 ZIP。 |

首版复用已有双 Agent 流程。预览显示阶段绑定和源码可编辑范围。自定义 CANNBench 专用评测、接纳准则、容器命令及其他执行方法需要独立验证。

## 2. 约束与前提

- 延续 [RSI Lab 产物契约](../../../specs/rsi-lab/S_01_artifact-recipes.md) 中的场景发现、保存、确认启动、详情及导出语义。本设计补充专用执行后端。论文和卷积继续使用现有通用 Recipe 入口。
- CANNBench 已规定 Linux 运行环境。保留命名卷承载快照、评分归档和恢复状态。诊断与实现通过现有独立 Agent 进程运行，正式测量由验证机负责。
- 同一算子的阶段性测量使用公开套件，界面标明评测口径，区分阶段评分与最终选中版本。外部 Agent 用量不完整时展示「未知」。
- 本机需已有初始源码、基准数据、模型配置、Ascend C 资源、评测配置和已核验的 SSH 主机公钥。开发验收先逐项验证依赖，再安排真实 NPU 测试。

## 3. 总体方案与取舍

~~~mermaid
flowchart LR
  U[RSI Lab 产物配置与详情] --> G[Gateway 场景声明与作业]
  P[本机 CANNBench 运行配置] --> G
  G --> C[专用容器运行 cannbench_product]
  C --> N[官方 NPU 验证]
  C --> V[Linux 命名卷归档]
  V --> R[公开状态与选中源码]
  R --> U
~~~

Gateway 根据受信任模板选择专用启动绑定，使用现有 CLI 运行容器。CLI 管理种子、算子、正式评分和快照。Gateway 管理本地预检、作业身份、状态投影及导出入口。

给旧 brief Recipe 增加场景声明只能提供提示文档调优。将源码 CLI 迁到通用 `corsi init/run` 涉及种子装配、专用挂载和 Windows 下的卷归档，评分和恢复链路都需要重新验证。本次复用专用 CLI，后续有第二种同类任务时再评估复用范围。

## 4. 详细设计

### 配置和启动

- 在现有场景发现机制登记执行类型。模板声明固定标识、展示信息、可调参数和所需资源。浏览器提交模板标识、已登记输入标识、运行名和轮数。实际命令、挂载、镜像及评测连接由 Gateway 从本机受信任配置解析。
- 本机配置绑定算子与初始源码版本。首版接入已有 `level1/exp` 配对。源码是只读输入，作业与导出目录分别按运行身份隔离。
- 缺少运行环境时场景仍可见，预览列出缺项并禁用启动。预览只检查本地条件，不调用模型或验证机。确认后再次校验，并保存非密钥配置摘要及输入指纹供恢复使用。
- 相同运行名和等价配置返回既有作业。配置不同时拒绝复用。恢复使用同一卷和已冻结的配置，由原 CLI 核对可恢复状态。
- 复用专用容器权限、只读数据和独立 Agent UID。评测密码由平台进程接收，Agent 环境、浏览器、日志和导出不携带该密码。容器不挂 Docker socket。

### 进度、停止和导出

- 从 CANNBench 归档投影公开阶段事实、官方评分、接受决定与选中版本。运行时向宿主作业目录发布精简状态，重启后可由命名卷重建。评分原始日志和凭据目录留在容器侧。
- 停止请求绑定到当前作业容器，在容器退出后确认终态。远端评分沿用原超时与回收机制。清理暂时无法核实时，页面显示该状态并阻止立即重启。
- 结果使用内核记录的选中快照。未接受候选时仍显示并支持导出选中的基线。导出沿用 `export_product` 的源码目录语义，通过受管容器读取命名卷中的选中快照，经现有产物导出入口提供 ZIP。

## 5. 实施范围与验收

实现涉及场景和本机配置模板、Gateway 启动路由、状态投影、现有产物详情，以及容器侧的状态读取和导出。同步产物契约与 CANNBench 部署说明。

| 验收场景 | 通过条件 |
| --- | --- |
| 场景发现及预检 | 实际插件可选择 CANNBench 并预览 `level1/exp`。缺少依赖时列出缺项，确认请求不会启动容器。 |
| 受管执行 | 模拟 CLI 阶段事件可进入现有概览和详情。重复启动不增加容器。用户响应和公开状态不暴露凭据。 |
| 失败、停止、恢复 | 初始化和评测失败可见。停止状态有容器退出依据。可恢复运行继续使用同一卷和归档，配置不匹配时拒绝恢复。 |
| 真实小样本 | 模型、验证机和已有源码条件满足时，从插件启动一轮。界面显示基线及候选的正式结果、接纳或失败原因。导出的文件与归档选中版本一致。 |
| 既有场景 | 论文、卷积及 Harness 模板可以预览，旧运行记录可读取。 |

## 6. 评审记录

2026-11-19，用户选择先评审 CANNBench 源码优化接入方案。随后用户确认接入，采用首个 level1/exp 配对和现有双 Agent 运行方式。
