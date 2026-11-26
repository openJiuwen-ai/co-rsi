---
id: S_17_cannbench-product-tuning
title: 固定 CANNBench 算子产物调优
type: S
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi/adapters/benchmarks/cannbench
- src/corsi/kernel
- library/operators
- examples/cannbench_operator
files:
- src/corsi/adapters/benchmarks/cannbench/product.py
- src/corsi/adapters/targets/cannbench/product.py
- library/operators/optimize/cannbench.py
- library/operators/diagnose/cannbench.py
- library/operators/gate/cannbench.py
- library/operators/optimize/cannbench_plan.py
- src/corsi/kernel/state/history.py
- library/operators/optimize/agentic_mutator.py
- library/operators/optimize/cannforge_delivery.mjs
- library/operators/optimize/cannforge_guidance.mjs
- examples/cannbench_operator/knowledge/build_bundle.py
- examples/cannbench_operator/knowledge/knowledge_query.py
- src/corsi/adapters/benchmarks/cannbench/feedback.py
- src/corsi/adapters/benchmarks/cannbench/probe_service.py
- library/operators/optimize/cannbench_probe.py
- examples/cannbench_operator/knowledge/assets
- examples/cannbench_operator/cannbench_product.py
- containers/cannbench/compose.yaml
- containers/cannbench/Dockerfile
- examples/cannbench_operator/task
- examples/cannbench_operator/checks.py
- examples/cannbench_operator/gate.py
- library/operators/diagnose/artifact.py
- library/operators/optimize/artifact.py
- library/operators/filter/task_function.py
- library/operators/gate/task_function.py
- src/corsi/adapters/benchmarks/cannbench/probe_mailbox.py
- src/corsi/adapters/benchmarks/cannbench/probe_client.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe_client.py
- src/corsi/adapters/benchmarks/cannbench/ablation.py
- src/corsi/adapters/benchmarks/cannbench/branch_source.py
updated: '2026-11-24'
---

# 固定 CANNBench 算子产物调优

## 950DT / Ascend C 专用资源与优化范围

任务只实现 Ascend950DT 的 Ascend C，自定义 Vector/Regbase、Cube 和适用 SIMT 按真实计算图选择。父本是正确性/性能比较起点，不限制算法、kernel 边界、host tiling、workspace 和核间数据流重构。每轮比较适用候选的全量等权官方综合分预期收益、覆盖、证据、成本和风险，优先选择优化空间最大的可交付方向；允许同一方向所需的多个相互依赖机制和文件修改。保持算子 schema、全部输入语义和工程入口。

`--resource-root` 指向预先构建的只读 bundle；CLI 新建 run 必须提供，旧 `--skills-root` 仅兼容参数，不再控制知识路由。Compose 使用 CANN_RESOURCES_ROOT，挂载为 /opt/cann-resources，同时挂载官方用例的装配脚本和知识模块。资源缺失在启动 Agent 前失败。资源根 ROUTING.md、arch-950.md 和 ascendc-perf-optimize/SKILL.md 为必读，其他 skill 与知识卡按语义、API 或失败现象查找。DELIVERY.md 记录已读资料、候选选择依据、新旧数据流、覆盖、资源/同步预算、风险和未核验项。

`examples.cannbench_operator.knowledge.build_bundle` 保留上游 checkout 原件，从 cannbot-knowledge 选择 stable 且 platforms 包含 950/agnostic 的 Ascend C、公共和工具卡；draft、平台未定位、其他后端、旧代专属路径、实验脚本与 PR 标定不进入生产阅读面。17 项 skill 从已有本地资源和固定上游组成，性能、API 检索与 tiling 入口按本任务适配；去除“用满 UB”的目标及旧环境假定。混合平台文档只采用明确适用部分，950 系列不代表 950DT 实测，SDK/资源缺口必须明示。只读 knowledge_query.py 返回路径与摘要，Agent 再阅读完整卡与来源；查询不运行实验，也不写索引。

