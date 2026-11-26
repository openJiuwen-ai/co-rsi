# 冻结 Harness 跨数据集迁移

迁移作者从一个已完成的演进归档选择资源，再用目标 Benchmark 的同一批题分别评估初始 Harness 和迁入资源的 Harness。目标题、迁移资源和对照关系由实验作者记录。

## 当前入口

在用户工作区建立目标基线与迁移 Experiment。两个配置共享目标 Harness、Benchmark 输入、评分协议和评估预算。迁移配置设 `mode: transfer`、`loop.max_attempts: 0` 和 `training: null`，用 `transfer_from` 指定已完成的源运行，并用 `transfer_resources` 指定迁入的资源类型。

```sh
corsi evaluate --config target-baseline.yaml --output runs/baseline
corsi evaluate --config target-transfer.yaml --output runs/transfer
corsi report --output runs/transfer --compare runs/baseline
```

[自备 Benchmark 数据与迁移边界](../../docs/zh/tutorial/01-first-evolution.md#使用自己的问答数据)

## 历史对照

历史配方覆盖 SearchQA → MRQA NQ、SearchQA → MRQA TriviaQA、HotpotQA → MuSiQue，使用两种不同的实验输入。固定包给三个目标各提供 75、75、30 道 Test。另一些配方从 FlashRSI 发布题池按自定义切分抽样。两类条件的配置和数据来源可在 `9084a0fa` 的本目录与方法比较记录中核对。恢复既有运行时使用创建该运行的 CO-RSI 版本和输入。

[历史方法与固定包来源](../harness-method-comparison/README.md#历史基线与主表对照)
