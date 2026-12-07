---
title: 固定 CANNBench 算子产物调优
author: guoyork
author_email: yongkang_guo@pku.edu.cn
type: S
id: S-17-cannbench-product-tuning
modules:
- cannbench
files:
- adapters/benchmarks/cannbench/benchmark.py
- adapters/benchmarks/cannbench/tools.py
- adapters/benchmarks/cannbench/feedback.py
- adapters/targets/cannbench/product.py
- src/corsi/kernel/state/history.py
- library/common/operators/optimize/agentic_mutator.py
- examples/cannbench_operator/knowledge/build_bundle.py
- examples/cannbench_operator/knowledge/knowledge_query.py
- examples/cannbench_operator/cannbench_product.py
- containers/cannbench/compose.yaml
- containers/cannbench/Dockerfile
- examples/cannbench_operator/checks.py
- examples/cannbench_operator/gate.py
- library/common/operators/diagnose/artifact.py
- library/common/operators/optimize/artifact.py
- library/common/operators/filter/task_function.py
- library/common/operators/gate/task_function.py
---


# 固定 CANNBench 算子产物调优

模块机制与相邻边界见[Design](../designs/D-20261109-cannbench/design.md)。

## 950DT / Ascend C 专用资源与优化范围

任务只实现 Ascend950DT 的 Ascend C，自定义 Vector/Regbase、Cube 和适用 SIMT 按真实计算图选择。父本是正确性/性能比较起点，不限制算法、kernel 边界、host tiling、workspace 和核间数据流重构。每轮比较适用候选的全量等权官方综合分预期收益、覆盖、证据、成本和风险，优先选择优化空间最大的可交付方向；允许同一方向所需的多个相互依赖机制和文件修改。保持算子 schema、全部输入语义和工程入口。

`--resource-root` 指向预先构建的只读 bundle；CLI 新建 run 必须提供，旧 `--skills-root` 仅兼容参数，不再控制知识路由。Compose 使用 CANN_RESOURCES_ROOT，挂载为 /opt/cann-resources，同时挂载官方用例的装配脚本和知识模块。资源缺失在启动 Agent 前失败。资源根 ROUTING.md、arch-950.md 和 ascendc-perf-optimize/SKILL.md 为必读，其他 skill 与知识卡按语义、API 或失败现象查找。DELIVERY.md 记录已读资料、候选选择依据、新旧数据流、覆盖、资源/同步预算、风险和未核验项。

`examples.cannbench_operator.knowledge.build_bundle` 保留上游 checkout 原件，从 cannbot-knowledge 选择 stable 且 platforms 包含 950/agnostic 的 Ascend C、公共和工具卡；draft、平台未定位、其他后端、旧代专属路径、实验脚本与 PR 标定不进入生产阅读面。17 项 skill 从已有本地资源和固定上游组成，性能、API 检索与 tiling 入口按本任务适配；去除“用满 UB”的目标及旧环境假定。混合平台文档只采用明确适用部分，950 系列不代表 950DT 实测，SDK/资源缺口必须明示。只读 knowledge_query.py 返回路径与摘要，Agent 再阅读完整卡与来源；查询不运行实验，也不写索引。

bundle manifest 保存上游 commit、筛选排除项和内容摘要；bundle 全部字节加入后端身份，内容变化后新开实验。第三方 checkout 与生成 bundle 位于被忽略的 resources/；不改写外部 RSIagent 和 CANNBench 资产。独立来源许可证保留于 bundle/licenses。

bundle manifest 保存上游 commit、筛选排除项和内容摘要；bundle 全部字节冻结进目标快照与 Recipe 身份，内容变化后新开实验。第三方 checkout 与生成 bundle 位于被忽略的 resources/；不改写外部 RSIagent 和 CANNBench 资产。独立来源许可证保留于 bundle/licenses。

## 显式公开诊断反馈

