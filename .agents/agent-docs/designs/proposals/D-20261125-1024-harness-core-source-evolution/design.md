---
id: D-20261125-1024-harness-core-source-evolution
title: 大型 Harness 核心源码演进可行性分析与实施方案
slug: harness-core-source-evolution
status: draft
stage: proposals
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: 2026-11-25
updated: 2026-11-25
domain: harness
modules:
  - src/corsi/agents/jiuwenswarm
  - src/corsi/adapters/targets/harness
  - src/corsi/adapters/workers
  - src/corsi/run
  - src/corsi/substrate/storage
  - RSI/code/jiuwenswarm
  - RSI/code/agent-core
files:
  - src/corsi/agents/jiuwenswarm/runner.py
  - src/corsi/agents/jiuwenswarm/environment.py
  - src/corsi/agents/jiuwenswarm/container_entry.py
  - src/corsi/agents/jiuwenswarm/runtime/entry.py
  - src/corsi/agents/jiuwenswarm/resources.yaml
  - src/corsi/run/evolution.py
tags: [research, harness, source-evolution, feasibility]
scope: 调研外部原版 Harness 核心源码演进先例，提出 CO-RSI JiuwenSwarm 的实施与验证方案；不实施运行代码改动。
related:
  - D-20261117-1055-corsi-jiuwenswarm-benchmarks
  - D-20261117-2059-corsi-jiuwenswarm-text-profile
type: D
---

# 大型 Harness 核心源码演进可行性分析与实施方案

## 1. 结论与适用边界

**技术上可行，值得开展受限核心模块的 PoC；现有证据不足以承诺“大型外部仓库全核心开放后能持续、稳定提分”。** 推荐沿用原版源码与原生入口，将固定上游版本连同候选修改作为 Target，逐步开放实际被任务执行的核心模块。第一步应证明候选源码被执行，再证明性能或成本收益，最后验证规模扩展。

本结论不以 MiniAgent 为证据。最接近的工程先例是 RSIHub 的外部 MiniSWE 项目：固定上游 commit、导入源码、编码 Agent 编辑候选、冻结快照、隔离安装、调用候选 Python API。它证明了接入链路可实现；本地未找到该实验的完整历史核心 patch 与逐候选归档，不能据此单独证明核心改动的收益。

FlashRSI 的多个外部后端允许修改候选运行时代码，但对象主要是抽取或 Python 语义移植后的子集。RSIHub 的 DSH/Codex、Harness²、RSI-Harness、HarnessPro、Hermit 多数演进外部配置、插件或适配层。DGM、SICA 和 Meta-Harness 提供代码级演进的其他先例，但不等于任意成熟大仓库全核心的实证。

对 CO-RSI 的建议是**原版源码候选 + 固定依赖/执行协议 + 模块级 Scope + 隔离运行 + 独立评分**。若目标涉及 DeepAgent 执行循环或 ContextEngine，应把 agent-core 的指定模块纳入候选；仅修改 JiuwenSwarm 目录不能覆盖这些实现。

本报告完成的是可行性调研与实施设计草案。没有运行模型演进、构建候选镜像或重新执行相关项目测试，不包含虚构的 PoC 成功结果。后续实施应经过设计确认和 jw-dev；本报告不替代当前 spec，也不宣告替代已有资源演进模式。

## 2. 什么才算本次讨论的核心源码演进

Harness 指模型周围负责消息组织、执行循环、上下文管理、工具调度、状态与结果处理的程序。仓库大小不是定义条件；MiniSWE 可以是 Harness，但其规模不能代替大型系统的复杂度证明。

本报告采用四类对象，分别评估：

| 类别 | 实际修改对象 | 是否满足外部原版核心源码演进 |
| --- | --- | --- |
| 资源与配置 | 提示词、Skill 文本、参数、工具描述 | 否 |
| 扩展代码 | 插件、hooks、Rail、外部适配器代码 | 属于可执行 Harness 改进，但不自动等于原版核心 |
| 抽取或移植的运行时 | vendor 子集、Python 语义重实现 | 可是核心运行逻辑，研究对象已不同于完整上游 |
| 原版源码候选 | 从固定上游 commit 建立候选，直接改其循环、上下文、工具结果处理等实现 | 是；仍需证明实际执行的是候选 |

候选可以包含完整项目，某轮只修改其中几个模块。**全仓可读取、指定模块可修改、模型上下文按需读取**可以同时成立。框架不需要把整个源码项目一次展开到提示词；编码 Agent 通过目录、搜索、文件工具、调用关系和测试逐步定位代码。

证据分级如下，避免把功能声明写成效果结论：

| 等级 | 需要的证据 | 可得出的结论 |
| --- | --- | --- |
| E1 | 明确的可编辑范围、配置和入口 | 声明支持 |
| E2 | 候选创建、修改、冻结、构建/加载和执行的实现链路；可附合成测试源码 | 具备工程机制；未重跑的测试不等于本次通过 |
| E3 | 发布的真实候选源码差异、实际加载身份与评估归档能够对应 | 某次运行确实演进了核心代码 |
| E4 | 重复实验、独立任务集、资源受控、消融能支持归因 | 对指定条件有稳定收益 |

