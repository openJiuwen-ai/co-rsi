# CO-RSI 架构

CO-RSI 把可替换的演进策略建立在共同的执行底座上。一次运行从待改进对象和固定评测条件出发，按照 Recipe 绑定的策略生成、执行和评估候选，再保存版本选择、评分和用量。不同任务可以替换策略、执行对象和评分协议，权限、快照、归档和恢复仍由公共框架管理。

## 总体架构

从三个层次看，一次演进涉及对象、策略和公共底座。

| 层次 | 关注的问题 | 在运行中的体现 |
| --- | --- | --- |
| 演进对象 | 这次要改什么？ | 初始材料和后续候选以快照引用，Target 执行指定版本。首版支持 Harness 和文件产物演进。 |
| 演进策略 | 怎样形成改动并选择版本？ | Recipe 绑定 Orchestrator、阶段 Operator、Scope、适配器和运行条件。 |
| 公共底座 | 怎样让执行和结果可以核对？ | 框架约束文件访问、监督执行、协调评测和计量，并保存快照、事件及其引用的产物。 |

![演进对象、演进策略和公共底座三层全景](../images/architecture/architecture-overview.svg)

三层全景沿用总体设计图。虚线与「规划」标注表示扩展方向，包括模型与训练器演进、跨对象联合演进和改进器自身演进。

换一种 Operator 或 Orchestrator 可以改变判断或步骤组合。换一种 Target 或 Benchmark 可以改变执行对象或评分协议。新配置仍进入同一套受管执行、Scope 校验和提交机制。运行目录保存快照、正式归档及引用的产物，报告从这些记录重建。 [运行装配](evolution-process.md) · [执行与恢复](execution-and-recovery.md)

## 核心组件与职责边界

| 组件 | 怎样交接 | 开发者可以独立改变什么 |
| --- | --- | --- |
| Orchestrator 与受管调用 | 算法 Orchestrator 决定步骤、分支和结束条件，向 `orchestration/` 提交阶段输入和逻辑调用 key。框架绑定具体算子，交给内核调度、监督和记录。 | 修改步骤顺序或搜索循环时，改 Orchestrator。 |
| Optimize 与 Worker | Optimize 决定要修改什么，并用工作区能力交付改动。需要外部 Agent 时，Worker 接收调用任务，管理进程或会话，并交回结果和用量回执。 | 修改生成策略时，改 Optimize。接入执行后端时，改 Worker。 |
| Scope 与 Filter | Scope 决定可见、只读和可编辑路径。底座在候选提交时校验实际差异。Filter 接收已形成的候选，作策略初筛。 | 更换 Filter 可以改变初筛条件，底座仍强制执行 Scope。 |
| Target、Benchmark 与 Gate | Benchmark 准备任务。Target 执行指定快照和任务并返回输出。Benchmark 根据固定协议评分。Gate 消费可比较的评测报告，给出准入裁决，内核提交正式版本结果。 | 修改答题或执行方式时，改 Target。修改任务或评分时，改 Benchmark。修改准入门槛时，改 Gate。 |

阶段输入的可见范围由接口和运行时绑定确定。框架在消费返回值前校验结构与语义，编排器据此请求下一步。 [阶段接口](../../../src/corsi/contracts/interfaces.py) · [输入输出校验](../../../src/corsi/contracts/validation.py) · [受管调用](../../../src/corsi/orchestration/runtime.py)

## 一次演进怎样运行

一份 Recipe 将配置、候选快照、评测与准入结果串到同一个运行目录。图中的调用、观测和正式提交各有自己的去向。

![从准备 Recipe 到受管调用、正式提交和报告读取的运行链路](../images/architecture/runtime-architecture.svg)

1. **准备输入。** Experiment 固定任务和运行条件并生成 Recipe，也可以直接使用已有 Recipe。框架解析绑定并固定运行身份。
2. **安排阶段调用。** 默认 Orchestrator 在初始 Validation 后组织各轮。Select 选父版本，Rollout 请求 Train 反馈，Diagnose 形成诊断，Optimize 修改候选。批量、种群等流程由各自的 Orchestrator 组织。
3. **生成并评估候选。** 底座计算实际差异并按 Scope 校验，保存候选快照。Filter 通过后，编排器请求可比较的评测结果，再交给 Gate。
4. **提交阶段与版本结果。** 内核保存调用结果、评测、准入裁决和轮次终态。版本状态从正式记录重建，已形成的快照可以出现在候选历史里。
5. **读取最终报告。** 在相应运行模式下，用 Test 评测最终选中的版本。报告读取已提交的事件和产物，整理成绩、候选变化和用量。日志与观测流辅助排障。

[默认编排](../../../library/orchestrators/default.py) · [内核运行](../../../src/corsi/kernel/runtime.py) · [报告重建](../../../src/corsi/substrate/reporting.py)

## 模块索引与扩展位置

| 你想弄清的问题 | 机制专题 |
| --- | --- |
| 配置如何变成可识别、可恢复的一次运行？ | [运行装配与身份](evolution-process.md) |
| 修改何时成为候选，候选何时进入版本集合？ | [候选生命周期与 Scope](evolution-process.md) |
| 一份分数能支持什么决策？ | [评估、版本比较与结果解释](evaluation-and-comparison.md) |
| 中断后何时复用、补交或考虑重试？ | [受管执行、提交与恢复](execution-and-recovery.md) |

| 目录 | 维护内容 |
| --- | --- |
| [`library/`](../../../library) | `operators/` 维护阶段策略，`orchestrators/` 维护算法的流程组合。 |
| [`src/corsi/`](../../../src/corsi) | `contracts/` 定义接口和数据契约，`run/` 准备和装配，`orchestration/` 绑定受管调用，`kernel/` 调度、监督并提交状态。 |
| [`agents/`](../../../src/corsi/agents) · [`adapters/`](../../../src/corsi/adapters) | Harness 的资源和后端环境，以及 Target、Benchmark、Worker 与其他外部接入。 |
| [`substrate/`](../../../src/corsi/substrate) · [`views/`](../../../src/corsi/views) | 快照、存储、评测、计量、观测和隔离，以及对正式结果的读取、汇总与比较。 |

Harness Target 负责将题目和候选快照提交给 Broker。底座的 Broker 服务管理任务容器，Responses 网关在独立容器内持有上游凭据并回收调用用量。[Target 客户端](../../../src/corsi/adapters/targets/harness/broker.py) · [Broker 服务](../../../src/corsi/substrate/sandbox/experiment_broker.py) · [Responses 网关](../../../src/corsi/substrate/sandbox/responses_gateway.py)

Runner、Worker、Benchmark 和 Operator 共用底座的命令执行与进程监督。容器沙箱的命令载荷有自己的入口。[进程管理](../../../src/corsi/substrate/process) · [沙箱命令载荷](../../../src/corsi/substrate/sandbox/process.py)

接入步骤见[开发指南](../reference/README.md)。应用任务见[案例](../../../examples/README.md)和[研究实验](../../../experiments/README.md)。
