# CANNBench 专用算子

默认配方使用 MiniAgent 查证并形成诊断，使用独立的 WorkSwarm 会话交付源码。两个阶段通过一份绑定父本的报告交接。

| 阶段 | 注册名 | 实现 | 专用规则 |
|---|---|---|---|
| diagnose | `cannbench_plan` | `CANNBenchDiagnoser` | 只读父本，结合逐例反馈/历史/知识形成具体方案 |
| optimize | `cannbench_implement` | `CANNBenchMutator` | 校验父本绑定的方案，再由独立会话实现 |
| optimize | `cannforge_product` | `CannforgeProductMutator` | 固定算子、CANN 知识卡、完整源码交付 |
| filter | `cannbench_product` | `ProductFilter` | 要求 build.sh/setup.py/cann_bench 接口 |
| gate | `cannbench_product` | `ProductGate` | 官方正确性、同条件比较、默认 1.5% 评分增益 |

显式加载专用目录：

```python
from library.operators._domain_registry import cannbench_registry
from corsi.kernel.recipe import load_recipe

catalog = cannbench_registry()
specialized = catalog.list(scope="specialized")
generic = catalog.list(scope="generic")
recipe = load_recipe("recipe.yaml", registry=catalog)
```

该目录包含默认通用注册项以便组装完整链路，五项专用算子标记为 `scope="specialized"`。单独 `builtin_registry()` 只含通用项。配方按阶段引用 `library.operators.<阶段>.cannbench`。

## 默认两阶段 Agent

`cannbench_product.build_recipe` 装配 `CANNBenchDiagnoser` 和 `CANNBenchMutator`。诊断可按需查询阶段历史、准备好的知识卡、Scope 可见的父本和受限测量。返回的 `DiagnosisReport` 使用 `summary` 提供可读摘要，`findings` 保存证据引用，`plan` 保存选定方案。

实施阶段校验候选父本及方案执行字段。模型接收选定方向、数据流、实施步骤、约束和资料引用。平台按真实源码差异生成候选，再由 Filter、Benchmark 和 Gate 检查与接纳。默认配方、历史查询和测量参数见[现行契约](../../.agents/agent-docs/specs/corsi/S_17_cannbench-product-tuning.md)。

`--model` 配置实现模型。省略 `--diagnosis-model` 时使用相同的模型名称，两个会话各自启动。CLI 默认诊断 1800 秒、实施 2400 秒。容器接入和模型配置见[运行镜像](../../containers/cannbench/README.md)。

## 950DT / Ascend C 资源

当前入口仅使用 Ascend C，允许按最高预期收益方向重构算法、整个 kernel、host tiling 和 workspace；原有父本、评分与平台验证边界保持不变。资源入口为 [assets/ROUTING.md](knowledge/assets/ROUTING.md)，`ascendc-perf-optimize` 每轮必读。

在 v1_mvp 根目录，激活现有 Python 环境并设置 `PYTHONPATH=src;.`（Linux 为 `src:.`）后准备资源。首次取得上游：

```powershell
git clone --depth 1 https://gitcode.com/cann/cannbot-knowledge.git resources/cannbot-knowledge
git clone --depth 1 --filter=blob:none --sparse https://gitcode.com/cann/cannbot-skills.git resources/cannbot-skills
git -C resources/cannbot-skills sparse-checkout set ops/ascendc-perf-optimize ops/ascendc-sync-audit ops/ascendc-crash-debug ops/ascendc-code-review
python -m examples.cannbench_operator.knowledge.build_bundle --destination resources/950dt --local-skills D:/code/CANNBench/skills --upstream-skills resources/cannbot-skills --knowledge resources/cannbot-knowledge --legacy-kb D:/code/RSIagent/kb/cann
```

已克隆的目录不重复 clone；更新上游后生成一个新目标目录并更新 `CANN_RESOURCES_ROOT`。构建器不覆盖已有 bundle，不删除上游原件。`resources/` 被 Git 忽略，不把第三方源码纳入本仓提交；manifest 保存上游 commit、筛选排除项和内容摘要，实际 bundle 全部字节进入运行身份。

