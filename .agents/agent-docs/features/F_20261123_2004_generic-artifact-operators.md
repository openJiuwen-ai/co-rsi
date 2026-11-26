---
id: F_20261123_2004_generic-artifact-operators
title: 通用产物算子、任务知识与多 Agent 目标
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-23'
updated: '2026-11-24'
modules:
- corsi
- rsi-lab
files:
- library/operators/_artifact_task.py
- library/operators/diagnose/artifact.py
- library/operators/optimize/artifact.py
- library/operators/optimize/artifact_single.py
- library/operators/gate/group_lexicographic.py
- library/orchestrators/artifact_group.py
- src/corsi/orchestration/runtime.py
- src/corsi/orchestration/operators.py
- src/corsi/adapters/workers/continuous_session
- tests/integration/pipelines/test_artifact_group.py
- tests/support/artifact_group.py
- src/corsi/kernel/registry.py
- examples/cannbench_operator/cannbench_product.py
- examples/cannbench_operator/operator_options.json
- examples/cannbench_operator/task
- examples/paper_refinement/recipe.yaml
- examples/paper_refinement/case-0/context
- examples/artifact_optimization
- examples/artifact_optimization/tasks/tetris_legacy_six
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_cannbench.py
- plugins/rsi-lab/tools/rsi_lab_cannbench_runtime.py
- tests/library/test_generic_artifact_operators.py
- tests/plugins/rsi_lab/test_artifact_jobs.py
- tests/plugins/rsi_lab/rsi_lab_frontend.cjs
- tests/integration/pipelines/test_cannbench_product.py
- tests/kernel/test_registry.py
- library/recipes/artifact_single.yaml
- library/operators/diagnose/agentic_diagnoser.py
- library/operators/filter/task_function.py
- library/operators/gate/task_function.py
- examples/paper_refinement/checks.py
- examples/paper_refinement/gate.py
- src/corsi/adapters/workers/native_edit.py
- tests/adapters/workers/test_native_edit.py
designs:
- D-20261123-1941-generic-artifact-operators
---

# 通用产物算子、任务知识与多 Agent 目标

