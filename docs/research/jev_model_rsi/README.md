# 4B JEV 模型演进与官方盲评

研究用三层 JEV 题池训练 Qwen3.5-4B 决策模型，在独立的 DataJevBench 和 HarnessJevBench 上比较基础模型与选中快照。模型配方的运行条件见 [JEV 模型演进案例](../../../examples/jev_model_rsi/README.md)。 [4B 配方](../../../examples/jev_model_rsi/jev_4b_model_rsi.yaml)

## 准备题池和运行盲评

需要可用的 Qwen3.5-4B 权重、CUDA GPU、PyTorch、Transformers、PEFT、Datasets，以及独立的 HarnessJevBench、DataJevBench 和 Piccolo 源码及其运行依赖。题池第一层从 When2Call、RAGTruth 和 UltraFeedback 构造锚点，后两层由脚本用固定种子生成决策任务。保留数据源版本、样本清单和 `pool_audit.json`，其中记载对 Val 和官方 Test 的 13-gram 去污染结果。 [题池构造](reproduction/build_3tier_pool.py)

激活装好 CO-RSI 和上述依赖的 Python 环境，在仓库根运行以下命令。将变量指向本机已有的模型和 Benchmark 目录，使用新的 `study` 目录保存本批次输入和结果。

```sh
study=./local_runs/jev-blind-study
python -m docs.research.jev_model_rsi.reproduction.build_3tier_pool \
  --scale subset --output-dir "$study/datasets" --hjb-root "$HJB_ROOT" --djb-root "$DJB_ROOT"
python -m docs.research.jev_model_rsi.reproduction.run_subset_kernel_loop \
  --base-model "$JEV_BASE_MODEL" --dataset-dir "$study/datasets" \
  --hjb-root "$HJB_ROOT" --djb-root "$DJB_ROOT" --work-dir "$study/kernel" --max-attempts 3
python -m docs.research.jev_model_rsi.reproduction.run_official_blind_eval \
  --base-model "$JEV_BASE_MODEL" --kernel-summary "$study/kernel/kernel_summary.json" \
  --blob-store "$study/kernel/shared_blobs" --hjb-root "$HJB_ROOT" --djb-root "$DJB_ROOT" \
  --piccolo-root "$PICCOLO_ROOT" --results-dir "$study/official_eval"
```

单 GPU 子集运行按 Val 选出 `kernel_summary.json` 中的 `selected_model_ref`。历史汇总包含四次尝试 `A0/A1 SFT + A2/A3 TIES`，对应将 `--max-attempts` 设为 4 的配置。盲评脚本从本次 BlobStore 解析选中模型，在两个官方评估器中使用同一个 [推理引擎附件](reproduction/official_eval_engine.py)。核对 `official_blind_eval_summary.json` 和两套评估器各自的评分记录。

## 历史实测

该批次使用 3,228 条去污染题池记录，训练累计抽样 958 条并执行 240 步，报告记录训练消耗为 0.181 GPU 小时。 [历史实测汇总](https://gitcode.com/Agent_RSI/CO-RSI/blob/9286314358a0e5c60f788bbc72f62052c6d6e9a1/experiments/RESULTS_SUMMARY.md) · [历史复现脚本](https://gitcode.com/Agent_RSI/CO-RSI/tree/9286314358a0e5c60f788bbc72f62052c6d6e9a1/experiments/jev_model_rsi)

| 权重 | DataJevBench 准确率 | DataJevBench ECE | HarnessJevBench Hard | HarnessJevBench Soft TV |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.5-4B 基础模型 | 57.80%（289/500） | 0.1740 | 53.81% | 0.3918 |
| 选中快照 | 61.60%（308/500） | 0.1362 | 53.56% | 0.3796 |

历史结果对应原权重、题池构建、运行预算和评估器版本。需要复测时按归档确认这些输入。
