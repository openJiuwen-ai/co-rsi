# HyperAgents (DGM-H)

本目录实现论文 *HyperAgents*（[arXiv:2603.19461](https://arxiv.org/abs/2603.19461)，官方仓库 [facebookresearch/Hyperagents](https://github.com/facebookresearch/Hyperagents)）中的 **DGM-Hyperagents (DGM-H)** 在 CO-RSI 中的受管演进版本。

## 使用

提供以下两种接入方式（均需非空 `train` / `val` 切分，且在 `Scope` 中声明可编辑的 Task Agent 资产与 Meta Agent 资产路径）：

1. **单文件实验配置（推荐）**：在实验 YAML 中配置 `orchestrator.use: hyperagents` 与 `evolution.strategy: hyperagents`，完整 LiteAgent/SearchQA 示例见 [liteagent-searchqa-hyperagents.yaml](../../../examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-hyperagents.yaml)。
2. **Recipe 组合**：将 [recipe.yaml](recipe.yaml) 合入完整 Recipe，按需覆盖 `orchestrator.config` 与 `orchestrator.operators`（默认绑定 `hyperagents_meta_reflect` + `direct_llm_patch` + `resource_guard`）。

准备好 Python 环境、数据、Docker（构建框架镜像 `corsi-corsi:latest`）与模型环境变量（`OPENAI_API_KEY`、`OPENAI_BASE_URL`、`MODEL_NAME`、`WORKER_MODEL_NAME`，可在项目根目录 `.env` 或环境中配置）后，执行自检并启动运行：

```sh
corsi doctor --experiment examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-hyperagents.yaml --components
corsi run --config examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-hyperagents.yaml --output local_runs/searchqa/hyperagents --audit-final
```

若运行中断，可通过原输出目录续跑（自动复用已提交的 generation 与调用记录，不重复扣费）：

```sh
corsi run --resume --output local_runs/searchqa/hyperagents --audit-final
```

结束后查看结构化报告：

```sh
corsi report --output local_runs/searchqa/hyperagents --format json
```

运行成功时，报告中的 `selected_version` 非空，其对应的 Validation 评估 `complete: true`；启用 `--audit-final` 时，还应确认最终 Test 评估完整。尝试记录中的 `no_change`、`rejected_filter` 或 `rejected_gate` 表示该代提案未被采用，属于正常演进淘汰而非运行失败；运行结束不保证分数一定提升。

示例配置 [liteagent-searchqa-hyperagents.yaml](../../../examples/searchqa_harness/variants/liteagent-sampled/liteagent-searchqa-hyperagents.yaml) 使用 Train 32 / Validation 16 / Test 32、10 代、两级分层 Train 评估 `8 → 32`，与同目录下的 `liteagent-searchqa-dgm.yaml` 保持相同任务、切分与模型，可直接用于公平对照。

## 核心机制

1. **元认知自修改（Metacognitive Self-Modification）**：候选快照同时受管 **Task Agent 资产**（如 `prompts/system.md`）与 **Meta Agent 资产**（由 `meta_agent_paths` 指定，默认 `prompts/meta_agent.md`，可扩展包含持久记忆文件如 `prompts/meta_memory.md`）。每代反思时，`hyperagents_meta_reflect` 从当前选中父本快照中动态读取该父本演化出的 Meta Agent 策略与记忆（初始快照未包含时回退到官方极简指令 `Modify any part of the codebase at '{repo_path}'.`），结合整个 Archive 的仅 Train 评估摘要、祖先补丁链与 `iterations_left`，共同演进 Task Agent 与 Meta Agent 自身。
2. **动态前沿中点父本采样**：默认 `parent_selection: score_child_prop`、`parent_score_split: val`（严格对齐官方 `select_parent` 在有 `val` 切分时消费 Validation **汇总标量分**，同时 Meta Agent 反思与 Archive 摘要严守仅 Train 公开反馈、不暴露任何 Val 逐题信息或 Test 数据；亦支持配置 `parent_score_split: train` 节省每代 Val 评估开销）。动态计算当前有效 Archive 中 Top-\(k\)（默认 \(k=3\)）得分均值作为中点 \(\alpha_{\text{mid}}\)，按 \(s_i = \frac{1}{1 + e^{-\lambda(\alpha_i - \alpha_{\text{mid}})}}\)（默认 \(\lambda = 10\)）与后代惩罚相乘采样父本；`child_penalty_mode` 默认 `exp_cubic`（严格对齐官方 `utils/gl_utils.py` 的 \(\exp(-(n_i / 8)^3)\)），亦支持 `inverse`（对齐论文 Appendix A.2 的 \(\frac{1}{1 + n_i}\)）。另支持 `score_prop`、`best`、`random`、`latest`。
3. **两级分层 Train 评估与得分折算**：默认先在 `staged_eval_samples` 题上评估；超过 `staged_eval_threshold` 后触发剩余 Train 全量评估（`run_full_eval = true`）。未触发全量评估的节点仍可入库作为垫脚石，但在父本选择与排名时自动按 `staged_eval_frac` 折算得分（严格对齐官方 `get_saved_score`）。
4. **消融基线与迁移开关**：支持官方 `run_baseline: no_selfimprove`（固定使用 `root` 的初始 Meta Agent 策略，并在校验层拒绝任何修改 `meta_agent_paths` 的候选）与 `run_baseline: no_archive`（强制 `parent_selection: latest` 且 Meta Agent 上下文仅保留直接父本而非全量 Archive），以及 `reset_task_agent` / `reset_meta_agent` 首代迁移消融开关。

## 与原论文 / 官方仓库未完全对齐项

官方仓库中的容器编排、Git 补丁应用、模型客户端、绘图脚本与领域评测代码（`utils/docker_utils.py`、`agent/llm*.py`、`domains/`、`analysis/`）均由 CO-RSI 底座与 Benchmark/Target 适配器承接。

在演进算法核心部分，以下仅保留 3 类合法豁免项，其余均已严格对齐：

| 未对齐的内容 | 豁免类别与原因 | 如果要对齐需要做的事情 |
| --- | --- | --- |
| **1. 可执行 Python 级自指 Meta Agent（`meta_agent.py` 动态沙箱 Worker 执行）** | **底座能力暂不支持**：CO-RSI 当前底座的 Worker 在轮次级静态绑定，不支持在单次 Optimize 中动态加载历史父本快照内的任意可执行 Python `meta_agent.py` 源码实例化为受管 Worker 并独立归因计量；本次采用「受管快照内共演化 Task + Meta 策略/记忆资产」实现元认知自修改。 | **底座能力补齐**：先按 `corsi-design` 设计并补齐底座「动态候选 Worker 源码装载与计量归因」能力（涉及 `src/corsi/orchestration/native_worker.py`、Broker 源码挂载与镜像入口），再在 HyperAgents 中新增可执行代码级自指 Optimize 绑定。 |
| **2. 可编辑父本选择源码（`edit_select_parent: true` 动态执行 `select_next_parent.py`）与跨 Archive 集成（`optimize_option` 含 `ensemble`）** | **底座能力暂不支持**：动态执行候选快照内的任意 Python `select_next_parent.py` 需要沙箱内动态代码执行原语；跨 Archive `ensemble.py` 需要评估引擎支持聚合多个历史快照的预测文件并重新送交 Benchmark 评分（注：原论文主实验默认关闭两项，采用固定父本选择与 `optimize_option="only_agent"`）。 | **底座能力补齐**：在底座补齐受管沙箱动态函数执行及多快照预测聚合评估协议后，再扩展 `edit_select_parent` 与 `ensemble` 模式。 |
| **3. 原论文评测 Benchmark（Polyglot、Paper Review、Genesis、IMO Grading）** | **独立数据集接入**：原论文在 Polyglot、Paper Review、Genesis 机器人奖励设计与 IMO 证明评分上评测；CO-RSI 已内置 `searchqa`、`swebench`、`aime`、`hotpotqa` 等通用 Benchmark，尚未内置上述 4 个领域。 | **Benchmark 补齐**：若需复现原论文特定领域实验，按 `corsi-adapter` 单独接入对应 `adapters/benchmarks/<domain>/` 并完成离线与真实验收。 |

## 与原实现的其他合理适配说明

除上表外，以下属于向 CO-RSI 工程契约对齐的合理适配，不属于能力缺失：

1. **终态完整 Validation 选优与评估复用**：当 `parent_score_split: val`（默认，严格对齐官方）时，每代有效候选已执行完整 Validation 评估，终态选优直接复用已有 Validation 报告不重复扣费；当选择 `parent_score_split: train` 时，演进期仅基于 Train 分层评估推进 Archive，结束后在完整 `val` 上对 `root` 与 Train 折算得分排名前 `max_val_candidates` 的有效归档候选做正式选优（`finish_selected(..., selected_evaluation=...)`）。两种模式下，Meta Agent 诊断与 Archive 摘要均严守仅 Train 公开反馈。
2. **显式随机种子与受管断点续跑**：官方使用全局 `random` 与 `archive.jsonl` 追加文件；本实现按代数派生确定性 `random.Random(seed + gen * 997)`，并通过 CO-RSI 稳定调用键与 `commit_round` 持久化实现无重复扣费的 `--resume` 恢复。
3. **双后代惩罚公式兼容**：官方源码 `utils/gl_utils.py` 使用 `exp(-(n / 8)^3)`，而论文 Appendix A.2 写为 `1 / (1 + n)`；本实现通过 `child_penalty_mode` 同时支持两者，并默认对齐官方源码 `exp_cubic`。

## 关键配置项

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `max_generation` | `10` | 最大演化代数 |
| `parent_selection` | `score_child_prop` | 父本采样方式：`score_child_prop` / `score_prop` / `best` / `random` / `latest` |
| `parent_score_split` | `val` | 父本采样使用的汇总标量分切分：`val`（对齐官方 `select_parent`）或 `train`（仅终态跑 Val） |
| `child_penalty_mode` | `exp_cubic` | 后代惩罚公式：`exp_cubic`（官方代码 `exp(-(n/8)^3)`）或 `inverse`（论文 `1/(1+n)`） |
| `top_k_midpoint` | `3` | 动态前沿中点选取的 Top-\(k\) 归档数 |
| `sigmoid_scale` | `10.0` | Sigmoid 分数权重陡峭系数 \(\lambda\) |
| `skip_staged_eval` | `false` | 是否跳过小样本分层评估直接跑全量 Train |
| `staged_eval_samples` | `10` | 第一阶段小样本评估题数 |
| `staged_eval_threshold` | `0.0` | 触发全量 Train 评估的分数阈值（配合 `staged_eval_strict_gt` 控制 `>` 或 `>=`） |
| `run_baseline` | `null` | 消融基线：`null`（完整 DGM-H）/ `no_selfimprove` / `no_archive` |
| `meta_agent_paths` | `["prompts/meta_agent.md"]` | 快照中归属 Meta Agent 的可演化策略/记忆文件路径列表 |
| `reset_task_agent` / `reset_meta_agent` | `false` / `false` | 首代迁移消融开关 |
| `max_val_candidates` | `5` | 最终完整 Validation 选优的候选上限 |
