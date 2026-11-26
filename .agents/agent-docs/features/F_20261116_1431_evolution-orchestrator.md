---
id: F_20261116_1431_evolution-orchestrator
title: 演进编排层实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/migration
- src/corsi/run
- src/corsi/contracts
- library
files:
- src/corsi/kernel/registry.py
- tests/kernel/test_registry.py
- tests/kernel/test_probe.py
- tests/integration/pipelines/test_advanced_operators.py
- tests/orchestration/test_call_contracts.py
- tests/support/filter_probe.py
- src/corsi/kernel/recipe.py
- library/recipes/gepa.yaml
- tests/kernel/test_recipe.py
- tests/library/operators/filter/test_gepa_minibatch_guard.py
- tests/library/orchestrators/test_orchestrator_policy.py
- tests/integration/pipelines/test_gepa_search.py
- tests/integration/experiments/test_native_methods.py
- tests/migration/legacy_builder.py
- tests/migration/conftest.py
- tests/migration/test_legacy_run.py
- src/corsi/kernel/runtime.py
- library/orchestrators/default.py
- src/corsi/orchestration/runtime.py
- src/corsi/orchestration/operators.py
- library/orchestrators/gepa/orchestrator.py
- library/orchestrators/batch.py
- library/orchestrators/ace/orchestrator.py
- library/orchestrators/ahe/orchestrator.py
designs:
- D-20261116-1950-run-record-migration
- D-20261116-1028-evolution-orchestrator
---

# 演进编排层实施记录

本记录维护演进编排层重构的实际进展和验证证据。默认、批量、种群、ACE 和 AHE 已接入编排层，新配置、独立记录迁移及相关契约已完成开发与行为验证。各增量章节保留当时的验证范围，最终交付结果见文末。

## 依据与开发范围

依据为[已确认设计](../designs/active/D-20261116-1028-evolution-orchestrator/design.md)。工作分支为 `feat/evolution-orchestrator`，起点为 `993c8f61`，工作区为项目根目录下 `.worktrees/evolution-orchestrator`。原工作区的无关修改未带入。

本次包括默认六步及全部内置算法迁移、`runtime.call/map`、直接返回数据的 Rollout、新 Recipe 层级和独立记录迁移模块。单次 Mutate 至多生成一个候选，多候选通过多次调用实现。实现和验收顺序沿用设计 I-01 至 I-06，默认流程通过后继续全部迁移，不在阶段检查点缩小范围。

## 已执行与验证

已将本任务未提交设计带入工作区，按开发阶段置于 active，并补入用户最后确认的 `orchestrator.operators` 和 Rollout 返回数据要求。已同步本工作区文档索引；尚未提交或推送。

环境复用主检出的 `CO-RSI/v1_mvp/.venv`，通过 `PYTHONPATH=$PWD/src:$PWD` 显式选择开发 worktree 源码。基线命令从开发 worktree 的 `CO-RSI/v1_mvp` 执行：

```bash
source /Users/z2tng/dev/co-rsi/CO-RSI/v1_mvp/.venv/bin/activate
export PYTHONPATH="$PWD/src:$PWD"
python -m pytest tests/integration/test_kernel_runtime.py -q -o addopts=
```

该基线检查默认六步、真实子进程中断、恢复、预算和结果提交行为，不代表新架构已实现。实际结果：25 passed in 76.83s，退出码 0。验证使用原有代码及测试，未调用真实模型。

## 首次增量的实施安排

首先核对现有 `_stage` 与 `_evaluate` 的恢复契约，建立 runtime 的受管调用入口并打通默认六步。随后迁移各算法，完成新配置与旧记录转换，逐阶段运行相关行为测试。Spec 随实际实现更新，不提前改写现行契约。

首次增量仅包含默认尝试循环、call 接口和返回报告的 Rollout。其余范围由下列后续增量完成。

## 默认循环首次抽取

新增 orchestration/default.py 和 runtime.py，将默认尝试循环、历史恢复和版本列表推进移出 Kernel。runtime 负责访问持久化事实及执行底座，默认编排不直接读写 Archive/Journal。S_21 新增当前接口与过渡边界，S_07 同步实际调度归属。

重构后使用上述同一命令，结果为 25 passed in 90.81s，退出码 0。测试包含实际子进程崩溃及恢复；未调用真实模型。此次证据仅支持默认循环抽取保持已有测试行为，不证明完整三层解耦或其他算法迁移完成。清理了循环移出后不再使用的导入，未运行格式化或静态检查。

## 受管调用接口增量

实现 call/map 和状态读取保存，Kernel 阶段执行支持独立 call_key。调用身份冲突在复用结果前检查，尝试开始前拒绝启动算子。新增实际子进程调用测试验证结果复用、变更输入拒绝、批量参数校验、部分失败和状态不可变。

命令：`python -m pytest tests/integration/test_orchestration_runtime.py -q -o addopts=`，沿用上述环境。首次结果 2 failed、2 passed，原因是测试没有登记尝试开始，算子执行后提交阶段事实才被拒绝。补齐调用入口的前置检查及测试前置后，4 passed in 1.27s，退出码 0。默认六步尚未使用该新接口，后续继续接线；本增量未重新运行完整恢复回归。


## 默认六步接入受管调用

默认编排显式调用六个算子，移除 runtime.attempt 临时委托。新增 OperatorBindings 承担输入适配和结果校验，Rollout 绑定将计划和执行封装为一次业务调用，直接返回报告。Gate 判定与结束尝试分别执行，结束前核对已保存判定与版本身份，拒绝同样保留评估引用。

首次完整回归为 13 failed、27 passed，失败集中在恢复时的 Diagnose 调用身份比较。根因是 encode 将字典编码为有序键值列表，而报告从磁盘恢复后键顺序变化。调用身份现在对字典键排序，不放松列表顺序或类型检查。定点 diagnose:started 恢复用例通过（1 passed in 3.36s）。

新增独立 Mutate 工作区与批量复用测试；相同输入产生相同内容身份，但两次调用使用不同工作区，恢复不重执行。接口测试命令 `python -m pytest tests/integration/test_orchestration_runtime.py -q -o addopts=` 结果为 6 passed in 1.76s，退出码 0。完整默认流程回归命令 `python -m pytest tests/integration/test_kernel_runtime.py tests/integration/test_orchestration_runtime.py tests/integration/test_basic_operator_pipeline.py -q -o addopts=` 结果为 41 passed in 144.88s，退出码 0。随后新增的 Mutate 工作区用例与批量保留标识前置校验由上述 6 项接口测试覆盖。以上验证使用真实子进程和测试算子，未调用真实模型。


## Population 主流程迁移

新增 PopulationOrchestrator，显式管理预算、完美批次跳过、重复指令拒绝、准入和最终晋升，六个阶段改用 runtime.call。删除 Kernel 中无调用者的 _attempt、旧 population 循环及重复的 population 分支。runtime 增加读取版本评估、快照、任务及记录最终选择的能力；这些适配仍需在后续统一装配阶段整理。

现有集成场景首次接入通过（1 passed in 28.92s）。进一步将中断点扩展到 diagnose:committed、mutate:saved、gate:committed、promotion:committed，保持模型调用数、评估调用数、候选状态和最终版本的独立断言。命令 `python -m pytest tests/integration/test_gepa_search.py tests/library/test_gepa_search.py -q -o addopts=` 结果 6 passed in 103.62s，退出码 0。未调用真实模型。

