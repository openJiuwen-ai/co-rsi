# CO-RSI 开发规范

CO-RSI 通过配方装配一次演进。Orchestrator 安排步骤，Operator 决定策略，适配器接入任务与后端，框架负责受管执行和归档。[架构](docs/zh/explanation/architecture.md) · [运行装配](docs/zh/explanation/evolution-process.md) · [执行与恢复](docs/zh/explanation/execution-and-recovery.md)

## 1. 目录职责与代码归属

路径均相对仓库根目录。适配器先按 Benchmark、Target 和 Worker 划分角色，再按评分协议、执行对象和调用后端组织实现。仅由一个实现使用的资源和辅助代码随实现维护。

| 要改变的行为 | 维护位置 |
| --- | --- |
| 选父本、抽取训练题、诊断、修改候选、初筛或准入 | `library/operators/<阶段>/` |
| 决定阶段顺序、分支、循环和停止条件 | `library/orchestrators/` |
| 使用论文或 CANNBench 等领域知识指导演进 | `library/operators/<阶段>/` |
| 维护扩展共用接口、数据模型和记录 | `src/corsi/contracts/` |
| 执行候选 | `src/corsi/adapters/targets/` |
| 准备任务并评分 | `src/corsi/adapters/benchmarks/` |
| 调用 Worker 后端 | `src/corsi/adapters/workers/` |
| 维护 Harness 实现、初始材料和专属环境 | `src/corsi/agents/<后端>/` |
| 绑定算子、适配输入和发起受管调用 | `src/corsi/orchestration/` |
| 调度执行，判定已执行步骤能否复用 | `src/corsi/kernel/` |
| 执行权限约束、管理快照、计量和归档 | `src/corsi/substrate/` |
| 准备运行输入、选择运行入口、处理恢复命令 | `src/corsi/run/` |
| 从归档读取运行视图与生成报告 | `src/corsi/views/` |
| 交付官方用例 | `examples/` |
| 维护独立研究对照 | `experiments/` |
| 维护公共默认配置 | `config/` |
| 接入 WorkSwarm 前端、选择模板、管理用户运行工作区 | `plugins/rsi-lab/` |

每个内置 Operator 在算法库有唯一的实现位置。注册名供用户选择，Recipe 负责绑定。`EpochBatchSampler` 由 `library/operators/rollout/` 维护，SearchQA 默认演进配置选用这项通用采样策略。[采样实现](library/operators/rollout/epoch_batch.py) · [案例演进配置](examples/searchqa_harness/searchqa.yaml)

## 2. 跨模块职责边界

- **Orchestrator 与受管调用**。`library/orchestrators/` 决定步骤怎样组合。 `src/corsi/orchestration/` 绑定算子并通过框架执行这些步骤。
- **研究定义与运行能力**。`experiments/` 保存对照条件和复现配置。 `src/corsi/run/` 负责准备、启动和恢复运行。

- **Optimize 与 Worker**。Optimize 根据诊断制定修改任务，并解释候选改动。Worker 负责启动后端、管理会话、交接工作区和取回回执。以 JiuwenSwarm Optimize 重试为例，重新制定修改方案归 Optimize，重连同一次调用归 Worker，平台重启后判定是否重新派发归内核的运行恢复逻辑。[连续会话策略](library/operators/optimize/continuous_session_mutator.py) · [会话管理](src/corsi/adapters/workers/continuous_session/manager.py)
- **Benchmark 与 Gate**。CANNBench 的领域策略根据性能反馈决定下一轮优化哪个环节。Benchmark 负责上传候选、执行官方测量、核对报告与当前候选的身份并提取分数。Gate 消费评分并作准入决策。[CANNBench Gate](examples/cannbench_operator/gate.py) · [CANNBench Benchmark](src/corsi/adapters/benchmarks/cannbench/product.py)
- **Filter 与 Scope**。候选筛选规则归 `library/operators/filter/`。底座对所有算子和编排方式强制执行文件访问限制，更换 Filter 后同一 Scope 继续生效。[Scope 执行](src/corsi/substrate/storage/scope_guard.py)

## 3. 核心组件的新增与变更

