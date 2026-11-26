# 真实后端接入检查

最小模板展示离线接口，不覆盖外部 harness 的所有结果与用量语义。真实接入先核对目标仓库的 evaluator 和所复用基类，再确定实现与验证方式。常规接口规则在本文件给出。只有扩展框架或出现版本冲突时，才按共享规则末尾的入口查阅规约。

**本文结构**

- 适配接口与准备结果
- 用量来源与失败交接
- 真实响应样例
- 参数交接
- 推荐起点
- 配置与入口
- Experiment 接入全流程
- 冒烟范围
- 交付验收

## 适配接口与准备结果

从对应最小模板开始，只实现本次角色。以下方法在目标仓库的可导入模块中定义；组件 normalize_config 返回新配置，from_runtime 使用框架已保存的运行资源，不重新下载或重划数据。

| 角色 | 常规接口与交接 |
| --- | --- |
| Target | 声明有限正数 execution_timeout；实现 normalize_config(config, *, base_dir)、from_runtime(config, runtime)、execute(snapshot_id, task, *, timeout)。execute 返回可序列化的 output、status、有限非负 elapsed；读取指定快照，不以当前源目录替代候选。task 提供 task_id、content_id、split、public_input 及 repetition/seed。 |
| Benchmark | 声明 grading_timeout、grader_id、runtime_id、metrics、failure_scores；实现 normalize_config、prepare(config, context)、from_runtime、grade(task, output, *, timeout)、aggregate(scores)。grade 接收 Target 的完整返回对象；指标名称与 primary_metric/metrics 一致，数值有限。 |
| Worker | 客户端实现 normalize_config，并可用归一化 config 构造。普通模型路径提供 async invoke，接受实际算子传入的参数；最小模板接受 messages，返回含 content、response_model、usage_metadata 的对象。仅在调用者需要时提供 stream。原生 Agent 的 ask/edit 与 agent_usage 协议使用 AgentClient 作为参照，不能将 Target.execute 直接当 Worker。 |

Benchmark.prepare 返回 schema_version=1、tasks、public_artifacts、private_artifacts、conditions。每项任务包含 task_id、content_id、split、public_input；ID 唯一，train/val/test 成员互不重叠。conditions 固定 grader_id、runtime_id、metrics、failure_scores 及 execution/grading 条件。使用 context 的产物保存接口生成路径与摘要引用，结构参照 benchmark_min.py；答案引用放入 private_artifacts 和评分条件，不能放进 public_input。

metrics 为每个指标声明 unit、direction、aggregation、zero_is_failure。零分代表失败的指标可用默认失败分；耗时等零值不代表失败时，显式定义 failure_scores 与适用汇总方式。恢复复用已保存任务和准备结果，不因种子相同就重新生成。grade 可返回纯指标映射，或 scores/artifacts/public_feedback 对象；artifacts 使用相对运行目录的路径和 SHA-256，并保持评分侧私有。

## 用量来源与失败交接

为组件明确声明 metering，或在组件引用的 module/name/config 同级配置该值；显式配置优先于类声明。该选择随运行身份固定，不因某次响应恰好有 usage 就切换。

| 来源 | 接入要求 |
| --- | --- |
| external | 适配器报告实际可见用量。Target 的 token_usage 包含 usage、provider、model，以及已知的 complete、granularity、call_count、scope_id；usage 使用 input_tokens/output_tokens 等归一化计数。内部调用次数不可见时保持未知。 |
| gateway | 使用已有可信网关提供的调用事实和 usage；不能仅设置标记就声称已经接入网关计量。相同作用域的网关明细与外部汇总不得重复计账。 |
| none | 不将输出解释为计量事实，报告 unmetered/warn；适用于无计量能力的黑盒和确定性判分。未声明第三方实现也默认 none；因此有真实用量的接入应显式声明 external 或 gateway。 |