此增量没有完成 GEPA probe 拆分：原 Guardrail 内的训练 probe 仍需迁出并通过可选 probe_gate 判定。batch、ACE、AHE 及 Recipe、记录迁移仍未完成。删除旧 Kernel 分支后执行 `python -m pytest tests/integration/test_batch_operators.py tests/integration/test_ace_search.py tests/integration/test_ahe_search.py -q -o addopts=`，结果 4 passed in 99.27s，退出码 0；覆盖 batch 及 ACE 在线/离线、AHE 的现有恢复场景。该证据仅证明共享路径回归通过，不代表这些算法已经迁移。


## Batch 主流程迁移

新增 BatchOrchestrator，将共享父本和诊断、全部候选生成、候选检查、共享任务评分、逐个 Gate 的顺序迁入编排层。六步调用使用 runtime.call；单个失败独立记录。删除 kernel.batching 的主循环和 Kernel 中无调用者的 _prepare_attempt、_gate_candidate。受管策略执行暂留在底座，原数量计划和评分任务选择引用尚待新 Recipe 切换时收敛。

现有集成场景首次接入结果 1 passed in 22.52s，退出码 0；真实装配、独立工作区、生成前不评分、部分失败和恢复不重复模型调用的断言全部保留。新增 batch:scored 和 promotion:committed 中断点，与原 batch:generated 一并回归，执行 `python -m pytest tests/integration/test_batch_operators.py -q -o addopts=`，结果为 3 passed in 67.20s，退出码 0。验证使用测试模型与真实子进程，未调用真实模型。


## AHE 与 ACE 主流程迁移

AHE 和 ACE 的算法主流程迁入 orchestration，通过 runtime.call 调用算子，通过显式能力读取评估与算子产物、激活和晋升版本。Kernel 中最后两个单候选流程 _mutate_attempt、_check_candidate 已删除。原 kernel.ace/ahe 仅保留配置校验，配置统一装配仍待后续 Recipe 切换。

AHE 保留完整训练报告复用、拒绝状态、manifest 与归因上下文、保留有害编辑和交付最后版本的行为。首次恢复失败来自状态字典转 JSON 字符串时未固定键顺序，恢复后的字符串与首次调用身份不同；改为稳定序列化后，原集成和算子测试 3 passed in 27.55s。新增 mutate:saved、gate:committed、ahe:activated 三个中断边界，命令 `python -m pytest tests/integration/test_ahe_search.py -q -o addopts=` 结果 3 passed in 81.05s，退出码 0，保留编辑、评估与模型调用数的独立断言。

ACE 的首次 Rollout 调用封装首次训练执行并返回报告，反思与学习更新由编排决定，在线和离线交付规则保持原行为。原激活后恢复场景的在线/离线测试结果为 2 passed in 50.51s，退出码 0。新增编辑结果保存后恢复场景，命令 `python -m pytest tests/integration/test_ace_search.py -k mutate -q -o addopts=` 结果 2 passed、2 deselected in 49.87s，退出码 0。ACE 算子及受管调用接口回归 `python -m pytest tests/library/test_ace_search.py tests/integration/test_orchestration_runtime.py -q -o addopts=` 结果 8 passed in 1.77s，退出码 0。以上验证使用可控测试后端与真实子进程，不涉及真实模型调用。


## 可选 Probe Gate 与 GEPA 探测拆分

Kernel/受管调用区分算子角色与阶段，允许可选 probe_gate，角色参与调用身份。Recipe 按 Gate 类型解析该角色。新增 TrainGainGate，并将 GEPA 内置 Recipe 的 Guardrail 改为局部语法检查，训练探测及筛选由 PopulationOrchestrator 显式安排。默认六步不插入 probe。其余旧探测配置与新 Recipe 层级尚待迁移。

正式采用增加资格核对：只能使用 role=gate 的已保存判定，报告必须与调用输入一致且属于正式 Gate。新增反例测试确保 probe 判定即使占用正式调用键也不能晋升。

GEPA 单个原集成场景先通过（1 passed、3 deselected in 27.85s）。Recipe、注册表及接口首次回归 2 failed、55 passed，失败来自新增内置算子后注册表精确清单和数量断言未更新，已同步。边界测试命令 `python -m pytest tests/integration/test_orchestration_runtime.py tests/library/test_train_gain_gate.py tests/kernel/test_registry.py -q -o addopts=` 结果 41 passed in 1.69s，退出码 0；默认完整运行定点测试 1 passed in 3.67s，退出码 0。GEPA 全中断边界与注册表、判定测试命令 `python -m pytest tests/integration/test_gepa_search.py tests/kernel/test_registry.py tests/library/test_train_gain_gate.py -q -o addopts=` 结果 38 passed in 110.27s，退出码 0；其中 gate:committed 中断断言 probe 记录存在、正式 Gate 记录不存在且无晋升。所有测试未调用真实模型。


## Recipe 结构切换

正常 Recipe 入口改为 orchestrator.use/config/operators，拒绝旧顶层算法字段。内部复用现有组件校验，输出配置、实现身份和输入资源路径均按新层级保存。batch 的 candidate_count 由编排配置决定，删除数量计划算子调用；评分任务选择仍由 score 操作提供。转换了库内完整 Recipe、场景配置与相关测试，并更新实验配置继承和场景生成入口。

首轮 `python -m pytest tests/kernel/test_recipe.py tests/kernel/test_recipe_registry.py tests/integration/test_batch_operators.py -q -o addopts=` 结果 42 passed in 96.31s，退出码 0。实验配置、benchmark 配对、组件演进和 YAML 资源测试 63 passed in 0.38s，退出码 0。

更大范围 `tests/kernel tests/integration` 回归正在执行，日志暂存 /tmp/corsi-nested-full-tests.log。初期进程清理测试因沙箱禁止执行 ps 而失败，定点重验确认 PermissionError；待套件结束后区分真实回归与环境限制，并用所需权限重验受限用例。当前尚未完成全仓入口与文档的最终盘点，也未实现旧记录转换，不将上述局部通过视为完整设计验收。


## 旧记录转换的首批实现

新增独立 corsi.migration 模块，分别提供旧 Recipe 转换、隔离目录转换事务和六阶段运行格式适配。源目录只读；目标发布状态在校验完成后才切为 complete。恢复入口检查迁移状态，持有源运行锁并比对源指纹，防止源/目标并行推进或源变化后继续旧副本。适配器拒绝未知实现变化、未知批量数量策略及无完整终止证据的执行。

从未修改的基线提交 993c8f61a0f63938302eddce5345dcaebe6f3bfa 实际运行测试组件，在 mutate:saved 中断，生成旧格式记录；没有将新格式记录改名冒充旧格式。源样本固定为 tests/fixtures/migration/legacy-six-stage.tar.gz，生成依据保存在同目录 provenance.json。样本为受控测试数据，敏感字面字段扫描未发现凭据。

该旧记录转入新目录后通过正常 resume_run 继续两个尝试并结束。独立回归核对源指纹不变、逻辑身份/截止时间/历史用量保留、已保存 Mutate 结果与 finished.json 不变，以及终态重复恢复不再执行。单场景结果 1 passed in 13.65s，退出码 0；迁移配置和事务基础测试此前为 9 passed in 0.06s。补充未知执行终止状态拒绝后，`python -m pytest tests/migration -q -o addopts=` 结果 11 passed in 13.82s，退出码 0。

