---
id: F_20261125_1237_tree-parallel-exploration
title: 通用演化树与六步多父本并行优化
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-25'
updated: '2026-11-26'
designs:
- D-20261125-1157-tree-parallel-exploration
modules:
- plugins/rsi-lab
- src/corsi/contracts
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/substrate
- library/operators
- library/orchestrators
- examples/cannbench_operator
- src/corsi/adapters/benchmarks/cannbench
files:
- library/operators/select/batch_function.py
- library/operators/select/quality_exploration.py
- tests/library/test_batch_function_selector.py
- plugins/rsi-lab/tools/rsi_lab_cannbench.py
- plugins/rsi-lab/tools/rsi_lab_cannbench_runtime.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/index.html
- src/corsi/contracts/models.py
- src/corsi/contracts/interfaces.py
- src/corsi/contracts/validation.py
- src/corsi/kernel/state/candidates.py
- src/corsi/kernel/state/versions.py
- src/corsi/kernel/state/history.py
- src/corsi/kernel/assembly.py
- src/corsi/orchestration/runtime.py
- src/corsi/orchestration/operators.py
- src/corsi/substrate/storage/archive.py
- src/corsi/substrate/reporting.py
- library/operators/select/agent_tree_selector.py
- library/operators/diagnose/agentic_diagnoser.py
- library/operators/optimize/agentic_mutator.py
- library/orchestrators/tree_exploration.py
- library/orchestrators/__init__.py
- src/corsi/kernel/registry.py
- src/corsi/adapters/benchmarks/cannbench/public_validation.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe_client.py
- src/corsi/adapters/benchmarks/cannbench/benchmark.py
- examples/cannbench_operator/cannbench_product.py
- examples/cannbench_operator/gate.py
- examples/cannbench_operator/task/parallel
- docs/development/tree-exploration.md
- docs/support.md
- pyproject.toml
- examples/cannbench_operator/operator_options.json
- tests/kernel/test_evolution_tree.py
- tests/kernel/test_evolution_round_commit.py
- tests/library/test_tree_exploration.py
- tests/library/test_cannbench_parallel_assembly.py
- tests/library/test_cannbench_task_functions.py
- tests/adapters/benchmarks/cannbench/test_public_validation.py
- library/operators/diagnose/joint_artifact.py
- tests/library/test_joint_artifact_diagnosis.py
- src/corsi/adapters/benchmarks/cannbench/device_selection.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/kernel/runtime.py
- src/corsi/adapters/benchmarks/cannbench/profiling.py
- src/corsi/adapters/benchmarks/cannbench/ablation.py
- src/corsi/adapters/benchmarks/cannbench/experiment.py
- src/corsi/adapters/benchmarks/cannbench/probe_service.py
- tests/adapters/benchmarks/cannbench/test_device_selection.py
- tests/kernel/evaluation/test_dispatch_plan.py
---

# 实施与取舍

用户授权直接实施，明确只做模块测试、不跑端到端。本特性独立于先前 CANN 串行迁移，不覆盖其历史验收结论。设计处于 active/in-development，尚未用户验收、提交或部署。

扩展现有 CandidateTree，复用归档和快照身份，避免维护第二份树；通过 PreparedRun/runtime/history/read_report 对单线与并行提供相同摘要。新增通用 AgentTreeSelector 和 ParentSelection；由算法判断潜力，框架校验资格、数量、多样性与理由。重复初始父本仅用于启动池不足时的探索。

新增 tree_exploration 编排，复用其余通用五阶段和受管 map/evaluate_many。冻结轮次计划；分支失败独立收尾；所有交付结束后正式评测；核心 commit_evolution_round 核对全量证据，再以单一标记发布保留池与选中版本。候选可以慢于父本，CANN 探索 Gate 仍保留正确候选。

CANN 新模式显式选用，prepare_seed/build_recipe 默认与 CLI 默认仍为 default，保证现有前端和冻结运行继续可用；未同步插件。新任务文件仍承载领域规则和知识，未新增 CANN 专用算法。交付服务调用本地 CANNBench 源码已核实的官方 --no-perf 完整正确性入口，绑定最终源码；完整覆盖、错误身份、失败/超时、改后失效及公开异常日志均独立检查。复用现有资源槽能力串行共享卡验证，模型会话仍四路并行。

