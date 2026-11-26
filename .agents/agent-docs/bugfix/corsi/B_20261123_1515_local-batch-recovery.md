---
id: B_20261123_1515_local-batch-recovery
title: 本地Jiuwen实验批次迁移模式、失败计量和恢复状态修正
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-23'
updated: '2026-11-25'
designs: []
design_note: 用户确认修复本地批次脚本的明确错误并准备后续方法对照；不新增公开接口、持久化契约或执行内核，无独立设计。
modules:
- local_runs/20261123-jiuwen-remaining-smoke-first
- local_runs/20261123-harness-formal
- local_runs/20261123-jiuwen-method-matrix
- local_runs/20261123-jiuwen-remaining-smoke-r2
files:
- local_runs/20261123-jiuwen-remaining-smoke-r2/audit_final_batch.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/audit_transfer_handoff.py
- local_runs/20261123-jiuwen-remaining-smoke-first/README.md
- local_runs/20261123-jiuwen-remaining-smoke-first/README.initial-plan-20261123.md
- local_runs/20261123-jiuwen-remaining-smoke-r2/transfer_failure_audit.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_transfer_failure_audit.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/audit_completed_worker_inputs.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_worker_input_reference_audit.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/confirm_completed_transfer.py
- local_runs/20261123-jiuwen-remaining-smoke-first/validate_historical_transfer_pairs.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/audit_transfer_scores.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/inspect_transfer_failure.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/recover_transfer_reviewed.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/reviewed_tool_failure_evidence.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_reviewed_tool_failure_evidence.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/continue_ready_transfers.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_ready_transfers.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/continue_frozen_transfers.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/retry_ahe_transport.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/live_sync.py
- local_runs/20261123-harness-formal/batch_support.py
- local_runs/20261123-harness-formal/test_batch_support.py
- local_runs/20261123-harness-formal/resume_batch.py
- local_runs/20261123-harness-formal/verify.py
- local_runs/20261123-jiuwen-method-matrix/validate.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/batch_support.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/verify.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_completion_binding.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/accept_existing_opro.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/preflight.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/resume_after_verification.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/debug_observation.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/diagnose_tool_argument.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/inspect_task_profile.py
- local_runs/20261123-jiuwen-remaining-smoke-first/supervision_snapshot.py
- local_runs/20261123-jiuwen-remaining-smoke-first/summarize_completed.py
- local_runs/20261123-jiuwen-remaining-smoke-first/compare_miniagent.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/start_ready_transfers.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_early_transfer_handoff.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/audit_completed_transfer.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/tool_failure_evidence.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/test_tool_failure_evidence.py
---

# 现象与根因

本地派发脚本复制NQ baseline后只增加transfer_from，漏改mode，故框架预检正确拒绝，未调用模型。严格验收把完整但含output_limit失败计分的运行与未完成/设施失败混为同一状态，容易误读。旧脚本只在成功退出后累计用量，曾遗漏预算停止消耗；恢复逻辑又依赖手工串接与状态字面量，可能重复累计同一累计收据。上述均为被忽略的local_runs运行工具问题，不是公共Runner/Broker/计量内核缺陷。

# 实施范围

本轮不修改src、library、公共CLI或根README，也不将本地派发器提升为第二执行内核。batch_support仅处理配置/收据解释；resume_batch继续调用原doctor/prepare/run/evaluate，保留冻结镜像和运行身份。历史一次性脚本及失败收据不删除。

- transfer_config显式生成mode transfer、max_attempts0、training null及源方法；保留源baseline字典。错误旧目录保留，纠正后使用jiuwenswarm-nq-transfer-mode-fixed新目录。
- 按唯一运行名维护累计收据ledger，已失败或取消消耗也计入；重复同一累计收据不再加一次，计量回退拒绝，未知项不记零。16份已发生运行收据重新对账，已知5142759Token不变，历史1条模型用量不完整保留。
- 完成、验收与后续动作分开。完整output_limit允许带警告继续，其他执行错误仍阻断；prompt组已诊断模型多写/d的历史结果明确保留not_passed，不作为泛化放行规则。
- 已有完整CLI结果只走验收与零新增调用resume，不再次启动答题；未完成/不完整计量必须诊断。准备与真实执行可通过--prepare-only分开，命令收据使用新修订名保留首次错误。
- 多方法终态引用现有native_methods.NORMAL_ENDINGS；不再要求所有方法都以组件组attempt_limit和4个attempt结束。

# 验证

固定已安装镜像corsi-develop-validation:20261120-02，9项离线行为回归通过：迁移模式/源字典不变；output_limit与其他错误区分；未完成覆盖不误记完成；失败累计收据去重与单调性；已有执行观察与已完成结果复用；进度完成/验收分离；计量未知阻断；算法正常终态。宿主旧Python无pytest，未安装依赖，改用既有Linux镜像执行。首次本地恢复动作名称未统一的失败已修正后复测。

纠正NQ迁移doctor --components及prepare --offline通过，源资源、Task模型引用和执行预算由既有装配核对，模型调用0；plan为ready，不宣称迁移Test32已运行。正式继续入口为本地resume_batch.py，本轮只执行--prepare-only。公开运行/恢复语义不变。

未来矩阵准备10份源配置（SearchQA/HotpotQA各component、GEPA、ACE、OPRO、AHE）和15份条件迁移。10份在已安装包内load_experiment/plan_experiment编译通过；15份只静态核对模式与依赖，未生成的源运行校验必须延后。新方法真实调用0。

AHE沿用既有MiniAgent编辑器绑定及chat_completions，不用显式Worker runtime覆盖方法角色。组件/GEPA/ACE采用8题批量语义；OPRO/AHE现有原生全Train32，草案明确标注，不能当作统一batch8或等工作量实验。OPRO为4轮×4候选，ACE最多8个loop attempt，不能都称4候选。

# 遗留与交接

本地辅助脚本、方法YAML和结果表在local_runs被忽略，不作为已发布公共工具；没有自动提交/推送。正式CLI或跨机器批次管理若需新增产品能力，应另走设计，不把这些本地脚本直接塞进内核。未修改总体规划、figures或Skill边界；未运行格式化/静态检查。下一步先执行已准备的旧批NQ迁移，再决定新方法工作量条件并通过正式环境检查后启动；表格空格不得由配置通过或旧MiniAgent分数填成新Jiuwen结果。

# 后续用户明确的MiniAgent参数对齐

用户随后明确要求“以MiniAgent对应方法配置为基准，对齐算法参数，只替换Harness、必要的资源路径及后端通信设置”，覆盖前述手动限4轮/反思batch8草案。旧调整批次正常取消3个在途控制器，63个scope均清理并保存审计，精确run_id检查无容器/网络残留；320364已知Token保留，原始配置/成绩不改写。

独立20261123-jiuwen-miniagent-aligned直接解析当前MiniAgent对应YAML，SearchQA组件用官方examples/searchqa_harness/evolution.yaml及其baseline继承，其余为experiments/harness-method-comparison/miniagent-<task>-<method>.yaml。保存完整解析的MiniAgent参考副本和源SHA。10份新配置逐字段断言search、编辑预算、证据上限、objective、training、loop、evaluation、benchmark和中立system_prompt相等；共同Task/Worker模型预算与超时相等，仅声明后端、资源/Skill路径及通信差异。GEPA恢复reflection_minibatch_size3、max_attempts11且不添加max_iterations4；ACE恢复max_steps null；readonly_components不额外开放Skill/config。

