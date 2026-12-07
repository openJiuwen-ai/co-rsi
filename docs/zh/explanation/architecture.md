# Co-RSI 架构

Co-RSI 用配方把可替换的演进策略接到同一套执行与评估机制上。一次运行从已知版本出发，收集任务反馈，生成候选，再按预先约定的评测条件决定是否接纳修改。

## 从单点改进到协同演进

以优化计算算子为例，算子源码是要交付的产物（Artifact）。如果智能体反复提交无法编译的改动，可以先为它的执行框架（Harness）增加编译检查，让它依据编译反馈修正源码。修复过程中积累的轨迹还可以用于训练模型。换用更新后的模型时，需要在相同任务和评测条件下重新验证它与 Harness 的组合，才能判断哪些改进得以保留。

这一总体设计包含三个演进方向。Auto-Evolve 改进代码、文档等工作产物（Artifact），Auto-Harness 改进提示词、工具和工作流等执行框架资源（Harness），Continual Learning 利用任务数据和执行经验持续改进模型。单个任务可以聚焦一个对象，跨对象协作则需要协调各阶段的目标、修改边界和验证条件。

## 四层架构如何落地

本仓库的 Co-RSI 框架将顶层四层架构落地为可运行的工程体系：以可编程演进编排器（Orchestrator）承接演进协作层，以 6 类标准化算子与声明式配方支撑演进引擎层（涵盖 Auto-Evolve、Auto-Harness 与 Continual Learning），以下沉的受管公共底座提供服务化公共能力，并通过 Target / Benchmark / Worker 标准契约完成平台适配。

![Co-RSI 协同自演进架构全景](../images/architecture/architecture-overview.svg)

图上方是工作产物、执行框架与模型训练三类任务，中部展示编排器如何组织算子、接入外部生态，底部是各阶段共享的运行服务。

| 架构层 | 在一次运行中的职责 |
| --- | --- |
| 演进协作层 | 编排器选择下一阶段，决定何时分支、交接或停止。 |
| 演进引擎层 | 配方绑定各阶段的策略，由算子完成采样、诊断、修改和版本选择等工作。 |
| 公共能力层 | 底座记录快照、评测与用量，内核提交步骤结果，供后续阶段和恢复流程读取。 |
| 平台适配层 | Target 执行候选，Benchmark 准备任务并评分，Worker 调用修改后端。 |

一种演进算法由编排器与阶段算子共同定义。编排器决定搜索怎样展开和收束，算子决定每次调用采用什么策略。声明式配方（Recipe）将两者绑定到一次运行中，并指定适配器和文件访问边界（Scope）。

## 算法如何扩展：编排器与算子

### 编排器决定搜索流程

默认编排器每次尝试选择一个父版本，收集训练反馈并形成诊断，再请求一次修改。多候选编排器在一批候选中只执行一次选择、采样和诊断，然后按配方中的 `candidate_count` 从修改阶段分支。图中 A、B 表示同一批次的两个候选分支。

![同一组算子，两种搜索流程](../images/architecture/orchestrator-search.svg)

两条分支从同一父版本出发，消费同一份诊断，各自提交修改。没有实际改动的分支在 Optimize 后结束；预检未通过的分支在 Filter 后结束。其余候选各自取得验证报告并进入 Gate。这样可以在相同反馈下探索多种修改方案，同时保留每个候选自己的准入结果。[默认编排](../../../library/common/orchestrators/default.py) · [多候选编排](../../../library/common/orchestrators/multi_candidate.py)

### 算子决定阶段策略

| 算子 | 主要输入 | 交给下一步的结果 |
| --- | --- | --- |
| Select | 可选版本与尝试历史 | 本轮的父版本 |
| Rollout | 父版本、训练任务与已有反馈 | 指定要执行的任务或可复用的反馈；运行时据此取得训练报告 |
| Diagnose | 父版本及其执行反馈 | 对问题和修改方向的诊断 |
| Optimize | 诊断、从父版本创建的候选工作区 | 在 Scope 内编辑文件；底座核对差异并保存候选快照 |
| Filter | 候选改动与阶段上下文 | 是否进入正式验证，以及预检理由 |
| Gate | 父版本与候选的可比较评测报告 | 准入决定及理由 |

### 选择扩展位置

| 想改变的行为 | 扩展位置 | 示例 |
| --- | --- | --- |
| 保留调用顺序与分支关系，改变某一步的判断 | Operator | 替换 Gate，在相同验证报告上采用新的成本或保留率条件。 |
| 复用阶段策略，改变调用次数或结果交给哪些分支 | Orchestrator | 将一次诊断交给多个修改分支，并分别验证候选。 |
| 同时改变搜索流程和阶段判断 | Orchestrator 与 Operator | 设计多父本搜索时，可用专用 Select 选择父本集合，由编排器分配各父本的候选数并决定何时启动下一轮。 |

自定义编排器通过受管运行时调用算子，为每次逻辑调用提供稳定的 key。运行时绑定阶段输入并派发执行，内核记录和提交结果。恢复时，同一分支可以复用已提交的步骤，不同分支的修改和裁决仍按各自的调用记录区分。[受管运行时](../../../src/corsi/orchestration/runtime.py) · [执行与恢复](execution-and-recovery.md)

## 演进算法共用的运行底座

