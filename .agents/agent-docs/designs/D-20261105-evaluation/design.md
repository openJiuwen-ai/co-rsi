---
title: 三分评估与反馈隔离方案
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
type: D
id: D-20261105-evaluation
modules:
- evaluation
files:
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/evaluation/evaluation_records.py
- src/corsi/kernel/evaluation/managed.py
sources:
- id: D-20261105-1420-evaluation-engine
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 9fe9f7ed916e314f1ab8db7cd39c7d996f95d836
- id: D-20261109-1449-corsi-evaluation-recovery
  author: longyongliu
  author_email: longyongliu@huawei.com
  git_blob: a69f23ed44df7a1cabafded0cc7af7d84d4d57e6
- id: B_20261113_1423_ace-reflection-grading
  author: longyongliu
  author_email: longyongliu@huawei.com
  git_blob: 781509e191cc0aa412eacaf029bbba7fda9a342f
---

# 三分评估与反馈隔离方案

Benchmark 的当前接入职责、任务准备与评分绑定已由[Benchmark 接入设计](../D-20261105-benchmark-integration/design.md)承接。本文继续承载评估调度、恢复与报告的既有设计及历史方案；下文涉及退役数据来源的内容不作为当前 Benchmark 接入依据。

评估把同一快照在固定任务和评分条件下的表现变成可比较的成绩，并按用途控制反馈。Benchmark 拥有任务与判分协议，Target 执行公开任务，评估层负责阶段交接和报告。

[评估、逐题复用与反馈](../../specs/S-05-evaluation-engine.md) · [论文 Judge 裁决](../../specs/S-23-paper-refinement.md#3-裁决表) · [CANNBench 官方评分](../../specs/S-16-cannbench-grading.md)

## 代码入口

从仓库根目录定位本模块实现：

```text
.
├── src/corsi/substrate/evaluation/evaluator.py
├── src/corsi/substrate/evaluation/evaluation_records.py
└── src/corsi/kernel/evaluation/managed.py
```

## 任务准备与三分评估

准备过程固定数据来源、成员、顺序、分割及评分协议，将题面与判分资料分开。抽样、全量与固定包具有不同身份；固定包校验预期成员和摘要。QA 的上下文、答案规约和评分细则随基准适配器维护。SearchQA 的文本 EM/F1 与 SkillOpt Hard/F1 保持独立，HotpotQA 只按所选答案评分协议汇总。协议、任务成员、执行条件或 grader 变化时，保留为独立比较条件。Train 提供允许的逐题反馈，Gate 比较父子报告并向普通优化输入投影公开字段，Test 用于最终审计。独立基线或冻结迁移可以走 evaluate，Sealed-only 的真实分割保留为零 Train、零 Gate。 [评分契约](../../specs/S-05-evaluation-engine.md) · [Benchmark 注册](../../../../adapters/benchmarks/registry.py) · [相关设计](../D-20261105-benchmark-integration/design.md)

## 一道题从执行到分数

1. 评估层固定快照、任务、分割、重复序号、Target 和 grader 条件。受管执行取得候选物化视图和公开题面。
2. Target 返回输出、轨迹、用量或失败事实，评估层单独保存 execute 回执，将输出交给 Benchmark；Benchmark 根据私有答案或测量协议给出分数和公开反馈。
3. 可重试失败先核对旧执行结束状态，再按对应阶段恢复计数和延迟。grade 重试复用已保存的输出；execute 失败依可重试性决定是否重派。取消、预算、执行不确定和重试耗尽保留各自状态。
4. 汇总记录计划数、实际覆盖和失败计分，并保留完成性。Diagnose 与 Gate 消费各自的反馈投影。一次评分失败可以生成可解释的报告，只有满足适用的可比性与完成条件才用于准入。

[评估器](../../../../src/corsi/substrate/evaluation/evaluator.py) · [受管评估](../../../../src/corsi/kernel/evaluation/managed.py) · [单题恢复测试](../../../../tests/unit_tests/kernel/evaluation/test_evaluation_recovery.py)

## 结果复用、探测与成对比较

同一评估恢复时读取已保存的逐题记录或终态报告，身份冲突及时停止。内核对新生成和已归档的终态报告执行同一共享设施检查，使调用者在恢复后仍能识别已提交的设施故障。方法跨调用复用报告时另须核对快照、成员、评分条件和完成性。TrainProbe 测初筛所需的训练成绩；论文成对评测发生在父子 Gate 报告之后，比较结果交给 Gate，评分计入用量。单独保存 execute 回执多一个中间提交点，判分服务暂时失效时可减少重复推理。 [TrainProbe](../../../../src/corsi/kernel/evaluation/probe.py) · [论文场景](../D-20261112-paper-refinement/design.md)

验收时模拟首次 grade 失败和重启，核对 Target 执行次数、已存输出与恢复报告；改变 grader 或题目身份时检查复用边界，检查 Test 项是否流入训练输入。


## 行为契约与经验

- [三分评估引擎规约](../../specs/S-05-evaluation-engine.md)


## 反思输入与评分身份

ACE 的 Train 反思改变执行题面，却不改变原题评分含义。包装器先验证派生题面、输出身份和私有映射，仅在评分局部副本恢复原题；不改执行归档，不把私有答案交给 Worker，也不对 Validation/Test 放开派生。多轮才能暴露原题与派生身份的差异，单轮成功不足以证明包装正确，详见 [S-05](../../specs/S-05-evaluation-engine.md)。

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `D-20261105-1420-evaluation-engine` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `D-20261109-1449-corsi-evaluation-recovery` | longyongliu | longyongliu@huawei.com |
| `B_20261113_1423_ace-reflection-grading` | longyongliu | longyongliu@huawei.com |
