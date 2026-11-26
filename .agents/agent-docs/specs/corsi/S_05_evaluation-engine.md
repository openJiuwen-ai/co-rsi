---
id: S_05_evaluation-engine
title: 三分评估引擎规约
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/substrate
- src/corsi/contracts
files:
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/evaluation/evaluation_records.py
- src/corsi/contracts/evaluation.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/kernel/runtime.py
- src/corsi/adapters/benchmarks/ace_reflection.py
- tests/integration/recovery/test_evaluation_resume.py
updated: '2026-11-24'
designs:
- D-20261117-1138-durable-concurrency-events
- D-20261109-1449-corsi-evaluation-recovery
- D-20261105-1420-evaluation-engine
- D-20261105-1420-kernel-runtime
- D-20261105-1541-recipe-assembly
- D-20261106-1015-corsi-agent-integration
- D-20261125-1157-tree-parallel-exploration
---

# 三分评估引擎规约

本规约定义快照评估、Train/Validation/Test 反馈边界、完整性与可比性、有限恢复及失败计分。Benchmark 定义任务和评分语义，Target 运行被评估对象，Evaluator 负责计划与报告。

原生 Agent Target 可声明 `requires_usage=true`：成功输出要求明确完整的 token_usage，被终止而缺账单的调用记录未知。默认在 conditions 固定 require_all_graded=true，逐题成功方可 complete。显式 allow_failure_scores 的 Target 则固定 require_all_attempted=true：每项 graded 或 error 后可完成全题集处理；失败采用 Benchmark 固定 failure_scores，分母不缩小。cancelled/not_started 不称 complete；coverage 始终为 graded/planned。历史报告不补条件，两种条件都参与身份和可比性校验。执行失败与计量不完整分别记录，成功重试不抹除此前未知用量。

可选 execute_with_recovery(snapshot_id, task, timeout, previous_failures) 接收本题已持久化的执行失败 facts；ManagedEvaluation 只为实现该能力的 Target 转发，其他 Target 契约不变。预算增长由 Target 根据冻结配置决定，调度、退避、次数、执行 ID 和计量仍属于 Evaluator。每次失败执行均记录用量；确认终止的超时在显式失败计分策略下可有限重试，未确认终止仍抛 ExecutionUncertain。Target 可通过 usage_metric 声明将本题所有执行请求的已知 Token 总和用于成功项成本指标，避免只计算最终成功请求。

Gate 投影追加 usage_complete 布尔值，不暴露私有输出或原始调用；任一 Validation 项失败或此前任一请求用量不完整时，AgentGate 拒绝晋升。read_report 的失败列表仅含 task_id、重复号、状态、阶段、重试数和原因类别；不复制参考答案、题面或私有评分错误。

## 1. 范围与职责

TargetAdapter 负责运行被评估对象，BenchmarkAdapter 负责组织任务、准备任务环境、判分和定义指标汇总规则。Evaluator 固定评估计划，协调执行与判分，校验结果并生成报告。Gate 算子消费完整且可比的正式结果，决定接受或拒绝候选。

Rollout 算子选择 Train 任务或申请复用已有反馈，底座校验后执行评估或读取有效结果。Rollout 反馈可以来自代码、文档产物或 Harness 执行，不要求包含 Agent 对话轨迹。

一次评估按以下顺序进行：建立评估关联与计划，准备指定快照和任务环境，执行任务，保存输出与必要证据，判分，校验并汇总，保存终态报告。多个任务可独立完成；单项的原始输出在判分前保存，判分失败时仍可追溯已完成的目标执行。

## 2. 核心对象与不变量

一次 evaluation 绑定快照、用途和固定计划。逻辑评测项由任务 ID 与预定测量序号定位；执行和判分的恢复序号与测量序号分开。报告保存实际判分、失败计分、原始状态与覆盖率。

### 2.1 评估身份与可比条件

每次评估使用独立的 `evaluation_id`，关联 `run_id`、适用的 `attempt_id`、`snapshot_id`、用途及 split。执行前固定任务清单和内容身份、重复测量次数、适用的随机种子、判分规则及配置、相关运行条件和恢复配置。同一版本的多次评估分别保留。

