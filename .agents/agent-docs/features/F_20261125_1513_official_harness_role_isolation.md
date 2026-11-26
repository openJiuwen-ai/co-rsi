---
id: F_20261125_1513_official_harness_role_isolation
type: F
title: 官方 Harness 的角色装配与原生容器 Worker
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-25'
updated: '2026-11-25'
status: in-development
designs:
- D-20261125-1522-official-harness-execution
modules:
- library/operators/optimize
- src/corsi/run
- src/corsi/adapters/workers
- src/corsi/substrate/sandbox
files:
- library/operators/optimize/agentic_mutator.py
- library/operators/optimize/ahe_miniagent_mutator.py
- library/operators/optimize/continuous_session_mutator.py
- library/recipes/continuous_session.yaml
- src/corsi/adapters/shared/worker_options.py
- src/corsi/adapters/workers/agentic/workspace.py
- src/corsi/adapters/workers/continuous_session/container.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/kernel/recipe.py
- src/corsi/cli.py
- src/corsi/compatibility.py
- src/corsi/doctor.py
- src/corsi/run/broker_environment.py
- src/corsi/run/experiment.py
- src/corsi/run/experiment_composition.py
- src/corsi/run/harness.py
- src/corsi/adapters/workers/native/container.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/execution/worker_model.py
- src/corsi/substrate/sandbox/agentic.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/substrate/sandbox/responses_gateway.py
- src/corsi/substrate/sandbox/session.py
- tests/integration/sandbox/test_sandbox_docker.py
- tests/integration/sandbox/test_experiment_broker.py
- tests/integration/sandbox/test_codex_sdk_broker.py
- tests/integration/experiments/test_native_container_methods.py
- tests/integration/experiments/test_jiuwenswarm_methods.py
- tests/integration/harness/test_continuous_session_native.py
- tests/integration/recovery/test_container_continuous_session.py
- tests/run/test_jiuwenswarm_methods.py
related:
- S_10_managed-execution
- S_11_recipe-assembly
- S_12_unified-cli
- S_15_agent-components
---

# 官方 Harness 的角色装配与原生容器 Worker

基线 `2271e317` 的 Component、AHE、GEPA、ACE 和 OPRO SearchQA 配方均能预览。五份原样配置通过 CLI 执行 `run --offline` 时均因宿主机无法读取 `/opt/corsi-backends/jiuwenswarm/backend.json` 退出。

AHE 已选用独立的 MiniAgent 编辑器。实验编译与资源准备沿用同一条件，根据 Target 镜像和实际 Worker 选择跳过 JiuwenSwarm 本机环境加载。镜像选择来自配置，路径前缀不参与判定。冻结迁移继续核对原 Target 配置。依赖同一宿主环境的原生 Worker 仍沿用已有装配。

按原设计会话裁决，旧 JiuwenSwarm AHE 实验中空参数的 EpochBatchSampler 占位改由完整 Train 采样器执行，同一旧声明中的等价固定 Gate 交给 AHE 编排器；对显式参数和其他 Gate 保留现有检查。原样 SearchQA YAML 的 32/16/32、seed 42、4 步、debugger 8 题和编辑器 30 轮、1200 秒保持。Doctor 用已归一化 Recipe 的固定算子核验路径执行组件检查。

现有外部编辑桥在导入前核对 Broker 回执的 run、execution、task 身份并拒绝文件与目录路径冲突。拒绝发生在清空工作区之前。

在 macOS 上，原样 AHE 的 Doctor 组件检查通过，正式 `run --offline` 进入凭据和题库缓存检查。现有 GEPA 测试用本地模型替身、真实 Docker Target 和宿主 Worker，通过一题基线、候选评分、已完成运行恢复零新增请求及冻结迁移。Docker 使用 `corsi-runtime-framework:0.1.0-linux-arm64`，网关通过 `host.docker.internal` 访问替身。外部编辑桥真实文件往返和 Worker 超时清理通过，旧执行回执和重叠文件拒绝通过模拟测试。

