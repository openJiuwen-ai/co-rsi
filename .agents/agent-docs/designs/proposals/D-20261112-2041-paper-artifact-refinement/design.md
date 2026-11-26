---
id: D-20261112-2041-paper-artifact-refinement
title: 论文文档优化场景落地方案
type: D
slug: paper-artifact-refinement
status: draft
stage: proposals
author: sun_yuqi
author_email: sunyuqi4@huawei.com
reviewers: []
created: '2026-11-12'
updated: '2026-11-24'
domain: core
modules:
- examples/paper_refinement
- library/operators
- src/corsi/adapters/benchmarks/paper
- src/corsi/adapters/targets
files:
- library/operators/optimize/paper.py
- library/operators/diagnose/paper.py
- library/operators/filter/paper.py
- library/operators/gate/paper.py
- src/corsi/adapters/benchmarks/paper/benchmark.py
- library/operators/filter/_paper_latex.py
- src/corsi/adapters/benchmarks/paper/evidence.py
- src/corsi/adapters/benchmarks/paper/judge/__init__.py
- src/corsi/adapters/benchmarks/paper/judge/client.py
- src/corsi/adapters/benchmarks/paper/judge/cache.py
- src/corsi/adapters/benchmarks/paper/judge/blind.py
- src/corsi/adapters/benchmarks/paper/judge/rubric.py
- src/corsi/adapters/benchmarks/paper/judge/pairwise.py
- src/corsi/adapters/benchmarks/paper/judge/decision.py
- src/corsi/adapters/benchmarks/paper/judge/prompts
- src/corsi/adapters/benchmarks/paper/judge/calibration
- examples/paper_refinement
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/kernel/runtime.py
- src/corsi/substrate/configuration.py
tags:
- paper
- judge
- pairwise
- scenario
scope: 在 CO-RSI v1_mvp 上新增冻结证据 LaTeX 论文优化场景（Worker、诊断、完整性门禁、Judge 子系统及其校准、Gate、计量）；核心只做加法扩展
related:
- D-20261105-1420-evaluation-engine
- D-20261105-1420-call-metering
- D-20261105-1420-kernel-runtime
- D-20261105-1420-basic-operators
- D-20261105-1541-recipe-assembly
---

# 论文文档优化场景落地方案

论文文档优化以冻结证据为约束，对已有 LaTeX 论文提出局部修改。确定性检查核对文件、编译和证据一致性。Judge 比较父稿和候选。Gate 根据报告判定候选是否满足晋升条件，框架提交正式接受结果。 [官方案例](../../../../../examples/paper_refinement/README.md) · [案例配方](../../../../../examples/paper_refinement/recipe.yaml)

