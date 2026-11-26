---
id: D-20261125-1721-jiuwenswarm-harness-unification
title: JiuwenSwarm 统一 Harness 接入设计
slug: jiuwenswarm-harness-unification
type: D
status: in-development
stage: active
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
approved-date: 2026-11-25
created: 2026-11-25
updated: 2026-11-25
domain: harness
modules:
  - src/corsi/agents
  - src/corsi/adapters/workers
  - src/corsi/adapters/targets/harness
  - src/corsi/run
  - src/corsi/substrate/sandbox
files:
  - src/corsi/agents/registry.py
  - src/corsi/agents/jiuwenswarm/runner.py
  - src/corsi/agents/jiuwenswarm/container_entry.py
  - src/corsi/agents/jiuwenswarm/environment.py
  - src/corsi/agents/jiuwenswarm/runtime/entry.py
  - src/corsi/adapters/workers/jiuwenswarm.py
  - src/corsi/adapters/workers/broker.py
  - src/corsi/adapters/targets/harness/broker.py
  - src/corsi/run/harness.py
tags: [harness, jiuwenswarm, broker, source-evolution]
scope: 统一固定内核 Target、Broker Worker、源码 Target 和兼容恢复契约；设计确认后实施。
related:
  - D-20261125-1040-official-harness-integration
  - D-20261125-1024-harness-core-source-evolution
---

# JiuwenSwarm 统一 Harness 接入设计

## 1. 定位与决策归属

基线是 CO-RSI 提交 e43b35d9。用户要求将 JiuwenSwarm 与 Codex、DSH、Pi、Claude 的接入方式统一，并明确要求先设计、确认后实现。本文定义目标契约和验收，不表示实现或验证已经完成。

本设计补充 D-20261125-1040 的 JiuwenSwarm 接入，落实 D-20261125-1024 中与受限源码执行有关的机制。后者的可行性研究、跨仓扩展及收益实验仍保留；本次不修改其用户未提交正文，不宣告整体替代。当前有效行为以 S_15_agent-components、S_11_recipe-assembly、S_12_unified-cli 和代码为准。

## 2. 问题、目标与范围

目前 JiuwenSwarm 已在公共 Harness 注册表中提供 Target、Worker、资源和独立环境入口，Target 也能通过 Broker 执行。差异集中在 Worker：现有 JiuwenSwarmWorker 直接调用原生适配器并使用 edit_existing；四种新后端通过 BrokerWorker、edit_scoped 和 Task 工作区回传修改。Jiuwen Task 当前明确拒绝 enable_file_tools=True，且不接受 worker_operation，不能只设置 broker_worker=True 就认为已经支持。

固定环境校验还要求 Swarm/Core 为固定源码，运行时从相邻目录定位 Core。它有助于固定内核复现，却不能直接执行可变源码候选。新后端已将固定内核与源码 Target 分开。

| 场景 | 目标 |
| --- | --- |
| 选择 jiuwenswarm 执行任务 | 保留固定内核与候选 prompt/skill/config 的真实加载行为 |
| 新运行选择 JiuwenSwarm Worker | 通过 Broker 执行 ask/edit，凭据和模型流量由可信网关管理 |
| 选择 jiuwenswarm-source | 显式准备后执行不可变源码产物，候选不能污染固定环境 |
| 恢复旧 Recipe 或连续会话 | 沿用冻结实现、原执行方式和身份，不因升级自动切换 |
| 检查与安装 | 公共 plan/check/setup、Hello World 和仓外 wheel 可使用对应能力 |

包含能力声明、运行装配、Worker 权限与回写、版本身份、源码产物、失败恢复、自检与文档。保留 JiuwenSwarm 原生资源布局、qa_text_v1/qa_skill_v1 和原生 Process CLI。不会为了统一改名为 AGENTS.md，也不修改 Diagnose、Benchmark 评分或 Gate 策略。用户已有 evidence、doctor 代码与测试作为独立工作保留。

## 3. 总体方案与取舍

