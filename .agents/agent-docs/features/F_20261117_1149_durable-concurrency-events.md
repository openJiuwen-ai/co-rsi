---
id: F_20261117_1149_durable-concurrency-events
title: Durable 并发与事件体系实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/orchestration
- src/corsi/kernel
- src/corsi/substrate
- src/corsi/contracts
- library/orchestrators
files:
- library/orchestrators/recipe.py
- src/corsi/contracts/records.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/state/journal.py
- src/corsi/kernel/execution/process_scope.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/scheduling.py
- src/corsi/kernel/execution/worker_events.py
- src/corsi/kernel/execution/worker_model.py
- src/corsi/orchestration/runtime.py
- src/corsi/substrate/metering/agent_core_meter.py
- src/corsi/substrate/storage/archive.py
- src/corsi/substrate/configuration.py
- src/corsi/substrate/evaluation/evaluation_records.py
- src/corsi/substrate/metering/llm_meter.py
- src/corsi/substrate/telemetry/observation_stream.py
- src/corsi/substrate/storage/run_events.py
- src/corsi/substrate/telemetry/runtime_logging.py
- tests/integration/pipelines/test_basic_operator_pipeline.py
- tests/integration/cli/test_cli.py
- tests/integration/runtime/test_durable_concurrency.py
- tests/integration/recovery/test_durable_concurrency.py
- tests/integration/assembly/test_recipe_assembly.py
- tests/kernel/test_execution.py
- tests/kernel/test_recipe.py
- tests/kernel/test_stage_timeouts.py
- tests/kernel/test_worker_events.py
- tests/substrate/test_run_events.py
- tests/support/concurrency_operators.py
designs:
- D-20261117-1138-durable-concurrency-events
updated: '2026-11-17'
---

# Durable 并发与统一事件体系实施记录

编排提交稳定调用，单协调者负责调度、提交和恢复，统一事件服务连接正式事实与过程观测。本记录承接 [D-20261117-1138-durable-concurrency-events](../designs/archive/D-20261117-1138-durable-concurrency-events/design.md)，保存实际实现、关键选择和验收证据；设计与当前契约分别由 D 和 S 维护。

第 1–6 节保存初版候选的实施与验证历史；当前事件边界已按用户的新要求收敛，替代范围和本轮证据见第 7 节。初版的消费者、统计投影和批次时间计算不再是当前基础链路。设计继续使用 active 生命周期，交付确认后按 jw-dev 归档；本次没有自动提交、推送或合并。

## 1. 实现与调用链

OrchestrationRuntime 在 map 开始前冻结批次；call 与 map 共用 Coordinator。Kernel._stage_steps 保存输入、固定时限与开始意图，然后交出执行请求；ProcessExecutor.iterate 推进真实监督进程。外部工作并行，校验、计量、候选生成、后处理和正式写入都在协调者线程完成。

调用成功终态包含 BoundOperator.complete 的最终结果；可归属失败保存结构化类别和证据。恢复先核对原身份，再复用终态或继续原 evaluation 的逐项恢复。批次按原有序 key 汇总，时间投影分别展示批次经过时间、等待时间和各执行耗时之和。接口与格式由 [S_21](../specs/corsi/S_21_orchestration.md)、[S_07](../specs/corsi/S_07_kernel-runtime.md) 维护。

### 1.1 两层额度与结束管理

逻辑调用窗口限制尚在推进的调用，执行额度限制同时工作的受管单元。用户确认 Guardrail 等待 TrainProbe 时让出执行额度，子评估取得同一额度；外层继续拥有原进程和逻辑调用，恢复工作前重新取得执行名额。该决策保留默认额度下的嵌套流程，契约唯一来源为 [S_10](../specs/corsi/S_10_managed-execution.md)。

每次新派发前先处理已观察的结果与 settled 用量，再检查停止条件。预算达限停止新派发并结算在途；取消与 deadline 由执行器确认结束。关键记录故障或执行状态未知阻止替代执行。collect_usage 排除在途目录，避免把其他尚未完成的 usage-starts 变成最终 unknown。评估隔离与计量口径见 S_05、S_06。

