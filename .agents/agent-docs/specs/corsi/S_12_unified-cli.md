---
id: S_12_unified-cli
title: 统一命令行规约
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi
- src/corsi/run
- src/corsi/views
files:
- src/corsi/cli.py
- src/corsi/run/command.py
- src/corsi/run/experiment_run.py
- src/corsi/views/publication.py
- src/corsi/views/catalog.py
- src/corsi/views/comparison.py
- tests/integration/experiments/test_experiment_output.py
- tests/integration/cli/test_cli.py
updated: '2026-11-25'
designs:
- D-20261125-1721-jiuwenswarm-harness-unification
- D-20261125-1923-corsi-run-views
- D-20261117-1528-corsi-experiment-composition
- D-20261114-1123-corsi-doctor
- D-20261109-1053-corsi-readable-experiments
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261105-1721-unified-cli
- D-20261106-1015-corsi-agent-integration
- D-20261109-0949-corsi-qa-benchmarks
- D-20261109-1449-corsi-evaluation-recovery
---

# 统一命令行规约

本规约定义核心运行命令、Agent 环境命令和 Experiment 实验入口。Experiment 按配置与计划、准备与恢复、执行模式、报告与比较四组组织。命令使用 S_11 的 Recipe 与公共装配，业务参数继续由 Recipe 管理。运行身份、恢复规则、评估隔离和计量分别沿用对应底座规约。

## 1. 范围与事实归属

`corsi` 与 `python -m corsi` 提供相同的 `prepare`、`run`、`evaluate`、`report` 命令。运行目录由调用者显式指定，资源按 Recipe 规则定位。

Recipe 是声明配置；运行目录中的正式事实保存准备结果、演进和评估进度；报告是这些事实的派生视图。报告中的读取序号表示本次看到的归档边界，不表示运行已经结束。

## 2. 不变量

下列要求同时适用于两个命令入口和它们调用的公共服务。

- I-1：命令行不另设尝试次数、预算、模型或算子配置覆盖。
- I-2：恢复保持运行身份、固定截止时间、累计用量和恢复次数。
- I-3：显式评估不会推进演进或替换演进的正式 Gate 依据。
- I-4：`report` 不创建目录、不补写记录、不恢复执行、不实例化模型或适配器；`experiment summarize/index` 只写派生阅读文件，不恢复执行或调用模型。
- I-5：JSON 结果独占 stdout，进度和诊断进入 stderr；实际凭据不输出。

## 3. 接口契约

运行与报告命令使用 `--output`。它指向 Experiment 输出或直接 Recipe 的运行目录，`report --index` 也接受包含多个 Experiment 的上级目录。`corsi --help` 提供各命令入口，子命令帮助说明适用的输入和选项。`--format text|json` 选择输出，缺省为 `text`。业务完成与命令完成分别表达。零分、拒绝、无修改及已记录的尝试失败仍保留原始状态。

### 3.1 初始化

`prepare --recipe PATH --output DIR` 校验配置并创建新运行，准备根快照和 Benchmark 任务，保存结果后退出，不执行演进或评测。非空目录不作为新运行使用。

`prepare --resume --output DIR` 恢复已有初始化，仅完成准备；必要时可再次提供原 Recipe，框架核对一致性。首次身份尚未保存时，使用 `prepare --recipe PATH --resume --output DIR` 提供原 Recipe。Experiment 配置通过原目录恢复。截止时间从首次身份创建起计算，初始化后的等待时间计入运行时限。

### 3.2 演进

`run --recipe PATH --output DIR` 创建并运行新 Recipe。

`run --resume --output DIR` 使用保存的配置完成剩余准备并执行或恢复六步循环。已结束运行返回原结果；不存在可恢复身份时报告错误。并发占用同一运行的操作失败返回，不另起一次运行。

### 3.3 显式评估

`evaluate --output DIR --snapshot ID --split train|val|test --evaluation-id ID` 评估指定的本运行已记录快照。Train、Validation 使用固定任务及条件；Test 仅在演进结束后评估最终可接受版本。评估遵守原运行预算与截止时间。

