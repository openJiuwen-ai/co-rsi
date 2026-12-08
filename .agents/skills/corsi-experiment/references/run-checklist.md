# 实验参数与报告检查

本检查将配置声明与实际生效值分开记录。启动前决定入口、调用规模和预算，执行后以请求元数据、运行记录和报告核对结果。准备与恢复的执行入口见 [experiment_run.py](../../../../src/corsi/run/experiment_run.py)。

**本文结构**

- 预检与启动决策
- 预算、时限与恢复身份
- 启动前参数表
- 两类预算与调用数量
- 推荐起点与来源
- 执行后实际生效值
- 报告与失败解释

## 预检与启动决策

启动按“数据校验 → 最小进程范围自检 → 组件校验 → 完整环境检查 → 资源准备”执行。前四项通过前不创建业务目录、下载、捕获快照或调用模型。组件导入和校验会执行可信插件代码，执行隔离由所选后端提供。Experiment 先生成内存 Recipe 和资源计划，准备后核对实际资源。每次启动重新预检当前环境。

普通 doctor 只读，不导入插件或启动子进程。常规启动检查用 `doctor --recipe/--experiment CONFIG --components --format json`。--components 包含最小自检及组件校验，不准备数据或调用模型。--active 只增加最小进程自检。--deep --image IMAGE 会创建并删除测试容器，必须使用明确的已有本地镜像。--probe-model 会发一次可能收费的最小请求。存在多个模型引用时用 --model-ref 明确选择。主动探测仅在已有授权范围内执行。

JSON stdout 是单个对象，checks 中逐项读取 id、status、required、reason、remediation、blocked_by 和脱敏 evidence。

| 结果 | 操作 |
| --- | --- |
| pass | 本项通过，继续检查依赖项 |
| warn | 说明尚未验证或已知限制；普通模式允许继续，--strict 将警告映射为失败。核对风险是否符合用户约束。 |
| fail / 必需项 blocked | 停止依赖操作；先修复 reason 指出的输入或 blocked_by 的前置失败，再复查 |
| skip | 未请求或不适用，记录跳过原因 |

CLI 的 0 表示命令完成，1 表示运行/环境失败、必需项阻断、清理未确认或 strict 警告，2 表示参数/配置错误，130 表示取消且已确认受管执行停止。配置错误优先，但仍需读清理残留和 blocked 项。读取失败运行的报告也可能返回 0；失败计分形成完整评估也可能返回 0，模型成绩和实验完成范围由评估记录与终态说明。

校验失败只保留输出诊断，不创建 output/_debug/reports；资源准备开始后的失败才可能保存本次 _debug。已有目录不因校验失败被改写。input.resources 只检查组件声明的输入；未声明时明确报告未检查。组件元数据错误、缺输入、缺凭据分别处理，修复所选后端的配置。

## 预算、时限与恢复身份

缺必要模型价格时 doctor 给 warn，装配记录费用限额停用原因；报告应同时展示 configured_cost_limit、effective_cost_limit、cost_limit_ignored 和原因。价格文件缺失或损坏仍是错误。用户要求费用上限时，先补齐价格或取得替代预算约束，再核对实际生效限额。none 的未计量范围与 external/gateway 缺用量均须报告，已知小计与完整性分别展示。

所有时间单位为秒。run/评估 total_timeout 为 null 表示没有该层总时限，但单次执行和阶段仍有自己的有限时限；token_limit/cost_limit 为 null 表示未设置该类限额，0 表示立即达到限额。配置预算按已记录消耗检查；提高输出上限后仍使用已授权总预算。

loop.stage_overrides 可按 select/rollout/diagnose/optimize/filter/gate 设置 `{timeout: 正数}`，未覆盖者继承 stage_timeout；不支持阶段独立重试或预算字段。同一逻辑调用的首次执行、重试和恢复共用已保存的截止时间；同阶段的不同调用分别记录。重试需要错误可重试、组件 retry_safe、尚有次数及剩余时间；截止时间到达后结束该调用。

