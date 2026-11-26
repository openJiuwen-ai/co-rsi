---
id: F_20261120_1608_method_operator_contracts
title: GEPA、ACE、AHE 的阶段装配与证据交接实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- library/orchestrators
- library/operators
- library/recipes
- src/corsi/contracts
- src/corsi/orchestration
- src/corsi/kernel
- src/corsi/run
- src/corsi/migration
- src/corsi/agents
- src/corsi/adapters/workers
- plugins/rsi-lab
files:
- library/catalogs.py
- library/operators/_shared/ace/playbook.py
- library/orchestrators/recipe.py
- library/orchestrators/gepa/orchestrator.py
- library/orchestrators/ace/orchestrator.py
- library/orchestrators/ahe/orchestrator.py
- library/operators/filter/candidate_dedup.py
- library/operators/filter/declared_change_paths.py
- library/operators/optimize/ahe_miniagent_mutator.py
- src/corsi/agents/components.py
- src/corsi/agents/registry.py
- src/corsi/adapters/workers/native/response.py
- src/corsi/orchestration/worker_capability.py
- src/corsi/orchestration/runtime.py
- src/corsi/orchestration/operators.py
- src/corsi/kernel/component_identity.py
- src/corsi/kernel/runtime.py
- src/corsi/substrate/storage/snapshot_store.py
- src/corsi/migration/recipe.py
- src/corsi/run/experiment.py
- src/corsi/run/evolution.py
- src/corsi/run/experiment_composition.py
- src/corsi/run/native_methods.py
- src/corsi/run/jiuwenswarm_methods.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/styles.css
designs: [D-20261120-1521-method-operator-contracts]
---

# GEPA、ACE、AHE 的阶段装配与证据交接实施记录

本次将方法使用的阶段、每次尝试的父本和跨调用证据写入受管运行事实。实施从 `develop` 的 `ff0b5835` 开始，保存在 `method-operator-reform` worktree。已随 `5badd478` 合入 develop。工作依据为 [D-20261120-1521-method-operator-contracts](../designs/archive/D-20261120-1521-method-operator-contracts/design.md)，续接 [演进编排实施记录](F_20261116_1431_evolution-orchestrator.md)。当前契约由 [S_01](../specs/corsi/S_01_operator-contracts.md)、[S_07](../specs/corsi/S_07_kernel-runtime.md)、[S_08](../specs/corsi/S_08_basic-operators.md)、[S_10](../specs/corsi/S_10_managed-execution.md)、[S_11](../specs/corsi/S_11_recipe-assembly.md)、[S_21](../specs/corsi/S_21_orchestration.md) 和 [S_22](../specs/corsi/S_22_run-record-migration.md) 各自维护。

## 实施决策

- Recipe 校验作者配置的阶段，再展开固定绑定。Kernel 收到实际算子引用，准备记录和报告保存固定阶段身份。Lab 从相同声明和 Harness 编译结果生成阶段清单。已存在的历史调用继续在流程视图中展示。
- ACE 与 AHE 在尝试开始时保存 current。GEPA 从 Select 的有效选择登记父本。ACE 记录 tally 与 curate 各自的目标父本，两个更新引用同一个反思生产键。
- 调用身份保存 `ArtifactRef`，实际执行输入保存已校验值。消费阶段按来源阶段、必要的候选关联和内容摘要校验产物。AHE 的归因链接随 Gate 成功调用记录发布，后续诊断通过生产键读取清单和归因。
- GEPA 去重发生在受管 Filter 内。候选与参照的最终值由绑定层从 Scope 可编辑资源取出，指令换行等价在这里处理。GEPA 的算法阈值由 Recipe 提供，实验保留原有 Token、费用和时间限制。原工作树中的逐评估额度预留按复查决定撤回。
- 四份方法配置随现有 wheel 打包规则分发。旧路径及已知占位绑定由显式配置迁移转换。旧运行保留原调用结构，变更前的冻结运行使用原发行版恢复。当前实现的来源摘要变化会在调度前报告身份冲突。

## 首轮验证记录

本节保留初次整改的验证结果。本轮检视后的测试记录见下文。

