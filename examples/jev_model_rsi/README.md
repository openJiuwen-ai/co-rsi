# JEV 模型演进

## 4B JEV 模型演进

[4B 配方](jev_4b_model_rsi.yaml) 使用外部模型权重、题池和 GPU 环境。准备材料与盲评步骤见 [4B JEV 研究](../../docs/research/jev_model_rsi/README.md)。

## LiteAgent 与 JEV 联合演进

联合案例按 Harness → Model → Harness 运行三次尝试。准备入口生成 LiteAgent 种子、便携 JEV 权重、题目与 `harness_model_hybrid.yaml`，配方来自 [联合演进模板](harness_model_hybrid.yaml)。准备时将 `task/` 下的八道题按原切分复制到运行目录的 `datasets/`。请使用新的工作目录。Model 阶段从上一阶段的反馈轨迹构造训练数据，候选权重通过快照中的模型引用交给下一阶段评估。

在已安装 CO-RSI 且可以访问 Docker 的宿主机上，使用当前 CO-RSI LiteAgent Task 镜像。若从源码构建，可在仓库根目录执行以下命令。

```sh
docker build --target framework -f containers/agents/Dockerfile -t corsi-hybrid-liteagent:local .
```

准备可用的模型服务，并在环境中设置 `CORSI_EXAMPLE_API_KEY`、`CORSI_EXAMPLE_BASE_URL` 和 `CORSI_EXAMPLE_MODEL`。Broker 需允许所选 Task 镜像及模型，并启用 `liteagent_jev_service`。将 `CORSI_BROKER_JEV_HOST` 设为容器能访问的模型宿主地址，使用已有 Broker 时设置 `CORSI_BROKER_URL` 和 `CORSI_BROKER_SECRET_FILE`。[运行环境说明](../../docs/zh/how-to/manage-runs.md)

```sh
python -m examples.jev_model_rsi.prepare_hybrid ./hybrid-demo --task-image corsi-hybrid-liteagent:local
corsi run --recipe ./hybrid-demo/harness_model_hybrid.yaml --output ./hybrid-demo/run --audit-final
corsi report --output ./hybrid-demo/run --format json
```

从报告读取三个阶段的准入结果、最终选中快照和 Test 得分。实际表现取决于模型回答和训练结果。

[联合消融研究](../../docs/research/hybrid_coevolution/README.md)维护 G0–G4 研究条件及历史结果。[4B JEV 盲评研究](../../docs/research/jev_model_rsi/README.md)维护三层题池、单 GPU 训练和官方盲评。

[Causal LM 与 verl 专项验收](../../tests/acceptance/causal_verl_smoke/README.md)提供本地替身和外部训练环境的验证入口。