### 1.2 统一事件与消费

Journal、EvaluationRecorder、UsageRecorder 通过 RunEvents.commit 提交正式事实。高频过程事件使用独立有界分段流，runtime_logging 接入统一入口；正式完成日志直接从事实生成，原 stage_committed 过程完成记录不再重复维护。Worker 请求携带调用与执行上下文，协调者核对后导入过程事件，按执行身份保存导入游标。

消费者将游标、统计和 Span/时间投影一起原子保存。重复补读不增加账单、结果或恢复计数，内部冻结事件不作为额外重执行。管理查询按 record_id 去重；训练导出复用既有受控历史投影。Archive 写入故障使用独立 stderr 路径。当前类型、字段、游标、容量和保留参数由 S_04、S_14 维护。

## 2. 开发决策与原有契约的关系

本次扩展既有 Durable 与日志实现，没有替代 Archive 的事实权威或 Journal 的冻结/补交职责。采用同线程协作调度，是为了保持公开同步编排入口，并集中管理共享计量、记录和快照；进程的真实生命周期继续交给原监督执行器。

- 新运行保存 runtime_schema_version=1；旧运行从保存的 config 判断原格式，保留旧串行与结果恢复路径。
- 执行额度与驻留进程分开，是本会话唯一需要用户选择的执行设计决策；用户确认及理由保存在 D 第 10 节。
- 观测与行为配置分离。Recipe 的新观测参数可用于恢复会话，原持久身份不被覆盖；改变并发额度仍触发身份冲突。
- 正式调用终态与阶段结果分开。call_result 的阶段/角色位于 metadata，保留按 stage 查询阶段事实的原有语义。
- 消费结果可从事实重建；外部回调按可重放投递使用 record_id 去重，未增加外部遥测平台部署。

## 3. 设计验收矩阵

下表按设计 V-01 至 V-10 对应实际入口。测试使用真实本地文件、监督进程与终止证明；模型调度先使用可控适配器，再执行两次在线请求。结果判断来自正式记录、进程结束文件、独立用量重算及产物摘要。

| 验收 | 实际覆盖与入口 | 当前结果 |
| --- | --- | --- |
| V-01 串行与旧记录 | test_orchestration_runtime、test_kernel_runtime、tests/migration 及所有内置编排回归 | 专项通过；完整回归终态见第 4 节 |
| V-02 批次退出 | test_process_crash_recovers_partial_batch_without_reexecuting_saved_calls：A 终态、B 输出、C 在途时真实退出 | A/B 复用，C 按原恢复策略使用下一序号，批次顺序保持 |
| V-03 Rollout 后处理 | test_rollout_process_exit_during_postprocessing_reuses_completed_sample：首个样本完成后真实退出 | 原 evaluation_id，首个样本不重跑，调用终态一次 |
| V-04 两层并发 | 错序完成屏障、multiple_rollouts、waiting_guardrail 三项真实进程用例 | 输入序返回、全局执行峰值 2、额度 1 的嵌套 Probe 完成 |
| V-05 预算与取消 | settled_budget 与 cancel 两项用例 | 队列停止，已放行两项保留结算，取消后结束证明可恢复核对 |
| V-06 deadline/未知 | restart_after_fixed_deadline、unknown_execution_termination 及既有重试/恢复专项 | 原 deadline/次数保留；缺结束证明不派发替代 |
| V-07 通知前退出 | test_real_exit_before_notification_or_consumer_cursor_replays_fact[notify] | 正式事实补读一次，统计与原事实一致 |
| V-08 游标前退出/截断 | 同一真实退出用例[cursor]；segment_rotation_tail_gap_and_queue_bounds | 原子统计重放、过期/残缺范围可见、正式事实保留 |
| V-09 身份/脱敏/可见性 | worker_context_validation、training_consumer；在线材料凭据扫描 | 错身份与过程流提交正式类型被拒；训练投影不放开反馈边界 |
| V-10 混合负载 | load/measure.py：10,000 过程事件、100 正式 stage_result，包含日志与消费 | 结果与容量测量见第 5 节 |