## 验证

最终在现有 Linux 镜像中只读挂载当前源码、--network none、覆盖 Python 导入路径，执行 140 项离线模块测试，全部通过（12.18 秒）。范围为树投影/真实归档报告、旧候选树与历史查询、选择验证、并行阶段屏障/局部分支失败/重放、轮次证据与中断提交、CANN 新旧装配/任务 Gate/完整正确性与日志回执。没有运行模型、SSH、NPU、Gateway 或 create_run 端到端流程。

Windows 下基础离线模块组先有 117 项通过；涉及归档目录 fsync 的旧报告/历史夹具无法在 Windows 完成，改在 Linux 跑通，没有修改底座耐久语义。Linux 首轮只读目录的 pytest XML 输出路径错误，随后改写 /tmp；真实归档夹具补齐正式报告引用；多父本控制步骤 parent_id/收尾兼容问题补测后通过。旧测试中的单模型 Evaluator 替身在 Windows 等待，已中断，不记为通过。

## 检视与未验证

人工检视注册/配方装配、Select context 与报告交接、候选来源/Filter/Gate 引用、提交标记与版本/报告消费者、最终源码凭据和私有目录权限。未宣称真实端到端、模型方向多样性、设备吞吐或部署验收通过。镜像未重建，前端模板未切换；运行新模式需显式选择并在后续授权下端到端验证。已安装 wheel 的资源验证尚未执行。本次未运行格式化或静态检查，不提交代码。

最终检视后补充提前拒绝正式测评并发超过容量，以及串行模式误选多父本选择器。针对受影响的编排与 CANN 装配运行 17 项定向回归，全部通过（2.62 秒）；其余 140 项结论适用于此前同一实现范围。

## 同日修订：单 Agent 联合诊断

用户指出独立诊断不符合要求并明确要求一个 Agent 联合比较。修订替代本记录前文的独立 Diagnose 安排，沿用同一设计和实施记录。新增通用 artifact_joint_agent_diagnoser，受管绑定提供全部父本真实 ScopeView 和过滤后的 Train 反馈；一个报告式 Agent 同时读取源码、任务文件、反馈和树。严格 joint-diagnosis-v1 交付总体比较及完整槽位方向/理由/验证计划。报告经校验后按槽位拆给四路实现，并记录共同来源；失败不降级成几份独立诊断。重复父本允许按潜力不均匀分配名额，但不能交付完全相同方向。Select 可选版本摘要与树一起冻结，恢复不会被后续父本测量改变输入身份。

现有 Linux 镜像只读挂载工作区、关闭网络，定向执行联合诊断、六步编排模块替身、CANN 新旧装配和契约回归：76 passed in 5.99s。测试确认只调用一个诊断 Agent 的替身，四份源码/反馈可读取、源码不可写、私有评分不进入输入；拒绝缺项、重复编号、错误父本、空方向/验证计划及重复父本同方向；覆盖联合失败、缺父本反馈及恢复。未启动实际模型、NPU、SSH 或端到端实验，未切换前端或重建镜像。首次 Windows 收集因绑定导入 fcntl 不支持而停止，Linux 通过；此前 140 项为修订前证据，不冒充本修订的全量回归。

用户另询问动态分卡：当前仍用冻结 eval.device，完整验证通过平台槽串行共享该卡，正式评价默认一路。设备负载感知、卡池占用租约和按卡号派发尚未实现，不将该讨论记为已交付功能。

## 同日修订：无锁动态分卡、批量派发及一次诊断返修

按用户后续明确指示实现：Benchmark 提供负载规划，框架通过受管方法冻结并执行 wave/phase；CANN 批次内不同对照组用不同卡、父本与候选同卡串行、卡不足分波，独立调用实时选较空闲卡，不设置占用锁。Rollout 延迟执行后统一 evaluate_many，最终正式测评同样批量派发。新并行 CANN 配方默认4路及 auto 卡池；旧固定卡配方不改写。发现官方会重装 wheel 和 OPP，动态模式隔离每次 venv/vendors，移除已识别的全局评分锁，防止跨卡候选互相覆盖。查询/卡号写入回执，失败不伪造空闲值。