较大 Kernel/集成套件仍在运行。进程清理的独立提权复验为 7 passed in 1.76s，退出码 0，确认沙箱 ps 限制与代码失败需要区分。尚需完成全套失败盘点、更多旧算法记录覆盖和最终接口收敛，当前不宣称整个设计已完成。


扩大回归期间另发现本地 HTTP 用例继承了 SOCKS 代理环境，但当前环境缺少 socksio，导致请求未发出即失败。通过失败执行的持久化 reason 定位，不将其归为算法回归；复验命令仅对子进程移除 ALL_PROXY/HTTP_PROXY/HTTPS_PROXY 及对应小写变量，不改变全局环境。另修正旧阶段测试桩未接收 call_key 关键字、两个 doctor 测试仍访问顶层 operators 的遗漏，定点复验结果 4 passed in 6.25s，退出码 0，覆盖认证失败分类、旧阶段已完成结果提交及两个 doctor 数据错误场景。


## 编排入口与旧数量接口收敛

新增 OrchestrationContext 与编排装配，将 Kernel 运行入口中的算法分支和基线评估迁到编排入口；Kernel 只启动已装配绑定。入口使用 run(ctx)，算法从 ctx.config 取得配置，通过 ctx.runtime 调用能力，ctx.operators 提供独立算子集合。删除已无调用者的 BatchMutateOperator、独立数量算子及注册项，旧名称仅由迁移模块识别。

启动路径及旧记录恢复定点回归 3 passed in 17.72s；上下文接入后的默认运行和 ACE 在线恢复 2 passed、3 deselected in 32.37s；batch 和 population 的晋升后恢复 2 passed、5 deselected in 52.33s，退出码均为 0。删除旧数量接口后注册表、共享任务选择及 Recipe 迁移测试 38 passed in 0.09s。随后加入版本保留资格前置检查，接口测试正在收尾。完整 Kernel/集成套件仍在运行，结果尚未用作当前候选整体通过的证据。


## 算法装配与多结果契约收尾

算法配置校验已集中到 orchestration/configuration.py 及各算法配置模块。Kernel 保存其返回的运行身份、通用评估额度和版本摘要需求；运行路径不再按算法名称分支。种群最终结果由编排明确传给 finish_selected，默认结果排序移出 Kernel。旧 kernel/ace.py、ahe.py、population.py 已删除，通用评估事实读取集中到 kernel/evaluation_facts.py。

新增真实子进程用例验证三次 Diagnose 各包含三个诊断角度，以及三次 Mutate 中间一次失败时保留两份成功候选、使用三个独立工作区。接口测试 10 passed in 3.87s，退出码 0；使用可控算子，未调用外部模型。

广泛回归首次结果为 291 passed、34 failed、34 skipped。去掉测试进程继承的 HTTP/SOCKS 代理，并允许执行进程终止验证所需的 ps 后，原 34 项失败复测为 23 passed、11 failed（229.96s，退出码 1）。剩余失败涉及未计量 Target 的旧计量断言、模型凭据缺失、缺少 qa 打包资源及资源预检；各类已在未修改的 993c8f61 基线复现。该次广泛回归早于最新装配抽取，不能替代最终候选验证。实际修复包括恢复 input_resources=None 的未检查语义、更新嵌套配置访问和匹配 call_key 的测试钩子。


## 记录迁移与提交入口复查

使用基线 993c8f61 的真实旧运行补齐 batch、population、ACE online/offline、AHE 样本，转换后保留旧执行结果并继续完成原算法。正常续跑样本在创建时关闭运行总时限；另保留已过期样本验证原截止时间不刷新。7 项默认与其他模式迁移测试通过（83.59s），AHE 单独通过（16.32s）。随后隔离原生成目录，发现 AHE 命令参数中的 /tmp 别名没有被 /private/tmp 字符串匹配重定位。改为路径解析后匹配，隔离条件下 AHE 重验通过（15.94s）。全部迁移最终回归仍以文末新增结果为准。

按 jw-review 对提交入口做定点检视，发现 finish_attempt 能直接写入采用状态。返回 jw-dev 后限制其为无修改、拒绝和失败；新增 retain_update 核对修改及 Guardrail，AHE 同时核对训练判定。finish_selected 也核对保留资格。接口、ACE 与 AHE 恢复测试 19 passed in 201.95s，退出码 0。

同一 attempt 多次 Rollout 原先会共用默认评估 ID。改为按调用 key 分配评估身份，原六步键保留历史评估名；独立调用与重复复用测试通过，接口合计 11 passed in 5.54s。删除项与 Recipe 盘点另发现 agentic.yaml、batch.yaml 片段仍使用旧层级，已转换为 orchestrator.operators；三个直接包含 diagnose/mutate 的方法片段仍是算子字典，按其原用途合并到 operators 内。

接口、算子库、Recipe 注册与已完成旧运行验证合计 196 passed in 19.56s，退出码 0。验证使用可控模型和本地子进程；未调用真实外部模型。原基线失败保持独立记录，不作为本次功能通过的证据。


## 设计范围与验收对应

本次保留各算法现有执行方式。独立 map 当前顺序调用；批量生成仍先生成后评分，底层受管执行、评估重试与终止检查沿用原机制。后续并发调度优化不属于本次改造。

| 设计范围 | 实现与对应验证 |
| --- | --- |
| I-01 默认编排与运行接口 | DefaultOrchestrator、BoundOperator、call/map；kernel_runtime 与 orchestration_runtime 集成测试 |
| I-02 装配与历史兼容 | orchestrator.operators、正常入口拒绝旧结构；migration 的真实旧记录样本与目录所有权测试 |
| I-03 批量候选 | candidate_count 由编排保存，删除 BatchMutateOperator；batch_operators 验证生成、评分与晋升中断恢复 |
| I-04 种群搜索 | 准入、预算、最终选择与可选 probe_gate；gepa_search 检查中断、同分选择及评估次数 |
| I-05 ACE/AHE | 学习更新与交付分开，保留在线/离线、反思和拒绝规则；ace_search、ahe_search 及旧记录续跑 |
| I-06 配置和消费者 | Recipe、实验继承、场景工厂、片段、registry 以及当前文档；kernel/integration 与配置测试 |

验收按行为对应到测试，而非仅按文件存在判定。V-01/V-02 由默认流程、基础/方法/高级算子组合和旧记录继续运行验证；V-03/V-04/V-12/V-13/V-16 由受管调用测试验证结果集合、独立工作区、部分失败与身份冲突；V-05/V-06 由默认无 probe、GEPA 双角色、准入后最终选择和资格拒绝测试验证；V-07/V-08/V-11 由各算法边界恢复及受管进程、预算、超时用例验证；V-09/V-14/V-15 由显式迁移与源/目标所有权用例验证。V-10 的消费者回归包含经验记录、历史、导出、manual evaluation 与 audit；其中已在基线存在的失败单独列出，不以本次通过用例替代。

最终提交入口另核对实际评估记录：输入报告的指标被改写后不得作为采用证据，manual evaluation 不得成为演进资格。相关接口测试 14 passed in 6.21s。与种群及 ACE/AHE 采用恢复合并验证为 16 passed in 86.05s；后者早于新增 manual 排除断言，其新增路径由 14 项接口测试覆盖。

迁移模块最新全量结果为 19 passed in 100.25s，覆盖已结束与已过期旧运行、五类内置流程、错误格式、失败/中断目标、源目录锁与引用保持。完成标记复用 durable_publish，并在发布前同步文件和目录；旧源始终保留。


