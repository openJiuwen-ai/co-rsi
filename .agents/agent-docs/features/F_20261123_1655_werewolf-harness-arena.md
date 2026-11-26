---
id: F_20261123_1655_werewolf-harness-arena
title: 八席双后端狼人杀前端与 Harness 优化
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules: [examples/werewolf_arena, library/operators/optimize, src/corsi/adapters/workers]
files: [examples/werewolf_arena, tests/integration/test_werewolf_arena.py, tests/integration/werewolf_native_tools_smoke.py]
designs: [D-20261123-1607-werewolf-harness]
created: 2026-11-23
updated: 2026-11-23
---

# 八席双后端狼人杀前端与 Harness 优化

## 背景、交付与当前范围

用户确认8人局，以及4个Jiuwen、4个Mini分别沿不同方向优化。新增源码场景examples/werewolf_arena，交付圆桌观战前端、真实裁判、玩家视角/终局回放、八席原生调用、Harness产品、试跑、冻结对手配对胜率评测和限时优化入口。不改俄罗斯方块及昇腾任务，不自动提交，不把场景声明为已登记的统一Experiment支持项。

设计：D-20261123-1607-werewolf-harness。当前契约：S_23_werewolf-arena。源码基线为develop 6a7e907d；测试针对本次未提交新文件，不把此前原工作区通过结果直接当作新分支通过。

## 数据、状态与决策

Game保存身份、生死、药剂、待结算动作和分可见范围事件；Player只收自身观察，记忆按席位和每局隔离。8人身份为2狼1预言家1女巫4村民；女巫不可自救且每夜一瓶，平票复投一次。公开投票在收齐后发布，夜间角色动作不暴露公开行动者。

路线是后端×证据推理/对手建模/博弈规划/表达说服，不等于游戏角色。角色和座位轮换后，主指标等权汇总狼人和好人胜率，避免2狼6好人的阵营比例掩盖差异。正式每32局各席8次狼24次好人。冻结父版本，候选只替换一席，所有晋升完成后才进入下一轮。

可修改产品采用harness.json，system负责提示，source导出prepare/finish实现证据、记忆和后处理，memory_events控制历史窗口。采用Node VM和受管进程限制候选，不允许候选任意导入Python并读取裁判文件。真实玩家仍由原生Jiuwen/Mini框架执行；不使用统一HTTP调用冒充两个后端。

Mini使用原生编辑与probe工具。develop的Jiuwen连续会话驱动只有固定文件工具，因而在场景内复用其现有Target执行器，由原生文件工具编辑、JSON请求平台probe，再用反馈发起下一次调用。不复制旧版Worker，不修改核心驱动来增加Bash权限。优化每轮从父产品和历史恢复；不声称持有同一原生会话。

候选必须具有哈希匹配、完成、native模式的本地试跑报告，预览报告不能代替；正式评分不采信Agent自报。无改动、无效JS、未完成试跑或无匹配报告均保留父版本。单次游戏故障回退并记入成绩，清理不确定停止。正式种子在优化器停止后生成，运行绑定规则/Runner哈希。

## 分支切换与设计偏差

开发中用户将主工作区切换到develop。原新增文件被一起保存进codex/wip-before-develop-20261123（2793f8ed），本任务没有创建该提交。按其子树只恢复狼人杀新文件到examples/和tests/，没有恢复原分支整体改动；旧运行及其他任务保持独立。重新适配corsi.agents.jiuwenswarm.runner、substrate.process.supervision、evaluation.evaluator等真实新路径，并重跑行为及后端验证。

最初预算建议决策15秒、优化300秒。真实新分支canary测到Jiuwen一次发言约73.99秒、Mini约26.41秒，包含冷启动与推理，因此默认决策120秒、每席每轮优化1800秒、单局3600秒，仍可配置。投票与狼刀并行提交，公开发言保持顺序。原生初始化材料放容器本地盘，输出目录保存脱敏审计。

首版未实现崩溃自动续跑和最终独立留出测试；原始记录保留，新的执行用新目录。设计中harness目录收敛为单个JSON承载提示和JS代码，减少交付面且仍支持改代码。单机页面允许选择玩家视角，不是多人联网鉴权产品。

