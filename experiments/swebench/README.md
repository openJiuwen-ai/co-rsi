# SWE-bench 双轨迹演进

本组配方用 SWE-bench 官方评分器评估 JiuwenSwarm 提交的补丁。自主组根据自己的 Train 轨迹演进。双轨迹组还会对同一批 Train 题生成并冻结 DSH 参考轨迹。Validation 用于准入，Test 用于最终审计。

## 快速开始

在 Linux 控制器上准备 Docker、SWE-bench 4.1.0、PyArrow 和[模型环境](../../.env.example)。JiuwenSwarm 使用 `OPENAI_BASE_URL`、`OPENAI_API_KEY` 和 `MODEL_NAME`。演进配方另使用 `WORKER_MODEL_NAME`。双轨迹配方还使用 `ANTHROPIC_BASE_URL` 和 `ANTHROPIC_API_KEY`，其中 URL 应包含供应商的 Messages 路径前缀。

从仓库根目录运行。基线配方用 `evaluate`，演进配方用 `run --audit-final`，每份配方使用独立输出目录。

```sh
study=experiments/swebench
uv run corsi doctor --experiment "$study/jiuwenswarm-baseline-smoke.yaml" --components
uv run corsi evaluate --config "$study/jiuwenswarm-baseline-smoke.yaml" \
  --output local_runs/swebench/baseline
uv run corsi run --config "$study/jiuwenswarm-trace-comparison-smoke.yaml" \
  --output local_runs/swebench/paired --audit-final
```

首次运行按配方下载固定版本的数据和选中实例的基础提交。使用本机 Docker 时，CO-RSI 自动准备镜像和 Broker，并以只读方式挂载所需产物。双轨迹运行也会为 DSH 子评估准备 Messages 网关。数据和工作区缓存齐全时，可为准备阶段使用 `--offline`。官方评分还可能访问实例镜像和固定提交的依赖文件。

## 选择配方

配方通过 `benchmark.use: swebench` 选择官方评分。固定成员写在 `benchmark.config.instances`，各切分的计数须与 `benchmark.config.counts` 相符。

| 条件 | Smoke | 正式规模 |
| --- | --- | --- |
| 冻结基线 | [配方](jiuwenswarm-baseline-smoke.yaml) | [配方](jiuwenswarm-baseline.yaml) |
| 源码冻结基线 | — | [配方](jiuwenswarm-source-baseline.yaml) |
| DSH Test 冻结基线 | — | [配方](dsh-baseline.yaml) |
| 组件演进 | [配方](jiuwenswarm-component-smoke.yaml) | [配方](jiuwenswarm-component.yaml) |
| 双轨迹组件演进 | [配方](jiuwenswarm-trace-comparison-smoke.yaml) | [配方](jiuwenswarm-trace-comparison.yaml) |
| 源码 AHE 对照 | [配方](jiuwenswarm-ahe-control-smoke.yaml) | [配方](jiuwenswarm-ahe-control-formal.yaml) |
| 双轨迹源码 AHE | [配方](jiuwenswarm-dsh-ahe-smoke.yaml) | [配方](jiuwenswarm-dsh-ahe-formal.yaml) |

