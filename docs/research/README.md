# 研究与复现

从研究问题选择比较协议。各研究说明使用的案例或冻结配置、配对条件和结果读取方式。日常运行入口见[官方案例](../../examples/README.md)。

| 研究 | 内容 |
| --- | --- |
| [Harness 演进方法比较](harness-method-comparison/README.md) | 在同一 Harness、题池和预算下比较方法，分别读取抽样与全量基线。 |
| [LiteAgent 与 JEV 联合消融](hybrid_coevolution/README.md) | 对照仅演进 Harness、仅演进模型和联合演进的条件。 |
| [JEV 题池与盲评](jev_model_rsi/README.md) | 准备训练与验证输入，并对基础模型和演进候选进行盲评。 |

| [SWE-bench Harness 对照](../../experiments/swebench/README.md) | JiuwenSwarm 与 DSH 的基线、组件演进和 AHE 对照。 |

在目标 Benchmark 上评估从源任务冻结的资源，见[冻结迁移操作指南](../zh/how-to/manage-runs.md#评估冻结-harness-的迁移)。