## 4. 验证执行与候选身份

候选基线为 ed983db2，加本 worktree 的未提交差异。Python 使用主检出已有 CO-RSI/v1_mvp/.venv；各测试命令显式将本 worktree 的 src 和项目根放在 PYTHONPATH 前部，真实子进程沿用该路径。未运行格式化、lint 或静态检查。

### 4.1 完整回归

完整收集清单及两组文件集合保存在 `.agents/local/artifacts/durable-concurrency-events-suite/manifest.json`，收集 1,732 个节点。A 组 72 个文件、B 组 71 个文件，文件集合无交集、并集等于完整收集结果；两个 runner 启动前核对 27 个 Python 文件的内容摘要。日志与退出记录分别位于：

- `.agents/local/artifacts/logs/durable-concurrency-events-verified-a-_k664et6/`。
- `.agents/local/artifacts/logs/durable-concurrency-events-verified-b-ejxe0pbh/`。

完整回归结果：A 组 829 passed、11 skipped、80 subtests passed，905.14 秒；B 组 815 passed、77 skipped、55 subtests passed，935.85 秒。两组进程状态均为 exited、退出码均为 0；合计 1,644 passed、88 skipped，另有 135 个子测试通过。

独立执行 suite/verify.py，退出 0：逐项核对 1,732 个节点无遗漏、无重复，两组并集等于再次完整收集结果；27 个 Python 文件的 SHA-256 与启动清单完全一致。结果保存在同目录 result.json。此清单在取消清理修复和测试桩入口交接后重新生成，此前候选结果独立保留，不混入最终统计。

88 个跳过项按日志原因归类：23 项需要 Docker 镜像或 socket，33 项需要可选 QA 依赖或离线缓存，18 项需要 FlashRSI 参考检出，9 项需要受管 Linux/JiuwenSwarm/CANNForge 环境，4 项仅适用于 Windows，1 项需要指定安装 wheel 的解释器。

### 4.2 专项与修复复查

执行入口均为 `python -m pytest <路径> -q -o addopts=''`；详细路径由上表和源文件定位。开发中取得的关键结果如下，后续更改影响到的范围已单独重跑。

| 范围 | 实际结果 | 说明 |
| --- | --- | --- |
| 第一增量事件、Archive、旧编排 | 90 passed，退出 0 | 初期入口与兼容基线 |
| 第一增量恢复/迁移/日志 | 67 passed，退出 0 | 不代替本轮完整回归 |
| 事件、并发、观测恢复 | 56 passed，退出 0 | 包含进程退出与完整调用终态 |
| Recipe 入口、事件与并发 | 63 passed，退出 0 | 观测可变、执行身份不可变 |
| 事件、用量、并发、日志 | 71 passed，退出 0 | 计量投影与已有 SDK 计量规则 |
| 内部冻结重试重复计数 | 先复现 2 次/预期 1 次，修复后事件/并发/日志 45 passed | 修复只过滤内部 event: 条目 |
| 事件/并发/观测参数最后复查 | 44 passed，退出 0 | 增加不含新用量时沿用原子账单的验证 |
| Archive 错误诊断收尾 | 92 passed，退出 0 | 直接 stderr、故障保持 paused、无事件回调 |
| 去除重复参数检查后 Runtime | 28 passed，退出 0 | 批次、恢复及旧 call/map 回归 |
| 取消竞争修复与时限桩交接 | 47 passed，退出 0 | 执行器、时限、真实并发恢复 |
| 独立真实取消验收 | 8/8 通过 | 预先限定次数、逐次日志与退出码保留 |

初期一次全量为 1608 passed、88 skipped、3 failed，失败来自沙箱禁止 ps；允许进程查询后执行器专项 7 passed。中间候选有 CLI 观测追加和 Trace 文件清单的过时断言；已承接为正式产物不变、流前缀不覆盖和 Trace 引用完整性检查，修订后相关 43 项通过。三轮因候选更新停止的中间回归均记录退出 143，不计作验收通过。