bundle 仅提供 950/agnostic 且 stable 的 Ascend C、公共和工具知识卡，以及 17 项按需读取的 skill。未定位/draft、其他后端、旧代专属路径、实验脚本与 950PR 标定不进入交付面；保留混合平台资料时只使用明确适用的部分。950 系列卡不等同于 950DT 实测，精确 SDK/DT 资源仍须按环境证据核实。默认不提供 SDK 全量头文件，缺失信息应如实记录。

运行实验时，用 `--resource-root` 指定生成的知识包目录的绝对路径。旧命令中的 `--skills-root` 仅用于兼容。任务或评分反馈的格式发生变化时，请新建实验。

运行 `python <bundle>/knowledge_query.py DataCopyPad --root <bundle> --limit 5` 可只读检索；命中后阅读全文并核对来源、SDK 和 DT 适用性。运行时不下载资料，不写索引。原始仓库保存在宿主，Agent 只看到筛选后的阅读面。

## 公开反馈

只有专用 product benchmark 显式发布的 `public_feedback` 进入 Agent 输入：公开 case 的规格、耗时、baseline 耗时、speedup、官方单例分、精度聚合，以及编译诊断行。不会提供张量样本、checker 自由文本、原始日志或原始 profiler 树；没有流水指标时明确 `profiler.available=false`。原始报告继续作为平台证据保存。

反馈在成功或终态判分失败后进入评估项。Train 诊断可见，Validation 仅公开显式投影；Test 不公开。启用 experience 后，拒绝候选的逐例投影也保留在下一轮 HISTORY 中。统计通过/全量官方分和 ProductGate 仍是接纳依据，详细反馈不替代评分。 父本与候选均通过官方用例时，零分父本以严格正增益为准。相对增益以 `null` 表示，绝对分数保存在 `parent` 和 `candidate`。

# CANNBench 通用算子与任务资源

阶段策略由内置通用注册表提供：Select 使用 greedy_best、Rollout 使用 full_or_random_sampler，
Diagnose/Optimize 使用 artifact_agent_diagnoser / artifact_agent。
Filter/Gate 使用 task_function_filter / task_function_gate，实际领域规则位于
案例目录的 checks.py / gate.py。

任务目标、知识入口、诊断与实施说明都在 `task/`，正式绑定在 `task/operators.yaml`。
准备时将任务文件、公开规格和知识包冻结到只读 `context/**`。诊断输出 Markdown，
实施读取报告后修改 `project/**`，无需 CANN 专用算子或专用计划协议。

CLI 默认诊断 1800 秒、实施 2400 秒；两个阶段分别启动受管 Worker 会话。
官方 Benchmark 的公开 Train 反馈和自动 profiling 保留，独立探针 API 归 Benchmark，
本案例显式为通用 Agent 配置受管普通用例与 A/B 探针；实现须通过本轮消融和最终源码验证才可交付。


## 950DT / Ascend C 资源

在仓库根目录，激活现有 Python 环境并设置 `PYTHONPATH=src;.`（Linux 为 `src:.`）后准备资源。首次取得上游：

## 公开反馈

失败回执提供 `compile_log` 或 `failure_log`：前者是脱敏编译日志尾部，后者保留公开异常、调用栈帧、运行时错误或精度诊断与聚合误差，各至多 16 KiB。日志注明阶段、可用性与截断情况，进程状态可获取时附带；A/B 按 arm 和 case 对应。任意打印、张量与参考输出不会整份交给 Agent，完整原始日志保留在平台归档。日志缺失或被截断不等于验证通过。

反馈在成功或终态判分失败后进入评估项。Train 诊断可见，Validation 仅公开显式投影；Test 不公开。启用 experience 后，拒绝候选的逐例投影也保留在下一轮 HISTORY 中。统计通过/全量官方分和任务 gate.py 仍是接纳依据，详细反馈不替代评分。