标准官方镜像配方将已注册 Worker 交给共享 Broker。旧 JiuwenSwarm QA 配方按镜像与配套路径识别。Component、GEPA、ACE、OPRO 使用 JiuwenSwarm Worker 镜像，AHE 使用 MiniAgent。按各方法模板替换 GEPA、ACE 和 OPRO 遗留的空采样占位，并保留显式本机 Worker。容器接收候选字节树与 Scope，通过可信网关运行原生 Worker，宿主核对运行、执行、父快照、输入与交回字节树后提交候选。

上一轮容器客户端拥有独立的组件身份。用基线 `2271e317` 生成的真实 GEPA 宿主 Worker 归档可读取，并由当前正式执行入口恢复至最终评分 1.0，新增模型请求数为 0。

macOS ARM64 上，SearchQA 固定小样本通过数据准备和原评分器。GEPA 正式入口用 Docker MiniAgent Target 与 Worker、本地模型替身完成一题基线、候选修改与评分、冻结迁移、恢复零新增请求。仓外 Python 和本地验证镜像分别安装同一个 wheel，实跑 GEPA、AHE 编辑器、并发取消并通过。真实 Docker 取消一个 Worker 后，另一个运行继续完成，两组资源均清理。

MiniAgent 同后端 Component、AHE、ACE、OPRO 用固定合成题、原生容器 Worker 和本地模型替身完成候选评测。Codex Target 配 MiniAgent Worker 完成 Component 和 AHE，Responses 与 Chat Completions 各自走对应网关。最终源码容器矩阵 10 项通过，研究目录 32 份原样配置均通过组件检查。最终配对 wheel 容器回归 5 项通过，仓外 CLI 固定 SearchQA 判分复验通过。真实容器 Worker 注入一次及连续两次模型失败时未交回候选文件，后续调用正常完成。模拟回执覆盖旧父快照、只读路径修改、截断和超时。已有连续会话与恢复测试 81 项通过。

JiuwenSwarm AMD64 镜像首次构建下载锁定的 chromadb 超时，延长下载超时后重试达到构建时限。JiuwenSwarm 真实容器流程、跨轮连续原生会话、旧归档全矩阵、发行镜像自动发现、其他宿主平台和固定主审仍待完成。

## 复查返修

MiniAgent 容器 Worker 保留 `model_api: auto`，Broker 用运行器的模型名规则选择网关。宿主与容器的本地模型替身对照实际触发 Chat Completions 和 Responses。固定 SearchQA 派生 GEPA 配方使用 `auto` 走 Responses Worker，Target 继续使用 Chat Completions，验收包含候选评测、冻结迁移和恢复。

真实 Docker 恢复测试覆盖在途取消、已取回 Broker 回执但外层尚无结果、外层结果已持久化三个窗口。前两个窗口确认原资源已清理，恢复没有交付，随后以新执行身份重派。第三个窗口复用结果且无新增模型请求。回执另外核对完成时间，超时回执的拒绝由模拟测试覆盖。跨轮原生会话仍待接入。

本机未找到已完成的 JiuwenSwarm 镜像。离线重试复用了 AMD64 框架层，随后因缓存缺少锁定的 `imageio-ffmpeg==0.8.1` AMD64 wheel 停止，未执行 JiuwenSwarm 正式运行矩阵。

最终仓外 wheel 与手工准备的配对镜像通过 6 项真实 Docker 测试，包含固定 SearchQA 的 GEPA CLI 运行及已提交恢复。另从仓外安装验证了 `0.0.1`、Linux ARM64 及 OCI 版本标签匹配时，发行镜像查找可以离线选中本机镜像。

## 连续会话与发行镜像复验