MiniAgent模板evaluation.total_timeout7200与旧批13820不同，生成5个新配对基线，不借用旧分数；10个源与基线实际数据指纹、Task adapter、底层评分器、评估条件核对通过（ACE精确解包）。当前新批已开始3并发匹配基线，随后10源和15条件迁移自动按队列推进；无累计Token/费用上限，单次和算法时限原样保留。Skill权限不放宽、根README未修改、未提交推送。新批实时同步独立只读、禁网、0.15核；旧批标superseded而不是继续显示运行中。

# 当前代码镜像基准纠正

用户指出新实验应以当前代码为基准。先前沿用20261120-02镜像只证明旧d24772ec实现，不能代表当前6a7e907d，且差异涉及通用诊断/优化接口。本轮已正常取消旧镜像对齐批次的3个基线控制器，退出码130；46个scope清理/审计确认。224371已知Token保留，取消期间HotpotQA有1条模型用量不完整，不记零，也不把未完成基线当成绩。

以当前生产源码干净的Git HEAD6a7e907d构建规范归档及wheel，排除.env/model.env。依赖层仅在Git规范uv.lock字节和依赖声明完全一致后复用，应用wheel完整重装；镜像corsi-current:20261123-6a7e907d，ID sha256:e89c3f88757987d842fc85048cc0e6aa592487049257c49e3f89ecc26d2b72bc。390个Python源文件与当前Git归档逐字节一致，旧删除模块不存在；从site-packages加载，MiniAgent/Jiuwen环境ready，相关离线回归112 passed。归档发行排除tests，验证器补只读测试资源并复制到Linux临时目录，不用源码代替安装包。

独立20261123-jiuwen-current-6a7e907d新身份重新通过10项MiniAgent参数对齐及数据/Task/评分配对检查，当前3个匹配基线运行中，之后自动进入方法/条件迁移。只把当前代码先构建再固定，不再把冻结误解为沿用旧镜像；新旧结果不混用。MiniAgent参考文件仅参数核对，不代表已运行当前版本MiniAgent真实对照。根README不修改，无提交推送。

# OPRO完成状态误判的后续修复

20261123-jiuwen-remaining-smoke-r2中，OPRO真实smoke已正常完成一个batch、两个候选和Test4，CLI退出0，reason=attempt_limit，final_complete=true。Worker输入投影修复后不再发生原生压缩403（实现见B_20261123_1954_opro-train-evidence），两候选均正常rejected_gate。但本地normal_method_ending直接查询NORMAL_ENDINGS，遗漏框架completed()先处理的通用attempt_limit终态，导致整组误报acceptance blocked。NORMAL_ENDINGS只是额外方法终态，不等价于完整完成谓词。

只修复本地辅助脚本：传入实际Archive报告，复用corsi.run.native_methods.completed，不修改公共报告/算法/校验或冻结运行身份。离线两项绑定检查确认OPRO attempt_limit可完成，同时仍拒绝deadline、读取不完整、未选择版本和budget_exhausted。严格验证中的评估覆盖率、错误、用量、实际模型、Worker隔离、scope审计及零调用恢复要求全部保留。accept_existing_opro.py只读取已完成评分、重新验收和--resume核对；不为验收脚本误判再次付费答题。原失败验收回执保留，新验证使用独立recovery回执。

真实重新验收通过，恢复新增调用0；原OPRO评分及243109 Token/75次调用保持不变。续跑辅助进程以Windows进程HANDLE观察原调度器退出，等待其在途ACE结束后，要求原lease消失且无活跃jiuwen控制器，再仅处理未执行任务。已prepared输入不重新prepare，已accepted结果不重新execute，账本不清零；preflight和Broker启动回执按修订编号新增，原证据不覆盖。

交接实际成功，HotpotQA ACE验收通过后，仅派发剩余HotpotQA OPRO/AHE smoke。后续正式预检同时核对源/迁移数据逐划分SHA、Target条件、评估设置及实际底层评分器（ACE明确解包），只允许已审计的镜像标签差异。OPRO验收核对实际候选总数=冻结loop.max_attempts×batch.candidate_count，已对SearchQA OPRO真实归档确认2=1×2，新增模型调用0。迁移验收另要求attempts为空、Worker输入调用数0；不以mode配置声明替代实际证据。这些仅是本地CLI前后验收，不更改已冻结实验或执行/演进内核。

# 非阻断观测告警：已定位，未修改A/B公共内核

9/9演进smoke全部严格验收通过，九组32/16/32正式配置经数据/评分/Target条件检查后启动前三组。stderr中的observation sink unavailable可在已完成HotpotQA OPRO smoke的零调用--resume路径复现。独立诊断脚本仅替换进程内emergency诊断回调以记录白名单错误分类和静态调用位置，不改源文件、评分或冻结身份；两次恢复前后usage完全相同，新增模型调用0。

确认异常为Invalid observation attempt_id。src/corsi/substrate/evaluation/evaluator.py:309的evaluation_reused事件及:590-593的逐次评估事件在baseline/final没有attempt时仍发送attempt_id=None；storage/run_events.py:100-102要求已提供的身份字段为非空字符串。观测事件因此被丢弃，但正式call保存、评估报告、计量和恢复校验独立执行，已有全部smoke的正式验收不受影响。证据在r2/evidence/observation-zero-call-diagnosis.json与-r2.json。该缺陷属于现有B侧可选观测生产边界；遵守用户不修改A/B公共内核的明确约束，本轮不修补公共验证器或绕过其契约，不将其冒充已修复。后续若单独处理应由生产方省略不存在的可选身份字段，并覆盖无attempt的baseline/final/reuse；不应放宽字符串身份校验或为日志告警重跑付费评估。

# 正式OPRO的模型工具参数误用：保留失败计分

SearchQA OPRO formal以attempt-0-candidate-0命名的父本Train有一题执行报PromptAuditError；进一步核对snapshot_id为初始Root57c087f5cf33ab40018bb2a7d3c10b52d06229bfa47d8a7cec468554abe32e69，不能归因于候选改动。逐题failure_facts和受信审计确认：profile已在模型输入处验证（records非空且validated=true），所选Skill及其固定runtime identity正确；模型在同一次响应中发起两个read_file，先读已公布的strict_output/SKILL.md，再读/task企图列目录。后一个不属于允许的只读Skill文件，before_permissions保护正确拒绝，audit.failures仅为skill_read_rejected_before_permissions。上游1次调用正常tool_calls结束，用量3007 Token完整，网关无违规/未知用量；external_usage_complete=true。Task error及0分应保留，不能因一次模型工具误用放宽权限、重映射路径、改分或重跑整组消除失败。

独立证据evidence/opro-model-tool-argument-diagnosis.json记录逐题call SHA、身份、允许及误用路径、execution ID和计量，strict_full_run_acceptance_pending=true。这是模型行为失败，不是Skill加载缺陷；该诊断不自动把整组标为无异常通过，最终仍须完整评估、隔离、计量、cleanup及恢复验收，且所有行为失败单列。监督入口只对最近50个逐题记录做有界早期检查，最终验收仍扫描完整正式归档；观测分段后跟随最新分段，避免错误判断停滞。

本地tool_failure_evidence只识别上述窄模式：冻结profile identity完全匹配、至少一次validated模型输入、正常所选Skill读取、第二次read_file('/task')在before_permissions拒绝、完整无错误的上游用量；同时核对逐题task/snapshot/repetition和原agent-output artifact SHA，拒绝越出run的路径/符号链接。分类器按evaluation/task/repetition逐项匹配，其他execution失败仍阻断。实际Broker独立核验对应scope cleanup=true、容器exit0、1次调用、未知0、网关错误/违规0；并非通过改变实际退出码放行。