组件演进配方在 `agent.environment` 指定进程 Worker 所需的本机 JiuwenSwarm 环境。源码 AHE 需要先用 `corsi agent setup --backend jiuwenswarm-source --directory PATH` 准备固定源码环境。将该目录填到所选配方的 `agent.target.source_environment`，框架按 `artifact_stores` 声明自动挂载产物。使用自备清单或外部 Broker 时，参阅[实验配置](../../docs/zh/reference/experiment-config.md)和 [JiuwenSwarm 源码环境](../../docs/zh/how-to/install.md#jiuwenswarm-源码与-worker)。自备清单中的每题都需提供已发布的 Git 工作区工件。使用外部 Broker 时，需使用支持 `task_workspace_v1` 的 Broker 和包含通用工作区入口的 Task 镜像。

源码 AHE 需要复用历史双轨迹时，把 `trace_reference` 设为 `{archive_env: CORSI_SWEBENCH_PAIRED_ARCHIVE}`，并让该变量指向含 `run/` 和 `dsh-reference/run/` 的完整父归档。该入口同时复用历史 JiuwenSwarm Train 轨迹和 DSH Train 参考，组件演进配方使用其自身的受管 DSH 子评估。

## 比较正式 Test 结果

两个组件演进组各安排 3 轮，每轮使用全部 24 道 Train 题。两个源码 AHE 组各最多执行 4 步。双轨迹组还调整了诊断指令、证据格式和取样或缺题处理，现有配方衡量整套方法的分差。若需单独测量 DSH 证据的贡献，应固定参考归档、选题规则、证据格式和模型设置，仅改变 Diagnose 是否接收 DSH 证据。

源码 AHE 正常结束后，在 12 道 Validation 题上比较初始快照和各个完成 Train 评估的保留快照。同分优先初始快照。每组最多增加 5 次 Validation 评估，即 60 个实例评估，随后仅对选中快照执行 Test。

组件演进组与冻结基线比较，源码 AHE 组与源码冻结基线比较。源码组使用同一份已准备的源码环境和相同的 `source_layout: harness-subtrees`。在准备对照批次时固定实际 Target 镜像内容和模型版本，并核对归档记录。同一个镜像标签可以解析到不同镜像，网关记录的模型名也可能是供应商别名。

```sh
study=experiments/swebench
uv run corsi evaluate --config "$study/jiuwenswarm-source-baseline.yaml" \
  --output local_runs/swebench/source-baseline
uv run corsi run --config "$study/jiuwenswarm-ahe-control-formal.yaml" \
  --output local_runs/swebench/ahe-control --audit-final
uv run corsi run --config "$study/jiuwenswarm-dsh-ahe-formal.yaml" \
  --output local_runs/swebench/dsh-ahe --audit-final
```

正式配方使用相同的 24 道 Test 题、官方评分、单次重复、评估超时和最多 3 次评估恢复重试。基线取 `frozen-test`，演进取最终选中候选的 `test-audit`。比较时要求 24 道题均有官方 `resolved` 结果，记录解题数 / 24 和相对对应基线新增、退步的题数。另行报告缺失结果的题数，待补齐后计算正式成绩。Validation 的单题变化为 8.33 个百分点，组件 Gate 要求保留父本已解的题。Test 的单题变化为 4.17 个百分点，单次运行的分差应按逐题新增和退步解读。

DSH 基线单独评估这 24 道 Test 题，用于和演进后的 JiuwenSwarm 比较最终得分。它使用与双轨迹 Train 参考相同的 DSH Target 配置和提示词，运行时沿用生成 Train 参考时的模型和 Messages 供应商。

```sh
uv run corsi evaluate --config experiments/swebench/dsh-baseline.yaml \
  --output local_runs/swebench/dsh-baseline
```

## 查看结果与恢复

使用 `corsi report --output DIR` 查看 Test 完整性、分数和用量。双轨迹组的参考结果位于 `dsh-reference/`。比较同规模的基线、自主组和双轨迹组时，使用同一演进方法下的三个目录。

```sh
uv run python -m corsi.views.swebench_comparison \
  --baseline local_runs/swebench/baseline --autonomous local_runs/swebench/autonomous \
  --paired local_runs/swebench/paired --output local_runs/swebench/comparison.json
```

比较报告核对任务和评分条件，并列出归档里实际观察到的 Target 镜像、模型名及本机 Broker 镜像。报告保留逐题分差，并标明模型名或镜像不匹配、证据缺失、Validation 不完整和同快照重评。报告的已知调用和 Token 包含主归档中的 Worker、Target 及计量到的重试。报告以已提交 Recipe 核对 DSH 参考子归档的身份和逐题证据，再将其用量计入双轨迹组。只有外部历史引用时，报告保留冻结身份，DSH 用量和双轨迹组总量为空。另起目录的失败尝试需按 run ID 汇入整个批次的用量，共用的参考归档按同一个 run ID 计一次。成本缺失时金额为空。Gate 的 Token 阈值用于当轮 Validation，报告另用相同阈值描述 Test 评分 Token 比例。

`python -m corsi.reports.swebench_evolution_summary --help` 列出演进汇总输入，`python -m corsi.reports.swebench_pilot --help` 列出先导运行报告输入。

中断后使用原输出目录。基线用 `corsi evaluate --resume --output DIR`，演进用 `corsi run --resume --output DIR --audit-final`。恢复沿用归档中的配方和运行身份。 旧版归档可作为经校验的历史双轨迹参考。继续执行旧版运行时，请使用创建该归档的版本。
