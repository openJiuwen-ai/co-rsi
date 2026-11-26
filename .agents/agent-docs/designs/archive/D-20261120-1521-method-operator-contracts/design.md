---
id: D-20261120-1521-method-operator-contracts
title: GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划
type: D
slug: method-operator-contracts
status: shipped
stage: archive
archived-date: '2026-11-24'
approved-date: '2026-11-20'
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-20'
updated: '2026-11-24'
domain: core
modules:
- library/orchestrators
- library/operators
- library/recipes
- src/corsi/contracts
- src/corsi/orchestration
- src/corsi/kernel
- src/corsi/run
- plugins/rsi-lab
tags: [GEPA, ACE, AHE, Filter]
scope: 方法级阶段装配、候选比较、调用产物交接、实验入口与恢复
related: [D-20261116-1028-evolution-orchestrator]
files: []
---

# GEPA、ACE 与 AHE 的算子装配、结果交接与执行计划

[编排主设计](../../active/D-20261116-1028-evolution-orchestrator/design.md#gepaace-与-ahe-的方法设计) · [Recipe 主设计](../../active/D-20261105-1541-recipe-assembly/design.md#方法阶段绑定) · [实施记录](../../../features/F_20261120_1608_method_operator_contracts.md)


Orchestrator 决定一轮演进怎样推进，Operator 执行配方中真实存在的策略，框架负责将同一候选及其证据可靠地交给下一步。本方案续接已采用的受管编排设计，调整阶段绑定、Filter 职责及跨轮数据契约。[已有编排设计](../../active/D-20261116-1028-evolution-orchestrator/design.md) · [现行编排规约](../../../specs/corsi/S_21_orchestration.md)

## 1. 三种方法装配后的流程

| 阶段 | GEPA · population | 原生 ACE | 原生 AHE |
| --- | --- | --- | --- |
| Select | 从种群选父本，后续阶段使用选中结果 | 直接登记 current | 直接登记 current |
| Rollout | 取得父本在本轮 minibatch 的报告 | 获取当前任务批次首次反馈 | 取得或复用 current 的完整 Train 报告 |
| Diagnose | 根据训练反馈诊断指令 | 生成可供重试、计数和增补的反思 | 根据当前轨迹、上轮归因及近期失败编辑诊断 |
| Optimize | 修改装配选定的指令 | 编排器依次安排 tally 和按频率执行的 curate | 编辑 Harness，同时声明预计修复与风险任务 |
| Filter | 默认组合候选去重和同批增益检查 | 检查更新结构和原生指令前缀 | 标准配方核对声明路径与实际变更；Harness 入口沿用其适用的结构检查 |
| Gate | 正式验证后决定是否准入种群 | 通过 Filter 即保留并激活 | 固定归因 Gate 核对预测，完成可比评测的有效修改成为 current |
| 交付 | 从已准入种群选最终版本 | 在线交付最后学习版本，离线选验证最佳版本 | 正常结束交付当前版本，deadline 沿用已有最佳版本收尾规则 |

## 2. 装配、父本与证据的公共契约

**装配。** Recipe 入口已有 required_operators 和 operator_kinds 钩子，但组件解析、Experiment 校验和 Kernel 初始化各自假定六个基本绑定齐全。扩展现有编排入口，使其声明用户可以绑定的阶段及方法固定的实现。归一化时解析一次，生成实际绑定与实现身份。直接 Recipe、Experiment、原生 Harness、JiuwenSwarm 和 RSI Lab 使用这份结果。默认六步流程仍要求六个绑定。新配方配置了未执行阶段或覆盖固定实现时，准备阶段指出冲突字段。AHE 的有效配置和归档都展示固定 Gate；ACE 的有效配置只展示四个真实阶段。

**父本。** 开始固定父本的尝试时，运行时持久化其父快照；有 Select 的尝试则以校验通过的选择结果登记。后续报告、失败收尾、候选树和恢复均读取同一事实。第一次 Rollout 就失败也能还原父本。历史归档仍可从原 Select 记录或 attempt 终态读取。ACE 的 reflection、tally、curate 各次尝试保留独立身份。

**交接。** Orchestrator 在受管调用输入中绑定来源调用和具名产物；绑定层从同一运行、已提交且成功的执行中解析产物，复用已有哈希核验，并按消费阶段限制可见内容。产物引用参与调用身份校验。消费者得到已核对的结构化值，归档以引用关联原始内容。框架负责来源、可见性和完整性；方法负责字段含义及必需项。区分缺失、损坏、无有效修改三种结果，前两种显式报错，第三种按方法规则结束尝试。恢复消费者时使用原调用及引用，避免重派生产步骤。

## 3. GEPA：比较范围取自装配，停止条件取自算法

**基础 Filter。** 新增 CandidateDedupFilter。装配后的可优化参数决定比较范围；Orchestrator 给出参照候选集合；Filter 检查新候选在全部参数上的最终取值是否与任一参照候选一致。以参数身份和值共同比较，多文件顺序稳定；在允许增删文件的范围内区分缺失和空文件。绑定层仅提供 Scope 可见且属于优化范围的数据。一次装配选了两个参数时，只有两个都相同才判重；范围外的差异不影响结果。GEPA 指令现有的换行规范化放在指令输入适配处，基础 Filter 可比较其他资源。已有 NoveltyAndMinibatchGuard 的同父本修改指纹检查与这项全种群终值检查分别维护。

**默认组合。** 保留 gepa_minibatch_guard 入口。先执行基础去重，命中则记录 duplicate_instruction，结束本次 Filter；通过后复用父本 minibatch 报告，仅对候选执行同批 TrainProbe。保持一个受管 Filter 调用和独立的探测记录。移除编排器中读取 Optimize 私有配置、比较文件和代写筛选决定的分支。父本批次已经满分时由 Orchestrator 提前结束该轮。

**预算。** Orchestrator 在新轮开始前读累计 Train/Val 评测次数，达到 max_metric_calls 即结束。准备阶段取消“baseline 加一整轮”的最低额度，运行阶段取消按两次 minibatch 加一次验证为新轮预留额度。Recipe 的 `orchestrator.config.max_metric_calls` 是唯一评测次数阈值。未显式配置时，沿用默认推导并归档生效值。框架累计评测次数，执行独立的 Token、费用和时间限制。举例，累计 90、阈值 100，本轮可开始；若仅花 3 次得到满分父本，下一轮仍可开始；若本轮完整运行令累计越过 100，则在下一轮开始前停止。实验另设的硬资源限制仍可在轮中中断，分别记录实际停止原因。恢复已开始的轮次优先复用已提交调用，最终独立审计保持原计量口径。[上游 GEPA 主循环](https://github.com/gepa-ai/gepa/blob/main/src/gepa/core/engine.py) · [上游停止条件](https://github.com/gepa-ai/gepa/blob/main/src/gepa/utils/stop_condition.py)

## 4. ACE：沿 current 学习，一份反思可以跨两个版本使用

移除 Select 的装配、执行和手工写入的 Selection(current)，移除未调用的 Gate 绑定。Reflector 交付带来源快照的 reflection、bullet_tags 和 evidence；诊断摘要留给读者。重试读取反思文本，tally 更新已有条目计数，curate 获取反思和证据以增补条目。调用输入指明本次操作与目标版本，静态配置继续提供频率、编辑及 playbook 预算。

例如在 V0 观察任务并完成诊断，tally 通过 Filter 后激活 V1，curate 随后使用 V0 的反思编辑 V1。运行记录同时保留诊断来源 V0 和编辑目标 V1。实现时消除改写诊断父本及解析摘要 JSON 的依赖，保留重试派生题目、评分、条目计数、ADD 约束与前缀检查。包装原生方法调用时显式转发受管输入，使 Experiment 启动与直接 Recipe 具有相同行为。

## 5. AHE：当前候选、预测和归因跨轮传递

初始 Harness 在完整 Train 上建立基线。每轮从 current 出发，Debugger 根据当前评测和上轮归因形成诊断；Optimize 编辑候选并记录预测。框架保存候选快照与实际 diff。标准 Filter 取声明路径与实际变更路径作集合比较；通过后在同一完整 Train 上评候选，并核对父子快照、任务覆盖、评测条件与完成状态。AHE 在受管输入绑定后从原清单提取声明路径，路径 Filter 只接收路径与实际 diff。固定 AHEAttributionGate 计算逐题变化及文件预测的兑现情况。编排器保留并激活有效候选，将该报告用于下一轮，避免重复评父本。[AHE 上游版本链](https://github.com/china-qijizhifeng/agentic-harness-engineering/tree/8b2a55d97590363fe50c3cc6b5e833b020a4bb4c) · [FlashRSI 的训练评测与候选保留规则](https://ruc-nlpir.github.io/FlashRSI/ahe.html)

| 数据 | 权威来源 | 下游用途 |
| --- | --- | --- |
| 候选文件、实际变更路径 | 框架快照与 diff | Filter 比较、评测与恢复 |
| 修改意图、预计修好及可能退化的题 | Optimize 已提交的 ahe-manifest | 路径声明供标准 Filter 使用，完整预测交给 Gate |
| 修改前后每题表现 | 已归档的父子 Train 报告 | Gate 核对预测 |
| 归因、近期未生效尝试、回滚材料 | Gate 归因产物、尝试记录、原父快照的有界可见内容 | 下一轮 Diagnose 与编辑决策 |

将 AHEManifestGuard 更名为 DeclaredChangePathsFilter，注册名 declared_change_paths。这个 Filter 只校验声明路径与实际路径；声明中的根因和影响预测由各自消费者解释。Agentic 与 MiniAgent 两种 Optimize 继续通过 ctx.record 交付已有 ahe-manifest。固定 Gate 通过受管结果提交归因，Decision.reason 用于人读说明。移除编排器把清单塞进 ctx.config、从 reason 还原归因的步骤。

例如第 7 题修复、第 9 题发生预期退化，Gate 交付 MIXED；H1 成为新 current。下一轮用 H1 的评测、原预测和 MIXED 结论决定保留、修正或撤销哪些编辑。无有效编辑或 Filter 拒绝时沿用原 current，跳过候选评测。

## 6. 配方、实现文件与迁移范围

每种方法在 library/recipes/ 提供一份常用方法配置，以方法名命名。将 gepa_search、ace_search、ahe_search 的流程分别收敛至 gepa.yaml、ace.yaml、ahe.yaml；OPRO 同步将 opro_search 流程收敛至 opro.yaml。原短文件提供的算子继续可单独绑定。说明仅用一个合并示例展示如何自定义 Diagnose/Optimize。尤其要标明旧 ace.yaml 的 JSON playbook 片段和新 ace.yaml 的原生 ACE 流程所需的 YAML 层级及优化对象不同。

| 修改面 | 主要文件（相对仓库根） | 整改动作 |
| --- | --- | --- |
| 方法装配 | library/orchestrators/recipe.py，src/corsi/kernel/{recipe,runtime}.py，src/corsi/run/experiment.py | 一个阶段声明供解析、校验、固定绑定和身份冻结共同使用 |
| 受管输入与结果 | src/corsi/contracts/{interfaces,models,validation}.py，src/corsi/orchestration/{operators,runtime}.py，library/operators/_method_context.py | 传递产物及显式步骤输入，复用既有提交和哈希验证；Gate 可交付结构化归因 |
| 父本与失败恢复 | src/corsi/orchestration/runtime.py，src/corsi/kernel/state/candidates.py | 直接登记固定父本，兼容历史 Select 事实 |
| GEPA | library/orchestrators/gepa/{config,orchestrator}.py，library/operators/filter/{candidate_dedup,gepa_minibatch_guard}.py，src/corsi/kernel/registry.py | 新增 candidate_dedup，迁出编排器去重，将评测次数阈值统一在 Recipe |
| ACE | library/orchestrators/ace/orchestrator.py，library/operators/diagnose/ace_playbook_reflector.py，library/operators/optimize/ace_playbook_updater.py | 消除占位阶段，结构化反思交接，保持原证据来源 |
| AHE | library/orchestrators/ahe/orchestrator.py，library/operators/filter/ahe_manifest_guard.py → declared_change_paths.py，library/operators/gate/ahe_attribution_gate.py，library/operators/diagnose/ahe_debugger.py | 固定 Gate、迁移路径校验、交接归因；覆盖 ahe_agentic_mutator.py 与 optimize/native_methods.py 两个预测生产入口 |
| 用户入口 | library/recipes/，src/corsi/run/{native_methods,jiuwenswarm_methods}.py，plugins/rsi-lab/tools/rsi_lab_core.py，plugins/rsi-lab/frontend/dist/app.js | 生成实际绑定，界面展示固定 Gate，移除占位项；更新打包资源和配方引用 |
| 契约与兼容 | src/corsi/migration/，.agents/agent-docs/specs/corsi/ 下的 S_01、S_07、S_08、S_10、S_11、S_21、S_22 | 各自维护算子接口、计量与执行、装配、恢复及迁移的对应条款 |

新运行冻结有效阶段与产物输入协议。旧配方中的已知内置占位绑定、旧路径与旧短名通过显式迁移入口解释；对自定义绑定指出冲突的字段和用户需要保留的配置。保留历史 Select 类与旧注册身份的读取能力。迁移已有运行时以冻结实现、调用 key、源版本与已提交证据匹配，复用原执行或执行经验证的迁移；历史去重和 Gate 记录按原语义展示。实施顺序上，先交付兼容读取，再切换新配方写入。

## 7. 执行计划与验收

每阶段交付实现、直接消费者、对应 Spec 和行为测试。验收以正常入口产生的实际阶段记录、快照关系、评测次数和恢复前后的调用身份为准。

| 步骤 | 依赖与工作 | 完成条件 |
| --- | --- | --- |
| 1. 贯通装配与父本登记 | 扩展阶段声明；接通 Recipe、Experiment、Kernel、两个 Harness 生成器及 Lab。ACE/AHE 移除 Select，ACE 移除 Gate，AHE 固定现有归因 Gate | 三个用户入口解析出同一有效流程；默认编排走六步；固定 Gate 的冲突配置在准备阶段定位；首个 Rollout 失败仍能还原父本 |
| 2. 交付受管产物输入 | 在既有调用与归档上实现引用解析和阶段可见输入，补齐原生方法上下文转发 | 同一产物可被两个消费者复用；缺失、哈希变化、错误调用身份能定位；在生产已提交、消费未开始时恢复，生产调用计数保持一次 |
| 3. 迁移 ACE 和 AHE | 依赖步骤 1、2。先实现 ACE 跨版本反思，再迁移 AHE 路径 Filter、固定 Gate 和下一轮 Debugger | ACE 在 tally 激活后恢复，curate 正确使用 V0 证据编辑 V1，条目计数不重复。AHE 两种编辑器均交付预测；路径不符时标准 Filter 拒绝；MIXED 进入下一轮，激活后恢复复用候选评测 |
| 4. GEPA 基础去重 | 使用步骤 2 的输入绑定；先覆盖单独注册的基础 Filter，再接入 GEPA 默认组合 | 单参数、多参数、跨父本、缺失与空值、范围外差异得到预期结果。重复时 Probe 次数为零；非重复候选仅额外评一次同批候选 |
| 5. GEPA 停止条件 | 单独调整编排和限额绑定，用既有计量运行同一组确定性输入 | 剩余额度不足完整轮仍可开轮；满分提前结束；超算法阈值后下轮停止；Token、费用和时间中断各有正式原因；最后审计与恢复的计量可核对 |
| 6. 合并配方及交付 | 前五步通过后切换四种方法配置、测试引用、用户指南和迁移入口，核对 wheel、报告与 Lab | 仓外加载四份标准配置；旧片段有迁移示例；冻结旧运行可读取，支持的中断点不重放；前后端显示实际执行阶段 |

开发验收主要入口如下。按改动阶段执行对应集合，保留归档作为恢复和预算断言依据。

- 装配与产品入口：tests/run/test_native_methods.py、tests/integration/experiments/test_native_methods.py、tests/plugins/rsi_lab/test_rsi_lab.py，以及 node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs。
- GEPA：tests/library/operators/filter/test_gepa_minibatch_guard.py、tests/integration/pipelines/test_gepa_search.py、tests/integration/recovery/test_nested_probe.py、tests/kernel/test_gepa_audit_budget.py。为基础 Filter 增加现有测试未覆盖的跨父本、多参数比较用例。
- ACE 与 AHE：tests/integration/pipelines/test_ace_search.py、tests/integration/pipelines/test_ahe_search.py、tests/library/operators/optimize/test_ahe_miniagent.py、tests/library/orchestrators/test_ahe_deadlines.py。分别注入诊断提交后、激活后中断，核对版本及调用数量。
- 配方合并：执行 OPRO 和 batch 的既有配方消费用例；按仓库约定 uv build，仓外安装并设置 CORSI_INSTALLED_PYTHON 后执行 tests/integration/packaging/test_agent_package.py。

首轮范围覆盖上述方法、公共能力和直接消费者，OPRO 在首轮统一配方组织。后续直接绑定的范围见评审记录。

## 评审记录

- 2026-11-20，用户提供本次设计与六步执行计划，并要求创建独立 worktree 执行。采用该计划的阶段、范围与验收条件。


- 2026-11-20，用户确认按检视意见修订。Experiment 选用方法 Recipe，按其阶段声明处理显式覆盖。继承模板中的通用阶段随方法选择替换，允许的显式算子进入冻结配置。GEPA 只在 Recipe 声明评测次数阈值，保留轮首判断与原有资源限制。
- 复现与验收分别检查 AHE 显式 Gate 提交时指出 `orchestrator.operators.gate`，GEPA 历史与现行阈值冲突时指出两个来源，ACE 旧占位 Select 和其超时一起转换后可正式加载。AHE 固定 Gate 仍执行并保留原超时。
- 组合筛选实现声明直接参与决策的源码依赖。准备和恢复用同一摘要计算；改动 GEPA 去重实现须在调度前报冲突，改动无关算子须允许恢复。

### 装配与库边界收尾

- 正式 Experiment 先完成方法 Recipe 的策略合并和 Harness 资源绑定，再补齐缺省时限。阶段参数分为 Recipe 策略、Harness 路径等资源事实和用户显式覆盖。同一实现上的参数修改继续使用其 Harness 适配，整段替换使用用户选择的实现。
- 零轮独立评测保留来源方法信息，只准备评测所需的 Target 和 Benchmark。验收覆盖 V1、V2 的评测终态、实际 split、零尝试和零演进 Worker。
- Worker 适配器检查原生顶层状态、子记录、用量与文本。受管调用层保存回执和错误，算子负责提示词和业务解析。Harness 注册提供资源校验引用，组合 Guard 摘要覆盖实际校验实现。
- 跨阶段的算法语义收进 `library/operators/_shared/`，单阶段规则随阶段维护，领域目录清单由 `library/catalogs.py` 发布。两个历史 ACE 格式模块名通过兼容映射直达最终路径。历史报告读取与冻结运行的摘要校验继续分开验证。

上述收尾范围和验收场景来自用户本轮明确给出的执行计划，GEPA、ACE、AHE 的编排流程与停止规则沿用本设计。

### 具体算子作为唯一运行绑定

按用户本轮确认的方案，方法 Recipe 与 Experiment 完成选择后，Harness 只绑定资源路径、Worker、资源校验器与编辑约束。受管阶段直接执行具体类，预览、冻结记录和恢复使用同一身份。GEPA、ACE 和 OPRO 的指令策略保留 Train 可见性，OPRO 历史只查询声明路径上的可比提案。AHE 在装配期确定外部 Agent 或 MiniAgent 的具体编辑器。

Optimize 绑定可带工作区写入/删除次数上限。底座在独立候选目录内计数并验证资源，阶段成功才保存快照和真实 diff。ACE 的 ADD 条目上限继续由策略控制。旧可编辑包装绑定通过显式迁移转成具体算子，冻结运行仍按其归档身份读取并用原版本继续。验收覆盖实际调用、恢复冲突与无关实现变化两个方向、失败写入和仓外配方加载。


### 单文件 Experiment 与 AHE 达标方向

用户确认将正式 Experiment 切换为 `schema_version: 3` 的单份 YAML。作者在该文档声明编排、可配置算子、Harness 和 Benchmark 选择、运行条件及预算。注册组件继续提供公开默认值和固定阶段。方法模板在创建或迁移时展开，已保存文件独立执行。归档分别记录作者配置来源、生效配置和正式 Recipe。

本地 YAML 锚点、别名和 `<<` 映射合并由 Experiment、直接 Recipe 和 Lab 共用的严格解析规则解释。本层显式值覆盖继承键，同一映射重复显式键报错。数据、源归档、Harness 环境和价格表等资源路径继续以声明文件为基准。V1 继承、V2 片段、外部组件声明和方法 Recipe 只在显式迁移中展开。迁移用旧逻辑取得生效配置，将其写成完整文档，并保留冻结运行的历史读取路径。

AHE 使用完整 Train 报告的主指标方向和原单位解释 `target_score`。基线或已提交的有效候选达标时结束，包含末轮候选达到阈值的情况。逐题归因独立沿用已有成功标签语义。验收以零轮基线、末轮候选、评测计数及归档终态为准。