## 多次调用的历史投影

消费者复查发现 CandidateTree 的 stages 字典会覆盖同类调用，也会把 probe_gate 归到 gate。新增带 call_schema_version=1 的 calls 列表保存逐次调用及候选引用，stages 按角色保留旧摘要用途。自定义调用阶段事实记录 step_id 与 role；标准旧六步记录继续保持原格式。map 的普通失败另外保存执行证据，列表恢复后仍能定位失败槽位，不能只在内存 CallResult 中保留错误。

候选树、历史查询、Probe 角色和受管调用验证为 28 passed in 35.73s；补入失败事实后的默认流程与历史回归为 52 passed in 85.00s。最后移除失败处理中的第二次输入适配，改从已保存调用关联取得 attempt，接口重验为 14 passed in 5.79s。以上退出码均为 0。S_04 与 S_21 已同步新增字段及格式版本。


## 最终开发交付

D-20261116-1028-evolution-orchestrator 的 I-01 至 I-06 开发范围已完成，代码位于 feat/evolution-orchestrator 工作区，未提交或推送。设计继续保持 active/in-development，等待正常交付确认后再按生命周期归档。本次完成了源码、注册项、Recipe/片段、历史消费者与受影响文档的自检；涉及公开接口及迁移的人工代码审查仍应在提交合并流程中保留。

广泛回归从 worktree 的 CO-RSI/v1_mvp 执行，使用主检出的现有 Python 环境及本 worktree 的 PYTHONPATH。测试进程清除继承的 HTTP/SOCKS 代理；受管进程终止检查在可读取 ps 的执行环境运行。范围为 tests/kernel、tests/integration、test_benchmark_pairs.py、test_component_evolution.py、test_experiment_config.py、test_yaml_resources.py。结果为 **382 passed、34 skipped、11 deselected，1296.23s，退出码 0**。该轮启动后的报告来源和调用历史改动由前述 16/14/28/52/14 项定点回归补验，不将长命令启动前的结果当作后续修改的唯一证据。

11 项排除项来自首次全量失败清单，并已按类别在当时未修改的基线检出复现：manual evaluation 计量断言 1 项、harness audit 模型凭据 2 项、qa 打包资源 1 项、resource evolution 输入预检 7 项。它们没有被改成通过或隐式跳过，完整节点名保存在 /tmp/corsi-failed-recheck-tests.log，最终回归命令输出保存在 /tmp/corsi-final-regression-tests.log。34 项跳过由原测试条件控制，本次不据这些用例宣称相应外部环境可用。未执行真实外部模型验证，也未执行格式化或静态检查。

交付时核对发现主检出已从开发基线 993c8f61 前进到 65faa3d6，包含并行的计量/恢复修复及文档提交。本工作区没有覆盖或吸收这些并行提交，当前结果限定于本分支基线及本次差异。后续合并需核对交叉修改并运行相应回归，不能用本记录直接证明与主检出最新提交的组合结果。

最终保留新增编排与迁移模块、行为测试、八份真实旧记录归档、统一 provenance 及重生成脚本。临时搜索和转换脚本不进入仓库；没有新增依赖、后台服务、Git hook 或自动提交。


## ACE 与 AHE 编排入口统一

按用户确认，将函数入口改为 ACEOrchestrator.run(ctx) 与 AHEOrchestrator.run(ctx)，装配时直接绑定实例，删除 TaskStream 适配包装。主流程直接移入 run 方法，原辅助函数保留；配置继续通过 dict(ctx.config) 复制，算子调用顺序、调用键、版本动作和 online/offline 行为保持原有语义。本次是既有统一入口契约的局部落实，不新增流程抽象，不调整 population 命名或注册机制。

在同一开发 worktree 的 CO-RSI/v1_mvp 中激活主检出 .venv，设置 PYTHONPATH 为当前 src 与项目目录，并清除继承代理后，执行 `python -m pytest tests/integration/test_ace_search.py tests/integration/test_ahe_search.py -q`，结果为 **7 passed in 185.80s，退出码 0**。用例覆盖 ACE online/offline 最终版本选择，以及 ACE/AHE 在修改保存、版本激活和 Gate 提交边界的中断恢复；日志位于 /tmp/corsi-entry-tests.log。复用现有行为测试，未新增 UT，未调用外部真实模型。

按 jw-review 对本次三个代码文件的入口差异、装配调用和旧符号引用完成定点自检，未发现本次新增问题；S_21 同步入口说明。设计中的 run_ace/run_ahe 属于开发前源码盘点，保留其历史语义。本次验证仅覆盖入口统一增量，不替代全量回归或人工代码审查；尚未提交或推送。


## 框架机制与内置算法的目录边界

按用户本次确认的方案，在同一工作检出中继续完成目录与依赖调整。本节局部替代前文将具体编排和算法校验放在 `corsi.orchestration` 的归属说明；既有算法行为及历史验证记录保留。未抽取通用搜索引擎，未调整各算法的生成顺序、调用键、预算和采用规则。

`src/corsi/orchestration/` 仅保留上下文、受管运行、算子绑定、通用加载和公共准备结果。五个内置流程移到 `library/orchestrators/`；Default、Batch 使用单文件，GEPA、ACE、AHE 各自包含 orchestrator.py 与 config.py。正式基线初始化进入相应算法入口，删除框架按名称选择包装器的分支。统一入口导出 Orchestrator、normalize_config、prepare，并可声明额外算子角色和跨配置校验。公共 Recipe 校验器移除算法专属配置键；直接 Kernel 调用的旧关键字由 Library 兼容选择器转换，Recipe 使用统一 orchestrator 参数。

算子迁入 `library/operators/<角色>/`，批量共享评分放入 score。多个算子共用的 ACE playbook 和 AHE 数据协议迁入 `library/support/`；原有通用执行、持久化与恢复保留框架归属。更新注册表、显式导入、场景配置及当前 Spec/说明的路径，短注册名和 Recipe 的 population 名称保持不变。外部参考链接和真实旧记录 fixture 保留原内容。

旧六步记录的显式迁移增加 Library 路径适配。将当前注册实现源码中的新导入路径反向替换后核对旧摘要，仅允许导入路径等价的更新；其他实现变化继续拒绝。新增用例验证完整模块引用转换、源配置保持和未知实现摘要拒绝。普通 resume 不自动改写身份。

验证使用主检出既有 .venv、本 worktree 的 src 与项目目录作为 PYTHONPATH，清除继承代理；以下均为本地替身及真实受管子进程，未调用外部真实模型。

| 验证范围 | 实际结果与适用边界 |
| --- | --- |
| 首轮算子库、Recipe 和注册表 | 177 passed，33.48s，退出码 0；早于公共 Recipe 校验器最后收敛 |
| 运行、五类流程、中断恢复、迁移及公共装配 | 90 passed、1 failed，716.95s；失败为既有 Missing packaged Agent asset: qa |
| 最后收敛后的算子库与迁移 | 127 passed、1 failed，110.51s；进程在修复前已加载代码，失败为 components=False 路径残留变量引用，随后已修正 |
| 收敛后的 Recipe、注册、装配和消费者 | 137 passed、2 failed，192.55s；分别为上述变量引用和既有 qa 资源缺失 |
| 最新候选定向复验 | 121 passed，38.79s，退出码 0；覆盖 Recipe/注册表、迁移配置、YAML、实验配置、Agentic 选择及错误实现摘要拒绝 |
| wheel 构建与隔离导入 | wheel 构建成功，五个统一编排入口和 37 个注册算子可从解包后的发布内容导入；旧算子目录和算法框架文件未进入 wheel |