论文或 README 自报告、合成加载测试、公开导出源码各自标注，不能互相替代。

## 3. 仓库调查结果

### 3.1 本地仓库总览

本地 checkout 为主要依据，网络一手资料补充另列于 3.4。下表的“未找到”只限定本次 checkout 和检索范围，不声称所有远端历史均不存在。

| 仓库与对象 | 对象和执行方式 | 本次证据 | 对大型原版核心的意义 |
| --- | --- | --- | --- |
| RSIHub / MiniSWE | 外部上游源码作为 target，修改后在隔离环境安装执行 | E2；作者另有整体结果表，未找到对应核心 patch 归档 | 最接近可复用的原版源码方案，规模与收益仍需补证 |
| RSIHub / DSH | 固定 SDK/运行载体，候选是 profile 与本地 .mjs 插件 | E2，源码边界明确 | 插件演进，不是 SDK/引擎核心演进 |
| RSIHub / Codex | 固定 CLI，候选是配置、指令、Skill 与插件 | E2 | 不支持据此宣称 Rust 核心参与演进 |
| FlashRSI / Hermes | 从指定上游提取 headless 子集并做适配；Snapshot 加载候选 Python runtime | E2；有修改 runtime 后行为改变的合成测试 | 证明候选加载机制，不能代替完整原版核心实证 |
| FlashRSI / Codex、Pi、OpenCode、OpenClaw | 候选内的 Python 语义移植或兼容运行时 | E2；来源与缺失能力有声明 | 不是直接构建各自原版 Rust/TS 项目 |
| Harness² | 固定原版 OpenCode/Codex，部署八类外部组件 | E2 | 从原版源码启动不等于演进原版源码 |
| RSI-Harness | Pi 上的 Genome，配置、扩展、工具、记忆等 | E1/E2 的配置接入 | 已安装 Pi 核心不是候选源码 |
| HarnessPro | 指令、执行策略、hooks、验证辅助产物 | 发布了扩展层产物 | 目录名 runtime 不能作为引擎核心被改的证据 |
| Hermit | 固定模型和原 Harness，演进外部 adapter | 边界及选择原因明确 | 提供扩展层路线和风险依据，不提供核心改动效果 |
| CoEvo-RSI | 自建领域 Harness 的初始/生成 Python 源码及动态加载 | 有真实发布代码差异；来源为作者声明，未复跑；不完整达到 E3 | 代码逻辑可变的先例，非大型外部原版；含模型训练混杂因素 |
| Genesis | 隔离 Git worktree 实现、验证候选修改 | 可复用工作区机制 | 不能据此证明它优化过大型 Harness 核心 |
| RSI-Anything | 领域程序生成/修复等 | 候选程序代码演进 | 解题程序不是 Harness，自身代码优化需另证 |
| rsi-experiment | 本地数据集及说明等 | 未找到补足 MiniSWE 历史核心 patch 的运行归档 | 不作为核心提分证据 |

### 3.2 RSIHub 的原版源码方案

MiniSWE 来自独立的 SWE-agent/mini-swe-agent 仓库。当前 AHE 配方固定上游 commit `388da74aad620a384ab47669b17c52133e30e7c3`，允许 `target/**`，使用编码 Agent 编辑，候选环境为 Python 3.12 的 uv 项目。[R1]

实现链路是：

1. `_write_target` 把 Git URL 拉取到指定 revision，通过 `_vendor_seed` 复制源码，排除 Git/虚拟环境等生成物，记录 `UPSTREAM.json`，并生成依赖锁。[R2]
2. `AheMutate.mutate` 将 checkout、诊断反馈和 workspace contract 交给 runner。Worker 在目录中按需读写，而不是初始输入全部代码；框架从真实文件树提取 patch、检查 surface，并保存差异及 manifest。[R3]
3. 候选通过 Git tree/commit 冻结，评估使用对应 worktree；评分侧树与初始版本比较，保护固定评估条件。[R4]
4. `CandidateMiniSweAgent.install` 读取候选路径，检查项目文件与锁，将源码 tar 上传至任务环境。两次 `uv sync --frozen --offline` 分别处理外部依赖和本地候选项目，随后做 import 和模型初始化检查。[R5]
5. 固定 runner 使用候选 venv 的 Python，导入 `DefaultAgent`、`LocalEnvironment` 等接口并执行任务。允许改变核心内部逻辑，但不是随意删除接口后仍自动兼容。[R5]

其中存在适配器对已知上游运行问题的兼容处理。测试源码明确检查候选自行修改的 `_run` 不被该处理覆盖；本次仅阅读该测试，未执行。CO-RSI 应同样防止固定适配器悄悄覆盖候选创新。[R6]

RSIHub README 报告过 MiniSWE AHE 的整体收益，但该表使用的任务划分与当前配方的固定 30 题同集优化不同。本地没有找到将具体核心 diff、运行身份、这些分数一一对应的归档。因此不把该表作为核心改动收益的定量依据，也不拼接成当前配方的复现结果。

