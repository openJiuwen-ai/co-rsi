---
id: D-20261106-1015-corsi-agent-integration
title: Agent 与 Benchmark 接入公共底座
slug: corsi-agent-integration
type: D
status: in-development
stage: active
approved-date: '2026-11-06'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-06'
updated: '2026-11-24'
domain: harness
modules:
- src/corsi/agents
- src/corsi/adapters/targets
- src/corsi/adapters/benchmarks
- src/corsi/adapters/workers
- src/corsi/run
tags:
- co-rsi
- miniagent
- jiuwenswarm
supersedes:
- D-20261109-1633-corsi-harness-simplification
- D-20261117-2059-corsi-jiuwenswarm-text-profile
- D-20261117-1055-corsi-jiuwenswarm-benchmarks
- D-20261118-1156-jiuwenswarm-prompt-skill
- D-20261119-1107-codex-python-harness
scope: 共享组件职责、注册、准备与装配；保留初始接入及场景续案的历史依据
related:
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1053-corsi-readable-experiments
- D-20261109-1449-corsi-evaluation-recovery
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261117-1055-corsi-jiuwenswarm-benchmarks
- D-20261117-2059-corsi-jiuwenswarm-text-profile
- D-20261118-1156-jiuwenswarm-prompt-skill
- D-20261119-1107-codex-python-harness
- D-20261109-1633-corsi-harness-simplification
- D-20261123-1634-miniagent-harness
files: []
---

# Agent 与 Benchmark 接入公共底座

Harness 把可版本化资源和后端运行能力交给框架。Target 执行一个候选，Worker 为 Diagnose 或 Optimize 提供模型查询、编辑或连续会话，Benchmark 独立准备任务和判分。三个角色由配方组合，模型、运行环境和权限分别绑定。 [接入契约](../../../specs/corsi/S_15_agent-components.md)