评估 ID 为非空字符串，在运行内唯一标识评估请求；`baseline`、`test-audit` 和 `attempt-` 前缀由内核保留。相同 ID 与相同版本、划分、条件恢复或返回已存结果；不同请求复用同一 ID 时拒绝。新 ID 表示独立评估，原结果保留。显式评估与内核评估的 ID 冲突同样拒绝。

记录保持数据划分和调用用途两个维度：`purpose` 仍为 Train、Validation 或 Test，显式评估附带 `invocation=manual` 元数据。该结果供报告查询，不进入优化算子的历史或默认父本评分依据。用量进入原运行累计记录。

### 3.4 只读报告

`report --output DIR` 展示准备／运行状态、停止原因、版本、尝试、评估引用与指标，以及累计用量。未结束的尝试和失败记录一并保留。已登记但没有正式报告的手动评估显示为 `pending`，不据此推断进程存活。失败计分、覆盖率和提醒分别展示，不为缺失数据推算分数。

读取期间只呈现已提交事实。若末尾存在无法解析的尾行，返回完整前缀并标明不完整及位置；中间损坏或完整记录不符合契约时失败。报告不执行修复。输出 JSON 为对象，终端摘要包含上述结果的可读表示。

### 3.5 doctor 与配置校验

`corsi doctor [--recipe PATH | --experiment PATH] [--active] [--components] [--deep --image IMAGE] [--probe-model [--model-ref PATH]] [--strict] [--format text|json]`；模块入口行为一致。运行入口使用 `prepare`、`run`、`evaluate` 和 `report`，Agent 环境管理使用 `agent`。

--recipe 与 --experiment 互斥，分别输入 Recipe 或 Experiment YAML。无输入时执行主机诊断，配置相关检查为 skip；结果不能声称特定配置已可运行。默认 text，JSON stdout 为单个结果对象；检查结果结构和脱敏规则见 [S_20](S_20_doctor.md)。

