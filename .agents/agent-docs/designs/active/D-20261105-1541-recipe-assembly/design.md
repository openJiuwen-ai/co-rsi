---
id: D-20261105-1541-recipe-assembly
title: Recipe 解析与公共装配方案
type: D
slug: recipe-assembly
status: in-development
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers:
- 用户（会话确认）
created: '2026-11-05'
updated: '2026-11-24'
approved-date: '2026-11-05'
domain: core
modules:
- src/corsi/run
- src/corsi/kernel
- config
- library/recipes
files:
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/kernel/runtime.py
scope: 单阶段 Recipe 与 Python 输入、Recipe/Experiment 共用四阶段校验核心、公共装配、Benchmark 准备及初始化恢复
related:
- D-20261114-1123-corsi-doctor
- D-20261105-1721-unified-cli
- D-20261109-1053-corsi-readable-experiments
- D-20261105-1420-basic-operators
- D-20261105-1420-kernel-runtime
- D-20261105-1420-evaluation-engine
- D-20261105-1420-call-metering
- D-20261110-0937-corsi-compose-entry
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261112-1950-corsi-yaml-native-methods
- D-20261114-1126-corsi-usage-skills
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
- D-20261117-1528-corsi-experiment-composition
- D-20261119-1507-neutral-runtime-names
- D-20261120-1521-method-operator-contracts
supersedes:
- D-20261114-1123-corsi-doctor
- D-20261110-0937-corsi-compose-entry
- D-20261114-1126-corsi-usage-skills
---

# Recipe 解析与公共装配方案

Recipe 装配把用户配置编译成可执行、可恢复的运行输入。CLI 与 Compose 提供入口和环境，Experiment 解释研究条件，Recipe 固定执行需要的实现和资源。