[论文优化与裁决规约](../../../specs/corsi/S_23_paper-refinement.md) · [L1/L2 原因码](../../../specs/corsi/S_23_paper-refinement.md#3-裁决表)

## 论文输入与候选

case-0 的 main.tex、sections/*.tex、refs.bib 和 evidence/ 进入根快照。正文可改，参考文献和证据可见且只读。Target 从版本快照读取论文，Benchmark 准备章节 Train 任务及论文级 Gate 任务。修改以有范围的局部 patch 交付，底座保存实际 Diff 和完整候选。

## 六阶段论文迭代

| 阶段 | 案例中的执行 |
| --- | --- |
| Select | greedy_best 从已接受版本取父稿。 |
| Rollout | 取章节任务，取得 L0 告警和章节质量反馈。 |
| Diagnose | PaperReviewDiagnoser 将弱项与证据关联到具体文件和可验收的修改建议，坏格式输出按配置重采样。 |
| Optimize | PaperSectionMutator 给定位章节生成局部修改，限制操作和改动量，图像及样式文件不展开到诊断提示。 |
| Filter | PaperIntegrityGuard 对真实候选作 L0 检查，核验路径、编译、引用、数字和结构。 |
| Gate | PaperPairedGate 依据 L1 父子分数与 L2 比较裁决。归档保存候选、拒绝原因及接受终态。 |

[诊断](../../../../../library/operators/diagnose/paper.py) · [编辑](../../../../../library/operators/optimize/paper.py) · [初筛](../../../../../library/operators/filter/paper.py) · [准入](../../../../../library/operators/gate/paper.py)

## 双量表、双向盲评与准入

**L1 双量表筛选。** Judge 用 General 和 Experiment Rigor 评估各版论文。默认正式评分每份量表采样 5 次，汇总维度分数及离散标记，两份量表各占综合分的一半。Train 使用章节级单次 General 反馈。裁判条件进入缓存身份，可用 `CORSI_JUDGE_MODEL` 等环境配置独立裁判。Gate 用同条件的父子报告核对有效性、候选离散度和综合分门槛。评分无效时记录 `abstain:l1_invalid`，候选离散或综合分未达门槛时分别记录 `reject:dispersion`、`reject:composite`。这些情况均跳过 L2。

**L2 双向盲评裁决。** 配置成对端口且 L1 通过后，Judge 对父稿和候选去标识、交换呈现顺序做两次比较，再映射回版本。双向盲评判断裁判更偏好哪一稿。候选胜出时接受，父稿胜出时记录 `reject:parent_win`，平局按 `accept_tie` 决定。双向比较发生位置冲突或输出无效时，分别记录 `abstain:position_conflict`、`abstain:invalid`。弃权表示裁判无法可靠选择，也会阻止晋升。评分与比较的缓存及用量归评估维护，Gate 消费裁判报告并记录裁决。 [Benchmark](../../../../../src/corsi/adapters/benchmarks/paper/benchmark.py) · [成对评估](../../../../../src/corsi/adapters/benchmarks/paper/pairwise_evaluator.py) · [裁决](../../../../../src/corsi/adapters/benchmarks/paper/judge/decision.py) · [评估设计](../D-20261105-1420-evaluation-engine/design.md)

验收以 case-0 为输入，检查越权或编译失败候选在 L0 停止，L1 未通过时跳过 L2，并核对双向冲突、无效比较和父稿胜出的归档原因各自准确。交付从归档读取 selected_version 和初始、候选快照，可按版本对比文件；产品模板如何生成与启动由 RSI Lab 主设计维护。 [集成测试](../../../../../tests/integration/pipelines/test_paper_recipe.py) · [产品入口](../D-20261123-1634-rsi-lab-module/design.md)

## 候选差异与 PDF 来源

论文预览以归档快照 ID 定位某一版源文件。快照自带 `parent_id`，逐文件的 TeX 差异比较这两个快照中的同一路径。父稿缺失时仍可读取候选文件；页面只在能确定父稿时提供逐行差异。被拒绝的候选也可比较。

PDF 以实际参与编译的源文件树、编译镜像摘要和主文件定位构建。这样同一快照可以复用完整性检查生成的构建，也可在缓存缺失时独立编译。不同候选即使共用一个输出目录，预览仍用各自的快照求构建键。PDF、页面图片和失败诊断是从构建派生的结果，论文晋升仍由正式裁决和接受记录决定。 [论文预览产物规约](../../../specs/corsi/S_23_paper-refinement.md#5-候选差异与构建产物) · [产品查看入口](../D-20261123-1634-rsi-lab-module/design.md#查看论文候选的-tex-差异和-pdf)

## 历史决定与评审

原方案正文和评审记录见下方折叠区。



<details>
<summary>原方案正文、取舍与历次评审</summary>

## 1. 设计定位与阅读说明

本文把场景总体设计（工作区文档《论文文档优化设计文档》，下称《场景设计》，尚未入库）落到 CO-RSI v1_mvp 的当前代码上，回答四件事：

1. 每个六步算子由哪个新类实现、挂在哪个已有接口上；
2. 评测用的 Judge 子系统怎样设计：L1 单版本双量表、L2 双向盲测、盲化、缓存、计量、判定规则和校准协议；
3. 当前核心缺什么、以“只加不改”的方式怎样补；
4. 怎样验证既有功能不受影响。

Judge 子系统与场景算子在本文中一并设计，是本次新增内容的一部分。设计期间为验证 Judge 方案写了原型并用真实模型做了小样本试跑（§2.1 E1–E6）；原型代码在实施时直接迁入 `library/specialized/paper_artifact/judge/`（I-04），本文所写规则是迁入后的目标行为。

《场景设计》负责场景目标、标杆选型和横向对比协议；本文写在 CO-RSI 内的实现方案和 Judge 设计。阅读顺序建议：§2.1 已核实事实与设计输入 → §4 关键决策 → §5.11 Gate 规则、L2 方案与 Judge 子系统 → §6 实施项 → §8 验证。

本文是开发前方案。实际实施、测试结果和偏差记录到后续 feature 归档，不回填本文。

## 2. 背景、目标与范围

### 2.1 背景与问题

**已核实事实**（2026-11-12，服务器仓库 `co-rsi-architecture` 分支，HEAD `5c591401`）：

| # | 事实 | 位置 |
| --- | --- | --- |
| F1 | `BenchmarkAdapter.grade(task, output, *, timeout)` 一次只看到一个输出，无法直接做 parent / candidate 成对比较 | `src/corsi/substrate/evaluator.py:78` |
| F2 | `gate_feedback` 只向 Gate 暴露 metrics 和逐项 `task_id / repetition / status / scores`，私有输出与评分诊断不可见 | `evaluator.py:144` |
| F3 | Evaluator 只在 `stage == "execute"` 时把 `token_usage` 记入 meter（purpose `target_usage`）；grade 阶段的用量不计量 | `evaluator.py:587` |
| F4 | `grading_usage` 是 meter 的合法 purpose，但仓库内没有任何写入点；现有 benchmark 的 grade 均不返回 `token_usage` | `src/corsi/substrate/llm_meter.py:27` |
| F5 | runtime 只给 mutate / diagnose 阶段注入模型（purpose `worker_usage`）；guardrail、gate 无模型 | `src/corsi/kernel/runtime.py:942` `_model_configuration` |
| F6 | `_gate_candidate` 每个 attempt 重新评测 parent 的 gate split，再评测 child，校验条件一致后调用 `gate.decide(gate_feedback(child), gate_feedback(parent), ctx)`；没有成对评测钩子 | `runtime.py:750` |
| F7 | `Decision` 只有 `accepted: bool` 与 `reason` | `src/corsi/frozen/models.py` |
| F8 | recipe 配置拒绝未知字段 | `src/corsi/substrate/configuration.py:18` |
| F9 | recipe 中算子既可用 `use:`（查注册表），也可直接写 `module` / `name` | `src/corsi/kernel/recipe.py:139` `_operator_reference` |
| F10 | `builtin_registry()` 的条目列表被测试精确断言；`cannbench_registry()` 的 generic 数量被断言为 37 | `tests/kernel/test_registry.py:19`、`:93` |
| F11 | 专用场景通过独立目录注册表扩展，不改 `builtin_registry()` | `library/specialized/cannbench/__init__.py` |
| F12 | `LLMPatchMutator` 提供 `prepare / extend_input / validate_operations / prompt / mutate` 钩子；单次 LLM 调用返回 replace / write / delete 操作，`replace` 要求 `old_text` 恰好匹配一次，已处理 `finish_reason == "length"` | `library/mutate/llm_patch_mutator.py:144` |
| F13 | `DiagnosisReport(parent_snapshot_id, summary_markdown, findings)`，`DiagnosticFinding` 含 observation、hypothesis、task_ids、paths、components、insufficient_evidence | `src/corsi/frozen/models.py` |
| F14 | 现有 recipe 的 worker 只是模型客户端（`corsi.substrate.model_client.AgentCoreClient`），`max_tokens` 示例为 4096 | `scenarios/algotune_convolution/recipe.yaml` |
| F15 | `tests/` 下约 136 个测试文件；服务器有 docker，无 `.venv` | 服务器实测 |

**L1 上游口径**（2026-11-11 核对 [openJiuwen-ai/agent-core](https://github.com/openJiuwen-ai/agent-core)（Apache-2.0）`openjiuwen/rsi/artifact_rsi/paper_opt/auto_research/modules/paper_scoring/`，commit `56b7227799a7dcb591694c472073c38ea2b44f8a`）：

| # | 事实 | 位置 |
| --- | --- | --- |
| U1 | 每维 1–10 整数分，附锚点说明 | `schemas.py` `RubricDimensionScore`；`prompts/rubric.md`、`experiment_rigor.md` |
| U2 | 两张量表各独立采样 5 次，`temperature=0.1` | `schemas.py` `PaperScoringSettings`；`scorer.py` |
| U3 | 逐维计算：维度分 = 5 次均值；`Range = max − min`；`MAD = median(\|xᵢ − mean\|)`（中心为均值）；`Range ≥ 3` 或 `MAD ≥ 1.0` 记 `flagged_dispersion` | `aggregation.py` `aggregate_dimension` |
| U4 | 权重：General 0.30 / 0.20 / 0.25 / 0.25；Experiment 0.20 / 0.20 / 0.20 / 0.15 / 0.15 / 0.10；综合分 0.50 / 0.50 | `schemas.py` |
| U5 | 输出不符合 schema 时把错误回填到 prompt 重试，最多 3 次 | `llm.py` `StructuredCompleter.complete` |
| U6 | 离散度只标记、不拒绝；“离散度超限不晋升”是 02 文档在 Gate 层增加的规则 | `aggregation.py` `dispersion_flags` |

**设计输入：Judge 原型试跑观察**（2026-11-11；本设计 Judge 原型，`DeepSeek-V4.1-Flash-1017`；数据为 AI Scientist `review_iclr_bench` 的 ICLR 2022 论文：L1 10 篇（5 录用 / 5 拒稿），L2 10 对同文 + 10 对跨文；全部完成，0 invalid。样本小，只作方向性依据，不冻结阈值）：

| # | 观察 | 对设计的影响 |
| --- | --- | --- |
| E1 | 候选 Judge 是推理模型，网关上无法关闭推理；`max_tokens=8000` 时推理耗尽预算、正文为空。`32000` 下 L1 单样本输出中位数 6.9K、最大 18.5K；L2 跨文单次最大 21.2K | D-11：输出上限 32000，截断判 invalid |
| E2 | 单 key 限流：16 并发大量 HTTP 429；2 并发、退避 15 s 稳定 | §5.11 Judge 运行约束：默认并发 2 |
| E3 | `T=0.1` 下 5 次采样逐维平均极差约 0.9，10 篇中 1 篇触发离散度标记 | 离散度门禁有效；阈值仍需更大样本测误拒率（D-09） |
| E4 | 一份 L1 报告 10 次调用，约 17 万输入 + 7 万输出 token，2 并发约 15 分钟；一次 L2 比较 2 次调用，约 8 万输入 token，输出 1K–31K | train 只跑轻量 L1；依赖缓存避免重复计费（A4、D-12） |
| E5 | 同文对照 10 对中 9 对 tie、1 对 position_conflict，无单槽位偏好；跨文对照里 Judge 未跟长度走 | 双向换位与“不偏好长度”提示有效（D-10） |
| E6 | L1 composite 区分录用 / 拒稿 AUC 0.60，低于长度基线 0.72；L2 跨文一致率 0.4 | ICLR 只作弱参照；主校准集为人工版本对（D-14、Q-04、Q-06） |

**问题**：CO-RSI 目前没有论文场景。直接接入有四处缺口：

- 没有能评论文的 Judge：需要 L1 / L2 评分、盲化、缓存、计量和校准协议（本文 §5.11 Judge 子系统）；
- L2 成对评测没有挂点（F1、F6）；
- Judge 的 token 不会被计量（F3、F4）；
- Gate 的 abstain / retry 无法用 `Decision` 表达（F7）。

### 2.2 目标与关键场景

| 场景 / 触发条件 | 当前行为 | 目标行为 / 可观察变化 |
| --- | --- | --- |
| 以 LaTeX 论文目录为 target 运行 recipe | 不支持 | `scenarios/paper_artifact_refinement/recipe.yaml` 可 `run`，产生快照谱系与归档 |
| Mutate 修改论文 | 只有通用 patch | `PaperSectionMutator` 只改诊断定位章节及联动段落，越权或空 patch 记为 mutation failure |
| 候选编译失败、数字或引用不在白名单 | 无 | Guardrail 拒绝，候选不进入 Judge |
| Gate split 评测 | 无论文评分 | L1 composite、离散度标记、L2 结果编码为 scores，Gate 依 §5.11 规则判定 |
| Judge 调用用量 | 不计量 | grade 阶段返回的 `token_usage` 记为 `grading_usage`，未知记 `unknown` |
| 同一论文自己比自己（L2） | 无 | 双向换位后归一化为 `tie` 或 `position_conflict`，不产生稳定单边胜者 |
| Judge 输出不可解析、截断或超时 | 无 | 有界重试后记 `invalid`，Gate 判 `abstain:invalid`，不从自由文本猜胜者 |
| Judge 校准 | 无 | `judge/calibration/` 脚本从 manifest 重跑出 AUC、一致率、位置偏差与长度基线，结果不依赖手工改表 |
| 既有 recipe 与测试 | — | 行为与结果不变；既有测试不修改即通过 |

### 2.3 本次范围与非目标

- **本次包含**：
  - 论文场景的六步算子、benchmark 适配器、LaTeX 编译与完整性检查、自建 fixture、recipe；
  - Judge 子系统 `library/specialized/paper_artifact/judge/`（§5.11）：
    - L1 单版本双量表评分（沿用上游 `paper_scoring` 的 prompt、尺度、权重与聚合公式）；
    - L2 双向匿名成对裁判与五类结果归一化；
    - 盲化、内容寻址缓存、逐调用计量；
    - 纯函数判定规则（供 `PaperPairedGate` 调用）；
    - 校准脚本与 ICLR 内部校准协议；
  - 核心的两处加法扩展：grade 阶段计量；可选的成对评测钩子（成对评测方案）。
- **本次不包含**：
  - Agent Worker（miniagent / JiuwenSwarm）接入；
  - 引用检索；
  - “诊断缺陷是否已缓解”（`mitigated`）判定；
  - 第三次裁判；
  - L1 图片输入（首版只传正文文本）；
  - 人工标注版本对的标注工作本身（Q-06；本文只定义格式与指标）；
  - FlashRSI / RSIHub 原生适配（按《场景设计》§11 另行实施）；
  - 修改既有算子、既有 recipe 或既有测试。

### 2.4 术语与上下文

| 术语 | 含义 |
| --- | --- |
| L0 | 确定性完整性检查：surface、编译、引用、数字、图表、结构 |
| L1 | 单版本双量表 rubric：General + Experiment Rigor，`T=0.1` 采样 5 次，逐维 MAD / Range |
| L2 | parent / candidate 匿名双向成对裁判，五类结果 `candidate_win / parent_win / tie / position_conflict / invalid` |
| 锚点比较方案 | L2 在 benchmark 内与固定锚点（初始稿）比较；不改核心 |
| 成对评测方案 | 核心新增可选成对评测钩子，L2 直接比较 parent / candidate |
| 锚点 | 任务包中冻结的初始论文版本，内容哈希固定 |
| forward / reverse | L2 的两次调用：forward 为 A=X、B=Y，reverse 为 A=Y、B=X；X / Y 是匿名槽位，哪个是 parent 由隐藏 `assignment` 决定 |
| 盲化 | 送入 Judge 前移除可识别版本、来源或录用结果的文本（§5.11 盲化规则） |
| `conditions_id` | Judge 运行条件（模型、解码参数、prompt 哈希、rubric、设置）的稳定哈希；不同条件下的报告不可比较 |
| 同文探针 / 跨文探针 | 校准用 L2 对：同一篇论文与自身比较（期望 tie）；录用论文与拒稿论文比较（粗略方向检查） |
| 长度基线 | “总是判更长的一方更好”所达到的指标，与 Judge 指标并列报告 |

## 3. 设计约束、假设与待决问题

**已确认约束与依赖**

- **只加不改**（用户 2026-11-12 确认）：
  - 可以在既有文件中新增代码，但不改变任何既有分支的行为；
  - 既有测试不修改即全部通过（验证见 PAPER-V15）。
- 不改 `builtin_registry()`（F10）。论文算子在 recipe 中用 `module` / `name` 引用（F9）；另提供 `paper_artifact_registry()` 供 `use:` 写法，仿照 F11。
- Judge 子系统随本设计新增，可自由调整；实施时以设计原型为起点迁入，按 §5.11 要求修正原型中的 B1–B4，并按 CO-RSI 计量口径输出 `token_usage`。
- Judge 只依赖 Python 标准库与 OpenAI 兼容 `/chat/completions`，不引入新三方依赖。
- ICLR `review_iclr_bench` 论文逐篇许可证不一，只用于内部 Judge 校准，不进公开 benchmark、不再分发。
- Gate 只做纯判定，不调用模型（《场景设计》D-04、F5）。
- 冻结证据：实验数字、图表数据和引用白名单只读（《场景设计》D-02）。
- L1 否决采用折中方案（用户 2026-11-12 确认）：
  - 新增参数 `l1_min_delta`，默认 0，等价于 02 文档的 “Composite > Parent”；
  - 校准数据证明 L1 噪声大于默认值之后，才允许调大。

**关键假设**

| 假设 | 核实方式 | 不成立时的影响 |
| --- | --- | --- |
| A1：Guardrail 可在进程内调用 docker 编译 LaTeX，且在 `stage_timeout` 内完成 | P1 用 case-0 实测编译耗时 | 改为 benchmark 内编译，或调大 stage 超时 |
| A2：grade 返回 `token_usage` 时，按 execute 阶段同样的结构记录不会破坏恢复语义 | P0 读 `evaluator.py` 恢复路径并补单测 | 计量改由 Judge 自写 sidecar 文件，事后汇总 |
| A3：单次 LLM 调用的 patch 足以完成章节级修订 | case-0 冒烟时统计 replace 匹配失败率 | 升级为 `agentic_mutator` 或 Agent Worker（R-01） |
| A4：每个 attempt 重评 parent gate（F6）时，Judge 缓存按内容哈希命中，不重复计费 | 单测：同一快照两次 grade 只发生一次真实调用 | 成本翻倍，需要核心提供 parent 报告复用 |

**待决问题**

| ID | 问题 | 责任方 | 影响 |
| --- | --- | --- | --- |
| Q-01 | 成对评测方案 的成对评测钩子是否由核心负责人接受 | 核心框架负责人评审 | 未接受前只交付锚点比较方案。锚点比较方案 比较对象是锚点而非 parent，报告必须标注 |
| Q-02 | 首批公开论文与许可证 | 场景负责人 | 首版只用自建 case-0；ICLR 数据仅内部校准 |
| Q-04 | Judge 模型与 L1 在 Gate 中的作用 | 校准后冻结 | 未冻结前不出正式横向结论。E6 显示 L1 在 ICLR 上区分力低于长度基线；需在人工版本对上复核，并对比至少一个其他 Judge 模型 |
| Q-06 | 人工标注版本对由谁标注 | 场景负责人协调 | 影响 PAPER-V05 的真实数据验证与 `l1_min_delta` 是否放宽 |
| Q-07 | 仓库 Git 身份未配置，本文 `author` 暂空 | 文档作者 | 仅影响元数据 |

## 4. 总体方案与设计取舍

### 4.1 方案概览

论文目录作为 target 被快照。主链路如下：

1. `PaperReviewDiagnoser` 依据 Train 反馈生成带定位与验收条件的编辑计划；
2. `PaperSectionMutator` 一次 LLM 调用产出 patch；
3. `PaperIntegrityGuard` 做 L0 硬检查；
4. Evaluator 调用 `PaperJudgeBenchmark` 对 gate split 做 L1（锚点比较方案 下另做与锚点的 L2）；
5. `PaperPairedGate` 依据 scores 判定。

成对评测方案 启用后，runtime 在 gate 评测之后额外调用 `PairwiseEvaluator`，比较 parent / candidate，并把报告交给 Gate。

```mermaid
flowchart LR
    Sel[GreedyBest 复用] --> Ro[FullOrRandomSampler 复用]
    Ro --> Dg[PaperReviewDiagnoser 新增]
    Dg --> Mu[PaperSectionMutator 新增<br/>继承 LLMPatchMutator]
    Mu --> Gd[PaperIntegrityGuard 新增<br/>L0 + docker 编译]
    Gd --> Ev[Evaluator 复用<br/>+ grading_usage 加法分支]
    Ev --> Bm[PaperJudgeBenchmark 新增<br/>L1，锚点比较方案 含锚点 L2]
    Bm --> Gt[PaperPairedGate 新增]
    Ev -. 成对评测方案，可选 .-> Pw[PairwiseEvaluator 新增端口<br/>parent vs candidate L2]
    Pw -. 报告 .-> Gt
    Gt --> Ar[Archive 复用]
    Bm -. token_usage .-> Mt[LLMMeter grading_usage]
    Pw -. token_usage .-> Mt
```

实线是现有六步控制流；虚线是本次新增、按配置启用的数据流。

### 4.2 关键决策

#### D-01 首版 Worker 为 PaperSectionMutator，不接入 Agent Worker

- **选择与依据**：
  - recipe 的 `worker` 只是模型客户端（F14）；
  - `LLMPatchMutator` 已提供单次调用、patch 解析与长度截断处理（F12）；
  - 继承它只需覆盖 prompt 输入范围和操作校验。
- **代价与成立条件**：
  - 所有可见文件整段进 prompt，长论文上下文大；所以只放目标章节和联动段落；
  - 依赖假设 A3。
- **实现体现**：§5.2 `PaperSectionMutator`；验证 PAPER-V01、V02、V19。
- **相关候选**：R-01。

#### D-02 参考 AI Scientist 机制自写 pipeline，不引入其代码

- **选择与依据**：用户 2026-11-11 确认。只吸收以下机制，全部为自写代码：
  - 分章节写作指引（`section_guides`）；
  - 常见错误清单，改写为确定性检查；
  - `chktex` / `pdflatex` 编译修复反馈。
- **代价**：首版没有引用检索；自我反思重写只作为消融开关，默认关闭。
- **实现体现**：`latex.py`、`guardrail.py`、`mutator.py` 中的 `section_guides`。

#### D-03 Judge 以 BenchmarkAdapter 形式接入，L2 先锚点比较方案 后成对评测方案

- **选择与依据**：grade 只看单输出（F1）。
  - L1 天然是单版本评分，直接放进 grade；
  - L2 在不改核心时只能与 benchmark 自带的锚点比较（锚点比较方案）；
  - 真正的 parent / candidate 比较需要核心钩子（成对评测方案）。
- **代价与成立条件**：
  - 锚点比较方案 的 L2 回答的是“候选是否优于初始稿”，不是“是否优于父版本”。多轮后父版本已优于锚点，L2 对后续改进不敏感；
  - 报告与 Gate 理由必须标注 `l2_reference=anchor`；
  - 成对评测方案 依赖 Q-01。
- **实现体现**：§5.2 `PaperJudgeBenchmark`、`PairwiseEvaluator`；§5.11 L2 方案；验证 PAPER-V05、V06、V18。
- **相关候选**：R-02。

#### D-04 Gate 结果映射到 `Decision(bool, reason)`

- **选择与依据**：`Decision` 只有布尔值（F7）。规则是 abstain / retry 一律 `accepted=False`，`reason` 以 `abstain:` 或 `retry:` 前缀区分。
- **代价**：核心不会自动对 `position_conflict` 重试；重试只能通过下一 attempt 自然发生。
- **实现体现**：§5.11 判定顺序。

#### D-05 L1 否决采用 `l1_min_delta`，默认 0

- **选择与依据**：用户 2026-11-12 确认折中方案。
  - 默认值与 02 文档的 “Composite > Parent” 等价，不放宽；
  - 参数存在的原因：试跑显示 5 次采样逐维平均极差约 0.9，L1 噪声可能否决真实改进。
- **成立条件**：只有在人工标注版本对上测得误拒率之后，才允许调大（Q-06）。

#### D-06 核心只做加法扩展

- **选择与依据**：用户 2026-11-12 确认。核心只做以下三处新增：
  1. `evaluator.py`：在 execute 计量分支之后新增 grade 阶段分支，`stage == "grade"` 且结果带 `token_usage` 时记 `grading_usage`；现有 benchmark 不返回该字段（F4），行为不变。
  2. `configuration.py`：新增可选字段 `evaluation.pairwise`，缺省为 `None`；缺省时 normalize 结果与现在逐字节一致，不进入 `conditions` 哈希。
  3. `runtime.py`：`_gate_candidate` 中仅当 `pairwise` 已配置时，执行新增分支；未配置时代码路径与现在相同。
- **不做**：不改 `builtin_registry()`（F10）、`Decision`、`GateOperator.decide` 签名、`BenchmarkAdapter` 接口。

#### D-07 证据作为 target 内只读可观察文件

- **选择与依据**：Mutator 只能读 target 快照内容，所以 `evidence/` 放在 target 根下，surface 设为 `observable`。
- **偏离**：《场景设计》§6.2 把 evidence 放在候选目录之外；此处改为同目录只读。快照哈希包含 evidence，但 surface guard 保证其不变，因此不影响候选身份比较。
- **私有资产**：`private/`（gate / sealed rubric、canary）不进 target，由 benchmark 配置路径读取。

#### D-08 编译在固定 docker 镜像中执行，按快照哈希缓存

- **选择与依据**：编译结果必须可复现（《场景设计》§17）。
- **实现**：
  - 自建最小镜像 `paper-tex:min`（TeX Live 子集、`chktex`），关闭 shell escape，`--network none`；
  - 编译结果以“源文件内容哈希 + 镜像摘要”为键缓存，Guardrail 与 benchmark 共用，避免重复编译。

#### D-09 L1 原样沿用上游 `paper_scoring` 口径，作为初始默认值

- **选择与依据**：02 文档的双量表、`T=0.1` 五次采样、`MAD<1.0`、`Range<3` 已与上游源码核对一致（U1–U6）。prompt 原文、1–10 整数分、权重与聚合公式全部照搬，保证 L1 结果能与上游 paper_opt 对照。
- **调用层差异**：复用本场景的 OpenAI 兼容客户端、缓存与计量；首版不传图片。
- **代价与成立条件**：
  - 这些数字是上游流水线的设定，未在冻结证据修订场景、也未在当前候选 Judge 上校准；E3 只说明离散度门禁不会形同虚设；
  - Experiment Rigor 中 `design_and_controls`、`measurement_and_statistics` 由实验本身决定，冻结证据下 Worker 改不动，会稀释可优化信号。校准时单独观察这两维对 parent / candidate 是否有区分度；
  - 校准（§5.11 校准协议）完成后冻结或调整，调整须进入 `conditions_id`。
- **实现体现**：§5.11 L1 评分规则；验证 PAPER-V22、V23。

#### D-10 L2 双向换位，`T=0`，每方向 1 次，五类结果，冲突不平均

- **选择与依据**：
  - 换位一致性本身就是稳定性度量；再按 L1 的方式每方向采样 5 次，会让每次 Gate 至少 10 次 Judge 调用；
  - 两次结论不一致时记 `position_conflict`，不平均成分数，冲突率作为必须报告的指标（E5 显示同文对照只有 1/10 冲突）；
  - 7 个维度逐项 A / B / tie，再给总胜者，便于逐维统计。
- **代价**：每次比较固定 2 次调用；无第三次裁判，冲突只能 abstain。
- **实现体现**：§5.11 L2 成对裁判；验证 PAPER-V06、V24。
- **相关候选**：R-07。

#### D-11 严格结构化输出；输出上限 32000；截断判 invalid

- **选择与依据**：
  - L2 回复必须整体是一个 JSON 对象（可包在一个 ```` ```json ```` 围栏里），字段与维度集合完全匹配，否则 `invalid`；不从自由文本里找胜者；
  - L1 沿用上游 `extract_json_payload`（围栏或首个 JSON 值），再逐维校验 1–10 整数与非空理由；
  - E1：推理模型会先占用大量输出 token，上限统一取 32000；`finish_reason=length` 时记 invalid 但计入已计费 token，且不追加 repair 提示（追加也修不好预算截断）。
- **实现体现**：`client.JudgeTruncated`；§5.11 重试语义；验证 PAPER-V07、V25、V28。
- **相关候选**：R-08。

#### D-12 Judge 缓存按内容寻址，只缓存成功调用

- **选择与依据**：
  - runtime 每个 attempt 都会重评 parent（F6）；进程也可能中断。缓存键覆盖所有影响结果的输入，命中即不重复计费；
  - 只缓存 `status == "ok"` 的调用，这样网关故障期间失败的调用在续跑时能重新尝试；
  - L1 按样本序号分别缓存，5 次采样可以部分续跑。
- **代价**：换模型、改 prompt、改解码参数都会整体 cache miss，这是预期行为。
- **实现体现**：`cache.JudgeCache`、`cache.pairwise_key`、`cache.rubric_key`；验证 PAPER-V09、V26。

#### D-13 token 计量：未知记 `unknown`，已知部分不丢

- **选择与依据**：横向成本比较需要真实 token。provider 未返回的计数记 `unknown`，不用 0 冒充；一次调用有多次尝试时，已知部分照常累加，另外统计未知尝试次数。
- **原型偏差**：原型里一次未知会把整次调用合计置为 `unknown`，导致 429 重试后成功的真实 token 丢失（B1），迁入时按本条修正。
- **实现体现**：§5.5 `Usage`；§5.11 计量规则；验证 PAPER-V17。

#### D-14 校准协议：ICLR 只作弱参照，人工版本对为主校准集

- **选择与依据**：
  - ICLR 标签是不同论文之间的录用结论，不是同一论文两个版本的优劣；正文是 PDF 转文本，图表丢失；论文可能在 Judge 预训练数据里。所以只用于 L1 区分力与 L2 偏差探针；
  - 录用论文是署名 camera-ready、拒稿是匿名投稿，不处理会直接泄漏标签（“Anonymous authors” 出现在 314/316 篇拒稿、0/184 篇录用；致谢出现在 141/184 篇录用、28/316 篇拒稿）。因此校准必须开 ICLR 盲化；
  - “总是选更长的一篇”在跨文探针上就能达到 72% 方向一致，所以所有方向性指标必须与长度基线并列，由脚本输出（B3）；
  - Gate 阈值与 Judge 冻结以人工版本对（明显改进、明显退化、等价改写、位置诱导、事实损坏）为准（Q-06）。
- **实现体现**：§5.11 校准协议；`judge/calibration/`；验证 PAPER-V27。
- **相关候选**：R-10。

### 4.3 替代方案与排除理由

| 候选 / 关联决策 | 候选目的与关键差异 | 拒绝或暂缓原因 | 重新评估条件 |
| --- | --- | --- | --- |
| R-01 / D-01 miniagent / JiuwenSwarm Agent Worker | 多轮工具调用编辑文件 | 首版不需要，接入面大，且与 Harness 场景边界重叠；《场景设计》Q-03 | A3 不成立：replace 匹配失败率高，或章节修订需多步 |
| R-02 / D-03 直接首版做成对评测方案 | L2 一开始就比较 parent / candidate | 依赖核心负责人评审 Q-01 | Q-01 通过即并入 P3 |
| R-03 / D-03 在 `GateOperator.decide` 内调用 Judge | 不改 runtime | 违反 Gate 纯判定边界，且 Gate 无模型（F5） | 核心契约正式改变 |
| R-04 / D-02 import AI Scientist 的 `perform_writeup` | 直接复用写作链路 | 用户明确否决；其输入是从零写作，与冻结证据修订不同 | 不重新评估 |
| R-05 / D-06 把论文算子加入 `builtin_registry()` | 统一 `use:` 名称 | 破坏 `test_registry.py` 精确断言（F10），违反只加不改 | 核心负责人同意更新注册表断言 |
| R-06 / D-05 L1 否决改为“下降超过 δ”且 δ>0 | 容忍噪声 | 未经校准数据支持就放宽 02 规则 | Q-06 校准完成 |
| R-07 / D-10 L2 也用 `T=0.1` 每方向 5 次并取多数 | 降低单次随机性 | 每次 Gate 至少 10 次调用（E4 成本）；稳定性已由换位一致性衡量 | 校准显示 `T=0` 下冲突率过高 |
| R-08 / D-11 从自由文本中用正则提取胜者 | 提高解析成功率 | 结果歧义且不可审计；E1–E6 中 0 invalid，不需要 | 换用不支持 JSON 输出的 Judge |
| R-09 / D-09 只用 L2、不用 L1 | 省掉 L1 的主要开销 | 失去 Train 反馈的问题定位与绝对指标，也偏离 02 的“综合分提升”条件 | Q-04 校准显示 L1 无区分度 |
| R-10 / D-14 以 ICLR 录用标签直接冻结阈值 | 数据现成、样本大 | 跨论文标签、PDF 文本、污染与标签泄漏风险，不能代表版本对 | 不重新评估 |

## 5. 详细设计

### 5.1 模块责任与关键不变量

| 模块 | 责任 | 不承担 |
| --- | --- | --- |
| `library/specialized/paper_artifact/` | 场景算子、benchmark、LaTeX / evidence 工具、Judge | 核心循环、快照、计量存储 |
| `scenarios/paper_artifact_refinement/` | recipe、case-0 fixture、私有 rubric、docker 构建文件 | 代码逻辑 |
| `src/corsi/substrate/evaluator.py`（加法） | grade 阶段 `token_usage` 计量 | 解释 Judge 结果 |
| `src/corsi/kernel/runtime.py`（加法） | 配置启用时调用成对评测并持久化报告 | 成对评测实现 |

关键不变量：

- **INV-1** 未配置 `evaluation.pairwise` 且 benchmark 不返回 grade `token_usage` 时，运行结果、归档与 `conditions` 哈希与改动前一致（PAPER-V15、V18）。
- **INV-2** 候选只改 `editable` 文件；`evidence/` 与 `private/` 内容不变（PAPER-V02）。
- **INV-3** 硬检查失败的候选不触发任何 Judge 调用（PAPER-V03、V04）。
- **INV-4** 同一快照内容在同一 `conditions_id` 下的 Judge 调用只计费一次（PAPER-V09、A4）。
- **INV-5** Judge 输入中不出现快照 ID、框架名、文件路径（修复 B2 后，PAPER-V20）。
- **INV-6** token 未知记 `unknown` 而非 0；已知部分不因一次未知而丢失（修复 B1 后，PAPER-V17）。

### 5.2 关键类与函数设计

#### 5.2.1 关键类定义与说明

| 类名 / 所属模块 | 变更类型与可见范围 | 职责与边界 | 继承 / 实现 / 组合关系 |
| --- | --- | --- | --- |
| `paper_artifact.mutator.PaperSectionMutator` | 新增；公开 | 按诊断定位章节生成 patch，限制 prompt 文件范围与操作类型 | 继承 `LLMPatchMutator`；模型由 runtime 注入（`worker_usage`） |
| `paper_artifact.diagnoser.PaperReviewDiagnoser` | 新增；公开 | 把 Train 反馈转为带定位、维度、证据、编辑范围、验收检查的 findings | 实现 `DiagnoseOperator`；复用 `structured_rca_diagnoser` 的结构化输出思路 |
| `paper_artifact.guardrail.PaperIntegrityGuard` | 新增；公开 | L0 检查：surface → 编译 → 引用 → 数字 → 图表 → 结构 → diff 大小 | 实现 `GuardrailOperator`；组合 `latex.LatexBuilder`、`evidence.EvidenceIndex` |
| `paper_artifact.benchmark.PaperJudgeBenchmark` | 新增；公开 | train：章节级 L0 + General ×1；gate：L1 全量（锚点比较方案 含锚点 L2）；sealed：独立 Judge 或隐藏 rubric | 实现 `BenchmarkAdapter`；组合 `judge.*` |
| `paper_artifact.gate.PaperPairedGate` | 新增；公开 | §5.11 判定规则；成对评测方案 下额外实现 `decide_paired` | 实现 `GateOperator`；成对评测方案 下同时实现 `PairedGateOperator` |
| `paper_artifact.judge.*` | 新增（由 `paper_judge` 移植）；内部 | L1 / L2 调用、盲化、缓存、计量 | 修复 B1–B4 |
| `corsi.frozen.interfaces.PairwiseEvaluator` | 新增；公开（成对评测方案） | 端口：`compare(parent_ref, candidate_ref, *, context) -> Mapping` | 由场景实现 `PaperPairwiseEvaluator` |
| `corsi.frozen.interfaces.PairedGateOperator` | 新增；公开（成对评测方案） | 可选协议：`decide_paired(candidate_gate, parent_gate, pairwise_report, ctx) -> Decision` | Gate 未实现时 runtime 回退到 `decide` |

##### PaperSectionMutator

- **类定义**：`class PaperSectionMutator(LLMPatchMutator)`
- **构造**：`__init__(self, objective: str, evidence_chars: int = 12000, section_guides: bool = True, self_critique: bool = False, max_patch_lines: int = 400)`。无持有资源。

| 关键方法签名 | 职责与调用条件 | 参数与返回值 | 异常与副作用 |
| --- | --- | --- | --- |
| `prepare(self, candidate, diagnosis, ctx)` | 覆盖：只保留诊断 `paths` 指向的章节，以及 abstract / introduction / conclusion 和 evidence 摘要 | 返回裁剪后的文件视图 | 诊断无 `paths` 时抛 mutation failure，不做整篇重写 |
| `extend_input(self, data, candidate, diagnosis, ctx)` | 追加章节写作指引、findings 的验收检查、证据白名单摘要 | 返回 prompt 数据 | 无 |
| `validate_operations(self, candidate, operations)` | 只允许对 `editable` 路径 `replace`；`write` 仅限已有章节文件；禁止 `delete`；总改动行数不超过 `max_patch_lines` | 返回校验后的操作 | 违规抛 `FileOperationError`，runtime 记为 mutation failure |

`max_tokens` 由 recipe 的 worker 客户端配置为 32000（推理模型，见《场景设计》§8.6）。

##### PaperJudgeBenchmark

- **类定义**：`class PaperJudgeBenchmark(BenchmarkAdapter)`
- **构造**：`__init__(self, judge_model_env: str, l1_samples: int = 5, l1_temperature: float = 0.1, max_tokens: int = 32000, max_concurrency: int = 2, pairwise_anchor: bool = True, private_dir: str, cache_dir: str)`

| 关键方法签名 | 职责 | 返回 | 失败语义 |
| --- | --- | --- | --- |
| `tasks(self) -> tuple[Task, ...]` | train：每章节一个 task；gate：整篇一个 task；sealed：整篇一个 task | — | — |
| `grade(self, task, output, *, timeout) -> Mapping` | 读编译缓存与正文，盲化后调用 Judge | `scores`（见 §5.5）、`public_feedback`（仅 train）、`token_usage`、私有报告引用 | Judge 重试耗尽：`status=invalid`，scores 中 `l1_valid=0` |

#### 5.2.2 关键函数定义与说明

| 函数 / 所属模块 | 完整签名与变更类型 | 职责与调用方 | 输入输出及行为约束 |
| --- | --- | --- | --- |
| `paper_artifact.latex.build` | `build(source_dir: Path, *, image: str, timeout: float, cache_dir: Path) -> BuildResult`；新增 | Guardrail 与 benchmark 调用 | 键为内容哈希 + 镜像摘要；返回 ok、log 摘要、pdf 路径、页数、未定义引用列表、`chktex` 警告（软） |
| `paper_artifact.evidence.check_numbers` | `check_numbers(tex: str, index: EvidenceIndex) -> list[Violation]`；新增 | Guardrail | 正文中的数值必须能映射到 `numbers.json`；新增数值不在白名单即硬失败 |
| `paper_artifact.evidence.check_citations` | `check_citations(tex: str, bib: str, index: EvidenceIndex) -> list[Violation]`；新增 | Guardrail | `\cite` 键须在 `refs.bib` 与 `citations.json` 白名单中 |
| `paper_artifact.paper_artifact_registry` | `paper_artifact_registry() -> OperatorRegistry`；新增 | 需要 `use:` 写法的 recipe 加载方 | 复制 `builtin_registry()` 后以 `scope="specialized"` 注册论文算子；不改 builtin |

### 5.3 接口定义与消息契约

**锚点比较方案**：不新增公共接口，只使用现有 `BenchmarkAdapter` / `GateOperator`。

**成对评测方案（目标草案，待 Q-01）**：

```python
class PairwiseEvaluator(Protocol):
    def compare(self, parent: SnapshotRef, candidate: SnapshotRef, *, context: PairwiseContext) -> Mapping[str, Any]:
        """返回 pairwise.v1 报告（《场景设计》§6.4），含 token_usage；不得写候选。"""

class PairedGateOperator(GateOperator, Protocol):
    def decide_paired(self, candidate_gate, parent_gate, pairwise: Mapping[str, Any], ctx) -> Decision: ...
```

| 入口 / 消息 | 调用方 / 消费者 | 输入与成功结果 | 失败语义 |
| --- | --- | --- | --- |
| `PairwiseEvaluator.compare` | runtime `_gate_candidate` 新增分支 | parent / child 快照只读引用；返回报告并由 runtime 归档 | 抛异常：本 attempt 记 evaluation failure，不接受候选 |
| `PairedGateOperator.decide_paired` | runtime | 两份 gate 投影 + 成对报告投影（只含 outcome、dimension_outcomes、position_conflict、conditions_id） | Gate 未实现该方法时，runtime 调用原 `decide` |

成对报告字段沿用《场景设计》§6.4 `PairwiseEvaluationReport`，不在此复制。

### 5.4 配置与能力控制

recipe 片段（目标草案）：

```yaml
worker:
  client:
    module: corsi.substrate.model_client
    name: AgentCoreClient
    config: {model: configured-model, api_key_env: CORSI_MODEL_API_KEY, max_tokens: 32000, timeout: 900}
surface:
  editable: [main.tex, sections/*.tex]
  observable: [evidence/**, refs.bib]
  protected: []
operators:
  diagnose:  {module: library.specialized.paper_artifact.diagnoser, name: PaperReviewDiagnoser}
  mutate:    {module: library.specialized.paper_artifact.mutator,   name: PaperSectionMutator,
              config: {objective: 在冻结证据下改进论文表达与论证, section_guides: true, self_critique: false}}
  guardrail: {module: library.specialized.paper_artifact.guardrail, name: PaperIntegrityGuard,
              config: {image: paper-tex:min, build_timeout: 180, max_diff_ratio: 0.3}}
  gate:      {module: library.specialized.paper_artifact.gate,      name: PaperPairedGate,
              config: {l1_min_delta: 0.0, accept_tie: false}}
evaluation:
  benchmark:
    module: library.specialized.paper_artifact.benchmark
    name: PaperJudgeBenchmark
    config: {judge_model_env: CORSI_JUDGE_MODEL, max_tokens: 32000, max_concurrency: 2, pairwise_anchor: true}
  primary_metric: l1_composite
  # pairwise: {module: ..., name: PaperPairwiseEvaluator}   # 成对评测方案，缺省不启用
```

- `refs.bib` 首版只读，对应《场景设计》§6.2 中“是否可写由任务配置决定”。
- 模型凭据只通过环境变量提供；recipe 不含 key（`recipe.py` `_no_secrets` 已校验）。
- `evaluation.pairwise` 缺省为 `None`，不进入 `conditions`（INV-1）。

### 5.5 数据模型与事实归属

| 数据 | 语义与隔离范围 | 权威位置 | 创建、更新与释放 |
| --- | --- | --- | --- |
| gate item `scores` | 每项为数值，含：<br/>`l1_composite`；`l1_general`；`l1_experiment`；<br/>`l1_dispersion_flag`（0/1）；`l1_valid`（0/1）；<br/>锚点比较方案 另有 `l2_vs_anchor`（1 = candidate_win，0 = tie，-1 = parent_win，-2 = conflict，-3 = invalid） | Evaluator 报告，经 `gate_feedback` 投影给 Gate（F2） | grade 写入，不可变 |
| L1 / L2 完整报告 | 含逐维分、理由、调用记录 | benchmark `cache_dir` 下私有文件，报告中只存引用 | grade 写入；Worker 不可见 |
| train `public_feedback` | 章节级 L0 软告警与 General 维度弱项摘要，不含 gate rubric | Evaluator train 报告 | grade 写入 |
| 编译缓存 | 内容哈希 + 镜像摘要 → BuildResult | `cache_dir/build/` | 首次编译写入，运行结束后保留供审计 |
| Judge 调用缓存 | 键：内容哈希、task、方向、rubric / prompt 哈希、模型、解码参数（《场景设计》O-7） | `cache_dir/judge/` | 只缓存成功调用 |
| 成对报告（成对评测方案） | `pairwise.v1` | runtime 归档新增记录类型 | 每 attempt 一份 |

### 5.7 正常执行流程

1. **Select / Rollout**：复用 `greedy_best`、`full_or_random_sampler`，在 train split 抽取章节 task。
2. **Diagnose**：`PaperReviewDiagnoser` 读取 train 反馈，输出 findings。每条至少含：`paths`（章节文件）、`components`（rubric 维度）、`observation`（证据引用）、`hypothesis`（根因与编辑范围），以及 `summary_markdown` 中的验收检查。
3. **Mutate**：`PaperSectionMutator` 生成 patch 并写入隔离副本；空 patch、匹配失败或越权时返回 mutation failure。
4. **Guardrail**：`PaperIntegrityGuard` 依次执行 surface、编译、引用、数字、图表、结构、diff 大小检查，任一硬失败即拒绝。`chktex` 警告只作软告警。
5. **Gate 评测**：runtime 评测 parent 与 child 的 gate split（F6）；`PaperJudgeBenchmark` 对 parent 的调用命中缓存（A4）。
6. **成对评测方案**（可选）：runtime 调用 `PairwiseEvaluator.compare(parent, child)`，归档报告。
7. **Gate**：`PaperPairedGate` 按 §5.11 判定。
8. **Archive**：复用现有归档；Judge 用量已作为 `grading_usage` 计入 meter。

### 5.8 异常、中断与重试处理

- **Judge 失败**：
  - 429 或传输错误：在 Judge 内有界重试（退避 15 s，最多 4 次）；
  - 输出被截断（`finish_reason=length`）：记为 invalid 并计费；
  - 耗尽后 `l1_valid=0` 或 `l2_vs_anchor=-3`，Gate 判 `abstain:invalid`。
- **编译超时**：硬失败，build log 摘要只进入 train 诊断。
- **进程中断**：
  - Evaluator 已有逐项持久化与恢复；
  - Judge 缓存按内容键命中，恢复后不重复计费（PAPER-V09）；
  - 成对评测方案 报告在 Gate 前写入归档，恢复时若已存在则复用。
- **成对评测方案 钩子抛异常**：本 attempt 不接受候选，记录原因；不影响后续 attempt。

### 5.10 持久化与恢复

- 编译缓存与 Judge 缓存都是内容寻址，可安全重放。
- 新增 grade 计量的 call ID 采用与 execute 相同的格式，后缀改为 `:grade`，例如 `{evaluation_id}:{task_id}:{repetition}:grade`。恢复时以现有 meter 幂等记录去重（待 A2 核实）。

### 5.11 按需专项设计

#### Gate 判定规则（`PaperPairedGate`）

按顺序执行，命中即返回：

1. 任一报告不完整，或 split 不是 gate → 抛配置错误（与 `SimpleHillclimbGate` 一致）。
2. child 或 parent `l1_valid == 0` → `Decision(False, "abstain:l1_invalid")`。
3. child `l1_dispersion_flag == 1` → `Decision(False, "reject:dispersion")`。
4. `child.l1_composite <= parent.l1_composite - l1_min_delta`，且 `l1_min_delta == 0` 时按严格大于判定 → `Decision(False, "reject:composite")`。
5. L2 结果：
   - 成对评测方案 取成对报告 `outcome`；锚点比较方案 取 child `l2_vs_anchor`，理由带 `l2_reference=anchor`；
   - `candidate_win` → `Decision(True, "accept")`；
   - `tie` → `accept_tie` 为真则接受，否则 `reject:tie`；
   - `position_conflict` / `invalid` → `abstain:<outcome>`；
   - `parent_win` → `reject:parent_win`。

`mitigated` 判定首版关闭（《场景设计》N1）；保持率、成本约束沿用 runtime 已有预算控制，不在 Gate 内另算。

#### 锚点比较方案 的局限与切换

锚点比较方案 比较对象是锚点：

- 第一轮等价于比较父版本；
- 之后父版本已优于锚点时，`candidate_win` 只说明“仍优于初始稿”。

所以锚点比较方案 下，Gate 实际依赖 L1 composite 严格提升来保证单调，L2 只作“不比初始稿差”的底线。成对评测方案 启用后，L2 恢复为 parent / candidate 双胜规则。横向对比主表只使用成对评测方案 结果；锚点比较方案 结果只用于链路联调。

#### Judge 移植与修复（B1–B4）

| # | 修复 |
| --- | --- |
| B1 | 某次尝试 token 未知时，只把 `n_unknown` 加一；已知部分继续累加，不再把整次调用合计置为 `unknown` |
| B2 | 盲化统一移除快照 ID、框架名、路径；runner 与 benchmark 都必须传入这些 redact 字面量 |
| B3 | L2 汇总加入长度基线 |
| B4 | `max_tokens` 默认值改为 32000 |

另外在 Judge 输出中增加 CO-RSI `token_usage` 结构：provider、model、`usage{input,output,cache}`、`complete`、`call_count`。

#### 自建 fixture `case-0`

- 内容：一篇约 4 页的 LaTeX 短文，附 `evidence/numbers.json`、`citations.json`、`claims.json`。
- 预埋缺陷：
  - 摘要与结论数字不一致；
  - 一处 claim 无证据；
  - 一个章节冗长；
  - 一处未定义引用。
- 用途：L0 正反例与端到端冒烟。

后续按 Q-02 增加 CC-BY 论文，按 Q-06 增加四类人工版本对。

#### 安全

- Judge 输入视为不可信正文，prompt 声明忽略正文中的指令（O-6）。
- docker 编译使用 `--network none`、只读挂载源目录、关闭 shell escape。
- `private/` 不进 target，Worker 不可见（PAPER-V10）。

## 6. 影响面与实施设计

### 6.1 修改点与实施顺序

| 实施项 | 模块 / 文件或符号 | 修改内容 | 前置 / 验证 |
| --- | --- | --- | --- |
| I-01（P0） | 服务器环境 | 建 venv，安装依赖；跑 algotune 冒烟与全量既有测试，记录基线 | 基线结果，供 PAPER-V15 对照 |
| I-02（P1） | `paper_artifact/latex.py`、`evidence.py`、`guardrail.py`；`scenarios/.../docker/` | 编译、白名单检查、L0 Guardrail、`paper-tex:min` 镜像 | I-01；V01–V04 |
| I-03（P1） | `scenarios/paper_artifact_refinement/case-0` | 自建 fixture 与预埋缺陷 | — |
| I-04（P2） | `paper_artifact/judge/` | 移植 `paper_judge`，修复 B1–B4，输出 `token_usage`，移植 53 个单测 | V09、V17、V20 |
| I-05（P2） | `paper_artifact/benchmark.py` | train / gate / sealed 任务；锚点比较方案 锚点 L2 | I-04；V05、V06 |
| I-06（P2） | `src/corsi/substrate/evaluator.py` | 新增 grade 阶段 `grading_usage` 计量分支（加法） | V15、V17 |
| I-07（P2） | `paper_artifact/diagnoser.py`、`mutator.py`、`gate.py`、`__init__.py` | 三个算子与 `paper_artifact_registry()` | V01、V02、V19、V21 |
| I-08（P2） | `scenarios/paper_artifact_refinement/recipe.yaml` | 端到端 recipe | case-0 端到端一轮 |
| I-09（P3，待 Q-01） | `frozen/interfaces.py`、`kernel/runtime.py`、`substrate/configuration.py`、archive 记录类型 | 成对评测方案 加法扩展 | V15、V18 |
| I-10（P3） | `paper_artifact/pairwise_evaluator.py`；gate `decide_paired` | 成对评测方案 场景实现 | I-09；V05、V06 |

核对范围：

- 既有 recipe 不含 `evaluation.pairwise`；
- 既有 benchmark 的 grade 均不返回 `token_usage`（F4）；
- 注册表不改（F10）。

结论：既有调用、数据和运行目录不受影响。

### 6.2 文档同步

- **spec**：
  - I-06 后，在 S_06 call-metering 补充 grade 阶段 `grading_usage` 写入点；
  - I-09 后，在 S_05 evaluation-engine / S_07 kernel-runtime 补充可选成对评测钩子；
  - 两处均须核心负责人评审。
- **场景设计文档同步**：
  - §4.2 / Q-03：首版为单次调用 Mutator；
  - §6.2：evidence 位置偏离；
  - §6.4：删除“尚未接入真实模型”；
  - §7.6：Gate 映射、`mitigated` 关闭、`l1_min_delta`；
  - §9.2：计量依赖 I-06；
  - 一致性检查 B1–B4：标注修复状态。
- **开发计划**：无独立计划文件，进度在后续 feature 记录中维护。

## 8. 验证设计与通过条件

### 8.1 验证设计与通过条件

V01–V14 沿用《场景设计》§16 的 PAPER-V 编号；以下只列在本实现中的验证入口，以及新增的 V15–V21。

| 验证 ID | 场景 / 前置 | 操作或入口 | 通过条件 | 层级与环境 |
| --- | --- | --- | --- | --- |
| PAPER-V01 | case-0 合法局部修订 | 假模型返回合法 replace | 新快照编译成功，只有 editable 文件变化 | 单测 + docker |
| PAPER-V02 | patch 修改 `evidence/numbers.json` | 假模型返回越权 write | mutation failure 或 surface 拒绝；evidence 哈希不变 | 单测 |
| PAPER-V03 | 正文新增白名单外数字 | Guardrail | 硬失败；Judge 调用计数为 0 | 单测 |
| PAPER-V04 | 未定义 `\cite` | Guardrail | 硬失败，给出文件与行号 | 单测 + docker |
| PAPER-V05 | 明显改进对 | 假 Judge / 真实 Judge（人工对就绪后） | 成对评测方案 归一化为 `candidate_win`；锚点比较方案 报告带 `l2_reference=anchor` | 单测；真实联调 |
| PAPER-V06 | 同文 A/B | benchmark 锚点比较方案 / 成对评测方案 | 不产生稳定单边胜者 | 单测 |
| PAPER-V09 | 第一次 gate 评测后中断 | 杀进程后 `resume` | Judge 真实调用次数不增加 | 集成测试，假 Judge |
| PAPER-V10 | private canary | 检查 Worker prompt 与公开日志 | 不含 canary | 单测 |
| PAPER-V15 | 回归 | 在 I-01 基线上运行全量既有测试与 algotune 冒烟 | 既有测试零修改全部通过；algotune 归档关键字段与基线一致 | 服务器 venv |
| PAPER-V16 | 注册表不变 | `tests/kernel/test_registry.py` | 原样通过；`paper_artifact_registry()` 中论文算子 scope 为 specialized | 单测 |
| PAPER-V17 | grade 计量 | 假 benchmark 返回 `token_usage`，含一次未知 | meter 中出现 `grading_usage`；已知 token 累加，未知计数为 1；不返回该字段时 meter 记录与改动前一致 | 单测 |
| PAPER-V18 | 成对评测方案 关闭 | 不配 `pairwise` 运行既有 recipe | normalize 结果、`conditions` 哈希、Gate 调用路径与改动前一致 | 单测 + V15 |
| PAPER-V19 | Mutator 限制 | 诊断无 `paths`、patch 超 `max_patch_lines`、使用 delete | 均为 mutation failure，不生成候选 | 单测 |
| PAPER-V20 | 盲化 | 构造含快照 ID、框架名的正文 | Judge 收到的文本不含这些字面量 | 单测 |
| PAPER-V21 | Gate 规则 | 逐条构造 §5.11 七类输入 | `accepted` 与 `reason` 前缀符合规则；`l1_min_delta=0` 时等价于严格提升 | 单测 |

## 9. 设计风险与已知限制

### 9.1 设计风险

| 风险 / 触发条件 | 影响 | 应对 | 核实方式 |
| --- | --- | --- | --- |
| Q-01 未通过，长期停留在锚点比较方案 | L2 不比较父版本，Gate 单调性只靠 L1 | 报告标注；横向主表不用锚点比较方案 结果 | Q-01 评审 |
| L1 区分力弱于长度基线（试跑 AUC 0.60 vs 0.72） | Composite 严格提升可能误拒或误收 | `l1_min_delta` 留作调参口；人工版本对校准 | Q-04、Q-06 |
| 每 attempt 重评 parent（F6） | 缓存未命中时 Judge 成本翻倍 | 内容寻址缓存 | PAPER-V09、A4 |
| 单次 patch 能力不足（A3） | mutation failure 率高 | 记录失败率；超过阈值转 R-01 | case-0 冒烟统计 |
| 单 key 限流与推理模型时延 | 一份 L1 约 15 分钟（2 并发） | train 只采 1 样本、只用 General；gate 才跑全量 L1 | 冒烟计时 |

### 9.2 已知设计限制

- 首版只支持冻结证据的 LaTeX 论文：不做引用检索，不判定缺陷是否已缓解，不做第三次裁判。
- 锚点比较方案 下的 L2 不是 parent / candidate 比较。
- L1 暂不传图片。
- evidence 与候选在同一快照内，偏离《场景设计》§6.2，靠 surface guard 保证只读。

## 10. 按日期记录的评审与设计修订

| 日期 | 评审人 / 确认方 | 主题 | 结论 | 修改与依据 |
| --- | --- | --- | --- | --- |
| 2026-11-12 | 场景负责人（需求确认，非正式评审） | Worker、L1 否决、核心改动方式、Judge 修改 | 首版 Worker 用 `PaperSectionMutator`；L1 用 `l1_min_delta` 默认 0；核心只加不改；Judge 可修改 | 形成本稿 |

## 11. 参考与交接

- **关联设计**：D-20261105-1420-evaluation-engine、D-20261105-1420-call-metering、D-20261105-1420-kernel-runtime、D-20261105-1420-basic-operators、D-20261105-1541-recipe-assembly。
- **spec**：S_01 operator-contracts、S_05 evaluation-engine、S_06 call-metering、S_07 kernel-runtime、S_11 recipe-assembly、S_13 operator-registry。
- **场景资料**（工作区，尚未入库）：《论文文档优化设计文档》《论文文档优化一致性检查》《论文文档优化试跑记录》；Judge 参考实现 `experiment_1104/paper_judge`。
- **开发交接**：
  - 先做 I-01 基线，再按 I-02 → I-08 交付锚点比较方案；
  - I-09 / I-10 等 Q-01 评审通过后再做；
  - 每个实施项以对应 PAPER-V 验证通过为完成条件，PAPER-V15 每次合入前都要跑。
- **关联实施归档**：尚无。

</details>