## 验证与证据

- Linux既有corsi-tetris-continuous:local镜像，init、禁外网；最终定向入口为python -m unittest tests.integration.test_werewolf_arena -v。包含完整8局预览、规则边界、身份隔离、同时投票、候选代码实际作用于输入/输出、原生协议替身、冻结对手/只替换一席、阵营平衡晋升及清理不确定停止。
- 浏览器实际跑完一局规则预览，核对发言、平票复投、终局、玩家私有查验、全知回放、联合演进页，修复视角下拉的option闭合错误。截图logs/werewolf-validation-20261123/frontend.jpg。截图来自已标注预览模式的对局。
- 当前develop真实模型canary：logs/werewolf-validation-20261123/develop-native-120s/report.json。Jiuwen与Mini各一次有效发言，无决策回退；两后端有真实审计和用量状态。只证明接入及一个决策，不证明完整真实对局或收益。
- 原生优化工具：python -m tests.integration.werewolf_native_tools_smoke，使用本机HTTP模型替身、禁外网。两种真实原生进程各3次请求，先读后写，产品独立哈希确认改变；未匹配probe时均被拒绝。证据logs/werewolf-validation-20261123/native-optimizer-tools/。第一次Jiuwen替身未先读文件，原生工具拒写；按真实工具协议修正替身后通过，没有移除读后写约束。
- 服务：http://127.0.0.1:8768，由本任务corsi-werewolf-arena-20261123容器提供。使用start.ps1按新布局启动，native_available=true，实际配置决策120秒/优化1800秒；未自动启动付费对局或正式优化。

没有执行完整5轮、每版本32局的真实演进，也没有实际胜率提升结论。优化路径的编排行为使用离线模型/组件替身验证，真实模型只验证两个后端决策。最终交付应分别声明这两种证据。

## 检视、遗留和提交

按jw-review只读检视新增场景范围，重点核对合法视角、候选执行面、单席替换、计分分母、原生清理和UI真假运行标识；后续候选或后端资源/协议变化须重新验证。未检视全仓或别的任务改动。

未注册统一corsi experiment、未打包为wheel内置资源、未做远程多人登录、未跑最终留出测试。真实局较慢，完整实验可能产生大量调用，启动前页面能设置局数和限时；默认五轮每轮最多288局，另加8局热身及本地试跑。

未自动提交或推送。若后续提交，范围限examples/werewolf_arena、对应两项测试、此F、关联D/S和自动索引；不夹带plugins/rsi-lab/tools/rsi_lab_core.py等其他任务修改。

## 最终复查（2026-11-23）

最终17项定向行为测试全部通过（35.61秒）。检视发现候选预检不应使用缺失players/alive的合成观察，已改为真实Game观察并增加有效候选交付回归。Mini资源准备时间从同一优化预算扣除，受影响的候选交付测试再次通过（3.81秒）。没有执行格式化或静态检查。

只读复查范围为本次新增examples/werewolf_arena及对应测试，对照根AGENTS、设计与W01—W08规约；未发现本次范围内仍需阻断交付的问题。原生冷启动速度、未执行完整真实演进、崩溃不续跑等限制保持显式。新接口迁移后的正常原生调用路径未再改变；最后修改涉及候选预检观察与预算扣减，使用对应行为回归验证。

## 真实一轮E2E跟进（2026-11-23）

用户授权真实一轮检查、修复异常后正式10轮。发现推理输出2048不足，并修复冻结父包与迁移后的模型路径；详见B_20261123_1936_werewolf-reasoning-output-budget。按用户进一步要求，两类输出均改为32000。新增冻结运行器run-experiment.ps1。修复后新容器corsi-werewolf-e2e-20261123-1936正在真实运行；正式10轮仍以完整一轮及进程收尾通过为前提，尚未宣称通过或启动。

## 2026-11-24：最终文件交付与晋升调整

用户明确取消最终版本与试跑版本匹配的准入条件，并要求参考俄罗斯方块的中间产物交付提示。已只读核对codex/wip-before-develop-20261123分支中tetris_arena/native.py：尽早写可执行改进、可反复交付、完整后写覆盖前写、截止时即使对话未结束也收集产品。狼人杀提示同步这些约定。

