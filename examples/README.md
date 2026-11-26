# 官方示例

从下表选择案例。每个案例目录包含运行配置和说明，初始材料随案例保存或由框架按固定版本准备。

| 案例 | 初始材料和运行结果 |
| --- | --- |
| [SearchQA Harness](searchqa_harness/README.md) | 用固定题池评测初始 Harness，或演进后比较 Test。 |
| [Hello World 自检](hello_world/README.md) | 用同一道 Test 题检查 Codex、DSH、Pi 与 Claude Code |
| [JiuwenSwarm HotpotQA 自检](jiuwenswarm_harness/README.md) | 检查原生后端和受管环境，执行一次独立评估 |
| [论文修订](paper_refinement/README.md) | 修订 LaTeX 论文，查看编译检查、裁判结果和选中版本 |
| [CANNBench 昇腾算子](cannbench_operator/README.md) | 选择已有算子工程或 brief，查看官方评测与选中版本 |

[研究实验](../experiments/README.md)提供多组比较所需的配置及汇总方式。通过 wheel 使用内置 benchmark 时，配置选择和单文件 YAML 示例见 [SearchQA 案例](searchqa_harness/README.md)。

## 旧内置配置

`builtin:searchqa/baseline.yaml` 和 `builtin:searchqa/evolution.yaml` 继续指向官方案例。其他 Benchmark 使用 [研究实验](../experiments/README.md) 中的配置或自定义 YAML。
