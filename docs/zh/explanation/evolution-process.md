# 从配方到选中版本

一次运行能恢复，是因为框架保存了当时使用的任务、组件和初始输入。Experiment 描述要做的实验，Recipe 绑定框架实际调用的组件，运行目录保存这一次执行的身份和进度。

## 从实验定义到运行实例

| 对象 | 由谁产生、供谁读取 | 何时固定 |
| --- | --- | --- |
| Experiment | 一份 `schema_version: 3` 的 YAML，直接声明数据、Harness、方法、算子和预算。 | 准备阶段保存有效配置和作者文件的来源摘要。 |
| Recipe | 可直接由用户编写，也可由 Experiment 的准备过程生成，供内核装配 Target、Benchmark、Worker 和演进策略。 | 装配时解析引用、校验能力和参数，并记录有效配置。 |
| 运行目录 | 框架创建并持续写入，恢复入口和报告都从这里读取。 | 启动时建立运行身份。后续以该身份追加过程事实、评测和版本结果。 |

从模板创建实验时，把需要的阶段与参数写入同一份 v3 Experiment。文件内可通过 YAML 锚点和 `<<` 复用配置。运行限制写入 `loop`，编排参数写入 `orchestrator.config`，算子参数写入 `orchestrator.operators.<阶段>.config`。数据文件、资源目录和冻结资源来源仍可按路径引用。

以 Experiment 启动时，准备过程选择并保存任务成员、评分协议和初始材料，再生成 Recipe。直接提供 Recipe 时，框架从声明的初始材料和 Benchmark 准备一次运行。相同配置可以启动多个独立运行，各自使用独立的输出目录。 [实验准备](../../../src/corsi/run/experiment.py) · [运行入口](../../../src/corsi/run/command.py)

## 组件怎样绑定

以 Select 的 `use: greedy_best` 为例。Recipe 解析器在该阶段的注册表里找到模块与实现名，验证配置与组件接口，得到框架实际调用的 Python 引用。`module/name` 可以直接指向实现。其他阶段按各自接口解析，配置中的兼容字段会先归一到当前字段。