上一轮为容器连续会话增加了独立算子。本轮已合入统一入口。宿主保管会话身份、当前检查点和在途执行归属。每轮以新执行身份启动容器，在同一容器路径加载已验证的原生会话状态，再以本轮选中的父快照填充工作区。回执核对会话、父快照、序号与完成时限，通过 Scope 校验后才提交候选。中断后先确认旧执行清理，再从已验证的检查点续接。现有宿主会话与默认独立调用配方维持各自的语义。

macOS ARM64 上两个真实 Docker 测试通过。使用离线会话替身的正式 Recipe 在三次尝试中成功编辑两次，中间一次在途超时；两次成功使用同一会话，第二次从本轮父候选继续，最终归档可恢复，三个容器资源全部清理。另以 AMD64 容器运行锁定版 JiuwenSwarm 原生驱动和本地 SSE 模型替身，两次交回有效修改，第二次请求包含第一轮历史，两个容器资源均清理。

同一次仓外运行让安装版 CLI 自动选择本机带 OCI 版本标签的 `0.0.1-linux-arm64` 镜像，完成 GEPA 的真实 Docker 编辑和原 SearchQA 评分，恢复时零新增模型请求。Broker 的实际 Worker 记录确认使用该镜像；此测试独立于先前显式镜像配对运行。

锁定依赖的 JiuwenSwarm AMD64 镜像随后在缓存基础上降低并发下载并延长下载超时后构建成功。容器 Worker 入口将网关专属推理选项留在网关，JiuwenSwarm 原生 Worker 接收其原接口支持的模型参数。

JiuwenSwarm 源码入口实测六项通过。固定 SearchQA 格式的一题基线使用原判分器并答对。GEPA、ACE、OPRO 和 Component 使用 JiuwenSwarm Target 与 Worker，AHE 使用 JiuwenSwarm Target 与 MiniAgent Worker。五个方法使用固定合成题及其确定性评分断言，均修改 `prompts/system.md`，选中候选的 Test 为 1/1，恢复无新增模型请求。AHE 与 Component 首次运行已完成编辑和评测，但测试误用仅能编辑单个 Prompt 的 Scope 预期。修正为各方法自己的 Scope 后，两项复验通过。源码测试入口见 [JiuwenSwarm 方法矩阵](../../../tests/integration/experiments/test_jiuwenswarm_methods.py)。

最终 wheel 重新构建并核对连续会话算子、模板和容器入口均已打包。同一 wheel 在仓外环境安装并装入带版本标签的本机镜像。自动选镜像的 SearchQA GEPA 用例复验通过，运行记录核对了实际镜像、候选、原判分、冻结迁移和恢复。角色装配、回执交付、旧会话和恢复相关的行为回归为 143 项通过。

另外从 `2271e317` 的源码启动实际旧 Broker。当前公开 Experiment 执行入口使用 CLI 同样的 Broker 装配路径。一题基线完成 Docker 评测，显式容器 Worker 配方在派发前返回升级提示，Broker 执行记录数与本地模型请求数均未增加。

本轮连续会话需要显式选择会话模板并提供对应 Broker。正式 Recipe 的中断场景使用离线会话替身，两轮锁定 JiuwenSwarm 使用本地 SSE 模型替身。其他宿主平台、发行仓库拉取、付费模型和旧归档全组合仍待验证。设计和实施记录提交固定主审复核后再更新交付状态。

## 会话检查点与外层结果恢复

检查点和会话状态先于受管 Optimize 结果写入。异常退出会留下已推进的会话，重复 attempt 检查随即拒绝该逻辑调用。容器会话现在通过执行器的结果准入判断上一轮是否可复用。已提交结果对应的检查点保留。确认旧执行和 Broker 资源已结束后，尚无可复用结果的轮次撤销检查点、回执和派发标记，并按原阶段重试规则从原父候选重派。宿主会话 Manager 及其冻结身份沿用原实现。