联合交付第一次被调度校验拒绝时，保留原执行与费用，以独立控制 attempt 反馈错误/原文返修一次；第二次失败不实现，执行超时不返修。成功分支来源绑定实际修复调用。

定向离线组先55项通过，一次返修相关组39项通过；最后单容器限制512MB、1核、无网络，69项模块全部通过（8.11秒），容器已退出。覆盖分卡/配对/分波/冻结恢复、安装目录互不覆盖、旧评分、联合诊断/返修和配方装配。没有用这些替身结论冒充真机验收。用户反馈内存后检查：无运行容器，WSL实际使用1127MB、缓存4585MB；用户自行重启，随后仅用受限容器完成测试。

用户随后授权真实端到端。从 f4505faa90fb9964ad5e0d0240233d2191b8a296f33bcaab306a770117db246d 的 IRN 源码开始，原知识库，1轮、4实现/4正式评测，容器1.5GB/2核。启动 cann-irn-tree-20261125-150345，卷同名-runs，当前源码只读挂载在现有镜像；launch.json 在 local_runs 对应目录，包含父本和源码包摘要。较新gpt50续跑卷只有seed，没有新正式归档，parent_score也指向该版本。真实结果待运行归档核对，未宣称成功。

### IRN 真实运行准备与当前连接阻断

首次容器使用路径配置文件而未加入独立 credentials.env，在首次分卡查询前失败，未运行基线。已修正启动器加入原凭据文件，不输出秘密；复用首轮完成复制的原知识库卷，避免反复从Windows挂载读取整包。发现原知识库约60MB，联合输入重复四份会超默认64MiB，因此受管绑定去重父本ScopeView，并共享所有父本一致的只读context文件一次；源码仍逐槽位完整提供、差异context保留，原知识库内容不裁减。12项受影响模块通过（1.41秒，512MB/1核）。

修正后的容器 cann-irn-tree-20261125-151219 已通过初始化建立正式归档，首次分卡查询失败于 SSH 传输超时。单独只读握手核对后，Windows宿主机与Docker均收不到192.168.45.33:22的SSH协议banner，约5秒EOF。当前没有运行容器、未执行官方基线或Agent探索。已询问用户重启后的VPN/内网是否恢复，待外部通道恢复后继续；不将TCP端口可连接误报为SSH可用。连接状态留存在该次 local_runs 目录的connection-status.json。


### IRN 实际故障及知识库复制修正

SSH 后续恢复。真实评测准备修正私有 venv 缺少基础 wheel 依赖、正式评分顶层 measurement_device 不符合 wire 字段约束、Train Rollout 错误沿用 Val 条件的问题；对应定向组分别记录18项与21项通过。155343运行基线正确率1、评分48.87510756482983，随后四路Rollout阶段本地1.5GB容器OOM退出137，尚未到达完整联合诊断和实现终态，不能据此声称端到端跑通。

用户要求修正而非扩大内存：CANN Target 改用底座选择性投影，流式校验完整规范快照，仅解码/物化project；非源码context不再展开。隔离生成Agent使用root拥有、内容寻址的readonly context共享文件，源码工作区仍独立；UID准备跳过共享链接，交付验证只接受已登记目标与原始字节。缓存随执行容器清除，普通Worker维持旧暂存行为。

按本地正式归档确认6个唯一run_id，SSH只读检查192.168.45.33的/root/cannbench_ws/corsi-grading对应目录：2个不存在，其余共10个测评目录；job/project根均无context、knowledge、kb、knowledge-catalog.json、ROUTING.md误传。未删除服务器文件，未扫描或更改其他运行目录。

首组512MB/1核无网络Linux定向测试80 passed in 2.27s，覆盖底座存储、流式排除及身份校验、共享资源和CANN产品。扩展回归有32项通过后中断耗时集成替身，另发现既有Tetris政策初始哈希与来源清单不一致，属于无关资产，未修订。完整真实端到端仍未完成，未重建镜像或同步前端。

最小交付回归25 passed in 30.02s，包含真实CANN Target只打包build.sh且不调用完整load、隔离UID写共享文件被拒绝及交付异常链接拒绝。另用155343真实IRN快照在512MB总内存容器中四进程并行提取：均仅18个源码文件，无context目录，每进程峰值RSS约35MB，6.44秒完成；未调用模型、SSH或NPU。源码与文档检视未发现本次范围新增阻断项；未以此替代完整端到端验收。