| 组件 | 需要同步的内容 | 完成标志 |
| --- | --- | --- |
| Operator | 确定阶段和通用或领域归属。移动实现时核对 Python 导入、注册短名、活动 YAML 和 profile 的完整模块路径、RSI Lab 生成配置及冻结运行的实现身份。 | 正式配方加载预期实现，归档显示该阶段的计划、候选或裁决。 |
| Orchestrator | 在编排入口绑定实现，定义阶段组合、停止条件和失败收尾。通过受管运行时执行步骤，为同一逻辑调用使用稳定的 key。 | 正常运行按预期结束，恢复复用已提交步骤。 |
| Harness | 在对应实现维护种子、提示词、技能、来源和环境声明。在注册项中明确支持 Target、Worker 或两种角色。 | 通过公开名称选择 Harness，在声明的环境中完成对应角色的一次调用。 |
| Benchmark | 按数据集维护输入解释、任务构造、评分协议、来源与注册项。实验作者管理实验成员、切分和迁移关系。 | 仓外安装后可选择该 Benchmark，准备预期任务并由指定评分器生成结果。 |

接入入口可查阅[Operator 开发指南](docs/zh/how-to/write-operator.md)、[Orchestrator 开发指南](docs/zh/how-to/write-orchestrator.md)、[算子注册表](src/corsi/kernel/registry.py)、[编排器入口](library/orchestrators/__init__.py)、[Harness 接入规范](src/corsi/agents/AGENTS.md)和 [Benchmark 注册表](src/corsi/adapters/benchmarks/registry.py)。

正式支持项即使没有首页案例，也要更新[正式支持清单](docs/zh/reference/supported-components.md)和 [wheel 资源清单](pyproject.toml)。

## 4. 代码风格与命名

- 公共类型、配置键、注册项和记录使用 Scope、Optimize、Filter 等正式术语。Experiment 使用 v3 参数结构。恢复依据归档中的绑定、阶段输入和调用键，源码变化不改变已提交的结果。
- 类名描述具体行为，目录表达组件角色。命名参照同阶段算子或同类适配器。
- 公共扩展点说明输入、输出、失败条件和副作用。
- 关键注释解释恢复、权限或评分约束，例如稳定的调用 key 如何定位已提交结果。

## 5. 测试与验证

