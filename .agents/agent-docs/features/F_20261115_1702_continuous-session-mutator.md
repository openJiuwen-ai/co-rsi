---
id: F_20261115_1702_continuous-session-mutator
title: 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配
type: F
author: yumotu
author_email: 924602224@qq.com
modules:
- src/corsi/adapters/workers/continuous_session
- library/operators/optimize
- library
files:
- library/operators/optimize/continuous_session_mutator.py
- library/recipes/continuous_session.yaml
- src/corsi/adapters/workers/continuous_session/manager.py
- src/corsi/adapters/workers/continuous_session/dispatch.py
- src/corsi/adapters/workers/continuous_session/drivers/base.py
- src/corsi/adapters/workers/continuous_session/drivers/registry.py
- src/corsi/adapters/workers/continuous_session/drivers/jiuwenswarm.py
- tests/adapters/workers/continuous_session/test_continuous_session_manager.py
- tests/adapters/workers/continuous_session/test_continuous_session_driver.py
- tests/library/operators/optimize/test_continuous_session_mutator.py
- tests/adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py
- tests/integration/harness/test_continuous_session_recipe.py
- tests/integration/harness/test_continuous_session_native.py
- tests/fixtures/continuous_session_driver.py
designs: []
design_note: 用户已明确授权迁入既有连续会话算子、仅适配 Jiuwen 并保留通用逻辑；按该范围直接实施，未新建或虚构独立设计审批。
---

# 连续会话 Mutate 迁入与 Jiuwen 原生恢复适配