### CANN 专用串行算子退役核对

用户明确以后使用通用算子。现有迁移差异已移除diagnose/filter/gate的cannbench.py、optimize的cannbench.py/cannbench_plan.py/cannbench_probe.py及cannforge交付/指导脚本，连同cannbench_registry、旧专用引用兼容及专用测试；本次不重复删除或改写运行中的模块。CANNBench Benchmark/Target、任务文件、检查/准入函数和评测探针仍属必要适配保留；default串行编排同样使用通用算子。修正support中专用算子仍可选的歧义。新增退役短名拒绝和两种正式配方全通用绑定回归，512MB离线Linux容器8 passed in 2.02s。旧专用配置不自动映射新算法，旧归档保留但不能用已移除实现继续执行；当前4GB IRN实验已使用通用配方，无需热改运行代码。


### 前端并行方法、可配置数量与现有实验读取

用户要求接入插件并读取当前实验，进一步要求可调并行数。CANN方法目录新增tree_exploration；提供独立探索/测评正整数表单，默认4/4，方法预览、保存、启动和容器CLI均保留实际数值。新建容器限4GB/2CPU。保留原通用串行方法，阻止把多父本/联合诊断误装到串行流程。运行入口只读挂载已冻结runtime-settings，resume不覆盖历史配方。进度按逻辑轮次合并控制和分支，避免一轮显示五次尝试。

4GB实验cann-irn-tree-20261125-163837沿用最佳IRN源码和原知识库；基线correct=1，score=48.81613845193165。通过插件adopt_run按原容器ID和/work/runs/cann-irn-tree-20261125-163837接管，前端名称irn-parallel-4gb-20261125-163837；没有重启或重复派发实验，原卷不变。插件已部署到用户安装目录并保留原配置、自动备份旧版本。当前Gateway未发现默认端口监听，在线页面刷新验证与实际完整优化结果分别待后续确认，不把安装部署当成浏览器验收。

必要验证：10项插件定向API回归通过，覆盖串行/并行预览保存启动、镜像ID换行、4GB限额、6探索/2测评传参、无效值拒绝、resume参数及轮次进度；12项已交付前端脚本行为测试通过，包含独立并行数表单传参。未运行格式化或静态检查，未启动额外优化实验，未提交。

已安装插件的实际API复核完成：方法目录返回多父本并行优化；/api/runs可见irn-parallel-4gb-20261125-163837；/api/run返回success=true、running、无archive_error，进度为第1轮并行探索/诊断Diagnose，current_calls为attempt-0-diagnosis:diagnose。这些是安装实例的API读取证据，非浏览器在线渲染或完整实验成功证据。

### 联合诊断提示词修正

用户要求参考旧诊断prompt，交付方向与明确验证方案而非自行下结论。查阅HEAD中原专用_DIAGNOSIS_PROMPT与当前串行任务，保留观测/假设/缺口、实际知识证据与1至3步可证伪验证要求；仅修订task/parallel/DIAGNOSIS.md，不恢复专用算子或强制AB。强调唯一父本计数、重复测量不能支持版本排序、每分支主要机制和最小改动、支持/反驳/不确定结果、官方容差、实现可否定假设、性能由中央测评验证。joint-diagnosis-v1 schema不变。Windows配方装配定向2项通过（1.43秒）；没有新增模型调用，也未声称prompt行为已由新实验证实。当前实验已进入实现，原快照任务保持冻结，新prompt只作用于后续新建实验，插件使用源码task挂载无需另改界面。

### 父本选择中的长期停滞

用户要求长期优化停滞降低优先级。修订AgentTreeSelector平台指令：按多轮/多个独立子探索的正式进展识别父本及谱系停滞，软降权并优先探索其他潜力父本；引用实际历史，区别噪声、缺测、基础设施失败、初始无历史与真正无改进。保留新机制回访与少父本覆盖/重复策略，不设未经验证的固定阈值或永久禁选。仅调整提示词，不改变ParentSelection/schema/恢复记录。选择器相关4项模块回归通过（Linux512MB/1核，3.34秒），未调用模型验证排序效果。当前实验本轮选择早已完成，本次不重选；后续新运行使用新指导，冻结旧实现的恢复需沿用对应版本。