默认诊断读取本地信息。配置需要本机 Broker 时，诊断还查询 Docker Engine 和已有服务的就绪情况。`--active` 执行最小范围自检。`--components` 执行自检、Recipe 组件校验和适用的只读环境检查。`--deep` 与 `--probe-model` 分别授权容器和模型探测。实际检查 ID 见 [S_20 §4](S_20_doctor.md#4-主动检查与启动交接)。

不提供独立 validate 子命令。使用 Skill 的 validate 动作由 `doctor --components --recipe PATH` 或 `doctor --components --experiment PATH` 完成；它与正式启动共享 S_11 校验核心。

### 3.6 启动预检与 Experiment 准备

Recipe 与 Experiment 的 prepare/run 在资源准备前执行 [S_11 §3.6](S_11_recipe-assembly.md)。每次启动重新执行最小范围自检及适用环境检查，不提供 skip-preflight；恢复按原保存输入检查。report 保持只读；summarize 仅刷新派生阅读文件，不触发启动预检或模型调用。

一条顶层运行命令执行一次 preflight。自动准备和初始化共用其结果；检查次序及组件归属见 [S_11 §3.6](S_11_recipe-assembly.md#36-统一校验与准备顺序)，检查项目及结果见 [S_20](S_20_doctor.md)。

Experiment 在内存中生成派生 Recipe，通过校验后才冻结 YAML、创建归属元数据及准备资源。校验失败只输出脱敏结果和 stderr 诊断，不创建 output、_debug、reports 或日志目录，已有目录保持不变。通过校验并进入资源准备后，失败证据才保留在本次归属明确的 _debug 暂存位置，并返回实际位置；已发布实验沿用既有报告规则。

执行入口按启用的 Target 和 Worker 配置选择外部 Broker 或准备本机 Broker。宿主执行数据、调度、评分和归档。已有本机 Broker 归档固定 Engine、端点、镜像 ID 和模型策略身份。恢复和手工快照评估沿用该身份。已记录本机 Broker 的归档应清除外部 Broker 环境变量后继续执行。已有运行恢复时先核对冻结 Recipe 和实现身份，再进入 Broker 准备。帮助、配置预览、本地后端检查及报告可在无 Docker 环境运行。自动 Broker 的 Target 调用服务限额由宿主 `CORSI_BROKER_MAX_CALLS` 指定，缺省 11，属于服务策略身份。外部 Broker 的部署限额通过认证就绪接口读取。CLI 在派发前拒绝已发现的超限配置，显示申请值和允许值。无法提供派发前限额或所需能力的旧外部 Broker 须升级，CLI 在派发前退出。各角色预算含义见 [S_15](S_15_agent-components.md)。

标准官方镜像配方分别装配 Target 与已注册 Worker。AHE 使用 MiniAgent Worker 镜像。基线只准备 Target。容器 Worker 不加载宿主后端目录，显式本机 Worker 可通过 `agent.worker.container_image: null` 或独立的 `agent.worker.environment` 选择。冻结资源迁移沿用来源 Target 的执行契约。容器 Worker 要求 Broker 声明 `native_worker_v1`。容器连续会话要求 `native_session_v1`。

旧 JiuwenSwarm SearchQA 和 HotpotQA Experiment 将空参数 `EpochBatchSampler` 占位按方法模板装配。GEPA 使用反思 minibatch，ACE 使用方法的任务流，OPRO 与 AHE 使用完整 Train，保留 Train 原顺序。旧 AHE 的等价固定 Gate 由编排器提供。已冻结 Recipe 继续使用归档身份检查。

### 3.7 Agent 环境命令

`agent check --backend miniagent|jiuwenswarm [--environment DIR]` 无模型检查主环境、平台和后端依赖；ready=false 返回 1。主依赖以随包的 A 项目声明为准。检查不等于模型服务认证。

`agent setup --directory DIR [--source-cache DIR] [--offline]` 仅安装可选 JiuwenSwarm，限定 Linux x86_64 / Python 3.12；固定哈希依赖与六个上游源码提交。专用目录具有定义摘要、非阻塞安装锁和最终检查通过后的 backend.json。非受管目录拒绝，相同定义复用时重新核验，不重新安装；改变定义使用新目录。超时、取消、输出上限与进程清理沿用 ProcessRun。

`agent prepare` 已退役；固定数据与 harness 的正式准备统一使用 `prepare --config FILE --output DIR`。合成 smoke 准备仅作为内部测试 fixture，不提供另一个 CLI 入口。

Agent 检查与配置解析可在 Windows 导入 CLI，正式 prepare/run/evaluate 仍要求 POSIX。其余命令、JSON 通道、脱敏及恢复规则保持不变。CLI 不隐式同步主虚拟环境。

### 3.8 Experiment 配置与计划

`agent plan --config FILE` 解析 Experiment YAML，默认显示实验、Benchmark、各角色的 Harness、执行方式、镜像、有效操作预算和编排概要。显式 `--format json` 返回展开的 `config`、语义 `sha256`、每份来源 YAML 的字节 SHA 和 `model_calls=0`。计划只读取配置和声明资源。执行就绪状态由 `doctor` 检查。

`agent plan --config`、`doctor --experiment` 及新实验的 `prepare`、`run`、`evaluate` 的 `--config` 接受文件路径或 `builtin:<benchmark>/<profile>.yaml`。用户 YAML 和源码示例使用相同路径规则。`run --resume --output DIR` 从固定配置与原归档确定执行方式。新运行记下基线或演进模式，旧冻结评估从已有归档识别模式。已安装的 CLI 从 wheel 读取内置 profile，单文件规则由 [S_11](S_11_recipe-assembly.md) 定义。

输入可以是完整 V1 或 V2 组合。V1 可直接声明 `mode`，V2 将 `mode` 和所选方法一起保存为组合身份。新运行在创建输出目录前校验模式与动作。恢复读取冻结配置或 V2 选择，沿用原运行模式。字段约束见 [S_11 §3.9](S_11_recipe-assembly.md#39-experiment版本2组合入口)。

Experiment schema、默认值和 benchmark/options 校验由 [S_11 §3.7](S_11_recipe-assembly.md#37-experiment-配置与编译)维护。`prepare --config` 消费该计划，按 §3.6 校验后生成并冻结派生 Recipe。

资源声明、Editable/Readonly 范围和策略装配也归 S_11 §3.7；算子行为见 [S_08](S_08_basic-operators.md#38-benchmark-文本资源策略)，资源 profile 与网关执行条件见 [S_15](S_15_agent-components.md#1-快照-target)。CLI 不另设权限或策略参数覆盖。

训练计划和批次装配由 [S_11 §3.8](S_11_recipe-assembly.md#38-train-epoch-训练装配)维护。执行命令消费派生 Recipe 的尝试上限，恢复继续使用冻结配置，不通过命令参数截断训练。

### 3.9 Experiment 准备与恢复

准备先执行 §3.6 的预检，再创建输入和目录归属信息。恢复核对冻结配置、已发布 Recipe 和原运行身份。

准备、启动与恢复使用同一组冻结输入，各入口的行为如下：

| 入口 | 前置条件与输入 | 动作与保存结果 |
| --- | --- | --- |
| `prepare --config FILE --output DIR [--dataset-cache DIR] [--offline]` | 空输出目录；缓存与 offline 可合用 | 经 §3.6 预检后，通过 `prepare_experiment` 生成 `input/` 和 Recipe，保存 `reports/experiment.yaml` 与 `reports/experiment.json` 等归属证据，文件及摘要见 S_11；不调用模型 |
| `run --config` | 使用与 prepare 相同的配置和输出参数 | 自动 prepare/init，再调用 `RunSession.run`；仅显式指定 `--audit-final` 时评测最终 Test |
| `--resume --output DIR` | 仅接受本入口拥有的目录，不接受 `--config` | 校验冻结 YAML 语义与已发布 Recipe 摘要，按原 `resume_run` 恢复 |

凭据、相对路径及后端环境的配置约束见 [S_11 §3.7](S_11_recipe-assembly.md#37-experiment-配置与编译)。运行继续复用原内核、预算、晋升和计量规则。

### 3.10 Experiment 执行模式与最终留出

演进、冻结评测和资源迁移分别声明运行目的。迁移先完成资源准备，再按冻结评测执行；已有运行不能通过恢复切换模式。

#### 3.10.1 演进与冻结评测

`evaluate --config YAML --output DIR` 在独立输出目录只评估初始快照的 Test。对完整的 V3 演进配置，装配在组件和环境预检前选定评测操作，生成零次尝试、无 Worker、无训练阶段的生效 Recipe。初始资源、抽样、评分、Target 和评测条件沿用源配置。执行只需要 Target 的模型凭据。零次尝试的旧基线配置及下文的冻结迁移继续使用同一入口。

`run --resume --output DIR` 按冻结操作恢复。`evaluate --resume` 恢复已有评测，拒绝将已准备的演进目录改为初始评测。`prepare --resume` 可以完成原操作的输入准备。与本次评测相关的归档身份见 [S_11](S_11_recipe-assembly.md)，显式选择历史快照见 §3.3。

`run --audit-final` 按 [S_21 的方法结束条件](S_21_orchestration.md#13-方法终态和最终选择)核对归档与所选版本，再对该版本使用保留的 `test-audit` ID。留出反馈不交给 Worker，也不另设候选选择或晋升逻辑。

显式最终审计也可使用达到优化总时限后已选定的版本。Sealed 使用独立评测时限，并继续遵守取消与原有模型预算。达到优化时限的事实在报告中保留。

未满足结束条件时，返回 `final_audit.status=not_started`、`reason=evolution_incomplete` 和退出码 1。未配置或未完整执行留出也返回 1。正常输出附 `final_audit`，通过公开只读报告刷新累计 `usage`；默认 run 的保存结果和输出保持原行为。重复调用复用已有评测事实，不新增模型请求。

#### 3.10.2 冻结资源迁移

`agent plan` 只解析源运行路径，不读取源运行。`prepare --config` 核验源运行完成状态与所选快照，并将迁移资源固定到目标初始快照；恢复不再读取外部源运行。

冻结迁移使用 `evaluate --config`，只评估目标 Test，不执行目标 Validation、Train 或候选阶段。迁移成绩与目标独立优化成绩分别报告。`transfer_from`、`transfer_resources` 的校验、复制边界及正式 YAML 路径见 [S_11 §3.7.5](S_11_recipe-assembly.md#375-冻结资源迁移配置)。

### 3.11 Experiment 报告与比较

`report --refresh --output DIR` 刷新单实验派生阅读文件，`report --index --output DIR` 刷新总目录、批次或直接实验目录的导航与比较页。两者只读取已提交事实，不调用模型或执行评分，不修改 `input/`、`run/`，也不改变候选选择。普通 `report --output DIR` 仅读取归档。显式 `report --output DIR --compare BASELINE` 复用相同配对校验，双方归档只读。

summarize 返回 `directory`、`readme`、`summary`、`status`、`reason`、`final_complete`、`metrics`、`usage` 和 `report_error`。index 返回 `directory`、`readme`、`experiments`、`comparisons`、`unreadable` 和 `model_calls=0`；输入为单实验目录时还保留 summarize 字段。机器 JSON 保持兼容，首页和明细路径由返回结果提供。

index 中的错误实验须在导航明示，并使命令返回 1。

实验目录、首页、资源差异、CSV 及配对规则由[实验目录与阅读层设计第 2–4 节](../../designs/active/D-20261109-1053-corsi-readable-experiments/design.md#3-阅读顺序与派生内容)维护。页面从 Archive 派生，不能作为第二份运行事实或 Worker 反馈。

开发用配对核验工具及测试产物位置见[实施记录](../../features/F_20261110_1655_corsi-multi-resource-evolution.md#阅读层离线核验工具与开发产物)。这些工具不属于 `corsi` 子命令，其输出不改变公共 CLI 的返回契约。

自动对比按同批次、同benchmark分组，基线必须唯一，分别与同组各演进实验配对；复用experiment_comparison的配对输入检查，核验配置、成员、Task配置、初始资源及归档初始快照。要求正常终态、一次所选版本完整Test、可比执行模式（允许独立零演进基线对完整演进）和账本中唯一且一致的实际Task模型身份；否则只显示不可比原因，不计算差值。通过后显示主指标百分点差值，明确为单次观察，不声称稳定收益。迁移不自动算常规演进收益，保留显式source-run核验工具。批次刷新对每个实验只读取一次公开运行报告，阅读页和比较使用同一已提交前缀；不以派生JSON替代Archive，也不改变summarize/index的CLI返回字段。

### 3.12 报告发布与完成标记

报告刷新按一次已提交归档读取边界重建页面与结果，读取或发布失败时可显式重试刷新，运行记录保持只读。尾部不完整时仅展示已提交前缀；无法读取时返回 `report_error` 并标明暂无可信最终成绩。历史实验的 `reports/summary.md` 链接由刷新保留并指向当前实验首页。人工维护的 README 保留，生成内容写到受管理的 `EXPERIMENT.md`。

Experiment 的 run/evaluate 在 `RunSession` 关闭且最终派生报告发布之后，才写 `logs/last-command.json` 的 `completed`。发布抛错时该阶段标记 `failed`。阶段标记表示命令阶段结束；调用方仍核对退出码、`report_error` 和需要时的 `final_complete` 来判断是否有可用最终成绩。失败或取消后的报告刷新尽力完成，不能替代原失败。 [发布顺序回归](../../../../tests/integration/experiments/test_experiment_output.py) · [历史问题](../../bugfix/corsi/B_20261113_1101_final-report-publication.md)

## 4. 失败、中断与退出码

本节集中维护退出码；Recipe 维护配置错误，S_20 维护检查状态。下表定义配置错误优先级、doctor strict 与取消后的终止确认条件，由 CLI 统一映射。

| 结果 | 退出码 |
| --- | --- |
| 操作明确完成；doctor 无失败且无 warn，或非 strict 下只有 warn | 0 |
| 运行或环境失败、必需检查 blocked、清理失败或终止未确认；doctor strict 下存在任意 warn | 1 |
| 参数或配置错误；与环境错误并存时配置错误优先 | 2 |
| 已请求取消且确认受管执行停止，且没有应优先报告的参数、配置或清理失败 | 130 |

运行占用、身份冲突、设施失败、预算或截止时间提前耗尽属于操作未完成。失败计分使评估完整结束时返回 0 并保留提醒；报告成功读取失败运行也返回 0。退出码不替代检查细项，配置错误优先时仍须显示清理残留及 blocked 项。

取消先停止新增工作，再交给 S_10 完成终止确认。终止未确认或清理失败按失败处理，不能仅因收到 Ctrl-C 返回 130。已提交事实保留；再次调用沿用原恢复规则，不重置已有终态。

## 5. 关联规约与验证索引

配置和准备遵循 [S_11](S_11_recipe-assembly.md)，恢复遵循 [S_07](S_07_kernel-runtime.md)，评估遵循 [S_05](S_05_evaluation-engine.md)，用量遵循 [S_06](S_06_call-metering.md)，停止确认遵循 [S_10](S_10_managed-execution.md)。本规约补充命令入口、手动评估用途和只读报告约束。

验证需覆盖真实命令入口、新建与中断恢复、评估身份冲突、手动 Validation 隔离、报告零写入、尾部不完整、JSON 输出和退出码。验证入口见 [CLI 集成验收](../../../../tests/integration/cli/test_cli.py)，实际执行证据见 [CLI 实施记录](../../features/F_20261105_1744_unified-cli.md)。

验收要求：一次 `run --config` 只执行一次自检、一次组件 import；校验后环境变化由实际资源打开失败处理。仅 `model.prices` 为 warn、其余检查通过时，非 strict 返回 0，strict 返回 1。


## JiuwenSwarm 环境与执行入口

`corsi agent setup/check --backend jiuwenswarm-source` 沿用公开 Harness 环境入口；显式 setup 准备仓外源码基线与锁定环境，check 校验已准备身份，不调用模型。source-cache 可以复用已受管的固定 JiuwenSwarm 环境。源码组只提供 Target，选择 Worker 时明确拒绝。

新 Experiment 的 `agent.worker.execution` 缺省 broker，可显式选择 process 保留本地 Worker；Broker 模式必须提供 Task 镜像，控制端不需要本地 JiuwenSwarm 环境，也不自动降级。历史 Recipe 缺少内部 worker_execution 时继续使用 process。固定和源码 Target 的已提交评分与调用记录沿用受管恢复，不因当前注册表变化重派发。配置与源码范围见 [Agent 组件规约](S_15_agent-components.md#jiuwenswarm-统一-broker-worker-与源码-target)。

## 历史分支入口

`corsi checkpoint list` 读取候选与轮末目录，`preview` 返回导入计划，`create` 发布新运行目录。用户用 `corsi run --resume` 从新目录读取新运行的有效 Recipe。Lab 的历史分支请求共用选择、预览和导入逻辑。 [CLI 操作](../../../../docs/usage/cli.md#从历史候选或轮末继续) · [编排契约](S_21_orchestration.md#15-轮末状态与分支导入)

## 运行进度

`run`、`evaluate` 和恢复命令通过只读运行视图获取正式事件、观察事件和实际评测计划。终端在 stderr 显示阶段及评测进度，TTY 就地更新，管道逐行追加。一题的全部计划采样均产生有效评分后计入已评题数。有效零分属于有效评分。有效采样、失败与未处理另计，正式报告沿用同一口径。历史多采样报告缺少逐项身份时，显示可核实的有效采样及失败数。阶段与评测可附带已知轮次、版本、划分及正式提交的成绩和裁决理由。观察缺失时从连续的持久计划与明细重建进度，已提交的报告通过产物引用校验给出正式数量。只读查询不创建文件、不修复归档，也不触发任何模型调用。

RSI Lab 使用共享结构化视图，并在现有详情中呈现已评题数、重复采样数和失败数。阶段卡片保留其算子调用计数。旧运行缺少评测证据时仍可显示原有字段。公开报告保留原命令、旧 `corsi.reports` 及 `corsi.substrate.reporting` 导入。显式 `report --refresh` 和 `report --index` 继续发布派生产物。