在开源仓根[安装开发依赖](docs/zh/how-to/install.md#从源码安装)，按改动选择行为测试。本地协作禁止运行 Ruff、Pylint、mypy、ESLint、Prettier 等格式化或静态检查工具。

| 改动 | 验证入口 | 关键断言 |
| --- | --- | --- |
| 算法与编排 | `uv run pytest tests/integration/pipelines/test_basic_operator_pipeline.py tests/library/operators/rollout/test_epoch_training.py tests/integration/recovery/test_epoch_training.py` | 相同输入产生预期阶段结果，正式配方的归档记录所选实现和裁决。 |
| Harness 与 Benchmark | `uv run pytest tests/run/test_harness_selection.py tests/experiments/harness_method_comparison/test_benchmark_pairs.py tests/adapters/workers/continuous_session/ tests/library/operators/optimize/test_continuous_session_mutator.py` | 所选 Harness 执行指定候选，Benchmark 按声明准备任务和评分，Worker 失败时的副作用符合约定。 |
| CLI、插件与恢复 | `uv run pytest tests/integration/cli/test_cli.py::test_prepare_resumes_before_recipe_identity_is_published tests/plugins/rsi_lab/test_rsi_lab.py`。前端用 `node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs`。 | 用户入口选择预期配置。身份写入前中断时可用原 Recipe 继续准备，已提交步骤沿用原调用记录。 |
| 打包与资源迁移 | `uv build` 后[在仓外安装 wheel](docs/zh/how-to/install.md#使用-pip-安装)。将 `CORSI_INSTALLED_PYTHON` 指向该环境的 Python，从源码根运行 `uv run pytest tests/integration/packaging/test_agent_package.py`。未设置该变量时，用例会跳过。 | 从已安装包加载内置案例配置和运行资源，用本地模型替身执行仓外 Recipe 并恢复。分别记录加载结果与运行终态。 |

## 6. 提交规范

使用 Conventional Commits。一次提交围绕一个可独立检视的行为变化。移动算子时，在同一次提交交付实现、注册、活动配方、直接消费者和相应测试。

提交前核对暂存差异、移动与删除项及第三方许可。凭据、用户运行配置和本地归档留在工作目录。交付说明写清用户可见变化和实际验证结果。涉及配置或持久化兼容性时，说明对旧配置和已有运行的影响。

## AI coding 流程与文档基础设施

本仓库项目级 skill 维护在 `.agents/skills/`，按当前任务阶段读取：

- `.agents/skills/jw-coding-flow/SKILL.md`：需求、设计、开发、检视与交付的流程入口。
- `.agents/skills/jw-design/SKILL.md`：仅设计阶段，包含设计概览、架构和特性方案参考。
- `.agents/skills/jw-dev/SKILL.md`：开发、测试、契约同步及 feature / bugfix 记忆维护。
- `.agents/skills/jw-review/SKILL.md`：代码检视入口；按 agent-core 技术定位、模块 AGENTS/spec 审视工作区、提交或分支差异，核对跨层影响、兼容与回归证据并交接复查，不限定 PR 场景。
- `.agents/skills/jw-testing/SKILL.md`：独立撰写与维护转测文档，输出暂存本地被忽略的 designs/testing/，不进入设计生命周期或索引。

**编码开发必须使用 jw-coding-flow**：凡是实现特性、修复缺陷、重构或补写测试等改动代码的任务，动手前先读取
`.agents/skills/jw-coding-flow/SKILL.md`，按其阶段路由与强制要求选择 jw-design / jw-dev 等阶段 skill，不得跳过直接改代码。

实际资产位于 `.agents/agent-docs/` 的 `designs/`、`specs/`、`features/`、`bugfix/`。
新 design 使用 `D-YYYYMMDD-HHMM-<slug>`；feature / bugfix 使用 `F_` / `B_` 加 `YYYYMMDD_HHMM` 和主题。时间均采用 Asia/Singapore，
精确到分钟；历史编号不调整，spec 沿用原命名规则。具体位置与交接规则见对应 skill。
不运行格式化工具或静态检查，不运行 ruff、pylint、mypy、make check 或 make format。


## D / F / B / S 文档约定

文档根目录为 `.agents/agent-docs/`；元数据、作者与索引规则见 `.agents/skills/jw-design/references/document-metadata.md`。

| 类型 | 用途 | 位置 |
|---|---|---|
| D | 开发前方案、取舍与真实评审/确认 | `designs/proposals/` → `active/` → `archive/`，保留 D/SDD 标识 |
| F | 实际实施、开发决策、设计偏差、验证与遗留 | 新文件直接放 `features/F_YYYYMMDD_HHMM_<slug>.md`，不再分模块子目录 |
| B | 故障现象、根因、修复决策与回归证据 | `bugfix/<module>/B_YYYYMMDD_HHMM_<slug>.md` |
| S | 当前有效契约、接口、状态与不变量 | `specs/<module>/S_NN_<slug>.md`，沿用已有编号 |

受管文档（含说明与生成索引）必须有 YAML frontmatter。生成索引固定使用 author: sync_documents.py，不含 author_email；源文档 author 使用创建时仓库有效的 Git user.name，author_email 使用对应 user.email；后续普通修改不覆盖原作者。
不再使用 owner 字段；历史 owner 就是 author，迁移时优先将原值保留为 author，不丢失或用 Git 推断值覆盖。只有原 owner/author 均不存在且无法可靠追溯时才以 null 和 author_note 明示；模板占位在创建时由工具填入。
F/B 必须显式声明 designs；有 D 填完整标识列表，无独立 D 填 [] 并写 design_note，历史待核实用 null 并说明。
modules/files 记录实际模块和代码范围，不能用作者表示长期维护权或把历史设计当成当前实现事实。
写作、修改、迁移文档后在本任务中自动执行：

```bash
python .agents/skills/jw-design/scripts/sync_documents.py --document <本次新建文档路径>
```

执行 Python 前按本仓要求初始化环境；仅刷新索引时省略 --document。工具维护根总索引及 D/F/B/S 分类索引，F 平铺后通过作者、模块、文件和关联 D 定位，不手工改索引。
这项同步是写作收尾，不安装 watcher/Git hook，不授权提交；检视阶段保持候选只读。转测资料继续由 jw-testing 独立管理，不进入正式索引。