[Harness 公共注册与资源交接](../../../specs/corsi/S_15_agent-components.md#harness-公共注册与资源交接) · [连续会话与 Driver](../../../specs/corsi/S_15_agent-components.md#显式连续会话与-driver) · [领域反馈消费](../../../specs/corsi/S_17_cannbench-product-tuning.md#显式公开诊断反馈)

## 发现、准备与资源声明

Harness 注册项声明支持的角色、资源清单、profile、环境与候选校验钩子。Experiment 的 Target 由 agent.backend 选择，Worker 可依据方法和独立配置选择。准备过程检验 profile 是否支持演进，物化种子资源，冻结组件声明和 Scope，再生成 Target/Worker 绑定。Prompt、Skill、工具、运行代码与配置可组成同一快照，编辑范围还须满足后端保护路径和方法的资源需求。隐藏资源随快照恢复，展示资源清单本身不授予写权限。 [Harness 注册](../../../../../src/corsi/agents/registry.py) · [装配](../../../../../src/corsi/run/harness.py) · [资源策略](../../../../../src/corsi/run/evolution.py)

目标资源的校验由 Harness 注册项声明 `resource_validator`。装配将已解析的引用交给编辑算子。组合 Filter 的校验器参与裁决，因此它的实现身份一同冻结，恢复时可识别改动。原生 Worker 交回可核对的回执，适配器检查执行完成、失败和用量，再经候选工作区交付文件。 [Harness 与 Worker 契约](../../../specs/corsi/S_15_agent-components.md#harness-公共注册与资源交接)

Benchmark 以公开名称或明确类型注册，准备数据、公开任务和评分协议。能注册一个 Harness 与一个 Benchmark 只说明各自具备独立入口；角色、工具、输入、评分和运行环境需在选定组合验证。Benchmark 的数据与评分链见评估设计。 [Benchmark 注册](../../../../../src/corsi/adapters/benchmarks/registry.py) · [评估设计](../../proposals/D-20261105-1420-evaluation-engine/design.md)

## 一次 Target 执行与一次 Worker 编辑

SearchQA 的 MiniAgent Target 从归档取候选、物化到调用目录，由 Broker 或受管任务入口把候选与公开题面交给 MiniAgent。Task 工作目录独立于候选资源。回执中的输出、轨迹、用量和失败事实返回评估器，再由 Benchmark 判分。

Optimize 通过受管上下文取得当前候选的编辑区与允许的训练证据，按绑定选择 Worker。Worker 接管后端启动、会话、工作区和回执，Optimize 解释修改意图并产出候选。框架重算 Diff、校验 Scope 并提交。连续会话中的同一调用重连归 Worker，重新制定修改任务归 Optimize，平台重启后决定是否重派归内核。 [Target 适配](../../../../../src/corsi/adapters/targets/harness/agent.py) · [Worker](../../../../../src/corsi/adapters/workers) · [MiniAgent 专属设计](../../proposals/D-20261123-1634-miniagent-harness/design.md) · [受管底座](../D-20261105-1420-kernel-runtime/design.md)

## 后端专有能力

| 后端 | 资源与环境边界 |
| --- | --- |
| MiniAgent | 内置种子、资源清单及 profile 驱动物化。文本和工具配置分别绑定；隔离 Worker 使用固定自身资源并编辑受限候选。 |
| JiuwenSwarm | 注册环境准备及加载检查，Target 走原生 Task 与 SSE。文本 profile 核验有效提示，可信 rail 与 SDK 输入守卫约束注入；资源 profile 允许按 YAML 选择系统指令与原生 Skill，候选加载必须体现有效资源与归档身份。原生轮数、物理请求限制、截止时间、失败和缺计量各按实际后端通路记录。 |
| Codex | 通过独立 Python Harness Target 注册，使用 Responses API 和受管候选资源。注册项声明指令路径、候选校验和资源守卫；作为候选编辑器的 Codex 调用由独立 Worker 绑定选择。 |

[JiuwenSwarm 实现](../../../../../src/corsi/agents/jiuwenswarm) · [Codex 实现](../../../../../src/corsi/agents/codex) · [Harness 接入规范](../../../../../src/corsi/agents/AGENTS.md)

新增正式 Harness 时同时登记支持角色、依赖与资源检查，更新安装包资源清单，并从公开名称做仓外准备和调用验证。真实组合力求复用基准协议，模型、工具或有效提示变化时记录新运行条件。

采用角色分离可让相同 Task/Benchmark 服务不同后端，也允许同一候选用不同 Worker 修改，代价是每种组合要验证环境和能力。验收从注册入口准备指定 profile，用离线替身各走一次 Target 和已声明的 Worker，检查实际加载资源、作用域、失败分类、计量和结束证据。

## 历史决定与评审

各项决定的评审记录见下列原设计。

- 组件资源声明、权限及候选交接。[Benchmark 多资源演进接入方案](../../archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)
- 原生 Task/SSE、用量、Worker 和输入身份。[JiuwenSwarm 接入统一 Benchmark 实验流程设计方案](../../archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md)
- 文本 profile、可信 rail、提示词审计。[JiuwenSwarm 文本基准配置对齐与有效提示守卫](../../archive/D-20261117-2059-corsi-jiuwenswarm-text-profile/design.md)
- 系统指令、原生 Skill 资源与身份。[Jiuwen原生资源的YAML范围配置与演进](../../archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md)
- Responses、版本化资源及 Target 接入。[Codex Python Harness 扩展接入](../../archive/D-20261119-1107-codex-python-harness/design.md)
- 保留接入收敛的历史归并。[C 分工 Harness 与 Benchmark 接入收敛](../../archive/D-20261109-1633-corsi-harness-simplification/design.md)

<details>
<summary>原方案正文、取舍与历次评审</summary>

**接入层将 Harness 资源、Target 执行、Worker 能力和 Benchmark 评分装配到同一套 Recipe/Runner。** 本文集中说明组件职责、注册、准备与装配，以及能力交接。后续注册收敛的当前结论已并入第 1–4 节；历史原文、清理边界和批准记录归档在 [接入收敛记录](../../archive/D-20261109-1633-corsi-harness-simplification/design.md)。现行组件、校验和命令契约分别见 [S_15](../../../specs/corsi/S_15_agent-components.md)、[S_11](../../../specs/corsi/S_11_recipe-assembly.md) 与 [S_12](../../../specs/corsi/S_12_unified-cli.md)。

## 1 范围与维护位置

接入层复用公共快照、Surface、评估、计量、受管执行与恢复，不另建演进循环。miniagent 和可选 JiuwenSwarm 使用相同的角色接口；具体模型、文件权限和任务类型由所选组件及冻结配置确定，注册名称本身不代表组合已经验证。

本文维护共享接入方案。AIME、SearchQA 的最初来源和选择理由保留在第 5 节；后续 QA 数据方案见 [QA 扩展](../../archive/D-20261109-0949-corsi-qa-benchmarks/design.md)，资源权限扩展见[多资源演进](../../archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)，单题恢复见[评估恢复](../../archive/D-20261109-1449-corsi-evaluation-recovery/design.md)。这些独立方案不重复定义组件注册和公共装配。

## 2 组件职责与注册

Harness 与 Benchmark 分别登记，Experiment 从注册信息选择受支持组合。选择不兼容时，在数据下载和模型调用前拒绝。采用显式可信导入路径，不增加动态插件发现系统或新的框架容器。

| 对象 | 提供内容 | 交接位置 |
| --- | --- | --- |
| Harness 注册 `agents/registry.py` | 资源准备、正式 Target、任务执行器、Worker、环境检查/准备、支持的任务类型 | Experiment 选择与资源准备 |
| Benchmark 注册 `benchmarks/registry.py` | 数据准备模块、入口参数、评分器、来源/协议、默认配置与任务类型 | 固定任务、公开输入和私有评分产物 |
| Target | 物化指定快照、执行公开任务、保存输出/轨迹/用量 | Evaluator 的执行与判分链路 |
| Worker 适配 | 读取允许的父本及 Train 反馈，通过候选能力提交实际修改 | Diagnose/Mutate 与公共计量 |
| 公共装配 | 校验、绑定实现和运行信息、准备后进入 Kernel | 原六步循环、快照、Archive 与恢复 |

YAML 校验、工厂、场景准备和 CLI 从注册表取得已接入名称。注册复用既有准备协议；新增数据来源或资源布局超出该协议时，仍需完成对应准备和装配，不能只增加名称就宣称接入完成。

## 3 准备、执行与能力交接

### 3.1 配置校验与正式准备

Experiment YAML 声明 agent、benchmark、loop、evaluation、operators 和资源选择，展开继承并保留来源摘要。`agent plan` 只解析计划；正式准备先生成内存 Recipe，通过统一校验与环境预检，再写目标数据、准备 Harness 资源并组装 Recipe。准备不经过合成 smoke 中间层，合成场景只用于测试。顺序和失败证据沿用 S_11/S_12。

正式入口使用 `experiment prepare/run/evaluate`，核心 `init/run/eval/report` 继续可用。准备保存展开配置、来源摘要及 Recipe，凭据只保留环境变量名。miniagent 随主环境交付；JiuwenSwarm 使用受管的固定源码、哈希依赖锁与独立解释器。wheel 包含必要资源与来源清单，安装后离开源码目录也应能检查和准备。

### 3.2 Target 与评分隔离

Target 通过运行信息取得 run_id 与指定快照，每次执行物化该快照并建立独立任务目录。miniagent 的初始运行资源先装配再捕获，候选资源不能被宿主默认资源覆盖；JiuwenSwarm 的固定执行器作为外部依赖核验。候选配置及允许资源随快照记录身份。

Target 只接收 `task.public_input`。Benchmark 准备时固定内容身份与划分，将答案和评分资料保存为私有产物。轨迹、答案、错误及可见用量在临时目录清理前保存到 Archive，返回可序列化结果和引用。有限恢复、失败计分及完整性沿用 S_05 和所选 Target 的显式契约，Sealed 不进入优化反馈。

### 3.3 Worker 文件能力、计量与结束

Diagnose 读取父本可见文件和公开 Train 反馈，返回 DiagnosisReport；Mutate 从 Surface/CandidateWorkspace 构造可见暂存副本，再通过受限能力写回。实际可编辑路径由冻结权限声明确定，Observable 或 Protected 的变化被拒绝。失败候选丢弃，实际 Diff 与晋升由公共底座判定。

原生 Worker 经 `worker.client` 和 `corsi.external-agent.v1` 绑定运行、尝试、阶段及执行身份。调用前保存开始凭据，完成后交付可观察用量；恢复仅补保存或读取已有事实，已完成请求不重发。未知用量、正式预算和 Target 的 `requires_usage` 分别按 S_06/S_15 处理，不把历史严格场景策略推广为所有模型调用的规则。受管执行按 S_10 确认所属进程和子范围结束后，才允许清理或安全重试。

## 4 取舍与验收

选用薄适配层复用原生执行边界。仅把旧返回元组改为新类型，无法完成快照、账本和权限交接；直接替换 JiuwenSwarm 上游依赖也会引入未经验证的变化。因此组件协议、固定依赖和环境检查分别明确，由公共框架承担执行监督及正式状态。旧入口的移除范围与用户说明的收敛理由见第 5.5 节。

验收沿实际使用链路检查，执行证据保存在 feature 和既有开发记录，不回填本设计：

- 测试 Harness/Benchmark 的登记项可被发现、校验并装配；支持的组合进入公共执行，不兼容组合在资源准备前失败。
- 正式准备直接生成所选数据与资源，不读取 smoke 任务或携带测试资料；安装 wheel 后入口仍可用。
- 指定快照的实际修改影响 Target 输入；只有授权文件变化，Train 与私有 Gate/Sealed 资料保持隔离。
- 失败、取消、超时和用量缺失保留已知消耗与原状态；恢复不重复请求、计量或晋升。
- 监督进程结束后所属子范围已终止；Windows 离线测试与受支持平台正式运行分别报告。真实冒烟仅证明接入行为，不证明优化收益。

## 5 初始方案与场景决定的历史依据

本节保留 2026-11-06 的来源、参数与确认。当时的 Prompt-only 权限、smoke/pilot/full 样例、agent prepare 和严格账单策略属于原方案，不能作为当前默认值。当前接入组织见第 1–4 节；后续调整分别由 S_15、S_12、S_06 及其关联设计说明。

### 5.1 2026-11-06 接入基线与首轮范围

源码基线为 `51e43bd`，已检查 frozen 接口、Kernel 装配/执行、Evaluator、计量、权限及原生 Target/Worker；未逐项复查全部底座实现和测试。当时工作区分支领先本地跟踪引用 9 提交，但未 fetch，不据此判断远端状态。首轮目标是 miniagent 完成根快照基线、Train、Diagnose、Mutate、Guardrail、Gate 和 Archive，随后接入 JiuwenSwarm。

首轮仅允许已有 `prompts/system.md` 内容变化，暂保留两个独立单轮入口直到正式路径取得等价证据；不做 Team/Swarm、不升级上游，也未宣称多代、回滚或最终盲测已经验收。原接口差距如下，表内描述均属于该基线：

| 边界 | 已存在的正式行为 | 接入差距及责任 |
| --- | --- | --- |
| Target | execute(snapshot_id, task, *, timeout)，支持 normalize_config/from_runtime | C 增加正式包装，复用旧 run_task；不能将目录路径当快照身份 |
| Snapshot | NumericalSolver 示范 load/materialize，Archive 持久化输出 | C 将完整 Agent 运行资源纳入初始快照，候选覆盖后不得被默认资源覆盖 |
| Worker | Diagnose 接收 SurfaceView 和 Train 投影；Mutate 使用 CandidateWorkspace | C 仅从能力读取可见文件，暂存编辑后经能力写回；不能向 Worker 暴露完整快照目录 |
| Target 计量 | Evaluator 消费 token_usage，默认汇总，可携带 provider/model/normalization/scope_id | C 映射外部用量；错误、取消和恢复不能抹去已观察计数 |
| Worker 计量 | build_model 创建 BoundModel，阶段后 collect_usage 收集执行目录 usage 事实 | 原生 Agent 不能直接使用当前模型能力。A/B 需确认外部执行能力或受管账单报告能力，C 不自行向执行私有目录写伪装事实 |
| 晋升策略 | 公共 S_06 允许不报告外部用量；Kernel 无通用未知账单拒绝规则 | C 场景需严格策略；缺失/矛盾用量不得晋升。A/B 确认策略执行位置及 Worker 失败账单恢复 |
| 平台 | assembly 直接 import fcntl；ProcessExecutor 拒绝非 POSIX | A/B 明确支持环境或实现 Windows 执行器；C 不绕开正式监督进程来制造通过 |

当前 WSL 清单仅观察到 docker-desktop，尚无可用通用 Linux 项目环境的证据。Python 环境仅确认两个解释器存在、miniagent Python 3.12.13 和 PyYAML 可导入，未重验依赖完整性。

### 5.2 2026-11-06 统一交付与授权

以 A 的 pyproject.toml/uv.lock 为主环境唯一依赖基线。miniagent 随包运行在主环境；JiuwenSwarm 作为可选原生后端，项目管理其固定源码、带哈希的 Linux/Python 3.12 依赖锁和独立解释器。新增能力进入同一个 corsi CLI：agent check 无模型调用检查环境，agent setup 显式构建可选后端，agent prepare 装配可搬迁的正式场景；init/run/eval/report 仍由原内核执行。

场景种子、Train/Gate 数据、外部来源清单、环境锁和 A 的项目声明进入 wheel 资源。准备逻辑进入 corsi.scenarios，旧 scripts 入口只做代理；脱离源码目录安装 wheel 后也必须可检查和准备。准备输出复制 Train/Gate 文件，配方使用相对资源路径，不读取未配置的 Sealed。环境元数据记录来源和锁摘要；复用前检查版本、源码和依赖一致性，不默认同步旧 .venv，不将解释器符号链接解引用。

交付提供固定基础镜像的 framework / jiuwenswarm 构建目标；后者保留两个隔离环境。凭据只在运行时注入。参考本地 RSI/code/FlashRSI/scripts/run_experiment.py 的环境指纹和准备检查，以及 RSI/code/RSIHub/containers/candidate-worker/Dockerfile 与 setup_terminal_bench.sh 的锁定依赖及显式环境检查；不复制其演进内核或引入 Harbor 依赖。验收覆盖新目录构建、安装 wheel 后离开源码运行、无模型检查、环境复用不改动、配置错误拒绝和正式 Runner 回归。

2026-11-06：用户明确回复“确认”，批准本方案。当时先实施正式 Target、Benchmark 和候选桥，并将外部 Worker 计量及执行平台等公共契约缺口交接；不在 C 内实现第二套内核或私自移植 Windows Runner。

2026-11-06：用户进一步要求“继续检视和修改，直到……C 部分的接入已经完成”，授权沿原目标继续关闭接入缺口。细化原方案的计量和严格准入条款：复用 ModelCalls/client 扩展路径承载原生 Agent，按 Target 选择严格完整性条件，补齐跨进程组清理；不引入第二套 RSI 内核，不扩展优化文件范围，正式 Runner 继续要求 POSIX。执行证据和具体修复过程只维护在 C 开发记录。

2026-11-06：用户明确要求以 A 的环境和代码为基线整合 C，并授权方案自行决定；以上统一交付补充属于该授权范围，继续实施，不另设方案确认门槛。用户指定以 RSI/code 中已克隆的 FlashRSI、RSIHub 源码为参考。


### 5.3 2026-11-06 AIME 场景决定

用户要求开始 Agent 接入与 Harness 场景，不再保留旧 demo 功能，确认先做公开推理/数学基准，并进一步指定 benchmark 也参考本地 FlashRSI/RSIHub 所用对象，明确不用 GSM8K。本续案替代先前 GSM8K 提议，使用既有“方案自行决定”授权。

基准选 FlashRSI 已实现的 AIME2025/2026，同一 math-ai revision，同一 final_integer_v1 评分协议。Train 从 2025 公开题池选择，Gate/Sealed 从 2026 公开题池互斥选择，先检查完整题池内容重叠。RSIHub 的主要实证对象是 Terminal-Bench 2、Tau³ Banking，本次参考其 src/evolve/splits.py 内容身份、recipes/ahe/evolve.yaml 的 expose_gate_data=false、晋升与最终留出边界，不伪称其有 AIME 适配器。

默认 8/4/4、seed=42、3 次候选尝试、1 repetition；Target 输出上限 16384、Worker 2048，总截止 4 小时、1000000 Token 软预算。小规模实验不等于完整官方 test 成绩，公开题目也不构成模型未知的新题盲测。数据与答案不进入 Harness 快照；只允许已有 prompts/system.md 演进，受保护 Target 配置不开放文件/shell 工具。miniagent 先实跑，可选 JiuwenSwarm 用同一 Benchmark/契约。

增加固定源下载/离线缓存、成员与内容校验、独立 AIME Benchmark。默认 agent prepare 准备 AIME，smoke 仅显式用于离线诊断。演进、Sealed eval 与报告仍经公共内核，不另设演进调度器。中性种子不故意损坏；Gate 保持严格质量提升、保留率和 Token 比约束。移除 demo.py 及日常文档的旧入口，不为兼容 demo 附加逻辑。

验收：拆分可复现且互斥，原始数据、成员、答案漂移拒绝；评分协议对照本地 FlashRSI；标准答案只留评分侧，Worker 仅看 Train；三次尝试记录真实差异，拒绝不改变已晋升父本；演进结束后才可 Sealed，复用评估 ID 与终态恢复不新增模型请求。生命周期用受控模型覆盖“晋升后两次拒绝”，真实模型实验另报，不保证正向收益。当前不开放任意 Harness 代码或 shell，启用前须另补执行隔离。


补充正式闭环命令：增加显式 `corsi run --audit-final`，只在公共 run 以 attempt_limit 结束且有 selected_version 后调用现有 RunSession.audit(selected_version)，固定使用内核保留的 sealed-audit ID；不另设选择/晋升策略。未完成演进时不调用留出，未配置或预算不足导致 audit 未完成时返回非零。JSON 附 final_audit，并从公开 read_report 刷新累计 usage，重复调用恢复原终态和同一 audit，不重复模型请求。默认不带此选项的 run 保持原行为；eval 仍用于显式独立操作。用真实 native Agent + 本地 HTTP 的公共 CLI 测试验证。


### 5.4 2026-11-06 SearchQA 与 YAML 决定

用户要求继续使用 miniagent 运行 SearchQA，并明确“组合”指像 FlashRSI 一样用 YAML 统一管理，不要求额外实验套件调度器。本续案沿用已授权的自主方案范围，实际实施仍只续写 C 开发记录，不修改用户新增的 demos/demo4_agent_harness_opt 文档。

采用本地 FlashRSI SearchQA/SkillOpt 实验固定的 EvoOS 2,000 题导出（revision 2e2d97feb4a3394fd577017024e6d9f3176e9fbc），直接读原始 JSONL，完整保留上下文、答案别名、原 400/200/1400 划分，不增加 Parquet/datasets 依赖。抽样使用与 FlashRSI 实验相同的 sorted(random.Random(seed).sample(indices,count))，不混池重分。先核验全池 ID/问题重复与源摘要，再抽样。来源授权声明随原 README 保留，不重新赋予标准许可证。

评分显式区分 skillopt_hard_f1（最后 answer 标签/最后非空行、上游 ASCII SQuAD 规则）与 text_em_f1（Lite NFKC/Unicode 规则），协议进入数据和评测身份。correct 作为 AgentGate 的主指标别名，同时保存原协议命名的诊断指标及实际 Target tokens；不混称两种成绩。共享私有答案/执行完整性校验，通过评分扩展点复用现有 Evaluator。

新增 experiments/ 下的声明文件与单继承 extends，统一管理 agent、benchmark、loop、evaluation、operators 和 system_prompt。允许相对路径、深度/循环检测、重复键和未知字段拒绝；算子 selector 改变时替换绑定，config-only 可合并。禁止明文凭据；只保存环境变量引用。agent plan --config FILE 在无下载、无模型条件下展开并检查配置结构；prepare --config FILE 输出独立展开的 resolved-experiment.yaml、resolved-experiment.json（来源摘要）与正式 recipe.yaml。组件专用参数和实际环境/数据校验在 prepare/init 完成，只有 recipe 进入原有 init/run/audit/report，解析层不另写 RSI 调度内核。CLI 配置文件与 backend/scenario 等覆盖选项互斥，避免隐式优先级。

提供 SearchQA smoke 4/4/8、pilot 40/40/100、full 400/200/1400，以及同一配置机制的 AIME 示例；初次验证跑 smoke，再运行明确预算的 pilot（1 次候选、每次 Train rollout 最多8题），full 仅提供配置不自动消耗。miniagent Target 不开放文件/shell，Worker 仍只改已有 system Prompt。与 FlashRSI 按题容器/网络隔离的执行条件不同，不声称原生复现或完整 SkillOpt 算法比较。

验收包括：原始上下文/别名与固定划分不变、两套评分对照、YAML 继承/严格验证/来源摘要、不同配置产生不同正式身份、Benchmark 与 Agent 可独立替换、真实 SearchQA 运行及最终留出、恢复无新增调用、失败和未知用量仍阻断晋升。每个 YAML 选择一个明确 benchmark，不实现含义未定义的跨基准均分或联合 Gate。

### 5.5 2026-11-09 接入收敛与历史归并

[D-20261109-1633-corsi-harness-simplification](../../archive/D-20261109-1633-corsi-harness-simplification/design.md) 保存当时的完整方案、清理范围、取舍、验收计划与批准信息。其结论是集中 Harness/Benchmark 注册、直接准备正式资源并统一用户入口；公共内核、评分、历史实验及总体规划继续保留。当前方案由第 1–4 节承接，历史清理边界以归档原文为准。

### 5.6 2026-11-16 文档归并

旧设计以原标识归档，本文通过 `supersedes` 承接当前维护，归档文件以 `superseded-by` 回指本文。归并不追溯改变双方作者、评审和批准信息，也不表示新增实现验收。

</details>