| 注册名 | Target | Worker | 准备方式 |
| --- | --- | --- | --- |
| jiuwenswarm | 固定内核，演进外围资源 | 新配方可选择 Broker Worker | 固定发行来源、锁与 Task 镜像 |
| jiuwenswarm-source | 候选源码，Target 专用 | 不提供 | 显式 agent setup，仓外私有环境 |
| 旧冻结 Worker 组件路径 | 保持原用途 | 保持原独立进程实现 | 原受管环境 |

固定内核与源码 Target 分注册名，复用新后端的角色划分。固定 JiuwenSwarm 当前通过 sources.json 和 requirements-linux-py312.lock 固定多个仓库，继续以该清单作为版本权威；没有独立发布包时不虚构 SDK 或版本号。新增 runtime_identity 应由可信准备阶段派生，包含来源清单摘要、依赖锁摘要、Python/平台、适配器/profile 身份和镜像身份；Target 与 Worker 在冻结时记录，Task 核对后才调用模型。

不将现有 JiuwenSwarmWorker 原地改成 BrokerWorker：旧 Recipe 中的模块、类名和构造参数必须继续解释。现有 NativeAgentClient 在执行时通过 create_worker 查询 Harness 注册表，没有直接冻结 Worker 类，因此仅保留旧类不足以保证兼容。拟新增 JiuwenSwarmBrokerWorker，注册表声明其能力；创建工厂根据已解析并冻结的执行方式选择新旧类。新 Experiment 准备阶段显式写入 worker_execution=broker|process，历史 NativeAgentClient 配置缺少此字段时按 process 解释。公开 agent.worker.execution 在准备阶段转换成内部字段，内部字段不得直接透传上游构造器。broker_worker 表示后端支持 Broker Worker，不能再被误用为每个已装配 Worker 的实际执行方式；校验应消费本次解析出的 Worker 能力。

源码候选采用固定基线与受限覆盖层。先支持 Swarm 单仓，Core 与其他依赖保持固定；跨仓核心修改沿用原研究方案另行扩展。全仓与依赖同时可编辑会扩大身份和构建闭包，本次不采用。

## 4. 执行、权限与资源职责

```mermaid
flowchart LR
  C[配置与固定来源] --> P[准备并冻结 Recipe]
  P --> W[Broker Worker ask/edit]
  W --> S[Scope 核对并提交候选]
  S --> T[公共 AgentTarget]
  T --> B[Broker 与可信模型网关]
  B --> J[Jiuwen Task 原生入口]
  J --> A[答案 轨迹 用量与身份]
  A --> E[Benchmark 评分与归档]
  S --> R[源码 Target 准备与校验产物]
  R --> B
```

### 4.1 固定 Target 与 Broker Worker

Target 保留文件工具、Skill 读取、profile 及历史 skills: [] 的现有选择语义。Worker ask/edit 使用独立可信 Worker 模板，不读取或执行候选的 agent.yaml、Skill 和插件作为自身配置。edit 的候选文件仅作为工作区数据传入。

Task 入口按 worker_operation 明确分支：缺省为 Target；ask 不授权写回；edit 只在 /tmp/task/workspace 工作。可信 Worker 模板启用原生读写工具并支持创建、修改、删除受 Scope 授权的文件；如果上游原生工具不能满足某项操作，必须在入口明确拒绝并报告能力，不能伪装通用编辑成功。首版不授权 shell、委派或候选自定义工具。

复用 BrokerWorker 和 edit_scoped 的工作区传输、最终差异核对与写回。Task 内工具约束是第一层，宿主 ScopeGuard 和最终差异校验继续强制执行；链接、路径穿越及越界修改拒绝，失败、取消或验证失败不写回。模型凭据不进入候选和工具工作区，网关负责物理调用上限和用量审计。Worker 最大轮数与网关 max_calls 分别解释，不能用参数改名掩盖预算变化。

Target/Worker 使用各自冻结的 profile 和环境身份，不把 Target 的 qa_text_v1 单轮限制继承给通用 Worker。Jiuwen AHE 目前指定 MiniAgent editor 的规则暂时保留，普通 Worker 接入统一不能隐式改变优化方法。

### 4.2 源码 Target

拟新增 agents/jiuwenswarm/source/，将准备、资源清单、产物打包和 Task 执行集中在该实现下。source_environment 与 source_build_identity 沿用现有源码后端的配置语义；setup 才获取源码与依赖，普通 plan 不下载、不安装，缺失环境给出明确错误。