- GEPA、ACE、AHE、OPRO、Batch 与 nested Probe 的集成用例通过 23 项。ACE 核对首次 Rollout 失败的父本、反思提交后中断和 tally 后恢复。AHE 核对路径拒绝后的评测次数，以及 MIXED 成为 current 后的证据复用。GEPA 核对重复指令的零 Probe、满分后再开轮、完整轮跨过阈值和 Test 审计重用。
- Experiment 原生方法入口、受管并发和 CLI 通过 38 项。以本地替身覆盖 Agentic 和 MiniAgent 的 AHE 交付，在正式归档中核对候选、评测和恢复身份。
- 使用同一确定性输入与 `probe:saved` 中断点对照。基线 `ff0b5835` 在累计 12 项后停止。新实现再开两轮，父本均取得满分并结束当轮，累计达到 14 项后以 `metric_budget` 停止。选中版本和三次候选 Probe 保持一致。
- 阶段装配、调用契约、去重和归因、历史迁移、Lab 后端及相关回归通过 234 项。AHE 另按 CLI 的两段检查顺序从仅解析数据的 Recipe 进入准备并复查中断与恢复；这组与产物错误测试合计通过 16 项，与前述集合有重叠。
- `node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs` 通过 9 项，覆盖固定 Gate、隐藏本次未装配阶段和保留历史实际调用。
- `uv build --wheel` 后在仓外环境安装。仓外测试读取并归一化四份方法配置，确认 GEPA、ACE、AHE、OPRO 分别得到 6、4、5、7 个绑定，其中 OPRO 包括批量评分器。以本地 HTTP 模型替身执行并恢复外部 Recipe，打包用例通过 1 项。

## 检视修复与验收

| 发现 | 修复位置 | 执行的测试与证据 |
|---|---|---|
| Experiment 接受并丢弃显式算子覆盖 | `run/experiment.py`、`run/native_methods.py`、`run/evolution.py` | `tests/run/test_native_methods.py` 覆盖 V1、V2、MiniAgent、JiuwenSwarm 和 Lab 预览。显式 AHE Gate 和 ACE Select/Gate 在准备阶段报具体字段。正式 AHE Experiment 的冻结 Recipe 记录显式 `SyntaxCheck` 和固定 `AHEAttributionGate`。 |
| GEPA 评测阈值有两个声明位置 | `run/native_methods.py`、`migration/recipe.py`、`library/orchestrators/gepa/orchestrator.py` | 正式 Experiment 从本地 `gepa.yaml` 取得阈值 7。运行报告记录首轮准入、第二轮父本满分、累计 8 个非 Test 评测项和 `metric_budget`。最终选中首轮已准入候选，恢复未重复执行 Test。旧字段同新字段冲突时报出两个值。 |
| 移除旧占位绑定后遗留超时 | `migration/recipe.py` | `test_legacy_phase_timeout_migration_passes_formal_recipe_loading` 读取迁移后的正式 Recipe。ACE 只保留 Filter 超时 9，AHE 同时保留固定 Gate 超时 8。 |
| 通用路径检查解析方法产物 | `library/orchestrators/ahe/orchestrator.py`、`library/operators/filter/declared_change_paths.py` | AHE 调用身份记录原 Optimize 的产物引用，Filter 实际输入是 `declared_paths`。路径不符时跳过候选评测。有效的 MIXED 候选成为下一轮父本，两轮有效编辑共执行 6 项 Train，包括首轮父本与两个候选。 |
| 组合 Filter 的冻结身份漏掉决策依赖 | `kernel/component_identity.py`、GEPA 及 AHE 的组合 Guard | `test_resume_checks_filter_decision_dependencies` 修改读到的去重源码后，恢复在调度前报告 `orchestrator.operators.filter.source_sha256` 冲突，Target 调用计数不变。改动无关 ACE Guard 后恢复成功，只新增 2 项正式候选验证。 |

复查中，Experiment 配置、编排规约、迁移、受管调用和 Lab 后端通过 313 项。随后补查 V2 阈值覆盖和迁移冲突提示，通过 2 项。正式 Experiment 和 AHE 流程通过 12 项，GEPA、ACE 及嵌套 Probe 恢复通过 15 项，覆盖 Token 限额。费用计量和 deadline 独立检查通过 2 项。浏览器端 Node 用例通过 9 项。仓外 wheel 用例通过 1 项，加载了四份标准方法 Recipe，并用本地 HTTP 模型替身完成运行和恢复。

## 验证范围

检视对照 `ff0b5835` 和本 worktree 的改动，沿 Recipe、Experiment、Kernel、Worker、Archive 和 Lab 核对绑定、执行与恢复。上述验证使用 macOS、Python 3.13、本地测试替身及真实受管子进程。历史归档通过只读测试核对，现版拒绝在旧冻结身份上重放新逻辑。真实模型服务、部署中的 WorkSwarm 和独立 JiuwenSwarm 运行环境不在这批验收覆盖内。

## 装配一致性与库边界收尾