根版本基线和最终 Test 审计可以没有 `attempt_id`。其他 attempt 复用评估结果时增加引用，不改变原评估归属。未结束评估续跑沿用 `evaluation_id`；已保存评估终态后独立重评使用新标识。同一标识对应不同快照或评估计划时报告身份冲突。

父子结果可比要求任务内容、判分规则、失败计分规则和影响被比较指标的运行条件一致。正确率比较需固定测试与执行限制；耗时比较还需固定相关硬件、并发和计时口径。一次 run 的正式 Validation 评估沿用固定设置，并在结果中关联这些设置。快照身份单独记录，不作为要求父子相同的比较条件。

Benchmark 定义指标名称、单位、优化方向、汇总规则及失败计分方式，Evaluator 校验并执行。失败计分规则在评估开始时固定并保存。代码优化 Benchmark 还需声明正确性失败如何参与统计、计时范围、预热、重复测量及统计方法。框架保留原始指标，不将所有指标统一折算为单一标量。

### 2.2 不变量

- **I-1** 数据集划分与反馈可见性分别管理；私有判分资料不作为 Target 输入，Test 不进入演进反馈。
- **I-2** 已结束评估保持原结果；独立重评使用新 evaluation_id，续跑沿用原身份与条件。
- **I-3** 每个计划项只贡献一次正式结果；故障重试不增加统计分母。
- **I-4** 缺失评分按 Benchmark 固定失败规则处理，原始失败状态、原因和实际判分覆盖率同时保留。

## 3. 接口与行为

受管评估由执行器按持久化请求的截止时间实施超时控制。方法返回及终止均确认后，不用包含调用方归档和恢复开销的外围耗时覆盖有效结果；elapsed仍如实记录。非受管适配器继续使用外围限时。真实评分超时仍为不可重试设施失败，结束未确认仍阻断恢复，见[S_10](S_10_managed-execution.md)。

`TargetAdapter.execute(snapshot_id, task, timeout=...)` 返回输出、执行事实及可选用量；`BenchmarkAdapter.grade(task, output, timeout=...)` 返回指标或带证据引用的判分对象，`aggregate(scores)` 汇总指标。`Evaluator.evaluate(...)` 固定计划并调度，`operator_feedback(report)` 产生用途对应的反馈投影。适配器超时、错误分类与停止旧执行的责任随接口生效。

定义入口：[evaluator.py](../../../../src/corsi/substrate/evaluation/evaluator.py)、[evaluation_records.py](../../../../src/corsi/substrate/evaluation/evaluation_records.py)、[evaluation.py](../../../../src/corsi/contracts/evaluation.py)、[evaluation.py](../../../../src/corsi/kernel/evaluation/managed.py)。

### 3.1 数据划分与反馈可见性

Train、Validation、Test 是一次 run 内固定的数据集划分。Benchmark 可以加载已有划分，或按固定种子确定性划分。任务 ID 在数据集中唯一，三个划分的成员互不重叠；任务内容身份随划分保存。不同 ID 的语义重复由数据集构建方处理。

Train 用于优化观察和受限探测；Validation 使用固定正式任务集进行接纳评估；Test 在最终版本选定后用于审计。每次 Train 评估可以只选择其中一部分任务，完整性按本次选定任务检查。

任务内部可以保存标准答案和私有判分资料。Benchmark 向 TargetAdapter 提供任务执行所需的输入及环境，将标准答案、隐藏测试和私有判分配置留在判分侧。此边界同时适用于参数和目标执行环境中可访问的文件。

评估完整记录与优化反馈分别组织：

- Train 提供允许用于优化的逐题结果和诊断证据。
- Validation 的汇总指标与接纳建议属于优化算子可读的历史版本信息，由算子实现决定是否使用。底座按固定字段范围提供反馈，隐藏逐题私有资料及可能包含该资料的诊断文本。接纳建议来自对应决策记录，不由记录模块推断。
- Gate 算子获得决策所需的正式父子评估结果。
- Test 结果保存并提供给使用方，不进入演进算子输入。

Gate 阶段独占 validation_feedback 投影：汇总、条件及每题 task_id/repetition/status/scores。私有答案、执行输出与判分诊断不进入该投影，模型阶段继续只读取公开 Train 反馈。

### 3.2 任务输出与证据生命周期

TargetAdapter 的结果包括任务输出、执行事实和可选过程证据。任务输出可以是可序列化数据或产物引用；执行事实包括完成状态、耗时、已知资源消耗，以及错误分类和摘要。过程证据可以是消息轨迹、工具调用、stdout/stderr 或性能分析文件。

