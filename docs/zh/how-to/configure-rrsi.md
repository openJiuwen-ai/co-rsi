# 配置 RRSI

## 启用 RRSI 与调整参数

从源码根目录展开 [SearchQA 示例](../../../examples/searchqa_harness/variants/miniagent-rrsi.yaml)。已安装的环境使用 `corsi`，源码环境也可用 `uv run --locked corsi`。

```sh
corsi agent plan --config examples/searchqa_harness/variants/miniagent-rrsi.yaml
```

检查 `orchestrator.use` 为 `rrsi`、候选数为 2、尝试上限为 4。规划只展开配置。运行时沿用 [CLI 使用指南](../tutorial/01-first-evolution.md)，用此路径替换演进配置，并给运行独立的输出目录。先按 [SearchQA 案例](../../../examples/searchqa_harness/README.md) 准备模型服务与数据。RRSI 变体使用不同的题量。要比较基线与演进，须让两者使用相同的 Test 成员、初始快照和评测条件。

在一份已配置 Benchmark、Harness 和普通阶段绑定的 Experiment 中，以下覆盖项切换到默认 RRSI 行为。若配置使用 `evolution` 生成阶段绑定，先检查是否与这里的显式绑定冲突。SearchQA 示例另外显式收窄了 `components`，并要求候选保留 `prompts/system.md`。RRSI 的交换协议需要 Worker 能生成计量文本，原生 MiniAgent 和 JiuwenSwarm 可通过 `AgentClient` 使用这一能力。

```yaml
loop:
  max_attempts: 4
orchestrator:
  use: rrsi
  config:
    feedback_scope: val_aggregates
  operators:
    optimize:
      use: rrsi_patch
      config: {objective: Improve reusable question answering procedures.}
    filter: {use: rrsi_critic}
    gate: {use: rrsi_gate}
```

### 候选与编辑预算

用候选数控制同一父版本的比较范围，用编辑预算控制一次候选尝试的修改量。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `candidates_per_round`、`loop.max_attempts` | 候选数默认 2。尝试上限必须为其正整数倍，示例取 4。 | 每轮比较的候选数和计划轮数。 |
| `min_edits`、`max_edits` | 默认及示例为 1、4，均为正整数且下限不超过上限。 | 限定单个候选独立编辑预算的衰减范围。 |

### 波动标定与质量尺度

先确定质量如何归一化，再决定用实测波动还是已知噪声带。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `noise_band`、`noise_note` | 默认 `null`、空字符串，示例沿用。指定非负噪声带时必填标定说明。 | 使用显式噪声带时跳过额外基座标定评估。 |
| `calibration_repeats`、`calibration_z` | 默认及示例为 3、2。自动标定至少需要两次基座评估。 | 控制基座评估份数及标准差的倍率。 |
| `score_min`、`score_max` | 默认及示例为 0、1，必须有限且上界更大。 | 按主指标方向归一化，越界时拒绝测量。 |

`evaluation.repetitions` 控制每份正式评估内部的重复次数。基座标定使用多份整组评估。运行预算覆盖基座、Worker、critic、Target 和判分。Token 上限在调用之间检查。框架按可见的已知用量检查预算，未知用量单独标记。具体 Worker 或 Target 也可要求完整的执行和用量证据。

### 质量与成本取舍

用同一单位比较有成本数据的版本。无模型 Target 可声明独立的可测成本，并说明单位和适用条件。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `cost_metric` | 默认及示例为 `tokens`。对应指标须有单位，且方向为 `minimize`。 | 确定用于比较的 Target 成本。 |
| `beta0`、`beta1` | 默认及示例为 0.10、40。 | 控制超过噪声带时允许的成本增长基数及随质量增益增长的幅度。 |
| `w_s`、`w_c`、`w_n` | 默认及示例为 100、15、0。 | 控制带内分支对质量、降本和新颖性的相对权重。 |

### 组件探索与反馈

