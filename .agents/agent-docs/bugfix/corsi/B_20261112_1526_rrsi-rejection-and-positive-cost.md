---
id: B_20261112_1526_rrsi-rejection-and-positive-cost
title: RRSI 拒绝反馈与正成本晋升修复
type: B
author: yumotu
author_email: 924602224@qq.com
created: '2026-11-12'
updated: '2026-11-12'
modules:
- src/corsi/kernel
- library/orchestrators
- library
files:
- library/orchestrators/rrsi.py
- library/_rrsi.py
- library/operators/filter/rrsi_critic.py
- library/operators/optimize/rrsi_patch.py
- tests/library/orchestrators/test_rrsi_policy.py
- tests/integration/pipelines/test_rrsi_runtime.py
- tests/support/rrsi.py
designs: []
design_note: 设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。
---

# RRSI 拒绝反馈与正成本晋升修复

## 现象与范围

基于平台本地分支 codex/rrsi-platform、基线 34f160333387ab7c78ca20e1d1d6d7d636367b9e。2026-11-12 只读复核后，用户明确要求修复这两项 P2；没有启动付费实验、DPH 会话或远程写入。

1. Critic 正常拒绝已留在原始归档，但控制器将对应 edits 设为空；下一轮 proposer 不消费 MutateContext.history，也收不到拒绝原因。模拟中四次拒绝、第二轮 recent_edits 仍为空，用量完整而反馈断开。
2. measurement 允许真实零成本，judge 也允许该候选晋升，但下一轮要求 incumbent 成本严格为正。模拟轨迹 0.5 → 0.7 → 0.7，后续两个 Gate 均因零父成本失败；这不是未知用量或基础设施故障。

当前契约由 S_01、S_07 维护。修复属于已定位实现缺陷，不改变公开方法签名、评分器或 RRSI 质量/成本权重。

## 根因与实现

### 公开拒绝回执及反馈

RRSICritic 为语法、领域规则、模型裁定三类正常拒绝都写入 guardrail-metadata。回执绑定父本与候选快照，accepted=false、components=[]，仅含公开理由摘要，最多 600 字符并注明截断。完整原裁定仍保存在原阶段产物与终态。

控制器从本次已提交阶段的带哈希 artifact 读取回执及提案，重新校验身份、字段和编辑范围后保存到轮决议。下一轮只投影声明组件、假设、相对路径及拒绝摘要。delta_score / delta_cost 保持 null，won=false；未评测拒绝不进入 tried、组件收益和新颖性统计。拒绝反馈随 Journal 恢复，不能重发旧模型调用。

不直接把任意终态 reason 加入提示，因为 Gate / 异常正文可能包含不应投递的内部材料；这条通道只消费正常 screening 的结构化公开回执。

### 正成本晋升不变量

measurement 继续如实接受和记录合法零成本。judge 额外要求可晋升候选成本严格为正，并给出 nonpositive_candidate_cost 原因；下一轮 incumbent 因而保持正分母。没有填入 epsilon、虚构成本、改变权重或使用优化器 Token 代替 Target 成本。

当前规则不支持零成本 incumbent。若未来要支持，需单独定义零分母下的成本比较协议，不能在本修复中静默改写相对成本公式。

## 回归证据

Python 3.12、POSIX，全部是本地假 Worker / 确定性 Target，经真实受管执行、快照、评分、Journal 和计量。以下 fixture 数值不属于真实 benchmark 成绩。

| 阶段 / 范围 | 实际结果 |
| --- | --- |
| 修复前新增四项回归 | 4 failed in 63.17s：零成本准入单测、拒绝反馈普通/中断恢复两例、零成本跨轮场景均按预期复现。 |
| 拒绝反馈修复后的定向验证 | 2 passed in 45.88s；第二轮收到两条拒绝编辑及原因，中断恢复后仍只有八次假 Worker 调用，untried 保持未探索。 |
| 零成本修复后的定向验证 | 2 passed in 24.31s；真实 0 保留，候选不晋升，后续正成本候选正常完成 0.5 → 0.6 → 0.795。 |
| 当前完整 RRSI 回归 | 40 passed in 438.51s；包含公共 CLI、审计、原有轮次恢复和新增拒绝反馈恢复场景。 |
| 默认基础流程、接口与注册回归 | 64 passed in 255.60s；test_interfaces、test_registry、test_basic_operator_pipeline 均通过。 |
| 更新 wheel | 构建成功；四个修复模块与源码逐字节一致，脱离源码目录的配置解析 model_calls=0，wheel 内实际 judge 已验证拒绝零成本晋升。 |

复现与回归入口：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:. \
python -B -m pytest -q -p no:cacheprovider --tb=short \
  tests/test_rrsi_policy.py tests/integration/test_rrsi_runtime.py
```

新增验证还覆盖三类拒绝回执、理由截断与原文保留，以及其他候选的回执不能进入本候选反馈。真实模型质量没有运行，软件回归不证明提分。

历史交付包保留在忽略目录 local_runs/rrsi-delivery/history/pre-20261112-review-fixes/；当前 wheel、补丁、文件摘要和验证结果更新在 local_runs/rrsi-delivery/。四个生产模块相对旧 wheel 的差异已只读核对；没有新增模型请求通道、评分器改动或公共方法签名变化。修复仅保证反馈送达，不保证模型一定采纳理由。

## 防错与同步

已同步 S_01 的公开回执约定、S_07 的历史投影与正成本晋升不变量、用户 RRSI 使用说明及原 feature 的修订引用。历史失败和初版通过记录不重写成修复后结果。设计状态仍为 in-review，不代表维护者批准或合并。

## 遗留

两项缺陷的修复验收以本次回归为准；真实模型效果、完整 harness 编辑面和远程目标版本对齐继续沿用原 feature 的范围限制。本次不自动提交或推送。