代码任务可以返回计算结果与运行耗时，文档任务可以返回文档引用，Harness 可以返回回答和交互轨迹。Benchmark 使用任务输出和必要执行事实判分。可选证据缺失不影响评估完整性；某项证据若是判分必需输入，应在 Benchmark 契约中明确。

执行器负责临时工作区及进程生命周期，快照物化遵循[快照管理规格](S_02_snapshot-management.md)。被判分或正式记录引用的产物必须在临时工作区清理前保存到持久化位置，并关联实际执行的快照和任务。

Benchmark 的判分返回值支持纯指标字典，或包含 `scores` 和 `artifacts` 的对象。后者用 `scores` 保存指标，用 `artifacts` 保存相对运行目录的路径和 SHA-256。判分证据随调用结果持久化，并进入正式评估记录的产物引用；提交正式报告时校验引用的文件及内容摘要。评分恢复复用原结果和引用，证据写入或校验失败时停止提交。判分侧证据留在完整记录中，不通过 Train、Validation 或 Test 反馈交给优化算子。

### 3.3 完整性、失败报告与计分

Evaluator 按任务 ID 和预定重复测量序号检查本次计划。评估结束时，每个计划项都需有唯一的处理结果：实际取得的判分，或按 Benchmark 规则确定的失败计分。原始执行状态分别保留已判分、评测错误、取消和未开始，失败计分不改写这些状态。返回顺序可以不同，重复项、额外项和快照关联错误属于结果契约错误。必需数值指标须为有限值；空任务集不能产生有效评分。

一项重试耗尽后记录错误并继续其他独立项。取消、总时限到达，或共享设施无法继续执行时停止整批调度。结束评估时，未取得判分的计划项按固定规则计入失败分；取消和未开始项同时保留停止原因。报告分别给出计划数、实际判分数、失败计分数、评测错误数、取消和未开始数量。

对于零分表示失败的指标，缺失评分默认按 0 参与汇总，统计分母为全部计划项。对于耗时等零值不表示失败的指标，由 Benchmark 定义与指标语义一致的失败计分和汇总方式。报告保存采用的规则、统计分母和实际判分覆盖率；实际判分覆盖率为实际取得判分的项目数除以计划项目数。答案错误但已取得判分的项目计入实际判分数。

存在失败计分时，报告提醒其数量及原因，并保留失败阶段、重试次数和已有输出。失败计分与实际取得的判分分别标识，使使用方可以按用途筛选原始事实。

正式评估完整性表示全部计划项都有明确的判分或失败计分结果，且报告通过任务关联与指标校验。父子报告完整并采用相同评估条件和失败计分规则时，汇总指标可以进入 Gate，包括含有设施失败计分的报告。实际判分覆盖率不足本身不阻断接纳决策。运行取消、预算和截止时间是否允许继续推进，由 S_07 管理。

### 3.4 Benchmark 准备交接

通过 [S_11 Recipe 与公共装配](S_11_recipe-assembly.md)，Benchmark 接收已校验配置及受控产物保存能力，加载或生成固定任务、准备资源并返回可持久化结果。

准备结果包含任务 ID、内容身份、所属划分、公开输入及资源引用，以及私有判分资源和影响评估可比性的条件。框架核对这些结果和引用后保存完整准备事实。公开任务仍不含标准答案或隐藏测试；私有资料保留在判分侧，资源访问规则沿用第 3.1 节。

已有划分直接采用，需要生成或切分时由 Benchmark 使用固定配置完成；框架不再重划任务。已保存的准备结果在恢复时复用，不以重新生成的数据替代原计划。任务缺失或资源关联错误明确报告，不能仅凭生成参数相同认为内容一致。

