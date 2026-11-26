---
id: B_20261117_1543_killpg-exit-race
title: 并发取消与快速退出之间的进程组清理竞争
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/execution/process_scope.py
- tests/kernel/test_execution.py
designs:
- D-20261117-1138-durable-concurrency-events
---

# 并发取消与快速退出之间的进程组清理竞争

并发任务取消时，另一个快速完成的 Worker 可能已经进入退出阶段，向其进程组发信号返回 PermissionError，旧路径随即中止清理，导致没有 finished.json。修复要求根据完整进程观测决定后续动作，继续保留回收与两次空观察的完成条件；原结束契约见 [S_10](../../specs/corsi/S_10_managed-execution.md)。

## 1. 现象与证据

真实用例 test_cancel_stops_queued_work_and_confirms_inflight_cleanup 在完整回归与独立复现中失败。监督日志显示 _supervise → _kill_group → os.killpg 抛出 PermissionError，退出证明未发布，后续 reconcile 正确报告 ExecutionUncertain。独立复现材料保存在 /private/tmp/corsi-durable-cancel-investigation，原完整日志见本特性 suite-a 运行记录。

问题发生在取消与快速结束的竞争窗口：信号调用失败不能单独证明执行仍活着，也不能证明已经结束。关键缺口是旧代码将这个返回值直接提升为无法继续核对的异常，没有利用已有完整进程观测判定当时是否仍有活成员。

## 2. 修复与安全边界

_kill_group 遇到 PermissionError 后重新观察该组。只有观测完整且无存活成员时才跳过该次信号；随后仍由原调用方回收直接子进程、关闭准入并取得两次空观察。存在活成员或观测不完整时继续拒绝，不将权限错误转成结束成功。

confirm_empty 在发送信号与成员退出竞争时允许下一轮重新观察；若活成员持续存在，仍在原独立清理期限内报告 ExecutionUncertain。恢复次数、retry_safe、业务 deadline、所有权与结束证明格式不变。该规则仅作用于已持有执行所有权的受管进程组，不扩大信号目标范围。

## 3. 回归结果

执行器、阶段时限与并发恢复共 47 项通过，退出 0。新增反例覆盖观测不完整、有活成员且信号被拒时不确认结束；正例要求回收与两次空观察仍完成。之后按预先确定的 8 次真实取消验收运行，8 次全部退出 0，日志与逐次结果位于 .agents/local/artifacts/durable-concurrency-events-cancel/。

完整最终回归证据由 [特性记录](../../features/F_20261117_1149_durable-concurrency-events.md) 统一维护。本记录保留故障与修复原因，不把信号成功或 PID 不存在单独作为结束凭证。
