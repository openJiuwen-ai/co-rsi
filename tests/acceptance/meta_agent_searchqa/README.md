# Meta Agent 的 SearchQA prompt 修复验收

检验外层能否从真实 Train 反馈识别错误 prompt，并通过受管候选、Filter、Gate 完成修复。

固定 seed=42，使用经过来源摘要验证的 SkillOpt SearchQA 数据：2 Train、4 Validation；数据协议要求另保留 1 Test，但本实验不执行 Test。初始 system prompt 强制忽略上下文并回答 BANANA。关闭 meta 的对照运行 1 轮，开启 meta 的实验运行 5 轮；二者都使用 `meta_prompt_repair` Optimize。该 Optimize 不自主调用模型，没有外层提案时保持不变，因此这项验收不用于比较普通自主演进算法的性能。

Target 是读取指定快照的单轮真实文本调用，不使用工具 Harness。正式 SearchQA Benchmark 负责评分；外层只得到当前保留 prompt、Train 公开输入、回答、评分和保留成绩摘要。外层最多调用 1 次、4096 输出 token；Target 累计最多 40 次、每次 2048 输出 token。代理保留真实请求计数与后端 usage，不保存凭据。

代理始终使用系统可信 CA 校验上游 TLS，不接受模型配置中关闭证书校验的选项。自建 CA 可通过标准 `SSL_CERT_FILE` 或 `SSL_CERT_DIR` 指定；证书校验失败会使本次调用失败，不降级到不校验连接。

在已安装仓库依赖的新容器中显式运行此验收。按下表挂载源码、输入和输出目录。

| 容器路径 | 内容 |
| --- | --- |
| `/workspace` | 仓库源码，只读 |
| `/raw` | 来源摘要匹配的 SearchQA raw 数据目录，只读 |
| `/model` | 现有 config.yaml 和 .env，只读；模型项位于 models.defaults[0].model_client_config |
| `/evidence` | 本次专用输出目录，可写 |
| `/saved`（可选） | 同一冻结实现、已完成对照和尚未启动实验的归档，只读 |

在容器内执行以下命令。

```sh
PYTHONPATH=/workspace:/workspace/src python -m tests.acceptance.meta_agent_searchqa.run_acceptance
```

脚本把源码复制到 `/tmp/corsi-meta`，在 `/tmp/acceptance` 准备数据和运行目录。脚本先执行 `doctor` 和 `prepare`，再运行两个组。复用 `/saved` 时，CLI 核对冻结的 Target 模块路径，脚本沿用原代理端口和累计请求账本。对采用旧入口 `experiments.meta_agent_searchqa.target` 准备的归档，使用生成该归档的仓库版本。

通过条件为：对照实际按坏 prompt 回答；外层给出局部修复；只有一份热修复并有轮次采用证据；候选通过原 Gate；正式保留 F1 高于对照；观察窗口写入 improved。输出 `result.json`、`model-calls.json`、两个运行归档及 monitor 经验事件。无变化轮次的曲线点沿用保留成绩，不视为新增的独立验证测量。