- Experiment、Harness 和 Lab 复用同一份方法绑定。对标准实现仅改参数时保留 Harness 适配，完整替换时使用作者提供的实现。资源约束冲突报具体字段。V1、V2 在选用 Recipe 及合并覆盖后推导缺省时限。AHE 仅改 Debugger 任务上限时，阶段时限随之变化，显式时限优先。
- 零轮 Experiment 仍保存来源方法，生成空算子表与空 Worker。正式 V1 入口覆盖 GEPA、ACE、AHE、OPRO，测试配置包含不存在的搜索 Recipe 和 Worker。独立评估都只执行一次 Test，归档无尝试与 Worker 调用，终态为 `evaluation_only`。同一 GEPA 来源通过 V2 迁移评测时也只执行 Test，沿用已选候选的指令，原演进 Worker 调用数不变。
- 原生 Worker 回执在适配器统一校验，受管调用层保存原始回执和失败证据。业务提示、解析和产物名留在算子。注入顶层成功且子记录失败的回执，GEPA Diagnose 被判失败并保存两份证据，Optimize 无调用。普通模型截断同样保留回执并停止。
- Harness 注册声明资源校验器，组件策略通过装配得到引用。Jiuwen Filter 实际使用的 `validate_agent` 已纳入冻结身份。对照测试分别修改读取的校验源码和无关 Codex Harness 源码，前者在调度前报告冲突且不增加 Target 调用，后者继续完成未提交的验证。
- 算子根层只留包初始化。ACE 格式、评分解释、指令上下文、共享文件操作及组件策略归到跨阶段目录，编辑暂存和专用补丁提示随 Optimize。领域清单位于 `library/catalogs.py`。两个前代 ACE 模块名都通过兼容读取映射到最终路径，旧报告和运行摘要继续按各自契约处理。

本轮 AHE 时限对照在 V1、V2 均得到相同结果。仅把 `debugger_max_tasks` 从 10 提高到 40 时，缺省阶段时限从 29,100 秒提高到 47,100 秒。Recipe 显式设置 123 秒时保留该值。非法 Filter 配置在正式 Recipe 校验时报出 `orchestrator.operators.filter.config.unknown_filter_option`。

装配、库策略、历史迁移与 Lab 后端主回归通过 828 项，另有 9 项按环境条件跳过。方法流程和中断恢复通过 21 项。正式 Experiment、组件策略与基础流水线通过 30 项，另有 3 项按环境条件跳过。补充 V2 迁移场景通过。Lab 前端通过 9 项，仓外 wheel 加载四个标准配方、两个历史 ACE 路径并通过运行及恢复检查。收尾证据保存在工作树的 `.cache/validation/method-operator-reform/closeout/`。真实模型服务及独立 JiuwenSwarm 环境仍未实跑。

## 最终绑定与 ACE 格式身份复查

- Experiment 先校验算子绑定外层字段，再根据最终实现决定 Harness 适配。V1、V2 中，原 Recipe 选用 `declared_change_paths` 或 `syntax_check` 时，显式覆盖为 `declared_change_paths` 均冻结为 `HarnessGuard`，保留覆盖的 `python_version`。原实现被替换时，其 `required_entries` 不进入新实现。拼写为 `confg` 时，在装配阶段报告 `orchestrator.operators.filter.confg`。
- ACE Playbook 格式是 Reflector、Updater、Guard 的冻结依赖。Harness 的策略包装按当前选中的方法声明依赖。对照用例仅改变公共分隔标记，Filter 对同一候选的裁决随之变化，三个阶段摘要均变化。恢复在调度前报告冲突，Target 和 Worker 调用日志与中断前一致。按原格式可继续恢复。

本轮配置、算子、历史迁移及 Lab 后端回归通过 476 项，跳过 9 项。ACE、AHE 和 GEPA 筛选身份的流程与恢复回归通过 12 项。正式 ACE、AHE Experiment 通过 3 项，Lab 前端通过 9 项。

Experiment 和正式 Recipe 现共用算子绑定的外层字段与取值校验。AHE 的直接 Recipe、V1 与 V2 得到一致的 Rollout 和 Diagnose 计量声明，Filter 显式配置的计量声明随 HarnessGuard 写入冻结 Recipe。三个入口均精确定位 `confg` 和非法的 `metering` 值。配置、注册、装配恢复及 Lab 后端定向回归通过 247 项。


## 直接绑定算子验收

