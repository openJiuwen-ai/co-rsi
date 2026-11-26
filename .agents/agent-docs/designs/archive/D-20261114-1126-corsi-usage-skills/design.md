---
id: D-20261114-1126-corsi-usage-skills
title: CO-RSI 使用 Skill 与最小适配模板设计方案
slug: corsi-usage-skills
type: D
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-14'
updated: '2026-11-23'
domain: tooling
modules:
- .agents/skills
- src/corsi/run
- src/corsi/adapters
tags:
- skills
- adapters
- onboarding
scope: 两类使用流程、共享最小适配模板及演练验收，不重定义运行契约
related:
- D-20261114-1123-corsi-doctor
- D-20261105-1541-recipe-assembly
- D-20261105-1721-unified-cli
- D-20261109-1053-corsi-readable-experiments
- D-20261109-0949-corsi-qa-benchmarks
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1541-recipe-assembly
---

# CO-RSI 使用 Skill 与最小适配模板设计方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 运行者与接入者操作入口。[CLI、Compose、Doctor 与使用 Skill](../../active/D-20261105-1541-recipe-assembly/design.md#clicomposedoctor-与使用-skill)

本文将实验运行与适配开发分别组织成可执行、可检查的使用流程。两个 Skill 引用 `.agents/skills/corsi-adapter/assets/templates/` 中的模板和契约资料，帮助用户从配置走到报告、从适配契约走到单题冒烟。本文是开发前方案，所列 Skill、模板和新增命令均不能据此视为已经交付。

## 1. 设计定位与阅读说明

本方案面向实验运行者和 Target/Benchmark/Worker 接入开发者。先区分任务入口，再说明共享资产、失败处理和完成标准。Recipe、Adapter、恢复及评估身份继续由原设计与 Spec 维护；Skill 负责按顺序引导使用，不成为第二套框架。

## 2. 背景、目标与范围

本设计针对的问题是：新用户需要自行拼接 README、CLI 文档和代码；接入缺少最小模板、注册步骤和验收清单，完整场景示例难以直接用作最小适配骨架。已核实源码事实（HEAD 12cdf868）：`CO-RSI/v1_mvp/src/corsi/scenarios/harness.py:52` 的准备流程同时处理后端、数据和资源；`CO-RSI/v1_mvp/src/corsi/substrate/evaluator.py:59`、`:78` 分别定义 Target 和 Benchmark 协议。这些来源支持按契约裁剪模板，不证明新模板已存在。

目标是让运行者能明确启动条件、终态、预算和失败原因，让接入者能用离线契约测试及单题冒烟证明适配成立。本次包含两个 Skill 的任务路由、`.agents/skills/corsi-adapter/assets/templates/` 中六个模板文件和引用资料；不实现新 Adapter 协议、不改恢复身份、不实现 Fork，也不以冒烟成功宣称实验有效。

## 3. 约束、假设与待决问题

本设计选择采用两个 Skill；设计约束为：契约测试不调用真实模型；doctor/校验失败即停止；正式运行前必须小样本冒烟。代码改变需要新目录，Fork 另行提供，第一批不能给出不存在的 Fork 命令。

设计假设：doctor 和统一校验入口按各自设计完成后，才能完成本文端到端验收。待确认项是 Skill 的安装/分发入口和真实单题冒烟使用的模型、费用上限；可先以替身完成契约验证，但不能替代目标后端的真实联调证据。

## 4. 总体方案与取舍

运行者 Skill 从实验输入走到可读报告，接入者 Skill 从组件契约走到可装配 Recipe。模板随适配 Skill 分发，避免 Skill 与仓库模板漂移；`corsi-experiment` 需要模板时引用 `corsi-adapter` 的 assets，不复制第二份。

| 方案 | 选择与代价 |
| --- | --- |
| 两个 Skill，共享模板与 references | 采用。触发词、上下文和完成标准不同，便于在错误阶段停止；需要维护清晰的交接链接 |
| 一个 Skill 覆盖两类任务 | 不采用为默认。任务分支更长、易混淆运行完成与接入完成；若用户坚持合并，只改变打包，不改变两套行为和验收 |
| 复制完整场景示例作为模板 | 不采用。场景数据和后端细节遮蔽最小契约，复制后难以判断哪些部分必需 |
| 每个 Skill 自带模板副本 | 不采用。模板统一随 corsi-adapter 分发，corsi-experiment 引用其 assets，避免两份模板漂移 |

## 5. 详细设计

### 5.1 `corsi-experiment`：运行者流程

触发场景包括 baseline/evolution/transfer、原运行恢复和报告解读。Skill 先辨认请求是新实验、恢复还是只读报告；只读报告沿现有 report 入口，不为读报告启动组件或准备数据。新实验采用以下流程，其中 validate 是统一校验动作；已确认由 doctor --components 配合互斥的 --recipe/--experiment 输入承载，命令尚待实现。