正式交付提供单体产物算子与 `artifact_group`。群体使用同条件基线、单角色替换和独立晋升，轮末发布保留阵容。正式候选合并见 `06d49ae3`，验证范围见本文 [GitCode develop 交付核对](#gitcode-develop-交付核对2026-11-24)。真实六角色验证完成一次实际轮次；后续五轮配置完成离线预检。 [已确认的群体方案](../designs/active/D-20261123-1941-generic-artifact-operators/design.md#10-2026-11-24-用户修订单体与群体两类统一入口) · [算子行为](../specs/corsi/S_08_basic-operators.md#通用产物策略与任务知识) · [配置与冻结](../specs/corsi/S_11_recipe-assembly.md#39-显式绑定准备与冻结) · [群体编排](../specs/corsi/S_21_orchestration.md#14-群体产物编排)


## 行为与决策

新增通用模型/Agent 诊断、补丁/Agent 修改及多角色策略，复用 LLMDiagnoser、AgenticDiagnoser、LLMPatchMutator、AgenticMutator 和现有 Worker 生命周期。统一从只读快照 context/KNOWLEDGE.md 和 context/task.json 读取任务知识与目标。论文和 CANNBench 提供该布局，CANNBench 任务准备时还将原有知识包固化到 context/knowledge/。算子不按业务名称分支加载知识，不新增评估框架。

多角色策略从任务数据读取各 Agent 目标和编辑范围。联合模式的提案基于同父本，对抗模式按顺序看到本轮此前提案。角色间实际写入冲突拒绝，所有提案成功后才导入候选，正式评价依然由任务 Benchmark 执行。提供俄罗斯方块双玩家目标配置示例，未新增或宣称跑通实际游戏引擎。

原手动选择问题来自 CANNBench 目录返回空 operator_choices、configuration 拒绝 operators、产品 CLI 固定构造 Recipe。现在候选由任务侧 operator_options.json 定义，预览和保存共用 configuration，启动将选择通过 input/operators.json 只读挂载给 --operators-config，在 create_run 前应用并归档；详情读取实际固化选择。专用计划消费者仍有配对检查，官方 ProductGate 保留。通用 Agent 沿用原 Worker 配置和 UID/凭据探针；UI/启动说明其不隐含专用 profiler 能力。

没有删除旧专用算子或强行迁移历史 Recipe。论文的完整性 Filter 与成对 Gate 保留，现有默认模板保留专用策略；用户可以选择通用策略。与原分阶段草案相比，本次一次交付基础通用能力、多角色和插件贯通；领域检查组合器及专用 profiler 能力的通用化并非本次新增实现。

## 验证

采用真实算子输入和受管 Worker 进程，模型使用可控替身，不调用收费模型/NPU。重点覆盖两类产物共享同一实现、知识进入实际消息、角色目标与可见父本区别、失败不导入部分提案、任务 evaluator 确实调用评分接口，以及插件选择贯穿预览/保存/启动。新增正常与关键失败测试，不扩展格式变体组合。

Windows 核心验证 7 passed、1 个 POSIX Worker 测试 skipped；前端/CLI 12 passed。Linux 正式组件检查在 Windows 挂载目录上发生 5 秒导入超时，改为将候选复制到容器临时磁盘后复测，61 passed（含实际受管 Agent 子进程、CANNBench 官方产品双轮/恢复与新通用组合、注册与 Recipe 归一化）。未修改生产超时。随后将联合/对抗模式默认读取任务 JSON，针对核心路径复核 5 passed、1 个 POSIX Worker 测试 skipped。

## 交付边界

尚未执行真实模型、NPU 和俄罗斯方块对局；离线替身只能验证组合和运行契约。已完成本任务差异检视并部署至本机实际插件，正常重启 WorkSwarm。实际 Gateway 返回 CANNBench 通用候选；CANNBench 与论文的通用算子预览均成功，论文任务上下文与原成对 Gate 保留。保留其他任务未提交文件，不随本任务提交。

模式可由任务 JSON 的 mode 直接配置，默认算子绑定读取该值，Recipe 的显式 mode 可覆盖任务设置。任务知识和目标不要求插件页面硬编码不同方法。


## 2026-11-24：显式人数与文件方向补齐

用户澄清需要多玩家参数及文件指定方向，原实现已遍历角色列表但缺少显式人数。已增加 num_agents 配置与 task.json 回退，严格核对角色数量；增加 objective_file，从只读快照 context/ 文件读取方向，兼容原内联 objective。全部文件及角色在首次模型调用前校验，提案记录绑定源路径和人数。俄罗斯方块示例改为四玩家及四份独立 Markdown 方向；内核评估入口不变。

将原双角色行为测试更新为三角色、文件方向和显式人数，复用联合/对抗两个场景；只新增一个数量不一致的拒绝测试。Windows 核心回归 6 passed、1 个既有 POSIX Worker 用例 skipped，不调用收费模型。代码是运行时通用库及任务示例改动，实际插件继续使用同一 platform_root 的源码，不改聊天生命周期或运行中的实验。尚未提交远程。


## 2026-11-24：恢复历史俄罗斯方块指令和方向

用户要求在新版复刻之前实验使用的指令和方向。以仍保留的 tetris-arena-20261123-1205-training-first-5r 为来源，报告 lineup 证明六个方向为 expectimax、monte-carlo、tactics、adaptive、distillation、self-play。原场景指令生成器和方向定义从 codex/wip-before-develop-20261123（2793f8ed14c8a6a857371f98715dc294de8ba748）恢复；宿主归档未找到每轮完整 TASK.md，因此不把重新整理的活动指令伪称为原始会话消息。已删除的失败 continuation 不作为恢复来源。

新任务包 examples/artifact_optimization/tasks/tetris_legacy_six 提供 num_agents=6、六份 objective_file、共享知识、首轮冻结父策略和最终接受策略参考；所有策略分别对照真实报告中的 SHA-256 核验。训练工具按 Git 源文件原字节复制，公共引擎取自原运行的本机日志副本。来源、哈希、原五轮随机种子记在 provenance.json。恢复先交付可运行中间版、学习方向先训练并探测导出等要求；仅将活动命令路径改为新版快照及受管临时目录，使用 -B 避免 Python 写只读资源缓存。

operators.yaml 是通用算子绑定片段，保留原模型名及单角色 1800 秒超时，不冒充完整已运行 Recipe。旧六会话并行、持久会话、逐角色配对晋升与超时收集中间成果不等价于当前独立提案合并；在任务包中逐项说明，接回正式任务评估和调度前不宣称已完整复跑。

新增一个六方向配置贯通测试，实际把六份文件方向交给通用 Worker 的受控替身，并核对首轮策略哈希；当前核心回归 7 passed、1 个既有 POSIX Worker 用例 skipped。恢复工具 --help 正常。未运行模型、PyTorch 训练或游戏对局，未改写原实验记录，未提交远程。


## 2026-11-24：群体流程目标修订

用户明确通用入口应分为单体与群体，群体沿用旧 League 每轮流程。已对照旧 League.round / NativeMutator 核实并修订设计 §10：冻结阵容、各角色并行持续优化、同种子轮转座位、逐角色替换评估、独立晋升、统一发布下一轮与逐阶段恢复。现有提案合并/交替优化实现不满足这个新确认的群体要求，尚不能宣称通用群体实现完成；仍需接通框架 runtime 的多角色评价和状态提交，不直接复制旧私有归档写入。


## 2026-11-24：单体与群体正式实现

按用户对设计 §10 的确认，新增 artifact_group 编排，内部使用 artifact_single_session（可显式关闭持久会话选择普通 Agent/补丁执行）。撤下未发布的 MultiAgentArtifact 提案合并草稿及相应测试；前文关于草稿合并/交替优化的描述保留为历史，不再是当前群体行为。普通产物页面隐藏依赖群体角色上下文的执行绑定，保留可用的单体通用算子。

群体经已有 runtime.map 并行生成冻结父本的各角色候选；每角色持久会话以运行身份和角色 ID 隔离。轮计划持久保存随机种子和循环座位；Target 接收 public_input.optimization_group，Benchmark 返回任务声明指标。逐角色仅替换自己，与同计划父本基线正式比较；group_lexicographic 按任务配置的指标顺序和方向独立判断。无效/失败角色不影响其他角色，全部完成后复用 SnapshotStore 与保留终态统一组合下一轮阵容，不把组合伪称为全局评分冠军。

Runtime 新增受 ScopeGuard 校验的角色候选及组合提交能力，复用 journal、正式 Gate 证据、评价记录及受管 worker，不复制旧 League 私有归档。恢复复用候选、计划、评价与终态；群体 Filter 仅收到脱敏的 Validation 汇总，不泄露私有用例。原生 driver 支持显式 file/bash 工具与 trusted_dirs，以及 null token/turn 上限；全部通过公开 Process CLI 字段，默认工具和权限不扩大，墙钟限制继续生效。

六方向 Tetris 的配置片段已改为群体编排和原模型/1800 秒原生轮次。外层受管超时额外留出停止及历史校验时间。任务侧比赛 Target/Benchmark、学习证据交付检查和输入指纹仍需补齐，配置明确标记片段。原生 driver 当前只接受正常完成且可验证的交付，未实现旧版超时草稿收集；停止不明时不接受候选。这个限制已写入使用文档，不把旧 prompt 当作实现证据。

本轮验证为 Linux 离线 69 passed：群体集成使用真实 Recipe、三路受管进程和同步屏障，两个轮次包含改善、退化及非法候选，并分别在交付完毕和独立晋升中断后恢复；验证每角色会话延续、同轮父本、统一计划、独立晋升、下一轮阵容，以及已完成模型/评价无重复调用。其余是受影响的既有通用知识、注册和原生会话回归，新增仅两个恢复场景及一个原生训练配置传递测试，删除旧草稿测试，不扩展 corner case。插件现有配置测试 2 passed。未运行真实模型、训练、NPU 或游戏比赛。

按 jw-review 对本轮调用链和工作区差异检视，发现并修复无候选校验器时组合调用 None 的问题，以及 runtime 对 library 的反向依赖（改用已有 ScopeGuard）。修复后上述验证通过；检视结论限定于本轮群体/单角色/原生配置/候选列表及对应规约。实际插件已用标准 deploy.py 更新并保留实例配置，安装文件哈希核验；不夹带并行 Werewolf 改动，尚未提交推送。


## 2026-11-24：真实一轮接入与执行差异定位

用户授权真实六角色一轮，重点审查方法方向和两条学习路线。新增任务侧 tetris_task.Target/Benchmark，复用原 arena、规则、排名/生存计算，经现有受管 ProcessRun 执行 Node；通用编排仍不识别游戏。run_tetris_round.py 冻结代码、任务、Recipe 到专用卷，使用原 CPU 镜像和模型、每角色 1800 秒、最多 42 局。audit_tetris_round.py 导出实际策略、训练报告、checkpoint 张量信息及训练导出与探测哈希，不用关键词自动宣称方法遵循。

首轮 corsi-tetris-generic-1r-20261124-101620（corsi-e262b43d96904729827073866c043f68）完成六局父本基线，但六角色优化均失败且源码无变更，学习路线无训练产物。已保留只读审计。为避免唯一仍活跃角色重复消耗已被拒绝的命令，对核实 cwd 和 entry.py 的本次原生进程发送 SIGTERM；本轮随后产生正式终态，容器退出 0 只表示控制流程完成，不表示六角色实验成功。

与备份提交 2793f8ed 的 CO-RSI/v1_mvp/src/corsi/adapters/operators/continuous_session/drivers/jiuwenswarm.py 逐项对比：旧实验显式 allow_local_execution=true 令原生 permissions.file_guard.enabled=false，旧驱动输出容量 32 MiB，新驱动漏传执行开关且缩为 4 MiB。旧 compact_entry 还改写 BashTool._parse_inputs 默认 shell，这个内部改写没有恢复。现改用专用容器显式原生宿主配置，以及 Agent 通过原生 shell_type 参数选 Bash；同时对齐 null max_turns 的 react.max_iterations、空 max_tokens 配置及关闭渐进工具替换。默认不扩大权限，非容器不允许这个本地执行开关。两个既有关键用例复核 2 passed，不扩展测试矩阵。

用户指出训练专用 Filter 违反通用职责，已删除尚未提交的 LearningDelivery 草稿。新配方只绑定通用 syntax_check 和 group_lexicographic；learning_evidence 函数仅供任务审计，不能影响 Filter。首轮失败在优化阶段、尚未调用其冻结的旧 Filter，因此此配置更正不改变首轮失败结论。没有热改首轮归档。

修复后新身份 corsi-tetris-generic-1r-20261124-103012（corsi-6f9dfe22fdac49bdb6ab8363b6597ba8）已通过 doctor 并进入真实六角色优化；此处不提前记录训练完成或方向验收通过。记录路径 logs/tetris-generic-e2e-20261124-103012。Gateway 当前未运行，未手改 jobs.json 登记容器。其他并行任务改动保持原样，尚未提交推送。


## 2026-11-24：真实一轮终态与方向审计

修复后运行于本机 10:30:12 启动、11:03:27 结束，约 33 分钟，正式 runtime 终态 reason=attempt_limit、group_rounds=1。六角色全部通过受管原生交付，正式执行 42 局（6 局父本 + 每角色 6 座位），7 份 Val 评价全部 complete 且 conditions 相同；不追加 Test 或第二轮。最终组合快照 13139a970f758fb3350201e65797d1dd64db94afb7f94887040376bbb0bb7938。

同一父本平均排名均为 3.5。候选排名：expectimax 1.50、monte-carlo 1.1667、adaptive 1.50、distillation 2.1667，四者晋升；tactics 4.3333、self-play 4.00，保留原父本。候选原生源码和训练产物导出到 logs/tetris-generic-e2e-20261124-103012/audit，实际保留阵容导出到 selected-lineup；没有把 rejected 候选误作交付阵容。

方向审计阅读实际代码、命令和产物，不根据角色名称或 Agent 自述直接判定。Expectimax 有未来方块机会节点；Monte Carlo 对候选共用未来方块和垃圾采样并限制 rollout；tactics 有五模式状态机；adaptive 保留对局状态、输入垃圾压力与对手统计后调整评价权重。蒸馏实际完成搜索教师配置的学习，最终轮 7096 样本、500 epochs，loss 1.94938→0.74920；最终导出参数与训练配置一致，正式交付 SHA 与最终 probe 一致。基础训练和后续自建训练事实分别保留。

自博弈后来在 sf-train-5 成功完成自建训练：303 个真实决策样本、2 轮更新，loss -0.21850/-0.03967，checkpoint 权重与最终交付参数一致，最终策略字节与训练导出、probe 哈希一致。然而自建训练器存在 P2 算法问题：match.mjs:43 仅保存已选动作的特征；selftrain.py:135-141 对所有轨迹样本的单个分数做 softmax，再以局面内动作下标索引轨迹向量，未计算每个局面合法动作上的概率。因此只能确认真实训练与更新，不能把这一自建实现认定为正确 REINFORCE。它未获 Gate 晋升，原实验产物保持冻结，不篡改其训练代码或结果；问题写入 direction-review.json，供后续方法改进。

Filter 实际归档为通用 syntax_check，Gate 为 group_lexicographic；训练方法审计不进入 Filter。32 MiB 原生输出配置和本地执行开关在真实运行生效，无首轮原生拒绝问题。平台本轮计量记录仍有 unknown/unmetered（cost_unavailable=true），不能将 known_cost=0 解释为免费；没有凭不完整计量推断费用。当前 WorkSwarm Gateway 未运行，未手写内部 jobs.json；实验以标准框架 Recipe 和独立容器/卷执行，记录和审计已持久保存。


## 2026-11-24：实际前端接入及通用方法注册

用户指出外部试跑未出现在插件，并要求接入群体配置、俄罗斯方块任务，以及登记为可供其他任务复用的方法模板。已通过实际 Gateway /api/adopt 登记 tetris-generic-1r-20261124-103012，固定 Docker 完整 ID 和 /work/experiment/run；详情读取其真实完成状态和正式结果，不写 jobs.json。修正接管的完成终态投影，避免 execution.source=job 的已完成记录被显示为 interrupted。

新增独立方法资产 library/recipes/artifact_group.yaml 和任务实例 examples/tetris_group/{recipe.yaml,rsi-lab-artifact.yaml}，官方任务目录登记 tetris_group。方法通过已有方法目录进入产物方法选择器；模板没有 Tetris 业务逻辑，角色数从任务 context/task.json 读取，任务自带 Target/Benchmark/知识/目标。普通单体任务不伪装为可用群体任务。

表单新增编排参数和各阶段算子参数 JSON 补丁编辑，显示目标文件路径；同一深层合并和方法应用路径贯通预览、保存和启动，支持轮数、并行度、原生模型/时限等参数。原生 session 状态路径归当前运行管理，任务指纹在装配生成，凭据由环境变量映射。保留领域任务 Filter、同名会话/Gate 参数；不新增聊天生命周期或手写启动记录。群体编排未使用的三个阶段在表单锁定。

必要验证：现有产物 API 回归加一个群体目录/方法/参数贯穿预览、保存、真实启动规划的关键用例，3 passed；前端既有回归加一个群体参数/方向文件渲染用例，9 passed。启动规划使用替身 Docker 探测，未追加模型运行。部署通过标准 deploy.py 更新用户实际安装目录并保留配置，准备以 Gateway 实际目录/预览/列表确认生效。并行任务改动保持原样，尚未提交推送。

实际安装验证已完成：正常重启 WorkSwarm 后，Gateway 返回 artifact:tetris_group 任务、artifact_group 方法；带编排/算子参数的真实 API 预览成功。原试跑在列表显示 completed、execution=exited。验证结果保存于 logs/tetris-frontend-verification.json，未新增模型实验。


## 2026-11-24：群体 Token 与连续效果曲线

用户要求修复俄罗斯方块记录 Token 和多条效果折线，明确每轮未晋升必须展示回退版本成绩。根因为原生驱动忽略 parse_response 的 UsageStats，插件只读取框架 unmetered 记录；详情图仍把所有角色候选报告当作单条曲线。现将原生每轮用量放入已校验交付收据并通过 ctx.record 保存 native-usage 工件；插件按会话和轮次去重，独立展示原生 Token，保留原计量/费用未知状态。Docker 只补取小型用量工件，不复制整个 Worker 工作区。

本轮旧记录从六份 Jiuwen 原生 SQLite + WAL 的只读副本恢复：输入 19,895,782，输出 366,139，合计 20,261,921 Token、272 次调用；补充存于原运行 logs/native-usage.json，不重写 archive.jsonl，不重跑模型。插件按 run_id 校验后同步显示。Token 包含输入上下文，不等同于费用。

群体图每个角色一条线：真实第 0 轮基线加每轮最终保留结果。拒绝/失败/无变化取当轮父本评估，晋升取候选，悬停保留候选成绩和原因。本轮六条线为 adaptive 3.5→1.5，distillation 3.5→2.1667，expectimax 3.5→1.5，monte-carlo 3.5→1.1667，self-play 和 tactics 均 3.5→3.5。不把独立候选评估依次拼接，不为未完成轮次制造成绩。

必要验证：产物 API 4 passed（新增一个双轮晋升/拒绝/失败/无变化连续性用例），前端 10 passed（新增一个多线及回退点渲染用例），原生会话只复核两个既有关键用例 2 passed，并在既有恢复用例断言逐轮 Token 收据。真实归档已核对六线与原生总数。实际插件已通过 deploy.py 更新，正常重启 WorkSwarm；不追加实验。

2026-11-24 曲线重合修复：六个角色存在两组成绩完全相同（adaptive/expectimax 与 self-play/tactics），原图虽然生成六条路径但只能看见四条不同轨迹。前端新增颜色配合线型、图例单独查看与再次点击恢复全部；切换实验清除选择，不修改真实成绩或连续回退语义。扩展既有前端用例覆盖相同路径、真实图例点击隔离和恢复，10 passed。

用户反馈线型效果不佳后，改为统一实线：全部显示时曲线及点的不透明度为 0.55，单独查看时为 1；图例统一实线色样。完全重合仍按真实坐标混色，不承诺透明度能分离同坐标数据；保留单独查看。既有前端回归验证实线、透明度和图例切换，10 passed；本次显示改动复查未发现阻塞问题。此决定替代上一条的不同线型方案。

## GitCode develop 交付核对（2026-11-24）

基于 co-rsi/develop 5badd478 在独立交付工作区集成，保留上游方法固定阶段、输入隔离与 GateContext；群体 prepare 适配新的三返回值契约。提交范围排除狼人杀任务、MiniAgent 输出额度与 native_edit Worker 的独立改动。生成索引只包含本次文档。

合并候选验证：43 项 Linux 任务/算子/API/注册回归通过；适配 prepare 后，两项群体并行、同计划对比、逐角色保留及跨轮持久会话恢复测试通过；前端 11 项通过，保留上游 AHE 固定阶段测试。不增加真实模型回归。

俄罗斯方块插件镜像入口由 examples/tetris_group/plugin-runtime.Dockerfile 补齐，corsi-tetris-group:local 复用已有训练镜像并提供标准 /opt/rsi-agents Python 入口。临时验证脚本和预览已清理；运行证据与导出产物留在被忽略目录。未重启 WorkSwarm。当前效果图仍展示名次，存活时间已用于任务评价和次优先级晋升，单独存活曲线待后续显示补齐。

五轮启动准备：用户追加要求完成提交后运行五轮。模板轮数仍默认 1，最大轮数通过公开配置入口设置为 5；将任务总墙钟默认值从 7200 秒调整为 21600 秒，避免沿用单轮两小时配置导致五轮被提前终止。单角色 1800 秒及评价规则保持原值。WorkSwarm 当前未运行，等待用户手动打开后由 Gateway 统一启动，不擅自重启或另建状态写入器。


## 2026-11-24：恢复单体接入与论文任务函数

用户确认在 a46122a8 基线上恢复单体模板/前端，直接开发，不另建设计。新增 artifact_single 方法，通用 Agent 诊断和修改复用现有 native_edit MiniAgent Worker；CANN 仍继承产品隔离 Worker。论文原诊断的聚焦发现、验收检查、证据约束和分节指南写入任务只读 KNOWLEDGE.md，不改通用诊断/修改链路。

用户进一步明确 Filter/Gate 也须通用且直接调用任务函数。撤下未交付的声明式评价规则草稿，新增 task_function_filter / task_function_gate：分别按原 check、decide/decide_paired 受管端口调用 module/name 指定函数，传递 parameters，要求返回 Decision，异常沿用受管失败语义。函数是可信任务实现，不是模型产物或动态生成代码；任务函数须可安全重试，不能自行评分、晋升或改变归档。论文 checks.py 复用原 PaperIntegrityGuard 的检查实现；gate.py 复用原 judge.decision 纯判定逻辑，保留完整性校验、拒绝与异常语义。原专用算子继续保留。

产物 manifest 的 method_operators 为指定方法提供任务函数绑定，method_runtime 提供该方法完整的运行路径映射，避免把缓存参数写入原专用 Filter 路径。方法目录、预览、保存和启动统一装配；前端展示实际任务函数绑定。任务评价仍为原 PaperJudgeBenchmark 与 PaperPairwiseEvaluator，评分维度、裁判、双向盲评和跳过规则保持一致。

验证：17 项 API/函数对照测试通过；前端 11 项通过。旧实验 paper-single-e2e-20261124-143507 保留原 Gate/Filter，doctor 通过，基线评审中按用户要求停止，插件 stop 等待清理后状态 stopped。新实验 paper-generic-e2e-20261124-144215 冻结六阶段通用绑定，限定一轮，真实终态待补；不热改旧运行。未提交代码，其他并行工作保留。


## 2026-11-24：通用单体论文真实复测

paper-generic-e2e-20261124-160502 完成单轮真实执行。通用诊断和修改均成功，报告预建修复生效；任务函数 Filter 以原 0.3 阈值拒绝 0.4058 的改动比例，保留原稿，未进入候选评分及 Gate。不将运行 completed 解释为候选晋升或效果改善。源码冻结、环境加载问题、各阶段证据与计量边界统一记录在 B_20261124_1600_diagnosis-report-initialization。


交付在最新 develop a4ebb609 的独立工作区完成，不提交狼人杀资源、输出预算、并行 rollout 或其他会话恢复改动。为保持独立安装可用，新增通用 native_edit Worker 使用显式 32000 输出上限，与原论文 Worker 配置一致，不依赖未提交的 max_tokens=null 支持。16:05 真实实验使用的无限输出配置与此交付默认上限不同，真实交付与候选拒绝事实仍只适用于该实验；有限上限的后端配置通过离线契约回归，不将其记为额外真实模型实验。


独立交付候选验证：Windows 相关行为测试 66 passed、前端 11 passed；Linux 受管调用/恢复/通用算子 18 passed。另一个既有 Tetris 初始策略哈希用例失败，在未修改的 a4ebb609 归档快照上复现同样失败，故明确保留为基线问题，不修改其策略或校验值。wheel 构建成功且包含单体模板、任务函数和 native_edit Worker。按 jw-review 核对装配、任务规则、输入兼容、只读约束、恢复边界和打包差异，未发现本次提交阻塞问题。

## 2026-11-24：通用单体论文真实复测

paper-generic-e2e-20261124-160502 完成单轮真实执行。通用诊断和修改均成功，报告预建修复生效；任务函数 Filter 以原 0.3 阈值拒绝 0.4058 的改动比例，保留原稿，未进入候选评分及 Gate。不将运行 completed 解释为候选晋升或效果改善。源码冻结、环境加载问题、各阶段证据与计量边界统一记录在 B_20261124_1600_diagnosis-report-initialization。


## 2026-11-24 狼人杀新建入口

登记 official_cases 中的 werewolf_arena manifest，复用通用群体方法；同一方法保留任务原有阶段绑定及编排配置，避免覆盖 4 Jiuwen + 4 Mini。前端参数提示同步保留 rollout_workers=4 与 optimization_workers=8。任务 manifest 声明 runtime_python，使已有镜像可用于 prepare/run/export；旧模板默认解释器不变。任务规则和角色材料仍在案例文件中。

验证：狼人杀 catalog + API preview 定向 pytest 1 项通过；前端现有 11 项通过。在线 Gateway bootstrap 返回狼人杀八方向、通用单体/群体方法以及 artifact_single_agent / group_lexicographic 等注册算子，warnings 为空。仅查看与预览，不启动新实验。已同步安装插件的 core 与 app.js。未运行其他游戏实验或打包安装测试。


## 2026-11-24 狼人杀分类纠正

前述入口将狼人杀错误归为产物优化。现由任务 manifest 声明 optimization_object: harness；catalog 使用该声明，前端以 configuration_kind / 文件配方身份选择配置能力，不再将文件编辑方式等同于产物优化类别。通用方法同时支持 Harness 文件，创建路由按配方身份分派。狼人杀位于 Harness 优化分类，继续复用原群体策略和八角色绑定。

回归：Harness 类别下狼人杀 catalog/API preview 1 项通过；前端现有测试通过情况以本次执行输出为准。同步当前安装插件。