组件指向 Harness 中可独立讨论的资源。组件路径与 Scope 的可编辑范围取交集。扩展搜索面还需要 Target 实际加载对应资源并验证其作用。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `components` | 默认 `prompt: [prompts/**]`，示例仅列 `prompts/system.md`。 | 将组件名关联到相对路径或模式，约束提案范围。 |
| `structural_components` | 默认及示例为空。成员须为已声明组件。 | 指定哪些组件有资格获得结构新颖性奖励。 |
| `stall_window`、`prune_window` | 默认均沿用，分别为 3、4 轮。 | 比较停滞窗两端的分差。近期无正收益的已试组件会列为提案剪枝建议，仍可参与评测。 |
| `exploration_slots` | 默认及示例为 1，可为 0，最多等于每轮候选数。 | 在判定停滞且仍有未探索组件时，为探索预留候选名额。 |
| `feedback_scope` | 必填，取值为 `val_aggregates`。 | Worker 可以读取 Validation 汇总、组件收益，以及框架从已提交结果中提取的编辑记录。 |

Train 供诊断使用。Validation 汇总被跨轮复用，承担自适应选择。Validation 题面、标签、逐题预测、私有路径和 Test 均在 RRSI 的提案及核验反馈范围之外。 [评估边界](../explanation/evaluation-and-comparison.md)

## 与高阶算子组合

要优先复查历史失败题，并把诊断关联到具体组件，在 `examples/searchqa_harness/variants/` 保存以下配置，例如 `miniagent-rrsi-advanced.yaml`。用 `corsi agent plan --config examples/searchqa_harness/variants/miniagent-rrsi-advanced.yaml` 检查展开后的三个绑定。

复制完整的 RRSi 实验 YAML，在副本中修改以下字段。

```yaml
name: searchqa-miniagent-rrsi-advanced
orchestrator:
  operators:
    rollout:
      use: cached_failure_sampler
      config: {sample_size: 8, exploration_fraction: 0.25, success_threshold: 1}
    diagnose:
      use: structured_rca_diagnoser
      config:
        components: {prompt: [prompts/system.md]}
    gate:
      use: rrsi_gate
      config: {min_retention: 1, success_threshold: 1}
```

采样器根据历史结果优先选择失败题，同时留出探索样本。诊断和搜索都将 `prompts/system.md` 归为 `prompt` 组件。诊断侧列出明确的相对文件，搜索侧可以使用路径模式。诊断可用普通文本模型或原生客户端。原生结果要求有正文、`error` 为空、`agent_usage.complete=true`，并保存响应和用量证据。 [组合与恢复测试](../../../tests/integration/pipelines/test_rrsi_advanced_composition.py) · [原生诊断测试](../../../tests/integration/pipelines/test_rrsi_native_diagnosis.py)

- **增加准入限制。** `rrsi_gate.max_cost` 给候选成本设上限。`min_retention` 要配合 `success_threshold`，检查原来答对的题保留了多少。两种限制都默认关闭，上例要求保留全部达标题。替换为 `retention_cost_gate` 时，须设置 `cost_metric`、`success_threshold`、`min_retention`、`min_gain` 和 `max_cost`。候选同时受该 Gate 和编排器裁决约束，非负 `min_gain` 会挡住略降分但显著降本的候选。
- **替换选父策略。** 可以绑定 `pareto_selector` 并设置 `cost_metric: tokens`。RRSI 每轮只将当前父版本交给 Select，策略只能从这个单元素集合选择。
- **替换修改器或筛选器。** Optimize 需要声明 `corsi.rrsi.proposal.v1`，提交与父子快照相符的 `mutation-metadata`。Filter 需要声明 `corsi.rrsi.screen.v1`，提交绑定父子快照且核对了实际变更的 `filter-metadata`。内核核对受管执行产物的摘要。现有 `targeted_component_mutator`、`ContinuousSessionMutator` 和 `novelty_and_minibatch_guard` 未满足对应协议，装配会在调用模型前拒绝。

`rrsi_patch` 保留诊断摘要，把每条经过校验的 finding 的 `observation`、`hypothesis`、`task_ids`、`paths`、`components` 和 `insufficient_evidence` 一并交给 proposer。无 findings 时传空列表。整个请求受 `max_input_chars` 限制，超出即失败。证据约束和编辑权限继续由组件配置、Scope 和单个候选的预算决定。

每个阶段只绑定一个实现，每次运行只选择一个 Orchestrator。组合通过替换阶段绑定完成。 [算子配置与绑定](write-operator.md) · [编排器指南](write-orchestrator.md)

## 读取结果与恢复轮次

先从 `corsi report --output DIR --format json` 的 `selected_version` 确认交付版本，再从 `search` 查询选择依据。