诊断消费 [S-16 的官方评分及公开投影](S-16-cannbench-grading.md#官方结果的公开反馈)，使用公开逐例性能、正确性和编译诊断选择下一轮优化方向。原始报告和私有证据继续留在平台。

启用 experience 时，已结束轮次的 Train、父本 Validation 和候选 Validation 公开投影进入结构化 evaluations 与只读 HISTORY。拒绝和失败候选同样保留可用证据，无需模型摘要重造逐例数据。串行正式接纳要求全量正确性与评分增益；并行探索采用下文的探索准入规则。

专用 benchmark 在 grading conditions 固定 feedback_policy=cannbench-public-v1。成功评分或判分终态失败可显式发布 public_feedback：仅公开规格中可定位 case 的 shape/dtype/attrs、elapsed_us、baseline_perf_us、speedup、perf_score、t_hw_us、精度通过状态及聚合误差、已知失败类别与编译诊断行。编译失败可返回固定 _compile.log 的至多 16 KiB 脱敏尾部及结构化诊断；路径和凭据脱敏，不公开 checker 原始日志。未知 case、张量值、checker 自由文本、原始日志、嵌套原始 profiler 对象均不公开。无流水指标时明确 profiler.available=false。

### 编译失败日志回执

普通探针与 A/B 正式评分路径在识别编译失败后，读取本次工程固定 `_compile.log` 尾部（最多 16 KiB），脱敏凭据和路径并拒绝符号链接；通过 `compile_log` 与 `compiler_diagnostics` 返回。A/B 日志归属各 arm。编译失败不依赖最终性能报告存在。任意评分 stdout/stderr、参考输出及张量不直接投影给 Agent；运行与正确性失败附带 `failure_log`：stage、filtered text、available、truncated，以及可获取的退出码/超时信息。只保留异常、调用栈帧、运行时错误和精度诊断行；凭据与路径脱敏，张量/参考输出与任意打印不投影。逐 case 日志与聚合误差同时保留，A/B 回执保留各 arm 和 case 的失败日志。普通 Python 异常即使没有硬件错误码也判为运行失败；设备初始化失败的正确性仍为 unknown。日志不可获取时不得宣称回执完整。

## 实现归属

当前配方选择通用产物算子和任务函数。旧 CANNBench 专用类、注册项与 Node 桥已退役；旧冻结运行按原实现读取，不能直接切换为新配方恢复。

## 通用算子与任务文件

固定算子沿用论文产物案例的通用能力。task/operators.yaml 绑定 greedy_best、full_or_random_sampler、artifact_agent_diagnoser、artifact_agent、task_function_filter、task_function_gate。领域策略、实现要求和知识入口分别由 task/DIAGNOSIS.md、IMPLEMENT.md、KNOWLEDGE.md、task.json 提供；检查和准入由案例 checks.py / gate.py 实现。

仅保留正式模式。新运行必须准备完整知识快照，不支持 smoke/profile 快捷切换，不以仅正确性通过代替正式收益准入。CLI 要求 resource-root，prepare_seed 将知识与任务文件复制到 context，运行消费冻结副本。


## 对象、阶段和交接

prepare_seed 接受源码目录或 tar.gz，要求 build.sh、setup.py、cann_bench/__init__.py，排除构建产物、二进制、环境文件和符号链接。project/** 为可编辑源码，context/** 为只读公开规格、任务和知识；delivery.json 为可编辑摘要。不得修改初始源码原目录。

平台完成父本 Validation 和公开 Train 评估。Diagnose 和 Optimize 分别使用通用 WorkSwarm Worker、独立会话、时限和受管记录。诊断在 .diagnosis/REPORT.md 交付 Markdown，由通用 DiagnosisReport 传递到实施提示词，不再要求专用 JSON plan。诊断只读父本；实施消费报告并修改源码，交付 project/DELIVERY.md，标明平台验证待执行。

默认串行 Diagnose 授权 `profile`，Optimize 授权 `profile` 和 `compare_sources`。Optimize 交付源码后，Filter 检查成功 A/B 之后的最终源码公开 case 回执。失败诊断由 Benchmark 工具返回，验证机凭据留在平台。

A/B 是两份完整父本工程，仅已有 op_kernel 源码可变，host/build 文件保持固定；两组都编译、正确且取得分数才为 PASS。PASS 不表示变体更快，使用 score_delta 与逐例耗时判断。普通用例可选择公开编号、指标组及命名 kernel 步骤，返回编译/正确性、聚合误差、运行错误、计时和源码摘要。不可用、未知和超时均显式返回；会话内复用通过 measurement_reuse.hit 标记。独立微工程 Benchmark API 仍保留，但未自动合并到当前 A/B 客户端。

Filter 核对本轮 A/B PASS 及最终源码摘要对应的公开用例回执。平台保存可信回执，后续源码改动须重验。Scope 仍在导入时核对实际变更。

普通用例是局部验证，不替代后续平台独立全量正式评测和 Gate。知识按路径检索和阅读，观测、假设和缺口须区分。

Filter 拒绝非 project 变更（根 delivery.json 除外）、构建产物、缺失工程入口或只有说明文档的变更。Scope 独立约束可访问路径。Target 只打包指定快照，Benchmark 负责官方编译、精度、性能评测；Agent 自报结果不决定准入。

Gate 要求父子条件相同，评估非空且完整，候选每项 graded 且 correct=1，父子 score 均为有限数。父本正确时，候选 score 严格提高且相对增益至少 min_relative_gain（默认 0.015）才接受；候选正确且父本不正确时允许正确性恢复。性能退化导致 rejected_gate 属于正常闭环，不能称为性能提升。

接纳后才更新可选版本。拒绝保留父本，归档仍保存候选、报告、反馈和裁决。导出仅包含选定快照的 project。恢复通过公共 resume_run 复用已提交步骤，切换任务、知识或实现后新建实验，新配方不回写旧运行。


## 运行与隔离

CLI 要求 POSIX，可在统一 Docker 运行镜像内启动。两 Agent 使用选定模型配置，会话独立，默认诊断/实施时限为 1800/2400 秒；平台不额外注入输出 token 上限。时限、模型上下文和服务端限制仍有效。经验默认 facts_only，可通过 experience-config 选择经验模型。

宿主模型配置只读挂在平台私有目录，启动时复制到 Agent 临时 home；Agent 以指定 UID 启动并清空继承环境，不继承验证机密码。平台 runs 为私有 Linux 命名卷目录。Scope 在导入时复核真实差异。外部回执缺少用量时标记未知，不捏造 token 数。

Benchmark 仅支持单个 operators 元素、official 模式、train=1/val=1/test=0；Train/Validation 独立执行同一公开全量 suite，不代表持出集。官方报告身份按 spec_dir 核验。


正式配方使用 `use: cannbench` 和 `variant: fixed-operator`。选择一个 `config.operator` 后，Train 与 Validation 使用相同公开用例，各自派发并归档。正式评分和测量客户端随 [S-16](S-16-cannbench-grading.md) 维护。

## Benchmark 测量能力

正式 Train 默认自动采集代表性 profiling，结果只影响 profiling 的可用性。具名工具和隔离微工程的实现由 Benchmark 维护。

数值投影、请求预算、隔离微探针、公开 case 白名单、非 root 设备访问和日志隔离由 Benchmark 强制执行。探针不能替代正式全量正确性、评分或 Gate，接口不可用不伪造测量数据、不回退为 Agent 直接访问验证机。


## 可选并行探索配置

显式 optimization_flow=tree_exploration 使用 task/parallel 的诊断/实现文件及原只读知识包。Select 使用通用 agent_tree_selector；一个 JointArtifactAgentDiagnoser 联合比较全部父本并分别分配方向，Optimize 默认四个并行 Agent。诊断不执行验证。实现调用 `benchmark_validate_public`，官方 run_evaluation.sh --no-perf 验证全部公开用例并核对算子身份、完整覆盖、准确性、退出状态及最终源码摘要；单 case、A/B 或自行编写声明不能产生完整交付凭据。修改源码后必须重验。回执保留公开编译、运行及正确性失败日志。

完整交付验证按所配设备策略执行，动态模式不使用占用锁。正式性能评测在所有分支交付与 Filter 结束后统一运行。admit_exploration 保留所有正式完整、正确且分数有限的候选，不要求超过父本；系统按正式分数选择交付版本。串行配方继续采用 A/B 与相对增益规则。


## 无锁动态分卡与 batch

新 tree_exploration 配置默认 evaluation_workers=4，eval.device_selection={policy: least_busy, devices: auto}；允许显式数字卡池。适配器查询 npu-smi info 的健康状态、利用率和空闲 HBM，按利用率升序、空闲显存降序分配。批次内不同 dispatch_group 使用不同卡，卡不足分 wave；组内多次测量按 phase 串行，父本/候选固定同卡。本策略没有占用锁，也不承诺排除其他批次或外部进程。独立公开验证与探针按调用时负载选卡；A/B 对固定同卡。回执记录实际设备及分配观测，策略进入冻结评分身份。

动态官方调用保留官方评分入口，每次使用独立 venv（共享系统依赖但不共享候选安装）和独立 OPP vendors。只移除识别出的全局 evaluation.lock 包裹，避免跨卡串行；旧固定配置身份与命令保持。动态 batch 当前限每次评估一个算子。遥测缺失/超时、允许池没有健康可测卡时明确失败。



## 并行诊断的证据与验证职责

并行任务DIAGNOSIS.md要求联合比较明确区分源码/公开回执观测、待验证假设及证据缺口；同一父本重复分配仅形成不同探索方向，不形成版本优劣证据。每槽位聚焦一个主要机制，在direction/rationale/verification_plan现有文本字段中交付最小改动、风险及1至3步可证伪验证，覆盖对照、变体、公开用例、指标单位及支持/反驳/不确定结果。诊断不把流水占比、零值计数器或硬件估计直接当成根因、性能收益或验收阈值；最终正确性遵从官方公开协议，不额外要求复现父本误差或逐位一致。实现可凭编译和公开正确性证据修订或否定诊断细节；性能预测由交付后的系统统一测评检验，不要求实现Agent调用未提供的性能工具或强制AB。


新建tree_exploration配方的Select默认batch_function_selector，绑定通用quality_exploration.select_parents及四权重0.4/0.2/0.25/0.15，count与exploration_workers一致。CLI/插件仍可显式选择agent_tree_selector；串行流程不允许两种批量Select，原冻结运行不自动切换函数策略。


## 无改动交付的完整回执

并行 Filter 要求最终源码摘要对应的完整公开用例回执，覆盖未改源码或仅修改说明的交付。已验证的无变化交付可按 no_change 结束，说明文件本身不构成源码改进。