故障注入在会话第 2 轮进入 ready 后退出 Worker，此时执行器无 `result.json`。修复前恢复跳过该轮。修复后，在真实 Docker 和离线会话替身下，同一逻辑调用只重派一次，沿用原父候选，会话历史只包含一份该轮编辑。复开已完成归档未新增版本或 Broker 记录。旧执行与三次成功编辑的容器资源均确认清理。真实 Docker 的在途超时回归及锁定 JiuwenSwarm 两轮 SSE 替身测试均通过。宿主会话与 kernel 恢复行为回归为 118 项通过。[定向测试](../../../tests/integration/recovery/test_container_continuous_session.py)

## Worker 与连续会话入口收敛

五份正式 AHE Experiment 和 JiuwenSwarm 方法模板将 MiniAgent 与编辑预算写入 Worker。内核按归一化的操作及后端准入 AHE 编辑。容器派发和 Broker 预算检查读取相同的有效预算，诊断和 Target 每题预算独立生效。Experiment 摘要涵盖所选 Worker 后端、镜像、操作和编辑预算。

容器连续会话的宿主请求、检查点取回、资源清理和回退由连续会话适配器维护。写入在途记录前退出时，适配器从上轮会话状态继续。检查点先落盘而外层结果缺失时，适配器确认旧 Broker 资源清理后回退。外层结果已经落盘时，执行器恢复结果并保留对应检查点。本机会话保留原重试行为。

### 本轮复验

候选基于 `2271e317` 加工作树差异。macOS ARM64 上，用离线依赖缓存构建 wheel，SHA-256 为 `98988c98d67b808c7a09504ce5de9a784d6b63744b8d035abeecb2f4fcffa6d5`。宿主在仓外安装该 wheel。Docker 镜像使用同一 wheel。

- 仓外安装版通过 1 项 AHE 测试。固定合成题和本地模型替身贯通准备、诊断、编辑、Gate、最终评分和恢复。选中候选的 Test 为 1/1，恢复未增加模型请求，Broker 确认隔离资源已清理。该用例采用确定性的替身评分器。
- 真实 Docker 的离线连续会话替身通过 4 项回归。用例覆盖在途超时、记录在途执行前退出、会话检查点写入后且外层结果写入前退出，以及外层结果已写入且阶段日志尚未提交。用例核对同一原生会话历史、本轮父候选内容、重派次数和旧资源清理。通用编辑桥、本机模型替身与 Scope 的 4 项回归另行通过。
- 定向源码组 391 项通过，8 项因未启用可选 QA 依赖跳过，1 项受普通沙箱的回环监听限制。该项已纳入上面的本机模型替身重跑并通过。源码组包含角色装配、预算、回执、CANNBench 与本机会话。固定独立主审复核了论文和 CANNBench 路径及模型替身场景。

固定独立主审通过。会话逻辑归属、Doctor 结构化错误和冻结缺省预算三项问题经返修后均已复核闭合。主审核对了最终 wheel、Docker 日志以及定向回归。

本轮验证使用已有镜像缓存和替身。真实提供商、发行仓库拉取、其他宿主平台及历史归档全组合待验证。已有归档若固定了本次改动的组件实现摘要，应使用创建归档的版本继续执行。

## AHE 编辑配置与连续会话模型

新运行通过 Optimize 选择编辑器。MiniAgent 使用 Worker 的操作能力、模型和预算。命令型 AHE 使用 Optimize 的命令配置和时限。显式 WorkSwarm 方法 Recipe 仍执行 WorkSwarm。Lab 从 JiuwenSwarm 模板生成内置 AHE 时写入 MiniAgent Worker，保留 JiuwenSwarm Target。旧冻结清单保留 Optimize、已冻结的 Worker 与路由选项。恢复准备时，原来仅在策略中记录的编辑预算补入缺失的 Worker 预算。

连续会话的容器路由取自 `session.model`。显式同值与省略路由得到相同的规范化配置，冲突在派发前拒绝。已运行归档继续核对既有实现指纹，指纹不同的旧归档用其原版本恢复。