1. doctor 检查本机与输入，失败时输出固定检查 ID 及修复建议，停止准备。
2. validate 使用 doctor --components --recipe PATH 或 doctor --components --experiment PATH，执行最小范围自检，经 Recipe 同一核心校验组件，并按 doctor 设计 §5.1 执行非侵入式适用环境检查；仅使用默认只读环境检查项，不为这些检查启动外部命令行、拉取镜像或调用模型，不进入资源准备。未显式给出 --deep 或 --probe-model 时，对应主动探测保持 skip/warn；配置或必需环境检查失败时停止，不“修复后自动开跑”。
3. prepare 在校验通过后创建正式准备资源。随后用明确的小样本配置和独立目录冒烟，记录其规模与目的。
4. 冒烟满足预设终态和报告完整条件后，按正式配置开始运行；小样本与正式配置/目录分别标识，不能把小样本结果当成正式成绩。
5. 读取正式报告，解释终态、已用及剩余预算口径、失败原因和未完成评估。报告可读且这些状态明确才算流程完成，失败运行不得描述成实验成功。

恢复必须按既有运行目录和身份规则进行，不能通过重新 prepare 覆盖旧树。实现或配置改变导致身份冲突时停止同目录恢复，说明“需要新目录，Fork 另行提供”；不静默绕过 hash 或复制旧分数。transfer 使用当前已支持的资源迁移入口，不等同于未来 Fork/评估复用。

### 5.2 `corsi-adapter`：接入者流程

触发场景包括新增 Target/Benchmark/Worker，或改变组件权限。Skill 首先判断现有适配器能否通过配置复用，只有契约能力缺失才引导新适配。权限判断引用 Surface 和组件能力契约，不在模板中另设授权规则。

1. 阅读相应 Adapter/Worker 契约，明确输入、输出、超时、失败、资源清理及能力需求。
2. 从共享最小模板形成适配实现与配置；按既有 module/name/config 引用装配。Target/Benchmark/Worker 不凭空增加算子 `use` 注册要求；需要 Experiment 名称发现时，按对应后端/Benchmark 注册目录登记，和 Recipe 直接引用分开说明。
3. 用假 Target/Model 完成契约测试，禁止真实模型和网络调用；覆盖正常返回、非法配置、超时与清理、必需能力及权限拒绝。
4. 执行 doctor --components，使用 Recipe 组件检查；探针或组件检查失败则停止。
5. 在明确费用和环境条件下完成单题冒烟，随后交付引用该适配器的 Recipe；组件检查通过不替代单题实际执行。

完成标准为契约测试、单题冒烟和所需 doctor 检查全部满足通过条件，且 Recipe 可以装配。组件代码按可信代码执行；来源不可信时先采用容器或独立用户，不把同账户子进程当安全沙箱。

### 5.3 共享资产与资料归属

模板目标位置为 `.agents/skills/corsi-adapter/assets/templates/`，以下六个文件均为计划新增资产，本次不创建。模板随适配 Skill 分发；`corsi-experiment` 需要时引用该 assets，不复制第二份。测试应验证这些模板资产，具体定位、导入和测试调用方式由后续实现确定，本设计不预设实现机制。

| 文件 | 最小职责与可验收输出 |
| --- | --- |
| `target_min.py` | 演示规范化、运行时注入、确定性目标执行和结束责任，不含在线模型默认调用 |
| `benchmark_min.py` | 演示固定微型任务、划分、准备结果、评分和失败计分，私有判分内容不泄露给 Target |
| `worker_min.py` | 演示当前 Worker 接入和能力约束，用可替换的假 Model 验证输出，不另创 Worker 协议 |
| `recipe_min.yaml` | 明确六阶段、Target/Benchmark/Worker 引用和最小预算，能通过公共校验 |
| `components_min.yaml` | 演示当前后端需要的组件声明和权限，与 Recipe 组件引用的职责分开说明 |
| `test_adapter.py` | 使用替身验证上述模板资产的契约行为，断言真实模型调用数为零；具体引用方式后续确定 |

references 只保存入口、适用范围和定位，不复制正文：Recipe schema 指向 S_11；Adapter 接口指向 [S_15](../../../specs/corsi/S_15_agent-components.md)、[S_10](../../../specs/corsi/S_10_managed-execution.md) 和 [substrate/evaluator.py](../../../../../src/corsi/substrate/evaluation/evaluator.py) 中的 TargetAdapter/BenchmarkAdapter Protocol；S_05 只用于评估报告、指标和可比性，权限指向 S_03；失败目录指向 readable-experiments 的失败边界及现行报告文档；实验协议指向所选场景协议和 QA 基准设计。当前使用者始终能沿链接找到唯一契约来源。

### 5.4 状态、异常与交接

流程状态按准备条件推进：待检查、阻断、可准备、冒烟中、可正式运行、已结束。阻断时保留检查 ID 和修复建议，不推进；取消时按原 CLI/Runtime 等待终止确认，不由 Skill 删除未知资源。Skill 不自行写入正式账本或发明恢复点。