统一 input_tokens 包含缓存输入，output_tokens 包含推理输出。原字段已包含子项时不重复相加，独立字段才按服务协议合并。计数须为非负整数；缺失、无效或不可见字段保持未知，不补零或用字符估算。requires_usage 是独立的 Target 输出要求：true 时缺完整 token_usage 会导致设施失败；false 不等于不计量，也不影响已知用量记录。

实现 retry_safe 只在已证明重复执行安全时声明为 true。临时可恢复故障用 AdapterError(retryable=True)，同时确认旧执行结束；共享设施无法继续时使用 fatal=True。能够正常判分的错误答案返回正常输出，不抛设施异常。失败时将已知执行/用量事实放入 AdapterError 的 facts，避免已发生消耗消失。未知清理状态使用 ExecutionUncertain 并停止，不降为可重试错误。

错误、非法输出、超时和清理分别验证。fatal 设施失败可能使 CLI 只返回错误而没有本次 report JSON；不能为得到报告而弱化失败分类。

## 真实响应样例

每种不同的协议/用量形态至少保留一个脱敏真实响应样例。样例至少覆盖结束事件/结束原因、最终答案、usage 字段及 cache 与 total 的关系、错误字段；不存在的字段明确记录缺失，不补造。测试必须解析该样例并断言归一化用量。其余替身测试可使用合成数据，但字段语义不得与真实样例冲突。

离线模板无法覆盖 provider/harness 的真实 cache/total 语义。Pi 接入曾因 totalTokens 包含独立 cacheRead 而误判用量，说明不能机械套用 input + output，也不能规定缓存 token 都相加。按 provider 的样例证明包含或独立计量关系，再核对 complete/unknown 状态。

样例位置由目标仓库决定。只保留验证所需的脱敏响应结构，不保存密钥、原始请求或完整私有内容；私有评分答案与公开反馈分开保存。

## 参数交接

交付时在适配器 README 或运行记录提供下表或等价说明，不强制新建 PARAMETERS.md。表内填写所选实现的具体值、源码/配置位置和实际生效值；不适用写 N/A，未知写待核实。不能配置的能力必须明确写“上游行为/不可配置”或“适配器固定/不可配置”。