| 关注点 | 修复位置 | 测试与归档证据 |
| --- | --- | --- |
| 方法重复选择 Diagnose 和 Optimize | `run/native_methods.py` 与 `run/evolution.py` 绑定具体类，保留显式实现选择。同一实现合并参数，更换实现使用新参数 | 正式 GEPA、ACE、OPRO Experiment 改造前后使用同组确定性输入。两组 GEPA、ACE、OPRO 的父本、选中版本、逐份评测 ID 和次数、停止原因和计量调用数一致。两种 AHE 编辑器均通过正式流程并交付归因所需产物。 |
| ACE 预览、执行与恢复使用同一身份 | `kernel/recipe.py`、`kernel/component_identity.py`、`orchestration/operators.py` | 正式入口按 Target 路径 `prompts/alternate.md` 预览并冻结 ACEPlaybookUpdater。反思提交后中断，修改已选算子源码时在新增调用前报冲突。仅修改未选的 OPRO 源码可继续。归档有两次 Updater 调用，tally 零模型请求，curate 一次请求。实际 diff 修改注册路径，Train 为六条，选中版本与基线一致。共享 Playbook 格式的变化也在恢复调度前识别。 |
| 工作区与 Worker 证据 | `kernel/runtime.py`、`substrate/storage/snapshot_store.py`、`orchestration/worker_capability.py` | 工作区写入超限和部分写入后的异常不发布候选。两次合法写入只发布一个候选。失败的子回执被保存为 Diagnose 的业务回执，演进不进入 Optimize。OPRO 历史接口只接收声明路径上的可比 Train 提案查询。 |
| 配置、旧运行与安装 | `kernel/recipe.py`、`migration/recipe.py`、`kernel/assembly.py` | 直接 Recipe、V1、V2 对照检查 `metering` 和外层错误路径；旧 ACE 绑定显式迁移后可正式加载。用改造前的 ACE 归档验证报告仍可读取，恢复提示使用原发布版本。仓外 wheel 加载四份方法 Recipe，并运行及恢复本地替身案例。 |

改造前后的归档投影保存在本 worktree 的 `.cache/validation/method-operator-reform/direct-operators/archive-comparison.json`。用例使用本地模型和 Worker 替身，核对框架交付与恢复契约。

最终复测中，装配、Kernel、迁移、算子库、Harness 与 Lab 后端通过 1,035 项，另有 9 项跳过；三项依赖系统 `ps` 的进程清理用例在沙箱外单独通过。正式 Experiment、ACE 恢复、GEPA Worker 失败及候选工作区集成组通过 31 项。Lab 前端通过 9 项，运行详情显示冻结的实际算子名称。仓外 wheel 集成通过 1 项。


## 单文件 Experiment 收尾

正式入口改用 `schema_version: 3`。在创建模板和 `corsi migrate-experiment` 时展开旧配置及方法模板。迁移输出保留有效绑定及模式，重算运行资源路径，并检查新文档的有效字段。新运行直接消费显式算子声明，历史运行继续核对冻结配置及已准备 Recipe。Lab 的导入、生成、预览、保存、启动及数据集导入接入新契约。

旧 V1 继承、隐式 Recipe、V2 组合及资源清单已保存装配基线。46 份活动案例和研究实验与迁移前的绑定、Scope、Worker、数据选择、停止条件及预算逐项一致。CLI 和 Lab 对同一份 ACE YAML 给出同一 Optimize 与 Scope。正式 ACE 用例移走源模板并将 YAML 放进单文件目录，运行中断后复用已提交反思，归档保留目标指令路径、真实 diff 和选中版本。证据保存在本 worktree 的 `.cache/validation/method-operator-reform/single-file/`。

## AHE 停止条件与规约

按完整 Train 报告声明的主指标方向比较目标值，基线达标直接结束，末轮候选达标也记录 `target_score`。六个方向与阈值组合的正式 Recipe 运行核对了零轮与一轮、报告次数、终态和候选选择。逐题归因沿用现有编码，适用边界与 ACE 直绑职责已写入 S_21。S_11、S_12 和 Lab 的 S_02 同步新建、归档与显式迁移边界。

装配、迁移、活动配置和 Recipe 回归通过 469 项，随后定向补验内联声明及迁移不覆盖已有文件。方法及 AHE 恢复组通过 26 项，命令输出和迁移运行组通过 19 项，Lab 后端与集成通过 38 项，前端通过 9 项，仓外 wheel 通过 2 项。仓外单文件独立评测和恢复使用本地数据与模型替身。需要原生 JiuwenSwarm 或 Docker 环境的集成用例在当前环境跳过。

Python 3.11 复查发现，AHE 集成测试生成候选脚本时在 f-string 表达式中嵌入换行转义，导致整个模块无法收集。将 solver 文本先保存为局部变量后，在 CPython 3.11.15 下成功收集并运行该模块，10 项全部通过。

正式 Experiment 的 CLI 输入上限已与 RSI Lab 对齐。单文件配置回归通过 10 项，另通过 Lab 解析入口核对了恰好达到上限和超出一个字节两种输入。