### 通用批量函数Select与四权重示例

用户明确Select通过函数批量返回父本，并要求首版包含四个权重。新增通用BatchFunctionSelector（注册batch_function_selector），可信回调签名versions/history/count/ctx/parameters，返回既有ParentSelection；不改变底座与单父本协议。包装器验证函数签名、池覆盖与返回值，异常不兜底；函数源码加入冻结身份。具体例子独立维护于select/quality_exploration.py，按质量+近期子代收益+探索-停滞排序，默认权重0.4/0.2/0.25/0.15，全部归档分项、统计、权重与逐槽位选择。无历史不惩罚，缺分failed不当作算法停滞；重复槽位采用临时访问，完成前不改树。最小收益阈值默认0，可配置以适应噪声；相对收益使用父本当前正式分，历史重测波动仍有影响，不宣称统计最优或UCB保证。

新建CANN并行配置及插件方法默认改用该函数，保留AgentTreeSelector显式选项并保留完整Agent后端配置。当前运行不重新选择、不改变已冻结父本或诊断。45项Linux512MB定向模块测试通过（6.02秒，涵盖函数/策略、身份、旧Agent和新旧CANN装配）；10项插件API回归通过（5.73秒），未启动额外模型/NPU实验。随后增加权重和溢出与基础OperatorContext兼容，最终受影响回归另记。函数参数的精细权重配置使用Recipe parameters，前端仍提供策略和并行数选择，未增加四权重表单。

最终函数与身份回归16项通过（1.75秒，含有限权重和溢出拒绝）；安装插件已更新并自动备份，配置保留。当前实验未重启、未替换其已完成选择。代码范围检视确认算法位于library/operators/select，底座ParentSelection校验和树归档仍复用原端口；未引入新数据库、模型调用或评测。尚未验证该四权重策略的真实优化收益。

### IRN探针失败的实际根因与修复

四个Agent共20次探针请求，17次平台扫描立即拒绝、3次重试预算耗尽，并非未提交验证。共享缓存受umask收紧和探针未继承可信链接登记表是直接根因，异常过滤又使日志为空。修复及26项/2项针对性证据见B_20261125_1743_shared-context-probe-validation；没有以离线通过代替重新跑通真机。

### 最新develop整合与真机验收启动

用户授权拉取远程develop、保留本地算子修改、持续修复至完整链路通过后启动10轮正式实验，中途不询问。当前分支跟踪co-rsi/develop，已快进到e43b35d9a2fa4a44d40ee82673e2258ff8769547。整合前HEAD a46122a8，stash c21c6b5feb3bb4d94a57a1e1392b7e9af5fc3143保留，另有local_runs/develop-integration-20261125-174831的tracked.patch、untracked.tar.gz及逐文件摘要。没有提交、推送、删除stash或清理外部目录。

约80个冲突主要来自上游规范化/框架重构与本地并行实现交叉。按函数语义整合后逐项处理行为冲突，保留上游新Harness源码运行方式、内核初始化及安全更新，本地CANN专用删除、通用批量父本/联合诊断/探针共享/批量测评保留。Codex旧运行实现不复活，非空异常诊断修复迁入上游现有入口。原未跟踪文件均在。未运行格式化或静态检查；语法树仅用于合并定位和语义对应。

修复残留的旧专用Gate常量导入，改由任务gate导出常量；兼容上游facility失败分类，fatal并行测试改为检验真实失败/取消与清理，保持上游complete允许失败计分的语义。101项模块组中100项初次通过，兼容修复后14项受影响回归通过；插件10项API、15项实际前端脚本/HTML契约通过。发现实际HTML缺并行数量控件，补齐DOM并增加交付HTML断言，避免mock DOM隐瞒空节点问题。

