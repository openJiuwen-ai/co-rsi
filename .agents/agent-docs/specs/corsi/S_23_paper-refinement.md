---
id: S_23_paper-refinement
title: 论文优化与裁决规约
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
updated: '2026-11-24'
modules:
- examples/paper_refinement
- plugins/rsi-lab
- library/operators
- src/corsi/adapters/benchmarks/paper
- src/corsi/adapters/targets
files:
- examples/paper_refinement/recipe.yaml
- library/operators/filter/paper.py
- library/operators/filter/_paper_latex.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- library/operators/gate/paper.py
- src/corsi/adapters/targets/paper.py
- src/corsi/adapters/benchmarks/paper/benchmark.py
- src/corsi/adapters/benchmarks/paper/pairwise_evaluator.py
- src/corsi/adapters/benchmarks/paper/judge/decision.py
- tests/integration/pipelines/test_paper_recipe.py
- tests/library/operators/gate/test_paper_admission.py
designs:
- D-20261112-2041-paper-artifact-refinement
---

# 论文优化与裁决规约

论文优化在固定证据约束下比较父稿和候选。Filter 检验候选完整性。Judge 比较父稿和候选。Gate 根据报告判定候选是否满足晋升条件，框架提交正式接受结果。评估和正式提交的公共接口见 [S_05](S_05_evaluation-engine.md) 和 [S_21](S_21_orchestration.md)。

## 1. 输入、候选与完整性

官方 case-0 的根快照包含 `main.tex`、`sections/*.tex`、`refs.bib` 和 `evidence/**`。正文可写；文献库和冻结数字、引用与论断证据可读，且保持原字节。框架按 [Scope](S_03_surface-permissions.md) 核对实际改动。 `PaperSnapshotTarget` 从指定快照组装文稿，任务准备及私有评分输入由 `PaperJudgeBenchmark` 管理。

`PaperIntegrityGuard` 检查 Scope、引用、数字、图、结构、改动比例及 LaTeX 构建，保留具体失败阶段及原因。有硬失败时结束候选筛选，不为该候选发起正式 Judge；可继承问题仅按检查器的父稿对照规则处理。编译结果可复用，`chktex` 警告作为诊断。公共快照与 Diff 完整性见 [S_02](S_02_snapshot-management.md)。 [案例配方](../../../../examples/paper_refinement/recipe.yaml) · [L0 检查器](../../../../library/operators/filter/paper.py)

## 2. Judge 报告与交接

Train 用章节级 General 反馈；Gate 用同条件的父稿和候选正式 L1 报告。双量表为 General 与 Experiment Rigor，正式评分默认每份 5 次，综合分权重各半，保留有效性与离散标记。Gate 要求父稿与候选报告均完整，各自的 split 可为 `val` 或 `gate`，且必需评分字段 `l1_valid`、`l1_dispersion_flag`、`l1_composite` 均为有限数值。报告的 split、完整性或必需评分字段不满足上述要求时，Gate 报配置错误。

缺少成对评估端口、成对回执不是映射，或 `outcome` 不在支持集合内时，Gate 报配置错误（`OperatorConfigurationError`）。L1 通过且成对端口返回受支持的 `outcome=invalid` 时，Gate 记录 `abstain:invalid`。

`evaluation.pairwise` 绑定 `PaperPairwiseEvaluator`。默认 `skip_when_l1_rejects=true`；其 `l1_min_delta` 应与 `PaperPairedGate` 一致，默认 0。通过 L1 时，L2 对候选和本轮父稿去标识，以交换顺序的两次评判归一到同一对快照。裁判条件与文稿进入缓存身份，缓存和判分用量沿用 [S_05](S_05_evaluation-engine.md) 和 [S_06](S_06_call-metering.md)。 [双向比较](../../../../src/corsi/adapters/benchmarks/paper/pairwise_evaluator.py)

## 3. 裁决表

按表从上到下应用 L1 条件，再消费成对结果。默认要求候选综合分严格大于父稿；当前实现中给定非负 `l1_min_delta` 时比较式为 `candidate > parent - l1_min_delta`。 `accept_tie` 默认 false。

| 输入 | 本轮 L2 Judge | 晋升 | 归档原因码 |
| --- | --- | --- | --- |
| 父稿或候选 L1 无效 | 默认跳过 | 否，弃权 | `abstain:l1_invalid` |
| 候选 L1 标记离散 | 默认跳过 | 否，拒绝 | `reject:dispersion` |
| 候选综合分未过门槛 | 默认跳过 | 否，拒绝 | `reject:composite` |
| Gate 认为 L1 通过，成对端口报告已跳过 | 未调用 | 否，弃权 | `abstain:l2_skipped` |
| L1 通过，候选胜出 | 比较两种顺序 | 是 | `accept` |
| L1 通过，父稿胜出 | 比较两种顺序 | 否，拒绝 | `reject:parent_win` |
| L1 通过，位置冲突或无效比较 | 比较两种顺序 | 否，弃权 | `abstain:position_conflict` 或 `abstain:invalid` |
| L1 通过，平局 | 比较两种顺序 | 仅 `accept_tie=true` | `accept:tie` 或 `reject:tie` |

显式关闭跳过可执行 L2，但 Gate 仍优先执行 L1 裁决。跳过回执含 `outcome=skipped` 和 `skipped_because`；L2 阶段裁决的原因包含 `l2_reference=parent`，Gate 在原因码后附上父子分数、L2 结果和阈值事实。弃权表示无法可靠裁决，拒绝表示已触发明确规则。两者均不晋升。 [原因码实现](../../../../src/corsi/adapters/benchmarks/paper/judge/decision.py) · [Gate](../../../../library/operators/gate/paper.py)

## 4. 版本交付和验证入口

交付从报告中的 `selected_version` 读取框架提交的选中快照。归档也保留未接受的候选、尝试终态和裁决理由。RSI Lab 通过 [产物模板](../rsi-lab/S_01_artifact-recipes.md) 启动并导出该版本。验证入口包括 [论文闭环](../../../../tests/integration/pipelines/test_paper_recipe.py)、[Gate 原因码](../../../../tests/library/operators/gate/test_paper_admission.py) 和 [双向比较及缓存](../../../../tests/adapters/benchmarks/paper/judge/test_judge_pairwise.py)。

## 5. 候选差异与构建产物

候选源文件按 `snapshot_id` 从 `run/snapshots/` 读取。文件差异以该快照自身的 `parent_id` 为基线，与父快照同路径的文本比较。父快照可读而文件是新增时，以空文本为基线。根稿、父快照不可读或无法进行文本比较时，返回文件内容或相应状态，diff 为空。

PDF 构建键与 L0 编译缓存共用口径，由编译源树摘要、编译镜像摘要及主 TeX 文件确定。编译源树排除 `private/`。预览以所选快照定位 `<cache_dir>/build/<key>/result.json` 和主文件对应的 PDF。没有构建结果时可请求编译，完成后返回构建状态与诊断。缓存 PDF 生成的页图存放在运行目录的 `paper-preview/<key>/`。这些派生文件独立于正式的版本接受记录。 [构建实现](../../../../library/operators/filter/_paper_latex.py) · [产品预览接口](../rsi-lab/S_01_artifact-recipes.md#论文候选预览)
