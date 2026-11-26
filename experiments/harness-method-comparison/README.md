# Harness 演进方法比较

在同一任务与评分协议下，比较组件演进、GEPA、ACE、OPRO 和 AHE 对 Test 表现、失败数和模型用量的影响。每份 YAML 是一个独立条件，数据来源、模型环境变量、编辑范围和预算均在文件内。

## 1 选择同一组条件

| 对照 | 配方 |
| --- | --- |
| MiniAgent SearchQA 抽样 | [基线与组件演进](../../examples/searchqa_harness/README.md)、[ACE](miniagent-searchqa-ace.yaml)、[GEPA](miniagent-searchqa-gepa.yaml)、[OPRO](miniagent-searchqa-opro.yaml)、[AHE](miniagent-searchqa-ahe.yaml) |
| MiniAgent SearchQA 全量题池 | [基线](miniagent-searchqa-baseline-full.yaml)、[ACE](miniagent-searchqa-ace-full.yaml)、[GEPA](miniagent-searchqa-gepa-full.yaml)、[OPRO](miniagent-searchqa-opro-full.yaml)、[AHE](miniagent-searchqa-ahe-full.yaml) |
| JiuwenSwarm SearchQA 抽样 | [基线](jiuwenswarm-searchqa-baseline.yaml)、[组件演进](jiuwenswarm-searchqa-component.yaml)、[ACE](jiuwenswarm-searchqa-ace.yaml)、[GEPA](jiuwenswarm-searchqa-gepa.yaml)、[OPRO](jiuwenswarm-searchqa-opro.yaml)、[AHE](jiuwenswarm-searchqa-ahe.yaml) |
| JiuwenSwarm 提示词编辑对照 | [SearchQA](jiuwenswarm-searchqa-component-prompt.yaml)，Skill/config只读 |
| AIME 组件演进 | [MiniAgent](miniagent-aime-component.yaml) 与 [JiuwenSwarm](jiuwenswarm-aime-component.yaml) |

同组方法使用相同的初始 Harness、Target 模型及执行预算、数据版本、题目成员和评分协议。记录每种方法的 Worker、可编辑范围和搜索预算。AIME 跨 Harness 比较还应记录各后端的原生资源和接口。要为其他条件补独立基线，可复制同一条件的 YAML，保留 Target、初始资源、Benchmark 和评估设置，使用零次尝试、`training: null`、`mode: baseline`。

SearchQA 的 `-full` 配方使用已发布的完整题池。抽样和全量各组使用各自的基线。

## FlashRSI 对照与可比性

下表给出当前可运行的 SearchQA 条件及历史固定成员条件。比较成绩时先匹配同组输入。

| 条件 | 当前入口 | 可比较的范围 |
| --- | --- | --- |
| 发布题池抽样 | 上表的 SearchQA 抽样条件 | 按输入 manifest 核对同组抽样成员与顺序。 |
| SearchQA 完整发布题池 | 上表的五份 SearchQA 全量配方 | 使用 skillopt2000 与 skillopt_hard_f1。OPRO 当前配置为 3 步、每步 4 个候选，AHE 为 3 步、debugger 最多 8 题，交付按当前通用编排。 |
| FlashRSI 固定成员 | 已退役的 SearchQA、HotpotQA 固定组件配方及冻结迁移 | 固定源集为 100 Train、50 Gate、300 Test。SearchQA 用 text_em_f1，HotpotQA 用 hotpot_answer_em_f1。迁移的 NQ、TriviaQA、MuSiQue 只有 Test，分别为 75、75、30 题。该组结果属于历史实验条件。 |

### 历史基线与主表对照

早期基线先采用 supplied-context、无工具的对照，随后改用可追溯的 SearchQA initial-test 条件。历史决定采用参考指令和初始 Skill、10 轮、16384 输出 Token 上限、300 秒、high reasoning、1 次模型重试，启用受隔离的任务文件工具和模型出口；后续实际试跑经确认由参考 deepseek-v4-flash 改用 DeepSeek-V4.1-Flash-1017。六个基准复用运行条件，各自维护题面和评分。SearchQA 的 SkillOpt Hard/F1、固定包文本 EM/F1 和 HotpotQA 的 answer EM/F1 属于各自协议，HotpotQA 主表的 Joint F1 仍缺少可核对的同口径证据。初始无工具试跑、后续带工具批次、模型替代和当前配方应分别记账。 [原基线依据](../../.agents/agent-docs/designs/archive/D-20261109-1945-corsi-flashrsi-baselines/design.md)

主表对齐专项取 FlashRSI cbba2e081108ae98dad0477d147a36c1499086df 的实验 YAML 与公开版本链，数据使用 gxh_experiment 中 b464e6931189d5da74bd644fc564fed54faf4823 的固定包，manifest SHA256 为 14a81c76d302c66aa786f44da48f01f9b0cba8e1419d631b2526b1959c7735c5。以配方、manifest 和归档核对实际输入，保留原始文件字节及顺序。公开历史缺完整 Worker 初始目录、模型会话及逐单元格 Test 证据；导出的演进末态不能当种子，报告比较需列出差异。 [固定包、对齐表与评审](../../.agents/agent-docs/designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)