启动cann-irn-verify-20261125-180716：4GB/2CPU，原最佳IRN源码及原知识库，四权重Select、单Agent联合诊断、4实现/4评测、1轮验证。代码复制到该运行frozen-source独立只读挂载，后续修复不热改该实验；归档launch.json记录上游提交与source_identity。基线correct=1，score=48.72559393614932，已完成加权选择并进入四路父本Train评测，完整终态待核对。正式10轮尚未启动，必须先取得真实候选公开完整正确性、正式批量测评与树提交证据。

### 最新develop真机链路验收通过与正式10轮

验证cann-irn-verify-20261125-180716已于约18:44正常结束，exit0、OOMKilled=false，reason=attempt_limit。四权重父本回调真实归档0.4/0.2/0.25/0.15；联合诊断一次交付四个方向；四个实现均取得匹配最终源码的complete-public-suite通过回执、通过Filter，独立父本/候选正式评分均正确，四个Gate均accepted，evolution-round:round-0:commit一次发布四个候选。候选分数48.17404064233348、46.18998822088762、43.58134298746416、47.27540719248087，全部低于各自配对父本（约48.8至49.0），所以只证明链路完整可用，不宣称优化收益；选中版本仍8ac91ea011a2ee026d620cc61d5e3a759887004d8ad5c528d0079fd4442cdfea。

正式启动前通过只读归档门禁再次核对终态、非空retained、正式Val完整/正确以及最终源码回执，证据在local_runs/cann-irn-verify-20261125-180716/acceptance-proof.json。从选中版本导出纯源码tar启动独立10轮，容器cann-irn-formal10-20261125-184529，卷同名-runs，4GB/2CPU、4探索/4评测，总时限86400秒。沿用验证过的独立代码快照source_identity cd34e5cde443f99c882cf409bd2e51433adc4d8a709efd140ff2f894b28010bf，以及相同不可变镜像bb500a80fc3cb0f87f0f83816d97403e3f4585623b1c79ad4fdb4726bdeba4f6；上游e43b35d9。原知识库及模型配置沿用，未增加未授权实验。前端通过adopt登记cann-irn-formal10-20261125-184529-ui，未重复派发。当前正式实验运行中，尚未宣称10轮完成。


### 2026-11-26：8GB 默认值与十轮重跑

- 用户要求默认改为 8GB。CANN 插件启动参数与 runtime-settings.memory_mb 同步为 8g / 8192；已升级安装插件，保留部署备份。原运行配置不追改。
- 旧正式运行在 2026-11-25 19:42:47（UTC+8）被容器 OOM 杀死（137 / OOMKilled=true）。已完成第1轮；第2轮联合诊断完成，四路 Optimize 启动后约25秒退出，尚无该轮 Optimize 交付或候选 Val。最后归档为19:42:22的 branch-3 optimize:start。确定阶段为并行实现启动；旧运行没有逐进程内存历史，无法将具体分配点或进程认定为根因。
- 新运行 cann-irn-formal10-8gb-20261126-090339 使用同一已验证 frozen-source、镜像和初始父本，重新进行10轮，4探索/4测评；Docker实测 memory=8589934592，启动后无OOM。
- 增加本地每15秒的 cgroup memory.current / memory.peak / memory.events 和进程RSS采样，输出到新运行 memory-samples.jsonl，供后续峰值定位。采样不读取进程命令行或凭据。
- 验证：test_artifact_jobs.py -k cann：10 passed。整个文件15 passed、2 failed，分别为Windows临时路径文件写入异常及既有paper单agent诊断配置断言，未改动相关行为。


### 2026-11-26：实验详情演化树

- 既有树状实验详情将成绩折线替换为按真实父子关系绘制的 SVG 演化树；串行及 group 流程沿用原图。显示选中版本、待提交轮次、分支成绩和状态，点击或键盘打开节点文字详情。支持 Train / Validation 切换与大树滚动。
- records 通过公开归档创建独立 projection，排除控制 attempt，保留重复快照的独立节点，不把 parent-val 当作候选成绩。core 将 projection 与 optimization_flow 返回详情 API。
- 验证：前端行为测试16 passed，投影测试1 passed；真实旧正式运行只读投影为9节点（根、首轮4已提交、次轮4待提交），后者父本分别关联首轮分支及根。读取旧归档的辅助容器512MB不足，改为1GB读取成功；没有运行模型或测评。没有浏览器视觉验收。


### 2026-11-26：插件实验列表加载阻塞修复

