---
id: B_20261116_1431_interrupted-sandbox-usage
title: 容器中断审计恢复与正式用量登记
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
updated: '2026-11-16'
modules:
- src/corsi/kernel
- src/corsi/substrate/sandbox
files:
- src/corsi/substrate/sandbox/audit.py
- src/corsi/substrate/sandbox/client.py
- src/corsi/substrate/sandbox/broker.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/kernel/execution/worker_model.py
- tests/substrate/test_sandbox_audit_recovery.py
designs:
- D-20261114-1532-corsi-sandbox
- D-20261105-1420-call-metering
---

# 容器中断审计恢复与正式用量登记

**资源清理完成后，已发生的模型消耗仍须进入正式计量。** 本修复将 Broker 保存的中断审计交付给 Target 和 Agentic Worker 的计量流程。下文说明审计丢失的位置、恢复与去重流程，以及已验证行为和未验证环境。[S_10](../../specs/corsi/S_10_managed-execution.md) 规定结束与审计恢复，[S_06](../../specs/corsi/S_06_call-metering.md) 规定正式登记与预算。

## 1 根因：恢复跳过了已清理作用域的审计

取消、超时或 Worker 中断后，`Broker.delete` 可以保存 `interrupted_audit`，但客户端原先只保存 `cleanup_confirmed`。恢复流程跳过已清理作用域，导致 Target 失败记录和 Agentic Worker 都拿不到这份审计。已知消耗因此不能进入正式预算与报告。

修复将资源清理确认和审计保存分别记录。客户端正常结束，或执行器确认 Worker 已退出后，按原作用域读取 Broker 的审计。旧回执只有清理确认时，也会补取审计。实现见 [client.py](../../../../src/corsi/substrate/sandbox/client.py) 与 [audit.py](../../../../src/corsi/substrate/sandbox/audit.py)。

## 2 恢复：先保存审计，再登记正式用量

执行器交付审计后，计量层沿原调用身份登记用量。只有 `UsageRecorder` 正式保存的用量才参与预算比较，Broker 审计本身不直接成为预算依据。正常结束与中断恢复使用相同身份，重复收集不会新增消耗。

| 处理对象或条件 | 执行动作与结果 |
| --- | --- |
| Target 或判分调用失败 | `ManagedEvaluation` 将已知用量写入失败记录，`Evaluator` 按执行或判分用途交给 `UsageRecorder` |
| Agentic Worker | 优先读取恢复的网关明细，按执行 ID 和记录序号登记；同一作用域的外部汇总不再累加 |
| Broker 明确报告审计缺失 | 保存缺失状态，Token 和调用次数保持未知；完整空审计则可表示没有可观察调用 |
| 审计读取或保存失败 | 保留待恢复状态并停止后续调度，继续按原身份恢复，不重新执行业务 |

Target 的聚合用量保留已知输入、输出小计和完整性，未知部分不按零计入。交接实现见 [evaluation.py](../../../../src/corsi/kernel/evaluation/managed.py) 与 [worker_model.py](../../../../src/corsi/kernel/execution/worker_model.py)。

## 3 验证：中断后保留用量，重复恢复不重复登记

基线为 `993c8f61`，候选位于 `fix/corsi-review-followups` 工作区。新增[审计恢复测试](../../../../tests/substrate/test_sandbox_audit_recovery.py)使用真实回环 HTTP Broker、模拟 Docker Engine 和受管子进程，已取得下表结果。Python 3.13 使用主检出 `CO-RSI/v1_mvp/.venv`，执行目录为本工作区 `CO-RSI/v1_mvp`，设置 `PYTHONPATH=src:.`。

| 测试条件 | 实际观察结果 |
| --- | --- |
| 取消、deadline 到期、模拟崩溃遗留、旧清理回执 | 均恢复模拟网关保存的 8 输入与 2 输出 Token |
| Worker 重复收集、重新加载正式归档 | 正式用量保持 10 Token，只登记一次 |
| 清理成功，但审计读取失败 | 清理状态保留，审计仍待恢复；重试只补取审计 |
| Broker 明确报告审计缺失 | Token 和调用次数保持未知 |
| 真实受管子进程超时 | 确认进程结束后，执行器仍交付已保存的审计 |
| Target 取消、判分失败 | 失败记录保留对应组件的用量；Target 取消另验证了正式 `UsageRecorder` 登记 |

相关分组有重叠，以下结果不相加为全量测试数量：审计首组 **7 passed**；加入执行器测试后的费用、生命周期、超时和审计分组 **38 passed**；补充兼容分组首轮 **38 passed、3 failed**，三项定向复测均通过。首轮失败分别来自新增测试对 `complete` 的错误理解，以及两项原生集成测试继承 SOCKS 代理却缺少 `socksio`。前者改为断言实际 `cancelled` 状态，后者仅在测试进程内移除代理；未修改全局环境或安装依赖。

真实 Docker 隔离和付费模型本次未执行。当前证据支持协议、资源归属、审计交接和计量去重；真实容器隔离仍需对应环境验证。后端或审计格式变化时，应重验上述流程。