| 方法 | 历史研究采用的对齐口径 |
| --- | --- |
| GEPA | 1 epoch、反思批次 3、跳过满分、Pareto、不合并，证据上限 24000，seed 42；提案使用直接文本，额度按实际题池推导。 |
| ACE | offline、1 epoch、batch 1、eval 每 100 步、反思 3、curator 频率 1、playbook 预算 8000、编辑预算 4、证据上限 24000；用周期验证选择交付版本。 |
| OPRO | 5 轮 × 4 条文本候选，同轮共享当前 Train 最佳父本；history 20、threshold 0.1、few-shot 3、证据上限 24000、seed 42。空提案或重复提案保留原终态，同分保留较早版本，按完整且可比的 Train 历史选择交付。 |
| AHE | 最多 5 步，目标分 1，启用 debugger、最多 10 题、证据上限 30000；允许在声明的五类资源内增删，初始与合法保留版本按 selection-dev 对齐目的做独立 Gate 选优。 |

历史 SearchQA ACE/OPRO/AHE 的 Target 上限是 16384/300 秒、Worker 是 32768/600 秒；SearchQA GEPA 及 HotpotQA 四方法分别是 32768/600 秒、65536/900 秒。两角色的模型及实际授权限额分别记载，工具轮数与请求计量分开。具体参数以拟复现的实验配置和原始依据为准，当前 -full 文件的参数见 YAML。方法的通用阶段、产物与选择规则见编排设计。 [历史运行条件](../../.agents/agent-docs/designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md) · [编排设计](../../.agents/agent-docs/designs/active/D-20261116-1028-evolution-orchestrator/design.md)

复现仓内条件时，从上表选择数据与方法，按下文准备、预检并运行，保留冻结配置、数据计划、初始快照、模型标识、预算与评分协议。历史源条件与目标迁移见对应 README。 [目标基线与迁移](../transfer/README.md)

## 2 装配并运行

Jiuwen抽样使用32/16/32、seed42，保留本批已验证条件：component为batch8/4次，GEPA为1 epoch/reflection3/最多11次，ACE为1 epoch/batch8，OPRO为4轮×4候选并使用完整Train32评分，AHE为4步/debugger8/已有MiniAgent编辑器30轮。普通Worker输出32768/600秒，AHE编辑阶段为1200秒；Target输出16384/300秒/10轮/11次HTTP。模型引用`MODEL_NAME`、`WORKER_MODEL_NAME`，累计Token/费用限额为null。prompt/skill/config是当前真实加载范围，不开放tool/code。

这些YAML已迁入schema3，直接声明远程当前编排与算子；不恢复旧方法包装器。历史批次验证针对其冻结代码与镜像，新合并版本须重建镜像并使用新输出目录；不能将旧结果直接称为新版本真实验证。

在仓库根目录配置模型并启动本机 Docker。基线命令使用 `evaluate`，演进命令使用 `run --audit-final`。 [环境准备](../../docs/zh/how-to/install.md#从源码安装)

```sh
study=experiments/harness-method-comparison
uv run corsi evaluate \
  --config "$study/miniagent-searchqa-baseline-full.yaml" --output local_runs/searchqa/baseline
uv run corsi run \
  --config "$study/miniagent-searchqa-ace-full.yaml" --output local_runs/searchqa/ace --audit-final
```

运行前执行 `uv run corsi agent plan --config FILE` 查看答题 Harness、演进 Worker 和各自镜像。用 `uv run corsi doctor --experiment FILE --components` 核对组件与运行环境。JiuwenSwarm AHE 使用 MiniAgent 编辑，每步按数据计划的顺序评测完整 Train，debugger 单独限制诊断题数。要使用已安装的本机 Worker，可将 `agent.worker.container_image` 设为 `null`，并为外部 Worker 指定 `agent.worker.environment`。 [JiuwenSwarm 自检](../../examples/jiuwenswarm_harness/README.md)

```sh
uv run corsi evaluate \
  --config "$study/jiuwenswarm-searchqa-baseline.yaml" --output local_runs/jiuwenswarm/searchqa/baseline
uv run corsi run \
  --config "$study/jiuwenswarm-searchqa-component.yaml" --output local_runs/jiuwenswarm/searchqa/component --audit-final
```

可替换为同组gepa/ace/opro/ahe配置，各保留独立输出目录。公开镜像为`corsi-jiuwenswarm:latest`；严格复现时固定镜像标签或摘要，并同步Broker许可。已有缓存可增加`--offline --dataset-cache <本机题库缓存目录>`。基线`evaluate`仅评Test；零次尝试的`run`仍包含Validation baseline。

### 2.1 历史数据源

旧固定包与 FlashRSI 发布题池的活动配方已退役。历史发布题池来自 `RUC-NLPIR/FlashRSI@8e226b748e648d4e001cf247f255cfb9eb752292`。各数据集来源、校验值与切分记录见 `9084a0fa:src/corsi/adapters/benchmarks/context_qa/assets/sources.json`。保留每组原题面、成员和顺序时，使用产生记录的原版本。新实验由作者准备切分文件并选择评分协议。 [输入格式与迁移说明](../../docs/zh/tutorial/01-first-evolution.md#使用自己的问答数据)

## 3 比较结果

打开每次运行的 `README.md`，确认 Test 已完成，再比较最终分数、失败数和已知 Token。`changes.md` 展示选中版本改动。用镜像内的 `/opt/corsi-build/tools/verify_experiment_pair.py` 核验基线和候选的配对条件。 [冻结迁移实验](../transfer/README.md)