- 实测 bootstrap-light 0.005秒，模板catalog 11.17秒。原列表请求被阻塞；20秒调用栈确认在 _merge_container_rows -> sync_container_run -> _copy_container_run 的 docker cp 等待。列表逐个同步所有运行中或adopted容器，包括已停止的归档，每个复制条目可等待180秒，且整个同步和完整records.summary持有全局_SYNC_LOCK。结果limit在上述操作之后才应用。
- 定点修复：列表合并仅读取已有镜像元数据和Docker状态，不主动复制完整运行归档；完整同步仍由详情读取/刷新入口负责，列表元数据允许来自上次成功镜像。
- 实际修复后discover_runs(limit=20, stopped=false)耗时5.357秒返回20条；回归覆盖运行中/已停止adopted列表不复制、不调用完整归档解析，以及同步失败保留镜像、Docker状态重发现，共4 passed。
- 遗留：catalog约11秒、详情完整解析没有在此次变更优化；不能宣称所有页面即时加载。诊断过程中两个慢列表探测进程已停止，未干预实验容器。


### 2026-11-26：模板目录缓存

- build_catalog 按平台根目录隔离内存/持久缓存，60秒有效；过期先返回上次成功结果，后台单次重建，失败保留旧缓存。core源码hash作为版本，升级失效。缓存基础目录，API随后附加当前settings/model_env，不持久化凭据。
- 手动连接、导入模板、应用数据集通过refresh=1强制重建；启动仍走既有校验。首次无缓存仍完整构建，未实现按需解析。
- 实测60模板完整生成6.6906秒，内存命中0.0073秒，新进程磁盘命中0.0973秒（含core加载）。缓存3项行为测试、前端16项通过。宽选catalog额外命中2项原有失败：配置保存schema校验及instruction/instructions模块断言；直接调用旧list_experiments/配置逻辑，不经过新缓存，未扩大修复范围。


### 2026-11-26：修正演化树成绩图坐标语义

用户明确要求保持横轴轮次、纵轴分数，父子点直线连接。替换早前按深度和叶节点排列的卡片树：根为轮次0，attempt-i分支为i+1；成绩映射纵坐标，跨轮父代直接连线。无成绩只列状态，不造零分；同轮同分允许重合，通过下方节点列表逐个查看。evaluation投影带snapshot_id，前端排除父本Train与候选身份不一致的成绩。保留选中版本、待提交样式、Train/Val切换与详情。

验证：前端16 passed，树投影1 passed。新增断言同轮同x、同分同y、高分更高、跨轮连接根、缺失候选分数不画点、Train无成绩不借用Val。没有运行实验或修改当前运行源码。


### 2026-11-26：精简谱系图与悬停详情

按用户反馈删除图下逐节点按钮列表，节点SVG title/aria-label携带轮次、成绩、父代、状态和版本，鼠标悬停读取。初始父本中性色；根分支按稳定出现顺序分配调色板，后代向上追溯首个根分支并继承颜色，连线使用子代谱系色。保留原轮次/分数坐标、跨轮父子线、待提交空心虚线及选中星标。前端18项通过，含不同分支不同色、子代继承祖先色、无节点列表和悬停父代信息。Token覆盖故障见B_20261126_1054_native-agent-token-coverage。


### 2026-11-26：根出边独立着色及静态资源缓存修正

用户反馈点仍同色。现行JS已按根出边分谱系，但index的app/styles URL仍保留11月24/23日版本，旧CSS固定绿色可能覆盖新继承色。圆点现直接内联fill/stroke，不依赖旧样式是否支持--lineage-color；index同时更新app/styles资源版本为20261126-lineage-2。新增真实渲染断言根中性、不同根出边异色、后代继承分支色、后续轮次重新从根出发使用新颜色，以及实际HTML资源版本更新。前端19 passed。尚无浏览器缓存现场证据，因此旧资源混用是可解释原因而非已确认用户浏览器状态。


### 2026-11-26：终端风格节点悬浮卡