| 报告字段 | 怎样读 |
| --- | --- |
| `incumbent_id`、`incumbent_measurement` | 最后一个父版本和它的冻结测量，其 ID 等于 `selected_version`。 |
| `best_version`、`best_score` | 基线和历轮胜者中的历史最高分版本及分数。 |
| `algorithm`、`completed_rounds`、`trajectory` | 确认策略和已提交轮数。轨迹从基线开始，每个已决议的轮次追加当前父版本的分数。 |
| `calibration` | 查看噪声带、测量来源和标定依据。 |

一个确定性集成测试生成了两轮轨迹 `[0.5, 0.8, 0.795]`。报告的 `calibration.delta` 为 0.02，`best_score` 为 0.8。第二轮选中的版本得分为 0.795，每题成本为 70 Token，带内降本使它成为 `selected_version`。`best_version` 仍指向首轮胜者。两个 ID 不同时，可先按轨迹找到分歧在哪一轮，再看该轮候选的质量、成本和裁决。通过准入但轮内排名落后的候选带有 `round_rank_not_selected`。 [报告字段与轮次验证](../../../tests/integration/pipelines/test_rrsi_runtime.py)

同轮候选共享轮初的父版本、测量、质量下限和历史反馈。全部候选结束后，编排器先提交唯一轮决议，再写入各候选终态和胜者晋升。中断后，已有轮决议时补齐终态，尚无轮决议时复用已经保存的模型和评测结果。配置了 `experience` 时，整轮裁决提交后，本轮经验才对下一轮候选可见。内置 proposer 最多接收最近 40 条经验的身份、状态和 Validation 汇总，摘要停止时保留事实记录。 [通用恢复机制](../explanation/execution-and-recovery.md) · [跨轮反馈测试](../../../tests/integration/pipelines/test_rrsi_experience.py) · [经验恢复测试](../../../tests/integration/recovery/test_rrsi_experience.py)

初筛拒绝也可为后续提案保留组件、假设、相对路径及最多 600 字符的拒绝理由，截断会标记 `reason_truncated`。这类记录的 `delta_score` 和 `delta_cost` 为 `null`，没有正式测量的编辑不计入已探索组件、收益与新颖性。Gate 拒绝正文、模型异常原文和私有评分内容不进入这条反馈路径。

初始化会保存 RRSI 规则与编排实现摘要，恢复时核对原身份、预算和截止时间。旧 `loop.search` 配置应改用 `orchestrator.use: rrsi` 和 `orchestrator.config`。若已有运行使用旧指纹或缺少初始化证据，继续运行需匹配的旧环境，或使用新目录重开。 [初始化与恢复测试](../../../tests/integration/pipelines/test_rrsi_initialization.py)

## 实现与验证范围

CO-RSI 沿用上游的候选择优、编辑预算和质量成本规则，使用自身的快照、计量、评估和恢复。候选串行执行。Critic 拒绝后结束该次候选尝试。一个文件操作按一条编辑计量，语义上的捆绑由 critic 检查。噪声标定采用重复基座评估，当前未实现上游的单次评估 trial bootstrap 回退。 [轮次编排](../../../library/orchestrators/rrsi.py) · [共享规则](../../../library/_rrsi.py)

只读二进制参考资源可随快照保留，proposer 可见其路径、权限及 `omitted="not UTF-8"` 标记。文本操作只接受 UTF-8 内容。完整核验材料超限、响应截断、非法 JSON、请求或计量异常都会阻止候选进入正式评测。`deny_patterns` 检查各文件的新增正文，包括以 `++` 开头的正文。 [提案实现](../../../library/operators/optimize/rrsi_patch.py) · [核验实现](../../../library/operators/filter/rrsi_critic.py)

本地模型替身与确定性 Target 验证了择优、评分地板、降本、未知用量、组合与中断恢复。测试通过受管进程和正式评估入口执行。SearchQA 示例的编辑范围是 Prompt，参数取工程默认和方法设定。真实模型提分、完整 Harness 搜索面和等预算重复对照仍需效果实验。JiuwenSwarm 的真实后端也未逐项验证所有 RRSI 组合。 [策略测试](../../../tests/library/orchestrators/test_rrsi_policy.py) · [运行测试](../../../tests/integration/pipelines/test_rrsi_runtime.py) · [轮次提交恢复](../../../tests/integration/recovery/test_round_commit.py)
