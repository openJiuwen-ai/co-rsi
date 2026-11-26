# JiuwenSwarm Harness 自检

使用内置 Hello World 检查 JiuwenSwarm 的 Target 入口。该实验执行一道 Test 题，报告记录评分和模型用量。

在仓库根配置模型环境后运行。[配置模型](../../docs/zh/tutorial/01-first-evolution.md#准备案例和运行环境)

```sh
corsi doctor --experiment builtin:hello_world/jiuwenswarm.yaml
corsi evaluate --config builtin:hello_world/jiuwenswarm.yaml --output runs/jiuwenswarm-smoke
```

HotpotQA 可用自备 JSONL 执行。旧 `jiuwenswarm-hotpotqa-smoke.yaml` 使用 FlashRSI 切分，历史文件和输入定义见 `9084a0fa`。

[配置 JiuwenSwarm](../../docs/zh/how-to/install.md) · [使用自己的问答数据](../../docs/zh/tutorial/01-first-evolution.md#使用自己的问答数据)