另一次消费者验证为 69 passed、1 failed；失败来自既有 Agentic 测试仍访问旧 operators 层级，已对齐当前 orchestrator.operators，定点及最新 121 项复验均通过。qa 资源缺失已在本次修改前的代码快照中独立复现，保持范围外。测试日志与 XML 位于 `/tmp/corsi-layout-*.log` 和 `/tmp/corsi-layout-*.xml`，构建材料位于 `/tmp/corsi-layout-wheel/`；临时脚本和快照未进入项目产物。

按 jw-review 复查本次相对修改前快照的差异，核对五个流程的主体、配置归属、注册/装配调用链、旧记录摘要及发布包路径，未发现其他本次新增问题。该自检不替代合并前人工审查。未运行格式化或静态检查；未提交、推送或修改主检出中的并行工作。


最后一次在线重建因 PyPI TLS 连接失败未完成，随后使用缓存执行 `uv build --offline --wheel --out-dir /tmp/corsi-layout-wheel` 成功，退出码 0。独立读取 wheel 内的当前配置/迁移及编排源码核对字节一致，再从解包目录隔离导入五个入口与 37 个算子，退出码 0；最终包覆盖最后的局部清理。


## ACE/AHE 辅助逻辑归属说明修正

后续讨论确认，前文将完整 ACE playbook 与 AHE protocol 归为共享支持的理由不足。多个算子引用同一模块，不代表其中全部函数都承担共享职责。原设计第 3.1 节补充通用算法适配方式与算子职责，README 与 S_21 同步明确当前实现和待实施方向。

本次仅修改说明文档：ACE 更新规则归 Mutate；AHE 生成交付归 Mutate、声明与 Diff 一致性归 Guardrail、效果归因归 Gate，重复成绩汇总复用框架。尚未移动代码或改变执行行为，前述验证结果只对应既有候选。AHE 拒绝位置变化需要后续单独实现和验证，不视为纯目录整理已完成。


## ACE/AHE 算子职责收敛实施

按已确认的算法适配职责完成开发，续写本记录。ACE 的编号、去重、计数与 ADD 规则移入 ace_playbook_updater；只有 Diagnose、Mutate、Guardrail 共同读取的格式标记和解析保留在 operators/_ace_playbook_format.py。AHE 最终回复提取、交付过滤、manifest 解析移入 ahe_agentic_mutator；效果归因移入 ahe_attribution_gate，Gate 与 Debugger 复用 kernel.evaluation_facts.task_scores。删除两个 support 实现及空包入口，不新增执行阶段。

AHE Mutate 保留必要字段校验和无修改、无效生成处理，去掉 manifest 路径与 Diff 的提前比较。可解析但路径不一致的声明现在交给现有 Guardrail 拒绝，终态为 rejected_guardrail，候选不会激活；空 changes 的原有自动补全保持。原算法的评估后保留规则、调用键与恢复安排保持。新增真实子进程测试在三个中断边界分别验证错误声明和无效 JSON 的不同终态、后续继续演进、效果归因及无重复编辑；额外验证父本已有运行文件的修改不被过滤隐藏。

本次验证复用主检出 .venv，以 worktree src 与项目根作为 PYTHONPATH，清除继承代理。算子库、注册表、迁移配置与错误摘要拒绝共 147 passed in 2.67s，退出码 0。ACE/AHE 专项单元及集成测试 14 passed in 290.50s，退出码 0，结果见 /tmp/corsi-ownership.log 和 /tmp/corsi-ownership.xml；包含实际 POSIX 子进程与中断恢复，未调用真实外部模型。新增交付过滤测试独立 3 passed in 0.95s，亦包含于 147 项验证。

离线 wheel 构建成功，解包验证无 library/support Python 实现，37 个注册算子隔离导入通过。旧记录的严格源码身份与拒绝机制保留；此次存在算子源码与 AHE 拒绝语义变化，不提供旧运行无条件换实现续跑的兼容适配。未执行旧记录全量正向迁移测试，不沿用前文的历史迁移通过结论。

按 jw-review 对本增量的函数归属、调用者、声明传递和拒绝记录做自检，未发现其他本次新增问题。README、S_21 已同步实际行为，设计保持适配原则说明，不新增专项设计小结。未运行格式化、静态检查或真实模型验证，未提交或推送。


## 迁移方案文档修订（2026-11-16）

按用户要求原地更新关联设计第 7.3 节和验收条件，明确格式识别、受支持的转换规则、失败目录处理，以及迁移完成后新目录独立恢复。旧的跨目录排他设计被替代；迁移期间仍需锁住旧运行。S_21 保留当前代码的实际约束，并链接目标方案，历史测试结论不改写。

当前迁移入口仍固定选择 LegacySixStepAdapter，Kernel 装配仍通过 migration_ownership 持有旧目录锁并比较旧指纹。后续需增加格式识别与适配器路由、移除续跑阶段的旧目录依赖，并更新原跨目录所有权测试；补验旧目录搬走或变化后新目录仍能恢复、当前目录自身互斥、未知版本拒绝及迁移失败保护。此前迁移通过记录不证明这些新条件成立，算子实现变化导致的兼容限制仍按前述记录保留。

本轮仅修改文档并同步索引，核对章节、引用、验收条件及现状/目标边界，未修改代码或执行行为测试，未提交或推送。


## 迁移文档职责拆分（2026-11-16）

按用户授权建立 D-20261116-1950-run-record-migration，承接通用格式识别、适配器、目录事务、锁、独立恢复和迁移验收；演进编排设计只保留本次 Recipe 及算法记录转换要求。新增 S_22_run-record-migration，原样承接当前实现约束；S_21 改为引用。新设计保留 draft/proposals，文档拆分不补造审批或开发完成记录。

本记录中的早期迁移实现与测试保持历史证据属性；前一节提到的设计第 7.3 节通用方案现已迁至独立设计。后续迁移开发关联该设计及 S_22，不在编排设计维护通用升级能力。本轮仅拆分文档、核对引用与索引，未修改代码、执行行为测试或提交。


## 运行记录格式路由与独立恢复

用户要求按最新 D-20261116-1950-run-record-migration 和 S_22 完成开发并提交执行 worktree。已将该设计转入 active/in-development，并在原设计明确格式字段、首批直接规则与实现兼容范围；不据开发完成自动归档设计。此增量替代此前目标恢复仍持源锁、校验源指纹的实现，旧结论仅保留历史用途。

新建运行和迁移输出写入 run-format.json，分别保存记录格式与生成它的框架发行版本。格式识别使用显式声明及严格结构核对，无标识旧记录仅接受唯一可辨的六阶段配置；未知、歧义、未来版本及未登记组合在创建目标前拒绝。公开 migrate_run 在源锁内选择登记的 six-stage-to-orchestrator-v1 直接规则。转换发布、原始截止时间、结果、用量和逻辑身份保护沿用原事务，migration.json 增加 adapter_id。恢复只使用目标目录自己的锁及完成状态，不读取源锁或源指纹；来源信息仅用于追溯。