演进算法决定怎样生成候选、依据什么条件接纳新版本。框架统一执行 Scope 约束，按实际文件内容生成候选快照，并将评测结果和用量关联到具体版本与调用。如果每种算法自行核算成本或标识送评版本，即使使用同一批任务，也很难判断结果差异来自搜索策略还是计量方式。共用底座后，在任务、评分协议和预算等条件一致时，不同算法产生的候选和开销可以按同一套记录比较。

| 公共能力 | 在候选生命周期中的作用 |
| --- | --- |
| 版本管理 | 根据实际修改保存候选快照，通过归档关联父版本和准入结果。 |
| 轨迹与数据 | 将执行反馈和阶段产物关联到对应任务、版本与调用，供诊断和报告读取。 |
| 独立评估 | Train 提供改进反馈，Validation 提供版本比较依据，最终 Test 衡量选中版本。 |
| 隔离运行 | 约束工作区的可见范围，提交修改时按 Scope 检查实际差异。使用受信模型网关时，由网关持有上游凭据并转发任务的模型请求。 |
| 成本与指标 | 记录调用用量，并关联到相应运行和阶段，以便结合任务成绩核对开销。 |

以 Optimize 为例，算子在候选工作区提交修改，内核调用底座按 Scope 核对实际差异，再提交阶段结果。这里的**受管执行**指框架负责派发、监督和提交这次调用。若运行中断，内核根据稳定的调用标识核对输入和已保存的结果，决定可以从哪一步继续。[执行与恢复](execution-and-recovery.md) · [评估与比较](evaluation-and-comparison.md)

## 平台适配层的三类契约

一次演进需要执行指定候选、委托后端完成修改，还需要按任务协议评价输出。这三种外部能力可以独立变化。Co-RSI 通过 Target、Worker 和 Benchmark 分别接入它们，使配方能够替换其中一项，同时沿用既有的编排流程。

| 外部变化 | 接入契约 | 调用方需要的结果 |
| --- | --- | --- |
| 更换运行候选的 Harness 或执行环境 | **Target** 接收候选快照和任务，运行指定版本。 | 候选在该任务上的输出，交给 Benchmark 评分。 |
| 更换执行修改任务的 Agent 后端 | **Worker** 接收 Optimize 制定的修改任务，管理后端调用和工作区交接。 | 修改任务的执行结果及工作区改动，供框架核对实际差异。 |
| 更换任务来源、输入格式或判分协议 | **Benchmark** 准备任务，并按协议解释候选输出。 | 可交给 Target 执行的任务，以及可供 Gate 作准入判断的评测结果。 |

同一种 Harness 可以承担 Target 和 Worker 两种角色。以 LiteAgent 为例，用它回答 SearchQA 题目时，框架需要的是**指定候选对这道题的回答**；委托它调整提示词时，框架需要的是**修改任务结束后的工作区结果**。两种角色由输入、交付物和后续消费者区分，因此可以分别配置与替换。

评分和准入也有清晰的分界。改变“一道题怎样算答对”，应调整 Benchmark 的评分协议；改变“新版本能否牺牲原先答对的题来换取更高总分”，应调整 Gate 的准入策略。两者可以使用同一份候选输出，承担不同的架构职责。[组件契约](../../../src/corsi/contracts/) · [适配器实现](../../../src/corsi/adapters/)

## 模块索引与扩展位置

| 目录 | 维护内容 |
| --- | --- |
| [`library/`](../../../library) | `operators/` 维护阶段策略，`orchestrators/` 维护算法的流程组合。 |
| [`src/corsi/`](../../../src/corsi) | `contracts/` 定义接口和数据契约，`run/` 准备和装配，`orchestration/` 绑定受管调用，`kernel/` 调度、监督并提交状态。 |
| [`agents/`](../../../src/corsi/agents) · [`adapters/`](../../../src/corsi/adapters) | Harness 的资源和后端环境，以及 Target、Worker 与 Benchmark 共享接入工具。 |
| [`adapters/benchmarks/`](../../../adapters/benchmarks) | 正式任务、数据解释和评分实现。 |
| [`adapters/benchmarks/registry.py`](../../../adapters/benchmarks/registry.py) | 正式 Benchmark 名称、variant 和实现绑定。 |
| [`substrate/`](../../../src/corsi/substrate) · [`views/`](../../../src/corsi/views) | 快照、存储、评测、计量、观测和隔离，以及对正式结果的读取、汇总与比较。 |

Harness Target 负责将题目和候选快照提交给 Broker。底座的 Broker 服务管理任务容器，Responses 网关在独立容器内持有上游凭据并回收调用用量。[Broker Task 客户端](../../../src/corsi/adapters/shared/broker_task.py) · [Broker 服务](../../../src/corsi/substrate/sandbox/experiment_broker.py) · [Responses 网关](../../../src/corsi/substrate/sandbox/gateways/responses.py)

Runner、Worker、Benchmark 和 Operator 共用底座的命令执行与进程监督。容器沙箱的命令载荷有自己的入口。[进程管理](../../../src/corsi/substrate/process) · [沙箱命令载荷](../../../src/corsi/substrate/sandbox/process.py)

**继续阅读** · [运行装配](evolution-process.md) · [评估与版本比较](evaluation-and-comparison.md) · [执行与恢复](execution-and-recovery.md) · [开发算法、Benchmark 与 Harness](../how-to/develop-corsi.md)