产物由可信固定基线加候选覆盖构成。源码模式资源声明单独维护 code 类别；外围资源仍可读，首版默认固定。首个可编辑文件拟选 sources/jiuwenswarm/jiuwenswarm/channels/process_cli/machine_entry.py：当前 runtime/entry.py 明确导入该入口。开发首步须以锁定提交验证文件存在和任务可达性，定义仅改变可观察轨迹、保持输出协议的标记验证；若不可达，返回设计修订，不自行扩成全仓。入口模块演进仅证明该模块生效，不宣称已覆盖 DeepAgent 或 ContextEngine 核心。

固定基线和 Core 由可信环境提供。产物含运行所需 Swarm 文件和候选覆盖，固定依赖来自锁定镜像；不能只记录本机可变目录。运行时显式绑定 Swarm 和 Core 根，检查 jiuwenswarm 与 openjiuwen 相关包实际导入来源，覆盖启动与执行后的延迟导入；发现落回固定 Swarm 或宿主包时失败。

Python 首版不要求新增编译器，但离线产物准备必须进入任务剩余时间。产物 key 包含完整有效源码摘要、依赖锁、Python/平台、镜像、打包逻辑和适配器身份。共享源码产物校验/挂载可复用 source_artifact.py 的通用部分；Node 构建逻辑 node_source.py 不直接用于 Python。

候选只能修改声明文件，不能改构建脚本、锁、凭据、评分器或来源回执。Broker 从 CORSI_JIUWENSWARM_SOURCE_ARTIFACTS 指定可信根读取并校验，Task 只读挂载、再次核验，再解包到任务私有目录；包路径穿越、链接逃逸和共享环境写入均拒绝。

## 5. 一致性、失败与恢复

内核继续管理逻辑调用 key 和已提交步骤复用，Worker 不自行重新派发已提交调用。Broker 使用原执行身份完成超时、取消和用量结算；取消传播前清理任务，保留已知用量，无法确认用量时标记未知。

源码产物在每个 key 上串行发布：私有临时目录完成打包与摘要校验，先发布不可变产物，后原子发布回执。恢复可核验并完成无回执的完整产物发布；同 key 内容冲突必须失败。已有可信回执但产物缺失或损坏时停止，不静默重建替换。不同 key 可并行，不能互相改基线、缓存或已发布产物。

固定环境变化、profile 不一致、Task 镜像缺能力在模型调用前拒绝。构建/导入/协议错误与评分失败分开归档。Worker 只有成功执行、差异验证通过后才回写；回写原子性沿用并核对 staging 现有保证，不额外承诺跨文件系统事务。

## 6. 兼容与实施顺序

旧 Recipe 的 NativeAgentClient 缺少 worker_execution 时固定选择旧 process Worker；直接引用旧 Worker 类的 Recipe 保持原模块路径。原 Target、来源与 profile 身份继续检查；不重写历史 input，不切换稳定 key。旧冻结身份若无法在新版本解释，明确要求用原版本/镜像恢复，不能绕过校验。连续会话驱动保留现有会话协议与实现身份，本次不强制转为无状态 BrokerWorker。

新 Experiment 默认装配 Broker Worker，提供显式本地兼容执行选项；新模式缺少 Broker 镜像时在准备阶段给出错误，提示配置或显式选择本地模式，不自动降级。最终公开选项拟为 agent.worker.execution: broker|process，仅适用于 JiuwenSwarm；旧 Experiment 没有此字段时，新准备使用 broker 并显式冻结；已冻结的历史 Recipe 没有内部 worker_execution 时继续使用 process，不能以当前注册表默认值推断。配置解析、Doctor 和实际执行必须使用同一解析结果。

| 单元 | 修改位置 | 完成条件 |
| --- | --- | --- |
| I-01 身份与配置 | agents/registry、jiuwenswarm 环境与 normalize、run/harness、experiment、Doctor | 新旧入口解析明确，评测不实例化 Worker，身份先冻结后校验 |
| I-02 Worker | workers/jiuwenswarm、新 Broker 类、Task 入口、工作区回传 | ask/edit、越界、取消、用量和旧 Worker 行为分别验证 |
| I-03 源码 | agents/jiuwenswarm/source、runtime、Broker 产物能力 | 候选实际加载，基线隔离，产物并发与恢复成立 |
| I-04 交付 | Hello World 配方、Compose、支持清单、安装文档、pyproject | 仓外入口可加载，镜像运行证据与离线测试分开记录 |

