# RRSI 演进策略

RRSI 每轮从同一个父版本提出多个候选，在历史质量下限之上权衡质量和执行成本。

## 适用场景

适合使用这套策略的任务应能重复测量质量，并为每个候选提供单位一致的成本。SearchQA 示例的成本是 Target 答题的平均 Token。Worker 提案、Critic 核验和整次搜索的模型用量另行统计。

当分数变化在测量噪声带内时，省下的答题成本可能使一个略低分的候选成为下一轮父版本。因此，最终选中版本的 Validation 分数可能略低于历史最高分。下文介绍启动方法、选择规则、参数和结果。

## 启动现有案例

完成[源码安装](../how-to/install.md#从源码安装)，按 [SearchQA 案例](../../../examples/searchqa_harness/README.md)准备 Docker、模型服务和数据。在仓库根目录的 `.env` 中填写 `OPENAI_BASE_URL`、`OPENAI_API_KEY` 和 `MODEL_NAME`；这份 RRSI 配置的 Target 与 Worker 都读取 `MODEL_NAME`。

```sh
uv run corsi agent plan --config examples/searchqa_harness/variants/liteagent-rrsi.yaml
uv run corsi run --config examples/searchqa_harness/variants/liteagent-rrsi.yaml --output ./runs/searchqa-rrsi --audit-final
```

[现有配方](../../../examples/searchqa_harness/variants/liteagent-rrsi.yaml)使用 40 道 Train、40 道 Validation 和 100 道 Test，每轮生成 2 个候选，共尝试 4 次。可编辑组件为 `prompts/system.md`。终端显示准备、演进阶段和评测进度，完成后的报告位于 `runs/searchqa-rrsi/README.md`。

比较基线时，使用同一份 RRSI 配方执行 `corsi evaluate` 并指定另一输出目录，使两次运行使用相同的 Test 成员、初始版本和评测条件。完整操作见 [CLI 教程](../tutorial/01-first-evolution.md)。

## 选择规则

每轮固定一个父版本，依次完成四步：

1. 使用 Train 任务收集反馈并诊断需要改进的组件。
2. 从同一父版本分别提出候选修改。
3. 核验修改，评测候选的 Validation 质量和执行成本，并判断是否满足准入要求。
4. 从合格候选中选择归一化质量分最高的版本作为下一轮父版本；同分时选择候选序号最早者。没有合格候选时保留原父版本。

候选按序串行执行，每轮最多晋升一个。编辑预算逐轮衰减，现有两轮案例的预算分别为 4 和 3 次编辑。

### 权衡质量与成本

默认通过重复评测初始版本估计分数波动，得到噪声带 `delta`。也可配置有标定依据的固定噪声带。质量下限为历史最高分 `S_star` 减去 `delta`；历史最高分由初始版本和历轮胜者的正式测量更新。

父版本与候选使用完整、可比较的质量和成本测量。归一化质量分 `S` 越高越好，执行成本 `C` 使用同一单位且为正数。满足质量下限后，再按以下规则判断收益：

```text
ΔS = S_candidate - S_incumbent
ΔC = (C_candidate - C_incumbent) / C_incumbent
质量下限：S_candidate >= S_star - delta

ΔS > delta：ΔC <= beta0 + beta1 * ΔS
其余候选：w_s * ΔS - w_c * ΔC + w_n * novelty > 0
```

质量增益超过噪声带时，允许的相对成本增长随增益提高。其余候选先满足历史质量下限，再用质量变化、降本和经核实的结构新颖性计算综合收益。现有案例的新颖性权重为 0，选择主要取决于质量和成本。

例如，父版本和历史最高分均为 0.800，平均每题 100 Token，`delta=0.010`。两名候选均通过初筛，测量条件一致，新颖性为 0，Gate 未增加额外约束。质量下限为 0.790，使用下文默认权重。

| 候选 | Validation 分数／平均 Token | 质量和成本变化 | 裁决 |
| --- | --- | --- | --- |
| A | 0.820／200 | `ΔS=0.020`，`ΔC=1.00` | 超过噪声带，最多允许增长 `0.10 + 40 × 0.020 = 0.90`。成本增长 100%，拒绝。 |
| B | 0.795／70 | `ΔS=−0.005`，`ΔC=−0.30` | 高于地板，综合收益 `100 × (−0.005) − 15 × (−0.30) = 4.0`。晋升。 |

B 成为下一轮父版本，历史最高分仍为 0.800。

## 调整参数

除 `loop.max_attempts` 外，下表参数均位于 `orchestrator.config`。先复制现有配方，再调整参数并用 `corsi agent plan` 检查。默认值见[编排器配置](../../../library/algorithms/rrsi/orchestrator.py)。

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

`evaluation.repetitions` 控制单份评估内的重复次数，`calibration_repeats` 控制标定使用多少份评估。

### 质量与成本取舍

选择用于比较的成本指标，再调整质量与降本的权重。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `cost_metric` | 默认及示例为 `tokens`。对应指标须有单位，且方向为 `minimize`。 | 确定用于比较的 Target 成本。 |
| `beta0`、`beta1` | 默认及示例为 0.10、40。 | 控制超过噪声带时允许的成本增长基数及随质量增益增长的幅度。 |
| `w_s`、`w_c`、`w_n` | 默认及示例为 100、15、0。 | 控制带内分支对质量、降本和新颖性的相对权重。 |

### 组件探索与反馈

组件将提示词等 Harness 资源归为可独立修改的单元。可编辑文件由组件路径与 Scope 的交集决定。

| 设置项 | 默认值或必填条件 | 改变后的行为 |
| --- | --- | --- |
| `components` | 默认 `prompt: [prompts/**]`，示例仅列 `prompts/system.md`。 | 将组件名关联到相对路径或模式，约束提案范围。 |
| `structural_components` | 默认及示例为空。成员须为已声明组件。 | 指定哪些组件有资格获得结构新颖性奖励。 |
| `stall_window`、`prune_window` | 默认均沿用，分别为 3、4 轮。 | 比较停滞窗两端的分差。近期无正收益的已试组件会列为提案剪枝建议，仍可参与评测。 |
| `exploration_slots` | 默认及示例为 1，可为 0，最多等于每轮候选数。 | 在判定停滞且仍有未探索组件时，为探索预留候选名额。 |
| `feedback_scope` | 必填，取值为 `val_aggregates`。 | Worker 可以读取 Validation 汇总、组件收益，以及框架从已提交结果中提取的编辑记录。 |

Train 用于诊断，Validation 汇总用于跨轮选择，Test 用于最终评估。数据隔离规则见[评估与比较](evaluation-and-comparison.md)。

## 阅读结果与继续运行

运行完成后，打开输出目录的 `README.md`。需要查看算法字段时执行 `uv run corsi report --output ./runs/searchqa-rrsi --format json`，从 `selected_version` 确认交付版本，再读取 `search` 中的选择依据。

| 报告字段 | 怎样读 |
| --- | --- |
| `incumbent_id`、`incumbent_measurement` | 最后一个父版本和它的冻结测量，其 ID 等于 `selected_version`。 |
| `best_version`、`best_score` | 基线和历轮胜者中的历史最高分版本及分数。 |
| `algorithm`、`completed_rounds`、`trajectory` | 确认策略和已提交轮数。轨迹从基线开始，每个已决议的轮次追加当前父版本的分数。 |
| `calibration` | 查看噪声带、测量来源和标定依据。 |

在前面的 A/B 示例中，B 对应 `selected_version`，原先得分 0.800 的版本对应 `best_version`。沿该轮记录核对质量、成本和选择原因，即可理解两个版本为何不同。

中断后执行 `uv run corsi run --resume --output ./runs/searchqa-rrsi --audit-final`。框架复用已提交步骤和轮决议，详细条件见[执行与恢复](execution-and-recovery.md)。

需要替换阶段实现时，参见[开发 Co-RSI](../how-to/develop-corsi.md)。

进一步了解方法来源，可阅读 [RRSI 论文 v3](https://arxiv.org/abs/2609.24972v3)及其[上游实现](https://github.com/google-research/rrsi)。