恢复使用原目录与保存身份。恢复不重新准备数据，也不重置累计用量或总时限。环境变量仍须满足启动检查。仅查看结果时使用 report 或现有 Experiment 报告，无需凭据。实现、行为配置、数据或价格策略变化时新建运行。身份冲突时保留原运行，定位配置或实现差异后选择恢复或新建。取消后等待受管执行结束。出现 ExecutionUncertain 或进程归属未明时保留现场，核实执行身份和终态后再继续。

显式 eval 的 evaluation-id 在本 run 内唯一。自定义 ID 避开内核保留的 baseline、test-audit 和 attempt- 前缀。同一 ID 只恢复相同快照、split 和条件。新 ID 会新增评估与用量。手动评估保存在报告中，不自动成为演进的父本 Gate 依据。Test 仅在演进结束后评估最终可接受版本。

只做冻结评估时，配置 loop.max_attempts=0，并使用独立目录执行 `python -m corsi evaluate --config CONFIG --output DIR`。恢复使用 `run --resume --output DIR`。冻结评估直接评估冻结根版本的 Test，不执行演进。冻结评估使用独立运行身份。

## 冻结迁移

迁移实验使用新的 Experiment 配置与输出目录。`transfer_from` 指向已完成且可读的源 run 目录，相对路径按配置文件位置解析；`loop.max_attempts` 必须为 0。使用 `evaluate --config CONFIG --output DIR` 对迁入后的冻结根版本做 Test 评估。

`transfer_resources` 选择源运行声明支持的资源类别，例如 prompt、skill、tool、code、config；只填写所需且实际声明的类别。未指定该字段的旧迁移方式仅复制 system Prompt。资源迁移校验固定 harness 资源、原 Target adapter、Task 模型引用与执行预算；冲突时保留源运行并报告具体差异。迁入的是资源，目标数据上的评分必须重新产生。

## 启动前参数表

在实验配置说明或运行记录填写下表或等价说明。配置位置是查找入口，需按所选实现补齐具体字段和来源。不适用写 N/A，未知写待核实。下列路径均相对 CORSI_ROOT。