DSH 与 Codex 是反例边界：前者演进 profile 和本地插件，外部 SDK 的 editable install 只是安装方式；后者演进 CLI 外部插件/配置。`target/**` 的含义取决于 target 中实际放了什么。[R7]

### 3.3 FlashRSI 的方案及它不能证明的事情

Hermes 的 provenance 记录上游 v0.22.5、commit、提取符号、哈希和适配说明；组件规则将 `runtime/hermes_native/**` 纳入候选。适配器从选中 Snapshot 目录动态导入模块并清理缓存，所以候选源码可以影响执行。[F1][F2]

Codex 是 Python 语义移植，不编译或启动原版 Rust CLI；OpenCode、OpenClaw、Pi 等也有相应移植边界。重实现可以降低运行依赖，却改变了研究对象，还引入语义对齐维护成本。若 CO-RSI 的目标是 JiuwenSwarm 原版核心，不应通过移植规避依赖后仍称为原版优化。[F3]

FlashRSI 合成测试会修改 Hermes runtime 包装输出，验证选择新 Snapshot 后行为改变、切回种子后恢复。它证明“修改能生效”，不是算法发现优化或基准提分。[F4]

公开 exports 的 96 组历史产物只有 MiniAgent 和 Claude Code；排除 MiniAgent 后，没有找到这些外部后端的核心演进产物。不能说它们已经稳定优化原版核心，也不能说其核心演进试过但效果不好。[F5]

### 3.4 其他代码级演进的一手先例

