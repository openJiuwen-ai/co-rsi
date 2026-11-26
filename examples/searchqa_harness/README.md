# SearchQA Harness 示例

本案例用同一组 Test 题比较初始 MiniAgent Harness 与演进选中的版本。[CLI 用户指南](../../docs/zh/tutorial/01-first-evolution.md) · [WorkSwarm 用户指南](../../docs/zh/how-to/run-in-workswarm.md)

## 固定数据和配置

`evaluate` 与 `run --audit-final` 共用 [SearchQA 配方](searchqa.yaml)。配方使用固定版本的 SkillOpt 2000，按 seed 42 选择 32 道 Train、16 道 Validation 和 32 道 Test，并使用 SearchQA Hard/F1 评分。 [数据源描述](../../src/corsi/adapters/benchmarks/searchqa/assets/source.json) · [评分许可](../../Third_Party_Open_Source_Software_Notice.txt)

wheel 的正式名称为 `builtin:searchqa/searchqa.yaml`。兼容名称 `builtin:searchqa/searchqa.yaml` 展开为原来的零次尝试配置，`builtin:searchqa/searchqa.yaml` 继续展开为演进配置。依赖旧 `extends` 的配置用 `corsi migrate-experiment OLD NEW` 转成单文件。

官方演进按一个 Train epoch 训练，批量上限为 8，尾批保留。若要按固定次数做小规模对照，复制演进配方并调整题量，将 `training` 设为 `null`、`loop.max_attempts` 设为 `1`，再将 `orchestrator.operators.rollout` 整段替换为 `{use: full_or_random_sampler}`。两条命令共用此文件。

在 WorkSwarm 中使用官方演进模板的 epoch 训练时，在高级 YAML 中保留模板的 `training` 和 `EpochBatchSampler` 配置，将 `loop.max_attempts` 留为 `null`。若两份报告的比较条件需要进一步确认，可在各自的 `input/dataset/manifest.json` 核对 Test 成员和评分协议，并在报告中核对初始快照与答题模型。

## 模型与运行环境

启动本机 Docker，并在执行命令的目录创建 `.env`，填写下表中的模型配置。已有配置文件时，将 `CORSI_MODEL_ENV_FILE` 指向该文件的绝对路径。

| 环境变量 | 使用方 |
| --- | --- |
| `OPENAI_BASE_URL` | 答题模型和 Worker 的服务地址 |
| `OPENAI_API_KEY` | 模型服务凭据 |
| `MODEL_NAME` | 基线与演进共用的答题模型 |
| `WORKER_MODEL_NAME` | 演进中分析反馈和生成候选的模型 |

WorkSwarm 从「API 与模型」保存答题配置，单独指定 Worker 时可更新本机的 `local_runs/.rsi_lab/model.env`。首次运行需要获取并校验题库。已有缓存时 CLI 可使用 `--offline`。

输出目录中的 `input/dataset/manifest.json` 保存固定题目成员和协议，`README.md` 是运行报告，`changes.md` 记录演进产生的资源差异。恢复和报告用法见 [CLI 用户指南](../../docs/zh/tutorial/01-first-evolution.md#恢复或另开一次运行)。

可选的 [RRSI 演进示例](variants/miniagent-rrsi.yaml) 使用自己的任务条件。 [RRSI 运行说明](../../docs/zh/how-to/configure-rrsi.md)

要验证官方 Codex、DSH、Pi 或 Claude Code 的安装与运行链路，使用[单题自检](../hello_world/README.md)。