已核对职责收敛涉及的四个内置 ACE/AHE 算子，使用 builtin_compatibility.json 固定旧摘要、目标模块与固定目标摘要。ACE 行为保持，AHE 历史结果保持、后续执行采用已确认的 Guardrail 拒绝分工；目标源码再次改变时该规则失效。未知或自定义实现不因字段兼容而放行。原真实旧样本的 ACE online/offline 和 AHE 均已从公开转换入口恢复并验证不重放，补上前一增量尚未提供的兼容范围。

验证从本 worktree 的 CO-RSI/v1_mvp 使用主检出已有 .venv、当前源码 PYTHONPATH 和无继承代理的环境执行。首轮迁移暴露 ACE 摘要不匹配，登记上述明确规则后 28 项通过；增加发布失败、in_progress、目标源码再次变化和目标独占锁断言后，最终 `python -m pytest tests/migration -q` 为 **31 passed in 102.32s，退出码 0**。覆盖显式及无版本识别、路由拒绝、源保护、失败发布、独立恢复、未重放和八份真实历史样本。默认真实旧样本转换后搬走源目录，再通过正常 resume_run 续跑，目标锁阻止同时恢复。

扩展命令 `python -m pytest tests/kernel tests/integration/test_kernel_runtime.py tests/integration/test_orchestration_runtime.py tests/integration/test_recipe_assembly.py tests/library -q` 为 302 passed、3 failed，255.49s。3 项均因沙箱拒绝执行 ps，未得到进程状态，不能作为算法失败；允许该只读进程查询后，`tests/kernel/test_execution.py` 全文件 7 passed in 1.71s，退出码 0。日志及 XML 位于 /tmp/corsi-record-migration*、/tmp/corsi-migration-regression* 和 /tmp/corsi-migration-execution*。未调用外部真实模型，未运行格式化或静态检查。

离线 wheel 构建成功，独立核对版本识别模块及兼容规则 JSON 已打包，解包环境成功加载规则。同步 S_22 当前契约、Library 说明、设计链接与自动索引；修正目录迁移时误改的测试 README 路径，测试本身仍按原有 tests/library 目录组织。

按 jw-review 核对本次迁移增量的格式边界、源/目标锁、发布状态、原时间及历史事实、固定摘要规则和运行入口调用链，并检查完整待提交清单。此次提交包含执行 worktree 中已连续开发的编排、算子布局与职责、迁移、相关消费者和配套项目文档；无主检出并行修改、个人规则、凭据或临时脚本。公开接口与迁移逻辑仍需在合并流程保留人工代码审查，本地提交不代表已合并或推送。


## 用临时构造的历史记录替代归档

按用户确认的整改计划，仅调整迁移测试材料与组织，生产迁移行为保持。本节替代此前将八份真实运行归档作为日常回归输入的材料安排，原归档验证记录保留历史用途。移除八份压缩包及只服务于它们的 generate.py、README.md、provenance.json；测试不再解包、访问旧检出、运行 Git 或调用网络与外部模型。

新增 tests/migration/legacy_builder.py 独立定义历史配置、实现摘要、JSON 编码、快照及事件结构，并构造明确的历史状态。格式来源固定为 993c8f61a0f63938302eddce5345dcaebe6f3bfa 的 kernel 与 substrate 相关模块；保留原采集边界说明。构造器不导入 corsi、不调用当前运行写入器或迁移器来产生输入，也不执行算法。基础结构共用，算法状态使用具名函数；conftest.py 只管理 tmp_path 与 fixture，未向 tests/support 增加辅助代码。

删除归档前，在 /tmp 中对原件完成盘点与对照。六类算法配置（含 ACE 两种模式）的历史实现元数据逐项一致；配置排除临时路径及不会执行的 AHE 命令载荷差异后逐项一致。对照同时确认运行事实包装、快照编码、评价计划/报告、终止证据与算法状态键。曾发现按类名去重会混淆同一 Gate 的 strict 配置，已改为保留配置变体，并重新完成六类配置及实现身份对照。固定时间、任务结果和构造的执行证据属于测试输入，不宣称是真实执行记录。

| 原材料 | 当前构造入口及保留覆盖 |
| --- | --- |
| six-stage | default_record：旧运行初始化、修改结果已保存；身份、用量、原始时间、工作区路径重定位、搬走源目录后的恢复与修改不重放 |
| batch | batch_record：候选生成完成，两个修改结果与一个失败已保存；恢复实际继续评分和 Gate，保留 promoted/failed/rejected_gate 三类终态与调用复用 |
| population | population_record：成员、逐任务成绩及预算证据；保留 12 次评估、0.5/0.4/1 成员成绩及最终选择，并新增逐任务成绩断言 |
| ace-online/offline | ace_record(mode)：共用学习更新与进度片段，保留四个 updated，以及 offline 选择根版本、online 选择最后学习版本 |
| ahe | ahe_record：保留修改、拒绝、归因及回滚来源，验证两个 updated、两个 no_change、HARMFUL 归因保持及最后版本交付 |
| expired | expired_record：在公共结构设置固定的过去截止时间，迁移及恢复不刷新 |
| completed | completed_record：添加结束事实，恢复返回原结果且不新增执行 |

Default 与 Batch 保留待完成操作；Population、ACE、AHE 构造已提交进度至最终交付前的状态，不逐字重建原捕获窗口。算法中间阶段的实际操作与中断恢复由现有动态集成测试继续承担。该划分保留原关键断言，不把完整算法轨迹复制进构造器，也不增加调度、迁移插件或恢复引擎。

负向测试从有效构造记录定点删除执行终止证据、改变引用内容或提供不兼容实现摘要，检查拒绝位置和源目录不变。新增引用损坏测试，非空历史用量断言避免空列表比较；保留格式/路由、失败发布、半成品、锁及固定摘要映射的现有验证。

最终验证从本 worktree 的 CO-RSI/v1_mvp 复用主检出 .venv，显式设置当前 src 和项目目录为 PYTHONPATH，清除继承代理。删除归档后的 `python -m pytest tests/migration -q` 为 **32 passed in 68.36s，退出码 0**。`python -m pytest tests/integration/test_batch_operators.py tests/integration/test_gepa_search.py tests/integration/test_ace_search.py tests/integration/test_ahe_search.py -q` 为 **17 passed in 477.58s，退出码 0**。日志和 XML 为 /tmp/corsi-generated-migration-verified.* 与 /tmp/corsi-generated-algorithm-recovery.*。首次替换验证暴露构造输入的事件字段、嵌套编码和 AHE 命令约束问题，均修正后通过；未放宽生产校验。

按 jw-review 对照原测试断言和最终差异自检：旧归档读取引用已清除，生产 src/library 与 tests/support 无改动；仅保留临时构造器、fixture、相关断言和当前说明调整。S_22 的测试材料指向已更新，索引自动同步。不运行格式化或静态检查，不自动暂存、提交或推送。

构造样本证明受支持历史格式的行为；与真实归档的对照提供来源依据。两者均不代表任意历史运行、任意旧实现或任意中断阶段无条件兼容。本次没有新增覆盖全部历史版本的承诺，也未执行无关框架的全量测试。

## Guardrail 快筛职责统一（2026-11-17）

本轮在 .worktrees/guardrail-prescreen，以 ed983db2d187223598c2479f6f3696616718c584 为代码基线，按用户明确要求实施 D-20261116-1028-evolution-orchestrator 第 5 节及第 9.2 节。续写本记录，局部替代前文“可选 Probe Gate 与 GEPA 探测拆分”中的内置新配方安排，保留该章节的历史验证事实及显式 probe_gate 兼容能力。工作树开始时已有设计正文及设计索引修改，本轮在其基础上补充实际开发授权，不覆盖既有方案修订。