## 5. 在线验收与负载测量

在线验收经用户授权读取主检出的 .env，使用 DeepSeek-V4.1-Flash-1017 完成两个并发 Diagnose。每项配置最多 64 输出 Token、SDK 与阶段无自动重试；输入为无项目私有数据的短标记请求。结果分别是 OK ALPHA、OK BETA，在线用量为 61 + 58 = 119 Token；加本地评估已知用量 5 Token，整条记录为 124。

原批次再次读取未增加模型请求、执行目录或用量事实，保存了 4 个请求/响应 Trace 产物。批次经过时间 11.608335 秒，执行耗时之和 14.976686954 秒。原在线辅助脚本已完成全部验收断言后，在汇总输出时误用了字段名；改为只读已保存事实完成结果复核，退出 0，没有追加模型请求。109 个验收文件扫描未发现凭据原文。可复现材料位于 `.agents/local/artifacts/durable-concurrency-events-live/`：run_live.py 与 operator 用于新建验收，verify_saved.py 只读复核，result/acceptance.json 保存本次结果。

### 5.1 混合事件负载

测量工具为 `.agents/local/artifacts/durable-concurrency-events-load/measure.py`，用临时运行目录连续发出 10,000 条过程事件，期间可靠提交 100 条 stage_result，并让正式消费/日志同步参与。临时运行材料自动清理，最终数值保存在同目录 result.json。

- 正式提交中位数 1.365 ms，P95 1.854 ms，最大 2.319 ms；100 条结果均被消费。
- 待写队列峰值 8,525 字节，测量区间 tracemalloc 峰值 327,709 字节，丢弃 0，结束后队列为空。
- 采用 S_14 的集中默认容量与保留参数；测量描述本机该负载，不设跨平台延迟门槛。

复现时激活现有框架环境并设置 PYTHONPATH=src:.，从 worktree 根运行相应脚本；在线 runner 额外将其 operator 所在目录加入 PYTHONPATH，传入 --env-file 与独立 --output。只读 verifier 不构造模型客户端；measure.py 只需要 --output 指定结果 JSON 路径。

## 6. 检视与交付状态

按 jw-review 对基线到当前候选核对 source、配置装配、调用身份、派发/结果/后处理链、停止与清理、事实/过程分流和训练可见性。已复现并修正阶段查询受新终态影响、观测配置被外层 Recipe 拒绝、内部冻结重试重复计数、Archive 故障诊断回调和取消退出竞争；修复均有承接或专项证据，并由最终完整回归覆盖。

实际同步 S_04、S_05、S_06、S_07、S_10、S_11、S_14、S_21，以及原 D 的资源计数决策。最终差异复查与完整回归已完成，当前没有待修的已确认问题；实现与本机可执行的设计验收完成。保留单协调者、旧运行兼容及训练可见边界，范围内没有新增依赖。人工审查、用户验收、提交与合并分别判断，不自动替代。

### 6.1 取消退出竞争的复查

前一版两组完整回归共发现 6 个失败：5 个阶段时限单元桩仍拦截 execute，已保持所有原断言交接到 iterate；1 个真实取消场景触发进程组退出竞争，根因和正反例由 [B_20261117_1543_killpg-exit-race](../bugfix/corsi/B_20261117_1543_killpg-exit-race.md) 维护。该版退出 1，不计为最终通过；修复后重新准备全部节点与源码摘要。

### 6.2 已知范围与限制

首期范围继续是单机、单 run 协调者；外部遥测平台部署、多机接管与跨 run 配额按原设计范围另行处理。过程事件可因容量、保留或异常损失；正式事实可靠提交，损失不能被解释为业务未发生。在线模型没有匹配价格配置，费用保持 unknown，不能将 known_cost 的 0 当作免费；本地 none/缺失用量的完整度也按原规则显示。最终全量跳过项的原因与数量见第 4.1 节，原始日志保留。


## 7. 事件基础链路收敛

