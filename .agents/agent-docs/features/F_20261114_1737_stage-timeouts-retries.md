---
id: F_20261114_1737_stage-timeouts-retries
title: 阶段超时与安全重试实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-14'
updated: '2026-11-16'
designs:
- D-20261105-1420-kernel-runtime
modules:
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/adapters/workers/agentic/cli.py
- tests/library/operators/optimize/test_agentic_mutator.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/recipe.py
- src/corsi/substrate/configuration.py
- tests/kernel/test_stage_timeouts.py
- tests/integration/recovery/test_kernel_runtime.py
---

# 阶段超时与安全重试实施

本特性让同一逻辑阶段的首次执行、重试和恢复共用固定截止时间，避免重试或重启刷新时限。实现对应 S_07 与 S_11；preparation 保持原协议。本文从原第二批合并记录拆出，保留实际决策、检视与验证边界。

## 1 范围与依据

方案依据：[D D-20261105-1420-kernel-runtime](../designs/active/D-20261105-1420-kernel-runtime/design.md)。当前契约：[S_07](../specs/corsi/S_07_kernel-runtime.md)、[S_11](../specs/corsi/S_11_recipe-assembly.md)。

用户要求基于现有设计实施阶段超时与重试，并在开发后检视代码及文档。工作区为 corsi-batch2-design，开发基线为 `12cdf868`。本特性不改写已有终态或调度协议；预算停止见[用量与预算实施](F_20261114_1737_usage-budgets.md)，容器终止确认见[Broker 沙箱实施](F_20261114_1737_broker-sandbox.md)。

## 2 实际行为与开发决策

Recipe 校验六阶段 stage_overrides 和完整错误路径，等价默认规范为继承。Kernel 在派发前保存逻辑阶段的首次时间、有效 timeout 和 run 封顶 deadline；重试与恢复沿用原值。仅当错误 retryable、算子 retry_safe、执行未超时、原截止时间未到且仍有重试额度时，才创建下一 execution。错误可重试不能代替重复执行安全声明。

旧阶段已有 deadline 时直接复用；缺失时以 start:0.started_at 重建，不从恢复时刻刷新。原始时间无法确认时禁止新增派发，但执行器已确认结束的完整结果可以校验并提交。该规则不绕过 Recipe 身份检查。

### 2.1 取舍与未采用方案

采用逻辑阶段首次开始时间固定 deadline，拒绝每次重试或恢复重新计时，因为后者会让故障延长阶段总执行时间。无法还原起点时停止新增派发，避免以猜测的时间扩大原执行许可；已确认结束的结果仍可提交，避免为了时限检查重新执行业务。

## 3 检视与验证

按 jw-review 核对配置归一化、派发、重试、恢复消费者和旧记录处理。初轮测试发现非有限 JSON 数值丢失字段路径，已修复；旧时间缺失但已有完整结果的场景单独验证，真实归档一致性仍由进程集成测试覆盖。没有运行格式化或静态检查。

验证在 macOS arm64、Python 3.13 环境运行，使用真实受管进程。测试检查阶段原 deadline、超时不重试、retry_safe、恢复幂等、停止新增执行，以及已确认结果的复用。入口为 tests/kernel/test_stage_timeouts.py、tests/kernel/test_recipe.py、tests/integration/test_kernel_runtime.py；执行器与评测恢复交接由 test_execution.py 和 test_evaluation_resume.py 覆盖。主检出合并时修复 Agentic 嵌套执行的旧版空文件登记，改用外层范围的接纳锁与进程身份登记，保持 S_10 的结束证明要求。联合回归的批次数字统一保存在[联合验证记录](F_20261114_1737_usage-budgets.md)，不在三篇文档中重复累计。

## 4 兼容与遗留

本特性没有增加阶段级预算，也没有修改 preparation 的时限协议。独立开发阶段未复制主工作区的第一批进程范围管理实现。2026-11-16 合并时保留该实现，并复验结束证明与阶段恢复的交接；联合验证见用量与预算实施记录。六阶段测试通过不代表 S_10 的第一批目标条款均已实现，也不证明原生 Windows Runtime 可用。
