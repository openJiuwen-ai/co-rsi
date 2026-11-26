---
id: F_20261105_1957_operator-strategies
title: 高阶六步算子与受管阶段能力实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- library
- src/corsi/contracts
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/kernel/evaluation/probe.py
- src/corsi/kernel/runtime.py
- tests/integration/pipelines/test_advanced_operators.py
designs:
- D-20261105-1420-operators
- D-20261105-1420-kernel-runtime
- D-20261105-1420-evaluation-engine
- D-20261105-1420-call-metering
- D-20261105-1541-recipe-assembly
- D-20261105-1718-operator-registry
---

# 高阶六步算子与受管阶段能力实施记录

本次在 `feat/advanced-operators` worktree 实现六种策略及其必要阶段能力，完成离线验收和本地检视。用户已要求将修改提交到当前本地分支；真实模型验证仍未执行。

## 依据与版本范围

设计沿用 [D-20261105-1420-operators](../designs/archive/D-20261105-1420-operators/design.md) 的稳定 ID；用户于 2026-11-05 确认详细规则后进入 jw-dev。契约同步 S_01、S_05、S_06、S_07、S_08、S_11、S_13，按职责更新原文档，没有另建高阶设计或替代历史基础方案。

Git 基线为 `773bc4b23baf375c2020b565effaf2feab8c9ba0`。worktree 创建时已继承 Recipe、注册与测试目录调整等未提交内容，因此不能将 `git diff HEAD` 全部归为本次实现。实际实现范围以开工时文件 SHA-256 清单与最终变更清单核对；这些本地证据位于 `.agents/local/advanced-operators/`。未修改主工作区。

## 实际实现与决策

新增 ParetoSelector、CachedFailureSampler、StructuredRCADiagnoser、TargetedComponentMutator、NoveltyAndMinibatchGuard 和 RetentionCostGate，内置目录共 12 个策略。保留原六种基础策略，可通过既有 Recipe 简写或完整引用组合。

正式版本摘要提供多指标及条件身份；缓存校验任务内容和测量条件，只复用完整批次。诊断输出区分观测、假设、引用与证据不足，算子解析后 Kernel 再校验类型及任务/文件范围。定向修改先校验全部操作路径，再复用已有文本操作协议。

Diagnose 复用 Worker 模型、证据与计量机制。Gate 独占逐题身份、状态与分数投影；模型历史只含受限身份和状态，不携带任意 Gate 原因或私有诊断。目标成本使用 Benchmark 明确声明的指标及单位，与优化器模型费用分开，不引入内置模型价格。

TrainProbe 采用工作进程请求/响应文件，Kernel 通过现有 Evaluator 执行并独占正式写入。请求身份按 attempt、快照和排序后的任务集合确定；完成结果先保存再响应。Guardrail 首次启动的截止时间持久化，重试和嵌套执行沿用原时限。外层算子和嵌套评估均使用现有受管监督进程。

## 配方与适用边界

[library/recipes/advanced.yaml](../../../library/recipes/advanced.yaml) 提供 operators 配置片段；完整业务 Recipe 仍需 Target、Benchmark、Worker、Surface 和预算。AlgoTune 当前默认报告没有目标成本指标，因此没有提供一个会在运行时缺失成本的 AlgoTune 高阶完整配方。可执行离线组合通过公共 Recipe API 和专用确定性测试组件验收。

与已确认策略规则无行为偏差。探测首版重新评估父本，不额外引入跨 attempt 的父本探测缓存快捷路径；同一逻辑探测请求完成后恢复直接复用结果。已有 Rollout 缓存仍可复用同条件的公开 Train 结果。

## 验证证据

环境为 macOS、Python 3.13.14、既有项目虚拟环境；使用 `PYTHONPATH=src:.` 明确加载本 worktree。全部模型请求来自确定性本地替身，没有读取真实服务密钥或调用外部模型。