本次把连续会话生命周期作为独立 Mutate 算子放入 agent_evolving，使用现有扩展点；
当前契约见 [S_15 连续会话](../specs/corsi/S_15_agent-components.md#显式连续会话与-driver)（原 S_19），
配置与启动前提见 [算子说明](../../../library/README.md#显式连续会话-optimize)。

## 范围与实际决策

工作区为 `agent_evolving-continuous-session`，本地分支 `codex/corsi-continuous-session`，
基线 `5c591401516bc732a70dd5bec8f923d86f98d952`。该基线来自本地 `origin/co-rsi-architecture`，
本次未刷新远程，不将其称为远程最新状态。所有改动保留未暂存，未提交、推送或创建 PR。

生产代码以新增模块和 library 导出为主。通用 AgenticMutator、agentic_cli、Kernel、frozen Context、
Select/Gate、默认 registry 不变；不绑定特定 benchmark 的提示、数据拼接或评分策略。
完整 diagnosis、平台历史、经验和原有外部用量 incomplete 行为继续由通用模板承担。
本次不运行真实模型、不付费试验、不改变既有实验。

选择原生 `session_id` 恢复，持久化目录归属单个 run。每轮新工作区由当前 CO-RSI 父本生成，
即使历史记录里保留失败或 rejected 的交付，也不自动复原那些源码。稳定 Agent 定义与每轮任务输入分离，
避免 Jiuwen 原生 Agent 绑定冲突。扩展接口只内置 Jiuwen，其余 Agent 日后实现 Driver 后显式装配。

对照锁定版本实际函数发现原生项目路径首次绑定后不可更换；Driver 改为使用稳定的 `native/workspace`，
每轮核查历史后把内容完整重置为当前父本。任务工作区路径映射到稳定目录，安全完成后完整扫描并回传所有文件，
仍由通用 Surface 决定权限和导入，避免过滤只读文件掩盖越权。原生模型配置同时声明显式 alias，
因为固定版本的模型目录不接受 model_id 作为选择器；该差异用原生模型目录函数离线复现。
进一步沿请求同步和元数据持久化链路核实，原生查询返回实际模型名加全局索引的选择键；
本桥只配置一个模型，因此精确校验 `实际模型名#0`，不放宽为任意别名或模型名匹配。

管理器在派发前加文件锁并写 active，校验身份回执后才接收交付；没有停止证据、超时、重复 attempt、
模型/输入/实现绑定变化及并行 sibling 均拒绝静默恢复。Surface 拒绝交付和原生会话已安全完成分别记录，
不让会话状态替平台做晋升决策。采用 best_effort，不把持久消息数等同于模型完整且未经压缩的输入。

Jiuwen Driver 复用仓内锁定源校验、原生入口与 ProcessRun。原生固定版本为
JiuwenSwarm `241c9a42badb2ef9dfd26592f5ad18ab1d936160`、Core
`c8c621b22f1ad5da6acee0ceee33778007c06efb`。没有复用浏览器、桌面或 MCP。

## 验证记录

环境使用已有 Python 依赖环境，`PYTHONPATH` 显式指向本工作区的 `CO-RSI/v1_mvp/src` 与项目根，
未导入旧 vendor 中的 corsi。最终合并运行 manager、driver、mutator、Jiuwen 专项、
通用 `tests/test_agentic_mutator.py` 及正式 Recipe/原生入口测试，结果为
**112 passed, 1 skipped in 61.33s**。其中原生测试为显式启用项，随后在离线容器中单独执行通过，
并非遗漏验证。证据为 `local_runs/continuous-session-pr/migration-final-tests.xml`。

覆盖序列化和重复派发拒绝、绑定/回执不匹配、父本更换与回滚、实际受管子进程交付、
完整文件树回传、只读修改/新增/删除、symlink 与超限拒绝、越权导入不发生部分写回、
超时与停止不确定后阻断，以及原通用交付行为。配置改变不可复用旧会话的两例回归曾先失败再通过。
受限环境最初无法确认测试进程停止（24 failed / 62 passed）；允许读取本次测试进程状态后通过，
没有修改或绕过通用执行器。正式 Recipe 还核对两轮 Gate 拒绝时继续同一会话、
第二轮从 CO-RSI 当前父本开始，以及已结束运行的恢复不重复派发。

已从当前生产文件重建 wheel 并安装到独立环境，从 `/private/tmp` 移除 `PYTHONPATH` 后执行
安装包 dispatch 两轮；同一离线扩展会话正常续用，并独立检查两轮父本和实际文件交付。
证据为 `local_runs/continuous-session-pr/wheel-dispatch-smoke.json`；这不是 Jiuwen 原生端到端验证。
原生模型目录与请求元数据函数也已直接离线执行，模型选择键与固定项目目录证据保存在同目录的 `runtime/`。

Jiuwen 原生双轮使用固定源码和已有测试镜像，在 `--network none --read-only` 容器内执行当前生产代码。
模型服务为容器 loopback 上的本地确定性 OpenAI 协议替身，实际付费模型调用为 0。
两轮原生 session ID 相同，第二轮实际请求同时包含前轮用户及助手消息，
且读取新的父本 `return 99`，两轮分别交付 `return 2`、`return 3`。
原生持久消息数为 15 → 30；5 次 run/query 均确认进程及所属进程组退出，没有清理错误。
原始证据为 `local_runs/continuous-session-pr/native-smoke-migration-final/` 中的
`result.json`、`model-requests.json` 及 `turn-*-artifacts.json`。
该验证覆盖真实 Jiuwen 入口与持久化，不证明真实服务可用性、模型优化收益或永不压缩历史。

相关旧 Worker/registry 回归结果为 **88 passed, 2 failed, 19 subtests passed**。
失败分别为 `WorkerAuditTests.test_partial_writeback_is_reported_without_claiming_commit` 和
`tests/kernel/test_registry.py::test_specialized_catalog_is_explicit_and_legacy_cannbench_imports_work`。
两项均在 `git archive HEAD` 的原始基线、相同环境下重现；前者未抛出测试预期异常，
后者 specialized 目录数量为 5 而断言为 3。未扩展本次范围修改通用实现或既有断言。
证据为 `final-related-regression.xml` 和 `final-baseline-known-failures.xml`。
本次审核入口与文件摘要见 `local_runs/continuous-session-pr/MIGRATION_REVIEW.md` 和
`migration-verification.json`；该本地目录被 Git 忽略，不覆盖早先筛选阶段的历史记录。

## 审核与边界

未运行格式化或静态检查。当前代码待用户审核，自动测试通过不代表用户验收。
尚不支持会话 fork、full_required、其他 Agent Driver、宿主断网或同 UID 对抗隔离。
API 排队计入原生及外层时限，未增加自动重试/延期策略；原 kernel 的总预算继续生效。
候选源码、配置、Driver、原生依赖或执行环境变化后，需重验相应入口与停止/恢复证据。

## 2026-11-16 审查修复

审查发现首轮未派发的准备失败会遗留目录，造成 ready 状态下后续 attempt 持续失败；
同时遗漏 ACE 的 tally 身份，正式组合还缺少 optimization_object 声明接收。
已在连续算子及 Jiuwen Driver 内修复，补齐目录归属清理、失败阻断、对象绑定和阶段提示；通用逻辑未改。
根因、修复取舍及当前验证集中在
[B_20261116_0939_continuous-session-recovery](../bugfix/corsi/B_20261116_0939_continuous-session-recovery.md)。
本节对上述恢复和组合行为做实施修正；前述 112 项等结果保留为修复前历史证据，
当前候选使用新的 fix-final-tests、native-smoke-fix-final 和安装包验证记录，不能混用文件摘要。

## 2026-11-16 最新上游集成

用户随后授权提交、推送及创建 PR，并选择与本地 RRSI 合入同一分支、独立选择。
当前独立集成工作区基线已更新至目标远程 `12cdf8689f4a784d36913ae3e70f9d2c9fbcb49c`。
本特性的通用 AgenticMutator 和默认 registry 边界保持原样；RRSI 所需的可选 Kernel 接口由 RRSI 特性负责。
合并取舍、与 RRSI 的协议边界及此次候选的验证统一记录在
[RRSI 实施记录的最新上游集成节](F_20261111_1739_rrsi-platform.md#2026-11-16迁入最新上游并独立提供两套算子)。
前述“未推送、待审核”和旧基线的验证描述保留为当时记录，不代表本次新授权的交付状态。
