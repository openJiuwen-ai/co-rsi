---
id: F_20261116_2144_orchestrator-test-efficiency
title: 演进编排测试分层与耗时优化
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- tests
- src/corsi/run
files:
- pyproject.toml
- src/corsi/reports/reading.py
- tests/README.md
- tests/conftest.py
- tests/integration/pipelines/test_ace_search.py
- tests/integration/pipelines/test_advanced_operators.py
- tests/integration/pipelines/test_ahe_search.py
- tests/integration/pipelines/test_basic_operator_pipeline.py
- tests/integration/pipelines/test_batch_operators.py
- tests/integration/cli/test_cli.py
- tests/integration/experiments/test_component_evolution.py
- tests/doctor/test_probes.py
- tests/integration/runtime/test_evaluation_outcomes.py
- tests/integration/pipelines/test_gepa_search.py
- tests/integration/harness/test_harness_evolution.py
- tests/integration/recovery/test_kernel_runtime.py
- tests/integration/pipelines/test_method_operators.py
- tests/integration/assembly/test_custom_recipe_resume.py
- tests/integration/pipelines/test_opro_search.py
- tests/integration/assembly/test_recipe_assembly.py
- tests/integration/assembly/test_registered_components.py
- tests/integration/experiments/test_resource_evolution.py
- tests/integration/experiments/test_yaml_resources.py
- tests/kernel/test_recipe.py
- tests/kernel/test_recipe_registry.py
- tests/kernel/test_registry.py
- tests/kernel/test_strategy_inputs.py
- tests/substrate/test_archive.py
- tests/substrate/test_evaluator.py
- tests/substrate/test_llm_meter.py
- tests/substrate/test_metering_contract.py
- tests/substrate/test_pricing.py
- tests/substrate/test_runtime_logging.py
- tests/substrate/test_sandbox_broker.py
- tests/substrate/test_snapshot_store.py
- tests/substrate/test_scope_guard.py
- tests/support/cli.py
- tests/support/evaluation.py
- tests/support/miniagent_http.py
- tests/support/resource_evolution.py
- tests/kernel/test_cannbench_registry.py
- tests/kernel/evaluation/test_evaluation_recovery.py
- tests/library/operators/experience/test_experience_operator.py
- tests/run/test_experiment_config.py
- tests/reports/test_experiment_output.py
- tests/reports/test_experiment_pair.py
- tests/reports/test_experiment_progress.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_adapter.py
- tests/adapters/workers/jiuwenswarm/test_jiuwenswarm_worker.py
- tests/substrate/sandbox/test_model_gateway.py
- tests/library/orchestrators/test_orchestrator_policy.py
- tests/library/orchestrators/test_ace_policy.py
- tests/library/orchestrators/test_ahe_policy.py
- tests/support/priced_target.py
designs: []
design_note: 用户确认五阶段测试优化计划并直接授权执行；沿用已实现的编排与 Runtime 契约，不建立独立设计。
---

# 演进编排测试分层与耗时优化

本次在演进编排 worktree 上执行用户确认的五阶段计划。默认编排、种群、批量和算法状态继续由真实编排器与 Runtime 验证；规则测试只预设调用结果并记录请求，不复制持久化、评分或恢复实现。migration 在基线时按用户指示排除；完善完成后纳入试点全量与最终回归。本次保留其既有改动，未合并迁移用例。

## 范围与基线

目标为 `feat/evolution-orchestrator`，起点 `5c7db062`。复用主检出的既有 Python 环境，工作目录与 `PYTHONPATH=src:.` 显式选中目标代码。主检出的未提交优化只作为逐项适配来源，不整批覆盖测试。原有 migration 文件及后续并行改动保持原样。

首次默认入口因 migration/conftest 的相对导入收集失败；importlib 尝试随后因用户排除 migration 而主动停止，退出 143。正式前后对照均使用 `--ignore=tests/migration`。首次正式基线前约 14 秒有已停止尝试的短暂并发；因此不将墙钟差异解释为精确微基准。

## 已有优化的接入判断