替换SVG原生title提示框为自定义HTML tooltip。沿用既有深浅主题变量、JetBrains/Cascadia等宽字体、直角细边框与谱系色顶线；头部状态、轮次/分支、主成绩及Δ父代分数、父代标签、12位版本号和提交状态分层展示，原因文本限3行。不再铺开节点列表。指针附近定位，边缘翻转并约束视口；pointer-events:none避免遮挡，离开点位/滚动/失焦或Esc隐藏，键盘focus可读。aria-label保留完整简要信息，无原生title双重提示。相同树数据不重建SVG，避免自动刷新打断悬停。

实际HTML增加tooltip容器并更新资源版本20261126-node-tooltip-1；前端20项测试通过，新增覆盖mouseenter/focus显示、失焦/Esc隐藏、右下边缘约束、文本转义、无原生title及父代差值。另以独立无头Edge渲染实际生成的悬浮卡HTML和已交付CSS，检查深色主题截图local_runs/node-tooltip-preview.png，层级、边框、谱系色和布局正常；样例数据预览，不是Gateway现场验收。


## 2026-11-26 诊断颗粒度与Transpose切换

直接按既有流程修正DIAGNOSIS.md，不改joint-diagnosis-v1字段：参照本地Lingxi agents/lingxi-evo.md的Stage2事实/假设/next_round_hint（prefer+avoid<=3），以及ForgeKernel meta/diagnose_prompt.md的单一主要缺陷、decision locus与一句patch_direction；结合meta/patch_prompt.md的Action/Purpose/Trigger/Cost/Depends on决策五元组。两者各自流程不同，仅迁移策略提示与实现分离的边界，不照搬CUDA工具、策略ID、数值Gate或里程碑系统。

每槽一个策略决策，明确适用case、未知与判伪计划，禁止细化成kernel实现方案或独立优化拼盘；保留实现Agent在编译/正确性证据下调整或放弃局部假设的权利。要求核对真实parent IDs、真实fast-path命中case，不把评分锚点当物理下界，不从缺失MTE计数推断瓶颈。统一评分由系统完成，最终完整公开正确性仍是交付前提。联合诊断模块测试与恢复测试35 passed；新prompt的模型质量需由新Transpose实际输出检验，未宣称已验证质量提升。

输入内存根因与修复详见B_20261126_1210_duplicate-scope-inputs。用户要求停止旧IRN并改用新Transpose baseline，已切换8GB/4分支/10轮，归档旧结果。


## 2026-11-26 develop 整合交付

用户要求将树状流程和CANN更新一起提交并合入远端develop，其他本地更新暂存。以co-rsi/develop 623d34f6为整合基线；保留上游宿主CLI与跨平台监督进程、JiuwenSwarm统一Worker/Target及Werewolf能力。独立工作区处理冲突，未热改运行中Transpose的冻结实现。旧CANN专用Diagnose/Optimize/Filter/Gate及CannForge辅助代码和直接专属测试删除，领域任务/知识/验证/准入在examples与Benchmark中保留，注册及模板改走通用实现。

上游组件身份契约要求显式声明implementation_dependencies，补齐TaskFunctionFilter/Gate的可信任务函数依赖，避免只改任务检查代码却不改变冻结身份。保留WorkSwarm原生用量与共享只读知识、压缩去重输入及监督进程及时释放。保留原任务同方法绑定，不覆盖上游Paper等领域配置。

验证：Linux相关后端首轮236项中227通过、9失败。2项为任务函数依赖遗漏，2项为受限容器内冷启动超出3s的生命周期测试，2项目录测试因测试工作区只读不能写缓存，另外3项为上游模板/方法保留规则变化导致的旧断言。修复/对齐后聚焦复验25通过，最后模板断言修正后单项通过；未重复整套长测试。Windows该模板单测因宿主虚拟环境配置校验失败未形成通过证据，以Linux复验为准。前端21项通过。wheel构建通过，核对树状编排/Select/联合诊断、CANN任务/checks/gate与发布文档均在wheel，旧四阶段专用CANN模块不在wheel。既有真实Transpose运行证据不替代此次上游整合后的新端到端验收，本次不另跑真机实验。

本地全量保险stash dce14743及local_runs/tree-release-backup-20261126-143408保留；不把凭据、用户本地评分配置和实验归档提交。该stash包含提交前完整工作区快照（含本次已发布改动），恢复其他改动应按文件选择，不能直接整包覆盖新develop。
