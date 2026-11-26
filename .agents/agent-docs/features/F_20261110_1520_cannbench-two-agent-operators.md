---
id: F_20261110_1520_cannbench-two-agent-operators
title: 基于 Agentic 模板拆分 CANNBench 方案诊断与实现算子
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- library/operators
- src/corsi/adapters/benchmarks/cannbench
- src/corsi/kernel
- containers/cannbench
files:
- library/operators/diagnose/agentic_diagnoser.py
- library/operators/optimize/cannbench_plan.py
- examples/cannbench_operator/cannbench_product.py
- src/corsi/kernel/execution/worker_model.py
- containers/cannbench/compose.yaml
designs: []
design_note: 延续用户此前按明确需求直接开发的选择；本轮明确要求复用平台阶段并通过继承 agentic 模板实现方案诊断与落地，不创建独立 D。
---

# 两阶段方案与实现

## 决策关系

承接 F_20261110_1500_cannbench-950dt-knowledge，替代其中由同一编码 Agent 选方向和实现的默认分工。950DT/Ascend C、资源包、公开反馈、允许完整重构和平台独占验证的规则继续有效；当时依据为 S_17 和 S_19；现行策略见 [S_17](../specs/corsi/S_17_cannbench-product-tuning.md)，通用模板见 [S_08 §3.11](../specs/corsi/S_08_basic-operators.md#311-报告式-diagnose-与-agentic-optimize)。

## 实施与取舍

现有平台只有 AgenticMutator，没有对应的 AgenticDiagnoser。本次新增报告式诊断模板，继承复用原模板的 CLI、ProcessExecutor、日志、未知用量、退出扫描与权限校验，不复制第二套会话执行循环。临时适配工作区只开放 `.diagnosis/REPORT.md`；原可见文件不可编辑，报告只在内存交付面接收，不进入真实候选。模板提供 platform_instructions/prepare_session 扩展点，旧 Mutator 默认规则及原有扩展点保持有效。

CANNBenchDiagnoser 继承 AgenticDiagnoser，只读分析父本/逐例反馈/经验与知识，必读性能优化 skill，选择预期全量综合分收益空间最大的可交付方向。交付绑定父本和算子的结构化方案，涵盖备选、选择依据、完整数据流、步骤、预算、覆盖、不变量、风险、已读资料和缺口。

CANNBenchMutator 继承 AgenticMutator，派发前校验方案，独立会话只负责按方案落地和必要实施细节。缺失、过期或不完整方案不会启动实现；诊断改源码会被拒绝；实现不能改非 project 路径或交付构建产物。只改 DELIVERY.md 时保留父本并记录无源码变更。平台判断验证与接纳，方案不可行时由后续诊断重新选择，不在实现阶段另选方向。

默认 recipe 的 Diagnose/Mutate 分别选择新子类，专用 catalog 增加 cannbench_plan/cannbench_implement；旧 Node 专用路径保留显式兼容。新流程使用现有 POSIX agentic runtime 与统一镜像 UID wrapper，不再依赖 RSIagent TS 挂载或内部 Docker；旧运行不能直接转换成双 Agent。可分别设置诊断/实现模型与时限，诊断模型默认继承实现模型但会话独立。已有资源包内容未改写，不需重新下载或生成知识资源。

两个阶段的外部用量分别按实际执行方法归入 diagnose/mutate，旧缺少 method 的记录继续按 mutate 兼容。阶段身份、会话日志、方案及消费凭据均由平台归档；两阶段 retry_safe=false，已持久化阶段恢复时复用结果。

## 必要验证

在已有 Linux 镜像 corsi-cannbench-runtime:local 中执行 7 项定向测试，全部通过（87.56 秒）：三个无效方案阻断用例、诊断篡改源码拒绝、完整双 Agent 接受/拒绝/导出/恢复、原 command AgenticMutator 交付兼容、专用注册与旧类导入。完整循环使用可控 CLI/官方报告替身，实际运行四个独立 Workswarm 协议会话，两个轮次均按 diagnose→implement 顺序，session ID 各不相同，均运行在 UID 10001；诊断源码实际不可写，方案被下一会话消费，恢复没有重复派发。

自查发现原用量采集器固定标为 mutate，修正为根据已持久化 request.method 标注，并仅补跑一个针对诊断/实现/旧记录的计量用例，1 passed（1.00 秒）。不重复完整流程测试；该修正只改变计量标签，完整流程证据的机制与配置未改变。

没有运行完整项目测试、格式化、静态检查、真实模型或 NPU 实验，不宣称实际提分。没有提交、推送或启动长时间优化。最终交付范围为本轮双 Agent 算子及其配置/契约；早先知识资源与反馈的实现不重复验证。

## 2026-11-10 上下文收敛

用户确认历史应限制自动注入量，特别是实现 Agent 应专注当前方案。本次在同一分工决策下继续完善上下文投影，保留此前测试的历史事实，不将其当作本次验证结果。

通用模板增加 diagnosis_prompt/history_prompt 扩展点，默认仍保留原完整诊断和历史行为。CANNBench 诊断侧自动历史块默认最多 24000 字符，包含查询指示；优先最近 3 轮，再覆盖较早不同终态及其他摘要。每条只提供摘要、轮次/父子/终态与聚合指标身份，逐例反馈留在详细记录；缩短摘要显式标注，JSON 整体保持可解析，报告总轮数和省略数。这是确定性代表记录选择，不声称进行了语义级机制归并，也不把字符数宣称为精确 token 数。

完整公开经验复制到诊断暂存根的只读 public-history，位于候选源码之外。history_query.py 按轮次查询或按终态列目录，每页内容默认6000字符、最多12000，显式 offset/next_offset 翻页，未知轮次报错。只读副本随会话清理，原平台经验归档完整保留；没有接入完整平台 HistoryQuery RPC，也不开放历史私有日志或任意文件。初始注入预算不约束 Agent 后续所有工具读取总量，按需阅读仍由会话时限约束。

实现侧不再渲染 AttemptSummary、经验历史或完整 DiagnosisReport，而是投影 IMPLEMENTATION PLAN：选定方向、数据流、步骤、资源预算、覆盖、不变量、风险、资料引用与缺口及身份。原始反馈、诊断观测、备选、选择理由都不注入，也不生成历史副本；完整方案与依据继续由平台归档。知识仅按执行需要查阅，交付不再要求历史轮次标识。

CLI/Compose 增加诊断历史字符预算和最近轮数配置。新增历史投影/查询代码纳入资源身份；已有知识包不变。必要测试仅3项，全部通过（86.51秒）：预算/最近轮次/早期不同终态/完整记录分页与未知ID、真实双会话接受/拒绝/恢复中的角色上下文隔离、通用 command 模板兼容。双会话用例启用 facts_only 历史，第二轮诊断实际在 UID10001 下查阅只读 attempt-0；实现最终 prompt 不含历史标记、历史ID、原始诊断观测或备选哨兵，暂存根也不存在历史副本。无真实模型或NPU调用，不扩大测试范围。