独立审查发现的旧冻结预算和 Lab 生成问题均已返修并复验。命令编辑进程通过已冻结参数交付候选，恢复无重复编辑。当前源码镜像在 OrbStack 上通过一轮 MiniAgent 容器 AHE，使用本地模型替身完成编辑、评分和恢复。普通 AgenticMutator 和原生 Worker 交付等定向回归另有 70 项通过。

最终定向回归通过 180 项。真实 Docker 连续会话覆盖四个恢复窗口，并使用锁定的 JiuwenSwarm 容器和 SSE 模型替身完成两轮编辑。上游请求均使用由 `session.model` 选中的注册模型，第二轮继承原生会话 ID 和历史。真实模型与发行版 wheel 未在本轮重跑。

命令型 AHE 的预检按执行位置处理。同一条宿主缺失的 `/opt/corsi-env/bin/python` 在 `process` 配置中于首次模型请求前报错，在 `container` 配置中由 Broker 派发到本地镜像。真实 Docker 用例完成候选编辑和评分，确认清理成功，恢复时复用原编辑回执。


## 与官方 Harness 合并后的执行链

在 `efb1c980` 上重放宿主 CLI、用户指南、容器角色和 AHE 配置四个主题。保留官方 Harness 注册入口、Jiuwen 可信原生模板、源码 Target 产物挂载和评测 `attempt_id`。宿主统一由 `AgentClient` 接收调用，容器 Worker 通过共享 `ContainerWorker`、注册容器入口及 Broker `workspace` 文件通道交付编辑。旧客户端导入保留为兼容别名。自动 Broker 的 MiniAgent Worker 路径增加可协商的工作区传输能力，已有官方后端沿用各自的 Broker 能力声明。绑定、超时及恢复契约见 [S_15](../specs/corsi/S_15_agent-components.md#3-worker-计量与进程生命周期)。

## 统一迁移 Worker 配方

后续返修移除上文记录的 Worker 导入别名。配方规范化统一转换旧客户端引用，同一 `AgentClient` 按有效 Worker 选项选择 `ContainerWorker` 或本机进程。AHE 转换和正式装配共用编辑预算，旧冻结 Experiment 中仅在策略保存的自定义预算继续用于准备。JiuwenSwarm 的默认容器选择适用于两种输入。显式进程和 Worker 本地环境继续可用。

连续会话仍按独立协议恢复。已有归档继续以原冻结实现、输入摘要和评分记录为准。旧代码身份已经冻结的运行需使用对应版本恢复。

以 `697cb8ba` 为基线的返修候选在 macOS ARM64 和 OrbStack 上使用本地模型替身验收。由两份既有镜像安装候选 wheel 后，旧与现行 JiuwenSwarm 引用各完成一次容器 ask，计量完整且资源清理。MiniAgent AHE 的一次 edit 产生一条 Broker 执行记录、两次模型请求，保留只读文件且完成资源清理。Linux AMD64 镜像中的显式 JiuwenSwarm process 调用返回 42，计量一次模型请求。仓外 wheel 的 CLI 准备、运行、恢复和报告用例通过。Worker、配方、CLI 身份校验与恢复定向组 704 项通过、9 项跳过，收尾复验 34 项通过，覆盖 Lab 生成和范围保存。候选与基线均复现三项测试夹具或预期漂移，以及 JiuwenSwarm 双文件编辑替身仅改动一个文件的问题。未使用真实模型供应商进行验收。

JiuwenSwarm 和 MiniAgent 的 Worker 适配器各由一个同名模块维护。JiuwenSwarm 的进程和容器入口共用该模块，发布身份按合并后的文件计算摘要。MiniAgent 的 ask/edit 提示词随适配器维护。本次目录调整通过 46 项定向测试和 4 个子测试，另有 2 项 Windows junction 用例按平台跳过。
