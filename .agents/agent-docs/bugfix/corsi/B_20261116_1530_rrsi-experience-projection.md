---
id: B_20261116_1530_rrsi-experience-projection
title: RRSI 轮决议与平台经验投递修复
type: B
author: yumotu
author_email: 924602224@qq.com
created: '2026-11-16'
updated: '2026-11-16'
modules:
- src/corsi/kernel
- library/operators/optimize
- tests
files:
- src/corsi/kernel/runtime.py
- library/orchestrators/rrsi.py
- src/corsi/kernel/state/experience.py
- library/operators/optimize/rrsi_patch.py
- tests/integration/pipelines/test_rrsi_experience.py
- tests/library/orchestrators/test_rrsi_policy.py
designs: []
design_note: 保持原 RRSI 轮次与通用经验契约，对组合使用和恢复投影定向修复。
---

# RRSI 轮决议与平台经验投递修复

## 现象与影响

基线为 PR #1 的 566a96d9e05da741c68f417c3eb127d1377a6086。用户在只读检视后要求修复。RRSI 配置同时启用通用 experience 时，4 次候选结束后仍无 experience_recorded；再次进入已完成运行时，通用恢复逻辑才补出 4 条。补出的候选记录引用了 candidate-gate，但缺少实际上用于比较的 baseline 或既有父本 Gate。RRSI 内置 proposer 同时未消费 ctx.experiences，虽独立保留 recent_edits。

上一轮在真实五任务配置中使用的 Jiuwen memory_mode 是另一套记忆实现，不能据上述离线复现断言该实验成绩受影响。

## 根因与决策

RRSI 的专用轮次控制器绕过普通循环中逐终态记录经验的调用；通用经验提取只按当前 attempt 的 parent-gate 名称查找，RRSI 却复用冻结轮计划指向的父本评测。恢复时若无条件回收所有终态，尚未决议的拒绝候选还可能提前进入同轮 sibling 的经验。

RRSI 在完整决议后幂等投影终态与经验，恢复只回收有已提交决议的终态，未决议轮次不提前反馈。父本 Gate 取冻结轮计划的评测身份，并校验报告 split 与父本快照；普通循环保持既有命名逻辑。新增经验执行复用运行截止时间与取消状态；到期后不启动摘要模型，使用事实回退。内置 proposer 仅投递最近 40 条经验的快照身份、状态和 Gate 汇总，显式标注总数和省略数，不投递任务输入、自由摘要、证据路径或 Sealed。经验关闭时保持原提案输入。该修复不改变 Gate、数据切分、评分、RRSI 公式、选版或连续会话协议。

## 验证与限制

修复前新增的离线集成用例因 4 条记录均缺失而失败；增加轮次投影后同一用例继续因父本 Gate 缺失而失败。提案投影单测在修复前因缺少 experience_history 失败。所有模型与 Target 均为本地固定替身，不启动真实服务或 benchmark。

修复候选为 566a96d 上本工作区差异，Python 3.12、POSIX、既有本地虚拟环境，使用真实 Recipe/Kernel 装配和离线替身；不以历史 PR 的测试通过数代替本次结果。首次实现后发现模型摘要在运行已到期时仍启动；新增到期用例在修复前失败，截止时间修复后的定向回归结果如下。

| 验证范围 | 实际结果 |
| --- | --- |
| RRSI 经验两轮、三个恢复边界和策略单测 | 45 passed，215.60 秒；覆盖父本引用、同轮隔离及 Gate 可见性。 |
| 普通经验、RRSI 选版和已有恢复回归 | 14 passed，392.19 秒。 |
| 连续会话管理、driver、Jiuwen 离线协议及双轮装配 | 76 passed，28.67 秒；对应截止时间修复后的最终代码。 |
| 离线模型摘要的到期、中断恢复与重复调用 | 2 passed，86.74 秒；到期不启动摘要，两条经验各一次摘要，再次读取已结束运行不增加调用。 |

一次恢复用例执行期间改变了被冻结的 RRSI 源码，得到预期 RunConflict；固定源码后同一用例单独复跑通过。该故障不是运行时代码回归，也不能与干净批次的结果混同。

## 后续与范围

现有冻结运行保存原控制器源码指纹，不能以修改后的实现冒充原身份继续；应保留原实现与结果，或使用新代码新建运行。真实 Jiuwen 后端及公开集收益未在此次修复中重新测试。