最终有效改动即进入平台正式配对评估；probe仅提供反馈，严格胜率提升才晋升，持平/退化保留父版本。普通模型失败、截止或非JSON收尾不再直接丢弃完整候选；清理不确定及受保护历史被篡改仍拒绝。已有旧报告保持原样，不把交付候选称为已晋升。

昨晚2034运行8个方向中4个留下不同于父版本的最终文件：Jiuwen建模/规划、Mini证据/规划；原门槛下候选正式评估0、晋升0。26项行为回归通过，包括模型失败但完整文件仍可交付、配对退化不晋升；真实原生工具配本地模型替身的双方交付验证另记录运行结果。

工具审计进一步核对：4个方向合计7次成功写入产品（Jiuwen建模1、规划2；Mini证据2、规划2），另有Mini绝对路径写入被拒1次，不计成功提交。提示已区分Mini相对path与Jiuwen完整file_path。两类原生进程配本地模型替身验证均3次请求读写并成功交付未试跑最终产品，尚未将此称为真实胜率提升。

## 2026-11-24：取消客户端token额度并重开10轮

用户明确要求取消token额度、修复游戏问题和明确工具接口，再从头启动10轮。共享请求选项支持显式max_tokens=null，省略配置时其它案例原有默认值保持；Mini原生Chat/Responses不生成输出上限字段，Jiuwen以null传给原生模型配置，双方本地模型替身核对实际请求均无数值上限。狼人杀默认使用null，冻结运行器明确传none防止继承旧额度。模型服务自身限制和墙钟仍生效，不声称服务无限token。

提示补全Game.observation准确字段、0..7动作索引、阶段/角色枚举、事件结构、女巫药物与合法动作、prepare/finish契约；区分Mini相对path与Jiuwen完整file_path。修复同局并行行动异常时未等待其它调用清理的问题，复用gather_owned；候选Node启动验证上限与玩家一致为10秒，VM函数仍100ms。

验证：游戏/原生后端兼容性60项unittest通过；随后补入同局并发异常取消与等待回归，游戏套件27项通过。两种真实原生进程配本地模型替身各3次请求完成读写交付、请求无数值token上限。真实服务双方各一次120秒决策均合法、无故障，证据logs/werewolf-validation-20261123/no-output-cap-20261124-0922/report.json。镜像无pytest，因此用测试原有unittest入口执行；未运行静态检查。

新启动corsi-werewolf-10r-20261124-0925：10轮、正式每版本32局、每席优化1800秒、决策120秒、单局3600秒、两类并发各2、8 CPU/10 GiB。不使用warmup_from，不加载昨晚候选或成绩，从初始产品及新8局热身开始。代码冻结到独立卷，当前仅报告启动状态，不称已完成10轮或取得提升。

启动核验：正式10轮容器已通过Frozen source preflight，Pid非零，report.status=running、phase=warmup。config确认rounds=10、evaluation_games=32、player_max_tokens=null、optimizer_max_tokens=null、warmup_from=null。尚未取得本次正式轮次结果。本次共享代码范围另含src/corsi/adapters/shared/request_options.py、src/corsi/agents/miniagent/resources/runtime/llm.py与tests/agents/miniagent/test_builtin_miniagent.py。

## 2026-11-24：迁移至通用群体算子

根据用户明确请求，将旧evolve独立循环替换为managed Recipe装配。CLI与前端都调用既有artifact_group、artifact_single_agent、group_lexicographic。游戏、harness执行、方向、接口、种子产品及本地工具移入task包；原game/arena/harness/players导入名是兼容别名。optimize.py仅保留通用入口兼容及旧训练记录校验工具，不再直接运行优化后端或晋升循环。

通用ArtifactSingleAgent增加可选role_agents绑定（Recipe可信配置），实际原生编辑归src/corsi/adapters/workers/native_edit.py。保留四Jiuwen/四Mini。普通模型失败或截止、执行已结束时仍采集当前文件；底层原生错误保留在审计，不冒充模型成功。当前完整文件经Scope和任务评估后决定晋升，不需要匹配probe。两类Worker均使用任务文件声明的probe命令，反馈包含实际结束对局；任务源只读且不向通用算子注入领域分支。

