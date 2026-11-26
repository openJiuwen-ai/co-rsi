---
id: D-20261109-1449-corsi-evaluation-recovery
title: CO-RSI 单题恢复与独立基准评测
type: D
slug: corsi-evaluation-recovery
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-09'
updated: '2026-11-23'
approved-date: '2026-11-09'
domain: core
modules:
- src/corsi/kernel/evaluation
- src/corsi/substrate/evaluation
- src/corsi/run
related:
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1053-corsi-readable-experiments
- D-20261105-1420-evaluation-engine
scope: 有限恢复、失败计分、完整性与独立冻结评测；复用公共执行设施
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-evaluation-engine
---

# CO-RSI 单题恢复与独立基准评测

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 按题分阶段恢复与独立 evaluate。[一道题从执行到分数](../../proposals/D-20261105-1420-evaluation-engine/design.md#一道题从执行到分数)

## 确认和事实依据

用户明确确认“同意，按此范围设计并实现”：独立 benchmark YAML/评测，暂时性错误有限重试，输出耗尽按 YAML 上限扩展预算，耗尽或过滤后记录并继续，最终报告全题集成绩、覆盖率、失败数及用量，Gate 不因跳过虚增收益。该确认授权本简要方案及实施；没有独立评审结论。实际实施和验证续写 C 记录，不回填本设计。

本地 FlashRSI 4c7f632 按 benchmarks/<name> 组织；core Agent.rollout 逐题返回轨迹，_qa.grade 将失败轨迹零分后聚合；runner._evaluate 为冻结快照运行目标 benchmark test，不构造 Worker/算法。其 miniagent 不自动扩输出预算。CO-RSI 当前 Target 把任何失败及未知用量标 fatal；Evaluator 已有恢复、逐题失败分、全题集分母及执行持久化，但 native require_all_graded 强制全成功；新阅读层还把覆盖不足的最终结果隐藏。本方案局部替代这些 fail-closed 展示/单题分类，不改变权限、源数据或独立评分。

## 方案

1. miniagent Target 新增显式 failure_policy=stop|score（默认 stop，保持旧 Recipe 行为）和可选 max_retry_tokens。新 benchmark YAML 显式 score；evaluation.recovery 控制总重试次数/退避。只有输出耗尽扩展到上一请求的两倍，至冻结上限；暂时性 429/5xx/连接错误有限重试；content_filter 不重试，保留失败继续；认证/配置、损坏资源、失去进程所有权仍停止。
2. 复用 Evaluator 的每次执行 ID、call/recovery 事实、Meter 和监督进程。可选 Target execute_with_recovery 接受此前执行失败事实；ManagedEvaluation 仅转发给实现该能力的 Target。恢复重放原调用和预算，不对已完成调用再次请求；每次失败请求都计量。执行成功和计量完整性分别判断，不把所有非成功终态自动当成计量缺失。
3. score 模式冻结 require_all_attempted 条件：每题 graded 或 error 后可得到最终全题集分数，失败按 benchmark 原有 failure_scores 计零；取消、预算截止、未开始仍不称完整处理。覆盖率始终是成功评分/计划数；输出 errors/failure_scored/denominator，保留未知用量。结果视图明确“含失败计分”，不宣称全成功。Gate 若任一题失败或任一实际请求用量不完整则拒绝晋升；配置、权限及持久化故障继续硬失败。
4. benchmark 按独立模块/注册和 YAML 组织，共享加载校验、指标辅助和公共 Runner；不拆出第二执行内核。增加 experiment evaluate 薄入口：只评准备好的冻结根 Prompt 的 Sealed，复用公共 RunSession 和 Evaluator，不跑 Train/Gate 或 Worker；每个目标独立输出。源 Prompt 可通过现有 transfer_from 固定复制和追溯。评测模式固定且不能恢复为演进，Sealed 结果不进入优化历史。

## 取舍与兼容

不在 native HTTP 中无限重试或静默增预算，避免丢失计量和恢复身份；不缩分母或只报成功子集，避免幸存者偏差。新策略显式选择且冻结；旧目录使用原固定实现/镜像按旧策略恢复，不允许新实现接管旧身份，配置变动使用新目录。不回写历史失败，不修改根凭据、受保护设计或 figures，不提交/推送。缺价格仍不能算准确费用，未知账单不得冒称完整；外部请求中断仍保留不确定性。

## 验收

离线 HTTP 服务验证 length→增预算→成功、429→重试、filter→跳过→后续题继续、预算/取消停止、认证硬失败；所有请求计量，恢复不重复调用。验证失败题固定分母、最终覆盖/失败清晰，Gate 拒绝失败或未知计量、完整正常 Gate 不回归。独立 evaluate 仅 Sealed、零 Worker/Gate，固定源 Prompt 可追溯，各 benchmark 评分及旧入口回归。正式 Linux/Docker + uv 锁定环境先离线验证，再做有上限的小规模真实冒烟；README 维护用法，C 记录实际范围与限制。