### 实施与兼容边界

Library gepa_search.yaml 改用既有 GEPAMinibatchGuard，与 SearchQA/HotpotQA 的原生场景入口一致。Kernel 组件装配使用已经校验的 required_capabilities 声明识别 probe，拒绝带 TrainProbe 的 Guardrail 与 probe_gate 同时配置；不按注册名硬编码。使用既有算子和 Runtime 保持算法参数、增益判断、模型输入、权限、计量、正式 Gate 准入和最终选择，不新增编排分支或公共接口。当前契约由 S_01、S_08、S_11、S_21 维护。

| 入口或状态 | 实施与验证承接 |
| --- | --- |
| Library 新配方 | Guardrail 内复用父本 Train 报告并探测候选；新增报告、候选和阶段关联断言 |
| SearchQA/HotpotQA 新运行 | 沿用场景 GEPAMinibatchGuard；扩展真实公开 YAML、原生进程及本地 HTTP 的闭环测试 |
| 显式 syntax_check + probe_gate | 保留注册、配置与执行；原 mutate:saved、gate:committed 中断断言单独参数化保留 |
| 双探测配置 | 注册名、module/name 及另一带 probe 能力的 Guardrail 均在组件校验时拒绝；准备数据与模型日志不存在 |
| 已冻结运行 | 恢复读取自身配置，不加载新版 Library YAML；实现身份校验和 S_22 已登记迁移规则继续生效 |
| ACE/AHE | 保留既有多轮、修改、学习版本、最终选择与恢复断言，纳入扩展回归 |

内部探测使用 attempt-N:probe:<请求摘要>，截止时间属于 attempt-N:guardrail；显式路径使用 attempt-N:probe-train 和 attempt-N:probe_gate，分别由评估与 Gate 阶段计时。此次没有修改持久化结构或所选算子、Target、Benchmark 的实现源码，因此不增加历史身份映射，也不改写冻结配置。新路径的探测保存后中断、Guardrail 提交后中断及正式 Gate 提交后中断均有真实恢复用例，固定期限耗尽单独覆盖；最终 12 次评估、6 次模型调用与种群 0.5/0.4/1 的独立断言保持。

### 行为验证

从本 worktree 的 CO-RSI/v1_mvp 激活主检出已有 .venv，设置 PYTHONPATH="$PWD/src:$PWD"；测试 fixture 清除继承代理，使用确定性 Target/Worker 和本地 HTTP 服务，进程与恢复用例使用真实受管执行器。

- 修改前基线：`python -m pytest tests/integration/test_gepa_search.py tests/kernel/test_probe.py tests/library/test_gepa_search.py -q -o addopts=`，13 passed in 38.02s，退出码 0。
- 配置、Guardrail 和编排策略：`python -m pytest tests/library/guardrail/test_gepa_minibatch_guard.py tests/library/test_orchestrator_policy.py tests/kernel/test_recipe.py -q -o addopts=`，59 passed in 6.36s，退出码 0。
- 阶段期限耗尽：`python -m pytest tests/integration/test_gepa_search.py -k deadline -q -o addopts=`，1 passed、6 deselected in 6.61s，退出码 0。

首轮新增配置断言误用内部 operators 路径，错误对象与实现元数据实际使用公开 orchestrator.operators 路径；两处断言修正后上述 59 项通过。修正前的扩展定向运行是 1 failed、39 passed，不作整组通过证据；其中 6 项 GEPA 新旧路径恢复用例已执行通过，最终候选由完整扩展回归重新验证。

最终扩展回归使用 using-tmux 的独立任务运行以下命令，结果为 **425 passed in 532.11s，退出码 0，无失败或跳过**。包含 GEPA 新旧路径的真实中断恢复、固定阶段期限、探测权限与停止原因、配置/注册、迁移、ACE 在线/离线、AHE 编辑及版本采用、SearchQA/HotpotQA 的公开 YAML 与本地 HTTP 闭环、OPRO 场景回归及公共 Runtime 和装配测试。

```bash
python -m pytest tests/kernel tests/library tests/migration tests/test_native_methods.py tests/integration/test_gepa_search.py tests/integration/test_ace_search.py tests/integration/test_ahe_search.py tests/integration/test_native_methods.py tests/integration/test_advanced_operators.py tests/integration/test_orchestration_runtime.py tests/integration/test_recipe_assembly.py -q -o addopts= --durations=15
```

测试日志和终态分别位于本 worktree 的 `.agents/local/artifacts/logs/guardrail-prescreen-regression-4j5rnopk/output.log` 与 `run.json`，记录 status=exited、exit_code=0。运行时的源码与配置差异对应本节基线及上述 files 范围；启动后没有再修改代码，后续只更新实施证据和文档索引。新增材料为一份 Guardrail 行为测试，其余测试与实施记录原地更新；本地仅保留复现所需日志。

### 检视与交付

按 jw-review 相对本节基线检视工作区的生产代码、YAML、全部新增或调整测试及四份 Spec，并核对 normalize_recipe → 组件能力校验 → 新建/冻结配置恢复 → Population → Guardrail/显式 probe → 正式 Gate → 记录读取的调用链。在本轮差异范围内未发现可确认的 P0–P3 问题；组件能力与 probe_gate 冲突在准备前阻断，原显式路径的阶段记录和恢复断言保留，新路径的内部报告、期限和实际调用次数均有证据。文档同步完成后使用既有同步器 API 按原索引作者重新生成，保留已有署名，没有修改同步工具或 Git 身份配置。

设计第 9.2 节五步实施与确定性验收已完成，设计继续保持 active/in-development，等待用户确认交付后再按生命周期归档。以上证据是本地确定性模型替身及真实受管进程验证，未运行真实外部模型实验或全仓全量回归；未执行格式化或静态检查，未提交、推送或合并，人工合并审查尚未进行。


## 快筛唯一入口与旧角色退出（2026-11-17）

用户明确要求候选快筛彻底收敛到 Guardrail，删除 probe_gate 配置与执行角色，保留 TrainProbe，不建设旧角色记录的兼容或迁移机制。本节续写同一特性，替代上一节“显式 syntax_check + probe_gate 继续执行及恢复”的当前支持结论；上一节及更早的实现、测试次数和命令仍为历史事实。设计决定原地更新于 D-20261116-1028-evolution-orchestrator 第 5 节与第 9.2 节，旧确认记录保留。工作目录与分支分别为 .worktrees/guardrail-prescreen 和 fix/guardrail-prescreen，HEAD 基线仍为 ed983db2d187223598c2479f6f3696616718c584，承接前轮未提交差异。

### 断言承接与删除范围

先按旧验证目标核对消费者，再按下表收束。删除的是已退出角色的专属行为，训练快筛、计量、正式验证资格和新运行自身恢复由仍有效的入口承担。

