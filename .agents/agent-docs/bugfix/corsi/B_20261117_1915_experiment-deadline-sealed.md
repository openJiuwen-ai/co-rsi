---
id: B_20261117_1915_experiment-deadline-sealed
title: 实验时限与 Sealed 收尾
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi
files:
- src/corsi/kernel/runtime.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/run/experiment_run.py
- src/corsi/reports/publication.py
designs: []
design_note: 用户明确指定单轮超时恢复与总时限后的 Sealed 行为。
---

# 实验时限与 Sealed 收尾

ACE 的 stream_finished 是正常结束，兼容旧实验方法字段。Gate 未完整时不参与选择。AHE 对可确认清理的变异超时保留当前快照并跳过该轮，登记失败原因和步骤恢复点。优化总时限到达时，AHE 从已有完整 Train 评测的保留版本中选择分数最优者，含基线。

已选定版本的 deadline 结果可以显式执行 Sealed。审计独立使用评测超时，继续遵守取消和共享模型预算。最终页面保留优化达到时限的信息。无合格版本、未完整 Sealed 或归档不完整时不发布最终成绩。

在无网络 Docker 内验证正常结束、完整及不完整审计、沙箱变异超时跳过、AHE 总时限选优和优化到期后独立审计。既有实验未重跑。