Target、Benchmark 和可选 Worker 同样绑定各自实现与配置。Orchestrator 的入口决定运行如何组织调用。框架按解析后的绑定执行并提交结果。阶段接口与注册步骤由开发指南维护。 [Recipe 解析](../../../src/corsi/kernel/recipe.py) · [Operator 绑定](../how-to/develop-corsi.md#14-注册并装配-recipe) · [Orchestrator 注册](../how-to/develop-corsi.md#14-注册并装配-recipe)

## 运行保存哪些依据

- **输入与条件。** 保存任务成员和内容身份、评分协议、准备后的运行资源以及初始快照。Experiment 的外层目录包含 `input/recipe.yaml`、展开配置及数据清单等输入，实际执行归档位于 `run/`。
- **绑定与身份。** 内核以 `recipe:identity` 保存有效配置、组件实现身份及预期初始快照等信息。恢复会读取已保存的组件引用，并重新核对兼容性、实现摘要及已准备的运行材料。
- **执行进度。** 调用结果、轮次终态、评测、用量和截止时间等事实持续写入原归档。配有报价时，运行保存实际使用的报价，恢复沿用。 [运行装配](../../../src/corsi/kernel/assembly.py) · [提交与恢复](execution-and-recovery.md)

## 短名变化怎样影响原来的运行

假设原运行由 `use: greedy_best` 解析为类 A，此后注册表将它指向类 B。

| 操作 | 框架依据什么处理 |
| --- | --- |
| 读取历史报告 | 直接读取正式归档，当前短名映射无需参与。 |
| 原目录恢复 | 使用已保存的类 A 引用、配置和输入继续核对。原类或实现身份变化会触发身份冲突。 |
| 恢复时另传 Recipe，短名解析到类 B | 有效实现和原身份不同，框架拒绝用它继续原运行。使用新策略时应创建新运行目录。 |

判断原运行身份时，先看已保存的完整绑定和输入。短名服务于配置选择，重用同一个名称并不能让另一个实现继承原进度。 [装配与冲突测试](../../../tests/system_tests/kernel/recipe/test_recipe_assembly.py) · [短名与恢复测试](../../../tests/system_tests/kernel/recipe/test_custom_recipe_resume.py)

## 候选生命周期与 Scope

一次尝试从选定的父版本开始。Optimize 在独立工作区产生修改，底座按实际文件差异校验权限并生成候选快照，之后才进入初筛和版本选择。候选快照是可追溯的文件状态，正式轮次和版本事件说明它被怎样使用。

## 父版本、工作区和快照

父版本是一次尝试的起点。框架从父版本创建编辑工作区，绑定父版本 ID 和不可变的 Scope。父版本与候选视图沿用这套权限。Optimize 通过 `CandidateWorkspace` 修改可编辑文件，其他阶段按接口获得所需的只读视图。换用新的权限需要另开编辑工作区。

快照保存完整文件状态和父子关系。文件状态包含原始字节及可执行位。快照引用绑定到内容和父子身份，供后续物化、评测及比较。父版本的隐藏文件在形成快照时仍由底座保留。 [阶段接口](../../../src/corsi/contracts/interfaces.py) · [快照存储](../../../src/corsi/substrate/storage/snapshot_store.py)

## Scope 怎样约束修改

| 权限 | 在受管编辑视图中允许的行为 |
| --- | --- |
| Editable | 可以读写。 |
| Readonly | 可以读取，实际变更会在提交前被拦截。 |
| NoAccess | 从编辑视图排除，禁止修改。 |

同一路径按 NoAccess、Readonly、Editable 的顺序解析，未匹配的路径为 Hidden。规则支持精确路径、单层 `*` 和独立路径段 `**`，按大小写匹配。`src/*.py` 只匹配一层，`src/**/*.py` 可匹配多层。`resolve()` 检查权限，`matching_rules()` 返回命中规则，`violations()` 检查结构化差异。空规则会产生警告。

例如，候选可以读取 `context/spec.md` 并修改可编辑文件。若 Worker 绕过编辑接口改写了只读规格，实际文件差异仍会触发 `ScopeViolation`。未受管的新文件同样会被报告。错误保留违规路径、变更类型、权限及命中规则。Scope 负责受管文件视图和提交校验，执行环境的隔离由受管执行与适配器处理。 [权限实现](../../../src/corsi/substrate/storage/scope_guard.py) · [权限与快照测试](../../../tests/unit_tests/substrate/test_snapshot_store.py)

## 修改怎样成为可评估的候选

1. Optimize 在工作区修改文件。底座检查实际差异并校验与父版本及 Scope 的绑定。若没有差异，本轮可结束为 `no_change`，无需保存候选。
2. 校验通过后，底座保存快照并返回候选 ID 与结构化差异。该快照现在可以作为评测对象。
3. Filter 初筛已形成的候选。默认编排在 `rejected_filter` 时结束本轮，并跳过该候选与父版本的正式 Validation 比较。支持 TrainProbe 的配置仍受允许版本和 Train 任务的检查。

更换 Filter 只改初筛策略，Scope 继续由快照底座强制执行。底座按结构化差异做权限检查，行级文本对比及二进制摘要供人阅读。 [候选生成](../../../src/corsi/substrate/storage/snapshot_store.py) · [默认编排](../../../library/common/orchestrators/default.py) · [Filter 开发](../how-to/develop-corsi.md#12-实现阶段策略)

捕获、扫描前应确认没有并发写入。快照文件先完整写入临时文件，再用同目录硬链接发布，文件系统不支持时显式失败。`FileRules` 在运行中保持固定，受管声明展开由调用方负责。`materialize()` 提供完整运行目录，`edit()` 提供受 Scope 限制的编辑视图。两者退出时清理自己的临时目录。 [快照存储实现](../../../src/corsi/substrate/storage/snapshot_store.py)

## 准入裁决与正式晋升

| 要确认什么 | 查看哪项证据 |
| --- | --- |
| 已形成可以追溯的候选 | Optimize 的 `stage_result` 完成，其引用的结果产物有候选快照 ID。 |
| Gate 已给出裁决 | Gate 的阶段结果或受管调用结果有接受与否及理由。 |
| 默认编排已正式晋升候选 | 同一轮的 `attempt_finished` 状态为 `promoted`，其中引用该候选。 |
| 最终交付的是哪个版本 | 读取运行结果的 `selected_version`。在回放版本状态时，框架也处理 `version_promoted` 和 `version_activated` 等正式事件。 |

候选文件和 Gate 裁决可能先于轮次终态写入。看到候选快照时可以确定对象存在，确认默认流程的晋升应继续找 `promoted` 的尝试终态。其他编排还有 `admitted` 或 `updated` 等状态，框架按正式事件区分候选池成员、当前版本和最终选中版本。 [归档事件](../../../src/corsi/contracts/records.py) · [版本状态](../../../src/corsi/kernel/state/versions.py) · [晋升写入恢复测试](../../../tests/system_tests/kernel/recovery/test_kernel_runtime.py)