离线20项通过，覆盖profile未应用、身份不符、其他工具/路径、传输失败、用量未知/不一致、取消、其他任务错误、评估不完整、artifact篡改和外部链接均不放行。权威Linux卷上的已完成父本Train片段实际重验分类成功，原评估和评分未修改、原artifact SHA匹配，新增模型调用0；证据real-tool-failure-classification-check.json与tool-failure-classification-tests-r2.xml。只修改被忽略的本地验收，不变更镜像、Target、权限、评分或算法。完整组若含此行为失败，状态为completed_with_tool_argument_error，strict_passed=false、计数和逐题证明另列；output_limit_count仍只统计真实输出截断以保持独立网关审计，不把行为失败伪装成无异常通过。整组仍须满足所有覆盖率、实际模型、隔离、计量、清理及零调用恢复条件。

# 2026-11-24 AHE正式传输失败与独立重跑

HotpotQA AHE formal已执行完4次updated及Test32，EM=0.59375、F1=0.6857206825037707，但严格验收失败：归一化incomplete_usage=1，unknown_call_counts=0。2454190已知Token/417已知模型调用保留，不能宣称完整计量。唯一异常位于attempt-1:candidate-train的task 5a7383fb55429908901be2dd，第一请求200/tool_calls且4705 Token完整，第二请求约5037ms在request阶段触发transport类异常，无HTTP状态及usage。后续SDK请求因网关已停止出现泛化403；不是累计Token预算停止。现有脱敏审计不保留OSError子类，无法进一步确认底层网络原因，不伪造更精细根因。独立Broker审计确认相同异常且cleanup=true；权威卷192个scope全部清理且审计已保存。证据evidence/ahe-formal-transport-diagnosis.json。