任务Target由当前快照取八份harness，在原生玩家中执行；Benchmark按四组身份与八次轮转报告平衡胜率。按局加权后取均值保证等权阵营评价。游戏核心未改规则。使用新会话加文件/历史，不添加虚假Mini持久会话能力；框架负责完成步骤恢复。

验证阶段仅运行离线Worker/preview及本地模型替身，没有恢复旧正式实验或调用新的真实模型。双方真实原生进程各3次本地请求完成读写交付，并核对无数值token上限。旧并行验证按用户资源要求结束；后续单容器0.5核/512MB，实际抽样约67MB。25项轻量检查通过；受管群体集成已经执行8个Worker、24局预览及持平拒绝，在前端归档投影字段处发现KeyError（归档run_id在event内），已修复，正仅重验受影响4项。最终通过数量以随后记录为准，不将暂未完成的恢复验证称为通过。

低资源最终核验完成：24项游戏回归通过，四加四绑定和两类模型失败中间文件保留3项轻量检查通过（1.05秒）。已提交的通用群体运行包含8次Worker派发、24局真实任务代码的preview对局，两个改变harness的候选与父本持平被Gate拒绝，其余角色no_change。复用该缓存修复并验证归档投影（run_id位于event内、EvaluationRecorder必须每个evaluation单独实例），再用resume_run确认没有重复派发Worker，回放仍24局。证据logs/werewolf-validation-20261123/managed-migration-proof.json与low-resource-recheck.xml。之前两个失败XML保留为问题定位证据，不冒称一开始全量通过。

验证期间仅单容器0.5核/512MB，抽样实际内存约67MB；正式模型调用为0。通用native_edit的Mini/Jiuwen原生进程另各完成3次本地替身请求并实际读写harness。旧正式10轮仍冻结；没有以新实现修改旧运行。验证容器完成后自动退出；Linux本地卷保留验证归档以避免未来重复计算。

实际影响范围：任务包及适配器examples/werewolf_arena/task/**、task_adapter.py、managed.py；旧导入名保留兼容别名；CLI、前端优化入口和冻结运行器改走框架。共享扩展为library/operators/optimize/artifact_single.py的可选role_agents及src/corsi/adapters/workers/native_edit.py，不含狼人杀业务分支。未重新运行完整俄罗斯方块实验或宣称真实胜率提升。


## 2026-11-24：按算子分离rollout/Optimize并发

按用户要求停止corsi-werewolf-group-8p-1r-20261124-1500，确认exited/Pid=0/退出143，保留记录。用户要求改造后重开，并明确rollout并发与Optimize并发必须分开、复用平台能力、保持通用且先只验证狼人杀。

复用现有Coordinator.run_calls与ProcessExecutor，为Evaluator增加协作式item入口和ManagedEvaluation.iterate；主线程保存事实，无额外线程派发器。ArtifactGroup增加rollout_workers，现有optimization_workers不改职责；默认1时不写入旧配置字段。内核校验受管容量，不把Task规则写入调度器。新增substrate.process.slots跨进程资源准入原语，TaskTarget与native_edit本地命令共享四个slot，防止两类对局额度叠加。

验证只使用狼人杀：0.5核/512MB单容器，4项验证全部通过（143.52秒），包含24局preview、角色隔离、中间文件、持平不晋升和恢复复用。读取已提交Target执行的started_at/ended_at确认实际峰值4，不只是配置写4。该离线验证Optimize并发为2以控制负载；重开配置Optimize为8，两者在证明中明确分开。证据werewolf-four-rollout.xml和werewolf-four-rollout-proof.json。非游戏通用测试文件已准备但遵用户要求暂未执行；不冒称其他任务已验证。未运行静态检查。

新建corsi-werewolf-group-r4-o8-1r-20261124-1627，8核8GB，rollout=4、Optimize=8，四Jiuwen四Mini，1轮每阵容8局，每席1800秒，客户端token上限取消。先doctor/prepare再run，运行共享四局额度，未复用旧成绩。当前只记录启动，不称已完成或有胜率提升。