| 参数 | 配置位置 | 推荐起点 | 实际生效核对方式 |
| --- | --- | --- | --- |
| 模型引用 | Experiment agent.backend、agent.target/worker；Recipe target.adapter.config、models 与阶段绑定 | 分别确认 agent/harness、Target、Worker 的模型职责 | 对照解析配置、运行身份及脱敏请求模型；凭据只记录变量名 |
| Target 输出上限 | agent.target.max_tokens 或 target.adapter.config.max_output_tokens 等；候选配置 | 按任务需求和运行约束选值；仍不确定时可默认采用已核实的最大输出长度，详见[选值顺序](#推荐起点与来源) | 对照实际请求上限、候选值、provider 限制与 adapter cap，记录取小/覆盖/拒绝关系 |
| 目标轮数 | harness/候选支持的 max_turns 等 | 按任务；无此配置写“上游行为/不可配置” | 读取后端能力和实际模型/工具事件 |
| 单题时限 | Target/adapter timeout；evaluation.execution_timeout | 按任务类型表 | 对照归一化配置、adapter cap 与执行 deadline；核对超时/取消记录 |
| 评估总时限 | evaluation.total_timeout | 按任务类型表，容纳题数、repetitions 与评分开销 | 核对评估 deadline、完成题数及耗时 |
| 运行总时限 | loop.total_timeout | 按任务类型表，容纳全部评估和阶段开销 | 核对运行 deadline 与终态原因 |
| 总预算 | loop.budget.token_limit / cost_limit、价格配置 | 按授权和预计调用量计算 | 核对累计 tokens、known_cost、完整性及停止原因；价格未知时标注费用未知 |
| 并发上限 | loop.concurrency.max_operator_calls / max_active_workers | 按独立调用数量、资源与预算设置正整数 | 核对保存配置、调用与执行记录；并发在途消耗可能超过软预算 |
| 演进次数 | loop.max_attempts；Experiment training.num_epochs/batch_size 等推导输入 | 按实验目标；baseline 不需要候选演进 | 对照解析后 max_attempts 与实际 attempts；0 仍有 Gate baseline |
| 题数与划分 | Experiment benchmark；Recipe evaluation.benchmark.config 与数据 provenance | 授权的最小接入样本，再扩至正式规模 | 逐 split 核对任务 ID、实际题数、划分来源，标明官方或自行划分 |
| repetitions | evaluation.repetitions | 按统计目的显式选择；冒烟避免无意重复 | 核对逐题 repetition 记录与完成数 |
| recovery 重试 | evaluation.recovery.max_retries 及 delay；adapter retry_safe | 按可安全重复执行能力选择 | 记录真实重试次数与恢复身份；与后端内部重试分开 |
| stage timeout/retries | loop.stage_timeout、loop.max_retries；阶段配置 | 按阶段开销与安全性选择 | 核对阶段耗时、deadline、重试记录及失败原因 |

## 两类预算与调用数量

操作/开发预算控制执行任务的 LiteAgent。Target 预算控制被测模型。两类预算分别配置。Target 输出上限、单题时限、评估总时限、运行总时限分别配置。同一请求的输出上限取相关上限的最小值。时间受单题上限及评估、运行剩余时限共同约束。先解析覆盖关系，再核对实际生效值。推理 Token 可能占用输出预算，须按 provider 验证。

框架当前使用软预算：开始新工作前检查已记录用量，在途调用可能超额。未知用量与未知费用分别标注。缓存计量按真实 provider/harness 语义验证，按 provider 的包含关系累计缓存 Token。

启动前先计算计划新增的 Target 执行次数，再估算内部模型调用及费用。下表适用于普通串行/单链路径；population/ACE/AHE 的验证评估路径不同，需按所选编排另行核对。每项使用对应评估的 repetitions；只有存在显式、可核对的评估复用事实时，才扣除对应调用。

| 评估项 | 计划 Target 调用数 | 复用条件 |
| --- | --- | --- |
| Gate baseline | gate 题数 × repetitions | 新 run 计一次；恢复时已完成且可复用的评估不重复计数 |
| 每个 attempt 的 Train | 本次计划 train 题数 × repetitions | 复用已有有效评估的部分不计新增调用 |
| 每个进入 Gate 的 attempt 的父本 Gate | gate 题数 × repetitions | 当前普通 Kernel 为每个 attempt 使用新的 attempt-N:parent-val 评估；不复用 baseline 或其他 attempt 的父本 Gate 作为同一评估 |
| 每个 attempt 的候选 Gate | 本次需评估的候选数 × gate 题数 × repetitions | 未进入 Gate 的候选不计；已有有效评估可复用时不重复计数 |

普通路径的 Gate 相关计划 Target 调用数 = 新增 Gate baseline + Σ每个进入 Gate 的 attempt（新增 Train + 父本 Gate + 候选 Gate）。未进入 Gate 的 attempt 若已执行 Train，其新增调用仍须另加，才能得到完整 run 的计划调用数。复用须符合评估身份与有效性要求，普通路径的 baseline 与父本 Gate 分别计数。

显式 eval、其他评估和最终留出各按其计划题数 × repetitions 另加，复用部分不重复计数。重试、探测及 Worker 调用分别另计；Worker 调用不并入 Target 调用数。

一次 Target 执行可能含多次模型/工具交互。需按 harness 内部步骤、输出上限和历史用量估算范围。调用数量或费用无法落在授权范围时，停止真实执行并询问。

## 推荐起点与来源

**输出上限以能正常、稳定运行作为选值前提。** 先从服务文档或可靠模型元数据核实模型/API 的最大输出长度，并记录来源。上下文窗口限制输入与输出的总长度，与最大输出长度分别核对。

按以下顺序确定实际值，记录选值依据和限制来源：

1. 用户已指定时，在模型/API、上下文及 harness/adapter 的限制内采用该值。存在冲突时说明限制来源并调整配置。
2. 用户未指定时，结合任务输出需求、上下文容量、预算和已有实测结果选值。仍不能确定合适值时，可将已核实的模型/API 最大输出长度作为默认值。
3. 已知限制不允许该默认值时，采用已确认可用的值。最大输出长度无法核实时，将上限标为未知，使用已确认可用的值并说明依据。

运行后，结合结束原因、实际输出量、推理 Token、耗时和费用调整后续配置。输出达到上限时，先定位实际生效的限制，再决定调整数值。输出额度须满足任务中的推理和工具交互需求，结合完整交互过程确定。提高单次输出上限仍受用户总预算和调用次数约束；配置变化按运行身份规则使用新目录。

时限单独使用下表的配置锚点，不用于推导 Target 输出上限。路径相对 CORSI_ROOT。

| 任务类型 | 单题时限 | 评估总时限 | 运行总时限 | 时限锚点与建议范围 |
| --- | --- | --- | --- | --- |
| 短文本/QA | 300–600 | 420–900 | 3,600–14,400 | config/profiles/_base/liteagent.yaml：Target timeout 600、运行总时限 14,400；flashrsi.yaml：Target timeout 300；其余为任务起点，需实测 |
| 多步 Agent/工具/代码 | 600–1,800 | 1,800–7,200 | 7,200–21,600 | config/profiles/_base/evolution.yaml：评估/运行总时限 7,200/21,600；其余为任务起点，需实测 |
| 长时性能/远端执行 | 1,200–5,400 | 3,600–7,200 | 21,600 以上 | examples/cannbench_operator/recipe.yaml：执行/评估/运行时限 5,400/7,200/21,600；其余为任务起点，需实测 |

flashrsi 的 420 是单题 execution_timeout，评估总时限使用 evaluation.total_timeout。Worker 和开发侧的输出设置不会自动传给 Target。时限表只提供配置锚点，实际时限按配置与运行记录核对；适配器自设限制须说明来源和调整方式。

## 执行后实际生效值

核对请求元数据与运行证据中的模型、Target 输出上限、单题时限、评估总时限、运行总时限、题数、repetitions、重试次数、attempts 和实际用量。对每项记录声明值、实际生效值和证据位置。只有 YAML 而无运行证据时标为未验证；触发上限的验证另行记录。保留脱敏元数据，不保存原始请求或完整私有内容。

声明值与实际生效值不一致时，停止后续执行并报告差异。定位配置继承、候选配置、adapter cap、provider 限制或运行身份，确认原因后再决定新建运行还是按原身份恢复。

## 报告与失败解释

Recipe 使用 `python -m corsi report --output DIR`；Experiment 才有首页/README 和 reports/。读取 status/reason、evaluations 的指标、覆盖率、usage 与完整性字段，并按当前报告结构定位原始评估记录。指标名由 Benchmark 声明，按实际返回字段读取。

报告按下表区分业务成绩、执行完整性与设施故障。

| 条件/类型 | 核对动作 | 结果解释 |
| --- | --- | --- |
| 模型答错 | 检查 graded 状态、指标与评分证据 | 有效评分中的答错，按评分结果报告 |
| 输出截断 | 检查结束原因、输出上限与答案完整性 | 区分模型输出达到上限、捕获截断和执行超时；单列对评分影响 |
| 用量不完整 | 检查 token/cost 完整性、cache/total 与价格依据 | 费用记录缺失时标注未知；requires_usage 下按契约解释设施失败 |
| 清理失败 | 检查进程/容器归属与结束确认 | 清理未知时暂停后续执行，先确认结束状态 |
| 预算停止 | 对照 reason、累计用量、时限及完成范围 | 预算停止时核对实际完成范围；attempt_limit 应结合计划 attempts 解释 |
| 评估不完整 | 对照计划与已完成题数、repetitions、失败项 | 分别报告已完成成绩与缺失范围 |

报告的“完整”表示所有计划项都有判分或明确失败计分，并通过身份与指标校验。检查 valid、failure_scored、取消/未开始数量及实际判分覆盖率；失败计分按全部计划项参与分母。空任务集不能产生有效评分。

最终输出入口选择、参数差异、计划/完成数量、终态与失败分类、用量/费用完整性及证据位置。若曾修复缺陷，明确真实调用已复测或未复测；算法收益单独通过对照实验评估。