本轮继续使用原 Durable 调用、部分成功恢复、后处理恢复和并发调度，按用户要求将事件职责收敛为身份、传输、接收、校验、关联、存储及基础读取。当前 D 第 5 节及 S_04、S_07、S_10、S_11、S_14、S_21 已原地同步；S_06 中原事件统计段同步退回既有正式用量接口。第 1–6 节的历史测试与在线记录保持其原候选适用范围，本轮没有新增在线模型请求。

### 7.1 实际改动与边界

并发配置采用 max_operator_calls 与 max_active_workers，直接表示算子调用和正在工作的 Worker；等待子评测的外层 Worker 让出工作名额。旧 calls/executions 作为等价读取别名，归一化输出使用新名称；已保存 Recipe 和 Runtime 身份保持原内容，通过语义对照兼容恢复，实际上限变化仍拒绝。

装配入口在 Archive 建立后创建 RunEvents，以运行上下文管理刷新和关闭。Kernel、Journal、评估和用量记录器共用所属 run 的服务，执行器显式持有该服务；直接 Kernel/Orchestration 调用通过独立事件作用域接入，正式事实和 Worker 收集不依赖 run_log_scope。runtime_logging 仅保留日志适配与原日志输出。单独 Kernel 实例可显式 close；公共装配上下文在退出时统一关闭。

append_fact 仅可靠提交正式事实，不通知消费者。append_observation 校验并保存过程事件，禁止正式类型。read_events 按流分页并可按调用/执行身份过滤，游标按实际扫描位置推进；query_events 提供身份查询。原 consume、费用聚合、时间统计、Span 投影和消费者持久状态已移除；新批次结果仅保存 key 与状态，旧结果的历史时间字段不改写。模型请求/响应原始产物及关联字段保留，Trace 展示、统计结果、具体消费者及消费进度后续讨论。

Worker 文件传输由 kernel/worker_events.py 维护。执行器轮询时持续导入，公共收尾及 recover 在没有正常结果文件时也收集。目标过程流刷新成功后才发布源位置；同一 record_id 的内容摘要忽略主进程接收时间，重读保留最初事件，冲突指出 execution_id。身份索引从保留段重建，随裁剪更新；写入失败的队列身份不能被误当成已存储并确认源位置。observability 只新增过程段、必要 status 和 imports，不生成消费者结果。旧运行已有的消费者文件保留为历史材料，本轮代码不再读写。

### 7.2 断言交接与专项证据

原统计消费者相关断言按已确认的新边界交接：原子聚合改为事实提交不调用统计、进程退出后基础补读身份稳定、训练历史不受管理读取影响、传输中断重读幂等。原恢复事实唯一性、用量事实和报告计量断言继续保留；batch 时间投影断言改为结果 key/状态唯一、复用不重跑和不创建消费者状态。

- 第一轮事件/日志/Recipe 专项 63 passed、1 failed：独立执行器构造遗漏 events 属性，修正后进入后续验证。
- Worker 与 Durable 专项 43 passed；加入配置兼容后同范围 50 passed。
- 事件与日志专项 44 passed。
- 日志/装配/阶段时限/基础流水线专项 91 passed、1 failed：从 worktree 根启动，测试的相对价格文件路径不存在；从项目目录重跑该例通过，未修改其断言。
- 价格捕获、历史 Recipe 身份与生命周期、事件及真实 Worker 链路 40 passed。
- 最后一次事件、真实 Worker 与 Recipe 专项 66 passed，退出 0，包含目标写失败后不确认传输位置的负向验证。

真实 Worker 测试覆盖运行中可见、正常完成、业务失败、取消、os._exit 无结果、恢复重复导入、目标刷新后源位置保存前中断、身份伪造、正式类型伪造及相同身份不同载荷。配置验收覆盖新名称、旧别名、非法上限、冲突值、旧 Runtime/Recipe 身份等价续跑与上下文关闭。

### 7.3 完整回归与检视