不修改A/B网关、计量、评分或失败记录，不扩宽验收、不用零调用resume将已提交失败变成成功。用户已授权必要重跑且无累计Token/费用额度，以新身份jiuwenswarm-hotpotqa-ahe-formal-transport-r2使用同一77d96ec1镜像重跑原32/16/32、4step AHE。doctor/prepare及独立比对模型调用0，冻结Recipe仅name变化，数据Train/Val/Test SHA完全一致；evidence/*transport-r2-alignment-r2.out保存证明。新控制器只复用既有CLI调用与严格verify/audit/resume函数，单独ahe-transport-retry-plan.json，避免覆盖仍运行主dispatcher的内存计划。当前两个OPRO保持运行，重跑占第三实验名额。结果尚未完成，后续必须严格验收、零调用恢复，再在主dispatcher排空后衔接正式迁移依赖；不能直接将原失败源当作通过。

本地启动曾因Windows默认GBK读取UTF8脚本失败，随后比对器错误假定Recipe不含name；两次都在真实调用前停止，保留initialization/launch2日志，改用显式UTF8并精确只允许新name，已准备目录复用而不覆盖证据。launch3实际启动，新容器5e334c87207e；详细运行日志在evidence/*transport-r2-execute.err。只读观察器及SUPERVISION派生页加入独立retry计划；仅重启限速观察容器，未打断两项OPRO或Broker。没有公共功能、格式化/静态检查、提交或推送。


# 2026-11-24 AHE重跑完成：两题模型目录读取错误

transport-r2已完成4次updated和最终Test32，已知2194058 Token/388次模型调用，归一化外部incomplete_usage/unknown_call_counts均0。严格verify因两题execution错误阻断，原失败证据保留。独立只读扫描确认两题均先合法读取strict_output/SKILL.md，随后模型把目录传给read_file：一题为/task/jw_a19bc159/d/agent/workspace/，另一题为/task；profile模型输入已验证，唯一profile失败是skill_read_rejected_before_permissions，外部调用分别4449和4538 Token完整，网关无错误/违规。原Task错误与零分不改，不为消除模型失败再次重跑整组，也不开放目录读取。证据ahe-transport-r2-terminal-diagnosis.json。

本地独立reviewed_tool_failure_evidence.py保留既有全部身份/输入验证/计量/制品SHA检查，只为已人工核对的逐题call SHA b02fbef0e0c0e35a04f5d2b016f480aa5deed601b2f7d01512e40ffb04789bec显式匹配该workspace目录；通用tool_failure_evidence和运行时不变。未知记录、不同路径、篡改、缺用量仍不确认；不将模型失败伪装为输出截断或accepted。23项离线回归通过（既有20项加3项审阅目录/SHA/制品/计量负例），evidence/reviewed-tool-failure-classification-tests.xml。

独立verify_ahe_transport_reviewed.py完整读取正式报告、核对方法终态/实际模型/Train隔离/全部192 scope清理与保存审计，形成completed_with_tool_argument_error、strict_passed=false、tool_argument_count=2；selected_version=9798a76f3756e31ba8521543a7cc95c626e3488daf3af48e813e6b2c080621ef。完整导出和独立Broker审计/零调用恢复尚在进行，不能提前将本条等同最终功能验收。旧传输失败记录和本次严格验收失败均保留。

本次后续零调用恢复已完成：reviewed-recovery-acceptance.json证明恢复前后usage完全相同、resume_new_calls=0，192个scope独立Broker审计前后相同、cleanup=true、exit0、未知用量0、无网关违规或错误；运行归属容器及网络均已释放。ahe-transport-retry-plan标为completed_retry并显式has_model_errors=true；job为completed_with_tool_argument_error、functional_complete=true、strict_passed=false，原严格错误转存strict_acceptance_error而非丢弃。Test32中valid30，EM=0.6875、F1=0.7565104166666666，含两题原错误0分。迁移来源解析器区分accepted与usable：该组只有在完整复核、独立审计和零新增调用恢复证明均齐全后才可迁移；不宣称无错误严格通过。当前原十组来源中7组正常验收、1组带行为错误完整复核、2组OPRO待完成；旧失败源不会被用于迁移。旧ACE验收制品没有strict_passed字段时保留null，不伪造历史字段。

# 2026-11-24 用户暂停正式批次，改为仅smoke路径验收

用户明确要求全部暂停、所有实验只跑smoke、路径可行即可。已停止本批正式候补Hotpot OPRO及正式冻结迁移等待控制器；两个实际正式实验通过SIGINT受管取消，CLI均reason=cancelled/final_complete=false并保留已提交事实。SearchQA OPRO修复版取消时1670952已知Token/597次调用，旧Hotpot OPRO为5382846/1631；两组归一化外部用量缺失及未知均0。独立只读Broker扫描3667条状态无未清理记录，实际正式实验容器已退出。原整批正式目标标记paused，不能把用户取消标作适配故障或通过，也不自动恢复。

本地USER_PAUSE.json记录事实，FORMAL_RUNS_PAUSED及旧正式候补脚本入口门禁禁止误启动。新smoke-only-plan.json明确formal_execution_enabled=false，只有smoke和transfer-smoke阶段，复用8项通过且恢复新增调用0的真实来源smoke，补修复版Hotpot OPRO与独立SearchQA ACE各8/2/4、1轮，然后执行15条原冻结迁移路径各Test4/零Worker；初始资源亦实际走迁移加载路径。新计划不含原规模正式阶段，最多3实验并行，仍复用现有CLI/prepare/verify/audit/resume函数。root README/.env、公共执行及演进内核不改，无提交推送。

新smoke控制器曾在真实调用前因较早component/GEPA证明缺strict_passed字段失败，保留初次日志；旧证明复用需passed、所有评估valid==planned，计划中还必须accepted且resume_new_calls=0，不伪造旧字段。修复后两个新增smoke已实际启动，尚未宣称通过。详细日志及命令继续位于local_runs/C_开发与验证记录.md与r2/evidence，监督页显式标记formal_paused_by_user=true。

# 2026-11-24 仅smoke路径验收完成与清理

来源smoke 10/10通过（8项复用、2项新增）；新增SearchQA ACE与修复版HotpotQA OPRO均严格通过，恢复新增调用0。15条冻结迁移smoke全部实际执行Test4，共60题，15/15严格通过，零Worker/零演进尝试，无Task执行错误、未知外部用量或输出截断，恢复新增调用均0。新批次去重857129 Token/257次模型调用，不混入旧正式失败/取消或8项复用来源。

迁移准备曾在模型调用前正确拦截两类本地配置问题：旧component/GEPA来源卷路径误映射，及新ACE来源77d Task身份与旧迁移e89不符。分别保留预检失败和旧计划，四条component/GEPA转用已验收完成来源的只读资源fixture（不重新执行正式来源），两条ACE仅对齐其已验收来源的Task镜像；不放宽Target/预算身份检查或Broker许可。全部15条先通过公开plan_experiment离线编译，模型调用0；复用已准备目录，仅执行未开始的Test4迁移。细节及来源证明SHA在smoke-transfer-source-path-resolution.json、smoke-transfer-target-identity-resolution.json。

独立audit_smoke_only_completion.py终验通过，模型调用0：重新核对10项来源证明、Test4覆盖和Worker Train隔离证据；15条迁移来源provenance、所选资源字节与执行属性、固定根文件及实际归档root snapshot逐一相同，5条使用非初始资源。15条全部仅Test4、Worker输入0、四个受管scope均清理，前后独立Broker审计相同，恢复用量不变。证据evidence/smoke-only-completion-audit.out及.exit.json，不只依据运行状态或CLI退出0。

finish_smoke_cleanup.py在全部通过后仅关闭本批观察器/Broker/Compose网络，不带-v，保留运行卷和Broker状态卷；3797条Broker状态均cleanup_confirmed，剩余本批容器0，其他项目未动。证据smoke-only-final-cleanup.json。原正式实验、候补正式重跑及正式迁移仍受FORMAL_RUNS_PAUSED门禁限制，未恢复。根README/.env不改，无提交推送。最终报告local_runs/20261123-jiuwen-remaining-smoke-first/SMOKE_RESULT.md，详细过程在既有C_开发与验证记录.md。

本轮结论只覆盖用户改定的smoke路径可行性，不宣称原正式规模批次完成或演进效果提升。既有A/B可选观测告警仍按前述定位保留，不修改公共内核；正式评分/计量/审计证据完整。

# 2026-11-24 用户明确恢复正式范围：两组OPRO新身份

用户在smoke全通过后明确选择“恢复原规模正式实验及冻结迁移”。USER_RESUME.json记录该确认，旧FORMAL_RUNS_PAUSED改名保留历史，不清除旧USER_PAUSE、取消报告或计量。只补两组未完整结束的OPRO；复用其余8个已完成来源（7个正常验收、1个AHE含两题模型错误但已完整核验，仍strict_passed=false），不重新跑已通过结果或将模型错误洗成无错误。

恢复决策先做零调用检查：SearchQA原修复组已提交attempt-1-candidate-0:train报告complete=false/planned32/valid1/cancelled1/not_started30；HotpotQA旧组已提交attempt-3-candidate-2:parent-val报告planned16/valid4/cancelled1/not_started11，另含既有诊断解析失败。当前Evaluator对已保存report直接返回，对terminal item复用，不以resume重新派发其缺失任务（evaluator.py原逻辑），原时限亦保留。故不能通过修改记录/新evaluation-id/重置时限伪造原完整4轮×4候选。formal-resume-cancellation-inspection.json保存证据；以新身份jiuwenswarm-{searchqa,hotpotqa}-opro-formal-resume-r4重新执行原32/16/32、4轮×4候选、原完整Train策略。取消是本次新身份重跑原因，不是发现新的代码缺陷。

formal-opro-resume-plan.json独立记录本次两组；复用现有CLI/doctor/prepare/verify/audit/resume，无新内核。固定已验证镜像2b9b100a（150项离线回归及真实smoke已通过），Worker/native_methods文件SHA仍为e65d5e56/77a000df；Task保持原77d镜像。两组实际配方仅name不同、Train/Val/Test SHA与各自被取消来源完全一致，4轮及每轮4候选检查通过，预检/准备/对齐模型调用0后实际启动；最多3实验并行，无累计Token/费用限制，不修改每调用限制和方法参数。

冻结迁移等待控制器引用新正式来源，必须等待全部来源完整复核及当前实验结束；原30项条件迁移（smoke Test4及正式Test32）仍复用旧规则，初始资源按旧计划记录不重复正式基线；此前全部15条路径smoke的通过证据保留。实时限速观察重新启动，SUPERVISION顶层已切换正式恢复计划，旧smoke报告保留当时状态并追加恢复注记。当前两项正式执行正在进行，尚未宣称通过。详细命令、状态与独立身份位于r2/evidence及formal-opro-resume-plan.json。

Smoke全通过只证明已覆盖的小规模路径可行，不保证无Bug或正式规模稳定。OPRO正式多轮带来更长历史、更多调用、更多候选及运行时间；扩大后新失败需按实际原始证据归因。只有实现缺陷才修改C侧代码并回归；外部计量缺失/用户取消导致的独立重跑保留原因，不伪称代码已修复；分数低、已完整计量的模型答题/工具参数错误不作为反复重跑理由。根README/.env及A/B内核未改，无提交推送。

### 2026-11-24 已完成正式结果的只读汇总入口

用户询问已结束实验总结位置。新增 local_runs/20261123-jiuwen-remaining-smoke-first/summarize_completed.py，读取已有验收JSON和来源解析结果，校验Test32及证据SHA，生成COMPLETED_RESULTS.md/json；不调用模型或改写运行。当前13条记录为5项基线、7项通过的正式来源和1项含模型工具参数错误的完成来源；OPRO中途分数不作为结果列入，HotpotQA AHE的2题错误与零分、严格未通过单独标注。汇总还提供实时状态、smoke历史和MiniAgent历史入口。脚本实际运行成功，模型调用0；无额外测试或静态检查，根README/.env未修改。该表为阶段结果，不代表完整正式及迁移目标已完成。

### 2026-11-24 Jiuwen与MiniAgent历史32题对比

按用户要求新增compare_miniagent.py，读取原始MiniAgent历史report.json而非仅抄历史表，核对当前Jiuwen验收JSON SHA。十项基线/方法的Train32/Gate16/Test32文件逐字节相同（包括全部八项历史方法的Test）；保留历史HotpotQA GEPA/ACE/AHE执行失败和Jiuwen AHE两题工具参数错误。生成MINIAGENT_COMPARISON.md/json，区分绝对分数、是否选中初始资源、相对表内统一基线的描述性变化和原始整次运行Token；不把初始版本GEPA/HotpotQA ACE分差归因于演进，不把Test4 smoke迁移当正式效果，不因低分重跑。当前Jiuwen算法参数与当代Mini模板对齐，不等于与旧表冻结软件/原生交互/资源完全同条件。报告10行、all_split_bytes_equal=true、模型调用0，运行中的两组OPRO未受影响。原汇总生成器改为动态统计验收数量并链接比较页，避免后续更新仍使用静态已完成数。无格式化、静态检查、提交或推送，根README/.env未修改。

### 2026-11-24 提前启动已就绪正式迁移，占用空闲第三名额

用户明确要求先启动能跑的迁移。只读核对后选定SearchQA component正式选中版本afb39009…对应NQ和TriviaQA：既有transfer-smoke-path-r3在同一个正式源快照上已Test4验收、恢复新增调用0，并经过独立资源字节/实际根快照审计。复用这些证据，不重复smoke、不把其他来源的小样本资源冒充正式版本。

停止的只有已核实仍在8/10来源等待循环中的旧迁移等待器（PID25932/20020），没有取消两组OPRO或Task。新增start_ready_transfers.py，调用原CLI prepare/evaluate、原preflight/verify、原Broker审计与resume函数，生成early-transfer-plan.json。两条新身份为jiuwenswarm-searchqa-component-to-{nq,triviaqa}-transfer-formal-early-r5，分别Test32、零Worker，来源、Target镜像及数据与配对基线保持冻结身份；仍使用当前corsi-jiuwen-cache-r5-20261124项目/Broker和原runs卷。每次准备或执行前核对该项目活跃CLI数小于3，迁移顺序执行，保留OPRO的两个名额。

NQ已实际启动并出现最终评测2/32，容器…jiuwen-run-85b493deae75；TriviaQA在NQ完整验收及恢复检查后自动启动。真实并发为两组OPRO加一组迁移，没有恢复旧批次或放宽预算/权限。继续迁移等待器更新为在最终30条条件矩阵中复用这两条已完成formal和对应既有smoke，带入已记账ledger避免丢账或再次执行；新等待器PID31436，日志frozen-transfer-after-early-r5.out/.err。实际执行仍由现有框架完成，没有新执行或演进内核。

同一交接代码块的3项离线行为检查通过：复用两条正式身份及精确smoke名字、不接纳未完成early批次、不接纳resume新增调用非0。使用本地合成完成状态测试，不改写实际运行状态，模型调用0。命令：CO-RSI/v1_mvp/.venv/Scripts/python.exe local_runs/20261123-jiuwen-remaining-smoke-r2/test_early_transfer_handoff.py。

实时观察器已按既有方式重启，读取early计划并同步运行副本；原OPRO继续，SUPERVISION列出三项实际运行。仍待NQ/TriviaQA完整评分、计量、清理、恢复0调用和独立冻结资源审计，未提前标记完成。无提交推送，根README/.env不修改。

正式迁移收尾补充：从已通过的独立smoke资源审计提取audit_completed_transfer.py，用于单个已验收Test32迁移，检查来源选中版本、迁移组成部分字节及可执行位、实际归档根快照、三份数据与配对基线字节一致、零Worker/零候选、32题完整终态、Broker前后清理审计和恢复新增调用0。只读执行、禁止网络；仅在job状态accepted且框架恢复检查完成后调用。截至NQ27/32时仅完成审计工具准备，尚未将未结束运行标记通过；后续实际审计结果另记。

### 2026-11-24 17:40 首项正式冻结迁移完成及独立资源核验

SearchQA component → NQ（formal-early-r5）已框架验收、恢复新增调用0：Test32，EM56.25%、F1 83.769536%，已知119408 Token/62次HTTP调用，用量未知0，Worker0。独立audit_completed_transfer.py以只读卷、network none、无socket/无.env执行通过：源选中afb39009…，迁移资源内容和可执行位、固定文件、实际根快照全部一致；Train/Val/Test与配对NQ基线逐字节一致，32范围已清理，恢复前后Broker审计一致。证据：r2/evidence/jiuwenswarm-searchqa-component-to-nq-transfer-formal-early-r5-independent-resource-audit.json。首次人工命令遗漏镜像入口覆盖，ELF被当作脚本，退出1且无模型调用；显式--entrypoint后通过，无实验重跑。

TriviaQA正式Test32已自动开始，两组OPRO继续。summarize_completed.py增加已验收正式迁移及配对基线、Token和独立审计链接，未完成项不纳入。实际执行成功，COMPLETED_RESULTS.md/json已包含NQ正式迁移，不代表整批完成。初次文档追加因PowerShell管道编码损坏，现以UTF-8脚本纠正；不修改公共内核、实验配置、根README或.env，无格式化/静态检查、提交或推送。


### 2026-11-24 17:51 六条就绪来源迁移接续与首项历史迁移比较

继续用户“先开启能跑的迁移”授权，核对来源解析和旧smoke独立审计后，除已跑SearchQA component两条外，尚有六条非初始正式源可提前迁移：HotpotQA component→MuSiQue；SearchQA ACE/AHE→NQ/TriviaQA；HotpotQA AHE→MuSiQue。六条旧smoke与本次正式源选中版本均不相同，不能冒称已验证新版本。continue_ready_transfers.py复用既有run.py CLI调用、预检、评分、审计和恢复函数，不新增执行内核；每条先当前正式冻结源Test4，再Test32，零Worker，每次准备/执行核对当前项目活跃CLI<3。队列等待前两条early迁移完成，保留两个OPRO名额。HotpotQA AHE源的qualified/strict=false保留，不改写成全绿。

新增ready-transfer-continuation-plan.json的12项（6 smoke+6 formal）及原配方只修改name/transfer_from；六条正式迁移Target配置逐项与各自实际源resolved-experiment完全相等（ACE保留e89，其余77d），没有为了加速换冻结Task镜像。5项实际选择/交接行为单测通过，旧early交接3项通过，0模型调用。最终全矩阵等待器复用ready队列原身份与usage ledger，并要求该队列完成后再执行剩余项，拒绝重复账目、缺失恢复核验或未结束状态。

仅停止已确认仍8/10来源等待循环的旧等待器PID31436/12704；未停付费运行。新ready排队进程PID15444、最终等待器PID29524，日志ready-transfers.out/.err与frozen-transfer-after-ready-r5.out/.err。只读限速观察器重启后纳入新计划，实时汇总增加该队列；已完成结果表也支持读取新队列正式结果。当前队列状态waiting_early_transfers，不提前声称后续6条已执行或通过。

比较脚本纳入首条已验收SearchQA component→NQ正式Test32，与历史MiniAgent组件迁移的目标Test文件逐字节一致：MiniAgent基线56.25→迁移53.125%，Jiuwen56.25→56.25%；迁移F1分别79.39%和83.77%。所有分母32，历史/部署/资源差异仍保留，不因分数重跑。报告MINIAGENT_COMPARISON.md/json生成成功。模型调用0，整批尚未完成。根README/.env不修改，不格式化/静态检查，不提交推送。


### 2026-11-24 18:06 TriviaQA正式迁移模型错误分类、保留零分及接续

SearchQA component→TriviaQA formal-early-r5完成32题，其中有效答复31题，1题执行错误，原严格verify拒绝，保留原失败收据。排查明确不是计量故障：usage_context中incomplete_usage/unknown_call_counts均0，Broker32范围61次HTTP均无错误、未知0；原usage中的31个unmetered为确定性评分记录，不能误说31次HTTP未知。

失败调用evaluations/0cff55c5157a686fe378f1adc25f1206255928ae363ec95426ca3f3e4ed18f46/157.json，SHA256 df425003644e907e1dcb5cf22866e36c7fd6fe18cabea3611aca22f504b07953：模型先读正确skills/strict_output/SKILL.md，再误将/task/jw_5b273fda/d/agent/workspace（目录，无尾斜杠）交给read_file；PromptAudit在权限应用前拒绝，已验证profile应用与Skill SHA，无sandbox违规，两次HTTP200且用量完整。不修改运行权限、评分或错误，不为消除失败题付费重跑。

复用既有精确调用哈希审查方案，reviewed_tool_failure_evidence.py只加入这一已核实哈希及目录。根目录来源比较容许该精确已审查路径无尾斜杠，但第二次工具路径仍要求与指定值逐字一致；未知调用、其他目录、篡改输出或用量缺失继续拒绝。22项离线错误证据测试通过（实际pytest入口、network none、无.env/socket），含未审查/错误路径/无尾斜杠/哈希与artifact篡改，模型调用0。

recover_transfer_reviewed.py按原运行做完整profile/评分/Worker隔离/模型/32范围核验、原CLI evaluate --resume和Broker前后审计：通过，新增调用0，168823 Token/61次HTTP，原分数和错误未变。job状态为completed_with_tool_argument_error、functional_complete=true、strict_passed=false；early队列完成但不标成严格全绿。独立audit_completed_transfer.py核对三项资源、固定文件、实际根快照、三份配对数据及恢复/清理通过，仍输出strict_passed=false；证据分别为*-reviewed-recovery-acceptance.json与*-independent-resource-audit.json。

最终迁移交接增加带错误完成的显式分支：必须有完整收尾、strict=false、resume0及精确恢复收据哈希才能复用，保留原错误状态而非重新运行。5项early交接及5项ready交接测试通过（含恢复收据篡改拒绝）。重启的仅已确认等待中的最终调度器PID29524/29412，新PID28336；两组OPRO和迁移Task未中断。ready队列自动启动HotpotQA component→MuSiQue Test4，实际控制器…3a22ad7eeaee，之后按通过情况接Test32。

已完成汇总与MiniAgent比较纳入TriviaQA，明确1题模型错误：Jiuwen Test32 EM78.125%、F1 86.458333%；目标Test文件与历史MiniAgent逐字节相同。源和迁移自身的strict状态分别保留，来源qualified不能被迁移通过洗成全绿。当前仅两条正式迁移收尾，其余队列及两组OPRO尚未完成。根README/.env和A/B内核未修改，无格式化、静态检查、提交或推送。


### 2026-11-24 18:15 两条正式迁移独立评分重算

新增只读audit_transfer_scores.py，使用冻结recipe声明的独立Benchmark评分器（metering=none），读取实际Agent answer及input/dataset/test.jsonl私有expected，仅内存比较、不打印题目/答案/逐题反馈。逐项核对task/content/repetition、执行及grade各一次、重试0、完整Token、Benchmark重新算分与已存grade/item分数一致，失败题为Benchmark原failure_scores；32题分母聚合与报告一致。含错误的运行还须精确reviewed收据哈希且确认原错误与零分未变。只运行在network none、只读输入卷、tmpfs、无.env/socket容器，不改运行、不调用模型。

NQ实际32题全部重算通过，EM56.25%、F1 83.769536%；TriviaQA 31题评分及1题错误零分重算通过，EM78.125%、F1 86.458333%。实际保存两份*-independent-score-audit.json，grader_id分别nq/triviaqa:mrqa-flashrsi-text-em-f1:v1，数据SHA与既有资源审计的配对Test一致。首项NQ实际试跑通过后才保存证据，未触发任何新模型请求。

已完成结果生成器新增评分重算链接、校验32题及数据SHA；支持early/ready/最终矩阵按真实运行名字去重。对于旧SearchQA ACE来源strict字段缺失，报告明确显示旧收据字段缺失，不误标为含模型错误。实际更新汇总和比较成功，仍仅两条正式迁移收尾；MuSiQue正式运行继续，约6/32时未见新错误，两组OPRO在第二轮。无公共评分逻辑或运行镜像修改，不静态检查、格式化、提交推送，不修改根README/.env。

### 2026-11-24 正式迁移历史对比准备：八条Test32数据已核对

compare_miniagent.py扩展为组件三条、ACE两条、AHE三条的历史原始报告映射，使用各方法历史实际配对目标基线；不把统一历史参照行当作每次原始配对基线。validate_historical_transfer_pairs.py执行真实映射入口，八条旧迁移及配对基线报告均完整、Test32；历史迁移/各自配对基线/当前Jiuwen目标基线的Test文件SHA逐项相同，证据historical-transfer-pairing.json，模型调用0。这个验证只证明参考数据可比，不代表八条Jiuwen已完成；比较表仍仅纳入已有完整收尾证据的两条，失败零分与来源差异保留。当前MuSiQue正式迁移运行中，两组OPRO未完成。未改运行配置、公共内核、根README或.env，无格式化、静态检查或提交推送。

### 2026-11-24 18:33 MuSiQue组件正式迁移完成并接续ACE

jiuwenswarm-hotpotqa-component-to-musique-transfer-formal-ready-r5已严格验收：Test32/valid32，EM71.875%、F1 78.90625%，272427 Token，恢复新增调用0。原CLI evaluate返回0，实际用时1428.031秒；verify返回0/53.984秒，resume返回0/10.594秒。独立资源审计检查选中冻结版本、三类资源与固定文件/实际归档根快照、配对数据及32范围前后清理通过；独立评分审计从32份实际Agent答案与冻结expected重算逐题和聚合值通过，没有错误题。两份证据为该运行名的*-independent-resource-audit.json和*-independent-score-audit.json。

当前MuSiQue基线EM65.625%，组件迁移多答对2题；历史MiniAgent组件MuSiQue基线62.5%→68.75%，也是多2题。已比较数据字节，仍为单次32题描述性差异，不给Harness排名。COMPLETED_RESULTS及MINIAGENT_COMPARISON已刷新，当前三条组件正式迁移均收尾，其中TriviaQA保留1题模型工具错误、strict=false，不改写为全绿。

ready队列已实际启动SearchQA ACE→NQ的精确正式源Test4，控制器…ef9f06b4511f；通过完整验收后再接Test32。两组OPRO持续运行，当前各4个候选终态，HotpotQA其中1个晋升，尚非全部16个候选完成。三项实际并行，无新增阶段/任务错误，不重跑已完成来源或迁移。根README/.env及A/B内核未修改，无格式化、静态检查、提交推送；整批目标仍进行中。

### 2026-11-24 19:00 ACE→NQ正式迁移验收与端到端耗时校正

jiuwenswarm-searchqa-ace-to-nq-transfer-formal-ready-r5已严格验收：Test32/valid32，EM59.375%、F1 86.284808575927%，79266 Token/38次HTTP，恢复新增调用0。原执行返回0/1296.281秒、verify返回0/54.078秒、resume返回0/9.453秒。独立资源审计核对实际源选中资源、快照、配对数据、32范围清理及恢复通过；独立评分审计从32份实际答案重算逐题/汇总通过，无错误零分项。两份证据*-independent-resource-audit.json、*-independent-score-audit.json已保存，汇总和MiniAgent比较更新成功。

NQ当前Jiuwen基线56.25%，ACE迁移多答对1题；历史MiniAgent ACE配对56.25%→56.25%。数据字节已核对，仍是单次32题描述性比较。旧ACE源收据缺少单独strict字段，未把缺失误作模型错误或伪补旧字段；本次迁移自身严格通过。当前四条正式迁移收尾，TriviaQA组件那条仍保留模型错误标记。

队列已实际启动SearchQA ACE→TriviaQA新冻结源Test4（…5d229c336227），之后按验收情况接正式Test32；两组OPRO继续。19:01只读检查：两控制器实际StartedAt均2026-11-24T07:37:42Z，分别完成405/404个Task范围，端到端平均30.13/30.20秒每Task，而范围内mean约25.30/25.29秒。按完整正常路径1200执行估算还6.65/6.68小时（UTC+8次日01:40/01:42附近），未来无变化候选或过滤可减少实际工作量。此前按单Task生命周期估时偏乐观，改用实际控制器吞吐率，不把范围内耗时当完整运行耗时；最终时间受后续调用影响，迁移另计。HTTP错误/未知均0，未因此改参数、暂停或重跑。

所有独立审计模型调用0，原始付费结果不改写。根README/.env与A/B内核未修改，无格式化、静态检查、提交或推送。整批目标仍未完成。

### 2026-11-24 19:35 ACE→TriviaQA保留模型错误，修复本地队列恢复

ACE→TriviaQA formal-ready-r5评分32题完成，valid31，EM81.25%、F1 88.75%，111796 Token/38次HTTP。独立inspect定位同一TriviaQA题 dc09f265…：先读合法Skill，再read_file('/task')，被guard拒绝；profile已应用、Skill读取校验通过，无sandbox违规，HTTP用量完整。失败调用SHA 0019949b1ed392490d7a3e256c65c77fcb5385a7bb67303f19e81cacb6a42563。公共题目输入不包含/task、read_file或workspace；未向日志/Worker导出题目答案。该题在组件迁移也误用过工具，两次执行身份与调用SHA不同，不是复用旧失败或重新采样。

原verify已正确分类completed_with_tool_argument_error、strict=false并完成全套模型/隔离核对、32范围清理及原CLI恢复新增0；execute/verify/resume均返回0（1337.750/55.438/9.656秒）。本地continue_ready_transfers.py却只接受accepted两种终态，随后assert停队列；这是C侧本地调度终态/恢复缺口，不是评分或计量故障。修复不改框架执行、权限或失败分数。

新增completion_verified：正常终态需resume0；带工具错误完成必须人工确认后的functional_complete、strict=false、零新增恢复、原分数错误保留、精确恢复收据SHA与Token/HTTP计数一致。新增--resume只沿用原12项冻结配置/模型/镜像/usage ledger，拒绝修改配置、正在运行或未审查终态及已经创建execute收据的待执行项；跳过已确认完成项，保留原状态及dispatcher_errors历史。独占lease防止双调度器重复付费；固定就绪子集显式排除OPRO，后者仍交给最终矩阵。未审查的新工具错误仍会停下待诊断，不自动洗成通过。

实际17项离线行为检查通过：12项ready选择/恢复/篡改/重复执行/lease/固定范围，5项early交接。测试使用临时数据不改真实状态，模型调用0，不运行静态检查。恢复辅助confirm_completed_transfer.py核对精确失败调用、原verify/proof、原resume用量等同、Broker前后32范围和Docker无残留后写reviewed收据，不再调用评测。独立资源与32题评分重算通过，31题有效答复加1题错误零分均与报告一致；strict仍false。已保存该运行*-reviewed-recovery-acceptance.json、*-independent-resource-audit.json、*-independent-score-audit.json并刷新两张汇总。

旧ready进程已实际终止、无lease；隐藏启动原脚本--resume，PID27580，日志ready-transfers-resume-r2.out/.err。日志确认复用已完成六项（3 smoke+3 formal），保留ACE→TriviaQA错误终态，未重复付费。SearchQA AHE→NQ的新源Test4已实际启动（…ff23c4383e74），两组OPRO继续，保持最多3实验。当前五条正式迁移收尾（3严格通过、2保留模型工具错误），AHE三条及OPRO仍未完成。根README/.env及A/B内核不改，无格式化、提交或推送。


### 2026-11-24 19:49 已完成来源的操作输入引用补充审计

补查目的为Worker只接收Train题目/逐题证据，不把旧字符串检查单独当作全部隔离证明。检查实际wire $map/$tuple操作输入、核对每份artifact SHA及来源验收proof SHA，对非空task_id/task_ids与真实Train成员逐项比较，检查显式split均Train。首次粗计数把原生usage_metadata.task_id空字符串当成未知题号；追踪字段路径确认其是内部空计量字段，修正分类后没有真实未知/heldout题号，不修改任何实验输入或结果。

audit_completed_worker_inputs.py实际读取8个已完成来源、93份诊断/优化输入，1187个非空题目引用全部Train，50处划分标记全部Train，输入数量与原验收worker_inputs_checked一致。证据closed-worker-input-reference-audit-20261124-r1.json保存全部输入SHA及来源proof SHA，模型调用0，不输出题目、答案或逐题反馈。两组仍在运行的OPRO不计入本次结论，结束后另验。

4项离线行为测试通过：正常wire解码/Train引用、内部空计量标识、heldout/未知引用与split拒绝、重复map字段拒绝。此审计限定为操作输入引用与完整性，补充已有heldout提示词检查及访问权限负向测试；不以答案常见词的字面匹配充当答案来源证明。实际调用链ComponentDiagnose拒绝非Train/非选中父版本，_train仅投影Train输出、得分与有界trace，不向模型传入完整conditions/私有评分路径。原生方法仍按各自契约验证，不由该引用检查单独宣称全部能力隔离完成。

所有动作只读或写本地审计/记录，不触发模型调用；AHE→NQ和两组OPRO继续原身份运行。根README/.env、A/B内核和冻结镜像不改，无格式化、静态检查、提交或推送。整批仍未完成。

### 2026-11-24 20:04 AHE→NQ正式迁移验收并接续TriviaQA

jiuwenswarm-searchqa-ahe-to-nq-transfer-formal-ready-r5已严格验收：Test32/valid32，EM56.25%、F1 84.824730824731%，82145 Token/33次HTTP，恢复新增调用0。原执行返回0/1306.625秒，verify返回0/52.953秒，resume返回0/9.422秒。独立资源审计核对源选中快照、实际输入文件/可执行位/归档根快照、配对数据及32范围清理通过；独立评分审计从32份实际输出重算逐题与聚合值通过，无错误题。两份*-independent-resource-audit.json和*-independent-score-audit.json已保存，汇总及MiniAgent比较刷新。

当前NQ基线EM56.25%，本次EM不变；F1由81.65%到84.82%。历史MiniAgent AHE→NQ EM65.625%、F1 87.07%，仍按32题小样本与各自实际资源/部署条件解释，不为效果差异重跑。

队列已实际启动SearchQA AHE→TriviaQA精确正式源Test4，控制器…060001bd557c；通过后自动接Test32。两组OPRO继续，当前各5/16个候选终态，没有新增任务/阶段错误。当前六条正式迁移收尾（4严格通过、2保留模型工具错误），剩余AHE两条与适用OPRO迁移尚未完成。所有独立审计模型调用0，根README/.env及A/B内核不改，不格式化/静态检查/提交推送。

### 2026-11-24 20:37 AHE→TriviaQA输出上限保留零分，接续MuSiQue

AHE→TriviaQA formal-ready-r5完成Test32/valid31，EM75%、F1 85.833333%，135501 Token/35次HTTP，accepted_with_output_limit、strict=false、output_limit_count=1、tool_argument_count=0，恢复新增调用0。原execute返回0/1447.969秒，verify返回0/55.719秒；框架已正确继续队列，无实验重跑或运行权限修改。

最后同一题dc09f265…先合法读Skill，profile校验通过、无权限违规，随后模型输出触顶。失败调用SHA d3149e07ba80803670ba9e57166234483dc164ae5206dbb4b8fca30999249712：request_max_tokens=16384，末次HTTP200、completion_tokens=reasoning_tokens=16384，网关错误精确为Model generation did not complete: length。两次HTTP完整用量3665+21239=24904 Token，全部计入整次135501；该题零分及计分tokens=0不表示未消费。没有未知用量、网络传输丢账或未应用profile。累计预算无上限与每调用输出上限16384是两回事；本轮继续保持MiniAgent对齐的每调用设置，不提高上限洗分。

独立评分审计此前只为已审查工具错误的零分设了分支，新增transfer_failure_audit.py核验明确output_limit类型、HTTP200、无权限违规、完整非负Token与总和、唯一length记录、completion等于请求上限及汇总用量一致。未知计量/传输错误等不放宽。2项离线测试含7个负向子场景通过，原调用不变；当前AHE→TriviaQA实际31答复+1输出上限零分的逐题与聚合重算通过，资源/实际根快照/配对数据/32范围清理审计通过。又对既有NQ全绿和TriviaQA工具错误各Test32做零模型调用回归，通过并另存score-audit-output-limit-regression收据，不覆盖旧证据。

汇总及MiniAgent比较增加output_limit_count，明确1题输出上限，而非误写0题工具错误；来源strict=false统一标为来源非严格全绿，不臆测错误种类。当前七条正式迁移收尾：4严格通过、2保留工具错误、1保留输出上限。所有失败仍在32题分母内，没有为低分或模型失败重跑。

HotpotQA AHE→MuSiQue的正式选中源Test4已严格验收，队列自动准备正式Test32，两组OPRO继续运行。源HotpotQA AHE自身的2题工具错误及strict=false仍保留，迁移成功也不能把来源改成全绿。整批尚未完成；根README/.env与A/B内核不修改，无格式化、静态检查、提交或推送。


### 2026-11-24 20:55 本地批次README导航更新

监督目录README原先只有初始smoke→formal规划，未说明恢复后的状态入口，容易把旧PROGRESS停止状态误当当前正式实验。保留README.initial-plan-20261123.md历史文本，将本地批次README改为固定导航：实时SUPERVISION、完成结果、MiniAgent对比、历史smoke、执行/证据目录和开发记录。列出实际批次范围、初始来源不重复测量、三类完成状态的零分与strict语义、累计预算与每次输出上限的区别，以及计划阶段ledger=0不代表无真实消费。没有复制会很快过期的实时计数，查询与刷新仍复用现有只读脚本。

实际核对9个本地相对链接均存在，模型调用0。研究配置链接指向现有experiments两个README；运行命令/配置/镜像身份仍以各计划JSON、configs和evidence为准。只更新local_runs/20261123-jiuwen-remaining-smoke-first内的README，仓库根README/.env未读取或修改；原始运行、失败、取消和计量证据不改，无提交推送。MuSiQue正式迁移及两组OPRO保持原身份运行，整批尚未完成。


### 2026-11-24 21:10 HotpotQA AHE→MuSiQue完成，就绪迁移交接审计通过

jiuwenswarm-hotpotqa-ahe-to-musique-transfer-formal-ready-r5严格验收：Test32/valid32，EM68.75%、F1 76.847718253968%，360716 Token/57次HTTP，恢复新增调用0。原execute返回0/1443.860秒，verify返回0/52.766秒，resume返回0/10.406秒。独立资源审计核对来源选中快照、实际迁移文件/可执行位/根快照、配对数据、零Worker与32范围清理通过；独立评分重算32题全部一致，无错误题，收据*-independent-resource-audit.json和*-independent-score-audit.json已保存。来源HotpotQA AHE自身2题工具错误与strict=false保留，不因迁移通过改成全绿。

当前八条非初始来源正式迁移全部收尾（5严格通过、2保留工具错误、1保留输出上限），各Test32、共256题；对应当前正式源smoke和恢复证据均保存。COMPLETED_RESULTS及MINIAGENT_COMPARISON刷新，八条目标Test数据与各自历史MiniAgent配对数据字节一致。当前MuSiQue初始基线65.625%，AHE迁移多答对1题；不因小样本或低于历史分数重跑。

为避免OPRO结束后重复付费，audit_transfer_handoff.py实际执行continue_frozen_transfers.py的结果接收及ledger合并代码块，使用真实已完成early和ready计划而非伪造完成状态。16项原身份复用（8 smoke+8 formal），每条来源proof SHA、零Worker/零新增恢复、正式资源及评分审计收据均核对。14项本阶段账目合计1458209 Token，唯一合并；旧两条smoke的36305 Token实际查原smoke-only-plan账本保留，未再次计入新账。r1交接通过后，r2补强为逐项验证旧账本，分别保留resolved-transfer-handoff-audit-r1/r2.json，模型调用0。

完整30项条件矩阵还剩14项：8项为四条已知初始来源路线的smoke/formal不重复测量，6项等待两组OPRO最终来源（3路线×2阶段）再决定是否运行。最终等待器日志已确认来源8/10就绪，仅两组OPRO控制器仍活跃；就绪迁移计划completed_ready_transfers。第三名额空闲是等待最终冻结版本的依赖，不额外重跑已完成迁移或提前使用中途候选。全批仍未结束，后续须完成OPRO16候选、最终Test32、必要迁移及整批独立审计。

日常入口为本地批次README，原历史状态/计量保留；根README/.env和A/B内核未改，无格式化、静态检查、提交推送。


### 2026-11-25 02:32 整批正式实验与冻结迁移收尾完成

三条OPRO正式迁移全部完成，零Worker、恢复新增调用0：NQ Test32/valid32，EM56.25%、F1 81.52978939973425%，119703 Token/63次HTTP；TriviaQA Test32/valid31，EM75%、F1 84.95535714285715%，192067 Token/64次HTTP，1题16384输出上限保留零分与完整用量；MuSiQue Test32/valid32，EM71.875%、F1 79.59821428571429%，288323 Token/57次HTTP。三条独立评分重算及冻结资源/实际根快照/配对数据/32范围清理审计通过。首次只读资源审计32MiB临时目录不足；SearchQA增至512MiB通过，HotpotQA完整来源超过512MiB，增至2GiB通过。只重跑零模型调用审计，未重跑实验、未改评分和输出上限。

整批验收脚本 audit_final_batch.py 读取现有来源解析、冻结计划、真实验收收据及资源/评分独立证据，固定证据SHA：5当前基线、10演进来源、完整30项条件迁移矩阵；22项实际测量（11 smoke+11 formal），8项初始来源smoke/formal不重复测量。11正式迁移中7严格通过、2保留工具参数错误、2保留输出上限，不能写成全绿。133份Worker输入引用审计全部为Train，来源实际模型核验、恢复零新增、全部测量run_id对应Docker容器/网络残留检查通过。来源与5基线的已知Token小计25326247；本阶段迁移ledger20项2129994 Token（含本阶段smoke，旧两条smoke36305 Token仍在原账本，不重复计入）。这些小计均不包括历史失败、用户取消、重跑和其他批次，金额未知，不作为全项目累计费用。

证据：evidence/final-batch-closure-audit-20261125-r1.json 与 final-auxiliary-cleanup-20261125.json。已停止并删除本批具名实时同步器，compose down不带-v清理cache-r5 Broker和网络；实际核对当前项目及observer无残留，旧runs/prior/state卷保留，未触及其他项目容器和旧项目证据。最终报告生成以整批收据、全部证据SHA和清理收据为门槛，将COMPLETED_RESULTS.full_batch_complete从固定false改为验证后true；本地README及MiniAgent对照同步结束状态。MiniAgent缺少对应OPRO历史正式结果，不伪造OPRO配对；其余历史10项方法基线/演进和8条迁移数据一致性证据保留。

全部变更仅本地，根README/.env未修改，无格式化或静态检查，无提交推送。上述范围结束是本批适配与完整性验收，不构成演进稳定提升或无缺陷保证。