| 主检出优化 | 目标状态与决策 |
| --- | --- |
| 显式配置检查 fixture | 原先缺失；ComponentCheck 接口仍适用，适配目标配置测试，保留真实 checker 与 preflight 负向覆盖 |
| 直接评估 fixture | Evaluator 边界仍适用；仅供规则测试显式使用，进程死亡和中断中的评估恢复继续受管执行 |
| CLI 语义直接 main | 入口仍适用；保留 module/console 与 SIGINT 的真实进程覆盖 |
| ACE 旧 kernel 选择测试 | 不适用旧实现接入点；改测实际 ACEOrchestrator，学习结果由 _step 边界给定 |
| GEPA/ACE/AHE 的恢复参数 | 新编排器含算法状态，不能照搬主检出的单例结构；逐项核对并保留专属窗口 |
| HTTP fixture 关闭轮询 | 与编排无关，可原样适配，仍回收线程 |

## 覆盖承接与真实边界

未找到承接位置的断言不删除。只替换昂贵执行边界而保留所有断言的用例，承接测试仍为原测试；这与删除整个组合分开记录。

| 原测试及组合 | 行为 | 承接位置 | 真实边界与调整 |
| --- | --- | --- | --- |
| 配置、注册规范化 | 字段、能力、身份与输入资源 | 原配置测试及真实注册对照 | 组件逻辑真实；纯配置省去重复主机自检；真实 checker 故障保留 |
| Default 重型终止组合 | 无变更、Guardrail 拒绝、Gate 决定、预算 | test_orchestrator_policy 的 default 用例及原集成断言 | 新策略用例无进程；Default 正常、模型错误与崩溃恢复仍真实 |
| Default 历史和终结跳过 | 上轮晋升传入下一轮、已结束 attempt 不重派发 | test_default_terminal_attempt_passes_history_to_next_attempt | 真实 DefaultOrchestrator，调用结果预设 |
| GEPA 多轮恢复 | 种群、被拒绝者、选择、调用量、最终晋升 | 原 test_gepa_keeps_specialists_and_promotes_only_at_end | 多轮任务和算法状态恢复保留 |
| GEPA 策略 | 预算准入、perfect minibatch、probe/guard/gate、指标方向与同分选择 | test_orchestrator_policy 的 population 用例 | 真实 PopulationOrchestrator，预设边界结果 |
| 公共调用/批次/状态 | 身份与复用、部分成功、状态不可变、工作目录隔离、证据和晋升前提 | 原 test_orchestration_runtime.py | 保留真实执行器、持久化和错误验证 |
| ACE 模式选择 | root/中间/末版最优、同分、online 最新及均值 | test_ace_policy.py 与原 offline/online 闭环 | 学习决策单测与跨任务学习/激活恢复分别验证 |
| batch/OPRO | 生成顺序、部分成功、历史、评分和最终选择 | 原 batch/OPRO 集成与算子规则 | 保留多候选、批次接线和资源内容 |
| AHE | 无效协议、实际资源交付、有害版本和激活状态 | 原 AHE 搜索及 library 协议测试 | 保留命令进程、产物与专属恢复 |
| Recipe 方法装配 | 资源内容、消息、用量与调用数 | 方法对应薄闭环 | 公共 diagnose:saved 的重复组合由方法代表和 kernel 恢复承接；每种资源装配仍执行 |
| CLI | init/run/eval/report 语义与信号 | 原 CLI 用例 | 语义调用 main；module/console 和信号继续真实进程 |

## 行为验证与限制

策略故障注入只在独立解释器内替换源字符串，不写生产文件。绕过 Default Guardrail 拒绝和反转 GEPA 指标方向，分别触发业务断言失败。该证据证明所测规则可检出这两类故障，不代表全部故障覆盖。

运行记录、候选身份和 JUnit 在 `.agents/local/evolution-orchestrator-evidence/ut-efficiency/`，后台运行终态在 `.agents/local/evolution-orchestrator-evidence/artifacts/logs/`。JUnit 可能包含 subtests，主用例数以 pytest 终态及收集身份为准。未运行格式化和静态检查；环境跳过不代表通过。未提交、推送或调用真实在线模型。

## 原始慢项基线

以下是原始非 migration 报告中的 testcase 累计时间，包含 setup/call/teardown；慢阶段的明细见 baseline 日志。不能把不同组累计值解释为另一轮独立墙钟测量。

