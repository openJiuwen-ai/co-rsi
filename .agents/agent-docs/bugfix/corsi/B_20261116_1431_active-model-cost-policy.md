---
id: B_20261116_1431_active-model-cost-policy
title: 零次演进时未使用模型使费用上限失效
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
updated: '2026-11-16'
modules:
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/kernel/assembly.py
- src/corsi/substrate/configuration.py
- src/corsi/doctor.py
- tests/substrate/test_metering_contract.py
designs:
- D-20261105-1420-call-metering
- D-20261105-1541-recipe-assembly
---

# 零次演进时未使用模型使费用上限失效

**费用策略应只检查本次运行可能调用的模型。** 本修复解决 `max_attempts=0` 时，保留在配置中的未使用 Worker 因缺价而使费用上限失效的问题。下文说明误判原因、启用模型的判断规则，以及回归结果和旧运行的兼容行为。当前契约见 [S_06 调用用量与预算](../../specs/corsi/S_06_call-metering.md)。

## 1 现象与修复

零次演进不会调用 Worker，但 Recipe 通常仍保留 Worker 配置。原装配流程遍历全部配置模型：即使 Target 价格完整，未使用 Worker 缺价也会使 `effective_cost_limit` 变为 `null`。doctor 已跳过该 Worker，因此预检与装配对所需价格的判断不一致。

修复让 doctor 与装配共用组件启用条件。`max_attempts=0` 时，Worker 和 experience 模型不参与本次运行的环境依赖、凭据及价格检查；启用演进后重新纳入。Target 和计量型 Benchmark 仍参与价格完整性判断，原配置继续保留。实现见 [configuration.py](../../../../src/corsi/substrate/configuration.py) 和 [assembly.py](../../../../src/corsi/kernel/assembly.py)。

## 2 验证与旧运行兼容

基线为 `993c8f61`，候选位于 `fix/corsi-review-followups` 工作区。测试使用 Python 3.13，在 `CO-RSI/v1_mvp` 设置 `PYTHONPATH=src:.`，通过真实 Recipe 组件校验和 `create_run` 装配读取持久化费用策略。以下对照均使用完整 Target 价格和同一个未定价 Worker，已通过[费用策略回归](../../../../tests/substrate/test_metering_contract.py)。

| 条件 | 修复后的观察结果 |
| --- | --- |
| `max_attempts=0` | Worker 不参与价格检查，费用上限保持有效 |
| `max_attempts=1` | Worker 参与价格检查，缺价时费用上限按原规则失效并保留原因 |

首轮新增夹具不符合价格 YAML 格式，导致两项失败。按 `PriceCatalog` 格式修正后，两项均通过；包含这两项的费用、进程生命周期、阶段超时和审计恢复分组为 **38 passed**。本次未调用真实模型。

**旧运行继续采用已冻结的费用策略。** 升级不会自动启用旧运行中已经失效的费用上限；需要改变有效限额时，应新建运行。该兼容行为已同步至 S_06。
