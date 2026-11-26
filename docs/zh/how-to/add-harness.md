# 接入 Harness

在注册项声明后端支持的 Target 或 Worker 角色，登记种子、提示词、工具与执行环境。用选择该后端的配方运行 agent plan，检查角色绑定，再执行一次对应调用并核对回执。

[注册与资源约定](../../../src/corsi/agents/AGENTS.md)

## 确定执行角色

要让候选回答 Benchmark 提供的题目，在 Target 中接收指定快照和任务，把回答或产物交回评分器。要让演进阶段调用新后端，在 Worker 中接收调用请求，交回后端结果和用量回执。同一后端可以支持两种角色，分别验证。

## 验证绑定和执行

用一份选择新后端的实验配置替换下面的路径。先在 plan 输出里核对 Harness 名称、角色和执行环境，再执行对应的受管调用。

```sh
uv run corsi agent plan --config ./experiment.yaml
uv run corsi doctor --experiment ./experiment.yaml
```

Target 可用一题固定答案的 Benchmark 执行基线，核对实际回答和得分。Worker 用包含诊断或修改阶段的演进配方执行一次调用，从报告定位该阶段的结果和实际用量。