| 验证 | 实际结果 | 证据范围 |
| --- | --- | --- |
| 全量 pytest 与选定模块分支覆盖 | 631 passed，5 项既有第三方弃用警告，退出码 0 | 合同、基础与高阶策略、Recipe、进程终止、故障恢复、评估、计量与场景回归 |
| code-quality，`--fail-on-skipped` | 32 个 Python 文件；required/review/missing/skipped/failed 均为 0 | 相对开工文件清单的本次修改；Ruff 检查及格式化通过 |
| 提示词检查 | diagnosis、mutation 两项 pass | 实际离线调用导出的 system + JSON user 消息；固定版本参考与源码哈希绑定 |
| wheel 构建与导入 | `uv build --offline --wheel` 成功，12 个实现均从 wheel 导入，YAML 已打包 | 最初直接调用 hatchling 因虚拟环境未安装而未执行构建；改用 uv 的缓存隔离构建通过 |
| 文档与差异检查 | 索引同步、operators 设计链接及 `git diff --check` 通过 | 设计迁移后关联路径及修改格式 |

全量命令：在 `CO-RSI/v1_mvp` 使用既有解释器运行 `python -m pytest -q --cov=library --cov=corsi.kernel.probe --cov=corsi.substrate.change_summary --cov-branch`。实际日志、覆盖数据及提示词清单保存在 `.agents/local/advanced-operators/`，不作为项目发布内容。

选定模块的主进程行/分支合并覆盖为 77%；该数字不含受管子进程执行覆盖。WorkerProbe、模型诊断和配置加载还由真实子进程行为测试覆盖，不能将这个百分比解释为整个框架覆盖率。未覆盖的异常组合仍需按将来的具体回归风险补充，覆盖率不代替调用次数和副作用核对。

### 可观察行为

- 诊断结果保存和探测结果保存后分别中断，恢复后晋升；模型总计 60 Token、两次调用，Target 共六次执行，没有重复计量或执行。
- 快筛拒绝时只有基线 Gate，没有正式候选 Gate；探测设施失败形成 failed，不形成“没有提升”的正常拒绝。
- 两轮相同父本的重复候选首先被成本 Gate 拒绝，下一轮由去重拒绝；缓存复用和第二轮去重未增加 Target 执行。
- 诊断耗尽 30 Token 预算后，不再进入修改；失败或停止保留已登记用量。
- 相同测量契约下，基础与高阶两轮均产生 promoted、no_change；分别记录真实调用数和 Token，不以额外诊断开销宣称收益。
- 越权快照、Gate 任务、空或重复任务请求均不启动探测；任务排列不同但集合相同不会产生新的逻辑评估。缓存内容、种子、运行、评分或重复测量条件改变时不复用。

## 检视与修复

jw-review 本地自检覆盖注册/装配、输入投影、六种策略、模型证据与计量、请求交接、恢复和清理、打包及文档。新代码沿现有 agent-core 模型封装工作，没有引入另一套执行环或工作流运行时。检视发现的任务集合身份和诊断边界复核问题已回到开发修复，并有定向回归。

第一次全量回归为 596 passed、15 failed；失败集中于旧 Kernel 测试夹具断言 Gate 不含 items，与确认后的 Gate 专用分数投影不符。已改为逐题字段白名单及私有数据排除断言，随后定向 31 项和最终全量 631 项通过。未通过删除用例、放宽策略阈值或跳过失败测试取得通过。

当前没有已确认且未修复的阻断问题；这是本地自检结论，不替代独立人工评审。实现身份仍沿用所选模块文件摘要，未扩展为完整传递依赖闭包；受管进程确认不等同于 OS 文件系统沙箱。真实模型质量、长期策略收益、生产平台与真实服务异常恢复未验证。

## 交付状态

实现、离线回归、规范检查和本地检视已完成。按用户指令提交到 feat/advanced-operators 本地分支，具体提交身份以 Git 记录为准。设计保留 active/in-development，待交付确认后按生命周期处理；初次提交未合并或推送，后续主检出合并见下节。

## 合入主检出

2026-11-05，按用户指令将高阶算子提交 33201af 及 YAML 价格配置提交 44774c2 合入 co-rsi-architecture。主检出合并前为 77f8d9b，保留其统一 CLI、运行级日志、场景 protocol.md 位置及 S_13 算子注册编号。合并 _evaluate 的手动调用身份与探测截止时间参数，并将手动 Train 结果排除出新缓存筛选入口，新增对应回归。

合并后在主检出执行全量离线 pytest：676 passed，5 项既有第三方弃用警告，退出码 0，耗时 569.66 秒。离线 wheel 构建及源码目录外检查确认 CLI 入口、日志模块、12 个算子和 YAML 默认价格均保留；冲突标记、文档链接与差异格式检查通过。主检出原有未提交 AGENTS.md 按字节核对保留，未纳入合并提交。未调用真实模型，也未推送远端。