开发维护 S_15 的角色/资源/运行身份和失败契约，S_11 的装配与兼容，S_12 的 setup/check 与恢复说明；按实际变化更新模块 AGENTS。实施与验证统一记录在关联 F 文档，不回填到本设计。用户的 Diagnose/doctor 修复保持独立，不纳入本特性提交；需要改同文件时保留原差异并在 F 中说明组合验证范围。

## 7. 验证设计与通过条件

| ID | 场景与入口 | 通过条件与环境 |
| --- | --- | --- |
| V-01 | 五后端公共配置和 Harness 选择 | 正确 Target/Worker/执行方式，源码注册无 Worker；离线装配与回归 |
| V-02 | Broker Worker 真实读写标记文件 | 原生工具执行，允许的增改删按 Scope 回写；ask 无写回；Linux x86_64/Python 3.12、真实 Jiuwen 环境、Docker、本地模型替身 |
| V-03 | 恶意候选、越界路径、链接、工具失败 | 不加载候选为 Worker 配置，失败无回写；离线注入及原生工具验证 |
| V-04 | 固定 Target 的两个 prompt/Skill 快照及旧空 Skill | 上游请求区分候选，Skill 读取证据可见，旧零注册不改变；原生 Target 与 Broker |
| V-05 | 模型调用中取消/超时/断连 | 控制时序触发故障，容器清理、已知/未知用量正确，原工作区无写回；Broker 集成 |
| V-06 | 源码 A/B/A 与错误导入来源 | 原生入口确实加载对应文件，标记变化后恢复；任何宿主 fallback 明确失败；真实进程和容器 |
| V-07 | 同 key 并发、发布前后崩溃、回执缺失/损坏 | 注入发布边界故障，重复准备得到同一合法产物，身份冲突和已登记损坏停止；离线可控并发及 Docker |
| V-08 | 旧 Recipe、本地 Worker、连续会话与已提交恢复 | 原实现/环境/会话及调用 key 沿用，不重复模型调用；既有 Worker、continuous_session 和 recovery 用例 |
| V-09 | Hello World 与 wheel 仓外安装 | builtin 配方、资源及准备入口可加载；本地模型替身完成实际任务与恢复；构建、安装和原生结果分别记录 |

定向测试包含 tests/run/test_harness_selection.py、tests/adapters/workers/jiuwenswarm/、tests/adapters/broker/test_jiuwenswarm_broker.py、tests/adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py、tests/agents/jiuwenswarm/、tests/integration/sandbox/test_jiuwenswarm_broker_native.py。新增源产物和 Worker 测试按行为归属维护。禁止运行格式化和静态检查。

## 8. 风险与设计限制

原生文件工具能否支持受限增删及全部 Scope 形态尚需真实后端验证，不能凭接口名称承诺。源码首个文件需要用锁定提交和真实调用验证；包来源审计与固定 QA profile 必须同时核对。Windows 控制端不能替代 Linux Task 原生验收；若环境不足，记录未验证项，不以 mock 通过宣称完整交付。五后端协议和预算参数仍有差异，统一的是角色、身份、受管执行和恢复契约。

## 9. 评审记录与交接

| 日期 | 确认方 | 主题 | 结论 |
| --- | --- | --- | --- |
| 2026-11-25 | 用户 | 进入设计阶段 | 明确要求先设计，确认后实现；不构成对本文方案的批准 |
| 2026-11-25 | 设计核对，未获用户批准 | Worker 动态注册查询与历史恢复 | 依据 NativeAgentClient → create_worker 调用链补充新配方显式冻结、旧配方缺字段按 process 解释；不得仅保留旧类后改注册表默认 |
| 2026-11-25 | 用户 | 统一接入设计确认 | 已明确确认按设计实现，批准本文方案并授权实施 |

用户于 2026-11-25 明确批准本文方案并授权实施，进入 jw-dev；实际实施与验证归档到关联 feature。

