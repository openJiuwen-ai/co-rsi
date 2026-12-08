# 研究实验

每个目录对应一个研究问题，目录下每份 YAML 对应一个可独立运行的条件。各研究的 README 说明配对关系、运行命令和结果核对方式。运行依赖与输出阅读方式见 [Co-RSI 使用指南](../README.md)。

| 实验 | 研究问题 |
| --- | --- |
| [阶段性实验结果总汇与分析](RESULTS_SUMMARY.md) | Model RSI、HotpotQA `Test=100`、`BFCL-v3` 与 `verl` 自回归 RL 的汇总指标及预期研判 |
| [Harness 演进方法比较](harness-method-comparison/README.md) | 同一任务上，不同演进方法的 Test 表现和消耗如何变化 |
| [冻结 Harness 跨数据集迁移](transfer/README.md) | 在源任务选出的资源能否改善目标任务上的表现 |
| [SWE-bench 双轨迹演进](swebench/README.md) | 同题 DSH 轨迹能否帮助 JiuwenSwarm 改进仓库修复表现 |


- [LiteAgent 与 JEV 联合消融](model_harness_rsi/hybrid_coevolution/README.md)
- [单模型 JEV 配方](../examples/jev_model_rsi/jev_4b_model_rsi_recipe.yaml)
- [Causal LM 与 verl 验证入口](model_harness_rsi/causal_verl_smoke/run_verl_e2e_smoke.py)