组件检查或冒烟失败必须区分配置、环境、适配输出和执行未确认。失败证据位置沿所属入口规定；尚未允许创建业务目录时只用脱敏 stdout/stderr，不为保存提示提前创建实验树。报告缺失或不完整时明确说明，不填零分或推定成功。

## 6. 影响面、实施顺序与文档同步

先核对当前协议及可复用适配器，形成 `.agents/skills/corsi-adapter/assets/templates/` 内的模板和契约测试，再编写两个 Skill 的路由与 references，最后在 doctor/校验入口具备后分别演练。实现顺序避免让 Skill 指向尚不存在的资产；分发验证须覆盖实际安装后解析共享路径的方式。

`.agents/skills` 承载两个 Skill，`.agents/skills/corsi-adapter/assets/templates/` 随适配 Skill 承载模板，adapters/scenarios 是契约与注册消费方。Recipe、CLI 和 readable-experiments 的规则继续有效，只补使用入口引用；本设计不要求修改评估身份或恢复 Spec。实施证据留后续 feature，不回填本文。

## 7. 验证设计与通过条件

以下均为计划，不是已执行结果。两个 Skill 各完成一遍端到端演练，并单独标明替身与真实服务的证据范围。

| ID | 场景与入口 | 通过条件 |
| --- | --- | --- |
| SK-V01 | 运行者从 baseline/evolution 配置进入完整流程 | 顺序为 doctor、validate、prepare、冒烟、正式运行、报告；报告能读出终态、预算与失败原因 |
| SK-V02 | doctor/校验失败，随后尝试恢复或更换实现 | 失败停止且无提前创建实验树；身份冲突要求新目录，无虚构 Fork 命令 |
| SK-V03 | 接入者从模板到 Recipe 单题冒烟 | 契约测试、doctor --components 和单题冒烟均达到条件，直接引用与注册步骤区分清楚 |
| SK-V04 | 在禁止外网及真实模型计数器下运行模板测试 | `.agents/skills/corsi-adapter/assets/templates/` 中模板可被测试导入/校验（引用方式由后续实现确定），YAML 可公共校验，真实模型调用为零，失败路径也不回退在线模型 |
| SK-V05 | Skill 安装后读取 references、corsi-adapter 的 assets/templates 及失败目录说明 | 适配 Skill 内模板路径可解析，corsi-experiment 引用其 assets 且无第二份副本，未复制契约正文，说明与现行入口相符 |
| SK-V06 | 只读报告、取消、已有目录、transfer | 不为报告启动准备；取消遵守结束确认；旧树不覆盖；不把迁移当跨运行分数复用 |

## 8. 风险与限制

模板可能随 Adapter 契约漂移，因此后续测试须验证随 Skill 分发的模板资产；具体引用方式留实现确定，只测另一份副本不能证明这些资产有效。真实后端单题冒烟可能产生模型费用，应明确其参数和证据范围；离线契约测试只证明契约行为。Skill 指引不能提供插件安全隔离，也不能凭步骤完成证明实验收益。

## 9. 按日期记录的评审与设计修订

2026-11-14，用户对话确认第一批文档归属；本稿的设计补充为：保留两类 Skill 及共享模板，Fork 只说明未来边界，现有运行契约不重定义。本文为 draft，不新增批准或虚构评审人；完成标准是目标验收，不是实施结果。

## 10. 参考与交接

- [D-20261114-1123-corsi-doctor](../D-20261114-1123-corsi-doctor/design.md)：检查 ID、状态、主动探测与脱敏。
- [D-20261105-1541-recipe-assembly](../../active/D-20261105-1541-recipe-assembly/design.md)：校验、组件绑定和恢复边界。
- [D-20261105-1721-unified-cli](../D-20261105-1721-unified-cli/design.md)：命令语义、取消和输出。
- [D-20261109-1053-corsi-readable-experiments](../../active/D-20261109-1053-corsi-readable-experiments/design.md)：实验树、报告和失败证据位置。
- [D-20261109-0949-corsi-qa-benchmarks](../D-20261109-0949-corsi-qa-benchmarks/design.md)：数据及实验协议边界。

交接 SK-V01–SK-V06、§3 待确认项及 `.agents/skills/corsi-adapter/assets/templates/` 下六个文件的目标定位给后续开发。关联实施归档尚无；本次只写设计，不创建 Skill 或模板代码。

### 2026-11-14 开发授权与参数确认

用户审查并完善当前 Design/Spec 后明确授权开始实现。主动范围自检和组件检查各 5 秒，独立清理期限 5 秒；容器探测 30 秒并显式指定已有本地镜像；模型探测 30 秒、最多 16 个输出 token、单次无重试，多个模型引用时显式选择。实际实施及验证另归 feature 记录。
