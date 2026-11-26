---
id: B_20261125_1436_ahe-evidence-truncation
title: AHE 诊断摘要截断丢失失败轨迹与总诊断
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: 2026-11-25
updated: 2026-11-25
modules: [library/operators/diagnose]
files:
  - library/operators/diagnose/ahe_debugger.py
  - tests/library/operators/diagnose/test_ahe_debugger.py
designs: []
design_note: 修复现有 AHE 证据交付缺陷，不改变公开配置或演进算法契约。
---

# AHE 诊断摘要截断丢失失败轨迹与总诊断

历史 SearchQA/HotpotQA AHE 的修改请求外层 JSON 完整，但 Diagnosis.summary_markdown 恰为 30000 字符，内部序列化证据在第一条成功轨迹中间结束。编辑者读过 runtime/agent.py，却未看到完整失败执行详情，曾据此推断无需修改源码。该观察不证明修复后必然产生源码改动或提分。

## 根因与修复

当前 AHEDebugger 仍使用 json.dumps(... )[:limit]：rollouts 按 task ID 排序，debugger 报告和 overview 后追加。首条大轨迹可吞掉预算，后面的失败记录和总诊断丢失；task-debug 与 overview 输入也有相同的 JSON 边界破坏。

改为有结构的限长编码：字符串按转义后的长度裁剪并标注，集合为后续项分配空间；最外层标记 truncated，始终保持合法 JSON。最终摘要优先放 overview、逐题诊断和历史裁决，轨迹按失败优先排序。原始完整证据仍写入 ahe-evidence。极小预算可能只能容纳空对象或 JSON 标量，不承诺容纳有用证据。

没有简单增大字符预算，因为那仍不能保证后续证据可见。没有修改旧归档或重跑历史实验。

## 验证

使用现有 Conda base 环境、PYTHONPATH=src;.，运行诊断、Optimize 搜索与 AHE policy 相关测试，共 13 passed。旧 v1_mvp venv 的 uv trampoline 因权限问题无法启动，改用已有 Conda 环境完成验证。

回归覆盖巨大成功轨迹、失败详情保留、overview/逐题报告保留、失败优先、完整归档不变，以及小预算和中文/引号/换行转义后的合法 JSON。未执行真实模型或容器实验；不能声称已验证自动源码优化收益。

## 后续边界

摘要仍是有损证据，省略需显式可见；无运行异常不等于无核心策略优化空间。更大规模任务若需要完整失败轨迹检索，应独立实现按需读取，不能从此次限长修复推定已经具备。

## 真实模型复测

后续用户授权真实模型复测，记录在 [AHE复测报告](../../../../local_runs/20261125-ahe-evidence-rerun/README.md)。上文“未执行真实模型”指最初单测交付时的状态。

两项32题运行分别得到29974/29961字符的合法编辑摘要，总诊断和失败优先均保留；各9份debugger输入也完整可解析。SearchQA正式一轮实际修改并执行runtime/agent.py：Train Hard25/32→26/32，F1下降，Token增加；最终Test28/32，没有本轮原版Test配对或源码单独消融，因此不能声称稳定或仅由源码带来的收益。

HotpotQA编辑模型调用502失败，没有候选评分/最终Test，失败调用用量不完整；没有改写归档把它标成成功。另一次4题冒烟产生核心代码改动，但超软预算后在评分前停止。本轮结果证明证据交付与源码修改执行链路可用，不证明历史未改代码只有这一个原因。
