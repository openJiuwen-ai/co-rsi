---
id: B_20261113_1423_ace-reflection-grading
title: ACE 多轮反思重答与原题评分身份适配
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-13'
updated: '2026-11-13'
modules:
- src/corsi/adapters/benchmarks
- src/corsi/run
files:
- src/corsi/adapters/benchmarks/ace_reflection.py
- src/corsi/run/harness.py
- tests/adapters/benchmarks/ace_reflection/test_ace_reflection_grading.py
- tests/run/test_native_methods.py
- tests/integration/experiments/test_native_methods.py
designs: [D-20261112-1950-corsi-yaml-native-methods]
---

# ACE 多轮反思重答评分适配

## 现象与根因

真实SearchQA ACE第一批Train8题正常完成（Hard75%），下一轮attempt-0-reflection-1:train答题执行正常，首题评分报AdapterError: Grading task identity mismatch并停止。没有最终Sealed成绩，OPRO未启动。原失败记录在local_runs/20261113-searchqa-native-methods/ace/，不删除或改写。

A已有ACE算法在后续反思轮将反思文字添加到原题前，以派生public_input重算content_id；C既有答案评分器仅接受私有答案引用中的原始content_id，因而拒绝合法重答。此前C离线ACE设置max_reflection_rounds=1，遗漏多轮路径。A算法与评分协议本身不需要修改。

## 修复与不变量

仅C新增ACEReflectionBenchmark包装现有答案评分器，ACE演进Recipe自动装配；零演进基线和其他策略不变。准备时把原始Task映射保存为带完整性摘要的私有评分引用。原始输入要求公共内容与原题一致；派生输入只允许Train，必须是A的固定前缀+反思文本+原始完整题文，其他公共字段不得变化，content_id须匹配A实际JSON哈希编码（含Unicode转义），输出task_id/content_id/repetition须与真实执行一致。

通过校验后仅在局部评分视图恢复原题content_id/public_input，仍用同一私有答案和原评分协议；不改归档或执行输出身份，不向Worker暴露私有引用。Gate/Sealed不接受派生输入，改题、额外字段、错哈希、错输出身份、跨split和篡改私有引用均为fatal。现有执行状态、Token完整性及失败计分仍由原评分器检查。

## 回归证据与恢复

新增边界测试及六个正式评分器的一致性验证；原ACE公共入口改为3轮反思，2题各重答2次，4次派生请求均正常评分，并完成修改、选择、Sealed、配对及无新调用恢复，Worker请求仍无Gate/Sealed哨兵。首轮补齐了包装器对既有grader_id/failure_scores的委托；另修正一个单元夹具缺benchmark输入的问题。保留失败收据；最终通过证据及命令见C记录第65节。

旧实验冻结为原评分适配器并保留已失败评分事实，不能通过改写输入或回执伪装resume成功。修复后使用新目录ace-fixed，仍32/16/32、原Task模型/镜像/评分、同公共基线；保留旧ace失败成本，不重跑基线或GEPA。新队列继续ACE，通过核验后才运行OPRO。A/B、依赖及根.env均未改，未提交或推送。