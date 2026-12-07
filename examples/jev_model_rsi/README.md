# JEV 模型演进

本例生成便携 JEV 初始权重、训练题池、评估清单和 Recipe，并通过 `evaluation.benchmark.use: jev` 选择 HarnessJevBench 与 DataJevBench 的联合评分器。训练器在 CPU 上运行，模型权重保存在内容寻址的 BlobStore 中，候选快照通过 `model/checkpoint_ref.json` 引用权重。

在已安装 CO-RSI 的 Python 环境中执行以下命令。选一个新的工作目录保存本次输入和归档。

```sh
python -m examples.jev_model_rsi.prepare ./jev-demo
corsi run --recipe ./jev-demo/jev_e2e_recipe.yaml --output ./jev-demo/run --audit-final
corsi report --output ./jev-demo/run --format json
```

运行在 Val 上决定是否准入候选，终态审计在 Test 上评分。训练回执记录去污染结果、权重谱系与训练步数。便携后端的 GPU 时间为零。

## LiteAgent 联合演进与 GPU 后端

[联合消融准备脚本](../../experiments/model_harness_rsi/hybrid_coevolution/README.md)生成 LiteAgent 和 JEV 的分阶段 Recipe。容器执行需要启用 Broker 的 `liteagent_jev_service` 能力。通过 Broker 进程的 `CORSI_BROKER_JEV_HOST` 配置网关可到达的模型宿主，并通过 Recipe 的 `jev_bind_host` 选择宿主监听地址。Broker 为每次任务转发该评估会话的端口，LiteAgent Rail 使用会话令牌调用对应候选的 JEV 模型。

[Qwen JEV 训练配方](jev_4b_model_rsi_recipe.yaml)依赖外部权重、数据和 GPU 环境。[Causal LM 与 verl 验证入口](../../experiments/model_harness_rsi/causal_verl_smoke/run_verl_e2e_smoke.py)提供本地替身与外部训练环境的入口。

## 从 wheel 运行 LiteAgent 与 JEV 联合案例

在能访问 Docker 的宿主机上，使用当前 CO-RSI LiteAgent Task 镜像。示例启动真实 Broker、便携 JEV 和本地 Chat Completions 替身，并将三轮阶段结果、训练轨迹和最终 Test 写入 `run`。选择一个新的输出目录。

```sh
python -m examples.jev_model_rsi.run_hybrid ./hybrid-demo \
  --task-image <liteagent-image> --docker-host host.docker.internal
corsi report --output ./hybrid-demo/run --format json
```

如果 Docker 网关通过其他主机名访问宿主机，替换 `--docker-host`。参考结果为 Harness 准入、模型准入、第二个 Harness 候选被 Gate 拒绝，最终 Test 全部正确。替身用固定任务和响应验证流程，真实模型的效果由联合消融配置评估。
