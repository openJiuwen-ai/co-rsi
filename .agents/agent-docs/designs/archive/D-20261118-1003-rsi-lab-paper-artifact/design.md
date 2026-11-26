---
id: D-20261118-1003-rsi-lab-paper-artifact
title: RSI Lab 通用产物优化接入
slug: rsi-lab-paper-artifact
status: superseded
stage: archive
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers: []
created: 2026-11-18
updated: '2026-11-23'
approved-date: 2026-11-18
domain: tooling
modules:
- plugins/rsi-lab
- examples/paper_refinement
scope: 通用产物模板发现、Recipe 启动与恢复、结果读取与快照导出
related:
- D-20261117-2021-rsi-lab-editable-scope
- D-20261123-1634-rsi-lab-module
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261123-1634-rsi-lab-module
---

# RSI Lab 通用产物优化接入

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 approved。归档保留原方案和当时的评审依据。

- 声明发现、通用 Recipe 启动与产物导出。[产物模板与专用 Runner](../../proposals/D-20261123-1634-rsi-lab-module/design.md#产物模板与专用-runner)

## 目标

用户在 RSI Lab 选择 Artifact、场景和任务模板，查看 Recipe 所指定的指标、算子与文件范围，通过表单设置尝试和 Token 预算。运行详情复用日志、评估与尝试记录，并可导出选中的产物快照。论文修订作为首个部署场景。用非论文 Recipe 验证相同工作流。

之前的目录扫描只包含 Harness Experiment，产物模板本身属于 S_11 的 Recipe。论文场景声明 LaTeX Target、冻结证据、编译检查、双量表和成对盲评。参考提交 `36cdd7b7` 及包含论文组件和插件源码的 `94e2157d`。

## 工作流

```mermaid
flowchart LR
    U["RSI Lab"] --> G["插件 API"]
    G --> T["场景声明与 CO-RSI Recipe"]
    T --> R["Linux 中的 corsi init / run"]
    R --> J["Recipe 指定的评估和算子"]
    R --> A["运行归档与快照"]
    A --> G
    G --> U
```

在受信任 checkout 的 `scenarios/<id>/` 发现显式注册的声明，每份声明关联该目录下的 Recipe。这样可以复用所有符合 CO-RSI 契约的产物定义和新适配器，不需要把每种 Target 加入插件代码。现有 Harness 继续从 `experiments/` 解析。可以指定附加的产物运行时 checkout，适用于论文组件与本地 Harness 环境位于不同版本的部署。

现行框架需要 Linux 或 macOS 的进程观察能力。Windows WorkSwarm 通过 Docker 执行 Linux Recipe，主机保存插件作业状态和运行目录。直接在 Windows 进程启动框架需要另一套进程隔离实现。论文的编译容器使用受信任的 Docker 子任务配置，编译隔离沿用断网、禁用 shell escape 和单独的工作目录。

## 运行契约

- 模板声明管理标题、文件路径、环境变量及运行镜像。用户请求通过模板标识选择场景，可按阶段替换运行时注册的算子、勾选当前模板开放的具体文件，并设置轮数和 Token 预算。其余可选文件作为只读参考。表单预览只读，已有 Recipe 承担算子、评估、Surface 和目标资源的校验。
- 收到执行确认后固定 Recipe，以 S_12 的 CLI 初始化并运行。有效配置保存路径与密钥变量名，凭据进入运行进程环境。已有身份按 S_12 恢复。同名运行按作业状态和核心身份校验。
- 已归档的运行和评估为状态与指标的权威。导出通过 CO-RSI 快照读取接口按选中版本写 ZIP，保留文件路径。

## 验收

| 场景 | 预期 |
| --- | --- |
| 本地插件 | 选中 Artifact 后看到论文模板及 `main.tex`、`sections/*.tex`，只读预览保持双向盲评，切换 Harness 可正常选模板。 |
| 通用流水线 | 论文与非论文的离线测试使用同一插件 API 创建、预演、启动和导出，检查归档、选中版本和 ZIP 内容。 |
| 编译 | 在 Windows Docker Desktop 下，论文编译子容器能读写同一临时工作目录，仍使用断网和禁用 shell escape。 |
| 模型 | 配置独立裁判时优先使用裁判环境变量，未设置时复用 Worker。真实运行从页面显式确认。 |

## 评审记录

- 2026-11-18 用户同意先出接入方案，随后确认实现并要求支持通用产物场景。论文作为首个模板，通用契约独立于论文配置。

- 2026-11-18 用户确认产物任务表单支持逐阶段替换算子和勾选具体产物文件。
