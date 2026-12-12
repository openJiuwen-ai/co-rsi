# 受管执行、提交与恢复

恢复从现有证据继续。编排器标识要做的逻辑操作，框架监督一次实际执行，再提交可从归档读取的正式结果。一次中断可能只留下执行派发，也可能已经保存完成结果，恢复动作由中断时留下的证据决定。

## 逻辑调用、执行与结果身份

编排器用稳定 key 标识逻辑调用，例如 `attempt-0:optimize`。框架将阶段、输入与绑定实现一起保存为调用身份。一次逻辑操作可以对应多次实际执行，每次执行有自己的执行 ID。恢复同一个 key 时，框架先核对输入和实现。把同一个 key 用于不同输入会报身份冲突。运行入口也会核对保存的 Recipe 和组件摘要。 [受管调用](../../../src/corsi/orchestration/runtime.py) · [运行身份](evolution-process.md#短名变化怎样影响原来的运行)

## 结果如何正式提交

1. 内核记录请求及执行身份，随后派发给受管执行器。
2. 执行器存下返回值或失败结果，并确认相关进程和受管资源结束。日志和观测流记录执行过程。
3. 内核校验结果与产物。对 Optimize，它调用候选底座检查 Scope 和实际差异。
4. 内核保存正式阶段和调用结果，归档通过产物路径与 SHA-256 关联保存的内容。同一记录 ID 重试沿用相同事实。编排器据此推进后续阶段。

Worker 打印“编辑完成”表示观察到了进度。保存的执行结果可作为恢复证据，正式阶段结果是归档中带校验产物引用的 `stage_result`。有候选 ID 后，还需按轮次终态确认版本是否被采用。 [监督进程](../../../src/corsi/kernel/execution/supervisor.py) · [阶段保存](../../../src/corsi/kernel/runtime.py) · [晋升证据](evolution-process.md#准入裁决与正式晋升)

## 中断发生在哪一步

假设中断发生在一次 Optimize 修改交接期间。

| 中断时留下什么 | 恢复时怎样核对 | 可以怎样继续 |
| --- | --- | --- |
| 阶段已有正式终态 | 按调用 key 核对原阶段、输入和实现。 | 复用已提交的成功或失败结果。已完成的成功步骤可以继续进入 Filter。 |
| 已保存本地执行结果，阶段尚未提交 | 核对执行 ID、终止证明、结果和产物完整性。 | 用原父版本和 Scope 校验交接结果，生成或复用候选并补交记录。若只缺归档索引，Journal 可从已持久化工件补写 `runtime_recorded`。 |
| 只知道外部请求已派发 | 先查旧执行的所有权和终止证明。受管容器还要检查 Broker 记录，适配器按其协议检查已有会话或回执。 | 可找回已验证的结果时优先复用。需要替代派发时，须同时满足旧执行已确认结束、失败可恢复、实现声明安全重试且仍有期限和重试额度。 |

仅有外部派发证据时，远端可能已经执行了请求。即使本地进程退出，也要按适配器的恢复协议核对远端回执。不可重复的外部操作应保留默认的 `retry_safe: false`，或使用能够核对远端结果的恢复入口。终止证据不足时，框架通过 `ExecutionUncertain` 阻止替代派发。 [重试规则](../../../src/corsi/kernel/runtime.py) · [会话恢复](../../../src/corsi/adapters/workers/continuous_session/manager.py) · [不确定终止与复用测试](../../../tests/unit_tests/kernel/test_durable_concurrency_recovery.py) · [会话回执测试](../../../tests/unit_tests/adapters/workers/continuous_session/test_continuous_session_manager.py)

## 超时、取消与外部副作用

**执行停了吗？** 取消或超时按已固定的期限和清理流程处理。POSIX 监督关闭派发入口，回收直接子进程，并核对受管进程组已经停止。清理证据不完整时保留现场，并报告执行状态不确定。 [进程组监督](../../../src/corsi/substrate/process/process_scope.py)

**结果保存了吗？** 清理完成后仍要检查是否有已校验和持久化的结果。已保存的 Target 输出只需补判分，已提交的评测项与最终报告可直接复用。评测或计量写入失败时，`retry_pending()` 只重试持久化。模型包装器的 `ModelResultPersistenceError` 携带原结果或异常。远端用量缺少已留存证据时保持未知。 [评测记录](../../../src/corsi/substrate/evaluation/evaluation_records.py) · [计量写入](../../../src/corsi/substrate/metering/llm_meter.py)

搜索放弃已启动的工作时，Worker 已发布的有效回执仍会在确认清理后归档并结算用量。已取消的搜索请求保持取消，编排器只从已交付且消费的结果决定后继步骤。

Archive 写入失败后，`reload()` 重新检查状态。仅尾行损坏时，可显式使用 `repair_tail()` 保留原尾行并生成修复记录。中间记录损坏或结构无效会报错。 [归档实现](../../../src/corsi/substrate/storage/archive.py) · [归档恢复测试](../../../tests/unit_tests/substrate/test_archive.py)

## 用归档核对恢复结果

以只调用 Select 的编排器为例。若在 `attempt-0:select` 已提交、本轮还未收尾时中断，恢复前能看到该调用的 `call_result`，尚未看到 `attempt_finished`。恢复后应看到同一调用的 `recovery_recorded` 且 `action: reused`，随后才出现本轮 `no_change` 终态。`attempt-0:select:start:0` 仍只有一次，说明框架继续完成了轮次，Select 沿用了原结果。

运行中断时从原输出目录恢复。各场景的恢复命令见 CLI 使用指南。 [编排接口与行为要求](../how-to/develop-corsi.md#15-接口与行为要求) · [CLI 恢复流程](../how-to/manage-runs.md#恢复或另开一次运行)
