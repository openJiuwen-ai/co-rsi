# 评估、版本比较与结果解释

一份评分描述一个快照在一组固定任务和测量条件下的表现。只有知道使用了哪个版本、哪组题、什么评分规则和执行条件，才能判断这个数字能支持哪项决定。

## 一份评分描述什么

Benchmark 准备任务与划分，Target 用指定快照执行任务，然后 Benchmark 接收输出并按协议评分。Target 收到的是公开输入、任务与内容身份、划分及测量上下文。私有答案或参考资料由 Benchmark 持有。每个任务与测量序号都有独立结果，报告将这些结果关联到快照和评测条件。

Target 交回执行状态、输出和耗时，可附带用量或过程证据。候选失败可以按预先声明的失败分计入，设施故障由适配器明确分类。报告中的 `score_source` 区分实际判分与失败计分，失败原因继续保留。`complete` 表示计划项已有实际判分或固定失败分。`valid` 与 `coverage` 统计实际判分，`failure_scored` 统计失败计分。完整报告可以包含失败计分。

指标定义包含名称、单位、方向和汇总规则。标为 `zero_is_failure` 的指标可使用默认零分。耗时等指标需要显式声明失败分，框架会将失败分计入评测条件。 [评测引擎](../../../src/corsi/substrate/evaluation/evaluator.py) · [报告契约](../../../src/corsi/contracts/evaluation.py) · [Benchmark 开发](../how-to/develop-corsi.md#2-新增-benchmark)

## 三分评估

| 划分 | 谁使用结果 | 支持的决定 |
| --- | --- | --- |
| Train | Rollout、Diagnose、Optimize，及获得受限 TrainProbe 能力的 Filter | 了解错误、定位改动方向、获取候选的训练反馈。 |
| Validation | Orchestrator 与 Gate | 在固定条件下比较父版本与候选，决定候选是否可以进入有效版本，或用于搜索中的版本选择。 |
| Test | 运行结束后的评测入口与报告读取者 | 检查最终选中版本在固定测试集上的表现。 |

框架向算子提供经筛选的 Train 反馈和受限的 Validation 摘要。Test 不向演进算子提供反馈。训练探测使用 Train 任务，独立于 Gate 所用的正式 Validation。

CLI 启用 `--audit-final` 时，符合最终评测条件的运行会用 Test 评测选中版本。重复恢复到已保存完整 Test 的同一运行时，复用已有结果。基线或冻结评估也可以直接评测固定初始版本。 [运行演进和最终 Test](../tutorial/01-first-evolution.md#运行演进并读懂一次候选裁决) · [公开反馈](../../../src/corsi/substrate/evaluation/evaluator.py) · [评测恢复测试](../../../tests/system_tests/kernel/recovery/test_evaluation_recovery.py)

## 两个版本何时可以比较

先确认任务成员及内容身份一致，再核对评分协议、指标、失败分、重复次数和测量条件。评分规则变化应更新 `grader_id`，会影响结果的运行环境、SDK、并发、计时或硬件变化应反映在 `runtime_id`。运行恢复后仍沿用固定的 Validation 条件。

正式 Gate 入口核对父子快照、完整性与可比条件。父本报告缺失时，默认编排可请求同条件评测。条件不一致时，框架不会把已有分数直接交给 Gate 作改进判断。不同运行的最终 Test 对比还要检查冻结输入与实际答题模型等条件。 [Gate 输入校验](../../../src/corsi/contracts/validation.py) · [跨运行比较](../../../src/corsi/views/comparison.py) · [对照条件测试](../../../tests/unit_tests/reports/test_experiment_pair_conditions.py)

| 结论 | 所需证据 |
| --- | --- |
| 候选获得评分 | 与候选快照和规定任务关联的评测记录。 |
| 候选被采用 | 对应的正式准入或晋升记录。 |
| 最终测试表现改善 | 两次可比较且完整的 Test 结果，一次对应基线，另一次对应实际选中的版本。 |

Validation 提高，只说明候选在验证条件下表现更好。最终 Test 的变化需要独立结果。 [候选与版本状态](evolution-process.md#准入裁决与正式晋升)

## 报告怎样呈现质量、用量与费用

报告从已保存的评测、轮次终态、版本和计量事实重建。重新读取或刷新报告无需启动模型或评分器。报告使用实际测量或已确认回执统计 Token。计价还需要匹配供应商渠道、模型与单价类型，所以已有 Token 时费用仍可能未知。已知小计继续保留，供应商回执和本地估算分别记录。限额判断依据已登记消耗，在途调用可能在限额到达后才入账。

同一个模型响应流使用一份计量，默认合并累计用量。增量协议可配置 `usage_mode="delta"`。输入已包含缓存或输出已包含推理项时，避免重复加总。外部适配器用 `token_usage` 上报，使用稳定的 `scope_id` 关联明细与汇总，实际重试有各自的调用 ID。预算恢复使用原报价和已提交的用量。 [报告重建](../../../src/corsi/substrate/reporting.py) · [计量字段实现](../../../src/corsi/substrate/metering/agent_core_meter.py) · [报价配置](#配置模型报价) · [读取基线报告](../tutorial/01-first-evolution.md#读取基线报告)

## 配置模型报价

首次读取报价时，源码和 wheel 都在 `${XDG_CONFIG_HOME:-~/.config}/corsi/model_prices.yaml` 创建空表。该表含 `unit: per_million_tokens` 和 `providers: {}`。未匹配到价格时继续统计 Token，费用记为未知。[报价示例](../../../config/model_prices.example.yaml)

通过 Recipe 的 `loop.budget.price_file` 或 `UsageMeter(..., price_file="/path/to/prices.yaml")` 可显式指定文件。优先级为显式路径、`CORSI_PRICES_FILE`、用户空表。指定文件缺失或无效时，错误指出该路径。

配置按 `providers → 渠道 → models → 模型 → pricing` 组织，模型下声明 `currency`。单位固定为 `per_million_tokens`。`pricing` 内的 `rates` 包含 `input`、`cache_read`、`cache_write`、`output`，分别对应普通输入、缓存读取、缓存写入和输出。普通输入不含缓存部分；单价使用非负十进制字符串，`null` 表示未知，`"0"` 表示免费。分类用量为零时不需要该分类单价，否则未知单价导致费用不完整，并保留已知小计。

`pricing.mode: fixed` 使用单组 `rates`；`request_tier` 使用按输入总量上限排列的 `tiers`。`up_to_input_tokens` 包含上界，必须严格递增；最后一档可以为 `null`，表示无上限。使用包含缓存的完整输入量选择档位，整次请求的四类 Token 均按该档单价计算，不做分段累进。输入量未知或超过有限末档时，费用未知。

价格严格按渠道和模型匹配，不根据时段或请求方式自动切换。币种按模型配置保存，汇总按所选币种进行，不自动换汇。

配置首次加载时完整校验并固定。新运行保存 `preparation/prices.yaml`，恢复使用保存的字节；费用事实保存实际价格依据及选中区间，无需手动版本号、来源或日期。配置使用当前的嵌套结构。旧的平铺结构和旧版档位格式须改写为上述结构。重复键、非法单价、缺失类别及无效区间明确报错。当前仅估算四类 Token 费用，不含缓存存储时长费或工具按次收费。