Python 入口为 `BenchmarkAdapter.prepare(config, context)` 类方法，返回 `PreparedBenchmark`；判分实例经 `from_runtime(config, runtime)` 绑定已保存准备结果。准备上下文提供运行关联、截止时间和产物保存能力；Target 的运行上下文只含公开任务资源及执行条件。具体类型及编码见 [Recipe 技术方案](../../designs/active/D-20261105-1541-recipe-assembly/design.md#55-benchmark-准备)。

该入口负责运行级任务与资源准备，不创建 Kernel、不选择算子，也不扩大 Scope。每项执行前的初始环境恢复和临时工作区生命周期继续由评估及受管执行流程管理。初始化中断的提交和恢复规则由 S_11 维护。

显式评估的调用用途与任务划分分别保存。Train、Validation、Test 仍确定数据及反馈边界；`metadata.invocation=manual` 标记由使用方发起的评估。这类结果保留在完整归档和报告中，不作为优化历史、Rollout 缓存或演进的正式 Gate 依据。评估 ID 冲突和恢复规则见 [S_12](S_12_unified-cli.md)。

## 4. 生命周期与跨模块交接

以下条款定义操作顺序、持久化完成点和失败后的责任归属。

### 4.1 超时与有限重试

时间限制按场景配置。TargetAdapter 和 Benchmark 的场景配置分别提供执行、判分超时默认值，开发者可覆盖；启动评估时需解析出有限的有效值。整次评估总时限可选，设置后在评估开始时确定固定截止时间并持久化，覆盖执行、判分、退避及停机等待，重试和重启不刷新。已有 run 截止时间同时约束评估。单次重新执行的超时不得越过适用的总截止时间。具体秒数由场景确定。

每个逻辑评测项由任务 ID 和预定重复测量序号定位，默认最多额外恢复两次，执行与判分恢复共享该额度。开发者可配置 `max_retries`，设为零时禁用。退避默认初始上限为 1 秒、每次翻倍、最大上限为 30 秒，每次在零到当次上限之间随机等待。服务要求的等待时间在剩余总时限内遵守。上述配置在评估开始后固定并记录。

Evaluator 根据执行器或适配器的明确错误分类决定恢复动作：

- 目标执行因可恢复的设施故障失败时，只重新执行该评测项。
- 已保存目标输出、判分服务暂时失败时，保留原输出，只重新判分。
- 结果写入失败时，使用记录模块的幂等机制处理，不重新执行目标或判分。

答案错误、产物不合格、候选确定性错误，以及 Benchmark 已规定为任务失败的超时，按判分协议处理。配置错误、需要修复的依赖缺失和用户取消不自动重试。无输出时先依据执行事实确定是有效任务失败还是评估故障，不能仅凭输出为空判定可重试。

重试次数耗尽或整次评估时限到达后停止恢复。一次恢复取得有效判定即结束该项，低分不触发继续重试。适配器使用的 SDK 重试次数和超时应显式配置，避免底层重试与评测项恢复无约束叠加。

重新执行目标前，通过 [S_10](S_10_managed-execution.md) 确认旧执行结束，并由适配器恢复该项的初始环境。无法安全重复的外部操作返回不可重试错误。评估内部恢复沿用 `evaluation_id`，每次调用保留序号、原因及证据；Benchmark 预定的多次测量与故障恢复次数分别记录。

调用执行序号和恢复计数在启动前持久化，跨进程续跑沿用累计值。已保存开始记录但无法确认实际启动的调用，核对后需要重跑时占用下一次恢复额度。重复提交同一次执行结果不增加次数，内核不在评测项恢复外再套整批自动重试。

### 4.2 缓存复用与 Train 探测

缓存必须匹配父本、任务内容、运行、评分、重复测量、种子及超时条件；只允许完整批次复用。缓存引用不触发执行或重复计量。TrainProbe 使用固定父子与 Train 任务范围，经同一受管 Evaluator 执行；完整报告中的设施失败不作为小批改善证据。

### 4.3 记录与模块衔接

Evaluator 产生任务、评估及恢复事实，内核协调正式保存，持久化沿用[版本记录规格](S_04_version-records.md)。先保存详细产物，再保存引用；已完成项及时保存，不等待整批成功。记录写入失败按记录契约停止推进并处理。

重试的全部事实和资源消耗保留，最终指标中每个逻辑评测项只贡献一次结果。目标执行耗时与恢复造成的总开销分别表达，避免将退避等待混入算子性能指标。跨进程恢复由内核和执行器依照[持久化运行规格](S_07_kernel-runtime.md)协调。

恢复未结束的评估时，核对原计划、产物关联及旧执行状态，复用已持久化的项目终态，包括已确定的失败计分。目标输出已保存而判分未完成时只补判分；从未启动的项目正常首次执行，已启动但无可复用输出的项目按剩余恢复额度处理。完整执行结果已保存但正式记录未提交时，校验后完成原提交，不凭临时文件存在推断成功。预算耗尽或截止时间已到时，保留已有结果、报告未完成范围，并按“完整性、失败报告与计分”节结束评估。

## 5. 适用限制与兼容性

单次评估内的评测项按冻结顺序推进；不同受管调用的评估可并发共享执行额度，见第 7 节。任务语义重复由数据集构建方处理。Task 输入与判分资料分离是适配边界，外部执行的系统隔离范围见 [S_10](S_10_managed-execution.md)。Benchmark 的具体数据、数值容差和计时参数由场景维护。

## 6. 关联与验收

[评估方案](../../designs/proposals/D-20261105-1420-evaluation-engine/design.md)说明评估管线与反馈投影，[持久化执行方案](../../designs/active/D-20261105-1420-kernel-runtime/design.md)说明其执行与恢复底座；[规格索引](../INDEX.md)提供相邻模块契约。下列场景是验收要求，测试执行结果单独记录。

实现需通过以下可观察场景验证职责边界及异常行为。执行超时与进程终止应在实际执行环境验证，接口模拟不足以证明后台执行已结束。

- 相同评估流程可以接收代码结果、文档引用和 Harness 轨迹；不含消息轨迹的合法结果可正常判分。
- Target 获得必要任务输入，无法通过提供的参数和工作区读取私有判分资料；优化历史可读 Validation 汇总与接纳建议，无法读取 Test 反馈。
- Train 只选择十项时按这十项检查；乱序返回和缺少可选日志不影响完整性；重复、额外或错误关联结果被识别。
- 十项均有有效判分、部分答错时，评估完整；一项设施失败时，仅恢复该项的失败步骤，保留其他九项。
- 判分重试复用原目标输出；获得零分后停止重试；配置次数与时间上限均可终止恢复。
- 十项零分表示失败的评测中，九项各得 1 分、一项设施故障且恢复耗尽时，均值为 0.9，统计分母为 10，实际判分覆盖率为 90%；保留故障、补零标识和提醒，完整且可比的报告可以进入 Gate。
- 耗时等指标使用 Benchmark 声明的失败规则；失败计分不使缺失测量成为零耗时的最优结果。
- 完整性与实际判分覆盖率分别表达；相同任务但不同失败计分、判分或关键运行条件不能直接作为可比结果。
- 产物在临时工作区清理后仍可读取；重试事实与开销完整保留，汇总样本数不因重试增加。
- 进程中断后沿用原评估身份、计划、恢复计数和截止时间；已完成项不重跑，已有输出只补判分，已终结评估不被覆盖。

验证入口：[test_evaluator.py](../../../../tests/substrate/test_evaluator.py)、[test_evaluation_resume.py](../../../../tests/integration/recovery/test_evaluation_resume.py)。

## 7. 并发调用中的评估隔离

单次 Evaluator 继续按已冻结任务顺序保存逐项结果；多个 Rollout 的后处理可以同时在同一协调者中推进。每个评估分别创建 ManagedEvaluation 和 Evaluator，保留独立的 evaluation_id、最后执行证据与记录器，不能在调用之间共享可变恢复状态。Target/Benchmark 的实际工作使用相同受管执行器，统一受 S_10 的执行额度约束。

Rollout 后处理继续用原 `evaluation_id` 读取同一计划、任务及条件。某一题 execute 输出已提交而 grade 未完成时，确认旧执行已结束并允许继续后，用该输出继续判分；已提交的样本或终报告直接复用。执行输出缺失时按现有 execute 恢复与重试规则处理。是否继续派发受 [S_07](S_07_kernel-runtime.md#72-停止与恢复) 约束；实际执行额度由 [S_10](S_10_managed-execution.md#81-等待子调用时的额度) 管理。 [单题中断与复用测试](../../../../tests/integration/recovery/test_evaluation_resume.py)

## 8. ACE 派生题评分

原 S_12 的 ACE 多轮反思评分由 ACE 非零演进的 `ACEReflectionBenchmark` 包装选中的答案评分器。原任务映射存为带摘要的私有引用；原始输入须完全一致。派生只允许 Train 使用固定反思前缀、反思文本和完整原题，保持其他字段不变并核对派生 `content_id`，输出继续绑定任务、内容和 repetition。仅在评分局部副本恢复原题身份。Validation/Test 禁止派生；篡改私有引用、改题、错配输出或越界为 fatal。Worker 无权读取私有映射，旧冻结评分器及既有失败不自动改写。 [实现](../../../../src/corsi/adapters/benchmarks/ace_reflection.py) · [评分修复记录](../../bugfix/corsi/B_20261113_1423_ace-reflection-grading.md)

## 通用共享 rollout 调度

Evaluator.iterate在逐项持久化与恢复协议上暴露一次待执行工厂批次；evaluate继续提供原串行入口。Kernel通过既有Coordinator将多个独立评估的工厂合并调度，evaluate_many的parallelism必须为正整数且不超过受管调用和Worker容量，不新增线程调度器。每个评估保留独立ID、任务、快照、原期限和恢复事实，队列等待消耗其期限；结果按请求顺序返回。重复ID在派发前拒绝，致命失败停止同批在途执行。

## 7. 并发调用中的评估隔离

Rollout 算子退出并确认结束后释放其执行额度，后处理中的 Target 和判分调用分别申请额度。后处理未结束时逻辑调用仍占 calls 名额，最终调用结果在整个后处理完成后保存，详见 S_21。已有完整样本、目标输出、判分和最终报告按原 evaluation_id 恢复，不因外层批次重建重新抽样或重复计分。

## 通用rollout并发接入

群体编排的rollout_workers与optimization_workers独立；前者交给Kernel._evaluate的parallelism执行选定任务，后者限制Optimize的runtime.map。平台Coordinator仍是唯一派发器，ProcessExecutor仍负责执行身份、原截止时间和清理证明；不是另建领域调度器。默认rollout_workers=1不增加旧配置字段，保持原串行身份。

Evaluator的可选parallel_runner连接已有Coordinator.run_calls；每个评估项通过ManagedEvaluation.iterate请求Target/Grade执行，主线程串行保存call_started、call、item与用量。报告按任务/重复次数输入顺序聚合，完成顺序不改变评分；保存的parallelism是执行计划，不进入评分条件。已提交终态项恢复复用，未结束执行先核对归属。致命故障/取消停止新派发并清理已派发同批执行。直接调用Evaluator却没有受管协作runner时，parallelism>1明确拒绝。

配置并发不得超过平台调用/活跃执行容量；不以线程并发写EvaluationRecorder。具体任务规则、动作与评分不进入此调度能力。共享跨进程资源slot只负责准入，用于将正式执行与任务声明的本地调用合并限流，等待计入原墙钟，不改变Gate。


## 多候选共享 rollout 容量

OrchestrationRuntime.evaluate_many(requests, parallelism=N) 接收各自含 evaluation_id、snapshot_id、split 及可选 attempt/tasks_override 的请求，按输入顺序返回报告。N 为正整数，不超过内核的受管 call/worker 容量。重复评估ID在派发前拒绝。

每个评估保留独立条件、截止时间、逐题记录和报告。Evaluator.iterate 只暴露当前计划的题目工厂；Kernel 将各计划工厂展平交给现有 Coordinator.run_calls，再按原顺序归还结果。报告仍校验 task/repetition/snapshot 身份。串行 evaluate 和 parallelism=1 保留顺序语义，不增加线程池或任务专用调度器。

不可恢复错误或取消共享停止信号，阻止剩余候选派发，并让执行器确认在途进程退出。已经提交的题目和报告按原ID恢复；批次不是新的评分或准入权威。各评估 total_timeout 仍是墙钟限时，包含计划建立后的排队等待，不重新赠送时限。


## 可选 Benchmark 批次派发

Benchmark 可通过 batch_dispatch_enabled(config) 声明批次派发，并由受管 plan_evaluations(requests) 交付与请求等长的 JSON 分配项，包含非负整数 wave、phase。框架在执行前归档冻结计划，按 wave/phase 顺序组织独立 evaluate，保留请求顺序与单项记录。evaluation_dispatch 经 runtime 交给具体 Benchmark，评分业务由适配器决定；未启用的 Benchmark 不增加规划调用。dispatch_group 可将同一对照的多个测量绑定成同一资源、不同阶段。计划恢复复用已有结果，不重查/改派已开始测量。