| 测试组 | 主要行为与执行路径 | 基线秒 | 处理方向 |
| --- | --- | ---: | --- |
| 78 条配置同身份通过项 | 字段、能力和实现身份；重复主机及组件检查 | 33.74 | 真实组件检查进程内执行；纯配置不重查主机 |
| GEPA，4 组合 | 多轮种群、probe Gate、最终晋升和恢复；受管算子与评估 | 115.99 | 策略单测与公共提交窗口承接，保留种群窗口 |
| ACE，4 组合 | 两任务学习与当前/选择版本；两种模式×两个窗口 | 100.86 | 保留两种模式激活恢复，公共 mutate 保存由 Runtime 承接 |
| AHE，6 组合 | 协议产物、有效编辑、有害版本、恢复；命令与评估真实 | 160.77 | 保留两种无效协议和三类窗口代表，单测停止和最终选择 |
| Batch，3 组合 | 生成、评分和晋升后恢复；多候选真实链路 | 63.08 | 三种事实边界分别保留，仅优化重复配置检查 |
| Runtime 编排闭环，25 项 | 调用、预算、真实进程死亡、持久化与多窗口恢复 | 81.06 | 规则直接评估；进程故障继续真实；恢复等待用局部时钟 |
| 方法 Recipe，6 项 | 三种资源装配×有无公共 diagnose 保存中断 | 81.26 | 每种装配薄闭环与一种中断代表 |
| Recipe 装配，16 项 | prepare、锁、配置、凭据、进程中断和重入 | 131.91 | 纯语义减少组件检查进程，锁和真实准备中断保留 |
| CLI，11 项 | init/run/eval/report 与信号 | 84.88 | 语义进入真实 main，真实模块/console/信号边界保留 |

原始基线中 52 failed、18 errors，不能与完整成功候选直接计算同等覆盖提速。初次配置候选曾因补丁适配误去除目标已有 metering 期望而失败，已恢复该断言，随后试点注册集成通过。正式收益同时报告前后同身份通过项及完整成功回归的比较，不计上述修复及 Linux 环境跳过为效率收益。

## 实际合并的参数组合

共合并 10 个重型参数组合，没有删除测试文件。每个保留的组合继续执行原来的全部公共断言；算法独有条件断言留在对应组合。AHE 与方法 Recipe 合并参数装饰器后，显示 ID 的参数顺序改变，原参数元组与现参数元组的映射以下表为依据。

| 原测试（integration/ 下）及移除参数 | 断言承接与依据 | 真实边界 |
| --- | --- | --- |
| `test_gepa_search`：`diagnose:committed`、`promotion:committed` | kernel 同名提交窗口验证已完成调用不重放；GEPA 的种群、父节点、分数、唯一晋升、消息/任务调用数和重复恢复全部保留在 `mutate:saved`、`gate:committed`；probe_gate 与 gate 阶段分离断言仍在后者 | 算子、评估、种群持久化和两个算法恢复窗口真实 |
| `test_ace_search`：`mutate:saved × offline/online` | 同一 Runtime `_stage` 保存窗口由 kernel 的 mutate 保存恢复承接；两种模式各自保留 `ace:activated`，继续验证四次更新、跨任务内容、online 无 Gate/均值/任务数、offline Gate 次数、current/selected 分离及幂等 | 两种模式、跨任务学习和激活状态恢复真实 |
| `test_ahe_search`：`malformed × gate:committed`、`mismatch × mutate:saved` | 每类协议保留激活恢复；malformed 保留 mutate 保存，mismatch 保留 gate 提交。中断均发生在同一第二次有效编辑处，之前无效协议的差异断言仍分别验证；内容、排除缓存、调用数、有害版本及最终选择均保留 | 两种协议、三类窗口、命令编辑、实际资源和评估真实 |
| `test_method_operators`：`None × ace`、`diagnose:saved × gepa/opro` | 每种资源保留一次实际装配与完整内容/消息/计量断言；ACE 资源保留 diagnose 保存中断，kernel 保留公共结果重放验证；独立 GEPA/OPRO 搜索继续验证各自多轮规则 | 三种装配均有真实进程薄闭环 |
| `test_advanced_operators`：`crash_at=None` | 正常链路由 diagnose/probe 两个恢复组合的恢复后完整断言承接，两者均执行模型、算子、评估、晋升及用量验证 | 两个中断窗口及正常恢复结果真实 |

原 basic/advanced 双轮计量比较改为单轮，验证每轮额外 Diagnose 的计量差异。原第二轮 no-change 的 30 Token 由 basic 的无变更用例明确断言；advanced 两轮 120 Token、历史传递和调用数由 `test_repeated_rejected_candidate_is_deduplicated_without_new_evaluations` 承接。多轮 GEPA、OPRO、ACE、AHE 和 epoch 行为未缩成单轮；epoch 使用最少三任务，仍验证完整批次、尾批次、两个 epoch、每个任务恰好一次及恢复。

## AHE 直接评估试验