| 参数 | 配置位置 | 默认值/推荐起点 | 硬上限/优先级 | 来源与是否可配置 |
| --- | --- | --- | --- | --- |
| Target 输出上限（max_tokens / max_output_tokens） | Experiment agent.target；Recipe target.adapter.config；候选配置 | 按任务需求和运行约束选值；仍不确定时可默认采用已核实的最大输出长度，详见[推荐起点](#推荐起点) | 核对候选、adapter cap、provider 上限；候选不得突破 cap；说明拒绝、取小或覆盖规则 | provider、上游 harness、适配器分别注明；只列已支持字段 |
| 单题时限 | Target/adapter timeout；evaluation.execution_timeout | 按任务类型与实测 p95 | 相关执行上限取最小值，并受评估/运行剩余时限约束 | 框架评估时限与适配器；固定 cap 写明理由或调整方式 |
| 目标轮数/内部步骤 | 所选 harness/候选配置，如 max_turns | 按任务核实；无配置不推断一次交互 | 说明外层 execute 与内部模型/工具循环的区别 | 上游行为/不可配置时照实写明 |
| context window | 模型元数据、harness 模型配置 | 取所选模型已验证能力 | 核对 provider 限制及 harness 的上下文处理 | 上游/provider；注明配置或仅声明能力 |
| 工具 allowlist | adapter allowed_tools、候选 tools 或对应权限配置 | 按任务最小工具集合 | 候选不得扩大获准集合；记录交集或拒绝规则 | 适配器自选限制与框架权限分别列明 |
| 输出捕获上限 | 进程捕获/adapter 配置或常量 | 按响应体大小实测 | 区分捕获字节/字符上限与模型 token 上限；说明截断行为 | 框架或适配器；常量标不可配置 |
| 用量口径 | requires_usage、usage 解析、报告完整性字段 | 以真实响应验证 cache/total | requires_usage=True 要求完整用量；不能把 unknown 记为零 | “用量来源与失败交接”中的计量规则与 provider 协议；注明声明与运行结果的区别 |
| 环境变量 allowlist | 执行环境、adapter/harness 配置 | 只允许所需变量名 | 核对传入、过滤及 models.json 等文件的插值规则 | 上游 harness（如 Pi 插值行为）与适配器选择分别列明；不输出值 |
| 重试/可重复执行 | retry_safe、evaluation.recovery、loop 重试与后端重试 | 按已证明的重复执行安全性选择 | 各层分别计数；不可安全重复时不能靠加重试解决 | 框架评估/装配规则、上游与适配器；区分可配置次数和能力声明 |

限制来源必须分开：上游 harness 决定内部步骤和模型配置解释方式；框架约束评估、预算配置与身份；适配器选择默认值、硬 cap 和工具 allowlist。冒烟临时值不得未经说明成为永久硬上限。适配器自选 cap 应有理由或可调整方式；缺失时作为交付限制报告。

## 推荐起点

**适配器应让输出上限可配置，并核对实际请求值。** 用户未指定且按任务需求仍无法确定合适值时，可用已核实的模型/API 最大输出长度作为默认值。优先保证能正常、稳定运行，再按上下文、预算和后端限制调整。核实来源、选值顺序及运行后调整方法统一见[运行检查表](../../corsi-experiment/references/run-checklist.md#推荐起点与来源)。

适配交付须说明上游限制及适配器自行设置的硬上限，并给出可用的调整方式。接入冒烟的临时数值不直接成为永久硬上限。上游限制不可配置时，明确报告实际生效值。单题、评估和运行时限分别选择，使用运行检查表的时限锚点，不从时限推导输出上限。

## 配置与入口

Recipe 要求六个阶段绑定。max_attempts=0 不删除这些绑定，也不自动绕过全部能力检查；无 Worker 的配置须满足共享规则中的未使用 optimize 模型能力例外，并通过 doctor --components。模板中的离线 Worker 不是所有真实 Target 都必须使用的组件。

复用 AgentTarget 等会重新调用 normalize_config 的基类时，检查其 from_runtime 调用方式；已解析的路径应可重复处理，不能把基类的 base_dir=None 调用约定推成所有 Adapter 的统一要求。

未注册适配器可先通过 Recipe 的 init/eval/report 验证底层接口。交付目标仅为 Recipe 时无需新增 Experiment 注册；目标包含 Experiment 时继续完成下一节，不以此冒烟替代全流程验收。已有 Experiment 的运行操作使用 corsi-experiment。

### 输入资源声明

有本地输入文件或目录时，通过可选类方法 `input_resources(config)` 声明资源：接收归一化配置，返回 `{field, path, kind}` 列表，path 为已解析绝对路径，kind 为 file 或 directory。只声明实际输入；划分标签、输出位置不列入。无本地输入时返回空列表；未实现方法会在 doctor 中显示该组件输入未检查。

用 `doctor --components` 验证缺失、类型不符及相对路径解析，并确认同名普通字符串不触发文件检查。Experiment 待生成资源由准备计划声明，适配器不能自行标记为待生成；准备完成后仍需验证实际文件。声明检查不替代数据内容校验。

## Experiment 接入全流程

Experiment 将名称和选项转换为数据、候选资源及 Recipe。登记名称只是其中一步；按当前仓库实现检查以下链路，只修改本次接入所需部分。源码路径相对 CORSI_ROOT/src。

1. **确定能力和入口。** 核对 `corsi/adapters/benchmarks/registry.py` 的 BENCHMARKS 和 `corsi/agents/registry.py` 的 HARNESSES，明确新增哪一项，以及 Target、Worker 各由谁承担。Target 能运行不表示同一 harness 已满足 Worker 契约。
2. **完成底层适配。** 实现执行、数据读取和评分接口，先完成离线契约及 Recipe 装配检查。保留真实响应解析测试，并交接具体参数和限制。
3. **接入 Benchmark 准备。** 核对 Benchmark 定义的数据来源、选项、划分、指标、评分器和 profile。让数据准备输出与生成的 adapter config 一致；当前默认装配使用 dataset/manifest.json，不能直接套给只接收 data_root/selection 的实现。检查 `corsi/scenarios/experiment.py` 的计划、来源元数据及预检路径，必要时扩展，不能假定新增字典项即可支持新数据源。
4. **接入 Harness 装配。** 在 `corsi/agents/<backend>/resources.yaml` 按类别列出可优化路径。精确路径、`目录/**` 与一级 `skills/*/SKILL.md` 和现有 Scope 规则共用匹配语义。为 `HARNESSES` 登记 `resource_manifest`、`resources`、`task` 与所需执行选项。runner 实现 `run_task(materialized_dir, task_prompt, working_dir, ctx=None)`，返回 `(answer, trace, UsageStats, error)`。从候选目录加载运行实际采用的资源，通过 `candidate_check` 校验需要保护的内容。对同一题用两份候选写入不同标记，检查上游真正接收的提示词或工具读取结果。检查 wheel 中包含清单与种子，并用安装后的代码准备资源。新接入沿用 `AgentTarget` 的快照与归档流程。
5. **验证公共准备路径。** 提供最小 Experiment YAML，通过 `doctor --experiment CONFIG --components --format json` 和 `prepare --config CONFIG --output DIR`；离线准备使用已有缓存和 --offline。核对生成 Recipe 的实际实现、数据路径、划分和参数，并验证非法名称、选项及缺失数据的诊断。准备成功只证明装配，不证明真实执行。
6. **验证运行并交接。** 在授权预算内通过 `run --output DIR --resume` 执行所选模式，核对评分、用量、清理及 Experiment 报告；根据目标验证恢复或 transfer，不默认扩大调用范围。由 corsi-experiment 承接具体运行操作，明确哪些模式已验证，哪些尚未支持或未验证。

交付分别声明 Recipe 接入和 Experiment 接入的状态，给出对应命令与证据。只做离线检查或只有 Recipe 的真实调用时，不宣称 Experiment 全流程已通过；框架契约需要扩展时遵循目标仓库开发流程。

## 冒烟范围

init 完成准备；run 会执行 Validation baseline，即使 max_attempts=0 也可能调用真实模型。显式 train/val eval 的调用数量由 split 题数和 repetitions 决定，恢复已有 evaluation_id 应核对实际记录。运行前列明将执行的评估及预算，避免额外探测和重复真实请求。

Test 只在演进结束后用于最终可接受版本，不用于绕过失败运行。独立冻结评估需使用框架对应的正式入口与其前置条件；单纯验证接线时不必额外打开 Test。通过报告区分执行完整、模型答对和整体实验成功。

## 交付验收

将离线、真实调用、评分、用量和清理分别给出结论，证据位置由目标仓库决定。真实调用通过只说明接入可用，不说明算法收益。

| 验收段 | 观察对象 | 预期状态 | 证据位置 |
| --- | --- | --- | --- |
| 离线契约测试 | 接口、失败路径、真实样例解析断言 | 契约与归一化用量符合样例语义 | 测试文件及命令、退出码记录 |
| 真实调用 | 模型、请求上限、结束事件、最终答案 | 授权范围内完成；实际生效值与声明一致 | 脱敏响应样例及运行记录 |
| 评分 | 题目/划分、评分状态、指标 | graded 与执行失败分开，答错仍有有效评分 | evaluation/report 的指标与私有评分附件 |
| 用量 | cache/total、complete/unknown、价格依据 | 完整性如实记录；不能把未知费用记为零 | 归一化断言、usage 与费用完整性记录 |
| 清理 | 本次进程、容器、临时目录及 confirmed_gone 等状态 | 归属已核实且清理已确认；不确定则停止 | 生命周期记录及资源复核结果 |

发生缺陷后，交付必须明确写“真实调用是否已复测”，并给复测证据。未复测就写未复测，不能用离线测试替代。记录实现、配置身份与未验证项，避免把旧调用作为修改后的验证结果。