| 原测试及验证目标 | 当前承接与处理 |
| --- | --- |
| test_train_gain_gate.py：严格改善、同分接受/拒绝、失败或不可比报告 | 删除专属文件；test_gepa_minibatch_guard.py 覆盖严格改善和平分、低增益拒绝、快照/条件/划分/完整性错误及设施异常 |
| test_orchestrator_policy.py：显式 probe 拒绝后不执行 Gate | 删除该分支参数；Guardrail 拒绝后不准备或提交正式 Gate 的断言保留，增益判定由真实 Guardrail 测试承担 |
| test_gepa_search.py：旧角色独立调用键与兼容恢复 | 删除两项显式兼容组合和旧阶段键断言；保留 mutate:saved、probe:saved、guardrail:committed、gate:committed，Guardrail 提交后无正式 Gate 的顺序断言及探测报告关联保留 |
| test_gepa_search.py：种群、成本和最终选择 | 保留 0.5/0.4/1、12 次 Target 评估、6 次 Worker 调用、一次最终选择及父子关联断言，探测保存后恢复不重评估 |
| test_orchestration_runtime.py：非正式判定不能晋升 | 将伪装角色从已退出 probe_gate 改为仍有效的 guardrail，保留拒绝、未采用版本断言 |
| test_recipe.py：双探测冲突及合法旧组合 | 删除特定组合校验测试；改为 syntax_check/gepa_minibatch_guard × 禁用/启用组件检查四种未知字段拒绝测试 |
| 停止原因、期限与设施失败 | 保留真实固定期限恢复，增加真实计量耗尽与探测完成时取消；设施失败用例移除 direct_evaluation，改走真实受管执行 |
| TrainProbe 授权范围 | 保留非法快照、非 Train、重复任务拒绝与响应丢失复用，增加部分/全部授权 Train 请求检查 |

### 实施与历史边界

Recipe 不再预置额外角色映射；Kernel 只接受六个业务算子；OperatorBindings 删除额外 Gate 绑定与输入转换；Population 在全种群重复检查后只调用 Guardrail，再进入正式 Gate、准入和最终选择。TrainGainGate 无独立消费者，删除实现、注册与专属测试，并同步注册表清单。上一轮新增的双探测组合检查一并删除，由正常未知字段检查拒绝旧角色。

TrainProbe、GEPAMinibatchGuard、受管执行和报告持久化继续复用，探测受 Guardrail 首次固定期限和运行预算约束。为真实预算验收新增 tests.support.guardrail_probe.MeteredProbeTarget，只在候选 Train 执行时报告 70 token；Worker 两次共 60 token，使 100 token 运行预算在探测阶段耗尽，独立检查停止原因、130 token 开销以及没有候选正式 Gate。该组件独立于历史 fixture 引用文件，不改历史摘要。

对 migration 模块、固定兼容映射与测试材料逐项搜索，未发现旧角色专属转换器、映射或恢复分支；本轮不新增这些能力，也不改变其他迁移功能。包含旧角色的配置由当前 loader 明确报 Unknown field。当前生产 src/library 不保留旧角色或旧 TrainGainGate 标识，剩余名称仅用于配置负向测试、当前支持范围说明，以及保留的设计评审与历史实施事实。同步 S_01/S_04/S_08/S_11/S_21/S_22；S_04 只更新当前角色表述，通用事实结构保持。


### 本轮验证

环境继续复用主检出 CO-RSI/v1_mvp/.venv，PYTHONPATH 指向本 worktree 的 src 与项目目录；已有 fixture 清除继承代理。新增停止测试使用真实 Target 子进程、计量、Guardrail 执行与取消回收，不使用 direct_evaluation。首次定向运行是 2 failed、110 passed，128.47s，退出码 1：新增测试错误地要求停止后没有任何采用事实，而 Population 会合法地将根版本作为最终选择发布。修正为“只有根版本被选择且候选正式 Gate 不存在”，停止原因、130 token 用量和实际调用次数断言保持。专项重跑 `python -m pytest tests/integration/test_gepa_search.py -k nested_probe_stop tests/integration/test_advanced_operators.py -q -o addopts= --maxfail=2` 为 2 passed、12 deselected，17.17s，退出码 0；-k 仅选择两项停止用例，设施失败另由完整定向运行覆盖。

以下完整定向回归结果为 **133 passed in 187.45s，退出码 0，无失败或跳过**。日志与终态为本 worktree 的 `.agents/local/artifacts/logs/guardrail-only-focused-wlufrqxm/output.log`、`run.json`，后者记录 status=exited 和 exit_code=0。

```bash
python -m pytest tests/kernel/test_recipe.py tests/kernel/test_registry.py tests/kernel/test_probe.py tests/library/guardrail tests/library/test_orchestrator_policy.py tests/integration/test_gepa_search.py tests/integration/test_orchestration_runtime.py tests/integration/test_advanced_operators.py -q -o addopts= --durations=10
```

剩余全仓名称搜索还命中 CO-RSI/demos/demo1_operator_opt/02_基于CO-RSI算子化架构复刻与超越ForgeKernel的详细方案.md 中规划的 promotion_probe_gate.py 文件名；它属于独立 demo 的第六步准入方案，不是当前 Recipe 的 probe_gate 角色或生产实现，本轮保留原材料。


最终扩展回归为 **459 passed in 1013.33s，退出码 0，无失败或跳过**。相同源码候选覆盖 Kernel、Library、迁移、SearchQA/HotpotQA 原生 GEPA、ACE 在线/离线、AHE、OPRO、默认与批量编排、真实进程及恢复。日志与终态为 `.agents/local/artifacts/logs/guardrail-only-regression-7kksc3fa/output.log`、`run.json`，记录 status=exited 和 exit_code=0；启动后未再修改源码或测试，只同步文档和索引。

```bash
python -m pytest tests/kernel tests/library tests/migration tests/test_native_methods.py tests/integration/test_gepa_search.py tests/integration/test_ace_search.py tests/integration/test_ahe_search.py tests/integration/test_native_methods.py tests/integration/test_advanced_operators.py tests/integration/test_orchestration_runtime.py tests/integration/test_recipe_assembly.py tests/integration/test_kernel_runtime.py tests/integration/test_batch_operators.py tests/integration/test_basic_operator_pipeline.py -q -o addopts= --durations=15
```

### 本轮检视与交付

按 jw-review 固定 HEAD ed983db2 与当前工作区差异，包含前轮同一特性的未提交内容、两项删除和未跟踪测试材料，逐项核对生产代码、配方、断言承接与六份 Spec。当前调用链为 Recipe 合法角色校验 → 六角色绑定 → Population 父本选择、Rollout、Diagnose、Mutate 与全种群去重 → Guardrail 内 TrainProbe 和增益判定 → 正式 Gate → 准入及最终选择。TrainProbe 的受限权限、固定期限、用量和结果持久化继续由 Runtime 执行；泛化调用元数据、报告读取与正式 Gate 证据检查保留。

在本轮差异范围内未发现可确认的 P0–P3 问题。搜索 probe_gate、TrainGainGate、train_gain_gate、probe-train、probe_strict，在当前 CO-RSI/v1_mvp/src 和 library 中无匹配（rg 退出码 1 表示无匹配）；其他引用用途已在本节说明。删除专属实现、注册和旧执行分支，正常配置错误拒绝旧角色，没有新增转换器、身份映射、运行兼容分支或记录格式。迁移源码/夹具、历史实验目录、skill 工具及无关材料保持不变。当前 Spec 的文件索引同时修正 S_21 既有 src/library 前缀，使其指向实际 Library 文件。

本轮目标和确定性验收完成，文档同步后保留源文档及生成索引的原作者与既有确认记录。新增可交付材料为 Guardrail 行为测试和独立计量 Target，复现日志保存在本地工作目录；设计仍待用户确认交付后按生命周期归档。本地检视不替代人工合并审查；未执行真实外部模型实验、全仓全量回归、格式化或静态检查，未提交、推送或合并。