同一 `malformed × mutate:saved` 组合，轻量组件检查下 call 为 20.06 秒、pytest 总时长 20.38 秒（同时含 9 条约 0.03 秒的策略用例）；直接评估的 call 为 17.23 秒、总时长 20.16 秒。总成本未显示明确收益，因此回退直接评估，最终四个组合全部保留受管评估。两次试验不作为全量总时长，不用较快 call 值替换最终全量内该用例的时间。

## 最终验收结果

正式完整回归均使用既有 Python 3.13 环境和 `PYTHONPATH=src:.`。试点成功回归与最终回归使用完全相同入口 `python -m pytest -q --durations=60 --junitxml=<独立证据路径>`，均包含 32 条 migration 用例；二者退出码均为 0。最终候选全部 Python 文件哈希与启动快照一致，没有执行期间的源码漂移。

| 阶段 | 收集主用例 | pytest 原始终态 | 秒 | 退出码 |
| --- | ---: | --- | ---: | ---: |
| 原始非 migration 基线 | 1479 | 52 failed、1333 passed、80 skipped、18 errors、122 subtests passed | 1555.33 | 1 |
| 试点完整成功回归（含 migration） | 1537 | 1456 passed、81 skipped、135 subtests passed | 1536.72 | 0 |
| 最终完整成功回归（含 migration） | 1535 | 1454 passed、81 skipped、135 subtests passed | 1033.28 | 0 |
| 最终快速子集 | 677，另 858 deselected | 677 passed | 6.44 | 0 |

两个完整成功回归相比，总耗时减少 503.44 秒（32.8%），跳过身份无新增。相同环境的单次前后测量足以确认本批明显收益，不把小幅单项波动解释为稳定提速，未额外重复全量。原始代码没有快速标记入口，本次没有独立测量原始快速子集墙钟，不能提供虚构的前值。

原始基线的失败统计包含额外 subtests 失败，因此不能把终态各数直接相加当作收集数；JUnit 亦包含 subtests。默认收集从 1479 增至最终非 migration 的 1503：合并 10 个重型组合，新增 30 条策略测试、1 条 preflight 负向测试和 3 条真实错误传输测试。再加 32 条 migration，最终为 1535。单轮计量比较改名计作一个替换身份，不算删除测试组合。比较脚本仅对 AHE/方法 Recipe 的参数显示顺序做显式等价映射，保留真实参数值。

原始基线到成功回归新增的 1 个跳过为 `test_full_product_loop_accepts_then_rejects_and_resumes_without_new_agent`：实际需要 Linux root、setpriv 和已准备的 Agent 路径，本机缺少这些条件。该环境条件修正不是效率收益；两轮成功回归都跳过同一项。其余 Windows、独立容器、外部 QA/FlashRSI 等环境跳过继续保留，不宣称相应能力已验证。

### 主要慢组变化

下表是两轮完整成功报告中的 testcase 累计时间，包含 setup/call/teardown，不是每个文件单独再测的墙钟时间。GEPA 在试点已先从原始 4 组合、115.99 秒降到 2 组合、38.28 秒，最终仍为 2 组合、38.10 秒。

| 组 | 试点数量 / 秒 | 最终数量 / 秒 |
| --- | ---: | ---: |
| ACE | 4 / 93.15 | 2 / 34.64 |
| AHE | 6 / 157.52 | 4 / 77.32 |
| batch | 3 / 62.15 | 3 / 35.29 |
| advanced | 8 / 113.50 | 7 / 44.10 |
| Runtime 编排闭环 | 25 / 79.23 | 25 / 60.82 |
| Recipe 装配 | 16 / 127.87 | 16 / 52.12 |
| 方法 Recipe | 6 / 73.38 | 3 / 19.59 |
| CLI | 11 / 82.91 | 11 / 27.57 |
| OPRO | 1 / 24.37 | 1 / 12.48 |
| migration | 32 / 63.17 | 32 / 60.53 |

迁移测试未删减或改写，约 2.6 秒差异视为运行波动。两个成功报告中的 1447 个相同 JUnit 通过身份累计由 1358.00 秒降到 1023.08 秒；原始与最终的 1320 个相同通过身份由 1144.49 秒降到 717.86 秒。该统计用于补充变化组的解释，不替代完整回归墙钟和主用例数量。

### 复现、检视与保留范围