**DGM** 的官方代码会在 Docker 内恢复父 patch，调用编码 Agent 修改自身项目，导出新 patch，再评估新版本。作者报告工具和工作流等代码改进。这支持代码级 Harness 演进的技术可行性，但其自建 Agent 不能代表所有成熟大型系统。参见 [官方源码](https://github.com/jennyzzt/dgm/blob/main/self_improve_step.py) 与 [作者说明](https://sakana.ai/dgm/)。

**SICA** 官方项目保存每轮 `agent_code/`、benchmark 结果与 meta-improvement 日志，循环评估并修改自身代码；作者将初始系统描述为 minimal agent。这是自建代码演进机制的参照，不是外部大型仓库的直接证据。参见 [官方仓库](https://github.com/MaximeRobeyns/self_improving_coding_agent)。

**Meta-Harness** 发布了 Terminal-Bench 的代码搜索流程，并把最终 Harness 置于独立 artifact 仓库。artifact 声明基于 Terminus-KIRA 与 Harbor Terminus-2，增加执行前环境快照等逻辑。这是基于已有 Harness 的可执行改进产物，但并非把 Harbor/KIRA 整仓全开放。参见 [搜索框架](https://github.com/stanford-iris-lab/meta-harness) 和 [发布产物](https://github.com/stanford-iris-lab/meta-harness-tbench2-artifact)。

**autoharness** 官方文档支持指定已有 Harness target root、生成源码等修改、运行 benchmark、保存候选；它提供控制面的参考。本次没有进一步审计其具体外部大仓核心 diff，因此按文档机制线索使用，不采用宣传收益作为结论。参见 [官方仓库](https://github.com/kayba-ai/autoharness)。

这些材料共同支持“代码可作为优化变量”；没有一项足以单独推出“任意大型原版 Harness 的全核心自动演进已普遍有效”。

## 4. 大型仓库的可行性判断

### 4.1 技术上成立的前提

大型仓库不必完整进入模型上下文，也不必每轮全量重新构建。需要满足：有可冻结的源码和依赖；存在可自动调用的入口；能在隔离环境部署候选；有反馈能区分代码变化的效果；框架能保持评分与预算独立。

按 2026-11-25 本地 `git ls-files` 计数，JiuwenSwarm 有 7,080 个跟踪文件，其中 3,371 个 `.py` 文件；agent-core 有 6,783 个跟踪文件，其中 4,869 个 `.py` 文件。这些数字包含测试等，不是生产源码行数或全部可编辑量。它们说明需要目录筛选、调用链定位和增量存储，而不是将每个文件输入模型。

| 维度 | 判断 | 必要条件与主要失败方式 |
| --- | --- | --- |
| 修改生成 | 可行 | Worker 有搜索/读写/测试工具；只给纯聊天接口时需框架应用 patch |
| 构建执行 | 有条件可行 | 明确依赖闭包、入口和产物；原生扩展、前端、跨包构建会增加成本 |
| 候选身份 | 可实现且必须 | 证明导入路径/构建产物对应源码，防止宿主 fallback 和旧缓存 |
| 原版兼容 | 可控范围内可行 | 冻结入口协议，内部实现可变；破坏 API 的候选应明确失败 |
| 优化收益 | 待实验 | 任务必须触发目标模块，公平预算、独立任务集和重复评估 |
| 全核心无约束演进 | 暂不推荐 | 搜索空间、跨模块破坏、评估噪声和复现成本同时放大 |

### 4.2 为什么多数项目先做扩展层

Hermit 明确说明复杂组件交互会使直接修改现有 Harness 容易破坏行为，因此选择保持原系统不变、演进外部 adapter。[O3] 其他项目的边界显示扩展层更容易部署，但不能替作者推断其核心修改实验失败。

成熟仓库的难点主要在依赖与构建、调用链定位、候选覆盖是否生效，以及归因。源码多本身不是不可行理由；“改完得分提高”也不自动说明通用能力提高。

### 4.3 收益证据必须排除的混杂因素

- 多调用模型、更长 token 预算、更多重试造成的收益，必须计入成本并与同预算基线比较。
- 只改变提示词的候选，不应标为核心源码收益；必须查看实际 diff 和执行覆盖。
- 固定 QA profile 可能替换或关闭被优化的原生能力，造成代码没有实际进入任务路径。
- 学到具体题目答案、读取评分脚本、利用测试集合反复选择，会夸大泛化；Train/Validation/Test 分工要固定。
- 模型随机性与服务波动，需要配对任务、重复运行和不确定性报告；小规模打平应报告不确定。
- 同时训练权重、改变模型或环境时，不可把整体收益全部归因于 Harness 源码。

## 5. CO-RSI 当前差距

当前已有快照、Scope、Worker、受管进程、Benchmark 和 Gate，无需另起一套演进框架。需要扩展的是 JiuwenSwarm 如何准备源码候选和执行指定版本。[C1]

| 当前事实 | 对源码演进的影响 | 实施方向 |
| --- | --- | --- |
| resources.yaml 只开放 prompt/skill/config | 原版源码不会进入初始候选和合法改动范围 | 新增显式源码资源模式与 code 范围 |
| runner 固定 Swarm/Core SHA，并拒绝相关文件变动 | 合法候选源码也会被当作环境污染 | 分开校验不可变依赖环境与可变候选源码 |
| runner 假设 agent-core 与 Swarm 源码相邻 | 无法独立绑定单仓/多仓候选路径 | 显式解析每个源码根，避免由邻居目录隐式推断 |
| container_entry 固定镜像环境路径，Broker 有固定任务身份 | 只改本地 runner 不会让容器路径支持候选 | 控制端、Broker、容器入口共同传递并核对源码身份 |
| runtime/entry 当前按 jiuwenswarm、openjiuwen.core 检查已导入模块来源 | 若演进 openjiuwen.harness，现有前缀不覆盖；启动早期检查也不覆盖全部延迟导入 | 核对完整选定包前缀、运行后模块来源；证据由框架侧关联 |
| 当前 QA profile 重组提示，关闭部分原生学习/记忆等能力 | 修改相关模块可能永远不被执行 | 为每个目标选择真实可达任务与运行 profile |
| 部分核心逻辑在 agent-core/openjiuwen/harness 与 core/context_engine | 只开放 Swarm 不能宣称演进全部核心循环 | 按真实归属选择阶段性单仓或跨仓范围 |

JiuwenSwarm 的 Spec 装配代码使用 `openjiuwen.harness.schema`；agent-core 的 `deep_agent.py` 引入 ContextEngine、ReActAgent、TaskLoopController 等。核心归属必须按实际调用链确定，而不是按仓库名称猜测。[C2]

## 6. 推荐方案与备选

### 6.1 原版源码候选的执行链路

```mermaid
flowchart TD
    U[固定上游源码与依赖锁] --> S[初始源码候选]
    S --> W[Worker 在可见工作区按需读写]
    E[训练轨迹与诊断] --> W
    W --> P[Scope 核对真实差异并冻结候选]
    P --> B[按候选身份准备隔离运行环境]
    B --> T[原生 Process CLI 执行候选源码]
    T --> A[框架记录源码与加载身份及轨迹]
    A --> V[固定 Benchmark 评分]
    V --> G[Gate 准入与版本归档]
    G --> E
```

候选在逻辑上包含完整可构建源码，物理存储允许固定基线加差分、去重或共享只读文件。不能只记录易变外部路径，不能把构建缓存本身当作候选的权威版本。复用 CO-RSI 已有 SnapshotStore，先测存储开销再决定是否需要增量扩展。

拟议目录示例，不是现有配置/API：

```text
candidate/
  sources/
    jiuwenswarm/              # 原版源码树，包含固定基线与候选修改
    agent-core/               # 仅跨仓模式纳入；单仓模式来自固定环境
  prompts/
  skills/
  agent.yaml

run-owned-runtime/            # 不进入可编辑候选
  environments/<build-key>/
  task-workspaces/
  receipts/
```

上游 commit、源码树摘要、父候选、文件差异、锁摘要、运行基础镜像、适配器身份由框架维护。候选内的来源说明可以用于阅读，但不能由候选自报身份充当可信依据。

### 6.2 三种范围分阶段开放

| 阶段 | 可读与可改范围 | 能支持的结论 |
| --- | --- | --- |
| 单仓 PoC | 完整 Swarm 调用所需源码可读；只改被测试覆盖的 Swarm 核心模块；Core 固定 | Swarm 原版核心某模块可演进 |
| 跨仓核心 | 增加 Core 的指定循环、工具结果或上下文模块；其他依赖固定 | 覆盖明确的 DeepAgent/ContextEngine 核心路径 |
| 扩大模块 | 依据前两阶段失败率、成本、收益逐步扩大 Scope | 只能对实际验证规模做结论，不能宣称全核心无限开放 |

若第一个研究目标就是上下文压缩或 DeepAgent 循环，应直接选择跨仓受限模块 PoC。不能为了保持单仓而在无关模块做改动，再称验证了这些核心能力。

### 6.3 候选环境与缓存

首选固定 Python 3.12/Linux x86_64、固定基础镜像与外部依赖锁；候选源码复制/安装到运行专属环境，禁止写共享 backend 环境。可利用只读 wheel/下载缓存；每个构建产物不可变并与源码摘要绑定。

纯 Python 的首个加载证明可以使用受控源码路径，但必须显式覆盖包来源，不能自动回落到宿主版本。正式可重复实验优先使用候选专属安装，运行入口与实际导入来源均记录。依赖变更首版保持只读；后续如开放，必须重新锁定、重建并纳入预算。

建议构建缓存 key 至少包含：候选源码树摘要、依赖锁摘要、Python/平台、基础镜像 digest、构建配方与固定适配器身份。恢复复用还要包含任务、模型、预算和评估协议身份。不能仅以候选编号或上游 SHA 作为缓存 key。

### 6.4 备选取舍

| 方案 | 优点 | 代价与本次决定 |
| --- | --- | --- |
| 原版源码候选 | 研究对象清晰，改动可回馈上游 | 构建和兼容成本较高；推荐 |
| 只开放 Rail/插件 | 接入较快，影响面小 | 不能回答原版核心演进问题；作为对照组保留 |
| 抽取/语义移植 | 运行依赖较小，快照容易携带 | 改变研究对象、对齐维护成本高；本研究不采用 |
| 直接改共享安装目录 | 表面实现简单 | 并发污染、恢复与归因不可靠；不采用 |
| 全仓源码及依赖同时任意改 | 搜索空间最大 | 首版难定位失败，成本难控；有证据后再评估 |

## 7. 模块实施安排

以下是建议变更，不表示已实现，也不预先冻结公共 schema 名称。

| 责任位置 | 应实施的行为 | 交付证据 |
| --- | --- | --- |
| agents/jiuwenswarm 的资源准备、声明和环境逻辑 | 从固定来源准备源码模式；分清源码、不可变依赖与运行产物；保持现有资源模式可用 | 仓内与仓外准备相同初始树，来源/锁身份一致 |
| agents/jiuwenswarm/runner.py、runtime/entry.py | 绑定候选 Swarm/Core 根；调用原生 Process CLI；保留协议；检查并记录实际导入来源 | 指定核心函数改变可观测行为，切回父本恢复 |
| adapters/targets/harness 与 Broker、container_entry | 传递源码及构建身份，容器中执行相同候选；只读候选与任务可写区分开 | 本地与 Broker 运行的候选身份一致，无固定环境回退 |
| Worker 后端与 Optimize | 把目录/证据交给支持工具的修改者；按权限返还真实修改和用量 | 非 Codex Worker 也能产生有效源码候选；越界修改拒绝 |
| substrate 的存储、权限、进程与恢复 | 复用 Scope/快照/监督；必要时扩展构建归档与复用身份 | 并发不互相污染，中断可复用已提交结果，损坏缓存不复用 |
| run 配置、Recipe 装配 | 显式选择资源或源码模式及研究范围；兼容旧运行身份 | 旧 YAML/冻结运行保持原行为，新模式有独立身份 |
| Benchmark / Gate / reports | 固定任务、评分、预算；报告构建失败、源码变化、成本和准入 | 不能用构建失败伪装低分；核心 diff 与分数可关联 |
| 打包与文档 | 支持清单、wheel 中的清单/准备逻辑/许可证、安装说明 | 仓外安装无需依赖开发机 RSI/code 绝对路径 |

不把演进策略写进 Target。Optimize 选择修改任务，Worker 管会话与工具，Target 执行候选，Benchmark 评分，Gate 决定准入，内核负责稳定调用与恢复。

源码来源可由用户提供已核验 checkout 或本地镜像，准备阶段导入并冻结。大仓源码不必强塞进 CO-RSI wheel，但 wheel 要包含可独立使用的入口、来源清单和必要资源；许可证是否允许复制、修改、再分发与镜像打包，实施前逐组件核对，不能沿用其他项目许可证推定。

## 8. 验收与实验设计

### 8.1 先验证加载，再验证效果

| 编号 | 场景 | 通过条件 |
| --- | --- | --- |
| V1 | 固定上游种子重建 | 源码/锁/环境身份可核对，原生入口完成一次真实调用 |
| V2 | 人为修改一个实际可达核心函数 | 轨迹显示候选来源且行为按预期改变；父本无该变化；恢复父本后恢复行为 |
| V3 | 同进程缓存、错误路径或包缺失 | 新进程/候选隔离正确；不回落宿主安装，错误明确 |
| V4 | Worker 自动定位并修改核心源码 | 真实工具轨迹、diff、修改范围与候选版本关联，不要求特定修改者品牌 |
| V5 | 本地与容器/Broker 两条路径 | 执行相同源码身份；预算/超时与任务约束一致 |
| V6 | 构建/导入/协议/任务失败 | 分类记录，不将环境问题静默算成算法退步；模型用量不丢失 |
| V7 | 越界、并发与中断恢复 | 评分/凭据等不可写；任务互不污染；恢复不执行错误候选 |
| V8 | 跨仓目标与 profile 覆盖 | Core 的目标函数确实进入任务路径；未被固定 profile 或适配器覆盖 |
| V9 | 仓外安装与复现 | 从归档候选和固定依赖重建，入口与身份一致 |

V2 的人为变更只证明机制，不能作为“自动演进发现有效策略”的例子。只有 V4 加真实评估归档，才能开始形成核心演进的运行证据。

### 8.2 效果实验采用三个组

1. 原版固定源码与固定资源基线。
2. 只开放提示词/Skill/插件的资源对照。
3. 开放指定原版核心模块的源码组；为识别源码贡献，可先固定提示词，再增加联合组。

各组使用相同 Target 模型、模型参数、任务、推理预算和墙钟限制；修改者与搜索预算也对齐。记录真实修改类别，避免源码组只改提示词却声称核心收益。核心任务选择长上下文、工具错误恢复、多步状态等真正触发目标模块的场景，保留未修改能力的回归任务。

Train 用于诊断，Validation 用于选择，Test 在候选固定后评估。任务按来源/难度分层，防止近重复泄漏。多随机种子/重复试验与配对差异给出不确定性；小规模不显著时报告“未证实”，不能把偶然上涨作为稳定结论。收益也可以是相同成功率下成本下降，而非只追求最高分。

建议指标包括任务成功率、成本/成功任务、token、模型调用、延迟分位数、构建/协议/超时失败率、验证回退率，以及修改模块与执行路径的关联。研究报告需保存所有尝试，失败候选也纳入成本。

### 8.3 预算示例与停止规则

以下是规划算例，不是现有实验结果或默认配置：资源组与源码组各 6 个候选，每次取 8 题诊断、30 题 Validation 重复 2 次，另对基线与两组最终候选做 60 题 Test 重复 3 次，基线 Validation 也重复 2 次，则目标调用约为：

`12 × (8 + 30 × 2) + 30 × 2 + 3 × 60 × 3 = 1,416 次任务执行`。

该数不含修改者/debugger 调用、开发测试、失败重试与额外种子。先测一小批任务的实际用量，再估总成本：`总成本 = 任务执行成本 + 修改/诊断模型成本 + 构建/存储/运行资源成本`。缓存只能节省可复用部分，不能把相同代码不同任务的推理费用视作可省。

建议预先约定构建失败预算、总 token/费用上限，以及连续无收益后的停止条件；具体数值在 pilot 后定。若 V2/V8 无法证明目标核心被执行，先停止效果实验修复接入。若源码组在匹配预算下持续无收益，缩小问题范围并报告结果，不把无约束放大搜索当作必然解法。

## 9. 进度与资源估算

以下为工程估算，不是实测工期。假设已有 Linux x86_64/Python 3.12、Docker/Broker、模型服务与目标任务；1 名熟悉 CO-RSI 的工程师推进，评审按需参与。

| 里程碑 | 范围 | 估算人日 | 退出条件 |
| --- | --- | --- | --- |
| M0 调用链与基线 | 确定 Swarm/Core 模块、真实任务和固定版本 | 2–3 | 目标函数可达且有稳定基线 |
| M1 候选执行 PoC | 源码准备、单个核心改动、候选加载、父本回退 | 3–5 | V1–V3；明确是 Swarm 单仓还是 Core 跨仓 |
| M2 受管闭环 | Worker、Scope、构建隔离、容器/Broker、身份与恢复 | 6–10 | V4–V8，失败分类与归档完整 |
| M3 研究 pilot 与交付 | 配方、三组对照、仓外打包与报告 | 4–7 | V9，效果与成本可复核 |
| 合计 | 首个受限模块版本 | 15–25 | 不是全仓全核心自动演进承诺 |

如首个目标必须跨 Swarm/Core、多语言构建或改变公开接口，另预留 5–10 人日并重新评估。模型实验墙钟依赖任务与并发，不能简单由人日推算。先完成 M1 后依据实测失败率与成本决定是否进入更大的实验。

## 10. 主要风险与控制

| 风险 | 具体后果 | 处理 |
| --- | --- | --- |
| 修改了非实际执行模块 | 看似源码优化，运行仍用旧包 | 候选源码与加载路径核对、V2 行为证明、运行后来源记录 |
| Core 仍固定却声称优化循环 | 研究结论超出真实范围 | 按模块归属声明范围，必要时纳入 Core 指定目录 |
| 固定 QA profile/适配器掩盖修改 | 核心变化无效或被重写 | 检查生效路径及覆盖顺序，做 native/受限 profile 对照 |
| 候选污染共享解释器/缓存 | 并发串扰、不可恢复 | 隔离安装、只读依赖与不可变缓存，禁止修改共享 backend |
| 改源码绕过内置用量统计 | 分数上涨但成本不可比 | 保留框架侧模型网关计量与外层进程/网络限制 |
| 只靠路径检查当作隔离 | 候选代码可执行任意 Python | 文件 Scope 管提交；执行权限仍由受管环境约束，评分/宿主资源不暴露 |
| 协议或依赖破坏 | 无法执行但原因不明 | 构建、导入、协议、任务失败分类；固定适配接口，依赖首版只读 |
| 搜索过拟合/模型噪声 | 不可泛化的“提升” | 独立 Test、配对重复、保留全部尝试、成本约束与消融 |
| 归档过大/重建过慢 | 吞吐下降 | 实测快照与构建成本，采用固定基线+去重，缓存按完整身份索引 |

模块来源日志由候选进程产生时不能单独作为可信证明；应与框架冻结的输入、受管构建产物、受控启动命令和网关记录交叉核对。若允许修改 loader 或 introspection 本身，应升级框架侧产物验证并扩大信任模型，不能继续依赖候选自报。

## 11. 实施状态与待确认项

本次已完成多仓库静态调研、证据分层、CO-RSI 差距分析、实施分工与验收设计；未实施源码模式、未执行自动演进、未取得新的性能结果。调研与方案形成不等于代码交付。

进入开发前需要确定三个研究选择：第一项核心能力及实际代码归属；对应 Benchmark 与固定预算；仅 Swarm 还是 Swarm/Core 的受限跨仓范围。推荐以一个明确故障类别启动，例如实际可达的工具结果处理或上下文策略，不先承诺全仓自由修改。

与既有文档的关系：旧 JiuwenSwarm Benchmark 与文本 profile 设计提供历史背景，当前行为以现代码为准；本草案新增“原版核心源码候选”的研究方案，不将旧资源模式标记失效，不补写历史批准记录。

## 12. 可复核证据索引

### 12.1 本地版本身份

| 仓库 | 调研 HEAD | 来源 |
| --- | --- | --- |
| CO-RSI | 171f17ed305c4b835e607806275694a5c72cdceb | 本工作区 |
| FlashRSI | cbba2e081108ae98dad0477d147a36c1499086df | https://github.com/RUC-NLPIR/FlashRSI |
| RSIHub | d6554299c58bf0fe2db04ddda0277f9db67ea680 | https://github.com/simple-agent-lab/RSIHub |
| JiuwenSwarm | 241c9a42badb2ef9dfd26592f5ad18ab1d936160 | https://github.com/openJiuwen-ai/jiuwenswarm |
| agent-core | c8c621b22f1ad5da6acee0ceee33778007c06efb | https://github.com/openJiuwen-ai/agent-core |
| Harness² | 6868817518876de8fd170c6a8354daca273b6191 | https://github.com/google-research/harness2 |
| Hermit | 61a9e2dc74836a8e3911fac944ebe287b3fe9e7c | https://github.com/Infini-AI-Lab/hermit |
| HarnessPro | 6fd2d4dbc3b73881b2b48833764fcd803aacb7b8 | https://github.com/pzs19/HarnessPro |
| RSI-Harness | 7bf09774bbe205956ec5a46e5f934602224cc437 | https://github.com/CosmosMind-ai/RSI-Harness |
| CoEvo-RSI | b9928a973af68781f0ea7fccfbb8a6ee7af0f3f1 | https://github.com/SuJQ0722/CoEvo-RSI |
| Genesis | 51a48f0e5c4703fcbdfde532e5ab0ccee1a44341 | https://github.com/EMI-Group/genesis |
| RSI-Anything | 8ba44cd73ec6f57b151ec06e2f71a0726adfb687 | https://github.com/Gen-Verse/RSI-Anything |
| rsi-experiment | b464e6931189d5da74bd644fc564fed54faf4823 | https://gitcode.com/gxh_1995/rsi-experiment |

网络材料于 2026-11-25 查阅，未克隆固定网络仓库 HEAD；引用其官方页面/源码作为补充，不与本地 checkout 混为同一版本。

### 12.2 本地源码定位

路径相对本报告回到仓库根；行号对应上述 checkout 的静态阅读位置，后续修改可能移动。

| 编号 | 定位与支持的事实 |
| --- | --- |
| R1 | [RSIHub AHE 配方](../../../../../RSI/code/RSIHub/recipes/ahe/evolve.yaml)，8 行起：外部仓库、固定 revision、surface、修改者与候选 uv 环境 |
| R2 | [workspace.py](../../../../../RSI/code/RSIHub/src/evolve/workspace.py)，472/510/569/611 行附近：导入 seed、复制、固定 revision、生成锁 |
| R3 | [AHE mutate](../../../../../RSI/code/RSIHub/library/mutate/ahe.py)，29/257 行起；[Harbor runner](../../../../../RSI/code/RSIHub/library/_shared/runners/harbor.py)，438 行附近：目录编辑、真实差异、暂存与返还 |
| R4 | [候选 snapshot](../../../../../RSI/code/RSIHub/src/evolve/candidate/snapshot.py)，25–59 行；[evaluation execution](../../../../../RSI/code/RSIHub/src/evolve/evaluation/execution.py)，57 行附近：Git tree 与固定评估树 |
| R5 | [MiniSWE candidate](../../../../../RSI/code/RSIHub/src/evolve/integrations/harbor/miniswe_candidate.py)，255/305/351/357/486 行附近：候选安装与运行入口 |
| R6 | [MiniSWE 适配测试](../../../../../RSI/code/RSIHub/tests/test_miniswe_harbor_wrapper.py)，329 行附近：保护候选修改，不是本次测试结果 |
| R7 | [DSH seed 边界](../../../../../RSI/code/RSIHub/seeds/dsh/README.md)，9–35 行；[DSH 配方](../../../../../RSI/code/RSIHub/recipes/hyperagents_dsh/evolve.yaml)，10 行起；[Codex 配方说明](../../../../../RSI/code/RSIHub/recipes/ahe_codex/README.md) |
| F1 | [Hermes provenance](../../../../../RSI/code/FlashRSI/flashrsi/agents/hermes/runtime/hermes_native/provenance.json)：来源/符号提取；[组件](../../../../../RSI/code/FlashRSI/flashrsi/agents/hermes/components.yaml) |
| F2 | [Hermes adapter](../../../../../RSI/code/FlashRSI/flashrsi/agents/hermes/__init__.py)，154 行附近：选择 Snapshot runtime 动态加载 |
| F3 | [集成边界](../../../../../RSI/code/FlashRSI/docs/integrations/harnesses.md)，10–15 行；[Codex 移植边界](../../../../../RSI/code/FlashRSI/docs/codex-core-extraction.md)，3–15 行；[OpenCode provenance](../../../../../RSI/code/FlashRSI/flashrsi/agents/opencode/runtime/opencode_native/PROVENANCE.json) |
| F4 | [Hermes 选定版本测试](../../../../../RSI/code/FlashRSI/tests/test_hermes_agent.py)，1075 行起；[容器路径测试](../../../../../RSI/code/FlashRSI/tests/test_hermes_container.py)，35/110 行附近 |
| F5 | [历史导出说明](../../../../../RSI/code/FlashRSI/exports/README.md)，5/17 行：导出对象与资源范围 |
| O1 | [Harness² README](../../../../../RSI/code/harness2/README.md)，70 行；[OpenCode substrate](../../../../../RSI/code/harness2/harness2/substrate/opencode.py)，18/239/312 行附近 |
| O2 | [RSI-Harness README](../../../../../RSI/code/RSI-Harness/README.md)，16–38 行；[supervisor](../../../../../RSI/code/RSI-Harness/src/cli/supervisor.ts)：Pi 与 Genome |
| O3 | [Hermit README](../../../../../RSI/code/hermit/README.md)，24/34/42/335 行附近：明确保持原 Harness 固定及原因 |
| O4 | [HarnessPro README](../../../../../RSI/code/HarnessPro/README.md)，23–46 行；[评估脚本](../../../../../RSI/code/HarnessPro/scripts/run_tb2_harness_eval.py)，39 行附近：policy 部署 |
| O5 | CoEvo-RSI [初始 Harness](../../../../../RSI/code/CoEvo-RSI/harnesses/rbac/initial_harness/harness.py)，56 行；[生成 Harness](../../../../../RSI/code/CoEvo-RSI/harnesses/rbac/generated/harness.py)，57 行；[loader](../../../../../RSI/code/CoEvo-RSI/harnesses/rbac/loader.py)，14 行：真实代码差异与接口 |
| O6 | [Genesis worktree](../../../../../RSI/code/genesis/apps/evo_git/lib/evo_git/adapters/cow_worktree.ex)，112 行附近；[RSI-Anything README](../../../../../RSI/code/RSI-Anything/README.md)，70 行附近：规模/对象边界 |
| C1 | [CO-RSI Harness 规则](../../../../../src/corsi/agents/AGENTS.md)；[资源范围](../../../../../src/corsi/agents/jiuwenswarm/resources.yaml)；[runner](../../../../../src/corsi/agents/jiuwenswarm/runner.py)；[容器入口](../../../../../src/corsi/agents/jiuwenswarm/container_entry.py)；[entry](../../../../../src/corsi/agents/jiuwenswarm/runtime/entry.py)：固定环境与候选加载现状 |
| C2 | [Swarm Code Spec](../../../../../RSI/code/jiuwenswarm/jiuwenswarm/agents/harness/code/spec.py)，23 行起；[Core DeepAgent](../../../../../RSI/code/agent-core/openjiuwen/harness/deep_agent.py)，34/86 行附近：跨仓核心归属 |