bundle manifest 保存上游 commit、筛选排除项和内容摘要；bundle 全部字节加入后端身份，内容变化后新开实验。第三方 checkout 与生成 bundle 位于被忽略的 resources/；不改写外部 RSIagent 和 CANNBench 资产。独立来源许可证保留于 bundle/licenses。

## 显式公开诊断反馈

诊断消费 [S_16 的官方评分及公开投影](S_16_cannbench-grading.md#官方结果的公开反馈)，使用公开逐例性能、正确性和编译诊断选择下一轮优化方向。原始报告和私有证据继续留在平台。

启用 experience 时，已结束轮次的 Train、父本 Validation 和候选 Validation 公开投影进入结构化 evaluations 与只读 HISTORY。拒绝和失败候选同样保留可用证据，无需模型摘要重造逐例数据。正式接纳仍要求全量正确性与评分增益。

## 专用算子分类

本场景的 Diagnose、Optimize、Filter、Gate 分别维护在所属阶段的 cannbench 模块。`cannbench_registry()` 保留默认目录并加入五个 specialized 条目。诊断和实现分别为 `diagnose/cannbench_plan`、`optimize/cannbench_implement`，另有 `optimize/cannforge_product`、`filter/cannbench_product`、`gate/cannbench_product`；旧 Node 交付仅经显式兼容入口。旧模块引用的读取与冻结身份按 [S_11](S_11_recipe-assembly.md#322-算子引用与冻结身份) 核对。默认配方使用独立的 MiniAgent 诊断和 WorkSwarm 实施。恢复核对冻结输入与实现身份。

## 通用经验接入

默认配方使用 facts_only 生成每轮经验。CLI 可通过 `--experience-config` 选择其他经验算子。统一镜像可用宿主默认模型生成独立的经验模型绑定。Kernel 保存每轮终态经验和公开评估引用，resume 从同一归档恢复经验投影。

诊断初始历史块默认最多 24000 字符（包含检索指示），优先最近 3 轮，然后先覆盖较早成功/失败等不同终态，再补较早摘要。每条仅含轮次、父子身份、终态、摘要和聚合指标/条件身份，不含逐例数据；摘要缩短有显式标记，JSON 不直接截断，并报告总轮数和省略数。预算为字符数，不是精确 token 数，当前父本的完整公开 Train 反馈另行保留。CLI 使用 --diagnosis-history-chars/--diagnosis-recent-rounds，专用算子配置为 history_max_chars/history_recent_rounds；Compose 对应 DIAGNOSIS_HISTORY_CHARS/DIAGNOSIS_RECENT_ROUNDS。

历史由 Kernel 在 Diagnose 调用开始时冻结。MiniAgent 的 `query_history` 调用 `HistoryQuery`，可按 status 列出可见轮次，或按 attempt_id 读取公开详情，包括该轮可用的逐例 Train 反馈和 Val 公开投影。默认每页 6000 字符，单页最多 12000 字符，每次诊断最多 32 次查询。页长由历史服务确定，独立于初始摘要预算。响应返回 `total_chars` 和 `next_offset`，未知轮次返回错误。诊断工作区只暂存 Scope 可见的父本，评分日志和归档内部路径留在平台。

## 对象与入口

`examples.cannbench_operator.cannbench_product` 用现有 Kernel/Recipe 六步流程管理固定算子的完整源码快照，不改变旧 brief 优化场景。prepare_seed 接收源码目录或 tar.gz，要求 build.sh/setup.py/cann_bench/__init__.py，剔除构建输出和二进制文件。快照中 project 为源码、context 为只读公开题目规格、delivery.json 为交付摘要。源码原目录不被修改。

Benchmark 仅接受一个 operators 元素、official 模式、train=1/val=1/test=0。两个任务 ID 分别以 ::train 和 ::val 结尾，spec_dir 相同，独立执行公开全量官方 case；固定 shared-public-suite 身份，不代表持出集验证。报告算子身份按 spec_dir 核验，不能用逻辑任务 ID 代替官方算子路径。

## 六步职责

Select 从已接受版本中选父本，Rollout 提供公开 Train 反馈。默认 Diagnose 由 `CANNBenchDiagnoser` 创建临时 MiniAgent Harness，Optimize 由 `CANNBenchMutator` 启动 WorkSwarm。两个算子分别注册为 `cannbench_plan` 和 `cannbench_implement`，各有独立的受管调用、会话标识、时限和归档。

诊断首轮包含任务目标、父本身份和可见路径、完整公开 Train 反馈、历史摘要和必读资料指引。诊断 Agent 使用 `read_source`、`query_history`、`search_knowledge`、`read_knowledge` 和启用时的 `measure`，查询结果返回同一会话。参数类型错误通过工具结果指出字段与期望类型，Agent 可修正后继续。模型最终回复结构化 JSON，框架校验并归档含 `parent_snapshot_id`、`summary`、`findings` 和 `plan` 的 `DiagnosisReport`。findings 记录观测、推断和公开证据引用，plan 保存一份实施方案的 JSON 文本。该报告与范围内的父本读取是诊断唯一的交付和源码能力。

CANNBench 方案 schema_version=1，绑定 parent_snapshot/operator/Ascend950DT/Ascend C。必需内容为观测、备选方向及预期收益/证据/风险、选定方向与理由、新旧数据流、具体实施步骤、资源预算、输入覆盖、不变量、风险和已读资料；缺口列表可为空。Diagnose 校验观测、备选、选择理由和必读资料引用，选定方向必须属于备选。方案最多 64000 字符，不要求捏造数值收益。

默认 Diagnose 保证提供 `cannbench.optimize-plan.v1`，CANNBenchMutator 声明要求该格式。可替换为声明且能产出同格式的 Diagnose。交接声明的装配规则见 [S_01](S_01_operator-contracts.md#32-diagnose-与-optimize)。

CANNBenchMutator.optimize 从 diagnosis.plan 读取完整方案，在派发实施 Agent 前检查方案必需执行字段及其与候选父本、算子、目标和后端的绑定，但模型输入只包含 IMPLEMENTATION PLAN 执行投影：身份、选定方向、新旧数据流、实施步骤、资源预算、覆盖、不变量、风险、资料引用和缺口。原始反馈、观测、备选方向、选择理由、AttemptSummary 和全部历史经验均不注入，也不提供历史副本；完整方案及依据仍由平台归档。实现侧按方案所列资料在需要时查询 API，无需重读整套策略，不重新选方向，也不要求交付历史轮次标识。

无法解决的方案阻塞交回下一轮诊断，不自行切换方案。只导入成功退出后 `project/**` 下的源码和构建配置，拒绝符号链接、非 project 变更及构建产物；要求工程入口与 DELIVERY.md 完整。只改变 DELIVERY.md 时返回无源码变更，不制造候选；失败不导入部分交付。真实变更由 SnapshotStore 复核。运行身份固定各阶段使用的算子、Harness 或 CLI、方案契约、知识包和测量实现。切换实现后需新建运行，历史归档继续按其记录格式读取。

两会话均不自行执行构建、测试、checker、仿真、profiler、SSH 或安装依赖；仅可调用平台探针请求测量，不自行 KEEP/REVERT。诊断完成才进入实现；无效或失败诊断不会回退到实现 Agent 自行提方案。平台 stage 结果持久化后恢复复用，两个阶段均 retry_safe=false。`--model` 配置实现模型，`--diagnosis-model` 省略时继承，仍为独立会话；CLI 默认实现/诊断时限为 2400/1800 秒，stage_timeout 覆盖二者与评估开销，总运行预算不变。

Filter 检查交付工程入口。Target 只把给定源码快照打包为项目引用，不运行 Agent。Benchmark 按 S_16 自动在验证机重建、检查精度并采集性能，不信任 Agent 自报分数。Gate 拒绝评测失败或部分用例错误的候选。两份完整 Validation 报告须使用相同的官方评测条件。

候选通过全部官方用例后，按父本的正确性和分数判定。

- 父本通过全部用例且分数大于零时，候选分数须严格提高，且相对增益 `(candidate - parent) / abs(parent)` 至少达到 `min_relative_gain`（默认 `0.015`）。计算使用父本的实际分数。
- 父本通过全部用例且分数为零时，候选须取得严格正分。同分时保留父本，零分对零分按同一规则处理。
- 父本未通过全部用例时，按正确性恢复规则接受全部正确的候选。该裁决本身不证明性能收益。

当候选通过全部用例且两侧分数有效时，裁决原因以 JSON 记录 `parent` 和 `candidate` 两侧官方分数、`relative_gain`、配置门槛 `required_gain` 以及最终裁决 `accepted`。父本分数为零或计算的相对增益超出有限浮点数表示范围时，`relative_gain` 为 `null`。后者仍按相对增益与有限门槛比较，报告中的 `null` 只表示数值无法写入 JSON。

正式接受才更新可选版本，拒绝保留父本；后续迭代从已接受源码继续。导出只输出最终所选快照的 project，不夹带上下文和交付日志。恢复使用公共 resume_run，不重放已提交阶段；不安全的 Optimize 默认不自动重试。

## 执行、反馈和限制

平台命令入口需要 POSIX Kernel。WorkSwarm 使用现有模型配置。MiniAgent 使用独立的 OpenAI 兼容模型连接，统一镜像从平台私有模型配置解析选择项。独立运行可通过 `CORSI_CANNBENCH_DIAGNOSIS_API_KEY` 和 `CORSI_CANNBENCH_DIAGNOSIS_BASE_URL` 配置连接。默认双 Agent 在平台所在运行环境内执行，正式构建和评测仍由 Benchmark 送往验证机。

旧 CannforgeProductMutator/Node/Docker 交付路径仅保留显式兼容，不进入新的默认双 Agent recipe。旧运行不迁移为新两阶段运行，旧 --rsi-root/--image/--skills-root 参数不再控制新流程。默认 CLI --agent-execution 仅 local，外层仍可使用统一运行镜像。

统一镜像的 MiniAgent 由平台作为受管子进程启动，注册的工具只提供 Scope 可见的父本读取和受限查询。实施 Agent 以指定 UID 启动，`prepare_session` 核对 wrapper 的 UID 及凭据隔离，再移交暂存目录。Scope 在导入时校验实际差异。诊断归档提供方返回的逐次用量，缺失用量标记未知。WorkSwarm 外部用量继续使用未知回执。

统一镜像把代码、950DT/Ascend C 资源包与宿主模型配置只读挂载。宿主模型配置挂在平台私有目录，仅在启动时复制 config.yaml/.env 到容器内 Agent home；日志与锁写在临时 home，不修改宿主配置。模型进程的环境通过 env -i 清空后建立，不继承平台验证机密码。Linux 命名卷保存运行，runs 为 root 私有；每轮临时工作区交给 Agent UID。镜像的精确挂载与运行方法见 containers/cannbench/README.md。

方向指引读取筛选包中的优化候选与按需路由，显式要求 dtype/shape/layout 分类、资源预算和覆盖推广，静态 ArgMax 语义单独提示。缺少必需资源时失败。验证与 KEEP/REVERT 仍由平台执行；不声称迁移了旧 certified、完整逐例 profiler 或全部旧实验上下文。

公开反馈包含分数、逐例状态和显式诊断投影。私有判分日志留在平台。编译失败导致平台拒绝候选，公开诊断可供下一轮消费。默认收益阈值用于本次接纳，正式收益结论需要按需求复测。


## 受管快速 profiling

专用评分算子提供 measure_probe(project_bundle, request, timeout=...)，不返回正式分数。默认 Train 全量评分后，选最慢成功公开 case，再选不同 shape/dtype/attrs 的 case，最多 2 个，采集 PipeUtilization 到 public_feedback.profiler.measurements。Validation 不额外采集。采集失败不改变正式评分，明确 available/reason/counters_available。

两个 Agent 使用同一个 Benchmark 配置、公开 case 集、请求校验和数值投影。诊断用 `measure` 调用测量父本，实施用 `python <session>/profile-api/probe.py --case <公开数字ID>` 测量当前 project 的冻结副本。标准请求只接收 `case_id`、`metric_group` 和 `steps`。平台通过既有 SSH、锁与凭据执行官方 `run_evaluation.sh`。

默认每次 warmup=1、repeat=3、关闭批量 case；每 Agent 最多 4 次、单次 120 秒、合计 240 秒（包括构建与传输），代表性采集另有同等时间预算并受当前 Train 剩余时限约束。相同源码内容与请求可复用会话结果。源码摘要、耗时、请求和结果进入平台记录。临时接口随会话清理。配置 profiling / CLI --profiling-config 支持 enabled、automatic、representative_cases、max_calls、timeout、total_timeout，并纳入执行身份。

指标组对齐 ops-profiling：timing、PipeUtilization、ArithmeticUtilization、Memory、MemoryL0、MemoryUB、L2Cache、ResourceConflictRatio。复用 CANNBench 的每 measurement iteration kernel 聚合中位数；探针专用 import adapter 仅将原 profiler 的 AiCoreNone 替换为所选 SDK 枚举，不修改已安装评测仓。API 不匹配或硬件不支持时不可用；不自动跑七组全量测量。服务端解析 kernel_details/op_summary CSV，平台再次白名单投影数值；原始日志、张量、任意 CSV 文本、服务器路径及凭据不进入响应。

steps 是步骤名到精确 kernel 名数组的映射，从 timing 响应获取名称。返回各 kernel 中位数与步骤 summed_kernel_us；同名多次 launch 按 measurement iteration 聚合。未知 kernel 返回 false/null。实际导出流水 *_time(us) 时返回 pipeline_times.busy_time_us；流水比例和忙碌时间有重叠，不是可相加墙钟时间。单个融合 kernel 内任意源码阶段不能直接拆分，必须保留证据缺口。

该能力不扩展 Agent 的直接服务器访问权限。当前离线验证不能证明具体 950DT/SDK 指标可用；探针不替代正式全量准确性、评分或接纳。


## 核内最小探针与消融工程

Diagnose 可通过 `measure` 以 `experiment` 和 `files` 提交独立微探针。Optimize 在 `PROBE EXPERIMENTS/<id>/` 准备源码并用 `--experiment <id>` 提交。两个入口共用 ID、文件、大小与预算约束，由 `measure_experiment(bundle, manifest, timeout=...)` 执行。

独立工程最多 4MiB，仅源码、无符号链接/构建二进制，必含 build.sh、run.py、experiment.json。manifest 严格包含 schema_version=1、hypothesis（最多1000字符）、metrics（1至16个指标名映射单位）。允许单位 us/ns/cycles/bytes/fraction/count。固定构建入口为 bash build.sh；run.py 实现 run(device)，每次返回精确字段 passed:boolean 与 metrics:数值字典。预热1次，采集3次，所有断言共同决定 PASS/FAIL；契约、构建或运行失败为 NO_VERDICT。返回各指标中位数/最小/最大值，丢弃日志及任意文本；provenance=agent_authored_microprobe 明示不是官方精度或评分认证。平台记录探针源码与摘要供复现，不自动注入实现历史。

平台通过原 SSH/评分锁，在验证机执行固定隔离容器命令；profiling.experiment_image 默认为 corsi-cannbench-probe:local，必须预先具备与950DT匹配的SDK/torch_npu开发环境。禁止自动拉镜像；无网络、非root、只读容器根目录、无capabilities、有限CPU/内存/进程数，仅开放本次工程/结果和所选NPU设备及只读驱动。无服务器数据/凭据/socket挂载；超时清理命名容器。镜像或设备不可用不退回宿主执行。实验与已有case探针共享次数/时间预算和会话缓存。默认命令不接收 Agent 提供的远程指令。

允许通过SDK支持的核内计时API或隔离变体验证局部机制，但打点必须等待异步完成，注明同步/插桩对重叠关系的影响；成对消融在同次run内保持输入/条件一致。流水忙碌时间与源码阶段/关键路径时间不能混淆。该入口不承诺自动获得Simulator/Source/指令trace；这些依赖具体工具链的能力不伪造为已接入。


## 生产UID交接

CLI launch所需的backend运行目录必须在prepare_session转交UID之前创建，防止umask=077留下root-only的工具cwd。探针响应在固定邮箱中完整写入临时文件，设只读权限并转交Agent UID后原子发布；严格umask不得使目标Agent无法读取已授权的数值响应。原始评分/凭据目录仍保持平台私有。


每次探针调用使用唯一调用序号归档，不能因不可变artifact重名将合法后续请求误判为非法。timing报告选择排除correctness，优先有计时数据的final/performance报告。设备白名单只含所选davinci、manager及实际存在的可选devmm_svm/hisi_hdc字符设备，按设备所属组授予非root访问，不扩大设备范围。两角色最后120秒保留给交付，不再启动广泛检索或新探针；该提示不替代平台硬超时。


实现交付及受管profiling的源码边界与Scope保持一致：project/**为源码工程，根delivery.json为可编辑交付摘要（不进入编译工程），context/**仍只读；不能因摘要变更拒绝源码探针或导入。只修改delivery.json/project/DELIVERY.md不形成源码优化候选。其他非project变更拒绝并记录具体路径。

## 通用算子与任务文件

固定算子沿用论文产物案例的通用能力。task/operators.yaml 绑定 greedy_best、full_or_random_sampler、artifact_agent_diagnoser、artifact_agent、task_function_filter、task_function_gate。领域策略、实现要求和知识入口分别由 task/DIAGNOSIS.md、IMPLEMENT.md、KNOWLEDGE.md、task.json 提供；检查和准入由案例 checks.py / gate.py 实现。

仅保留正式模式。新运行必须准备完整知识快照，不支持 smoke/profile 快捷切换，不以仅正确性通过代替正式收益准入。CLI 要求 resource-root，prepare_seed 将知识与任务文件复制到 context，运行消费冻结副本。


## 对象、阶段和交接

prepare_seed 接受源码目录或 tar.gz，要求 build.sh、setup.py、cann_bench/__init__.py，排除构建产物、二进制、环境文件和符号链接。project/** 为可编辑源码，context/** 为只读公开规格、任务和知识；delivery.json 为可编辑摘要。不得修改初始源码原目录。

平台完成父本 Validation 和公开 Train 评估。Diagnose 和 Optimize 分别使用通用 WorkSwarm Worker、独立会话、时限和受管记录。诊断在 .diagnosis/REPORT.md 交付 Markdown，由通用 DiagnosisReport 传递到实施提示词，不再要求专用 JSON plan。诊断只读父本；实施消费报告并修改源码，交付 project/DELIVERY.md，标明平台验证待执行。

两角色通过通用 Agent 的 session_service 绑定可信 CANNProbeSession，benchmark_measurement=true 显式提供冻结 Benchmark 配置；平台在受管监督循环中处理探针，不把 SSH 密码交给 Agent。诊断提出具体机制及 1–3 项可证伪验证计划，可提交独立 A/B；实现须在本轮先取得 A/B PASS，再调用普通公开用例探针对最终源码编译及正确性验证，失败可按诊断修复复测。不得直接访问验证机或私有 checker。

A/B 是两份完整父本工程，仅已有 op_kernel 源码可变，host/build 文件保持固定；两组都编译、正确且取得分数才为 PASS。PASS 不表示变体更快，使用 score_delta 与逐例耗时判断。普通用例可选择公开编号、指标组及命名 kernel 步骤，返回编译/正确性、聚合误差、运行错误、计时和源码摘要。不可用、未知和超时均显式返回；会话内复用通过 measurement_reuse.hit 标记。独立微工程 Benchmark API 仍保留，但未自动合并到当前 A/B 客户端。

实现交付前，通用模板调用服务的 validate_delivery。服务在 Agent 不可写的私有目录保存通过回执，要求本轮 A/B PASS 及与最终 project 源码字节对应的普通用例编译/正确性回执；只有编译成功不足，伪造 DELIVERY 声明不足，后续源码改动须重验。DELIVERY.md 不影响源码摘要。探针目录不进入交付源码，Scope 继续限制主工作区。WorkSwarm 仅额外信任公开 API 和独立实验目录，不信任私有回执目录。

普通用例是局部验证，不替代后续平台独立全量正式评测和 Gate。知识按路径检索和阅读，观测、假设和缺口须区分。

Filter 拒绝非 project 变更（根 delivery.json 除外）、构建产物、缺失工程入口或只有说明文档的变更。Scope 独立约束可访问路径。Target 只打包指定快照，Benchmark 负责官方编译、精度、性能评测；Agent 自报结果不决定准入。

Gate 要求父子条件相同，评估非空且完整，候选每项 graded 且 correct=1，父子 score 均为有限数。父本正确时，候选 score 严格提高且相对增益至少 min_relative_gain（默认 0.015）才接受；候选正确且父本不正确时允许正确性恢复。性能退化导致 rejected_gate 属于正常闭环，不能称为性能提升。

接纳后才更新可选版本。拒绝保留父本，归档仍保存候选、报告、反馈和裁决。导出仅包含选定快照的 project。恢复通过公共 resume_run 复用已提交步骤，切换任务、知识或实现后新建实验，新配方不回写旧运行。


## 运行与隔离

CLI 要求 POSIX，可在统一 Docker 运行镜像内启动。两 Agent 使用选定模型配置，会话独立，默认诊断/实施时限为 1800/2400 秒；平台不额外注入输出 token 上限。时限、模型上下文和服务端限制仍有效。经验默认 facts_only，可通过 experience-config 选择经验模型。

宿主模型配置只读挂在平台私有目录，启动时复制到 Agent 临时 home；Agent 以指定 UID 启动并清空继承环境，不继承验证机密码。平台 runs 为私有 Linux 命名卷目录。Scope 在导入时复核真实差异。外部回执缺少用量时标记未知，不捏造 token 数。

Benchmark 仅支持单个 operators 元素、official 模式、train=1/val=1/test=0；Train/Validation 独立执行同一公开全量 suite，不代表持出集。官方报告身份按 spec_dir 核验。


## Benchmark 测量能力

正式 Train 默认自动采集代表性 profiling，失败只影响 profiling 可用性，不改变正式评分。profiling-config 控制采集策略。measure_probe、measure_experiment、A/B 和 mailbox/client 辅助代码由 Benchmark 维护；当前案例通过显式受管服务让通用 Agent 提交普通用例与 A/B。

数值投影、请求预算、隔离微探针、公开 case 白名单、非 root 设备访问和日志隔离由 Benchmark 强制执行。探针不能替代正式全量正确性、评分或 Gate，接口不可用不伪造测量数据、不回退为 Agent 直接访问验证机。


## 950DT / Ascend C 专用资源与优化范围

bundle manifest 保存上游 commit、筛选排除项和内容摘要；bundle 全部字节冻结进目标快照与 Recipe 身份，内容变化后新开实验。第三方 checkout 与生成 bundle 位于被忽略的 resources/；不改写外部 RSIagent 和 CANNBench 资产。独立来源许可证保留于 bundle/licenses。

## 显式公开诊断反馈

专用 benchmark 在 grading conditions 固定 feedback_policy=cannbench-public-v1。成功评分或判分终态失败可显式发布 public_feedback：仅公开规格中可定位 case 的 shape/dtype/attrs、elapsed_us、baseline_perf_us、speedup、perf_score、t_hw_us、精度通过状态及聚合误差、已知失败类别与编译诊断行。编译失败可返回固定 _compile.log 的至多 16 KiB 脱敏尾部及结构化诊断；路径和凭据脱敏，不公开 checker 原始日志。未知 case、张量值、checker 自由文本、原始日志、嵌套原始 profiler 对象均不公开。无流水指标时明确 profiler.available=false。

### 编译失败日志回执

普通探针与 A/B 正式评分路径在识别编译失败后，读取本次工程固定 `_compile.log` 尾部（最多 16 KiB），脱敏凭据和路径并拒绝符号链接；通过 `compile_log` 与 `compiler_diagnostics` 返回。A/B 日志归属各 arm。编译失败不依赖最终性能报告存在。任意评分 stdout/stderr、参考输出及张量不直接投影给 Agent；运行与正确性失败附带 `failure_log`：stage、filtered text、available、truncated，以及可获取的退出码/超时信息。只保留异常、调用栈帧、运行时错误和精度诊断行；凭据与路径脱敏，张量/参考输出与任意打印不投影。逐 case 日志与聚合误差同时保留，A/B 回执保留各 arm 和 case 的失败日志。普通 Python 异常即使没有硬件错误码也判为运行失败；设备初始化失败的正确性仍为 unknown。日志不可获取时不得宣称回执完整。


## 可选并行探索配置

显式 optimization_flow=tree_exploration 使用 task/parallel 的诊断/实现文件及原只读知识包。Select 使用通用 agent_tree_selector；一个 JointArtifactAgentDiagnoser 联合比较全部父本并分别分配方向，Optimize 默认四个并行 Agent。诊断不执行验证。实现使用 CANNPublicValidationSession，官方 run_evaluation.sh --no-perf 验证全部公开用例并核对算子身份、完整覆盖、准确性、退出状态及最终源码摘要；单 case、A/B 或自行编写声明不能产生完整交付凭据。修改源码后必须重验。回执保留公开编译、运行及正确性失败日志。

完整交付验证按所配设备策略执行，动态模式不使用占用锁。正式性能评测在所有分支交付与 Filter 结束后统一运行。admit_exploration 保留所有正式完整、正确且分数有限的候选，不要求超过父本；系统按正式分数选择交付版本。旧 CANNProbeSession 和 admit 的 A/B/增益规则保留供旧配方使用。


## 无锁动态分卡与 batch

新 tree_exploration 配置默认 evaluation_workers=4，eval.device_selection={policy: least_busy, devices: auto}；允许显式数字卡池。适配器查询 npu-smi info 的健康状态、利用率和空闲 HBM，按利用率升序、空闲显存降序分配。批次内不同 dispatch_group 使用不同卡，卡不足分 wave；组内多次测量按 phase 串行，父本/候选固定同卡。本策略没有占用锁，也不承诺排除其他批次或外部进程。独立公开验证与探针按调用时负载选卡；A/B 对固定同卡。回执记录实际设备及分配观测，策略进入冻结评分身份。

动态官方调用保留官方评分入口，每次使用独立 venv（共享系统依赖但不共享候选安装）和独立 OPP vendors。只移除识别出的全局 evaluation.lock 包裹，避免跨卡串行；旧固定配置身份与命令保持。动态 batch 当前限每次评估一个算子。遥测缺失/超时、允许池没有健康可测卡时明确失败。



## 并行诊断的证据与验证职责

并行任务DIAGNOSIS.md要求联合比较明确区分源码/公开回执观测、待验证假设及证据缺口；同一父本重复分配仅形成不同探索方向，不形成版本优劣证据。每槽位聚焦一个主要机制，在direction/rationale/verification_plan现有文本字段中交付最小改动、风险及1至3步可证伪验证，覆盖对照、变体、公开用例、指标单位及支持/反驳/不确定结果。诊断不把流水占比、零值计数器或硬件估计直接当成根因、性能收益或验收阈值；最终正确性遵从官方公开协议，不额外要求复现父本误差或逐位一致。实现可凭编译和公开正确性证据修订或否定诊断细节；性能预测由交付后的系统统一测评检验，不要求实现Agent调用未提供的性能工具或强制AB。


新建tree_exploration配方的Select默认batch_function_selector，绑定通用quality_exploration.select_parents及四权重0.4/0.2/0.25/0.15，count与exploration_workers一致。CLI/插件仍可显式选择agent_tree_selector；串行流程不允许两种批量Select，原冻结运行不自动切换函数策略。


## 无改动交付的完整回执

正式CANNPublicValidationSession启用require_delivery_validation时，任何交付都必须有最终源码digest对应的完整公共用例正确性回执，包括未改源码或仅修改说明的情况。缺少回执必须作为无效交付失败，不能因CLI退出0或字节未变而绕过。主动保留原源码且已完成同digest完整验证时仍允许按no_change结束；正确性回执不代表性能提升。