完整报告为 `.agents/local/evolution-orchestrator-evidence/ut-efficiency/{baseline-core,pilot-full,final,unit}.xml`，收集清单为 `collection-{baseline,pilot,final}.txt`。`final-identity.json` 是最终源码快照；`comparison.json` 保存前后身份及耗时核对。后台日志保存在 `.agents/local/evolution-orchestrator-evidence/artifacts/logs/orchestrator-ut-*/`，所有本次长期任务均已退出。小型 `compare.py` 与 `policy_mutations.py` 是保留的最小复现脚本，分别从 worktree 根目录以及 `CO-RSI/v1_mvp` 运行：

```bash
/Users/z2tng/dev/co-rsi/CO-RSI/v1_mvp/.venv/bin/python .agents/local/evolution-orchestrator-evidence/ut-efficiency/compare.py
# 在 CO-RSI/v1_mvp 中，并设置 PYTHONPATH=src:.
/Users/z2tng/dev/co-rsi/CO-RSI/v1_mvp/.venv/bin/python ../../.agents/local/evolution-orchestrator-evidence/ut-efficiency/policy_mutations.py
```

本次按 jw-review 进行差异自检，核对适用规则、组件检查/Evaluator 的真实边界、算法恢复、参数组合与原断言承接；未发现尚需扩展验证的本次问题。该结论不是独立人工审查。唯一生产改动迁入主检出已存在的 `score_protocol` 修复：通过注册的 AIME 实现身份识别答案协议，使相同评分实现的合法别名能生成报告；原有注册别名公共 CLI 测试已在两轮全量通过，未知协议拒绝逻辑保留。

日常验证范围已同步 `tests/README.md`。没有运行格式化或静态检查、安装环境、调用在线模型、提交或推送。Linux 独立 UID、Windows 和缺失外部资源的跳过项仍未验证。用户完善 migration 产生的既有代码、文档和历史夹具清理保持原样，不作为本次测试效率改动归属。


## 汇合到主检出

按用户要求，将已提交的 `5c7db062`、`29fb0604` 汇合到主检出 `co-rsi-architecture`，保留主分支 `65faa3d6` 及其已有计量、沙箱恢复和文档调整。测试组织、策略分层与冗余组合清理以 worktree 为准；主分支独有的 12 条价格策略、输入资源和沙箱审计回归继续保留。合并冲突仅涉及 Spec 信息与自动索引，保留新编排契约及主分支有效条款，使用项目工具重新生成索引。

首次合并回归为 5 failed、1461 passed、81 skipped，1020.81 秒。五项失败均由主分支给 tests/support/recipe_components.py 追加 PricedTarget 引起：迁移记录按整个模块文件校验实现摘要，即使原类未变，追加无关类也会正确触发拒绝。将该专用类移入 tests/support/priced_target.py，原组件文件恢复为 worktree 内容；价格用例引用新模块并显式使用轻量组件检查。没有修改历史摘要、兼容映射、拒绝规则或原断言。此边界已同步 tests/README.md。

修复后的迁移与计量专项为 46 passed、68.44 秒；再次完整回归为 **1466 passed、81 skipped、135 subtests passed、1030.07 秒，退出码 0**，共收集 1547 条。主检出快速子集为 677 passed、870 deselected、10.09 秒，最终全量亦覆盖这 677 条。首次定向命令因受限目录阻止 JUnit 写入而未正常收尾，不计为正式通过；上述专项与完整回归均已正常结束并保存报告。最终候选的 Python 文件与启动快照一致。

主检出验证证据保存在 `.agents/local/evolution-orchestrator-merge/`，包含 `full.xml`、`migration-fixed.xml`、`full-fixed.xml`、`unit.xml`、收集清单和前后候选快照。新完整运行日志为 `.agents/local/artifacts/logs/orchestrator-merge-full-fixed-bou8whoc/`。原 worktree 的证据与旧 validation 报告已完整归档到 `.agents/local/evolution-orchestrator-evidence/`；前文证据链接已迁移。原 run.json 保留原绝对路径作为历史身份，其日志实际位于归档目录。

主检出原有未提交内容完整保存在 stash `41624ab8c77c158ddee67aabf83cb8b83c9f6da5`，补充材料在 `.agents/local/evolution-orchestrator-merge/`。个人 AGENTS、旧实施记录和 RSI 笔记保持本地修改；已被替代的旧 ACE 选择测试及同 ID 旧 proposal 保留在备份，不重新混入当前测试和 active 设计。此前“未提交”描述是原测量时状态；两条代码提交已进入本次汇合，未推送。旧 worktree 清理不删除上述归档和 Git 历史。