[算子引用与冻结身份](../../../specs/corsi/S_11_recipe-assembly.md#322-算子引用与冻结身份) · [恢复输入](../../../specs/corsi/S_11_recipe-assembly.md#5-新建与恢复) · [CLI 契约](../../../specs/corsi/S_12_unified-cli.md)

## CLI、Compose、Doctor 与使用 Skill

run --config 接收 Experiment，run --recipe 接收直接 Recipe；独立基线和迁移使用 evaluate。prepare 生成运行输入，report 从归档读取结果。Compose 管理镜像、环境变量、缓存及挂载，容器内调用同一 CLI。Doctor 检查本地依赖、凭据引用、镜像与输入，需外部副作用的探测遵循各自选项。预检在新运行持久化前尽早报告错误，正式准备仍有独立提交。运行者和适配器 Skill 分别提供操作入口与接入模板。 [CLI](../../../../../src/corsi/run/command.py) · [Compose](../../../../../docs/zh/how-to/install.md) · [Doctor](../../../specs/corsi/S_20_doctor.md) · [实验 Skill](../../../../skills/corsi-experiment/SKILL.md) · [接入 Skill](../../../../skills/corsi-adapter/SKILL.md) · [S_12](../../../specs/corsi/S_12_unified-cli.md)

## 从方法和数据组合到冻结 Recipe

1. 新 Experiment 使用单文件 `schema_version: 3`，明确声明数据、Harness 和方法绑定。旧的继承配置、组合配置和方法模板可通过明确的迁移或模板生成入口展开为单文件。基线、演进、迁移分别校验允许的动作。
2. 装配解析后端、算子与预算，结合资源声明、方法需求和用户选择计算 Scope。Benchmark 准备固定任务计划与评分材料；Harness 提供初始资源、Target/Worker 选项和资源身份。 [Harness](../D-20261106-1015-corsi-agent-integration/design.md)
3. Experiment 保存 reports/experiment.yaml 与 reports/experiment.json，其中是平铺配置和来源。临时准备生成 input/recipe.yaml 与资源，记录 Recipe 摘要后发布 input/。Kernel 用 Recipe 固定实现、运行和档案身份。 [组合解析](../../../../../src/corsi/run/experiment_composition.py) · [准备与执行](../../../../../src/corsi/run/experiment_run.py) · [Recipe 解析](../../../../../src/corsi/kernel/recipe.py) · [S_11](../../../specs/corsi/S_11_recipe-assembly.md)

### 方法阶段绑定

编排入口声明需要哪些绑定，以及哪些实现由方法固定。用户在 `orchestrator.operators` 提供可配置阶段，公共装配先检查阶段再解析实际绑定，错误定位到具体配置路径。固定阶段随生效配方写入归档，这使 Lab 流程图和框架恢复能从同一份记录知道实际执行者。Lab 预览并选择配置，框架负责生成正式 Recipe。

以 AHE 为例，编排入口固定 `ahe_attribution_gate`。用户可以配置 Rollout、Diagnose、Optimize、Filter 及有效阶段的超时。用户在 `orchestrator.operators.gate` 填任何覆盖时，框架在准备阶段报错。恢复读取冻结的固定绑定，比较当前方法声明和实现身份后才调度。方法间阶段对照与错误条件由 [S_11 §3.9](../../../specs/corsi/S_11_recipe-assembly.md#39-显式绑定准备与冻结) 维护。归因如何进入下轮由 [编排设计](../D-20261116-1028-evolution-orchestrator/design.md#gepaace-与-ahe-的方法设计) 维护。 [装配实现](../../../../../library/orchestrators/recipe.py)

## 历史名称、冻结配置与恢复

新资源 profile 使用 benchmark-initial 和 benchmark-evolution。历史 flashrsi-searchqa-* 在装配时显式归一化，旧模块/类和术语按登记范围解释，数据包名称、评分标识、用户文本与资源字节保留原值。内部文件和新入口依职责命名。旧 Worker 资源标识、编排名和外部 Python import 按各自实际兼容范围处理。 [兼容代码](../../../../../src/corsi/compatibility.py)

**继续原运行。** 恢复读取原运行冻结的平铺配置和已发布的输入，核对配置与 Recipe 摘要、准备身份及运行动作。输入尚未发布时，用冻结配置继续准备。直接 Recipe 入口按原准备记录继续。装配按兼容映射解析旧名称后，恢复仍须核对实现身份，按匹配的实现继续或执行受支持的显式记录迁移。验收覆盖模板变更、输入发布前中断和冻结文件被改写。 [运行底座](../D-20261105-1420-kernel-runtime/design.md) · [工作区](../D-20261109-1053-corsi-readable-experiments/design.md)

**创建冻结迁移运行。** 装配从源运行的选中快照只读提取声明的资源，并交叉核对源方法和归档绑定。Runner 在新目录用目标数据独立评估，源运行保留原归档与正式事实。

## 历史决定与评审

各项决定的评审记录见下列原设计。

- CLI 动作、显式评估与报告读取。[统一命令行与显式评估设计](../../archive/D-20261105-1721-unified-cli/design.md)
- Compose 装配、挂载和缓存。[Compose 实验入口](../../archive/D-20261110-0937-corsi-compose-entry/design.md)
- 组件与方法配置装配。[Benchmark 多资源演进接入方案](../../archive/D-20261110-1623-corsi-multi-resource-evolution/design.md)
- 方法配置与公共准备。[YAML 配置原生演进算法](../../archive/D-20261112-1950-corsi-yaml-native-methods/design.md)
- 静态预检、可选探测与失败边界。[CO-RSI 环境预检设计方案](../../archive/D-20261114-1123-corsi-doctor/design.md)
- 运行者与接入者操作入口。[CO-RSI 使用 Skill 与最小适配模板设计方案](../../archive/D-20261114-1126-corsi-usage-skills/design.md)
- 旧配置与冻结输入。[FlashRSI 主表 MiniAgent 的 C 侧适配](../../archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)
- 方法、数据、Harness 分离以及冻结迁移。[实验方法与数据配置分离](../../archive/D-20261117-1528-corsi-experiment-composition/design.md)
- 按职责命名、窄范围兼容与冻结身份。[实验运行代码按职责命名并兼容历史配置](../../archive/D-20261119-1507-neutral-runtime-names/design.md)
- 方法阶段、固定实现及冻结兼容。[GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划](../../archive/D-20261120-1521-method-operator-contracts/design.md)

<details>
<summary>历史评审稿、取舍与历次评审</summary>

折叠区保存原评审稿及历次补充。其中的模块草图、入口示例和验证计划反映各次评审时的设计目标。上方主体说明当前装配流程，AHE 固定 Gate、配置校验及冻结身份的有效规则见 [S_11 §3.9](../../../specs/corsi/S_11_recipe-assembly.md#39-显式绑定准备与冻结)。

## 1. 设计定位与阅读说明

原设计评审时，公共装配尚未实现，入口为 `algotune.build_scenario`。该入口的后续去向见 [AlgoTune 退役记录](../../../features/F_20261119_2112_retire-algotune-example.md)。原稿在第 4、5 节描述计划引入的装配边界与入口，第 8 节记录当时拟定的验收条件。

本方案新增运行入口主题，关联既有持久化执行、评估和计量方案；这些方案的业务规则继续有效。Recipe 不替代六步内核，也不改变快照身份和正式记录的权威来源。

## 2. 背景、目标与范围

AlgoTune 场景函数目前同时创建底座、选择六个算子、设置 Surface 和预算，并生成任务及环境身份。新场景若继续复制这些步骤，会分别维护默认值、初始化和恢复检查。Recipe 的价值在于将公共装配统一，而非只为整个场景函数包一层 YAML。

目标是以固定 Surface 和六步串行运行为首个接入范围：配置可检查、可保存，两种输入入口等价，同配置可以新建不同运行，原运行可以从正式事实恢复。交付包括当前 AlgoTune 场景的配方及公共装配接入。多阶段调度、完整 CLI、自动发现和可选阶段能力仍由各自后续设计推进。

## 3. 约束、依赖与待决事项

沿用 S_02 的快照身份与物化、S_03 的路径权限、S_04 的幂等保存、S_05 的任务与反馈边界、S_06 的计量口径、S_07 的恢复语义及 S_10 的结束确认。冻结契约层继续仅依赖标准库；YAML 解析依赖放在配置实现层。

本方案范围与工程边界已确认。配置字段与默认值由 S_11 第 3.1 节维护，下文细化 Python 入口、适配器交接和准备事实编码；这些接口尚未实现。完整 CLI 的覆盖参数优先级及跨机器运行迁移不由本方案预设。

## 4. 总体方案与设计取舍

将“理解配置”和“改变运行状态”分开。四阶段为前三阶段检查（数据、组件、完整环境）加资源准备；最小范围自检是组件阶段的前置条件，不另计阶段。执行顺序统一为“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”。全部检查通过前框架不创建业务输出、不下载、不捕获快照、不调用模型；第三方组件检查的信任边界见 §5.3。

```mermaid
flowchart LR
    Y[Recipe YAML] --> P[读取与公共结构校验]
    A[Python 配置及路径基准] --> P
    P --> T[最小范围自检]
    T --> C[所选组件参数归一化]
    C --> R[生效配置与实现绑定]
    R --> E[完整环境校验]
    E --> N[新建或恢复运行]
    N --> B[快照与 Benchmark 准备]
    B --> J[保存准备事实]
    J --> K[Kernel 六步运行]
```

图中箭头表示输入和结果交接。解析阶段可检查本地文件和所选实现，但不生成任务或创建正式运行；准备阶段才持有运行资源。正式保存与外部执行不是同一个事务，各自完成条件沿用对应底座。

四阶段的职责及副作用边界如下。采用内存计划先行，比“先写 Recipe 文件再重新加载”更容易在错误时保持业务目录未创建；代价是 Experiment 需要将纯配置转换与资源准备拆开。独立校验核心也避免 Recipe 与 Experiment 维护两套规则。

| 阶段 | 输入与检查 | 允许的框架动作 |
| --- | --- | --- |
| 数据校验 | 字段、类型、路径、六阶段齐全、模式互斥、Surface 规则 | 生成内存规范化计划，不 import 插件 |
| 组件校验 | 前置最小范围自检；随后 import、方法签名、必需能力、normalize_config、实现指纹 | 自检及同账户独立 Python 子进程检查；不创建业务输出 |
| 完整环境校验 | 探针、Docker、数据缓存、模型变量、目录权限 | 只读检查所选操作必需环境，不写业务输出 |
| 资源准备 | 已通过检查的计划 | mkdir、锁、身份、根快照、Benchmark prepare、价格捕获 |

init/run/prepare 在数据校验通过后、组件校验前执行与 `doctor --active` 相同的最小范围自检，启动短命子进程并确认可观察、可终止、可回收和清理完成。只查询后端可用性不能代替自检。自检失败阻断组件检查；组件之后执行完整环境检查，两部分构成启动 preflight，任何检查失败都不得进入资源准备。

### 4.1 公共装配与场景逻辑分开

公共装配负责记录、快照、权限、模型、评估与 Kernel 的连接；Benchmark 提供数据和判分，Target 提供执行。相比保留一个任意 `build_scenario()` 回调，明确交接能使算子、预算与权限真实受 Recipe 控制。代价是需要从现有函数中拆出准备接口，并为共享运行信息提供明确载体。

### 4.2 公共结构与组件参数分别校验

公共校验掌握六个配置块，组件负责自己的参数及默认值。相比只做构造签名绑定，这能提前发现取值和跨参数错误；相比框架维护所有插件字段，它保留组件的独立演进空间。首版只补齐本次内置组件所需校验入口，不引入完整配置声明语言。

### 4.3 已保存准备结果作为恢复依据

新运行固定输入，恢复读取已提交结果。相比每次按种子重新生成数据，保存实际成员及内容身份能检测外部数据变化；代价是运行目录需要保留相应资源。初始化完成后原始 Recipe 和种子不再是恢复的唯一来源，尚未完成的准备仍可能需要原输入。

## 5. 详细设计

配置与启动逻辑位于 Kernel 层，持久化和文件操作复用 substrate。初始化只增加现有运行流程缺少的准备边界，不维护第二份与正式记录同时更新的进度文件。

### 5.1 模块与入口职责

新增 `kernel/recipe.py` 负责 YAML 读取、公共结构校验、路径基准和生效配置；新增 `kernel/assembly.py` 负责新建及恢复、运行所有权、组件绑定和准备交接。适配器的准备数据与运行上下文放在 `substrate/preparation.py`，不向 frozen 引入 YAML 或文件存储依赖。

以下是目标公共接口。`ResolvedRecipe` 内部保留生效配置和实现描述的独立副本，读取配置返回副本；它不持有客户端、运行锁或 Archive。`PreparedRun` 仅在所属上下文内有效，负责把调用转交给现有 Kernel。

```python
# kernel/recipe.py
def load_recipe(path: str | Path, *, validation_timeout: float = 5) -> ResolvedRecipe: ...
def normalize_recipe(
    mapping: Mapping[str, object], *, base_dir: str | Path,
    validation_timeout: float = 5,
) -> ResolvedRecipe: ...

# kernel/assembly.py
def create_run(
    recipe: ResolvedRecipe, *, run_dir: str | Path,
) -> AbstractContextManager[PreparedRun]: ...
def resume_run(
    run_dir: str | Path, *, recipe: ResolvedRecipe | None = None,
) -> AbstractContextManager[PreparedRun]: ...

class PreparedRun:
    def run(self) -> dict: ...
    def audit(self, snapshot_id: str, *, evaluation_id: str = "sealed-audit") -> dict: ...
```

配置错误使用 `RecipeError`，携带多个 `{path, reason}`，原因不回显凭据或完整输入。运行目录及行为配置冲突使用 `RunConflict`，所有权竞争使用 `RunBusy`；存储、执行状态不确定及预算停止继续使用现有对应异常或 Kernel 结果。`create_run` 不接受配置覆盖字典，`resume_run` 的可选 Recipe 只作一致性比较。

Kernel 将持锁运行主体提取为内部入口，独立 `Kernel.run(root)` 仍自行取得原有 `run.lock`；公共装配持有同一把锁时调用内部入口。锁对象只由框架创建和传递，不开放 `skip_lock=True` 一类调用方绕过参数。审计也使用该所有权边界。

复用 `Kernel`、`Journal`、`Archive`、`SnapshotStore`、`SurfaceGuard`、`UsageMeter` 和 `ProcessExecutor`。调整 Benchmark 接入，使任务准备不再只能从场景函数调用。`build_scenario()` 的底座创建和算子选择迁入公共装配，其数据生成、数值运行条件及任务说明仍由场景相关实现提供。

2026-11-14 补充的目标接线是：Recipe 和 Experiment 各自解析输入，先生成内存中的规范化计划，再调用同一校验核心。Experiment 不得先写 profile、资源或 Recipe 文件再校验 Recipe；数据准备、Agent 资源、迁移及报告仍归 Experiment，公共校验不接管场景逻辑。validate 表示无资源准备的校验操作，具体公开 CLI 拼写须与 CLI 设计交接，不在此另造入口。

已核实源码事实（HEAD 12cdf868）：`CO-RSI/v1_mvp/src/corsi/kernel/assembly.py:407` 先 mkdir 再装配；`CO-RSI/v1_mvp/src/corsi/kernel/runtime.py:99` 在 Kernel 构造时检查六阶段齐全；`CO-RSI/v1_mvp/src/corsi/scenarios/experiment.py:292` 先准备并写文件，`:310` 才 load_recipe。上述事实说明需前移的边界，不表示当前所有校验均发生在写入之后。

### 5.2 读取与归一化

YAML 使用安全加载器，并增加重复映射键检查。先验证顶层映射及公共字段，再根据明确的实现引用执行组件参数检查。次数等整数字段显式排除布尔值，浮点值检查有限性，最终配置验证为 JSON 可序列化内容。

默认值依所属组件补齐，结果深拷贝后保存，不原地修改输入映射。独立错误收集为字段路径和原因；在依赖结构错误时跳过后续检查，避免派生出无意义错误。纯配置检查不读取实际密钥，也不以网络请求验证模型。

数据阶段先判定能独立判定的结构和路径规则，六阶段缺失、模式互斥和 Surface 非法不留到 Kernel 构造时才发现。尚未生成的资源仅校验其计划及来源约束，不能为验证将来路径存在而提前准备数据；现有输入的可读性由适用阶段检查。

一次返回所有可独立判定的问题，同时列出未执行和因依赖错误 blocked 的检查。公共错误输出不回显输入原文；坏结构阻断其依赖检查，但不能遮蔽无关字段或可独立判断的环境问题。

#### 5.2.1 第二批阶段时限与预算配置衔接

当前 `kernel/recipe.py` 的 loop 字段集合只有全局 `stage_timeout`、`max_retries` 等配置，尚不接受 `stage_overrides`。第二批仅在原配置模型中增加可选 `loop.stage_overrides`，其余第一批校验、准入及准备顺序保持不变。目标示例为 `stage_overrides: {diagnose: {timeout: 120}, mutate: {timeout: 300}, guardrail: {timeout: 180}}`，单位为秒。

该映射允许六阶段键 `select`、`rollout`、`diagnose`、`mutate`、`guardrail`、`gate`，文档仅推荐上述三个长阶段。每项值必须是仅含 `timeout` 的映射，且值为有限正数，排除 bool；拒绝未知阶段、未知键、空覆盖项、null、零、负数和非有限值，并报告完整字段路径。缺省或空映射归一化为无覆盖，未配置阶段继承 `loop.stage_timeout`。不接受阶段 `max_retries` 或阶段预算，也不新增 `preparation` 配置。准备继续使用全局时限与重试次数，等实际数据再决定是否拆出。

YAML 与 Python 输入采用同一归一化结果。装配把生效阶段时限交给 Kernel，保存配置并纳入 run identity；恢复核对覆盖后的行为值，等价的显式默认与继承视为同一值，实际时限或预算变化要求新运行。旧配置没有覆盖时仍使用原全局默认，不隐式增加长阶段秒数；旧 identity 编码兼容需在开发时明确映射，不能重写原事实。六阶段首次 deadline 固定、恢复和超时停止由 [Runtime §4.3.1](../D-20261105-1420-kernel-runtime/design.md#431-六阶段共用默认时限按需覆盖长阶段)维护。

`loop.budget` 仍只定义 run 级预算，Token 为主、费用可选。校验沿用非负 token_limit、有限非负 cost_limit 及明确币种/费用口径；零上限表示已达到限额，不表示关闭。未配置限额时仅记录用量。缺价格时保留用户配置意图，运行报告有效状态为 Token 预算 + WARN，并明确 `cost_limit_ignored` / `cost_unavailable`；没有 token_limit 时不因该费用配置停止。预算只消费 settled 事实，阶段只作结算检查点，完整计量与缺 usage 规则归 [call-metering](../../archive/D-20261105-1420-call-metering/design.md)。

组件的 `metering` 标记由所选适配器声明和组件配置透传进入装配结果，归一化后的标记参与组件行为身份；取值、默认与 Target `requires_usage` 的独立语义只由计量方案维护。Recipe 不从 Worker 是否存在或一次响应缺 usage 推断计量能力，不另设预算模式开关。

必须同步的契约：缺价格按 call-metering 的 B 方案降级为 Token 预算 + WARN。doctor / S_20 的 `model.prices` 对配置 cost_limit 而缺价格的情况必须为 warn，不得仅因 cost_limit 被配置就要求完整费用依据并 fail；仅配置 cost_limit、没有 token_limit 时也不阻断。实现前必须完成 S_20 及 doctor 对应契约同步，本次不修改这些文件。

待决问题：旧 run identity 的兼容映射留开发前确认，不以省略新字段绕过既有身份检查。

### 5.3 路径及实现绑定

配置加载时记录 Recipe 目录或 Python 显式提供的资源基准。公共路径字段在归一化时解析，组件路径按同一基准处理；文件范围模式交给目标根目录解释，不对任意字符串做环境展开或路径转换。

首版绑定 `module/name/config`，只检查所选组件。核对阶段方法、构造参数与组件校验结果，保留实现身份和源码摘要。执行插件检查代码时设置时限；组件作者仍应遵循不加载数据、不联网、不调用模型的校验约定。import 和 normalize_config 会执行第三方代码，同账户独立 Python 子进程可能写文件或联网；框架只保证自身不产生业务副作用，不能保证插件绝对无副作用。需要更强隔离时使用容器或独立用户，不把时限与进程隔离等同于安全沙箱。

所有本次接入的组件增加类方法 `normalize_config(config, *, base_dir) -> dict`。框架在受限时长的检查子进程中调用它，结果包含全部组件默认值且只能含 JSON 数据；该调用不实例化模型客户端。超时按配置检查失败处理，清理子进程后报告组件字段路径。`validation_timeout` 默认 5 秒，是调用检查器的参数，可由调用方调整；不作为一次运行的配置值。

检查结果还记录必要方法、`retry_safe` 与阶段所需能力。恢复安全性缺省为 `False`，由实现声明；内置算子按实际副作用补齐声明。所需模型能力与当前 Kernel 的支持范围核对，缺少 Worker 或阶段尚未接入该能力时在准备前报错。实现摘要沿用当前源文件校验范围，不声称覆盖全部传递依赖。

运行参数到既有对象的映射在装配处完成：`surface` 的三个列表对应 `SurfaceSpec` 的三个 `*_globs` 字段，`evaluation.recovery` 构造成 `Recovery`，`worker` 交给模型构建入口，`loop.budget` 交给 `UsageMeter`。计量器不以是否配置 Worker 为创建条件，从而能够接收 Target 或判分器主动上报的用量。

实现指纹只哈希选中组件的模块文件，当前源码依据为 `CO-RSI/v1_mvp/src/corsi/kernel/recipe.py:197`。它用于恢复一致性，不是版本管理，不覆盖依赖或同包其他模块。模块变化需拒绝同目录续跑；依赖变化可能无法由该指纹发现，不能据此宣称运行环境未变。

组件检查依赖 [Runtime 设计](../D-20261105-1420-kernel-runtime/design.md) 的 ProcessProbe 与终止确认，最小范围自检失败时不启动组件。超时、取消或检查失败均先处理已启动范围，确认结束后才释放其临时资源；清理未确认必须在错误结果中显式保留。doctor 默认不 import 组件，只有 `--components` 才调用这一检查。

### 5.4 用户参数与运行信息注入

归一化组件参数描述用户可选行为，运行信息携带框架确定的身份及资源。二者通过明确接口交付，禁止将用户字典无差别合并到框架信息中。适配器只取得其职责所需的运行资源。

例如 AlgoTune 的 `count`、`size`、`warmups` 和 `repeats` 属于配置，运行目录、`run_id`、根快照以及已准备资源属于框架交接。实际运行环境由适配器采集，必要条件进入评估身份。目标执行所需公开资源与私有判分资料分开提供。

适配器使用类方法 `from_runtime(config, runtime)` 构建实例；算子继续通过已校验的构造参数实例化，并在调用时取得原有阶段 Context。Target 的 `TargetRuntime` 包含运行目录、`run_id`、根快照身份、公开资源引用及公开执行条件；Benchmark 的 `BenchmarkRuntime` 另外持有私有资源引用和完整判分条件。工厂方法负责核对自身需要的环境条件，发现与保存条件冲突时报告差异。

运行上下文是框架构造的载体，不出现在用户 `config` 中。现有 AlgoTune 构造器的 `directory`、`run_id`、`runtime_id` 从此交接；`warmups`、`repeats` 仍是行为参数。目标和参考计时参数分别写入各自配置，准备结果声明参考计时条件，Target 工厂核对二者符合该 Benchmark 的可比性要求。首版不增加跨配置插值语言。

执行器请求将组件引用与运行上下文分别编码，子进程经 `from_runtime` 构造适配器。持久化上下文仅包含 JSON 字段和产物引用，Archive、模型客户端和锁对象不跨进程序列化。Target 不接收私有清单；共享运行目录路径不是文件隔离机制，实际目标执行仍须满足 S_05 的私有资料不可见要求。

### 5.5 Benchmark 准备

Benchmark 准备入口接收其已校验配置和受控的产物保存能力，读取或生成任务及必要资源。返回值覆盖固定任务、公开资源引用、私有判分资源引用与影响可比性的条件。返回数据要求可持久化，不能依赖仍存活的 Python 对象或临时目录。

框架验证任务 ID、划分和内容身份，并核对资源引用，随后保存完整准备结果。已有划分按 Benchmark 声明采用；需要生成或切分时使用其固定配置。每题执行前的环境准备与清理继续由评估流程承担，初始化不把同一可变任务工作区交给所有候选。

准备使用类方法，先于需要准备结果才能构建的判分实例：

```python
@classmethod
def prepare(cls, config: dict, context: PreparationContext) -> PreparedBenchmark: ...
```

`PreparationContext` 提供 `run_id`、此次 `execution_id`、有效截止时间，以及 `write_json(path, value)`／`write_bytes(path, value)` 两种持久化方法；写入遵循 Archive 的相对路径、不可覆盖和摘要校验规则，返回已有 `ArtifactRef`。公开、私有资料分别保存在框架分配的准备产物命名空间内。上下文不提供 Kernel、算子选择或 Surface 修改能力。

`PreparedBenchmark` 使用以下持久化结构。任务沿用现有 `Task` 的 `task_id`、`content_id`、`split`、`public_input`、`repetition`、`seed` 编码，初始化任务的 `repetition` 为 0，实际重复序号由评估引擎展开。`ArtifactRef` 沿用 `{path, sha256}`，`path` 相对运行目录；Task 中使用的文件引用须列入公开资源清单。

```python
{
    "schema_version": 1,
    "tasks": [...],
    "public_artifacts": [...],
    "private_artifacts": [...],
    "conditions": {
        "grader_id": "...",
        "runtime_id": "...",
        "metrics": {...},
        "failure_scores": None,
        "execution": {...},
        "grading": {...},
    },
}
```

`conditions.execution` 保存可给 Target 的执行条件；`grading` 保存判分侧参数，不能整体传给 Target。框架核对 ID 唯一性、划分、内容身份字段、指标声明、主指标及所有引用的路径和摘要；具体内容身份的生成与核对由 Benchmark 负责。Gate 必须有正式任务；启用演进时须有默认 Rollout 能使用的 Train 任务；未配置 Sealed 任务时显式审计报告无可用任务。准备得到的是固定数据条件，具体 evaluation 的任务选择、重复次数和种子仍由 Evaluator 组成正式评估身份。

恢复读取保存的准备结果，由适配器工厂核对当前必要环境，不再次调用 `prepare` 生成另一份数据。AlgoTune 的 `runtime_identity()` 从场景层移入数值适配层，为准备和恢复核对共用；实际数组继续以持久化产物保存。

### 5.6 初始化与 Kernel 交接

运行所有权先于初始化写入建立，并持续覆盖向 Kernel 的交接。装配与 Kernel 复用同一归属机制，不能在交接窗口释放后重新竞争，也不能让两个实例分别取得相互独立的初始化权和调度权。

```mermaid
sequenceDiagram
    participant C as 调用入口
    participant A as 公共装配
    participant J as Journal 与 Archive
    participant S as SnapshotStore
    participant B as Benchmark 准备
    participant K as Kernel
    C->>A: 生效配置、运行目录与新建操作
    A->>A: 取得运行所有权
    A->>J: 固定运行身份与配置
    A->>S: 捕获并保存初始快照
    A->>J: 保存根快照关联
    A->>B: 固定参数与产物保存能力
    B-->>A: 任务、资源引用与评估条件
    A->>A: 校验完整准备结果
    A->>J: 保存准备产物及完成事实
    A->>K: 已准备输入与运行所有权
```

产物先完整发布，再登记正式引用；准备完成事实就绪后才启动正式基线和演进。新运行保存初始身份时固定 `started_at` 与 `deadline`，Kernel 继承该截止时间，不能在进入六步循环时重新计算。准备调用受 `loop.stage_timeout` 和剩余 run 时限共同约束，恢复沿用 `loop.max_retries` 的剩余额度。独立 CLI 命令如何触发创建与执行，留给 CLI 入口设计。

准备完成点使用 Journal 的稳定逻辑键，不另建可变进度清单：`recipe:identity` 保存运行身份、生效配置、实现摘要和固定截止时间；`recipe:root` 保存根快照引用；`recipe:benchmark` 保存完整准备结果；`recipe:prepared` 保存前三项的关联及供 Kernel 使用的有效评估配置。文件仍由 Journal 发布到现有 `runtime/` 路径并登记 `runtime_recorded` 事实。

恢复先从 `recipe:identity` 对应的固定产物位置读取运行身份，再打开 Archive 校验并补齐原提交。身份产物尚未完整发布时，尚不存在可恢复的运行身份；已有目录只含框架创建的锁及未完成初始化临时文件时，恢复调用须提供 Recipe，才能清理可归属的临时写入并继续初始化；没有 Recipe 时报告缺少初始化输入，出现无法归属的文件则报告冲突。根快照及准备完成点通过原引用恢复，不从目录中文件数量推断。

外部价格文件或内置价格表在准备时捕获为运行产物，记录内容摘要；计量器消费该固定副本。运行恢复不重新读取原价格源，也不让 `CORSI_PRICES_FILE` 改变已保存依据。AlgoTune 的旧入口兼容行为与 Recipe 新入口分别处理，避免为接入 Recipe 静默改变已有运行。

所有业务目录创建、运行锁文件、身份写入、快照捕获、Benchmark prepare 与价格副本捕获均属于资源准备。init/run/prepare 复用 [doctor 检查核心](../../archive/D-20261114-1123-corsi-doctor/design.md)，按 §4 的“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”顺序执行；前三阶段检查及组件前置自检全部通过才进入本节初始化流程。preflight 每次启动重新执行，不复用历史 doctor 结果；第一批不提供 `--skip-preflight`。检查后状态变化仍由实际资源打开/持锁/提交处处理，预检不是原子事务。

### 5.7 中断、错误与清理

已提交准备步骤直接复用；完整产物存在而完成事实缺失时，按原身份检查后补交；只有部分产物时，不把它们当成完整任务清单。适配器可以复用已核验的生成资源，也可以安全重做未完成步骤，最终提交须满足同一计划。

输入、组件配置或身份冲突报错并定位字段；设施失败按已有恢复分类处理。写入失败处理原提交，状态不确定时停止推进。准备调用涉及外部执行时，先确认其结束再重执行或清理。正式事实和诊断产物保留，临时工作区在结束确认及证据保存后释放。

准备前失败时框架不留下业务输出树；组件的第三方副作用按 §5.3 另报，不能承诺回滚未知文件或远端操作。Recipe 将字段、类型、组件参数/能力及检查超时归为配置错误；探针、环境权限或清理未确认归为环境/执行错误，取消独立表达。命令退出码及错误优先级引用 [CLI §4.1](../../archive/D-20261105-1721-unified-cli/design.md#41-命令错误与输出)，检查状态引用 doctor §5.3；本节不重复映射。结果仍列出残留、未执行及被阻断检查；资源准备开始后的失败遵守本节原有持久化和恢复规则。

### 5.8 恢复、新运行与凭据

新建拒绝覆盖已有运行或无关文件。恢复以已保存生效配置与准备结果为依据，重建客户端和运行对象，核对实现及必要环境身份，再进入 S_07 的阶段恢复。资源检查根据新建或恢复的实际输入进行，已完成捕获的源文件不在恢复必需输入内。额外提供 Recipe 时比较归一化行为值；注释、键顺序和等价路径表达不作为运行变化。

密钥仅由运行时读取其环境变量引用。`.env` 加载是入口行为，不进入解析器，也不静默覆盖模型和预算配置。已保存根快照及任务不因原始文件后来变化而替换；缺失的正式资源须报错，不能重采样一份数据补成旧实验。

同目录续跑必须同时对齐选中组件实现 hash、运行配置和 Gate 条件 E/C；任一不匹配均拒绝，不提供本地开发的静默绕过。改代码应使用新目录；错误提示可说明 Fork 是未来衔接能力，但不能给出尚未提供的命令。未来 Fork 应保留源实现 hash、计算新 hash 并记录来源，旧运行保持只读。

#### 5.8.1 E/C/S 与未来 Fork 的边界

本节保留未来 Fork 的设计边界。通用 Fork 的跨运行导入属于后续设计；现行选中资源迁移见上文 [历史名称、冻结配置与恢复](#历史名称冻结配置与恢复)。E 表示分数可比条件，C 表示被评内容，S 表示搜索策略；同目录恢复仍要求完整运行配置匹配，不能用“只改 S”绕过恢复检查。

| 身份 | 内容与边界 |
| --- | --- |
| E：评估身份 | Target 适配器代码/配置，模型/provider/endpoint 身份，容器镜像，Benchmark 代码/配置，数据与题目内容、划分、metrics、failure_scores、重复数、评估 seed、评估超时、recovery、影响评估的依赖 |
| C：内容身份 | 快照文件路径、字节和可执行位，不含 parent_id/root_id；是内容比较依据，不能替换 S_02 中包含谱系的 snapshot_id |
| S：搜索身份 | select/rollout/diagnose/mutate/guardrail/gate、Worker、预算、搜索 seed、surface、experience、batch/population/ace/ahe |

未来跨运行复用只在 E/C 相同且旧 Gate 报告完整、正式、可校验时成立；E/C 不同或证据不足必须重评。只改 S 不要求重评；只改 Gate 策略可复用分数，但新决策按新 Gate 形成。Sealed、manual 和不完整报告不复用。旧报告不改写，导入需要独立事件及来源记录，不能复制文件即视为正式导入。

E 的依赖信息不能由当前模块指纹完整推出；缺少证据时不得断言 E 一致。Fork 的接口、来源封存及导入事务留独立后续设计，本次仅记录拒绝同目录混用和未来边界。

### 5.9 AlgoTune 配方与 Python 调用示例

计划将场景配方放在 `CO-RSI/v1_mvp/scenarios/algotune_convolution/recipe.yaml`。以下展示字段与组件的对应关系，尚不是可执行交付物；示例服务地址和模型名称须由使用者填写。`source: .` 相对于该配方目录，初始资产只纳入同目录的 `solver.py`。Task 数量与数值规模属于 Benchmark，优化目标属于 Mutate，权限属于 Surface。

```yaml
schema_version: 1
name: algotune-convolution
target:
  source: .
  include: [solver.py]
  exclude: []
  adapter:
    module: corsi.adapters.targets.numerical_solver
    name: NumericalSolver
    config: {warmups: 3, repeats: 10}
worker:
  client:
    module: corsi.substrate.model_client
    name: AgentCoreClient
    config:
      model: configured-model
      client_provider: OpenAI
      api_base: https://api.example.invalid/v1
      api_key_env: CORSI_MODEL_API_KEY
      timeout: 30
      max_tokens: 4096
  provider: custom
  model_name: configured-model
surface:
  editable: [solver.py]
  observable: []
  protected: []
operators:
  select: {module: library.select.greedy_best, name: GreedyBest}
  rollout: {module: library.rollout.full_or_random_sampler, name: FullOrRandomSampler}
  diagnose: {module: library.diagnose.raw_passthrough, name: RawPassthrough}
  mutate:
    module: library.mutate.direct_llm_patch
    name: DirectLLMPatch
    config:
      objective: 优化 solver.py 的 Solver.solve，保持卷积结果正确并降低执行耗时。
  guardrail:
    module: library.guardrail.syntax_check
    name: SyntaxCheck
    config: {required_entries: {solver.py: true}}
  gate: {module: library.gate.simple_hillclimb_gate, name: SimpleHillclimbGate}
loop:
  max_attempts: 1
  run_seed: 0
  stage_timeout: 60
  max_retries: 2
  total_timeout: 600
  budget: {token_limit: null, cost_limit: null}
evaluation:
  benchmark:
    module: corsi.adapters.benchmarks.algotune
    name: AlgoTuneConvolution
    config: {count: 10, size: 4, warmups: 3, repeats: 10}
  primary_metric: score
  repetitions: 1
  execution_timeout: 30
  grading_timeout: 30
  total_timeout: 300
  recovery: {max_retries: 2, initial_delay: 1, max_delay: 30}
```

该场景的 `count` 默认 10，表示每个划分的题数；`size` 默认 4；计时 `warmups` 默认 3、`repeats` 默认 10。数据生成沿用当前固定种子 1234 及划分规则，实际成员仍保存到准备结果。算法内部重复计时 `repeats` 与整个评估项目的 `evaluation.repetitions` 是不同层级。具体秒数是场景配置，框架不会根据所选 Benchmark 名称自动设置 300 或 600 秒。

Python 调用使用同一归一化与装配入口。首次运行与恢复通过两个函数区分，退出上下文后保留正式产物；下例不包含另建运行、额外预算覆盖或自动审计。

```python
recipe = load_recipe("scenarios/algotune_convolution/recipe.yaml")
with create_run(recipe, run_dir="runs/convolution-001") as run:
    result = run.run()

# 原进程退出后，恢复不要求原始 Recipe 仍存在。
with resume_run("runs/convolution-001") as run:
    result = run.run()
```

## 6. 影响与接入顺序

本次增加配置与启动能力，并补齐 Benchmark 准备协议。低层快照、Surface、事件和计量契约保持有效。Python 场景入口逐步改为构造配置并调用公共装配，维持现有数值评测协议和原始事实；适配器仍拥有算法及数据语义。

实施按依赖顺序进行：落实配置字段和接口定义、实现解析及组件归一化、补齐任务准备与初始化恢复、接入 AlgoTune 配方、验证 YAML/Python 等价及中断场景。各阶段的实现与测试记录进入后续 feature，本文不登记开发进度。

### 6.1 文档同步说明

本次修订 D，并将相关 Spec 同步为目标契约（待实现），仍待评审/实施。本次同步限于启动预检相关增量；下表其余条目仍按各自设计推进。以下契约分别由对应 Spec 维护，避免将本设计中的未来边界视为当前有效接口。

| Spec | 待同步点 |
| --- | --- |
| S_02 | 内容身份 C 与现有 snapshot_id 的区别；不得改变历史快照哈希解释 |
| S_04 | 未来导入事件与来源、旧记录不可变；随 Fork 单独设计，不在本批实现 |
| S_05 | E 的可比条件及正式 Gate 复用资格，依赖证据不足时重评；跨运行导入随 Fork 推进 |
| S_07 | 同目录恢复需配置、实现及 Gate 条件一致，仍按原正式事实继续 |
| S_11 | 四阶段、两入口共用核心、检查汇总、模块指纹和信任边界 |
| S_12 | preflight 调用点、错误聚合与退出码、validate 操作的公开路由 |

实现先拆纯计划与资源准备，再落实数据/组件检查及 Runtime 依赖，随后接入环境预检和 Experiment；开发证据放后续 F/B，保持既有初始化与恢复事实规则。

## 7. 兼容与迁移

现有 AlgoTune 运行通过原场景入口恢复。统一入口不得仅凭存在 `scenario.json` 就视为已完成 Recipe 初始化；只有所需配置、身份、任务和资源均可核对时，才能设计明确的接入路径。无法核对时保留旧记录并报告原因，不覆盖转换。

原 MVP 中的多阶段、多分支及自动发现规划保留。Recipe 首版只接入已支持的运行能力，后续扩展通过配置格式兼容规则和对应方案推进。此方案不承诺完整依赖打包、目录搬迁或跨机器无条件复现。

## 8. 验证设计与通过条件

沿用 S_11 的 R-01～R-08，不另设第二套验收定义。解析验证使用临时 Recipe 与等价 Python 输入；装配验证使用确定性适配器；初始化恢复使用真实持久化目录和进程中断；AlgoTune 用于真实公共装配流程。

- R-01～R-03：比较两种入口的生效配置，检查原对象、文件系统和模型调用计数。切换 cwd 加载同一文件，核对解析出的资产位置及 Surface 行为。
- R-04：以默认算子、目标及 Benchmark 完成根评测与一次演进；核对配置来源、实际任务、候选提交和正式记录。可控模型先证明流程，真实模型验证单独安排。
- R-05：在运行身份保存后、根快照保存后、任务生成途中、准备产物发布后及完成事实提交后退出；恢复核对身份、生成调用数、完整任务成员及引用。两个进程同时进入时只有一个取得运行所有权。
- R-06～R-07：同配置创建两个目录，核对身份独立；原运行中断后删除原配方或修改种子，恢复仍使用保存输入。改动模型、算子、任务配置或预算应报告具体冲突，已提交阶段与截止时间保持不变。
- R-08：扫描配置与正式产物，不得出现测试密钥；更新同名凭据可建立客户端，环境文件里的模型和预算值不覆盖 Recipe。

开发还须验证配置到现有对象的映射、准备资源编码及运行锁交接；检查通过不替代实际模型可用性或平台进程验证。配置检查使用替身组件构造超时、非法返回值和缺失能力；恢复验证加入价格源删除及进入上下文后尚未调用 `run()` 就退出的窗口。

2026-11-14 增补以下验收计划；均需从公开 Recipe/Experiment 入口观察业务目录和外部调用，不能仅靠内部检查器返回值证明无副作用。

| ID | 构造与操作 | 通过条件 |
| --- | --- | --- |
| CV-01 | 字段/六阶段/模式/Surface 多个独立错误 | 一次报告全部独立问题，blocked 可见；无目录、下载、快照或模型调用 |
| CV-02 | import/签名/能力/normalize_config 错误及检查超时 | 组件定位准确，范围结束与残留可核对；框架无业务输出，不将插件副作用冒充绝对无副作用 |
| CV-03 | 探针不可用、Docker/缓存/凭据/权限错误 | 依赖检查 blocked；错误分类及命令结果符合 CLI §4.1，残留不隐藏 |
| CV-04 | 等价 Recipe 与 Experiment 输入，包括 Experiment 派生 Recipe 错误 | 共用核心且同顺序判定；数据之后、组件之前实际执行最小范围自检，Experiment 不先写树再校验；全部检查通过后才准备 |
| CV-05 | 原目录恢复，分别变更实现 hash、运行配置、Gate E/C | 不匹配拒绝且旧事实不变，匹配沿原进度恢复；实现变化要求新目录，Fork 只作未来提示 |
| CV-06 | 改选中模块、未选模块、依赖文件 | 仅选中模块改变指纹；依赖未被覆盖明确为已知限制，不能借 hash 相同宣称 E 一致 |
| CV-07 | 评审未来 Fork 的 E/C/S 判定表 | 同目录恢复与跨运行复用分开；Gate/manual/Sealed/完整性边界无混用；不以本项声称 Fork 已实现 |
| CV-08 | 校验结束后环境变化、已有目录及准备中断 | 实际资源打开仍报错；不覆盖旧目录；准备开始后的恢复遵守原 R-05–R-07 |

第二批配置验收仅增加以下场景，实际执行归开发阶段。

| ID | 场景 / 操作 | 通过条件 |
| --- | --- | --- |
| RC-01 | YAML/Python 的省略、空映射、六阶段覆盖及显式默认 | 生效值一致；未覆盖阶段继承；输入不变；全局重试与准备配置不变 |
| RC-02 | 非法阶段、timeout、空覆盖项及阶段 retry/budget 字段 | 数据检查定位字段，不创建资源、不启动模型；合法值完整传入 Kernel |
| RC-03 | 恢复时等价覆盖、改变覆盖或改变预算 | 等价行为按兼容映射核对；实际变化拒绝；已保存 deadline 不重算 |
| RC-04 | 缺价格的 cost_limit，分别有/无 token_limit，经过 doctor/启动预检 | model.prices 为 warn，不因缺价格 fail；报告 cost_limit_ignored/cost_unavailable；有 token_limit 时仅该预算生效，无 token_limit 时不因费用配置停止；不声称费用上限生效 |

## 9. 已知限制

组件参数检查不能证明模型服务或实际任务运行成功。Python 插件的副作用约定和调用超时不构成 OS 文件沙箱。固定任务与配置可追溯，但外部服务、动态环境及未记录依赖仍可能影响结果，适配器须明确其必要运行条件。

首版仅支持已接入的六步运行和 Benchmark 准备。完整命令行、名称发现以及阶段 model／ask／probe 扩展需要各自的接口和实现，不通过配置占位视为可用。

模块指纹不覆盖依赖变化；E 的证据范围比模块 hash 更广。校验与资源使用之间存在时间窗口，环境可能变化，因此准备中的实际权限、锁和资源错误仍需处理。组件子进程只隔离检查生命周期，不隔离同账户文件或网络副作用。

## 10. 按日期记录的评审与设计修订

2026-11-05，用户在会话中确认 Recipe 最小范围、公共装配职责、六块配置及 Benchmark 准备归属；随后确认配置校验、组件绑定、初始化恢复、新建与续跑、凭据处理八项工程建议。路径基准经示例解释后单独确认。本稿据此整理，确认覆盖职责与行为边界；本次后续修订在上述边界内补齐字段、默认值、Python 入口、适配器工厂、准备结果编码及 Journal 提交点，并核对现有 Kernel、Evaluator、计量和 AlgoTune 的调用链。接口定义为开发目标，尚未实现；本次修订不新增用户审批记录。

2026-11-14，用户对话确认第一批文档归属；本稿的设计补充为：配置校验前置修订本设计，不另建 corsi-config-validation；补充四阶段、Experiment 内存计划、强制 preflight、实现指纹及未来 E/C/S 边界。保留原作者、active/in-development 状态及既有初始化恢复方向；本次不新增 approved 或批准日期，不将新增目标追溯为历史批准。关联 doctor 为 [D-20261114-1123-corsi-doctor](../../archive/D-20261114-1123-corsi-doctor/design.md)，使用流程为 [D-20261114-1126-corsi-usage-skills](../../archive/D-20261114-1126-corsi-usage-skills/design.md)。

2026-11-14，后续已将相关 Spec 同步为目标契约（待实现），仍待评审/实施；本次同步不表示批准。

2026-11-14（第二批修订）：按本次用户给定决定补充 §5.2.1 和 RC-01–RC-04，仅涉及阶段覆盖及预算配置衔接。保留原 author/status 与第一批正文；未修改 Spec，未新增评审人或批准。非目标为 preparation 独立配置、阶段预算和计量规则的第二份定义。

2026-11-14（首轮 review 修订）：将缺价格降级明确为实现前必须同步的 doctor/S_20 契约，RC-04 直接以 WARN/Token 降级判定；本次不修改 Spec 或 doctor 设计，不新增审批记录。

## 11. 参考与开发交接

契约入口为 [S_11](../../../specs/corsi/S_11_recipe-assembly.md)、[S_05](../../../specs/corsi/S_05_evaluation-engine.md) 和 [S_07](../../../specs/corsi/S_07_kernel-runtime.md)。关联技术方案为[持久化执行与中断恢复](../D-20261105-1420-kernel-runtime/design.md)、[三分评估与反馈隔离](../../proposals/D-20261105-1420-evaluation-engine/design.md)及[模型接入与计量](../../archive/D-20261105-1420-call-metering/design.md)。后续实施归档尚未建立，开发交接沿用本文范围与 R-01～R-08。

以下工程来源按本地固定版本进行源码核查，未执行参考项目测试。

- [FlashRSI config.py](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/config.py)：重复键检查、默认值归一化、读取与新运行目录创建分开。其字段覆盖优先级不直接作为本项目规则。
- [FlashRSI runner.py](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/runner.py)：选择组件、准备目标与 Benchmark、每次创建新运行的入口。该新运行流程不作为 CO-RSI 恢复协议。
- [FlashRSI Benchmark](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/core/benchmark.py)及[任务划分](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/benchmarks/_data.py)：加载与判分分离、确定性划分及固定成员消费。
- [RSIHub recipe.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/composition/recipe.py)及[catalog.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/composition/catalog.py)：字段错误定位、选中组件校验、带超时的参数检查和实现摘要。
- [RSIHub 配置规约](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/frozen/config.py)：组件负责参数归一化；本项目仅采用职责，不引入其整套声明语言。
- [RSIHub workspace.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/workspace.py)、[splits.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/splits.py)和[driver.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/driver.py)：目标预准备、任务内容清单、运行锁与已有进度恢复。完整初始化续跑由 CO-RSI 已有正式记录机制补齐。

## 高阶算子关联：高阶算子的配置接入关系

关联设计：[六步算子与策略组合](../../archive/D-20261105-1420-operators/design.md)（D-20261105-1420-basic-operators）。2026-11-05 用户确认详细规则并授权开发；既有其他设计决定继续有效。

高阶算子继续通过既有 Recipe 和公共装配入口接入，策略参数由各实现 normalize_config 校验；不为高阶配方另建启动函数。新增 model/probe 等能力只有在运行提供方真正接线后才允许通过 required_capabilities 校验。

能力检查支持 Diagnose/Mutate 的 model 及 Guardrail 的 probe，ask 仍不可用。归一化配置与所选实现仍参与原运行身份核对。组件参数由算子方案及 S_08 维护，本文现有初始化、路径、准备和恢复选择继续有效。

</details>