本轮完整收集 1,749 个节点、144 个文件，A/B 各 72 个文件；清单与 31 个候选 Python 文件摘要位于 .agents/local/artifacts/durable-events-boundary-suite/manifest.json。日志及退出记录分别保存于 logs/durable-events-boundary-suite-a-t36_effk 和 logs/durable-events-boundary-suite-b-4e1onlah。A 组 851 passed、56 skipped、55 subtests passed，558.62 秒；B 组 810 passed、32 skipped、80 subtests passed，699.59 秒。两组均为 exited、退出码 0，合计 1,661 passed、88 skipped，另有 135 个子测试通过。跳过原因仍为 Docker/受管 Linux 环境、可选 QA 依赖或缓存、FlashRSI 参考检出、Windows 专属场景及安装 wheel 的解释器，完整原因保留在本轮日志。

独立执行 durable-events-boundary-suite/verify.py，退出 0：1,749 个节点无遗漏、无重复，与再次完整收集一致；31 个 Python 文件的 SHA-256 与两组启动清单完全一致。结果保存于同目录 result.json。专项和完整回归覆盖并发额度、部分成功与后处理恢复、旧记录读取、正式计量和报告。

按 jw-review 核对运行入口 → 事件生命周期 → 正式记录器 → 执行器持续/最后收集 → 过程存储 → 基础读取及原日志、报告调用链；检视以本轮固定候选为准，已完成实际差异复查，没有待修的已确认问题。本轮范围完成，具体消费者、统计结果及 Trace 展示仍按设计留待后续讨论。未运行格式化或静态检查，未提交、推送或合并。


## 8. 提交、同步与主检出汇合

用户在完成本轮交付后明确要求提交 worktree 修改，将主检出最新提交 rebase 到工作分支，再汇合到主检出，检查后清理 worktree。设计据此按 shipped 归档，保留原标识；初版和本轮实施证据继续由本文件维护。

汇合前主检出为 11e7d1ba，包含 Guardrail 预筛选归并；工作分支基线为 ed983db2。提交范围为本特性代码、测试及 D/S/F/B 文档，主检出原有 AGENTS.md、GEAR 笔记和图片独立保留。原功能提交 279a5f90 经 rebase 后为 c173d77c，直接建立在 11e7d1ba 之上。冲突位于生成索引、Spec 元数据与两侧追加的 Recipe 测试：保留主检出 Guardrail 契约和正确路径，接入本特性条款，两侧新增测试均保留，索引重新生成。生产代码的自动合并经实际回归核对。最终以 ff-only 更新 co-rsi-architecture，没有新增 merge commit。

rebase 后 Guardrail、Recipe、策略、Durable 并发与 Worker 事件定向回归 96 passed，退出 0。完整回归 A 组 897 passed、56 skipped、55 subtests passed，592.79 秒；B 组 784 passed、32 skipped、80 subtests passed，696.68 秒。两组均退出 0，合计 1,681 passed、88 skipped，另有 135 个子测试通过。独立核对 1,769 个节点无遗漏、无重复，全部 458 个受管 Python 文件摘要与测试启动时一致；快进后的主检出再次核对，代码与通过验收的候选逐字节相同。跳过原因按完整日志保留，未新增跳过策略。

工作 worktree 的 160 个本地验收文件及原 pytest XML 已迁入主检出 .agents/local/artifacts/durable-concurrency-events-integration/，摘要清单为 archive-sha256.json；原 .agents/local/ 的相对路径保存在该目录 worktree-evidence/ 下。rebase 后的完整清单、退出记录、日志及独立结果位于 worktree-evidence/artifacts/durable-events-integration-suite/ 和 worktree-evidence/artifacts/logs/durable-events-integration-suite-*。历史日志保留原工作目录路径，不伪造新的执行位置。

主检出原有 AGENTS.md、GEAR 笔记、图片与 .env 的内容摘要保持不变。全部 11 个本 worktree 后台任务均已结束；核对工作区干净、材料摘要一致且工作分支已汇合后，移除 .worktrees/durable-concurrency-events 及 design/durable-concurrency-events 分支。其他 worktree 保持原状。本节为汇合后文档收尾，不改变已验证代码；未推送远端。
