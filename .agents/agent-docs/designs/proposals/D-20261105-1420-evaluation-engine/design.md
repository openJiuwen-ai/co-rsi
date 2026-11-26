---
id: D-20261105-1420-evaluation-engine
title: 三分评估与反馈隔离方案
type: D
slug: evaluation-engine
status: draft
stage: proposals
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-05'
updated: '2026-11-23'
domain: core
modules:
- src/corsi/kernel/evaluation
- src/corsi/substrate/evaluation
- src/corsi/adapters/benchmarks
files:
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/evaluation/evaluation_records.py
- src/corsi/contracts/evaluation.py
- src/corsi/kernel/evaluation/managed.py
scope: 三分评估与反馈隔离方案
related:
- D-20261105-1420-basic-operators
- D-20261105-1541-recipe-assembly
- D-20261105-1721-unified-cli
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1449-corsi-evaluation-recovery
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
supersedes:
- D-20261109-1449-corsi-evaluation-recovery
- D-20261109-0949-corsi-qa-benchmarks
---

# 三分评估与反馈隔离方案

评估把同一快照在固定任务和评分条件下的表现变成可比较的成绩，并按用途控制反馈。Benchmark 拥有任务与判分协议，Target 执行公开任务，评估层负责阶段交接和报告。

[评估、逐题复用与反馈](../../../specs/corsi/S_05_evaluation-engine.md) · [论文 Judge 裁决](../../../specs/corsi/S_23_paper-refinement.md#3-裁决表) · [CANNBench 官方评分](../../../specs/corsi/S_16_cannbench-grading.md)

## 任务准备与三分评估

准备过程固定数据来源、成员、顺序、分割及评分协议，将题面与判分资料分开。抽样、全量与固定包具有不同身份；固定包校验预期成员和摘要。QA 的上下文、答案规约和评分细则随基准适配器维护。SearchQA 的文本 EM/F1 与 SkillOpt Hard/F1 保持独立，HotpotQA 只按所选答案评分协议汇总。协议、任务成员、执行条件或 grader 变化时，保留为独立比较条件。Train 提供允许的逐题反馈，Gate 比较父子报告并向普通优化输入投影公开字段，Test 用于最终审计。独立基线或冻结迁移可以走 evaluate，Sealed-only 的真实分割保留为零 Train、零 Gate。 [评分契约](../../../specs/corsi/S_05_evaluation-engine.md) · [Benchmark 注册](../../../../../src/corsi/adapters/benchmarks/registry.py) · [固定数据适配器](../../../../../src/corsi/adapters/benchmarks/fixed_dataset)

## 一道题从执行到分数

1. 评估层固定快照、任务、分割、重复序号、Target 和 grader 条件。受管执行取得候选物化视图和公开题面。
2. Target 返回输出、轨迹、用量或失败事实，评估层单独保存 execute 回执，将输出交给 Benchmark；Benchmark 根据私有答案或测量协议给出分数和公开反馈。
3. 可重试失败先核对旧执行结束状态，再按对应阶段恢复计数和延迟。grade 重试复用已保存的输出；execute 失败依可重试性决定是否重派。取消、预算、执行不确定和重试耗尽保留各自状态。
4. 汇总记录计划数、实际覆盖和失败计分，并保留完成性。Diagnose 与 Gate 消费各自的反馈投影。一次评分失败可以生成可解释的报告，只有满足适用的可比性与完成条件才用于准入。

[评估器](../../../../../src/corsi/substrate/evaluation/evaluator.py) · [受管评估](../../../../../src/corsi/kernel/evaluation/managed.py) · [单题恢复测试](../../../../../tests/kernel/evaluation/test_evaluation_recovery.py)

## 结果复用、探测与成对比较

同一评估恢复时读取已保存的逐题记录或终态报告，身份冲突及时停止。方法跨调用复用报告时另须核对快照、成员、评分条件和完成性。TrainProbe 测初筛所需的训练成绩；论文成对评测发生在父子 Gate 报告之后，比较结果交给 Gate，评分计入用量。单独保存 execute 回执多一个中间提交点，判分服务暂时失效时可减少重复推理。 [TrainProbe](../../../../../src/corsi/kernel/evaluation/probe.py) · [论文场景](../D-20261112-2041-paper-artifact-refinement/design.md)

验收时模拟首次 grade 失败和重启，核对 Target 执行次数、已存输出与恢复报告；改变 grader 或题目身份时检查复用边界，检查 Test 项是否流入训练输入。

## 历史决定与评审

各项决定的评审记录见下列原设计。

- 显式评估用途。[统一命令行与显式评估设计](../../archive/D-20261105-1721-unified-cli/design.md)
- QA 任务身份、上下文及基准专用评分。[CO-RSI 主实验表问答基准扩展](../../archive/D-20261109-0949-corsi-qa-benchmarks/design.md)
- 按题分阶段恢复与独立 evaluate。[CO-RSI 单题恢复与独立基准评测](../../archive/D-20261109-1449-corsi-evaluation-recovery/design.md)
- 固定包、公开输入与私有判分。[FlashRSI 主表 MiniAgent 的 C 侧适配](../../archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)

<details>
<summary>原方案正文、取舍与历次评审</summary>

本文说明相关行为契约的技术实现与设计取舍。先阅读[整体架构](../../architecture.md)了解模块关系，再按本文的正常流程和失败路径核对方案。

## 1. 背景、目标与范围

评估既要向优化过程提供有用反馈，又要保留接纳和最终审计的数据边界。任务执行与判分可能分别失败，批量重跑会重复已完成工作，缺失评分也需要明确参与统计。

方案分离 Target 执行和 Benchmark 判分，在固定评估计划下逐项保存输出与结果，再生成用途对应的反馈投影。目标是让代码、文档产物和 Harness 都使用同一评估链路，并在中断后继续尚未完成的步骤。

## 2. 约束与前提

任务划分、报告模型、失败计分和可比条件以 S_05 为准。适配器提供任务内容身份、有限执行及判分超时、评分与汇总规则；受管执行器提供结束确认，Archive 提供幂等记录。

私有判分资料由 Benchmark 保管。公开 Task 只包含目标执行所需输入及环境引用。参考项目内部 Task 可能包含 ground_truth，因此借鉴任务对应检查时，必须单独构造本项目的公开输入，不能直接透传其内部对象。

## 3. 总体方案与取舍

方案以固定计划为比较基础，将目标执行、判分和反馈发布分开。这样既能复用已完成步骤，也能保留失败状态和不同用途的数据边界。

### 3.1 输出与判分分开保存

Target 返回任务输出、执行事实及可选过程证据，Benchmark 基于这些数据判分。过程轨迹不是通用必需项：代码可以返回计算结果，文档可以返回产物引用，Harness 可以返回回答和消息轨迹。

先保存目标输出再判分，使判分服务故障可以复用已有执行。代价是需要管理输出引用及生命周期，但避免了为重新判分而重复目标副作用或性能测量。

### 3.2 完整报告与真实状态并存

每个计划项最终贡献实际判分或按固定规则生成的失败分。报告另存原始状态、原因与实际判分覆盖率，因此可以在固定分母上比较，同时保留设施故障影响。

报告完整不要求每项都成功执行。含设施失败计分的可比报告仍可进入 Gate；其影响由完整事实呈现给使用方，不能把缺测解释为真实零耗时。失败规则按指标语义由 Benchmark 定义。

### 3.3 逐项恢复与固定反馈投影

恢复以任务及预定测量序号定位，执行与判分共享本项恢复额度。整批重跑会重复成功项，首版采用只恢复失败步骤的方案。Train、Gate、Sealed 的完整报告统一保存，优化反馈另行投影，避免通过隐藏诊断文本或判分产物泄露资料。

## 4. 详细设计

一次评估先固定计划，再逐项执行与判分，最后生成正式报告及反馈投影。所有恢复都使用原计划及已保存事实。

### 4.1 计划、身份与接口

运行级任务与资源准备由 [Recipe 公共装配方案](../../active/D-20261105-1541-recipe-assembly/design.md)调用 Benchmark 完成，准备结果契约见 S_05 第 3.4 节；统一准备入口待实现。本文负责准备完成后的执行、判分与反馈流程。

`Evaluator.evaluate(...)` 接收快照、用途和任务选择，建立 evaluation_id 与固定计划。计划包含任务内容身份、预定测量次数、随机种子、判分和运行配置、失败规则及恢复配置。配置在开始后保持不变。

`TargetAdapter.execute(snapshot_id, task, timeout=...)` 返回可序列化输出与执行事实；`BenchmarkAdapter.grade(task, output, timeout=...)` 返回指标或包含 scores、artifacts 的对象，`aggregate(scores)` 汇总。EvaluationRecorder 把阶段事实和最终报告关联到 Archive，ManagedEvaluation 负责受管调用及错误转换。

### 4.2 执行与判分管线

目标输出先持久保存，判分消费该输出；正式报告在全部计划项得到终态后汇总。受管桥接负责每次调用的时限与结束确认。

```mermaid
sequenceDiagram
    participant E as Evaluator
    participant X as 受管执行
    participant R as EvaluationRecorder
    participant B as Benchmark
    E->>R: 固定计划与本项执行序号
    E->>X: 执行指定快照与公开任务
    X-->>E: 输出与执行事实
    E->>R: 保存目标输出
    E->>B: 对已保存输出判分
    B-->>E: 指标与私有判分证据引用
    E->>R: 保存判分终态
    E->>E: 按计划汇总并校验报告
    E->>R: 保存正式评估报告
```

图中的判分调用也可通过受管执行桥接。输出和判分证据均在其临时目录清理前发布；产物引用保存相对路径与摘要。评分恢复复用原输出和证据关联，记录提交失败通过原身份处理。

### 4.3 错误分类与有限恢复

执行器或适配器提供可恢复、取消及共享设施不可继续等分类。Evaluator 根据分类选择下一步：执行设施故障重执行本项，判分故障复用原输出补判分，写入故障处理原保存操作。低分、错误答案和确定性候选错误不触发故障恢复。

恢复次数、指数退避与随机等待遵循 S_05 配置。等待也受固定截止时间限制；服务返回的等待要求不得越过剩余总时限。SDK 内部恢复由适配器显式配置，避免与本项恢复无限叠加。

### 4.4 终态汇总与反馈

Evaluator 按任务 ID 和预定测量序号校验唯一结果，拒绝重复、额外或错误关联项，校验必需数值有限。单项耗尽后保存失败事实并继续独立项；取消、总时限或共享设施故障停止调度，剩余项按原始状态登记并使用固定失败规则。

`operator_feedback(report)` 从完整报告生成投影。Train 提供允许的逐项执行信息，Gate 历史只提供约定汇总，接纳建议从决策记录关联，Sealed 不返回优化反馈。判分侧 artifacts 始终留在完整记录，不能因 split 为 Train 就直接暴露。

### 4.5 跨进程继续与比较

EvaluationRecorder 加载原计划及已提交事实。已完成项直接复用，已保存目标输出的项目继续判分；无可复用输出的已启动项在旧执行结束后使用剩余额度重跑。已终结评估不重开，独立重评创建新身份。

父子比较使用任务内容、判分规则、失败规则和影响指标的运行条件，快照身份本身不要求相同。缺少父本可比报告时由内核安排评估，Gate 只消费已经校验的报告。

## 5. 影响与兼容

该方案复用 S_04 的记录协议和 S_10 的执行保证，不另设整批自动恢复层。Target 与 Benchmark 可独立替换，但需保持已声明的输入、输出和条件身份。原评估的已提交终态在恢复和后续审计中保持不变。

## 6. 验证设计与通过条件

构造十项固定计划，对其中一项分别注入执行故障、判分故障和写入故障，观察其他九项是否复用、统计分母是否固定，以及本项究竟重跑了哪个步骤。次数上限、截止时间和取消分别验证。

- 在目标输出保存后退出进程，恢复只补判分，执行次数不增加。
- 核对原始错误、失败计分及覆盖率同时保留；报告可进入 Gate 的条件与 S_05 一致。
- 给判分侧证据加入可识别标记，检查 Target 输入、Train 反馈及 Gate 历史均不泄露该标记，Sealed 不进入优化反馈。
- 改变任务内容或判分条件但保留任务名称，父子可比性检查仍能拒绝直接比较。

反馈与汇总可使用受控适配器验证；进程结束及跨进程恢复通过受管执行环境验证。测试输出须核对正式记录与独立调用计数。

## 7. 已知限制

当前评测项串行调度。语义重复任务由数据集构建方处理；不同 ID 不保证内容独立。时间和性能比较依赖场景声明的运行条件，框架不会从相同任务名推断硬件或计时可比。

## 8. 参考、接口定位与设计修订

行为契约：[算子扩展与阶段能力规约](../../../specs/corsi/S_01_operator-contracts.md)、[三分评估引擎规约](../../../specs/corsi/S_05_evaluation-engine.md)、[演进运行与恢复规约](../../../specs/corsi/S_07_kernel-runtime.md)、[受管执行规约](../../../specs/corsi/S_10_managed-execution.md)。规则、默认值和错误语义由这些 Spec 分别维护。

关键实现定义：[evaluator.py](../../../../../src/corsi/substrate/evaluation/evaluator.py)、[evaluation_records.py](../../../../../src/corsi/substrate/evaluation/evaluation_records.py)、[evaluation.py](../../../../../src/corsi/contracts/evaluation.py)、[evaluation.py](../../../../../src/corsi/kernel/evaluation/managed.py)。这些链接用于定位已有接口；验证设计规定预期通过条件，实际执行证据独立记录。

工程来源沿用原调研的固定版本及核查范围，参考项目仅作机制依据。本轮未重新执行参考项目或核验在线资料。

- [FlashRSI](https://github.com/RUC-NLPIR/FlashRSI/tree/9e9e6b272be70dc68e753b98befc600360f72d15)：本地参考检出 `9e9e6b272be70dc68e753b98befc600360f72d15`，核对 `flashrsi/core/trajectory.py`、`core/algorithm.py`、`runner.py` 及 `integrations/_terminal_integrity.py` 中的结果结构、任务对应、判分前保存与独立审查重试。
- [RSIHub](https://github.com/simple-agent-lab/RSIHub/tree/d6554299c58bf0fe2db04ddda0277f9db67ea680)：本地参考检出 `d6554299c58bf0fe2db04ddda0277f9db67ea680`，核对 `src/evolve/evaluation/` 与 `src/evolve/public_feedback.py` 中的评估条件、错误分类与反馈投影。
- [Inspect 错误处理](https://inspect.aisi.org.uk/handling-errors.html)、[执行选项](https://inspect.aisi.org.uk/options.html)、[评分政策](https://inspect.aisi.org.uk/scoring-policy.html)：样本恢复、错误容忍、失败后继续与评分覆盖。
- [Harbor 任务配置](https://github.com/harbor-framework/harbor/blob/main/src/harbor/models/task/config.py)、[结果统计](https://github.com/harbor-framework/harbor/blob/main/src/harbor/models/job/result.py)、[指标聚合](https://github.com/harbor-framework/harbor/blob/main/src/harbor/metrics/base.py)：阶段超时、异常与完成统计、缺失奖励处理。在线参考于 2026-11-04 核对。

2026-11-05：按用户确认的语义组织调整，将关联契约的技术机制集中到本方案。保留原设计标识和既有选择；本稿等待内容复核。

## 高阶算子关联：高阶算子的缓存与 Train 探测扩展

关联设计：[六步算子与策略组合](../../archive/D-20261105-1420-operators/design.md)（D-20261105-1420-basic-operators）。2026-11-05 用户确认详细规则并授权开发；既有其他设计决定继续有效。

本节定义高阶算子所需的评估扩展。缓存有效性、Train 结果投影及探测比较属于本文责任；策略如何选择错题和快筛阈值归高阶算子设计。

缓存匹配须同时绑定快照、任务内容身份、重复测量、评分与运行条件及报告完整性，不能只匹配任务 ID。给 Rollout 的统计只来自允许公开的 Train 结果；原始私有判分产物不能随缓存条目透传。复用事件引用原结果，不能新增一份执行用量。

TrainProbe 只允许绑定父本/候选和当前 Train 集，并复用 Evaluator 的执行、判分、报告校验与恢复。同批比较使用相同任务和测量条件，预算或设施失败保留真实状态。首版只复用完整可比批次；子集抽样不得返回未声明任务的整批报告。Gate 专用投影仅提供逐题身份、状态和分数；私有答案、执行输出和判分诊断不随投影暴露。

新增验收应检查同任务名不同内容拒绝缓存、同批父子报告可比、私有字段不泄露、已完成探测恢复不重复执行。跨进程交接和正式写入权由运行设计定义。

</details>
